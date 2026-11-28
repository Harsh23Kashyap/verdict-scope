"""Exact finite write-deletion witnesses under one shared state-only predicate."""

from itertools import combinations


def explain(write_indices, evaluate):
    indices = tuple(write_indices)
    if len(indices) > 6 or tuple(sorted(set(indices))) != indices:
        raise ValueError(
            "Write positions must be unique, increasing and bounded by six"
        )
    cache = {}
    greedy_queries = []

    def query(kept, *, greedy=False):
        kept = tuple(kept)
        if greedy:
            greedy_queries.append(list(kept))
        if kept not in cache:
            result = evaluate(kept)
            if (
                type(result.get("state_equal")) is not bool
                or type(result.get("errors")) is not list
            ):
                raise ValueError(
                    "Witness predicate must expose a state result and all errors"
                )
            cache[kept] = result
        return cache[kept]["state_equal"]

    if not query(indices, greedy=True):
        raise ValueError(
            "The complete saved write trace does not reconstruct its own target"
        )
    greedy = indices
    changed = True
    while changed:
        changed = False
        for index in reversed(indices):
            if index not in greedy:
                continue
            candidate = tuple(item for item in greedy if item != index)
            if query(candidate, greedy=True):
                greedy = candidate
                changed = True
    complete = []
    for size in range(len(indices) + 1):
        for kept in combinations(indices, size):
            query(kept)
            complete.append({"kept": list(kept), **cache[kept]})
    valid = [tuple(row["kept"]) for row in complete if row["state_equal"]]
    minimum = min(valid, key=lambda kept: (len(kept), kept))
    return {
        "all_write_indices": list(indices),
        "minimum_indices": list(minimum),
        "greedy_indices": list(greedy),
        "subsets": complete,
        "exhaustive_subsets": 2 ** len(indices),
        "distinct_native_replays": len(cache),
        "greedy_predicate_queries": greedy_queries,
        "errorful_subsets_allowed": "State-only equality; all errors retained",
    }
