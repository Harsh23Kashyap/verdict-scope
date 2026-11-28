"""Seal the reviewed scientific bytes before any released-case execution."""

import hashlib
import json
from pathlib import Path
import platform

import pydantic


ROOT = Path(__file__).resolve().parents[1]


def scientific_paths():
    paths = [
        "PROTOCOL.md",
        "SOURCES.md",
        "requirements.lock",
        "data/cases.json",
        "data/tasks.json",
        "results/cohort.json",
        "results/native-manifest.json",
    ]
    paths.extend(
        path.relative_to(ROOT).as_posix()
        for folder in ("src", "scripts", "tests")
        for path in (ROOT / folder).glob("*.py")
    )
    return sorted(paths)


def main():
    targets = [
        ROOT / name
        for name in (
            "results/started.json",
            "results/cases.jsonl.gz",
            "results/noops.jsonl.gz",
            "results/witnesses.json",
        )
    ]
    if any(path.exists() for path in targets):
        raise FileExistsError(
            "Released-case outputs already exist; cannot claim a pre-score freeze"
        )
    files = {}
    for name in scientific_paths():
        path = ROOT / name
        if path.is_symlink() or not path.resolve().is_relative_to(ROOT):
            raise ValueError("Scientific input escaped the project")
        files[name] = hashlib.sha256(path.read_bytes()).hexdigest()
    result = {
        "schema": "verdict-scope/freeze-v1",
        "native_revision": "14bf0ef52e595922d597a38f32d3e8c0dce3a8f8",
        "files": files,
        "environment": {
            "python": platform.python_version(),
            "pydantic": pydantic.__version__,
            "python_hash_seed": "0",
        },
    }
    with (ROOT / "results/freeze.json").open("x") as stream:
        json.dump(result, stream, indent=2)
        stream.write("\n")
    print(
        json.dumps({"files": len(files), "frozen_before_released_case_execution": True})
    )


if __name__ == "__main__":
    main()
