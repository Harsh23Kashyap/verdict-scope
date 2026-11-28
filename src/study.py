"""Finite native grading comparisons and write witnesses; no provider execution."""

from copy import deepcopy

from src.isolation import GraphSnapshot, restored_call
from src.native import caller_value, pure_receipt, replay
from src.records import digest
from src.witness import explain


def component_hashes(env):
    return {name: digest(value) for name, value in caller_value(env).items()}


def grade(env, function):
    before = component_hashes(env)
    graph = GraphSnapshot(env)
    try:
        value = function()
        result = value if type(value) is dict else value.model_dump()
        result = deepcopy(result)
        digest(result)
        status, error = "complete", None
    except Exception as exception:
        result = None
        status = "error"
        error = {"type": type(exception).__name__, "message": str(exception)}
    return {
        "status": status,
        "result": result,
        "before": before,
        "after": component_hashes(env),
        "graph_unchanged": graph.unchanged(),
        "error": error,
    }


def measure_case(runtime, record, *, noop=False):
    domain = record["domain"]
    identifier = (
        [domain, record["task_id"]]
        if noop
        else [record["file"], record["task_id"], record["trial"]]
    )
    events = []
    try:
        env = runtime.make(domain, record["task"])
        if not noop:
            replay(runtime, env, record["actions"], events=events)
        candidate = {
            "state_sha256": digest(env.data),
            "native_state_sha256": env.get_data_hash(),
            "task_sha256": digest(env.task.model_dump()),
            "actions_sha256": digest([action.model_dump() for action in env.actions]),
        }
        count = 1 if noop else 3
        arms = {}
        for arm in ("native", "fresh", "restore", "pure"):
            caller = deepcopy(env)
            rows = []
            for _ in range(count):

                def function():
                    if arm == "native":
                        return caller.calculate_reward()
                    if arm == "fresh":
                        return deepcopy(caller).calculate_reward()
                    if arm == "restore":
                        return restored_call(caller, caller.calculate_reward)
                    return pure_receipt(runtime, caller, domain)

                rows.append(grade(caller, function))
            arms[arm] = rows
        return {
            "case": identifier,
            "domain": domain,
            "status": "complete",
            "error": None,
            "termination": "scripted_noop" if noop else record["termination"],
            "candidate": candidate,
            "replay_events": events,
            "arms": arms,
        }
    except Exception as exception:
        return {
            "case": identifier,
            "domain": domain,
            "status": "integrity_error",
            "error": {"type": type(exception).__name__, "message": str(exception)},
            "replay_events": events,
        }


def explain_case(runtime, record, write_tools):
    identifier = [record["file"], record["task_id"], record["trial"]]
    domain = record["domain"]
    try:
        full = runtime.make(domain, record["task"])
        replay(runtime, full, record["actions"])
        target = digest(full.data)
        indices = [
            i
            for i, action in enumerate(record["actions"])
            if action["name"] in write_tools
        ]

        def evaluate(kept):
            env = runtime.make(domain, record["task"])
            events = replay(
                runtime,
                env,
                record["actions"],
                retained_writes=kept,
                write_tools=write_tools,
            )
            state = digest(env.data)
            return {
                "state_sha256": state,
                "state_equal": state == target,
                "replay_events": events,
                "errors": [
                    event
                    for event in events
                    if event["status"]
                    in ("native_exception", "native_error_string", "unknown_action")
                ],
            }

        return {
            "case": identifier,
            "domain": domain,
            "status": "complete",
            "error": None,
            "target_sha256": target,
            "write_indices": indices,
            "target_replay_count": 1,
            **explain(indices, evaluate),
        }
    except Exception as exception:
        return {
            "case": identifier,
            "domain": domain,
            "status": "integrity_error",
            "error": {"type": type(exception).__name__, "message": str(exception)},
        }


