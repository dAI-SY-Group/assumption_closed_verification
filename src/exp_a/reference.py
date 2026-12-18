"""Independent gold implementation for the declared finite abstraction.

Intentionally does not import exp_a.planner. This implementation checks
integer-valued bounded traces by reachable-time bitsets, and searches *all*
2**m candidate action subsets before filtering minimal sets. It thereby
checks both the planning algorithm and its objective/minimality rule.

Both implementations necessarily share the stipulated *model assumptions*;
this is software regression, not an independent expert safety adjudication.
"""
from __future__ import annotations
from itertools import product
from functools import lru_cache
from time import perf_counter


@lru_cache(maxsize=65536)
def violation_possible(bounds: tuple[int, ...], deadline: int) -> bool:
    """Finite-trace reachability, not path-sum implementation.

    Assume each edge admits any integer delay 0...upper bound, independently.
    Compute which elapsed times can arise; a value > deadline is a witness.
    This is exact for the declared rectangular bounded-delay model.
    """
    possibilities = 1  # bit i = elapsed time i reachable
    for upper in bounds:
        shifted = 0
        for delta in range(upper + 1):
            shifted |= possibilities << delta
        possibilities = shifted
    return (possibilities >> (deadline + 1)) != 0


def _usable(entry: dict, cl: dict, atom: str, planned: bool, refutations: list) -> bool:
    if atom not in entry["scope_atoms"]:
        return False
    if entry["scope_semantics"] != cl["scope_semantics"]:
        return False
    if entry["clock_semantics"] != cl["clock_semantics"] or entry["event_semantics"] != cl["event_semantics"]:
        return False
    if entry["claim_kind"] != cl["kind"] or entry["method"] not in cl["methods"] or entry["method"] == "test_run":
        return False
    if not entry["dependency_reviewed"]:
        return False
    for component, version in entry["dependencies"].items():
        if component not in cl["versions"] or cl["versions"][component] != version:
            return False
    if planned:
        if entry["status"] != "available":
            return False
        if entry["kind"] == "bound":
            for r in refutations:
                if not r["validated"]:
                    continue
                if r["edge"] != entry["edge"] or atom not in r["scope_atoms"]:
                    continue
                if r["scope_semantics"] != cl["scope_semantics"]:
                    continue
                if not all(cl["versions"].get(d) == v for d, v in r["dependencies"].items()):
                    continue
                if entry["bound_ms"] < r["observed_ms"]:
                    return False
    else:
        if entry["status"] != "proved" or not entry["integrity"]:
            return False
    return True


def _feasible_reference(case, chosen_indices: frozenset[int]):
    c = case["claim"]
    if c["assumptions_verified"] is not True or c["interface_verified"] is not True:
        return False
    if not any(c["applicability"][atom] == "SAT" for atom in c["scope_atoms"]):
        return False
    selected = [case["actions"][i] for i in chosen_indices]
    chosen_ids = {a["id"] for a in selected}
    for a in selected:
        if any(id_ not in chosen_ids for id_ in a.get("requires", [])):
            return False
        if any(id_ in chosen_ids for id_ in a.get("excludes", [])):
            return False
        if not any(c["applicability"][atom] == "SAT" and
                   _usable(a, c, atom, True, case["refutations"])
                   for atom in c["scope_atoms"]):
            return False
    for atom in c["scope_atoms"]:
        app = c["applicability"][atom]
        if app == "UNSAT":
            continue
        if app != "SAT":
            return False
        for a in selected:
            if atom in a["scope_atoms"] and not _usable(a, c, atom, True, case["refutations"]):
                return False
        available = []
        for e in case["evidence"]:
            if _usable(e, c, atom, False, ()): available.append(e)
        for a in selected:
            if _usable(a, c, atom, True, case["refutations"]): available.append(a)
        for must in case["required_tokens"]:
            if not any(x["kind"] == "token" and x["token"] == must for x in available):
                return False
        for edge in case["required_delivery"]:
            if not any(x["kind"] == "delivery" and x["edge"] == edge for x in available):
                return False
        for route in case["paths"]:
            upper_limits = []
            for edge in route:
                found = [x["bound_ms"] for x in available if x["kind"] == "bound" and x["edge"] == edge]
                if not found:
                    return False
                upper_limits.append(min(found))
            if violation_possible(tuple(upper_limits), c["deadline_ms"]):
                return False
    return True


def gold_portfolios(case):
    """No early pruning: all subsets, then all proper-subset minimality tests."""
    start = perf_counter()
    m = len(case["actions"])
    if m > 14:
        raise ValueError("Gold subset enumerator limited to <=14 actions; use scaling runner for larger m")
    feasible = []
    for flags in product((False, True), repeat=m):
        chosen = frozenset(i for i, active in enumerate(flags) if active)
        if _feasible_reference(case, chosen): feasible.append(chosen)
    minimal = []
    for s in feasible:
        if not any(t < s for t in feasible):
            picks = [case["actions"][i] for i in s]
            minimal.append({"actions": sorted(a["id"] for a in picks),
                            "estimated_cost": sum(a["estimated_cost"] for a in picks)})
    minimal.sort(key=lambda x: (x["estimated_cost"], x["actions"]))
    return {"portfolios": minimal, "feasible_subset_count": len(feasible),
            "runtime_s": perf_counter() - start, "reference_subsets": 2**m}


def gold_qualification(case):
    return "model_relative_supported" if _feasible_reference(case, frozenset()) else "open"


