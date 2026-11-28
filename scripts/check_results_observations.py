"""Independent saved-record checks and a separately implemented native replay oracle."""

import argparse
import ast
from copy import deepcopy
import gzip
import hashlib
import importlib
from itertools import combinations
import json
import math
from pathlib import Path
import platform
import re
import sys
import types


ROOT = Path(__file__).resolve().parents[1]
REVISION = "14bf0ef52e595922d597a38f32d3e8c0dce3a8f8"
FILES = (
    "gpt-4o-airline.json",
    "gpt-4o-retail.json",
    "sonnet-35-new-airline.json",
    "sonnet-35-new-retail.json",
)
WRITE_TOOLS = {
    "retail": (
        "cancel_pending_order",
        "exchange_delivered_order_items",
        "modify_pending_order_address",
        "modify_pending_order_items",
        "modify_pending_order_payment",
        "modify_user_address",
        "return_delivered_order_items",
    ),
    "airline": (
        "book_reservation",
        "cancel_reservation",
        "send_certificate",
        "update_reservation_baggages",
        "update_reservation_flights",
        "update_reservation_passengers",
    ),
}
ARMS = ("native", "fresh", "restore", "pure")
HASH_FIELDS = ("data", "task", "actions", "user_messages")
EVENT_STATUSES = {
    "response",
    "native_ok",
    "native_exception",
    "native_error_string",
    "unknown_action",
}
ERROR_STATUSES = {"native_exception", "native_error_string", "unknown_action"}
FREEZE_REQUIRED = {
    "PROTOCOL.md",
    "SOURCES.md",
    "requirements.lock",
    "data/cases.json",
    "data/tasks.json",
    "results/cohort.json",
    "results/native-manifest.json",
    "src/isolation.py",
    "src/native.py",
    "src/records.py",
    "src/study.py",
    "src/witness.py",
    "scripts/check_results.py",
    "scripts/freeze.py",
    "scripts/prepare.py",
    "scripts/run.py",
    "tests/test_isolation.py",
    "tests/test_native.py",
    "tests/test_records.py",
    "tests/test_study.py",
    "tests/test_validation.py",
    "tests/test_witness.py",
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def tagged(value):
    value_type = type(value)
    if value_type is str:
        value.encode("utf-8", errors="strict")
        return ["string", value]
    if value_type is bool:
        return ["boolean", value]
    if value is None:
        return ["null"]
    if value_type is int:
        return ["integer", str(value)]
    if value_type is float:
        require(math.isfinite(value), "Nonfinite numeric value")
        return ["float", value.hex()]
    if value_type is list:
        return ["array", list(map(tagged, value))]
    if value_type is dict:
        require(all(type(key) is str for key in value), "Non-string object key")
        return ["object", [[tagged(key), tagged(value[key])] for key in sorted(value)]]
    raise ValueError(f"Unsupported typed value {value_type.__name__}")


def encoded(value):
    return json.dumps(tagged(value), ensure_ascii=True, separators=(",", ":")).encode()


def identity(value):
    return hashlib.sha256(encoded(value)).hexdigest()


def same(actual, expected, label):
    require(
        encoded(actual) == encoded(expected),
        f"{label} differs from independent reconstruction",
    )


def unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "Duplicate JSON key")
        result[key] = value
    return result


def invalid_constant(value):
    raise ValueError(f"Invalid JSON constant {value}")


def decode(text):
    result = json.loads(
        text, object_pairs_hook=unique_pairs, parse_constant=invalid_constant
    )
    tagged(result)
    return result


def read_json(path):
    return decode(Path(path).read_text())


