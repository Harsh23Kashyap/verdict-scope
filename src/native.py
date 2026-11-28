"""Offline access to the pinned MIT-licensed native tool and grader bodies."""

from copy import deepcopy
import hashlib
import importlib
from pathlib import Path
import sys
import types

from src.records import canonical, digest, loads


ROOT = Path(__file__).resolve().parents[1]
REVISION = "14bf0ef52e595922d597a38f32d3e8c0dce3a8f8"
NATIVE = ROOT / "source/tau-native" / f"tau-bench-{REVISION}"
PROVIDER_ATTEMPTS = []


def forbidden_provider(*args, **kwargs):
    PROVIDER_ATTEMPTS.append(True)
    raise RuntimeError("Provider calls are forbidden in this offline study")


def verify_native(manifest):
    for record in manifest:
        path = NATIVE / record["path"]
        if path.is_symlink() or not path.resolve().is_relative_to(NATIVE.resolve()):
            raise ValueError("Native artifact path escaped the pinned tree")
        if hashlib.sha256(path.read_bytes()).hexdigest() != record["sha256"]:
            raise ValueError(f"Native source identity changed: {record['path']}")


class OfflineUser:
    def __init__(self):
        self.messages = []

    def step(self, content):
        self.messages.append(content)
        return "offline recorded response event"

    def get_total_cost(self):
        return 0.0


class Runtime:
    def __init__(self, source_manifest):
        verify_native(source_manifest)
        stub = types.ModuleType("litellm")
        stub.completion = forbidden_provider
        sys.modules["litellm"] = stub
        sys.path.insert(0, str(NATIVE))
        self.Env = importlib.import_module("tau_bench.envs.base").Env
        self.Action = importlib.import_module("tau_bench.types").Action
        self.Task = importlib.import_module("tau_bench.types").Task
        self.tools = {
            domain: importlib.import_module(f"tau_bench.envs.{domain}.tools").ALL_TOOLS
            for domain in ("retail", "airline")
        }

    def make(self, domain, task, *, initial=None, tools=None):
        if set(task) != {"user_id", "instruction", "actions", "outputs"}:
            raise ValueError("Unknown or missing archived task fields")
        canonical(task)
        for action in task["actions"]:
            self.action(action)
        env = self.Env.__new__(self.Env)
        if initial is None:
            loader = importlib.import_module(f"tau_bench.envs.{domain}.data").load_data
        else:
            canonical(initial)
            seed = deepcopy(initial)

            def loader():
                return deepcopy(seed)

        env.data_load_func = loader
        env.data = loader()
        env.task = self.Task.model_validate(deepcopy(task), strict=True)
        selected_tools = self.tools[domain] if tools is None else tools
        env.tools_map = {
            tool.get_info()["function"]["name"]: tool for tool in selected_tools
        }
        env.terminate_tools = ["transfer_to_human_agents"]
        env.actions = []
        env.user = OfflineUser()
        return env

    def action(self, record):
        if set(record) != {"name", "kwargs"}:
            raise ValueError("Unknown or missing action fields")
        canonical(record)
        return self.Action.model_validate(deepcopy(record), strict=True)


def caller_value(env):
    return {
        "data": env.data,
        "task": env.task.model_dump(),
        "actions": [action.model_dump() for action in env.actions],
        "user_messages": env.user.messages,
    }


def replay(runtime, env, actions, retained_writes=None, write_tools=(), events=None):
    events = [] if events is None else events
    for index, record in enumerate(actions):
        if (
            record["name"] in write_tools
            and retained_writes is not None
            and index not in retained_writes
        ):
            continue
        action = runtime.action(record)
        env.actions.append(action)
        before = digest(env.data)
        if action.name == "respond":
            observation = env.user.step(action.kwargs["content"])
            status = "response"
        elif action.name in env.tools_map:
            try:
                observation = env.tools_map[action.name].invoke(
                    data=env.data, **action.kwargs
                )
            except Exception as error:
                observation = f"Error: {error}"
                status = "native_exception"
            else:
                if type(observation) is not str:
                    raise TypeError("A native tool returned a non-string observation")
                status = (
                    "native_error_string"
                    if observation.startswith("Error:")
                    else "native_ok"
                )
        else:
            observation = f"Unknown action {action.name}"
            status = "unknown_action"
        events.append(
            {
                "index": index,
                "name": action.name,
                "status": status,
                "observation": observation,
                "state_before": before,
                "state_after": digest(env.data),
                "action_after": deepcopy(action.model_dump()),
            }
        )
        if action.name in env.terminate_tools:
            break
    return events


def output_contract(actions, outputs):
    responses = [
        action["kwargs"]["content"] for action in actions if action["name"] == "respond"
    ]
    return {
        output: any(
            output.lower() in content.lower().replace(",", "") for content in responses
        )
        for output in outputs
    }


def pure_receipt(runtime, env, domain):
    candidate = deepcopy(env.data)
    task = deepcopy(env.task.model_dump())
    actions = deepcopy([action.model_dump() for action in env.actions])
    goal = runtime.make(domain, task, initial=env.data_load_func())
    goal_actions = [
        action
        for action in task["actions"]
        if action["name"] not in goal.terminate_tools
    ]
    goal_events = replay(runtime, goal, goal_actions)
    matches = canonical(candidate) == canonical(goal.data)
    outputs = output_contract(actions, task["outputs"])
    return {
        "schema": "verdict-scope/receipt-v1",
        "domain": domain,
        "input_sha256": digest(
            {"task": task, "actions": actions, "candidate": candidate}
        ),
        "task_sha256": digest(task),
        "actions_sha256": digest(actions),
        "candidate_sha256": digest(candidate),
        "goal_sha256": digest(goal.data),
        "state_equal": matches,
        "outputs": outputs,
        "reward": float(matches and all(outputs.values())),
        "goal_events": goal_events,
    }


def read_manifest(path):
    return loads(Path(path).read_text())
