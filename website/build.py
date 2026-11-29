"""Build an inspection application only from a full, independently checked native run."""

import gzip
import hashlib
import html
import importlib.util
import json
from pathlib import Path
import shutil


ROOT = Path(__file__).resolve().parents[1]
WEB = Path(__file__).resolve().parent
ARMS = {
    "native": "Native reuse",
    "fresh": "Fresh clone",
    "restore": "Complete restore",
    "pure": "Receipt adapter",
}
ESC = html.escape


def read(path):
    return json.loads((ROOT / path).read_text())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def stream(path):
    with gzip.open(ROOT / path, "rt") as source:
        return [json.loads(line) for line in source]


def short_error(error):
    if error is None:
        return None
    message = error["message"]
    if "/Users/" in message or "/home/" in message:
        message = "The saved error includes a local path; inspect its type and the private raw record"
    return {"type": error["type"], "message": message}


def metadata(prepared):
    agent = "gpt-4o" if prepared["file"].startswith("gpt") else "sonnet-35-new"
    return {
        "file": prepared["file"],
        "domain": prepared["domain"],
        "task_id": prepared["task_id"],
        "trial": prepared["trial"],
        "agent": agent,
        "agent_label": "GPT-4o" if agent == "gpt-4o" else "Claude 3.5 Sonnet",
        "task_mismatch_fields": prepared["active_task_mismatch_fields"],
    }


def grade_projection(row):
    return {
        "status": row["status"],
        "reward": None if row["status"] != "complete" else row["result"]["reward"],
        "graph_unchanged": row["graph_unchanged"],
        "data_before": row["before"]["data"],
        "data_after": row["after"]["data"],
        "changed_components": [
            name for name in row["before"] if row["before"][name] != row["after"][name]
        ],
        "error": short_error(row["error"]),
    }


def project_case(row, prepared):
    projected = metadata(prepared) | {
        "status": row["status"],
        "termination": row.get("termination"),
        "error": short_error(row["error"]),
    }
    if row["status"] != "complete":
        return projected | {"native_reward_changed": False, "has_grade_error": True}
    arms = {
        name: [grade_projection(grade) for grade in grades]
        for name, grades in row["arms"].items()
    }
    native = row["arms"]["native"]
    all_complete = all(
        grade["status"] == "complete"
        for grades in row["arms"].values()
        for grade in grades
    )
    receipt = row["arms"]["pure"][0]
    return projected | {
        "arms": arms,
        "candidate": row["candidate"],
        "has_grade_error": any(
            grade["status"] != "complete"
            for grades in arms.values()
            for grade in grades
        ),
        "native_reward_changed": all_complete
        and len({grade["result"]["reward"] for grade in native}) > 1,
        "receipt_fields": None
        if receipt["status"] != "complete"
        else {
            key: value
            for key, value in receipt["result"].items()
            if key != "goal_events"
        },
        "events": [
            {
                "index": event["index"],
                "name": event["name"],
                "status": event["status"],
                "state_changed": event["state_before"] != event["state_after"],
                "observation": event["observation"]
                if event["status"]
                in ("native_error_string", "native_exception", "unknown_action")
                else "",
            }
            for event in row["replay_events"]
        ],
    }


def project_witness(row, prepared):
    result = metadata(prepared) | {
        "status": row["status"],
        "error": short_error(row["error"]),
    }
    if row["status"] != "complete":
        return result
    return result | {
        "actions": [action["name"] for action in prepared["actions"]],
        "write_indices": row["write_indices"],
        "minimum_indices": row["minimum_indices"],
        "greedy_indices": row["greedy_indices"],
        "target_sha256": row["target_sha256"],
        "subsets": [
            {
                "kept": subset["kept"],
                "state_equal": subset["state_equal"],
                "state_sha256": subset["state_sha256"],
                "errors": [
                    {
                        key: event[key]
                        for key in ("index", "name", "status", "observation")
                    }
                    for event in subset["errors"]
                ],
            }
            for subset in row["subsets"]
        ],
    }