def sha_file(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def safe_path(root, name):
    require(type(name) is str and name, "Empty artifact path")
    relative = Path(name)
    require(
        not relative.is_absolute() and ".." not in relative.parts,
        "Unsafe artifact path",
    )
    path = root / relative
    require(path.resolve().is_relative_to(root.resolve()), "Artifact path escaped root")
    require(
        not any(
            (root / Path(*relative.parts[:i])).is_symlink()
            for i in range(1, len(relative.parts) + 1)
        ),
        "Symlink in artifact path",
    )
    return path


def keys(record, expected, label):
    require(
        type(record) is dict and set(record) == set(expected), f"Invalid {label} fields"
    )


def hash_value(value):
    require(
        type(value) is str and re.fullmatch(r"[0-9a-f]{64}", value) is not None,
        "Invalid SHA256",
    )


def hash_map(value):
    keys(value, HASH_FIELDS, "caller-state hash map")
    for item in value.values():
        hash_value(item)


def integer(value, label, minimum=0):
    require(type(value) is int and value >= minimum, f"Invalid integer {label}")


def action(record):
    keys(record, ("name", "kwargs"), "action")
    require(
        type(record["name"]) is str and type(record["kwargs"]) is dict,
        "Invalid action types",
    )
    tagged(record)
    if record["name"] == "respond":
        require(
            type(record["kwargs"].get("content")) is str, "Invalid response content"
        )
    return record


def task(record):
    keys(record, ("user_id", "instruction", "actions", "outputs"), "task")
    require(
        type(record["user_id"]) is str and type(record["instruction"]) is str,
        "Invalid task text",
    )
    require(
        type(record["actions"]) is list and type(record["outputs"]) is list,
        "Invalid task arrays",
    )
    require(
        all(type(output) is str for output in record["outputs"]), "Invalid task output"
    )
    for item in record["actions"]:
        action(item)
    tagged(record)
    return record


def parse_archive(messages):
    require(type(messages) is list, "Historical messages must be an array")
    actions = []
    previous_respond = False
    termination = "saved_trace_end"
    for message in messages:
        require(type(message) is dict, "Historical message must be an object")
        role = message.get("role")
        if previous_respond and role == "user":
            observation = message.get("content")
            require(
                type(observation) is str, "Historical user observation must be text"
            )
            if "###STOP###" in observation:
                termination = "saved_user_stop"
                break
        previous_respond = False
        if role != "assistant":
            continue
        if len(actions) >= 30:
            termination = "agent_step_limit"
            break
        calls = message.get("tool_calls")
        function = None
        if calls:
            require(
                type(calls) is list and type(calls[0]) is dict,
                "Invalid first tool call",
            )
            function = calls[0].get("function")
        if function is None:
            content = message.get("content")
            require(type(content) is str, "Historical assistant response must be text")
            record = {"name": "respond", "kwargs": {"content": content}}
        else:
            require(
                type(function) is dict and type(function.get("name")) is str,
                "Invalid historical function",
            )
            arguments = function.get("arguments")
            if type(arguments) is str:
                arguments = decode(arguments)
            require(
                type(arguments) is dict, "Historical tool arguments must be an object"
            )
            record = {"name": function["name"], "kwargs": deepcopy(arguments)}
        action(record)
        actions.append(record)
        previous_respond = record["name"] == "respond"
        if record["name"] == "transfer_to_human_agents":
            termination = "transfer"
            break
    if len(actions) == 30 and termination == "saved_trace_end":
        termination = "agent_step_limit"
    return actions, termination


def ast_value(node):
    if isinstance(node, ast.Call):
        require(
            isinstance(node.func, ast.Name) and node.func.id in {"Task", "Action"},
            "Unexpected source constructor",
        )
        require(
            not node.args and all(keyword.arg is not None for keyword in node.keywords),
            "Expanded source constructor",
        )
        names = [keyword.arg for keyword in node.keywords]
        require(len(names) == len(set(names)), "Duplicate source constructor field")
        fields = {keyword.arg: ast_value(keyword.value) for keyword in node.keywords}
        if node.func.id == "Task":
            semantic = {"user_id", "instruction", "actions", "outputs"}
            require(
                semantic.issubset(fields)
                and set(fields).issubset(semantic | {"annotator"}),
                "Unknown or missing native Task constructor field",
            )
            return {name: value for name, value in fields.items() if name in semantic}
        keys(fields, ("name", "kwargs"), "native Action constructor")
        return fields
    if isinstance(node, ast.List):
        return [ast_value(item) for item in node.elts]
    if isinstance(node, ast.Dict):
        result = {}
        for key, value in zip(node.keys, node.values):
            key = ast.literal_eval(key)
            require(
                type(key) is str and key not in result,
                "Invalid or duplicate source dictionary key",
            )
            result[key] = ast_value(value)
        return result
    result = ast.literal_eval(node)
    tagged(result)
    return result


def source_tasks(native, domain):
    tree = ast.parse((native / f"tau_bench/envs/{domain}/tasks_test.py").read_text())
    declarations = [
        node.value
        for node in tree.body
        if isinstance(node, ast.Assign)
        and any(
            isinstance(target, ast.Name) and target.id in {"TASKS", "TASKS_TEST"}
            for target in node.targets
        )
    ]
    require(len(declarations) == 1, "Ambiguous native task declaration")
    tasks = ast_value(declarations[0])
    require(
        type(tasks) is list and len(tasks) == {"retail": 115, "airline": 50}[domain],
        "Active native task count changed",
    )
    return [task(item) for item in tasks]


def reconstruct_inputs(native):
    active = {domain: source_tasks(native, domain) for domain in ("retail", "airline")}
    cases = []
    explanations = []
    for filename in FILES:
        domain = filename.removesuffix(".json").rsplit("-", 1)[1]
        records = read_json(native / "historical_trajectories" / filename)
        expected_trials = 4 if filename.startswith("gpt") else 8
        require(
            len(records) == len(active[domain]) * expected_trials,
            "Historical episode count changed",
        )
        indexed = {}
        for record in records:
            integer(record["task_id"], "task ID")
            integer(record["trial"], "trial ID")
            index = (record["task_id"], record["trial"])
            require(index not in indexed, "Duplicate historical episode")
            indexed[index] = record
        same(
            [list(index) for index in sorted(indexed)],
            [
                [i, t]
                for i in range(len(active[domain]))
                for t in range(expected_trials)
            ],
            "Historical task/trial Cartesian coverage",
        )
        eligible = []
        for task_id in range(len(active[domain])):
            record = indexed[task_id, 0]
            archived_task = task(record["info"]["task"])
            actions, termination = parse_archive(record["traj"])
            count = sum(item["name"] in WRITE_TOOLS[domain] for item in actions)
            order_hash = hashlib.sha256(
                f"verdict-scope-v1|{filename}|{task_id}|0".encode()
            ).hexdigest()
            entry = {
                "file": filename,
                "domain": domain,
                "task_id": task_id,
                "trial": 0,
                "write_calls": count,
                "input_order_sha256": order_hash,
                "active_task_mismatch_fields": [
                    name
                    for name in ("user_id", "actions", "instruction", "outputs")
                    if encoded(archived_task[name])
                    != encoded(active[domain][task_id][name])
                ],
                "task": archived_task,
                "actions": actions,
                "termination": termination,
            }
            cases.append(entry)
            if 3 <= count <= 6:
                eligible.append(entry)
        eligible.sort(
            key=lambda row: (
                row["input_order_sha256"],
                row["file"],
                row["task_id"],
                row["trial"],
            )
        )
        require(len(eligible) >= 4, "Insufficient prespecified explanation cases")
        explanations.extend(eligible[:4])
    tasks = [
        {"domain": domain, "task_id": index, "task": item}
        for domain in ("retail", "airline")
        for index, item in enumerate(active[domain])
    ]
    require(
        len(cases) == 330 and len(tasks) == 165 and len(explanations) == 16,
        "Fixed cohort counts changed",
    )
    require(
        sum(2 ** row["write_calls"] for row in explanations) == 184,
        "Fixed subset budget changed",
    )
    return cases, tasks, explanations


def verify_freeze(root):
    path = root / "results/freeze.json"
    frozen = read_json(path)
    keys(frozen, ("schema", "native_revision", "files", "environment"), "freeze")
    require(
        frozen["schema"] == "verdict-scope/freeze-v1"
        and frozen["native_revision"] == REVISION,
        "Wrong scientific freeze",
    )
    require(type(frozen["files"]) is dict and frozen["files"], "Missing frozen files")
    for name, expected in frozen["files"].items():
        hash_value(expected)
        require(
            sha_file(safe_path(root, name)) == expected,
            f"Frozen scientific bytes changed: {name}",
        )
    require(
        FREEZE_REQUIRED.issubset(frozen["files"]),
        "Scientific freeze omits required checker or input",
    )
    current_files = {
        "PROTOCOL.md",
        "SOURCES.md",
        "requirements.lock",
        "data/cases.json",
        "data/tasks.json",
        "results/cohort.json",
        "results/native-manifest.json",
    }
    for folder in ("src", "scripts", "tests"):
        current_files.update(
            path.relative_to(root).as_posix() for path in (root / folder).glob("*.py")
        )
    require(set(frozen["files"]) == current_files, "Scientific freeze fileset changed")
    keys(
        frozen["environment"],
        ("python", "pydantic", "python_hash_seed"),
        "frozen environment",
    )
    require(
        type(frozen["environment"]["python"]) is str
        and type(frozen["environment"]["pydantic"]) is str
        and frozen["environment"]["python_hash_seed"] == "0",
        "Invalid frozen runtime",
    )
    return frozen, sha_file(path)


def verify_native_files(native, manifest):
    require(
        type(manifest) is list and len(manifest) == 113,
        "Expected all 113 pinned native blobs",
    )
    names = [item["path"] for item in manifest]
    require(len(names) == len(set(names)), "Duplicate native source path")
    for item in manifest:
        path = safe_path(native, item["path"])
        raw = path.read_bytes()
        hash_value(item["sha256"])
        require(
            hashlib.sha256(raw).hexdigest() == item["sha256"],
            f"Changed native source {item['path']}",
        )
        require(
            type(item["bytes"]) is int and len(raw) == item["bytes"],
            "Native byte count changed",
        )
        git_blob = hashlib.sha1(
            b"blob " + str(len(raw)).encode() + b"\0" + raw
        ).hexdigest()
        require(git_blob == item["blob_sha"], "Native Git blob identity changed")


def read_stream(path):
    with gzip.open(path, "rt") as stream:
        return [decode(line) for line in stream]


def responses_output(actions, outputs):
    texts = [
        item["kwargs"]["content"].lower().replace(",", "")
        for item in actions
        if item["name"] == "respond"
    ]
    return {output: any(output.lower() in text for text in texts) for output in outputs}


def check_events(events, actions, final_state=None, kept=None, write_tools=()):
    require(type(events) is list, "Replay events must be an array")
    expected = [
        index
        for index, item in enumerate(actions)
        if kept is None or item["name"] not in write_tools or index in kept
    ]
    same([event["index"] for event in events], expected, "Ordered replay event indices")
    previous = None
    for event in events:
        keys(
            event,
            (
                "index",
                "name",
                "status",
                "observation",
                "state_before",
                "state_after",
                "action_after",
            ),
            "replay event",
        )
        integer(event["index"], "replay index")
        require(
            event["name"] == actions[event["index"]]["name"],
            "Replay event name changed",
        )
        require(
            event["status"] in EVENT_STATUSES and type(event["observation"]) is str,
            "Invalid replay event status or observation",
        )
        hash_value(event["state_before"])
        hash_value(event["state_after"])
        action(event["action_after"])
        require(
            event["action_after"]["name"] == event["name"], "Replay action name changed"
        )
        if previous is not None:
            require(previous == event["state_before"], "Broken replay state chain")
        previous = event["state_after"]
        if event["status"] == "response":
            require(event["name"] == "respond", "Non-response marked as response")
        if event["name"] == "respond":
            require(event["status"] == "response", "Response action has a tool status")
        if event["status"] in {"native_error_string", "native_exception"}:
            require(
                event["observation"].startswith("Error:"), "Native error text missing"
            )
        if event["status"] == "unknown_action":
            require(
                event["observation"] == f"Unknown action {event['name']}",
                "Unknown action text changed",
            )
    if events and final_state is not None:
        require(
            events[-1]["state_after"] == final_state,
            "Candidate state differs from final event",
        )
    return [event for event in events if event["status"] in ERROR_STATUSES]


def error_record(value):
    keys(value, ("type", "message"), "error")
    require(type(value["type"]) is str and value["type"], "Missing error type")
    require(type(value["message"]) is str, "Invalid error message")


def check_grade(grade, arm, candidate, prepared):
    keys(
        grade,
        ("status", "result", "before", "after", "graph_unchanged", "error"),
        "grade",
    )
    hash_map(grade["before"])
    hash_map(grade["after"])
    require(type(grade["graph_unchanged"]) is bool, "Invalid graph-preservation flag")
    if grade["graph_unchanged"]:
        same(grade["after"], grade["before"], "Graph flag versus component hashes")
    require(grade["status"] in {"complete", "error"}, "Unknown grade status")
    if grade["status"] == "error":
        require(grade["result"] is None, "An error grade has a result")
        error_record(grade["error"])
        return
    require(grade["error"] is None, "A complete grade retains an error")
    result = grade["result"]
    require(type(result) is dict, "A complete grade lacks a result")
    require(
        type(result.get("reward")) is float and result["reward"] in {0.0, 1.0},
        "Invalid native/receipt reward",
    )
    if arm == "pure":
        keys(
            result,
            (
                "schema",
                "domain",
                "input_sha256",
                "task_sha256",
                "actions_sha256",
                "candidate_sha256",
                "goal_sha256",
                "state_equal",
                "outputs",
                "reward",
                "goal_events",
            ),
            "pure receipt",
        )
        require(result["schema"] == "verdict-scope/receipt-v1", "Wrong receipt version")
        require(result["domain"] == prepared["domain"], "Receipt domain changed")
        for name in (
            "input_sha256",
            "task_sha256",
            "actions_sha256",
            "candidate_sha256",
            "goal_sha256",
        ):
            hash_value(result[name])
        require(
            result["candidate_sha256"] == candidate["state_sha256"],
            "Receipt candidate identity changed",
        )
        require(
            result["task_sha256"] == candidate["task_sha256"],
            "Receipt task identity changed",
        )
        require(
            result["actions_sha256"] == candidate["actions_sha256"],
            "Receipt action identity changed",
        )
        require(
            type(result["state_equal"]) is bool
            and result["state_equal"]
            == (result["candidate_sha256"] == result["goal_sha256"]),
            "Receipt state equality contradicts hashes",
        )
        expected_outputs = responses_output(
            prepared.get("actions", []), prepared["task"]["outputs"]
        )
        same(result["outputs"], expected_outputs, "Candidate-only output obligations")
        require(
            result["reward"]
            == float(result["state_equal"] and all(expected_outputs.values())),
            "Receipt reward contradicts state/output contract",
        )
        goals = [
            item
            for item in prepared["task"]["actions"]
            if item["name"] != "transfer_to_human_agents"
        ]
        check_events(result["goal_events"], goals, result["goal_sha256"])
    else:
        keys(result, ("reward", "info", "actions"), "native grader result")
        require(
            type(result["actions"]) is list, "Native graded actions must be an array"
        )
        for item in result["actions"]:
            action(item)
        same(
            [item["name"] for item in result["actions"]],
            [
                item["name"]
                for item in prepared["task"]["actions"]
                if item["name"] != "respond"
            ],
            "Native goal-action names",
        )
        info = result["info"]
        require(type(info) is dict, "Missing native grader information")
        if set(info) == {"r_actions", "gt_data_hash"}:
            require(
                not prepared["task"]["outputs"],
                "Native output obligations were omitted",
            )
            require(
                type(info["r_actions"]) is float
                and info["r_actions"] in {0.0, 1.0},
                "Invalid native state result",
            )
            hash_value(info["gt_data_hash"])
            require(
                result["reward"] == float(info["r_actions"]),
                "Native reward contradicts state-only information",
            )
        else:
            require(
                bool(prepared["task"]["outputs"]),
                "Native output information without obligations",
            )
            keys(info, ("r_outputs", "outputs"), "native output information")
            require(
                type(info["r_outputs"]) is float and info["r_outputs"] in {0.0, 1.0},
                "Invalid native output score",
            )
            require(
                type(info["outputs"]) is dict
                and all(type(flag) is bool for flag in info["outputs"].values()),
                "Invalid native output flags",
            )
            require(
                set(info["outputs"]) == set(prepared["task"]["outputs"]),
                "Native output obligation names changed",
            )
            require(
                info["r_outputs"] == float(all(info["outputs"].values())),
                "Native output score contradicts obligations",
            )
            if info["r_outputs"] == 0:
                require(
                    result["reward"] == 0.0,
                    "Native output failure has a passing reward",
                )


def case_identifier(prepared, noop=False):
    return (
        [prepared["domain"], prepared["task_id"]]
        if noop
        else [prepared["file"], prepared["task_id"], prepared["trial"]]
    )


def check_case(row, prepared, noop=False):
    same(row.get("case"), case_identifier(prepared, noop), "Case identifier/order")
    require(row.get("domain") == prepared["domain"], "Case domain changed")
    if row.get("status") == "integrity_error":
        keys(row, ("case", "domain", "status", "error", "replay_events"), "failed case")
        error_record(row["error"])
        require(type(row["replay_events"]) is list, "Failed case lost partial events")
        partial = prepared.get("actions", [])[: len(row["replay_events"])]
        check_events(row["replay_events"], partial)
        return
    keys(
        row,
        (
            "case",
            "domain",
            "status",
            "error",
            "termination",
            "candidate",
            "replay_events",
            "arms",
        ),
        "complete case",
    )
    require(
        row["status"] == "complete" and row["error"] is None,
        "Invalid complete case status",
    )
    require(
        row["termination"] == ("scripted_noop" if noop else prepared["termination"]),
        "Case termination changed",
    )
    candidate = row["candidate"]
    keys(
        candidate,
        ("state_sha256", "native_state_sha256", "task_sha256", "actions_sha256"),
        "candidate",
    )
    for value in candidate.values():
        hash_value(value)
    require(
        candidate["task_sha256"] == identity(prepared["task"]),
        "Candidate task differs from frozen task",
    )
    actions = prepared.get("actions", [])
    check_events(row["replay_events"], actions, candidate["state_sha256"])
    first = {
        "data": candidate["state_sha256"],
        "task": candidate["task_sha256"],
        "actions": candidate["actions_sha256"],
        "user_messages": identity(
            [item["kwargs"]["content"] for item in actions if item["name"] == "respond"]
        ),
    }
    keys(row["arms"], ARMS, "grading arms")
    for arm in ARMS:
        grades = row["arms"][arm]
        require(
            type(grades) is list and len(grades) == (1 if noop else 3),
            "Grading repetition coverage changed",
        )
        previous = first
        for grade in grades:
            same(grade["before"], previous, "Sequential caller hashes")
            check_grade(grade, arm, candidate, prepared)
            previous = grade["after"]


def check_witness(row, prepared):
    same(row.get("case"), case_identifier(prepared), "Explanation case order")
    require(row.get("domain") == prepared["domain"], "Explanation domain changed")
    if row.get("status") == "integrity_error":
        keys(row, ("case", "domain", "status", "error"), "failed explanation")
        error_record(row["error"])
        return
    keys(
        row,
        (
            "case",
            "domain",
            "status",
            "error",
            "target_sha256",
            "write_indices",
            "target_replay_count",
            "all_write_indices",
            "minimum_indices",
            "greedy_indices",
            "subsets",
            "exhaustive_subsets",
            "distinct_native_replays",
            "greedy_predicate_queries",
            "errorful_subsets_allowed",
        ),
        "explanation",
    )
    require(
        row["status"] == "complete" and row["error"] is None,
        "Invalid explanation status",
    )
    hash_value(row["target_sha256"])
    indices = [
        index
        for index, item in enumerate(prepared["actions"])
        if item["name"] in WRITE_TOOLS[prepared["domain"]]
    ]
    require(3 <= len(indices) <= 6, "Explanation write count outside fixed eligibility")
    same(row["write_indices"], indices, "Explanation write positions")
    same(row["all_write_indices"], indices, "Explanation search positions")
    expected = [
        list(kept)
        for count in range(len(indices) + 1)
        for kept in combinations(indices, count)
    ]
    same(
        [subset["kept"] for subset in row["subsets"]],
        expected,
        "Exhaustive subset coverage/order",
    )
    require(
        type(row["target_replay_count"]) is int and row["target_replay_count"] == 1,
        "Target construction count changed",
    )
    for name in ("exhaustive_subsets", "distinct_native_replays"):
        require(
            type(row[name]) is int and row[name] == 2 ** len(indices),
            "Distinct exhaustive replay count changed",
        )
    require(
        row["errorful_subsets_allowed"] == "State-only equality; all errors retained",
        "Errorful witness policy changed",
    )
    by_kept = {}
    for subset in row["subsets"]:
        keys(
            subset,
            ("kept", "state_sha256", "state_equal", "replay_events", "errors"),
            "subset",
        )
        hash_value(subset["state_sha256"])
        require(
            type(subset["state_equal"]) is bool
            and subset["state_equal"]
            == (subset["state_sha256"] == row["target_sha256"]),
            "Subset equality contradicts identities",
        )
        errors = check_events(
            subset["replay_events"],
            prepared["actions"],
            subset["state_sha256"],
            set(subset["kept"]),
            WRITE_TOOLS[prepared["domain"]],
        )
        same(subset["errors"], errors, "All subset native errors")
        by_kept[tuple(subset["kept"])] = subset["state_equal"]
    require(by_kept[tuple(indices)], "Full trace does not reproduce its own target")
    accepted = [kept for kept, matches in by_kept.items() if matches]
    optimum = list(sorted(accepted, key=lambda kept: (len(kept), kept))[0])
    same(row["minimum_indices"], optimum, "Minimum-cardinality lexicographic witness")
    greedy = list(indices)
    queries = [list(indices)]
    removed = True
    while removed:
        removed = False
        for index in indices[::-1]:
            if index not in greedy:
                continue
            attempt = [item for item in greedy if item != index]
            queries.append(attempt)
            if by_kept[tuple(attempt)]:
                greedy = attempt
                removed = True
    same(row["greedy_indices"], greedy, "Reverse greedy witness")
    same(row["greedy_predicate_queries"], queries, "Full reverse greedy query path")


def recount_summary(cases, noops, witnesses):
    complete = [
        row
        for row in cases
        if row["status"] == "complete"
        and all(
            grade["status"] == "complete" for arm in ARMS for grade in row["arms"][arm]
        )
    ]
    expected_cases = {
        (filename, index, 0)
        for filename in FILES
        for index in range(50 if filename.endswith("airline.json") else 115)
    }
    engineering = {
        "cohort_exact": len(cases) == 330
        and {tuple(row["case"]) for row in cases} == expected_cases,
        "complete_episodes": len(complete),
        "integrity_error_cases": len(cases) - len(complete),
    }
    for arm in ("pure", "fresh", "restore"):
        engineering[f"{arm}_graph_mutations"] = sum(
            any(not grade["graph_unchanged"] for grade in row["arms"][arm])
            for row in complete
        )
        engineering[f"{arm}_nonrepeatable"] = sum(
            len({encoded(grade["result"]) for grade in row["arms"][arm]}) > 1
            for row in complete
        )
    for arm in ("pure", "restore"):
        engineering[f"{arm}_vs_fresh_mismatches"] = sum(
            row["arms"][arm][0]["result"]["reward"]
            != row["arms"]["fresh"][0]["result"]["reward"]
            for row in complete
        )
    failures = sum(
        value
        for name, value in engineering.items()
        if name not in {"cohort_exact", "complete_episodes", "integrity_error_cases"}
    )
    engineering["status"] = (
        "inconclusive"
        if engineering["integrity_error_cases"] or not engineering["cohort_exact"]
        else "missed"
        if failures
        else "met"
    )
    native = {
        "graph_mutation_cases": sum(
            any(not grade["graph_unchanged"] for grade in row["arms"]["native"])
            for row in complete
        ),
        "changed_first_to_later_reward": sum(
            len({grade["result"]["reward"] for grade in row["arms"]["native"]}) > 1
            for row in complete
        ),
        "component_value_mutations": {
            component: sum(
                any(
                    grade["before"][component] != grade["after"][component]
                    for grade in row["arms"]["native"]
                )
                for row in complete
            )
            for component in HASH_FIELDS
        },
    }
    valid_noops = [
        row
        for row in noops
        if row["status"] == "complete"
        and all(
            grade["status"] == "complete" for arm in ARMS for grade in row["arms"][arm]
        )
    ]
    valid_witnesses = [row for row in witnesses if row["status"] == "complete"]
    strata = []
    for domain in ("airline", "retail"):
        for agent in ("gpt-4o", "sonnet-35-new"):
            group = [
                row
                for row in complete
                if row["domain"] == domain and row["case"][0].startswith(agent)
            ]
            strata.append(
                {
                    "domain": domain,
                    "agent": agent,
                    "complete_episodes": len(group),
                    "native_graph_mutations": sum(
                        any(
                            not grade["graph_unchanged"]
                            for grade in row["arms"]["native"]
                        )
                        for row in group
                    ),
                    "native_reward_changes": sum(
                        len(
                            {
                                grade["result"]["reward"]
                                for grade in row["arms"]["native"]
                            }
                        )
                        > 1
                        for row in group
                    ),
                }
            )
    return {
        "schema": "verdict-scope/summary-v1",
        "counts": {
            "episodes": len(cases),
            "noops": len(noops),
            "explanations": len(witnesses),
            "subsets": sum(len(row.get("subsets", [])) for row in witnesses),
        },
        "engineering": engineering,
        "native": native,
        "noops": {
            "complete": len(valid_noops),
            "integrity_error_cases": len(noops) - len(valid_noops),
            "native_first_pass": sum(
                row["arms"]["native"][0]["result"]["reward"] == 1 for row in valid_noops
            ),
            "pure_pass": sum(
                row["arms"]["pure"][0]["result"]["reward"] == 1 for row in valid_noops
            ),
        },
        "witness": {
            "complete": len(valid_witnesses),
            "integrity_error_cases": len(witnesses) - len(valid_witnesses),
            "full_total_writes": sum(
                len(row["all_write_indices"]) for row in valid_witnesses
            ),
            "exact_total_writes": sum(
                len(row["minimum_indices"]) for row in valid_witnesses
            ),
            "greedy_total_writes": sum(
                len(row["greedy_indices"]) for row in valid_witnesses
            ),
            "exact_smaller_than_greedy": sum(
                len(row["minimum_indices"]) < len(row["greedy_indices"])
                for row in valid_witnesses
            ),
            "errorful_subsets": sum(
                bool(subset["errors"])
                for row in valid_witnesses
                for subset in row["subsets"]
            ),
            "zero_write_witnesses": sum(
                not row["minimum_indices"] for row in valid_witnesses
            ),
        },
        "strata": strata,
    }


def graph_signature(root):
    seen = {}

    def reference(value):
        if type(value) in (str, bytes, int, float, bool, type(None)):
            return (type(value).__name__, value)
        if isinstance(
            value,
            (types.FunctionType, types.BuiltinFunctionType, types.ModuleType, type),
        ):
            return ("shared-source", id(value))
        pointer = id(value)
        if pointer in seen:
            return ("reference", pointer)
        seen[pointer] = None
        if type(value) is dict:
            representation = (
                "dictionary",
                tuple((reference(key), reference(item)) for key, item in value.items()),
            )
        elif type(value) in (list, tuple):
            representation = (
                type(value).__name__,
                tuple(reference(item) for item in value),
            )
        elif type(value) in (set, frozenset):
            representation = (
                type(value).__name__,
                frozenset(reference(item) for item in value),
            )
        else:
            fields = []
            if hasattr(value, "__dict__"):
                fields.append(("__dict__", reference(value.__dict__)))
            for cls in type(value).__mro__:
                slots = cls.__dict__.get("__slots__", ())
                slots = (slots,) if type(slots) is str else slots
                for name in slots:
                    if name in {"__dict__", "__weakref__"}:
                        continue
                    if name.startswith("__") and not name.endswith("__"):
                        name = f"_{cls.__name__.lstrip('_')}{name}"
                    fields.append(
                        (
                            f"{cls.__name__}:{name}",
                            reference(getattr(value, name))
                            if hasattr(value, name)
                            else ("absent",),
                        )
                    )
            require(fields, "Unknown native graph object")
            representation = ("object", tuple(fields))
        seen[pointer] = representation
        return ("reference", pointer)

    reference(root)
    return seen


def native_hash(value):
    def flatten(item):
        if type(item) is dict:
            return tuple((key, flatten(item[key])) for key in sorted(item))
        if type(item) is list:
            return tuple(flatten(child) for child in item)
        if type(item) is set:
            return tuple(sorted(flatten(child) for child in item))
        return item

    return hashlib.sha256(str(flatten(value)).encode()).hexdigest()


class IndependentUser:
    def __init__(self):
        self.messages = []

    def step(self, content):
        self.messages.append(content)
        return "offline recorded response event"

    def get_total_cost(self):
        return 0.0


class NativeOracle:
    def __init__(self, native, manifest, environment):
        verify_native_files(native, manifest)
        import pydantic
        import os

        require(
            os.environ.get("PYTHONHASHSEED") == "0",
            "Native replay requires PYTHONHASHSEED=0",
        )
        require(
            platform.python_version() == environment["python"]
            and pydantic.__version__ == environment["pydantic"],
            "Native replay environment differs from freeze",
        )
        for name, module in list(sys.modules.items()):
            if name == "tau_bench" or name.startswith("tau_bench."):
                location = getattr(module, "__file__", None)
                require(
                    location is not None
                    and Path(location).resolve().is_relative_to(native.resolve()),
                    "A different native module is already loaded",
                )
        self.native = native
        self.provider_attempts = 0
        self.initial_cache = {}

        def forbidden(*args, **kwargs):
            self.provider_attempts += 1
            raise RuntimeError("Independent checker forbids provider calls")

        stub = types.ModuleType("litellm")
        stub.completion = forbidden
        sys.modules["litellm"] = stub
        sys.path.insert(0, str(native))
        self.Env = importlib.import_module("tau_bench.envs.base").Env
        require(
            importlib.import_module("tau_bench.envs.user").completion is forbidden,
            "A previously imported provider function escaped the checker stub",
        )
        native_types = importlib.import_module("tau_bench.types")
        self.Action, self.Task = native_types.Action, native_types.Task
        self.tools = {
            domain: importlib.import_module(f"tau_bench.envs.{domain}.tools").ALL_TOOLS
            for domain in ("retail", "airline")
        }

    def starting_data(self, domain):
        if domain not in self.initial_cache:
            names = (
                ("orders", "products", "users")
                if domain == "retail"
                else ("flights", "reservations", "users")
            )
            self.initial_cache[domain] = {
                name: read_json(
                    self.native / f"tau_bench/envs/{domain}/data/{name}.json"
                )
                for name in names
            }
        return deepcopy(self.initial_cache[domain])

    def make(self, domain, selected_task):
        env = self.Env.__new__(self.Env)
        env.data_load_func = lambda: self.starting_data(domain)
        env.data = env.data_load_func()
        env.task = self.Task.model_validate(deepcopy(selected_task), strict=True)
        env.tools_map = {
            tool.get_info()["function"]["name"]: tool for tool in self.tools[domain]
        }
        env.terminate_tools = ["transfer_to_human_agents"]
        env.actions = []
        env.user = IndependentUser()
        return env

    def execute(self, env, actions, kept=None, writes=(), output=None):
        output = [] if output is None else output
        for index in range(len(actions)):
            record = actions[index]
            if kept is not None and record["name"] in writes and index not in kept:
                continue
            converted = self.Action.model_validate(deepcopy(record), strict=True)
            env.actions.append(converted)
            before = identity(env.data)
            if converted.name == "respond":
                observation = env.user.step(converted.kwargs["content"])
                status = "response"
            elif converted.name not in env.tools_map:
                observation = f"Unknown action {converted.name}"
                status = "unknown_action"
            else:
                try:
                    observation = env.tools_map[converted.name].invoke(
                        data=env.data, **converted.kwargs
                    )
                except Exception as exception:
                    observation = f"Error: {exception}"
                    status = "native_exception"
                else:
                    if type(observation) is not str:
                        raise TypeError(
                            "A native tool returned a non-string observation"
                        )
                    status = (
                        "native_error_string"
                        if observation.startswith("Error:")
                        else "native_ok"
                    )
            output.append(
                {
                    "index": index,
                    "name": converted.name,
                    "status": status,
                    "observation": observation,
                    "state_before": before,
                    "state_after": identity(env.data),
                    "action_after": deepcopy(converted.model_dump()),
                }
            )
            if converted.name == "transfer_to_human_agents":
                break
        return output

    def receipt(self, env, domain):
        selected_task = deepcopy(env.task.model_dump())
        actions = [item.model_dump() for item in env.actions]
        goal = self.make(domain, selected_task)
        goal_actions = [
            item
            for item in selected_task["actions"]
            if item["name"] != "transfer_to_human_agents"
        ]
        goal_events = self.execute(goal, goal_actions)
        outputs = responses_output(actions, selected_task["outputs"])
        matches = encoded(env.data) == encoded(goal.data)
        return {
            "schema": "verdict-scope/receipt-v1",
            "domain": domain,
            "input_sha256": identity(
                {"task": selected_task, "actions": actions, "candidate": env.data}
            ),
            "task_sha256": identity(selected_task),
            "actions_sha256": identity(actions),
            "candidate_sha256": identity(env.data),
            "goal_sha256": identity(goal.data),
            "state_equal": matches,
            "outputs": outputs,
            "reward": float(matches and all(outputs.values())),
            "goal_events": goal_events,
        }

    def hashes(self, env):
        return {
            "data": identity(env.data),
            "task": identity(env.task.model_dump()),
            "actions": identity([item.model_dump() for item in env.actions]),
            "user_messages": identity(env.user.messages),
        }

    def grade(self, caller, operation):
        before, graph = self.hashes(caller), graph_signature(caller)
        try:
            value = operation()
            result = deepcopy(value if type(value) is dict else value.model_dump())
            encoded(result)
            status, error = "complete", None
        except Exception as exception:
            result = None
            status, error = (
                "error",
                {"type": type(exception).__name__, "message": str(exception)},
            )
        return {
            "status": status,
            "result": result,
            "before": before,
            "after": self.hashes(caller),
            "graph_unchanged": graph == graph_signature(caller),
            "error": error,
        }

    def case(self, prepared, noop=False):
        events = []
        header = {"case": case_identifier(prepared, noop), "domain": prepared["domain"]}
        try:
            env = self.make(prepared["domain"], prepared["task"])
            if not noop:
                self.execute(env, prepared["actions"], output=events)
            candidate = {
                "state_sha256": identity(env.data),
                "native_state_sha256": native_hash(env.data),
                "task_sha256": identity(env.task.model_dump()),
                "actions_sha256": identity([item.model_dump() for item in env.actions]),
            }
            arms = {}
            for arm in ARMS:
                caller = deepcopy(env)
                rows = []
                for _ in range(1 if noop else 3):
                    if arm == "native":
                        operation = caller.calculate_reward
                    elif arm in {"fresh", "restore"}:
                        # A correct in-place restore must equal this isolated native oracle.
                        def operation():
                            return deepcopy(caller).calculate_reward()

                    else:

                        def operation():
                            return self.receipt(caller, prepared["domain"])

                    rows.append(self.grade(caller, operation))
                arms[arm] = rows
            return {
                **header,
                "status": "complete",
                "error": None,
                "termination": "scripted_noop" if noop else prepared["termination"],
                "candidate": candidate,
                "replay_events": events,
                "arms": arms,
            }
        except Exception as exception:
            return {
                **header,
                "status": "integrity_error",
                "error": {"type": type(exception).__name__, "message": str(exception)},
                "replay_events": events,
            }

    def witness(self, prepared):
        header = {"case": case_identifier(prepared), "domain": prepared["domain"]}
        try:
            env = self.make(prepared["domain"], prepared["task"])
            self.execute(env, prepared["actions"])
            target = identity(env.data)
            indices = [
                index
                for index, item in enumerate(prepared["actions"])
                if item["name"] in WRITE_TOOLS[prepared["domain"]]
            ]
            subsets = []
            for count in range(len(indices) + 1):
                for kept in combinations(indices, count):
                    env = self.make(prepared["domain"], prepared["task"])
                    events = self.execute(
                        env,
                        prepared["actions"],
                        set(kept),
                        WRITE_TOOLS[prepared["domain"]],
                    )
                    state = identity(env.data)
                    subsets.append(
                        {
                            "kept": list(kept),
                            "state_sha256": state,
                            "state_equal": state == target,
                            "replay_events": events,
                            "errors": [
                                event
                                for event in events
                                if event["status"] in ERROR_STATUSES
                            ],
                        }
                    )
            matches = {tuple(row["kept"]): row["state_equal"] for row in subsets}
            require(
                matches[tuple(indices)],
                "The complete saved write trace does not reconstruct its own target",
            )
            minimum = sorted(
                (kept for kept, matched in matches.items() if matched),
                key=lambda kept: (len(kept), kept),
            )[0]
            greedy = tuple(indices)
            queries = [list(greedy)]
            removed = True
            while removed:
                removed = False
                for index in reversed(indices):
                    if index not in greedy:
                        continue
                    proposed = tuple(item for item in greedy if item != index)
                    queries.append(list(proposed))
                    if matches[proposed]:
                        greedy, removed = proposed, True
            return {
                **header,
                "status": "complete",
                "error": None,
                "target_sha256": target,
                "write_indices": indices,
                "target_replay_count": 1,
                "all_write_indices": indices,
                "minimum_indices": list(minimum),
                "greedy_indices": list(greedy),
                "subsets": subsets,
                "exhaustive_subsets": 2 ** len(indices),
                "distinct_native_replays": 2 ** len(indices),
                "greedy_predicate_queries": queries,
                "errorful_subsets_allowed": "State-only equality; all errors retained",
            }
        except Exception as exception:
            return {
                **header,
                "status": "integrity_error",
                "error": {"type": type(exception).__name__, "message": str(exception)},
            }


def select_explanations(prepared):
    selected = []
    for filename in FILES:
        eligible = []
        for record in prepared:
            if record["file"] != filename:
                continue
            count = sum(
                item["name"] in WRITE_TOOLS[record["domain"]]
                for item in record["actions"]
            )
            if 3 <= count <= 6:
                order = hashlib.sha256(
                    f"verdict-scope-v1|{filename}|{record['task_id']}|0".encode()
                ).hexdigest()
                eligible.append(
                    (order, record["file"], record["task_id"], record["trial"], record)
                )
        eligible.sort(key=lambda item: item[:4])
        require(len(eligible) >= 4, "Missing structurally eligible explanation")
        selected.extend(item[-1] for item in eligible[:4])
    return selected


def check_prepared(prepared, noops, cohort):
    expected = [
        [filename, index, 0]
        for filename in FILES
        for index in range(50 if filename.endswith("airline.json") else 115)
    ]
    same(
        [case_identifier(row) for row in prepared],
        expected,
        "All330 prepared episode IDs and order",
    )
    same(
        [case_identifier(row, True) for row in noops],
        [
            [domain, index]
            for domain in ("retail", "airline")
            for index in range(115 if domain == "retail" else 50)
        ],
        "All165 prepared task IDs and order",
    )
    for record in prepared:
        require(
            record["domain"] == record["file"].removesuffix(".json").rsplit("-", 1)[1],
            "Prepared domain does not match file",
        )
        task(record["task"])
        require(
            type(record["actions"]) is list and len(record["actions"]) <= 30,
            "Prepared action bound changed",
        )
        for item in record["actions"]:
            action(item)
        require(
            record["termination"]
            in {"saved_trace_end", "saved_user_stop", "agent_step_limit", "transfer"},
            "Unknown prepared termination",
        )
        require(
            record["write_calls"]
            == sum(
                item["name"] in WRITE_TOOLS[record["domain"]]
                for item in record["actions"]
            ),
            "Prepared write count changed",
        )
    for record in noops:
        task(record["task"])
    expected_metadata = [
        {
            key: row[key]
            for key in (
                "file",
                "domain",
                "task_id",
                "trial",
                "write_calls",
                "input_order_sha256",
                "active_task_mismatch_fields",
            )
        }
        for row in prepared
    ]
    same(cohort["primary_cases"], expected_metadata, "Prepared primary cohort metadata")
    selected = select_explanations(prepared)
    explanation_metadata = [
        {
            key: row[key]
            for key in (
                "file",
                "domain",
                "task_id",
                "trial",
                "write_calls",
                "input_order_sha256",
                "active_task_mismatch_fields",
            )
        }
        | {"exhaustive_subsets": 2 ** row["write_calls"]}
        for row in selected
    ]
    same(
        cohort["explanation_cases"],
        explanation_metadata,
        "Pre-score explanation selection",
    )
    require(
        cohort["primary_cases_count"] == 330
        and cohort["explanation_cases_count"] == 16
        and cohort["exhaustive_subset_total"] == 184,
        "Fixed cohort denominators changed",
    )
    require(
        sum(2 ** row["write_calls"] for row in selected) == 184,
        "Actual structural subset count changed",
    )
    same(
        cohort["state_mutating_tools"],
        {key: list(value) for key, value in WRITE_TOOLS.items()},
        "Prespecified write tools",
    )
    return selected


def check_saved(prepared, noop_inputs, cohort, cases, noops, witnesses, summary):
    selected = check_prepared(prepared, noop_inputs, cohort)
    require(
        len(cases) == 330 and len(noops) == 165 and len(witnesses) == 16,
        "Saved fixed cohort coverage changed",
    )
    for recorded, source in zip(cases, prepared):
        check_case(recorded, source)
    for recorded, source in zip(noops, noop_inputs):
        check_case(recorded, source, True)
    for recorded, source in zip(witnesses, selected):
        check_witness(recorded, source)
    same(
        summary,
        recount_summary(cases, noops, witnesses),
        "Every summary count and engineering status",
    )
    return selected


def check_execution(root, frozen, freeze_sha):
    started = read_json(root / "results/started.json")
    keys(
        started,
        (
            "schema",
            "freeze_sha256",
            "python",
            "pydantic",
            "python_hash_seed",
            "provider_calls_permitted",
        ),
        "started receipt",
    )
    require(
        started["schema"] == "verdict-scope/started-v1"
        and started["freeze_sha256"] == freeze_sha,
        "Started receipt freeze identity changed",
    )
    require(
        started["python"] == frozen["environment"]["python"]
        and started["pydantic"] == frozen["environment"]["pydantic"],
        "Started runtime differs from freeze",
    )
    require(
        started["python_hash_seed"] == "0"
        and started["provider_calls_permitted"] is False,
        "Started seed/provider contract changed",
    )
    execution = read_json(root / "results/execution.json")
    keys(
        execution,
        (
            "schema",
            "freeze_sha256",
            "source_revision",
            "shared_machine_seconds",
            "provider_attempts",
            "artifacts",
        ),
        "execution receipt",
    )
    require(
        execution["schema"] == "verdict-scope/execution-v1"
        and execution["freeze_sha256"] == freeze_sha
        and execution["source_revision"] == REVISION,
        "Execution source/freeze identity changed",
    )
    seconds = execution["shared_machine_seconds"]
    require(
        type(seconds) in (float, int) and math.isfinite(seconds) and seconds >= 0,
        "Invalid shared-machine duration",
    )
    require(
        type(execution["provider_attempts"]) is int
        and execution["provider_attempts"] == 0,
        "Provider attempt occurred",
    )
    expected = [
        "results/started.json",
        "results/cases.jsonl.gz",
        "results/noops.jsonl.gz",
        "results/witnesses.json",
        "results/summary.json",
    ]
    keys(execution["artifacts"], expected, "execution-bound artifacts")
    for name in expected:
        hash_value(execution["artifacts"][name])
        require(
            sha_file(root / name) == execution["artifacts"][name],
            "Execution-bound output changed",
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--require-native",
        action="store_true",
        help="Require source reconstruction and fresh actual native replay of every fixed case/subset",
    )
    parser.add_argument("--output", default="results/validation.json")
    args = parser.parse_args()
    frozen, freeze_sha = verify_freeze(ROOT)
    check_execution(ROOT, frozen, freeze_sha)
    prepared = read_json(ROOT / "data/cases.json")
    noop_inputs = read_json(ROOT / "data/tasks.json")
    cohort = read_json(ROOT / "results/cohort.json")
    cases = read_stream(ROOT / "results/cases.jsonl.gz")
    noops = read_stream(ROOT / "results/noops.jsonl.gz")
    witnesses = read_json(ROOT / "results/witnesses.json")
    summary = read_json(ROOT / "results/summary.json")
    selected = check_saved(
        prepared, noop_inputs, cohort, cases, noops, witnesses, summary
    )
    native = ROOT / "source/tau-native" / f"tau-bench-{REVISION}"
    source_available = native.is_dir()
    source_reconstructed = False
    if source_available:
        manifest = read_json(ROOT / "results/native-manifest.json")
        verify_native_files(native, manifest)
        expected_cases, expected_tasks, expected_selected = reconstruct_inputs(native)
        same(prepared, expected_cases, "Raw-source prepared episodes")
        same(noop_inputs, expected_tasks, "Raw-source active tasks")
        same(selected, expected_selected, "Raw-source explanation selection")
        source_reconstructed = True
    native_recomputed = False
    if args.require_native:
        require(
            source_available,
            "Native gate requires the complete pinned licensed sources",
        )
        oracle = NativeOracle(native, manifest, frozen["environment"])
        for recorded, source in zip(cases, prepared):
            same(
                recorded,
                oracle.case(source),
                "Fresh independent native episode replay and all 12 grades",
            )
        for recorded, source in zip(noops, noop_inputs):
            same(
                recorded,
                oracle.case(source, True),
                "Fresh independent native no-op replay and all 4 grades",
            )
        for recorded, source in zip(witnesses, selected):
            same(
                recorded,
                oracle.witness(source),
                "Fresh independent native explanation/subsets",
            )
        require(oracle.provider_attempts == 0, "A provider invocation was attempted")
        verify_native_files(native, manifest)
        native_recomputed = True
    names = [
        "results/freeze.json",
        "data/cases.json",
        "data/tasks.json",
        "results/cohort.json",
        "results/native-manifest.json",
        "results/cases.jsonl.gz",
        "results/noops.jsonl.gz",
        "results/witnesses.json",
        "results/summary.json",
        "results/started.json",
        "results/execution.json",
    ]
    for name, expected in frozen["files"].items():
        require(
            sha_file(safe_path(ROOT, name)) == expected,
            "Frozen bytes changed during validation",
        )
    require(
        sha_file(ROOT / "results/freeze.json") == freeze_sha,
        "Freeze changed during validation",
    )
    check_execution(ROOT, frozen, freeze_sha)
    report = {
        "schema": "verdict-scope/independent-validation-v1",
        "passed": True,
        "source_reconstructed": source_reconstructed,
        "native_recomputed": native_recomputed,
        "freeze_sha256": freeze_sha,
        "checker_sha256": sha_file(Path(__file__)),
        "artifact_sha256": {name: sha_file(ROOT / name) for name in names},
        "counts": {
            "episodes": len(cases),
            "noops": len(noops),
            "explanations": len(witnesses),
            "subsets_checked": sum(len(row.get("subsets", [])) for row in witnesses),
        },
        "engineering_status": summary["engineering"]["status"],
        "limitations": [
            "Outside-alias restoration is covered by separate authored fixtures; public component hashes alone do not prove alias identity"
        ]
        + (
            []
            if native_recomputed
            else [
                "Fresh native execution was skipped; hash-only records do not prove actual candidate/goal state truth, native grading effects or argument-alias effects"
            ]
        ),
        "native_oracle_scope": "Direct native tool/grader bodies; restore results checked against an equivalent fresh isolated native oracle, with original caller observed unchanged",
    }
    destination = safe_path(ROOT, args.output)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("x") as stream:
        json.dump(report, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
