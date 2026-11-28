from copy import deepcopy
import json
from pathlib import Path
import unittest

from src.native import Runtime
from src.study import measure_case, summarize


ROOT = Path(__file__).resolve().parents[1]
INITIAL = {"users": {"fixture": {"address": {"city": "before"}}}}
TASK = {
    "user_id": "fixture",
    "instruction": "Authored grading fixture",
    "outputs": [],
    "actions": [
        {
            "name": "modify_user_address",
            "kwargs": {
                "user_id": "fixture",
                "address1": "1 Test Street",
                "address2": "",
                "city": "after",
                "state": "XX",
                "country": "fixture",
                "zip": "00000",
            },
        }
    ],
}


class FixtureRuntime(Runtime):
    def make(self, domain, task, *, initial=None, tools=None):
        return super().make(
            domain, task, initial=INITIAL if initial is None else initial, tools=tools
        )


class StudyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        manifest = json.loads(
            (ROOT / "results/native-manifest.json").read_text()
        )
        cls.runtime = FixtureRuntime(manifest)

    def fixture(self):
        return {
            "file": "authored.json",
            "domain": "retail",
            "task_id": 0,
            "trial": 0,
            "task": deepcopy(TASK),
            "actions": [],
            "termination": "saved_trace_end",
        }

    def test_three_native_grades_differ_but_three_strong_controls_are_stable(self):
        row = measure_case(self.runtime, self.fixture())
        self.assertEqual(row["status"], "complete")
        self.assertEqual(
            [g["result"]["reward"] for g in row["arms"]["native"]], [0, 1, 1]
        )
        self.assertTrue(all(not g["graph_unchanged"] for g in row["arms"]["native"]))
        for arm in ("fresh", "restore", "pure"):
            self.assertEqual(
                [g["result"]["reward"] for g in row["arms"][arm]], [0, 0, 0]
            )
            self.assertTrue(all(g["graph_unchanged"] for g in row["arms"][arm]))
            self.assertTrue(all(g["before"] == g["after"] for g in row["arms"][arm]))

    def test_setup_failure_keeps_the_fixed_case_identifier(self):
        record = self.fixture()
        del record["task"]["user_id"]
        row = measure_case(self.runtime, record)
        self.assertEqual(row["case"], ["authored.json", 0, 0])
        self.assertEqual(row["status"], "integrity_error")
        self.assertEqual(row["error"]["type"], "ValueError")
        self.assertEqual(row["replay_events"], [])

    def test_duplicate_cohort_is_inconclusive_even_with_330_rows(self):
        row = measure_case(self.runtime, self.fixture())
        report = summarize([deepcopy(row) for _ in range(330)], [], [])
        self.assertEqual(report["engineering"]["status"], "inconclusive")
        self.assertFalse(report["engineering"]["cohort_exact"])


if __name__ == "__main__":
    unittest.main()