def bar(label, value, denominator, *, highlight=False):
    width = 0 if not denominator else 100 * value / denominator
    return f'<div class="result-row {"highlight" if highlight else ""}"><div><span>{ESC(label)}</span><span class="mono">{value} / {denominator}</span></div><div class="bar-track" aria-hidden="true"><span style="--value:{width:.6f}%"></span></div></div>'


def finding_figures(summary):
    native, engineering, noops = (
        summary["native"],
        summary["engineering"],
        summary["noops"],
    )
    first = '<figure><h3>Did grading change its caller?</h3><div class="result-bars">'
    for name, count in [
        ("Native reuse", native["graph_mutation_cases"]),
        ("Fresh clone", engineering["fresh_graph_mutations"]),
        ("Complete restore", engineering["restore_graph_mutations"]),
        ("Receipt adapter", engineering["pure_graph_mutations"]),
    ]:
        first += bar(
            name,
            count,
            engineering["complete_episodes"],
            highlight=name == "Receipt adapter",
        )
    first += f"</div><figcaption>Any caller-graph change across three calls. {engineering['integrity_error_cases']} episode integrity errors remain separate. Changes include reference identity, not only equal-valued database content.</figcaption></figure>"
    second = f'<figure><h3>Two distinct boundaries</h3><div class="result-transition"><span>Native first-to-later reward changes</span><strong>{native["changed_first_to_later_reward"]}</strong></div><div class="result-transition"><span>Recorded passing scripted no-ops</span><strong>{noops["native_first_pass"]}</strong></div><figcaption>The no-op count uses {noops["complete"]} completed records from 165 fixed active tasks, with {noops["integrity_error_cases"]} integrity errors retained. Isolation preserves an existing state-and-output contract; it adds no required-action rule.</figcaption></figure>'
    return first + second


def result_table(summary):
    e, n, o = summary["engineering"], summary["native"], summary["noops"]
    rows = [
        ("Native caller-graph changes", n["graph_mutation_cases"]),
        ("Fresh-clone caller-graph changes", e["fresh_graph_mutations"]),
        ("Complete-restore caller-graph changes", e["restore_graph_mutations"]),
        ("Receipt caller-graph changes", e["pure_graph_mutations"]),
        ("Native first-to-later reward changes", n["changed_first_to_later_reward"]),
        (
            "Receipt / fresh-native first-verdict mismatches",
            e["pure_vs_fresh_mismatches"],
        ),
        ("Recorded native passing no-ops", o["native_first_pass"]),
        ("Recorded receipt passing no-ops", o["pure_pass"]),
    ]
    return (
        '<thead><tr><th scope="col">Observed event</th><th scope="col">Records</th></tr></thead><tbody>'
        + "".join(
            f'<tr><th scope="row">{ESC(label)}</th><td>{value}</td></tr>'
            for label, value in rows
        )
        + "</tbody>"
    )


def witness_chart(records):
    rows = []
    for record in records:
        title = f"{record['agent_label']} · {record['domain']} {record['task_id']}"
        if record["status"] != "complete":
            rows.append(
                f'<div class="witness-count-row"><span>{ESC(title)}</span><span>Integrity error retained</span></div>'
            )
            continue
        bars = "".join(
            f'<div class="witness-count-bar {kind}"><span style="--count:{count}" aria-hidden="true"></span>{label}: {count}</div>'
            for kind, label, count in [
                ("full", "Full", len(record["write_indices"])),
                ("greedy", "Greedy", len(record["greedy_indices"])),
                ("exact", "Exact", len(record["minimum_indices"])),
            ]
        )
        rows.append(
            f'<div class="witness-count-row"><span>{ESC(title)}</span><div>{bars}</div></div>'
        )
    return '<div class="witness-count-chart">' + "".join(rows) + "</div>"


