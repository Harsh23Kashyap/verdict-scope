import ast
import json
from pathlib import Path
import unittest

from src.isolation import GraphSnapshot, restored_call
from src.native import Runtime, caller_value, replay, PROVIDER_ATTEMPTS
from src.records import digest
from scripts.prepare import declaration


ROOT = Path(__file__).resolve().parents[1]


class NativeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        manifest = json.loads((ROOT / "results/native-manifest.json").read_text())
        cls.runtime = Runtime(manifest)

    def test_annotator_metadata_projection_matches_the_actual_native_constructor(self):
        text = "Task(user_id='fixture', instruction='authored', actions=[], outputs=[], annotator='fixture-only')"
        prepared = declaration(ast.parse(text, mode="eval").body)
        raw = {**prepared, "annotator": "fixture-only"}
        actual = self.runtime.Task.model_validate(raw, strict=True).model_dump()
        self.assertEqual(prepared, actual)
        self.assertNotIn("annotator", actual)
        self.assertEqual(set(actual), {"user_id", "instruction", "actions", "outputs"})
        for extra in ("unknown='unexpected'", "unexpected_number=3"):
            bad = text[:-1] + ", " + extra + ")"
            with (
                self.subTest(extra=extra),
                self.assertRaisesRegex(ValueError, "constructor field"),
            ):
                declaration(ast.parse(bad, mode="eval").body)

    def test_actual_native_grader_restores_external_goal_argument_alias(self):
        task = {
            "user_id": "fixture",
            "instruction": "authored",
            "outputs": [],
            "actions": [{"name": "mutate_fixture", "kwargs": {"values": ["original"]}}],
        }

        class MutateFixture:
            @staticmethod
            def get_info():
                return {"function": {"name": "mutate_fixture"}}

            @staticmethod
            def invoke(data, values):
                values.append("native invoked")
                data["items"] = values
                return "done"

        env = self.runtime.make(
            "retail", task, initial={"items": []}, tools=[MutateFixture]
        )
        external = env.task.actions[0].kwargs["values"]
        external_actions = env.actions
        before = digest(caller_value(env))
        snapshot = GraphSnapshot(env)
        receipt = restored_call(env, env.calculate_reward)
        self.assertEqual(receipt.reward, 0)
        self.assertTrue(snapshot.unchanged())
        self.assertIs(env.actions, external_actions)
        self.assertEqual(external, ["original"])
        receipt.actions[0].kwargs["values"].append("receipt mutation")
        self.assertEqual(external, ["original"])
        self.assertEqual(before, digest(caller_value(env)))

    def test_native_tool_errors_keep_partial_mutation_and_unknown_calls(self):
        class PartialFailure:
            @staticmethod
            def get_info():
                return {"function": {"name": "partial_failure"}}

            @staticmethod
            def invoke(data):
                data["changed"] = True
                raise ValueError("authored partial failure")

        task = {
            "user_id": "fixture",
            "instruction": "authored",
            "outputs": [],
            "actions": [],
        }
        env = self.runtime.make("retail", task, initial={}, tools=[PartialFailure])
        rows = replay(
            self.runtime,
            env,
            [
                {"name": "partial_failure", "kwargs": {}},
                {"name": "not_a_native_tool", "kwargs": {}},
            ],
        )
        self.assertTrue(env.data["changed"])
        self.assertEqual(
            [x["status"] for x in rows], ["native_exception", "unknown_action"]
        )
        self.assertNotEqual(rows[0]["state_before"], rows[0]["state_after"])
        self.assertEqual(len(env.actions), 2)
        self.assertEqual(PROVIDER_ATTEMPTS, [])


if __name__ == "__main__":
    unittest.main()
