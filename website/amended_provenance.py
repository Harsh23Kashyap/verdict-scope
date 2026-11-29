"""Require the complete, explicitly amended native report before publication."""

import hashlib
import json


FREEZE_SHA = "0ca0acdb6e25a7aa40b78bdbc39a8f34f7ed2f37a6bf63de576c5bb98925c785"
ADDON_SHA = "5cc9939d57679a0b6fac2138fb609602331b45bcbf93751ec902fefed6eecc86"
SEAL_SHA = "2026763e63b6b0f5aa1b66161f49db6e7cf8afecee0fb709899304480950c303"
ARTIFACTS = (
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
)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate provenance key")
        result[key] = value
    return result


def read(path):
    return json.loads(path.read_text(), object_pairs_hook=unique)


def verify_report(report, hashes, freeze_sha, checker_sha):
    if report.get("schema") != "verdict-scope/independent-validation-v1":
        raise ValueError("Unknown independent report schema")
    for flag in ("passed", "native_recomputed", "source_reconstructed"):
        if report.get(flag) is not True:
            raise ValueError("A complete amended local native validation is required")
    if report.get("freeze_sha256") != freeze_sha:
        raise ValueError("Independent freeze identity changed")
    if report.get("checker_sha256") != checker_sha:
        raise ValueError("Independent addon identity changed")
    recorded = report.get("artifact_sha256")
    if type(recorded) is not dict or set(recorded) != set(ARTIFACTS):
        raise ValueError("Independent report artifact set changed")
    if recorded != hashes:
        raise ValueError("A validated artifact changed")


def load(root):
    seal_path = root / "results/amendment-v2-seal.json"
    if sha(seal_path) != SEAL_SHA:
        raise ValueError("The committed post-run amendment seal changed")
    seal = read(seal_path)
    if seal.get("original_strict_validation_failed") is not True:
        raise ValueError("The original strict failure must remain disclosed")
    for name, field in (
        ("scripts/check_results.py", "original_checker_sha256"),
        ("validation_addon/check_results_observations.py", "addon_sha256"),
        ("validation_addon/test_validation_observations.py", "authored_tests_sha256"),
        ("AMENDMENTS.md", "amendment_sha256"),
        ("results/freeze.json", "original_freeze_sha256"),
    ):
        if sha(root / name) != seal[field]:
            raise ValueError(f"Amendment-bound file changed: {name}")
    if sha(root / "results/freeze.json") != FREEZE_SHA:
        raise ValueError("The original 24-file scientific seal changed")
    if sha(root / "validation_addon/check_results_observations.py") != ADDON_SHA:
        raise ValueError("The approved one-predicate addon changed")
    report = read(root / "results/validation-observations.json")
    hashes = {name: sha(root / name) for name in ARTIFACTS}
    verify_report(report, hashes, FREEZE_SHA, ADDON_SHA)
    return report, {
        "post_run_checker_amendment": True,
        "original_strict_validation_failed": True,
        "amendment_seal_sha256": SEAL_SHA,
        "amendment_sha256": seal["amendment_sha256"],
        "original_checker_sha256": seal["original_checker_sha256"],
        "addon_sha256": ADDON_SHA,
        "original_failure_log_sha256": seal["original_failure_log_sha256"],
    }