def witness_comparison(summary):
    row = summary["witness"]
    if row["complete"] == 0:
        return "No fixed inspection completed; all integrity errors remain visible."
    if row["exact_total_writes"] == row["greedy_total_writes"]:
        return (
            f"Exact and reverse greedy retained the same total: {row['exact_total_writes']} "
            f"writes across {row['complete']} completed inspections, from "
            f"{row['full_total_writes']} in the full traces. Exact produced a smaller "
            f"witness in {row['exact_smaller_than_greedy']} cases."
        )
    return (
        f"Exact retained {row['exact_total_writes']} writes, reverse greedy "
        f"{row['greedy_total_writes']} and the full traces {row['full_total_writes']}, "
        f"across {row['complete']} completed inspections. Exact produced a smaller "
        f"witness in {row['exact_smaller_than_greedy']} cases."
    )


def main():
    provenance_spec = importlib.util.spec_from_file_location(
        "amended_provenance", WEB / "amended_provenance.py"
    )
    provenance_gate = importlib.util.module_from_spec(provenance_spec)
    provenance_spec.loader.exec_module(provenance_gate)
    report, amendment = provenance_gate.load(ROOT)
    if (
        report.get("passed") is not True
        or report.get("native_recomputed") is not True
        or report.get("source_reconstructed") is not True
    ):
        raise ValueError("A complete local independent native validation is required")
    spec = importlib.util.spec_from_file_location(
        "independent_checker",
        ROOT / "validation_addon/check_results_observations.py",
    )
    checker = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(checker)
    _, freeze_sha = checker.verify_freeze(ROOT)
    if report["freeze_sha256"] != freeze_sha or report["checker_sha256"] != sha(
        ROOT / "validation_addon/check_results_observations.py"
    ):
        raise ValueError("Independent validation identity changed")
    for name, expected in report["artifact_sha256"].items():
        if sha(checker.safe_path(ROOT, name)) != expected:
            raise ValueError(f"Validated artifact changed: {name}")
    frozen = read("results/freeze.json")
    checker.check_execution(ROOT, frozen, freeze_sha)
    prepared, tasks, cohort = (
        read("data/cases.json"),
        read("data/tasks.json"),
        read("results/cohort.json"),
    )
    cases, noops, witnesses, summary = (
        stream("results/cases.jsonl.gz"),
        stream("results/noops.jsonl.gz"),
        read("results/witnesses.json"),
        read("results/summary.json"),
    )
    selected = checker.check_saved(
        prepared, tasks, cohort, cases, noops, witnesses, summary
    )
    payload = {
        "schema": "verdict-scope/application-v1",
        "cases": [project_case(row, source) for row, source in zip(cases, prepared)],
        "witnesses": [
            project_witness(row, source) for row, source in zip(witnesses, selected)
        ],
        "summary": summary,
        "validation_amendment": amendment,
    }
    e = summary["engineering"]
    title = {
        "met": "The receipt preserved the first verdict",
        "missed": "The receipt missed an engineering check",
        "inconclusive": "The engineering check is inconclusive",
    }[e["status"]]
    if e["status"] == "met":
        description = f"The adapter preserved its caller and matched the fresh-native first verdict in all {e['complete_episodes']} saved episodes. Fresh clones and complete restoration provided the same isolation behavior."
    else:
        description = f"{e['complete_episodes']} of 330 episodes produced complete grading records. The receipt had {e['pure_graph_mutations']} caller-mutation cases and {e['pure_vs_fresh_mismatches']} first-verdict mismatches; {e['integrity_error_cases']} integrity-error cases remain visible. The fixed engineering target is {e['status']}."
    counts = "".join(
        f"<div><dt>{label}</dt><dd>{value}</dd></div>"
        for label, value in [
            ("Saved episodes", len(cases)),
            ("Scripted no-op tasks", len(noops)),
            ("Fixed write inspections", len(witnesses)),
            (
                "Enumerated subsets",
                sum(len(row.get("subsets", [])) for row in witnesses),
            ),
        ]
    )
    values = {
        "STYLES": (WEB / "style.css").read_text(),
        "EDITOR": (WEB / "editor.html").read_text(),
        "PRIMARY_TITLE": ESC(title),
        "PRIMARY_COPY": ESC(description),
        "STUDY_COUNTS": counts,
        "FINDING_FIGURES": finding_figures(summary),
        "RESULT_TABLE": result_table(summary),
        "WITNESS_FIGURE": witness_chart(payload["witnesses"]),
        "WITNESS_COMPARISON": ESC(witness_comparison(summary)),
        "LIMIT_COPY": "The mutable graph boundary excludes function closures, module and tool-class globals. Selected native source inspection found no mutation of them. The native calculator, argument aliases, task-version differences and error events remain part of the explicit artifact scope.",
        "READING_COPY": "Reading covered the 39-page ABC paper, the 50-page τ-bench paper and the selected 56-file native dependency closure. The source ledger separates full text reading, figure inspection and declarative task parsing. Selected unlicensed ABC patches were read but not executed or redistributed.",
        "VALIDATION_COPY": "The original frozen checker failed because it expected a Boolean where the pinned native model serializes a float. A separate, explicitly post-run validator corrects only that type predicate. It reconstructed the source cohorts and replayed every fixed native episode, no-op and subset, without importing producer functions. All 24 original scientific files remain unchanged. Outside-alias restoration also has separate authored fixtures; public hashes alone do not establish alias identity.",
    }
    page = (WEB / "template.html").read_text()
    for key, value in values.items():
        page = page.replace(f"@@{key}@@", value)
    if "@@" in page:
        raise ValueError("An unresolved application token remains")
    markup_spec = importlib.util.spec_from_file_location(
        "application_markup", WEB / "check_markup.py"
    )
    markup = importlib.util.module_from_spec(markup_spec)
    markup_spec.loader.exec_module(markup)
    markup.check_page(page, (WEB / "app.js").read_text())
    destination = WEB / "dist"
    if destination.exists():
        shutil.rmtree(destination)
    destination.mkdir()
    (destination / "index.html").write_text(page)
    (destination / "data.json").write_text(
        json.dumps(payload, separators=(",", ":"), allow_nan=False) + "\n"
    )
    (destination / "summary.json").write_bytes(
        (ROOT / "results/summary.json").read_bytes()
    )
    provenance = {
        "scope": "Derived website projections after full local native validation and fresh independent saved-record recount",
        "scientific_commit": "190ad2e5680f8230fedf162d61b41e2a304806bc",
        "freeze_sha256": freeze_sha,
        "validation_sha256": sha(ROOT / "results/validation-observations.json"),
        "validation_amendment": amendment,
        "artifacts": report["artifact_sha256"],
    }
    (destination / "provenance.json").write_text(
        json.dumps(provenance, indent=2) + "\n"
    )
    for name in ("app.js", "icon.svg"):
        shutil.copyfile(WEB / name, destination / name)
    shutil.copytree(WEB / "fonts", destination / "fonts")
    error = (
        '<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><base href="/verdict-scope/"><meta name="robots" content="noindex"><title>Page not found · Verdict Scope</title><link rel="preload" href="fonts/instrument-sans/instrument-sans-normal-400-700-75-100-latin.woff2" as="font" type="font/woff2" crossorigin><style id="ui-page-styles">'
        + values["STYLES"]
        + '</style></head><body><main id="ui-content" class="wrap error-page"><p class="eyebrow">Verdict Scope · page not found</p><h1>This case is outside the saved suite</h1><p>The complete inspection and source records are on the main page.</p><a class="primary" href="/verdict-scope/">Return to the audit</a></main>'
        + values["EDITOR"]
        + "</body></html>"
    )
    markup.check_page(error, "")
    (destination / "404.html").write_text(error)
    print(
        json.dumps(
            {
                "cases": len(cases),
                "witnesses": len(witnesses),
                "application_bytes": (destination / "data.json").stat().st_size,
                "built_from_full_native_validation": True,
            }
        )
    )


if __name__ == "__main__":
    main()
