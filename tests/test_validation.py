"""Authored fixtures only; no released cases, provider calls or model execution."""

from copy import deepcopy
import ast
import hashlib
import importlib.util
from itertools import combinations
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest

from scripts import check_results as check


def prepared_fixture():
    return {
        "file": "gpt-4o-retail.json",
        "domain": "retail",
        "task_id": 0,
        "trial": 0,
        "task": {
            "user_id": "authored",
            "instruction": "Authored fixture only",
            "actions": [],
            "outputs": [],
        },
        "actions": [],
        "termination": "saved_trace_end",
    }


def complete_fixture():
    source = prepared_fixture()
    state = {"items": []}
    candidate = {
        "state_sha256": check.identity(state),
        "native_state_sha256": check.native_hash(state),
        "task_sha256": check.identity(source["task"]),
        "actions_sha256": check.identity([]),
    }
    before = {
        "data": candidate["state_sha256"],
        "task": candidate["task_sha256"],
        "actions": candidate["actions_sha256"],
        "user_messages": check.identity([]),
    }
    native = {
        "reward": 1.0,
        "info": {"r_actions": True, "gt_data_hash": candidate["native_state_sha256"]},
        "actions": [],
    }
    pure = {
        "schema": "verdict-scope/receipt-v1",
        "domain": "retail",
        "input_sha256": check.identity(
            {"task": source["task"], "actions": [], "candidate": state}
        ),
        "task_sha256": candidate["task_sha256"],
        "actions_sha256": candidate["actions_sha256"],
        "candidate_sha256": candidate["state_sha256"],
        "goal_sha256": candidate["state_sha256"],
        "state_equal": True,
        "outputs": {},
        "reward": 1.0,
        "goal_events": [],
    }
    arms = {}
    for arm in check.ARMS:
        value = pure if arm == "pure" else native
        arms[arm] = [
            {
                "status": "complete",
                "result": deepcopy(value),
                "before": deepcopy(before),
                "after": deepcopy(before),
                "graph_unchanged": True,
                "error": None,
            }
            for _ in range(3)
        ]
    return source, {
        "case": [source["file"], 0, 0],
        "domain": "retail",
        "status": "complete",
        "error": None,
        "termination": source["termination"],
        "candidate": candidate,
        "replay_events": [],
        "arms": arms,
    }


def witness_fixture(good=None):
    source = prepared_fixture()
    source["actions"] = [
        {"name": "modify_user_address", "kwargs": {"value": index}}
        for index in range(3)
    ]
    good = {(0, 1, 2), (0, 1), (2,)} if good is None else good
    target = check.identity({"state": "target"})
    subsets = []
    for size in range(4):
        for kept in combinations(range(3), size):
            final = target if kept in good else check.identity({"kept": list(kept)})
            events = []
            before = check.identity({"state": "initial"})
            for offset, index in enumerate(kept):
                after = (
                    final
                    if offset == len(kept) - 1
                    else check.identity({"at": index, "kept": list(kept)})
                )
                error = kept == (2,)
                events.append(
                    {
                        "index": index,
                        "name": source["actions"][index]["name"],
                        "status": "native_exception" if error else "native_ok",
                        "observation": "Error: authored partial mutation"
                        if error
                        else "done",
                        "state_before": before,
                        "state_after": after,
                        "action_after": deepcopy(source["actions"][index]),
                    }
                )
                before = after
            subsets.append(
                {
                    "kept": list(kept),
                    "state_sha256": final,
                    "state_equal": kept in good,
                    "replay_events": events,
                    "errors": [
                        event
                        for event in events
                        if event["status"] == "native_exception"
                    ],
                }
            )
    greedy = [0, 1, 2]
    queries = [list(greedy)]
    while True:
        changed = False
        for index in (2, 1, 0):
            if index in greedy:
                attempt = [item for item in greedy if item != index]
                queries.append(attempt)
                if tuple(attempt) in good:
                    greedy, changed = attempt, True
        if not changed:
            break
    optimum = min(good, key=lambda kept: (len(kept), kept))
    row = {
        "case": [source["file"], 0, 0],
        "domain": "retail",
        "status": "complete",
        "error": None,
        "target_sha256": target,
        "write_indices": [0, 1, 2],
        "target_replay_count": 1,
        "all_write_indices": [0, 1, 2],
        "minimum_indices": list(optimum),
        "greedy_indices": greedy,
        "subsets": subsets,
        "exhaustive_subsets": 8,
        "distinct_native_replays": 8,
        "greedy_predicate_queries": queries,
        "errorful_subsets_allowed": "State-only equality; all errors retained",
    }
    return source, row


