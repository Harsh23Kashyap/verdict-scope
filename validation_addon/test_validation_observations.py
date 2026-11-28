"""Authored type and corruption fixtures for the explicit post-run correction."""

from copy import deepcopy
import hashlib
import importlib.util
from pathlib import Path
import sys
import unittest

from scripts import check_results as original
from validation_addon import check_results_observations as amended
from tests.test_validation import complete_fixture


ROOT = Path(__file__).resolve().parents[1]
ORIGINAL_SHA = "ba0a476222b6182489b6db8f2fd2d4d070d4596d7ec43b53ba399a1e67725fbf"
NATIVE_TYPES_SHA = "38c2e79f48f9ac87fbdd7bb763c3ef7e8a825cd3de3998f51b12ecf55733b9db"
OLD = '            require(type(info["r_actions"]) is bool, "Invalid native state result")'
NEW = '''            require(
                type(info["r_actions"]) is float
                and info["r_actions"] in {0.0, 1.0},
                "Invalid native state result",
            )'''


def authored_grade(value, arm="native"):
    prepared, case = complete_fixture()
    grade = deepcopy(case["arms"][arm][0])
    grade["result"]["info"]["r_actions"] = value
    grade["result"]["reward"] = 1.0 if value == 1.0 else 0.0
    return grade, case["candidate"], prepared


class ObservationCorrectionTests(unittest.TestCase):
    def test_original_fileset_guard_still_checks_exact_24_files(self):
        frozen, freeze_sha = original.verify_freeze(ROOT)
        self.assertEqual(len(frozen["files"]), 24)
        self.assertEqual(
            freeze_sha,
            "0ca0acdb6e25a7aa40b78bdbc39a8f34f7ed2f37a6bf63de576c5bb98925c785",
        )
        self.assertEqual(amended.verify_freeze(ROOT), (frozen, freeze_sha))

    def test_only_approved_predicate_differs(self):
        raw = (ROOT / "scripts/check_results.py").read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(), ORIGINAL_SHA)
        self.assertEqual(raw.decode().count(OLD), 1)
        self.assertEqual(
            (ROOT / "validation_addon/check_results_observations.py").read_text(),
            raw.decode().replace(OLD, NEW),
        )

    def test_actual_pinned_native_type_serializes_boolean_as_float(self):
        path = (
            ROOT
            / "source/tau-native/tau-bench-14bf0ef52e595922d597a38f32d3e8c0dce3a8f8"
            / "tau_bench/types.py"
        )
        self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), NATIVE_TYPES_SHA)
        name = "verdict_authored_native_types"
        spec = importlib.util.spec_from_file_location(name, path)
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        try:
            spec.loader.exec_module(module)
            for flag in (False, True):
                with self.subTest(flag=flag):
                    info = module.RewardActionInfo(r_actions=flag, gt_data_hash="0" * 64)
                    result = module.RewardResult(
                        reward=float(flag), info=info, actions=[]
                    ).model_dump()
                    self.assertIs(type(result["info"]["r_actions"]), float)
                    self.assertEqual(result["info"]["r_actions"], float(flag))
                    grade, candidate, prepared = authored_grade(float(flag))
                    grade["result"] = result
                    amended.check_grade(grade, "native", candidate, prepared)
                    with self.assertRaisesRegex(ValueError, "Invalid native state result"):
                        original.check_grade(grade, "native", candidate, prepared)
        finally:
            sys.modules.pop(name)

    def test_exact_float_endpoints_pass_all_native_arms(self):
        for arm in ("native", "fresh", "restore"):
            for value in (0.0, 1.0):
                with self.subTest(arm=arm, value=value):
                    grade, candidate, prepared = authored_grade(value, arm)
                    amended.check_grade(grade, arm, candidate, prepared)

    def test_non_float_non_endpoint_and_nonfinite_scores_fail(self):
        values = [False, True, 0, 1, "0.0", None, -1.0, 0.5, 2.0]
        values += [float("nan"), float("inf"), -float("inf")]
        for value in values:
            with self.subTest(value=repr(value)):
                grade, candidate, prepared = authored_grade(value)
                with self.assertRaisesRegex(ValueError, "Invalid native state result"):
                    amended.check_grade(grade, "native", candidate, prepared)

    def test_reward_contradiction_remains_rejected(self):
        grade, candidate, prepared = authored_grade(0.0)
        grade["result"]["reward"] = 1.0
        with self.assertRaisesRegex(ValueError, "Native reward contradicts"):
            amended.check_grade(grade, "native", candidate, prepared)

    def test_hash_and_unknown_info_corruption_remain_rejected(self):
        grade, candidate, prepared = authored_grade(1.0)
        grade["result"]["info"]["gt_data_hash"] = "not-a-hash"
        with self.assertRaises(ValueError):
            amended.check_grade(grade, "native", candidate, prepared)
        grade, candidate, prepared = authored_grade(1.0)
        grade["result"]["info"]["unknown"] = True
        with self.assertRaises(ValueError):
            amended.check_grade(grade, "native", candidate, prepared)

    def test_graph_corruption_remains_rejected(self):
        grade, candidate, prepared = authored_grade(1.0)
        grade["after"]["actions"] = "1" * 64
        with self.assertRaisesRegex(ValueError, "Graph flag versus component hashes"):
            amended.check_grade(grade, "native", candidate, prepared)


if __name__ == "__main__":
    unittest.main()
