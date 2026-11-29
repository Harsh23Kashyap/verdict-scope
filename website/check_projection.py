"""Compare every browser record directly with the validated source bank."""

import gzip
import hashlib
import json
from pathlib import Path

from website.amended_provenance import load


ROOT = Path(__file__).resolve().parents[1]
ARMS = ("native", "fresh", "restore", "pure")
ERROR_STATUSES = {"native_error_string", "native_exception", "unknown_action"}
REDACTED = (
    "The saved error includes a local path; inspect its type and the private raw record"
)


def same(actual, expected, context):
    if actual != expected or type(actual) is not type(expected):
        raise ValueError(f"Website projection differs: {context}")
    if isinstance(expected, dict):
        for key in expected:
            same(actual[key], expected[key], context)
    elif isinstance(expected, list):
        for item, value in zip(actual, expected, strict=True):
            same(item, value, context)


def error_parity(projected, original):
    if original is None:
        same(projected, None, "absent error")
        return
    same(set(projected), {"type", "message"}, "error fields")
    same(projected["type"], original["type"], "error type")
    message = original["message"]
    if "/Users/" in message or "/home/" in message:
        message = REDACTED
    same(projected["message"], message, "error message or explicit redaction")


def identity(projected, prepared):
    for key in ("file", "domain", "task_id", "trial"):
        same(projected[key], prepared[key], f"case {key}")
    agent = "gpt-4o" if prepared["file"].startswith("gpt") else "sonnet-35-new"
    same(projected["agent"], agent, "archived agent")
    same(
        projected["agent_label"],
        "GPT-4o" if agent == "gpt-4o" else "Claude 3.5 Sonnet",
        "archived agent display label",
    )
    same(
        projected["task_mismatch_fields"],
        prepared["active_task_mismatch_fields"],
        "retained task-version differences",
    )


def check_cases(projected, original, prepared):
    same(len(projected), len(original), "episode coverage")
    same(len(original), len(prepared), "prepared episode coverage")
    grades_checked = 0
    for shown, raw, source in zip(projected, original, prepared, strict=True):
        same(
            raw["case"],
            [source["file"], source["task_id"], source["trial"]],
            "episode order",
        )
        identity(shown, source)
        same(shown["status"], raw["status"], "episode status")
        same(shown["termination"], raw.get("termination"), "termination")
        error_parity(shown["error"], raw["error"])
        if raw["status"] != "complete":
            same(shown["native_reward_changed"], False, "failed episode queue")
            same(shown["has_grade_error"], True, "failed episode visibility")
            continue
        same(shown["candidate"], raw["candidate"], "candidate identities")
        same(set(shown["arms"]), set(ARMS), "all four grading methods")
        all_complete = True
        any_error = False
        for arm in ARMS:
            same(len(shown["arms"][arm]), len(raw["arms"][arm]), "saved-call coverage")
            for grade, native in zip(shown["arms"][arm], raw["arms"][arm], strict=True):
                complete = native["status"] == "complete"
                all_complete = all_complete and complete
                any_error = any_error or not complete
                same(grade["status"], native["status"], "grading status")
                same(
                    grade["reward"],
                    native["result"]["reward"] if complete else None,
                    "grading reward",
                )
                same(
                    grade["graph_unchanged"],
                    native["graph_unchanged"],
                    "graph preservation",
                )
                same(
                    grade["data_before"], native["before"]["data"], "caller before hash"
                )
                same(grade["data_after"], native["after"]["data"], "caller after hash")
                changed = [
                    key
                    for key in native["before"]
                    if native["before"][key] != native["after"][key]
                ]
                same(grade["changed_components"], changed, "component changes")
                error_parity(grade["error"], native["error"])
                grades_checked += 1
        same(shown["has_grade_error"], any_error, "grade error visibility")
        changed_reward = (
            all_complete
            and len({grade["result"]["reward"] for grade in raw["arms"]["native"]}) > 1
        )
        same(shown["native_reward_changed"], changed_reward, "changed-verdict queue")
        receipt = raw["arms"]["pure"][0]
        expected_receipt = (
            None
            if receipt["status"] != "complete"
            else {
                key: value
                for key, value in receipt["result"].items()
                if key != "goal_events"
            }
        )
        same(shown["receipt_fields"], expected_receipt, "receipt fields")
        same(
            len(shown["events"]), len(raw["replay_events"]), "candidate event coverage"
        )
        for event, native in zip(shown["events"], raw["replay_events"], strict=True):
            for key in ("index", "name", "status"):
                same(event[key], native[key], f"candidate event {key}")
            same(
                event["state_changed"],
                native["state_before"] != native["state_after"],
                "event state change",
            )
            same(
                event["observation"],
                native["observation"] if native["status"] in ERROR_STATUSES else "",
                "retained native event error",
            )
    return grades_checked


