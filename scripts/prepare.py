"""Materialize prespecified source inputs without reading historical reward values."""

import ast
import hashlib
import json
from pathlib import Path

from src.native import NATIVE
from src.records import candidate_actions, loads


ROOT = Path(__file__).resolve().parents[1]


def declaration(node):
    if isinstance(node, ast.Call):
        if (
            not isinstance(node.func, ast.Name)
            or node.func.id not in ("Task", "Action")
            or node.args
        ):
            raise ValueError("Unexpected task declaration call")
        if any(keyword.arg is None for keyword in node.keywords):
            raise ValueError("Expanded task keywords are unsupported")
        result = {keyword.arg: declaration(keyword.value) for keyword in node.keywords}
        if len(result) != len(node.keywords):
            raise ValueError("Duplicate task declaration key")
        if node.func.id == "Task":
            fields = ("user_id", "instruction", "actions", "outputs")
            if not set(fields).issubset(result) or set(result) - set(fields) - {
                "annotator"
            }:
                raise ValueError("Unknown or missing native Task constructor field")
            result = {name: result[name] for name in fields}
        elif set(result) != {"name", "kwargs"}:
            raise ValueError("Unknown or missing native Action constructor field")
        return result
    if isinstance(node, ast.List):
        return [declaration(item) for item in node.elts]
    if isinstance(node, ast.Dict):
        return {
            ast.literal_eval(key): declaration(value)
            for key, value in zip(node.keys, node.values)
        }
    return ast.literal_eval(node)


def active_tasks(domain):
    tree = ast.parse((NATIVE / f"tau_bench/envs/{domain}/tasks_test.py").read_text())
    assignments = [
        node
        for node in tree.body
        if isinstance(node, ast.Assign)
        and any(
            isinstance(target, ast.Name) and target.id in ("TASKS", "TASKS_TEST")
            for target in node.targets
        )
    ]
    if len(assignments) != 1:
        raise ValueError("Active task declaration is ambiguous")
    return declaration(assignments[0].value)


def write_new(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x") as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write("\n")


def main():
    structure = loads((ROOT / "analysis/intake-structure.json").read_text())
    acquisition = loads((ROOT / "analysis/tau-native-acquisition.json").read_text())
    for record in acquisition["files"]:
        if (
            hashlib.sha256((NATIVE / record["path"]).read_bytes()).hexdigest()
            != record["sha256"]
        ):
            raise ValueError("Native acquisition changed")
    historical = {}
    for name in sorted({row["file"] for row in structure["primary_cases"]}):
        rows = loads((NATIVE / "historical_trajectories" / name).read_text())
        historical[name] = {(row["task_id"], row["trial"]): row for row in rows}
        if len(historical[name]) != len(rows):
            raise ValueError("Duplicate historical episode key")
    cases = []
    for selected in structure["primary_cases"]:
        record = historical[selected["file"]][selected["task_id"], selected["trial"]]
        actions, termination = candidate_actions(record["traj"])
        cases.append(
            {
                **selected,
                "task": record["info"]["task"],
                "actions": actions,
                "termination": termination,
            }
        )
    tasks = [
        {"domain": domain, "task_id": index, "task": task}
        for domain in ("retail", "airline")
        for index, task in enumerate(active_tasks(domain))
    ]
    if (
        len(cases) != 330
        or len(tasks) != 165
        or structure["exhaustive_subset_total"] != 184
    ):
        raise ValueError("Prespecified input coverage changed")
    write_new(ROOT / "data/cases.json", cases)
    write_new(ROOT / "data/tasks.json", tasks)
    write_new(ROOT / "results/cohort.json", structure)
    write_new(ROOT / "results/native-manifest.json", acquisition["files"])
    print(
        json.dumps(
            {
                "released_episodes_parsed": len(cases),
                "scripted_noop_task_inputs": len(tasks),
                "fixed_explanation_cases": 16,
                "exhaustive_subsets": 184,
                "released_case_replay_or_grading": False,
                "stored_reward_values_accessed": False,
            }
        )
    )


if __name__ == "__main__":
    main()
