"""Authored projection corruption fixtures; no source episode or native execution."""

from copy import deepcopy
import unittest

from website.check_projection import check_cases, check_witnesses, error_parity, same


def fixture():
    source = {
        "file": "gpt-4o-authored.json",
        "domain": "retail",
        "task_id": 0,
        "trial": 0,
        "active_task_mismatch_fields": [],
        "actions": [{"name": "read_fixture"}, {"name": "write_fixture"}],
    }
    metadata = {
        "file": source["file"],
        "domain": "retail",
        "task_id": 0,
        "trial": 0,
        "agent": "gpt-4o",
        "agent_label": "GPT-4o",
        "task_mismatch_fields": [],
    }
    raw_grade = {
        "status": "complete",
        "result": {"reward": 0.0, "goal_events": []},
        "before": {"data": "AUTHORED_BEFORE", "actions": "AUTHORED_ACTIONS"},
        "after": {"data": "AUTHORED_AFTER", "actions": "AUTHORED_ACTIONS"},
        "graph_unchanged": False,
        "error": None,
    }
    shown_grade = {
        "status": "complete",
        "reward": 0.0,
        "graph_unchanged": False,
        "data_before": "AUTHORED_BEFORE",
        "data_after": "AUTHORED_AFTER",
        "changed_components": ["data"],
        "error": None,
    }
    raw_case = {
        "case": [source["file"], 0, 0],
        "status": "complete",
        "error": None,
        "termination": "AUTHORED_STOP",
        "candidate": {"state_sha256": "AUTHORED_CANDIDATE"},
        "replay_events": [
            {
                "index": 0,
                "name": "read_fixture",
                "status": "ok",
                "state_before": "AUTHORED_STATE",
                "state_after": "AUTHORED_STATE",
                "observation": "AUTHORED_RESPONSE_NOT_SHOWN",
            }
        ],
        "arms": {
            arm: [deepcopy(raw_grade) for _ in range(3)]
            for arm in ("native", "fresh", "restore", "pure")
        },
    }
    shown_case = metadata | {
        "status": "complete",
        "error": None,
        "termination": "AUTHORED_STOP",
        "candidate": {"state_sha256": "AUTHORED_CANDIDATE"},
        "arms": {
            arm: [deepcopy(shown_grade) for _ in range(3)]
            for arm in ("native", "fresh", "restore", "pure")
        },
        "has_grade_error": False,
        "native_reward_changed": False,
        "receipt_fields": {"reward": 0.0},
        "events": [
            {
                "index": 0,
                "name": "read_fixture",
                "status": "ok",
                "state_changed": False,
                "observation": "",
            }
        ],
    }
    error = {
        "index": 1,
        "name": "write_fixture",
        "status": "native_error_string",
        "observation": "AUTHORED_ERROR",
    }
    subsets = [
        {
            "kept": [],
            "state_equal": False,
            "state_sha256": "AUTHORED_EMPTY",
            "errors": [error],
        },
        {
            "kept": [1],
            "state_equal": True,
            "state_sha256": "AUTHORED_FULL",
            "errors": [],
        },
    ]
    raw_witness = {
        "case": [source["file"], 0, 0],
        "status": "complete",
        "error": None,
        "write_indices": [1],
        "minimum_indices": [1],
        "greedy_indices": [1],
        "target_sha256": "AUTHORED_FULL",
        "subsets": deepcopy(subsets),
    }
    shown_witness = metadata | {
        "status": "complete",
        "error": None,
        "actions": ["read_fixture", "write_fixture"],
        "write_indices": [1],
        "minimum_indices": [1],
        "greedy_indices": [1],
        "target_sha256": "AUTHORED_FULL",
        "subsets": deepcopy(subsets),
    }
    return source, raw_case, shown_case, raw_witness, shown_witness


class ProjectionTests(unittest.TestCase):
    def test_all_authored_grade_and_subset_rows(self):
        source, raw, shown, witness, display = fixture()
        self.assertEqual(check_cases([shown], [raw], [source]), 12)
        self.assertEqual(check_witnesses([display], [witness], [source]), 2)

    def test_reward_hash_method_and_receipt_corruption(self):
        for kind in ("reward", "hash", "method", "receipt"):
            with self.subTest(kind=kind):
                source, raw, shown, _, _ = fixture()
                if kind == "reward":
                    shown["arms"]["native"][2]["reward"] = 1.0
                elif kind == "hash":
                    shown["arms"]["pure"][0]["data_after"] = "OTHER"
                elif kind == "method":
                    del shown["arms"]["restore"]
                else:
                    shown["receipt_fields"]["goal_events"] = []
                with self.assertRaises(ValueError):
                    check_cases([shown], [raw], [source])

    def test_queue_event_and_type_corruption(self):
        for kind in ("queue", "event", "type"):
            with self.subTest(kind=kind):
                source, raw, shown, _, _ = fixture()
                if kind == "queue":
                    shown["native_reward_changed"] = True
                elif kind == "event":
                    shown["events"][0]["observation"] = "WRONG_VISIBLE_RESPONSE"
                else:
                    shown["receipt_fields"]["reward"] = False
                with self.assertRaises(ValueError):
                    check_cases([shown], [raw], [source])

    def test_subset_omission_and_error_hiding(self):
        for kind in ("omission", "error", "kept"):
            with self.subTest(kind=kind):
                source, _, _, witness, display = fixture()
                if kind == "omission":
                    display["subsets"].pop()
                elif kind == "error":
                    display["subsets"][0]["errors"] = []
                else:
                    display["subsets"][1]["kept"] = []
                with self.assertRaises(ValueError):
                    check_witnesses([display], [witness], [source])

    def test_order_and_coverage_are_exact(self):
        source, raw, shown, _, _ = fixture()
        with self.assertRaises(ValueError):
            check_cases([], [raw], [source])
        other = deepcopy(source)
        other["task_id"] = 1
        with self.assertRaises(ValueError):
            check_cases([shown], [raw], [other])

    def test_private_path_error_is_explicitly_redacted(self):
        raw = {"type": "AuthoredError", "message": "/Users/" + "OWNED_FIXTURE"}
        error_parity(
            {
                "type": "AuthoredError",
                "message": "The saved error includes a local path; inspect its type and the private raw record",
            },
            raw,
        )
        with self.assertRaises(ValueError):
            error_parity({"type": "AuthoredError", "message": ""}, raw)

    def test_deep_type_coercion_is_rejected(self):
        with self.assertRaises(ValueError):
            same(
                {"rows": [{"value": True}]},
                {"rows": [{"value": 1}]},
                "authored nested type",
            )


if __name__ == "__main__":
    unittest.main()