def summarize(cases, noops, witnesses):
    expected_cases = {
        (f"{agent}-{domain}.json", task_id, 0)
        for agent in ("gpt-4o", "sonnet-35-new")
        for domain, number in (("airline", 50), ("retail", 115))
        for task_id in range(number)
    }
    counts = {
        "episodes": len(cases),
        "noops": len(noops),
        "explanations": len(witnesses),
        "subsets": sum(len(row.get("subsets", [])) for row in witnesses),
    }
    valid = [row for row in cases if row["status"] == "complete"]
    arm_errors = sum(
        any(
            grade["status"] != "complete"
            for grades in row["arms"].values()
            for grade in grades
        )
        for row in valid
    )
    complete = [
        row
        for row in valid
        if all(
            grade["status"] == "complete"
            for grades in row["arms"].values()
            for grade in grades
        )
    ]
    engineering = {
        "cohort_exact": len(cases) == 330
        and {tuple(row["case"]) for row in cases} == expected_cases,
        "complete_episodes": len(complete),
        "integrity_error_cases": len(cases) - len(valid) + arm_errors,
        "pure_graph_mutations": sum(
            any(not g["graph_unchanged"] for g in row["arms"]["pure"])
            for row in complete
        ),
        "fresh_graph_mutations": sum(
            any(not g["graph_unchanged"] for g in row["arms"]["fresh"])
            for row in complete
        ),
        "restore_graph_mutations": sum(
            any(not g["graph_unchanged"] for g in row["arms"]["restore"])
            for row in complete
        ),
        "pure_nonrepeatable": sum(
            len({digest(g["result"]) for g in row["arms"]["pure"]}) != 1
            for row in complete
        ),
        "fresh_nonrepeatable": sum(
            len({digest(g["result"]) for g in row["arms"]["fresh"]}) != 1
            for row in complete
        ),
        "restore_nonrepeatable": sum(
            len({digest(g["result"]) for g in row["arms"]["restore"]}) != 1
            for row in complete
        ),
        "restore_vs_fresh_mismatches": sum(
            row["arms"]["restore"][0]["result"]["reward"]
            != row["arms"]["fresh"][0]["result"]["reward"]
            for row in complete
        ),
        "pure_vs_fresh_mismatches": sum(
            row["arms"]["pure"][0]["result"]["reward"]
            != row["arms"]["fresh"][0]["result"]["reward"]
            for row in complete
        ),
    }
    engineering["status"] = (
        "inconclusive"
        if engineering["integrity_error_cases"] or not engineering["cohort_exact"]
        else (
            "missed"
            if any(
                engineering[k]
                for k in (
                    "pure_graph_mutations",
                    "fresh_graph_mutations",
                    "restore_graph_mutations",
                    "pure_nonrepeatable",
                    "fresh_nonrepeatable",
                    "restore_nonrepeatable",
                    "restore_vs_fresh_mismatches",
                    "pure_vs_fresh_mismatches",
                )
            )
            else "met"
        )
    )
    native = {
        "graph_mutation_cases": sum(
            any(not g["graph_unchanged"] for g in row["arms"]["native"])
            for row in complete
        ),
        "changed_first_to_later_reward": sum(
            len({g["result"]["reward"] for g in row["arms"]["native"]}) != 1
            for row in complete
        ),
        "component_value_mutations": {
            name: sum(
                any(
                    g["before"][name] != g["after"][name] for g in row["arms"]["native"]
                )
                for row in complete
            )
            for name in ("data", "task", "actions", "user_messages")
        },
    }
    noops_complete = [
        row
        for row in noops
        if row["status"] == "complete"
        and all(g["status"] == "complete" for gs in row["arms"].values() for g in gs)
    ]
    noop_summary = {
        "complete": len(noops_complete),
        "integrity_error_cases": len(noops) - len(noops_complete),
        "native_first_pass": sum(
            row["arms"]["native"][0]["result"]["reward"] == 1 for row in noops_complete
        ),
        "pure_pass": sum(
            row["arms"]["pure"][0]["result"]["reward"] == 1 for row in noops_complete
        ),
    }
    explained = [row for row in witnesses if row["status"] == "complete"]
    witness_summary = {
        "complete": len(explained),
        "integrity_error_cases": len(witnesses) - len(explained),
        "full_total_writes": sum(len(row["all_write_indices"]) for row in explained),
        "exact_total_writes": sum(len(row["minimum_indices"]) for row in explained),
        "greedy_total_writes": sum(len(row["greedy_indices"]) for row in explained),
        "exact_smaller_than_greedy": sum(
            len(row["minimum_indices"]) < len(row["greedy_indices"])
            for row in explained
        ),
        "errorful_subsets": sum(
            bool(subset["errors"]) for row in explained for subset in row["subsets"]
        ),
        "zero_write_witnesses": sum(not row["minimum_indices"] for row in explained),
    }
    strata = []
    for domain in ("airline", "retail"):
        for prefix in ("gpt-4o", "sonnet-35-new"):
            selected = [
                row
                for row in complete
                if row["domain"] == domain and row["case"][0].startswith(prefix)
            ]
            strata.append(
                {
                    "domain": domain,
                    "agent": prefix,
                    "complete_episodes": len(selected),
                    "native_graph_mutations": sum(
                        any(not g["graph_unchanged"] for g in row["arms"]["native"])
                        for row in selected
                    ),
                    "native_reward_changes": sum(
                        len({g["result"]["reward"] for g in row["arms"]["native"]}) != 1
                        for row in selected
                    ),
                }
            )
    return {
        "schema": "verdict-scope/summary-v1",
        "counts": counts,
        "engineering": engineering,
        "native": native,
        "noops": noop_summary,
        "witness": witness_summary,
        "strata": strata,
    }