def cohort_fixture():
    prepared = []
    eligible_number = 0
    for filename in check.FILES:
        domain = filename.removesuffix(".json").rsplit("-", 1)[1]
        for task_id in range(50 if domain == "airline" else 115):
            count = (4 if eligible_number < 7 else 3) if task_id < 4 else 0
            if task_id < 4:
                eligible_number += 1
            source = prepared_fixture()
            source.update(
                {
                    "file": filename,
                    "domain": domain,
                    "task_id": task_id,
                    "trial": 0,
                    "write_calls": count,
                    "input_order_sha256": hashlib.sha256(
                        f"verdict-scope-v1|{filename}|{task_id}|0".encode()
                    ).hexdigest(),
                    "active_task_mismatch_fields": [],
                }
            )
            source["actions"] = [
                {"name": check.WRITE_TOOLS[domain][0], "kwargs": {"index": index}}
                for index in range(count)
            ]
            prepared.append(source)
    noops = [
        {
            "domain": domain,
            "task_id": index,
            "task": deepcopy(prepared_fixture()["task"]),
        }
        for domain in ("retail", "airline")
        for index in range(115 if domain == "retail" else 50)
    ]
    fields = (
        "file",
        "domain",
        "task_id",
        "trial",
        "write_calls",
        "input_order_sha256",
        "active_task_mismatch_fields",
    )
    primary = [{name: row[name] for name in fields} for row in prepared]
    selected = check.select_explanations(prepared)
    cohort = {
        "primary_cases": primary,
        "explanation_cases": [
            {name: row[name] for name in fields}
            | {"exhaustive_subsets": 2 ** row["write_calls"]}
            for row in selected
        ],
        "primary_cases_count": 330,
        "explanation_cases_count": 16,
        "exhaustive_subset_total": 184,
        "state_mutating_tools": {
            key: list(value) for key, value in check.WRITE_TOOLS.items()
        },
    }
    return prepared, noops, cohort


class AuthoredAction:
    @classmethod
    def model_validate(cls, value, strict):
        instance = cls()
        instance.name = value["name"]
        instance.kwargs = deepcopy(value["kwargs"])
        return instance

    def model_dump(self):
        return {"name": self.name, "kwargs": deepcopy(self.kwargs)}


class AuthoredTask:
    @classmethod
    def model_validate(cls, value, strict):
        instance = cls()
        instance.user_id = value["user_id"]
        instance.instruction = value["instruction"]
        instance.outputs = deepcopy(value["outputs"])
        instance.actions = [
            AuthoredAction.model_validate(item, True) for item in value["actions"]
        ]
        return instance

    def model_dump(self):
        return {
            "user_id": self.user_id,
            "instruction": self.instruction,
            "outputs": list(self.outputs),
            "actions": [item.model_dump() for item in self.actions],
        }


class AuthoredSetTool:
    @staticmethod
    def get_info():
        return {"function": {"name": "set_authored"}}

    @staticmethod
    def invoke(data, value):
        data["value"] = value
        return "authored value set"


class AuthoredPartialTool:
    @staticmethod
    def get_info():
        return {"function": {"name": "authored_partial"}}

    @staticmethod
    def invoke(data):
        data["value"] = 99
        raise ValueError("authored partial mutation")


