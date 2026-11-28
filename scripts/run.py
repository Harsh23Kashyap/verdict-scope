"""Run the reviewed, frozen native suite once, retaining every fixed case."""

import gzip
import hashlib
import json
import os
from pathlib import Path
import platform
import time

import pydantic
from src.native import Runtime, PROVIDER_ATTEMPTS, REVISION
from src.records import loads
from src.study import measure_case, explain_case, summarize
from scripts.freeze import scientific_paths


ROOT = Path(__file__).resolve().parents[1]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_freeze():
    path = ROOT / "results/freeze.json"
    freeze = loads(path.read_text())
    if (
        freeze["schema"] != "verdict-scope/freeze-v1"
        or freeze["native_revision"] != REVISION
    ):
        raise ValueError("Incorrect scientific freeze")
    if set(freeze["files"]) != set(scientific_paths()):
        raise ValueError("Scientific freeze coverage changed")
    for name, expected in freeze["files"].items():
        local = ROOT / name
        if local.is_symlink() or not local.resolve().is_relative_to(ROOT):
            raise ValueError("Frozen path escaped the project")
        if sha(local) != expected:
            raise ValueError(f"Frozen scientific bytes changed: {name}")
    if (
        platform.python_version() != freeze["environment"]["python"]
        or pydantic.__version__ != freeze["environment"]["pydantic"]
    ):
        raise ValueError("Scientific runtime differs from frozen versions")
    if os.environ.get("PYTHONHASHSEED") != "0":
        raise ValueError("Launch with PYTHONHASHSEED=0 before interpreter startup")
    return sha(path)


def write_new(name, value):
    with (ROOT / name).open("x") as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write("\n")


def stream_cases(path, records, function):
    results = []
    with gzip.open(ROOT / path, "xt", encoding="utf-8") as stream:
        for index, record in enumerate(records):
            result = function(record)
            results.append(result)
            stream.write(
                json.dumps(result, separators=(",", ":"), allow_nan=False) + "\n"
            )
            stream.flush()
            if (index + 1) % 30 == 0 or index + 1 == len(records):
                print(
                    json.dumps(
                        {
                            "artifact": path,
                            "completed": index + 1,
                            "fixed_total": len(records),
                        }
                    ),
                    flush=True,
                )
    return results


def main():
    freeze_sha = check_freeze()
    targets = [
        "results/started.json",
        "results/cases.jsonl.gz",
        "results/noops.jsonl.gz",
        "results/witnesses.json",
        "results/summary.json",
        "results/execution.json",
    ]
    if any((ROOT / name).exists() for name in targets):
        raise FileExistsError(
            "A planned output already exists; preserve the attempt rather than overwrite"
        )
    write_new(
        "results/started.json",
        {
            "schema": "verdict-scope/started-v1",
            "freeze_sha256": freeze_sha,
            "python": platform.python_version(),
            "pydantic": pydantic.__version__,
            "python_hash_seed": os.environ["PYTHONHASHSEED"],
            "provider_calls_permitted": False,
        },
    )
    start = time.perf_counter()
    runtime = Runtime(loads((ROOT / "results/native-manifest.json").read_text()))
    source_cases = loads((ROOT / "data/cases.json").read_text())
    tasks = loads((ROOT / "data/tasks.json").read_text())
    cohort = loads((ROOT / "results/cohort.json").read_text())
    cases = stream_cases(
        "results/cases.jsonl.gz",
        source_cases,
        lambda record: measure_case(runtime, record),
    )
    noops = stream_cases(
        "results/noops.jsonl.gz",
        tasks,
        lambda record: measure_case(runtime, record, noop=True),
    )
    by_id = {(row["file"], row["task_id"], row["trial"]): row for row in source_cases}
    witnesses = [
        explain_case(
            runtime,
            by_id[row["file"], row["task_id"], row["trial"]],
            cohort["state_mutating_tools"][row["domain"]],
        )
        for row in cohort["explanation_cases"]
    ]
    write_new("results/witnesses.json", witnesses)
    write_new("results/summary.json", summarize(cases, noops, witnesses))
    write_new(
        "results/execution.json",
        {
            "schema": "verdict-scope/execution-v1",
            "freeze_sha256": freeze_sha,
            "source_revision": REVISION,
            "shared_machine_seconds": time.perf_counter() - start,
            "provider_attempts": len(PROVIDER_ATTEMPTS),
            "artifacts": {
                name: sha(ROOT / name)
                for name in targets
                if name != "results/execution.json"
            },
        },
    )


if __name__ == "__main__":
    main()