def check_witnesses(projected, original, prepared):
    same(len(projected), len(original), "fixed witness coverage")
    lookup = {(r["file"], r["task_id"], r["trial"]): r for r in prepared}
    if len(lookup) != len(prepared):
        raise ValueError("Duplicate prepared episode identity")
    subsets_checked = 0
    for shown, raw in zip(projected, original, strict=True):
        source = lookup[tuple(raw["case"])]
        identity(shown, source)
        same(shown["status"], raw["status"], "witness status")
        error_parity(shown["error"], raw["error"])
        if raw["status"] != "complete":
            continue
        same(
            shown["actions"],
            [action["name"] for action in source["actions"]],
            "complete action ribbon",
        )
        for key in (
            "write_indices",
            "minimum_indices",
            "greedy_indices",
            "target_sha256",
        ):
            same(shown[key], raw[key], f"witness {key}")
        same(len(shown["subsets"]), len(raw["subsets"]), "all subset rows")
        for subset, native in zip(shown["subsets"], raw["subsets"], strict=True):
            for key in ("kept", "state_equal", "state_sha256"):
                same(subset[key], native[key], f"subset {key}")
            same(
                len(subset["errors"]),
                len(native["errors"]),
                "all errorful subset events",
            )
            for event, original_event in zip(
                subset["errors"], native["errors"], strict=True
            ):
                same(
                    set(event),
                    {"index", "name", "status", "observation"},
                    "subset error fields",
                )
                for key in event:
                    same(event[key], original_event[key], f"subset error {key}")
            subsets_checked += 1
    return subsets_checked


def read(path):
    return json.loads(path.read_text())


def stream(path):
    with gzip.open(path, "rt") as source:
        return [json.loads(line) for line in source]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    report, amendment = load(ROOT)
    payload = read(ROOT / "website/dist/data.json")
    same(payload["schema"], "verdict-scope/application-v1", "application schema")
    same(payload["validation_amendment"], amendment, "post-run amendment disclosure")
    same(payload["summary"], read(ROOT / "results/summary.json"), "complete summary")
    prepared = read(ROOT / "data/cases.json")
    cases = stream(ROOT / "results/cases.jsonl.gz")
    witnesses = read(ROOT / "results/witnesses.json")
    grades = check_cases(payload["cases"], cases, prepared)
    subsets = check_witnesses(payload["witnesses"], witnesses, prepared)
    same(len(cases), report["counts"]["episodes"], "native report episode count")
    same(
        len(witnesses), report["counts"]["explanations"], "native report witness count"
    )
    same(subsets, report["counts"]["subsets_checked"], "native report subset count")
    print(
        json.dumps(
            {
                "passed": True,
                "scope": "Direct website-to-source projection parity; separate from scientific native validation and browser QA",
                "episodes": len(cases),
                "grading_records_checked": grades,
                "witnesses": len(witnesses),
                "subsets_checked": subsets,
                "application_sha256": sha(ROOT / "website/dist/data.json"),
                "full_amended_native_validation_sha256": sha(
                    ROOT / "results/validation-observations.json"
                ),
                "checker_sha256": sha(Path(__file__)),
                "native_or_model_calls": 0,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
