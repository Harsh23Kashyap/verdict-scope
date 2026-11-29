"""Authored provenance-header fixtures; no released-case or native replay."""

from copy import deepcopy
import unittest

from website.amended_provenance import ARTIFACTS, unique, verify_report


class HeaderTests(unittest.TestCase):
    def setUp(self):
        self.hashes = {name: "a" * 64 for name in ARTIFACTS}
        self.report = {
            "schema": "verdict-scope/independent-validation-v1",
            "passed": True,
            "native_recomputed": True,
            "source_reconstructed": True,
            "freeze_sha256": "b" * 64,
            "checker_sha256": "c" * 64,
            "artifact_sha256": deepcopy(self.hashes),
        }

    def verify(self, report):
        verify_report(report, self.hashes, "b" * 64, "c" * 64)

    def test_authored_complete_identity(self):
        self.verify(self.report)

    def test_missing_or_nonboolean_pass_flags(self):
        for key in ("passed", "native_recomputed", "source_reconstructed"):
            for value in (False, None, 1, "true"):
                with self.subTest(key=key, value=value):
                    changed = deepcopy(self.report)
                    changed[key] = value
                    with self.assertRaises(ValueError):
                        self.verify(changed)
            changed = deepcopy(self.report)
            del changed[key]
            with self.assertRaises(ValueError):
                self.verify(changed)

    def test_wrong_schema_or_scientific_identity(self):
        for key in ("schema", "freeze_sha256", "checker_sha256"):
            changed = deepcopy(self.report)
            changed[key] = "changed"
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.verify(changed)

    def test_every_bound_artifact_is_required(self):
        for key in ARTIFACTS:
            changed = deepcopy(self.report)
            del changed["artifact_sha256"][key]
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.verify(changed)

    def test_changed_or_extra_artifacts_fail(self):
        for key in ARTIFACTS:
            changed = deepcopy(self.report)
            changed["artifact_sha256"][key] = "d" * 64
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.verify(changed)
        changed = deepcopy(self.report)
        changed["artifact_sha256"]["unexpected"] = "a" * 64
        with self.assertRaises(ValueError):
            self.verify(changed)

    def test_duplicate_serialized_metadata_is_rejected(self):
        with self.assertRaises(ValueError):
            unique([("passed", True), ("passed", False)])


if __name__ == "__main__":
    unittest.main()
