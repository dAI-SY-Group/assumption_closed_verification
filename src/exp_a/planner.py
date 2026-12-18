"""Proposed transformation: jointly feasible, scope/method/version-guarded portfolios.

Distinct from the independent gold checker in reference.py. A portfolio is
*proposed*, never automatically admitted to the evidence ledger.
"""
from __future__ import annotations
from itertools import combinations
from time import perf_counter


def dependencies_current(item, claim):
    if not item.get("dependency_reviewed"):
        return False
    return all(claim["versions"].get(k) == v for k, v in item["dependencies"].items())


def admissible(item, claim, atom, *, proposed=False, refutations=()):
    if proposed:
        if item["status"] != "available":
            return False
    elif item["status"] != "proved" or not item.get("integrity", False):
        return False
    if item["claim_kind"] != "universal_model":
        return False
    if item["method"] not in claim["methods"] or item["method"] == "test_run":
        return False
    if item["scope_semantics"] != claim["scope_semantics"]:
        return False
    if item["clock_semantics"] != claim["clock_semantics"]:
        return False
    if item["event_semantics"] != claim["event_semantics"]:
        return False
    if not dependencies_current(item, claim) or atom not in item["scope_atoms"]:
        return False
    if proposed and item["kind"] == "bound":
        for r in refutations:
            if (r.get("validated") and r["edge"] == item["edge"] and atom in r["scope_atoms"]
                    and r["scope_semantics"] == claim["scope_semantics"]
                    and all(claim["versions"].get(k) == v for k, v in r["dependencies"].items())
                    and item["bound_ms"] < r["observed_ms"]):
                return False
    return True


def portfolio_compatible(selected):
    ids = {a["id"] for a in selected}
    for a in selected:
        if not set(a.get("requires", [])) <= ids:
            return False
        if set(a.get("excludes", [])) & ids:
            return False
    return True


def evaluate(case, selected=(), *, explain=False):
    """Check all atomic cells and declared causal paths with best applicable bounds."""
    claim = case["claim"]
    errors = []
    if not claim["assumptions_verified"]:
        errors.append("unverified-model-assumptions")
    if not claim["interface_verified"]:
        errors.append("missing-interface-certificate")
    if not portfolio_compatible(selected):
        errors.append("action-compatibility")
    cells = claim["scope_atoms"]
    if not any(claim["applicability"][atom] == "SAT" for atom in cells):
        errors.append("empty-established-model-scope")
    for atom in cells:
        app = claim["applicability"][atom]
        if app == "UNSAT":
            continue  # only when asserted as established for complete stated model
        if app != "SAT":
            errors.append(f"applicability-unknown:{atom}")
            continue
        for a in selected:
            if atom in a["scope_atoms"] and not admissible(a, claim, atom, proposed=True,
                                                              refutations=case["refutations"]):
                errors.append(f"ineligible-action:{a['id']}:{atom}")
        eligible_evidence = [e for e in case["evidence"] if admissible(e, claim, atom)]
        eligible_actions = [a for a in selected if admissible(a, claim, atom, proposed=True,
                                                             refutations=case["refutations"])]
        bounds = {}
        delivery = set()
        tokens = set()
        for item in eligible_evidence + eligible_actions:
            if item["kind"] == "bound":
                e = item["edge"]
                bounds[e] = min(bounds.get(e, 10**12), item["bound_ms"])
            elif item["kind"] == "delivery":
                delivery.add(item["edge"])
            else:
                tokens.add(item["token"])
        for token in case["required_tokens"]:
            if token not in tokens:
                errors.append(f"missing-token:{atom}:{token}")
        for edge in case["required_delivery"]:
            if edge not in delivery:
                errors.append(f"missing-delivery:{atom}:{edge}")
        for pno, path in enumerate(case["paths"]):
            if any(e not in bounds for e in path):
                errors.append(f"missing-bound:{atom}:path{pno}")
            elif sum(bounds[e] for e in path) > claim["deadline_ms"]:
                errors.append(f"over-deadline:{atom}:path{pno}")
    # Selected actions are required to be individually admissible for at least one
    # target atom; a nominally compatible but out-of-scope action is not a valid portfolio.
    for a in selected:
        if not any(claim["applicability"][atom] == "SAT" and
                   admissible(a, claim, atom, proposed=True, refutations=case["refutations"])
                   for atom in cells):
            errors.append(f"no-applicable-cell:{a['id']}")
    return {"feasible": not errors, "blockers": sorted(set(errors))} if explain else not errors


def portfolios(case):
    """Every inclusion-minimal feasible portfolio; deterministic cost-first order.

    Enumerate by cardinality, omitting supersets of already found feasible sets.
    Prerequisite closures are respected. Negative task cost is disallowed by
    validation. This remains exponential in the worst case.
    """
    t0 = perf_counter()
    actions = case["actions"]
    minimal_masks = []
    visited = 0
    for r in range(len(actions) + 1):
        for combo in combinations(range(len(actions)), r):
            mask = sum(1 << i for i in combo)
            if any((mask & m) == m for m in minimal_masks):
                continue
            visited += 1
            if evaluate(case, [actions[i] for i in combo]):
                minimal_masks.append(mask)
    result = []
    for mask in minimal_masks:
        subset = [a for i, a in enumerate(actions) if mask & (1 << i)]
        result.append({"actions": sorted(a["id"] for a in subset),
                       "estimated_cost": sum(a["estimated_cost"] for a in subset)})
    result.sort(key=lambda row: (row["estimated_cost"], row["actions"]))
    return {"portfolios": result, "evaluated_subsets": visited,
            "runtime_s": perf_counter() - t0, "search_space": 2**len(actions)}


def qualify(case):
    out = evaluate(case, [], explain=True)
    return {"verdict": "model_relative_supported" if out["feasible"] else "open",
            "claim_kind": case["claim"]["kind"], "blockers": out["blockers"]}