class AuthoredWriteTool(AuthoredSetTool):
    @staticmethod
    def get_info():
        return {"function": {"name": "modify_user_address"}}


class AuthoredEnv:
    def calculate_reward(self):
        before = check.native_hash(self.data)
        self.data = self.data_load_func()
        for item in self.task.actions:
            self.actions.append(item)
            self.tools_map[item.name].invoke(self.data, **item.kwargs)
        matches = before == check.native_hash(self.data)
        result = {
            "reward": float(matches),
            "info": {
                "r_actions": matches,
                "gt_data_hash": check.native_hash(self.data),
            },
            "actions": [item.model_dump() for item in self.task.actions],
        }
        return SimpleNamespace(model_dump=lambda: deepcopy(result))


class AuthoredOracle(check.NativeOracle):
    def __init__(self):
        self.Env = AuthoredEnv
        self.Task = AuthoredTask
        self.Action = AuthoredAction
        self.tools = {
            "retail": [AuthoredSetTool, AuthoredPartialTool, AuthoredWriteTool]
        }
        self.initial_cache = {"retail": {"value": 0}}
        self.provider_attempts = 0


class IndependentValidationTests(unittest.TestCase):
    def test_task_metadata_projection_and_unknown_field_rejection(self):
        expression = "Task(user_id='authored', instruction='fixture', actions=[Action(name='authored_tool', kwargs={'x': 1})], outputs=['expected'], annotator='metadata only')"
        projected = check.ast_value(ast.parse(expression, mode="eval").body)
        self.assertEqual(
            projected,
            {
                "user_id": "authored",
                "instruction": "fixture",
                "actions": [{"name": "authored_tool", "kwargs": {"x": 1}}],
                "outputs": ["expected"],
            },
        )
        for expression in [
            "Task(user_id='authored', instruction='fixture', actions=[], outputs=[], unknown='not allowed')",
            "Task(user_id='authored', actions=[], outputs=[], annotator='metadata')",
            "Action(name='authored', kwargs={}, annotator='not an Action field')",
            "Task(user_id='authored', instruction='fixture', actions=[], outputs=[], annotator='first', annotator='duplicate')",
        ]:
            with self.subTest(expression=expression), self.assertRaises(ValueError):
                check.ast_value(ast.parse(expression, mode="eval").body)

    def test_authored_annotator_projection_matches_pinned_native_task_dump(self):
        native = check.ROOT / "source/tau-native" / f"tau-bench-{check.REVISION}"
        if not native.is_dir():
            self.skipTest(
                "Pinned native sources absent; constructor-equivalence fixture skipped"
            )
        check.verify_native_files(
            native, check.read_json(check.ROOT / "results/native-manifest.json")
        )
        specification = importlib.util.spec_from_file_location(
            "authored_native_types", native / "tau_bench/types.py"
        )
        module = importlib.util.module_from_spec(specification)
        specification.loader.exec_module(module)
        self.assertTrue(
            Path(module.__file__).resolve().is_relative_to(native.resolve())
        )
        value = {
            "user_id": "authored",
            "instruction": "Authored constructor fixture",
            "actions": [],
            "outputs": [],
            "annotator": "Authored metadata fixture",
        }
        native_dump = module.Task.model_validate(value, strict=True).model_dump()
        declaration = (
            "Task(" + ", ".join(f"{key}={item!r}" for key, item in value.items()) + ")"
        )
        self.assertEqual(
            check.ast_value(ast.parse(declaration, mode="eval").body), native_dump
        )
        self.assertNotIn("annotator", native_dump)

    def test_authored_oracle_exhaustive_subset_replay(self):
        source = prepared_fixture()
        source["actions"] = [
            {"name": "modify_user_address", "kwargs": {"value": value}}
            for value in (1, 2, 3)
        ]
        oracle = AuthoredOracle()
        row = oracle.witness(source)
        check.check_witness(row, source)
        self.assertEqual(row["minimum_indices"], [2])
        self.assertEqual(row["greedy_indices"], [2])
        self.assertEqual(len(row["subsets"]), 8)
        self.assertEqual(row["target_replay_count"], 1)

    def test_authored_oracle_exercises_native_reuse_and_strong_control_parity(self):
        source = prepared_fixture()
        source["task"]["actions"] = [{"name": "set_authored", "kwargs": {"value": 1}}]
        oracle = AuthoredOracle()
        row = oracle.case(source)
        check.check_case(row, source)
        self.assertEqual(
            [grade["result"]["reward"] for grade in row["arms"]["native"]],
            [0.0, 1.0, 1.0],
        )
        for arm in ("fresh", "restore", "pure"):
            self.assertEqual(
                [grade["result"]["reward"] for grade in row["arms"][arm]],
                [0.0, 0.0, 0.0],
            )
            self.assertTrue(all(grade["graph_unchanged"] for grade in row["arms"][arm]))
        self.assertTrue(
            all(not grade["graph_unchanged"] for grade in row["arms"]["native"])
        )
        self.assertEqual(oracle.provider_attempts, 0)

    def test_authored_oracle_retains_tool_exception_and_partial_state(self):
        source = prepared_fixture()
        source["actions"] = [
            {"name": "authored_partial", "kwargs": {}},
            {"name": "unknown_authored", "kwargs": {}},
        ]
        oracle = AuthoredOracle()
        env = oracle.make("retail", source["task"])
        events = oracle.execute(env, source["actions"])
        self.assertEqual(
            [event["status"] for event in events],
            ["native_exception", "unknown_action"],
        )
        self.assertEqual(env.data, {"value": 99})
        self.assertEqual(events[0]["observation"], "Error: authored partial mutation")
        self.assertNotEqual(events[0]["state_before"], events[0]["state_after"])

    def test_typed_hash_and_strict_json_boundaries(self):
        values = [True, 1, 1.0, 0.0, -0.0, {"a": 1}, [["a", 1]]]
        self.assertEqual(len({check.identity(value) for value in values}), len(values))
        for text in [
            '{"a":1,"a":2}',
            '{"a":{"b":1,"b":2}}',
            "NaN",
            "Infinity",
            "1e999",
            "{} {}",
            '"\\ud800"',
        ]:
            with self.subTest(text=text), self.assertRaises((ValueError, UnicodeError)):
                check.decode(text)
        with self.assertRaisesRegex(ValueError, "Non-string"):
            check.identity({1: "invalid"})

    def test_archive_first_call_dict_arguments_and_immediate_stop(self):
        tool = {
            "role": "assistant",
            "tool_calls": [
                {"function": {"name": "first", "arguments": {"x": 1}}},
                {"function": {"name": "second", "arguments": "{}"}},
            ],
        }
        response = {"role": "assistant", "content": "text"}
        actual, status = check.parse_archive(
            [
                tool,
                {"role": "user", "content": "###STOP###"},
                response,
                {"role": "user", "content": "###STOP###"},
                response,
            ]
        )
        self.assertEqual([item["name"] for item in actual], ["first", "respond"])
        self.assertEqual(status, "saved_user_stop")
        with self.assertRaisesRegex(ValueError, "observation"):
            check.parse_archive(
                [response, {"role": "user", "content": {"bad": "###STOP###"}}]
            )
        self.assertEqual(check.parse_archive([response] * 31)[1], "agent_step_limit")
        bad = deepcopy(tool)
        bad["tool_calls"][0]["function"]["arguments"] = '{"x":1,"x":2}'
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            check.parse_archive([bad])

    def test_complete_case_and_every_grade_corruption(self):
        source, row = complete_fixture()
        check.check_case(row, source)
        mutations = [
            lambda value: value["arms"]["pure"][0]["result"].update(reward=0.0),
            lambda value: value["arms"]["pure"][0]["result"].update(state_equal=False),
            lambda value: value["arms"]["pure"][0]["result"].update(
                task_sha256="0" * 64
            ),
            lambda value: value["arms"]["pure"][0]["result"].update(
                outputs={"invented": True}
            ),
            lambda value: value["arms"]["fresh"][0]["after"].update(data="0" * 64),
            lambda value: value["arms"]["native"][0]["result"].update(reward=True),
            lambda value: value["arms"]["restore"].pop(),
            lambda value: value["case"].__setitem__(1, True),
        ]
        for mutate in mutations:
            corrupted = deepcopy(row)
            mutate(corrupted)
            with self.subTest(mutation=mutate), self.assertRaises(ValueError):
                check.check_case(corrupted, source)

    def test_candidate_only_substring_rule_preserves_native_comma_behavior(self):
        actions = [{"name": "respond", "kwargs": {"content": "Refund 1,234 USD"}}]
        self.assertEqual(
            check.responses_output(actions, ["1234", "usd", "1,234"]),
            {"1234": True, "usd": True, "1,234": False},
        )

    def test_partial_failure_row_and_native_tool_error_are_retained(self):
        source = prepared_fixture()
        source["actions"] = [{"name": "not_native", "kwargs": {}}]
        before, after = check.identity({}), check.identity({"partial": True})
        event = {
            "index": 0,
            "name": "not_native",
            "status": "unknown_action",
            "observation": "Unknown action not_native",
            "state_before": before,
            "state_after": after,
            "action_after": deepcopy(source["actions"][0]),
        }
        row = {
            "case": [source["file"], 0, 0],
            "domain": "retail",
            "status": "integrity_error",
            "error": {
                "type": "ValueError",
                "message": "authored later integrity failure",
            },
            "replay_events": [event],
        }
        check.check_case(row, source)
        self.assertEqual(check.check_events([event], source["actions"]), [event])
        row["error"]["type"] = ""
        with self.assertRaisesRegex(ValueError, "error type"):
            check.check_case(row, source)

    def test_witness_exact_greedy_and_all_error_rows(self):
        source, row = witness_fixture()
        check.check_witness(row, source)
        self.assertEqual(row["minimum_indices"], [2])
        self.assertEqual(row["greedy_indices"], [0, 1])
        changes = [
            lambda value: value.update(minimum_indices=[0, 1]),
            lambda value: value["subsets"].pop(),
            lambda value: value["subsets"][3].update(errors=[]),
            lambda value: value["greedy_predicate_queries"].pop(),
            lambda value: value.update(target_replay_count=True),
            lambda value: value["subsets"][0].update(state_equal=True),
        ]
        for mutate in changes:
            corrupted = deepcopy(row)
            mutate(corrupted)
            with self.subTest(mutation=mutate), self.assertRaises(ValueError):
                check.check_witness(corrupted, source)

    def test_witness_minimum_lexicographic_tie(self):
        source, row = witness_fixture({(0, 1, 2), (0,), (1,)})
        check.check_witness(row, source)
        row["minimum_indices"] = [1]
        with self.assertRaisesRegex(ValueError, "lexicographic"):
            check.check_witness(row, source)

    def test_full_cohort_cartesian_order_and_fixed184_subset_budget(self):
        prepared, noops, cohort = cohort_fixture()
        self.assertEqual(len(check.check_prepared(prepared, noops, cohort)), 16)
        corrupted = deepcopy(prepared)
        corrupted[0], corrupted[1] = corrupted[1], corrupted[0]
        with self.assertRaisesRegex(ValueError, "IDs and order"):
            check.check_prepared(corrupted, noops, cohort)
        corrupted_cohort = deepcopy(cohort)
        corrupted_cohort["explanation_cases"] = (
            corrupted_cohort["explanation_cases"][1:]
            + corrupted_cohort["explanation_cases"][:1]
        )
        with self.assertRaisesRegex(ValueError, "selection"):
            check.check_prepared(prepared, noops, corrupted_cohort)
        corrupted_cohort = deepcopy(cohort)
        corrupted_cohort["state_mutating_tools"]["retail"].pop()
        with self.assertRaisesRegex(ValueError, "write tools"):
            check.check_prepared(prepared, noops, corrupted_cohort)

    def test_authored_raw_source_reconstruction_without_native_execution(self):
        prepared, noops, _ = cohort_fixture()
        with tempfile.TemporaryDirectory() as directory:
            native = Path(directory)
            for domain, count, variable in [
                ("retail", 115, "TASKS_TEST"),
                ("airline", 50, "TASKS"),
            ]:
                path = native / f"tau_bench/envs/{domain}/tasks_test.py"
                path.parent.mkdir(parents=True, exist_ok=True)
                definition = "Task(user_id='authored', instruction='Authored fixture only', actions=[], outputs=[], annotator='Authored metadata on every task')"
                path.write_text(
                    variable + " = [\n" + ",\n".join([definition] * count) + "\n]\n"
                )
            historical = native / "historical_trajectories"
            historical.mkdir()
            for filename in check.FILES:
                rows = []
                for source in [item for item in prepared if item["file"] == filename]:
                    messages = [
                        {
                            "role": "assistant",
                            "tool_calls": [
                                {
                                    "function": {
                                        "name": item["name"],
                                        "arguments": json.dumps(item["kwargs"]),
                                    }
                                }
                            ],
                        }
                        for item in source["actions"]
                    ]
                    for trial in range(4 if filename.startswith("gpt") else 8):
                        rows.append(
                            {
                                "task_id": source["task_id"],
                                "trial": trial,
                                "info": {"task": source["task"]},
                                "traj": messages,
                            }
                        )
                (historical / filename).write_text(json.dumps(rows))
            cases, tasks, explanations = check.reconstruct_inputs(native)
            check.same(cases, prepared, "Authored independent source reconstruction")
            check.same(tasks, noops, "Authored active task reconstruction")
            self.assertEqual(len(explanations), 16)
            self.assertEqual(sum(2 ** row["write_calls"] for row in explanations), 184)

    def test_summary_counts_negative_and_integrity_outcomes(self):
        _, row = complete_fixture()
        cases = []
        for filename in check.FILES:
            domain = filename.removesuffix(".json").rsplit("-", 1)[1]
            for index in range(50 if domain == "airline" else 115):
                item = deepcopy(row)
                item.update(case=[filename, index, 0], domain=domain)
                cases.append(item)
        summary = check.recount_summary(cases, [], [])
        self.assertEqual(summary["engineering"]["status"], "met")
        duplicated = [deepcopy(row) for _ in range(330)]
        self.assertEqual(
            check.recount_summary(duplicated, [], [])["engineering"]["status"],
            "inconclusive",
        )
        cases[0]["arms"]["pure"][0]["graph_unchanged"] = False
        summary = check.recount_summary(cases, [], [])
        self.assertEqual(summary["engineering"]["status"], "missed")
        self.assertEqual(summary["engineering"]["pure_graph_mutations"], 1)
        cases[0]["arms"]["pure"][0]["status"] = "error"
        summary = check.recount_summary(cases, [], [])
        self.assertEqual(summary["engineering"]["status"], "inconclusive")
        self.assertEqual(summary["engineering"]["integrity_error_cases"], 1)

    def test_native_graph_signature_detects_equal_value_alias_replacement(self):
        shared = [1]
        root = SimpleNamespace(data={"a": shared, "b": shared})
        before = check.graph_signature(root)
        root.data["a"] = [1]
        self.assertNotEqual(before, check.graph_signature(root))
        root.data["a"] = shared
        self.assertEqual(before, check.graph_signature(root))

    def test_native_source_manifest_git_blob_and_sha_corruption(self):
        with tempfile.TemporaryDirectory() as directory:
            native = Path(directory)
            manifest = []
            for index in range(113):
                raw = f"authored fixture {index}".encode()
                path = f"file-{index}.txt"
                (native / path).write_bytes(raw)
                manifest.append(
                    {
                        "path": path,
                        "sha256": hashlib.sha256(raw).hexdigest(),
                        "bytes": len(raw),
                        "blob_sha": hashlib.sha1(
                            b"blob " + str(len(raw)).encode() + b"\0" + raw
                        ).hexdigest(),
                    }
                )
            check.verify_native_files(native, manifest)
            corrupted = deepcopy(manifest)
            corrupted[0]["blob_sha"] = "0" * 40
            with self.assertRaisesRegex(ValueError, "Git blob"):
                check.verify_native_files(native, corrupted)
            (native / manifest[0]["path"]).write_text("changed")
            with self.assertRaisesRegex(ValueError, "Changed native"):
                check.verify_native_files(native, manifest)

    def test_freeze_gate_rejects_missing_file_mutation_and_unsafe_path(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with self.assertRaises(FileNotFoundError):
                check.verify_freeze(root)
            names = sorted(check.FREEZE_REQUIRED)
            for name in names:
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("authored frozen fixture")
            frozen = {
                "schema": "verdict-scope/freeze-v1",
                "native_revision": check.REVISION,
                "files": {name: check.sha_file(root / name) for name in names},
                "environment": {
                    "python": "fixture",
                    "pydantic": "fixture",
                    "python_hash_seed": "0",
                },
            }
            (root / "results/freeze.json").write_text(json.dumps(frozen))
            check.verify_freeze(root)
            (root / "PROTOCOL.md").write_text("modified after freeze")
            with self.assertRaisesRegex(ValueError, "Frozen scientific bytes changed"):
                check.verify_freeze(root)
            with self.assertRaisesRegex(ValueError, "Unsafe"):
                check.safe_path(root, "../escape")

    def test_execution_receipts_bind_all_outputs_seed_runtime_and_cost(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "results").mkdir()
            freeze_sha = "a" * 64
            frozen = {
                "environment": {
                    "python": "authored-python",
                    "pydantic": "authored-pydantic",
                }
            }
            started = {
                "schema": "verdict-scope/started-v1",
                "freeze_sha256": freeze_sha,
                "python": "authored-python",
                "pydantic": "authored-pydantic",
                "python_hash_seed": "0",
                "provider_calls_permitted": False,
            }
            (root / "results/started.json").write_text(json.dumps(started))
            names = [
                "results/started.json",
                "results/cases.jsonl.gz",
                "results/noops.jsonl.gz",
                "results/witnesses.json",
                "results/summary.json",
            ]
            for name in names[1:]:
                (root / name).write_text("authored output identity fixture only")
            execution = {
                "schema": "verdict-scope/execution-v1",
                "freeze_sha256": freeze_sha,
                "source_revision": check.REVISION,
                "shared_machine_seconds": 0.25,
                "provider_attempts": 0,
                "artifacts": {name: check.sha_file(root / name) for name in names},
            }
            path = root / "results/execution.json"
            path.write_text(json.dumps(execution))
            check.check_execution(root, frozen, freeze_sha)
            for value in [float("nan"), -1.0, True]:
                corrupted = deepcopy(execution)
                corrupted["shared_machine_seconds"] = value
                path.write_text(json.dumps(corrupted))
                with self.assertRaises(ValueError):
                    check.check_execution(root, frozen, freeze_sha)
            corrupted = deepcopy(execution)
            corrupted["provider_attempts"] = 1
            path.write_text(json.dumps(corrupted))
            with self.assertRaisesRegex(ValueError, "Provider"):
                check.check_execution(root, frozen, freeze_sha)
            path.write_text(json.dumps(execution))
            (root / names[1]).write_text("changed bytes")
            with self.assertRaisesRegex(ValueError, "output changed"):
                check.check_execution(root, frozen, freeze_sha)


if __name__ == "__main__":
    unittest.main()
