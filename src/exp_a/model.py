"""Strict input validation for the finite-catalog experiment.

Schema is intentionally explicit.  All 'atoms' are externally reviewed,
mutually disjoint finite operating-condition cells. No continuous-ODD parser
or actual timing backend is implemented by this module.
"""
from __future__ import annotations
from copy import deepcopy

METHODS = frozenset(("exhaustive_model", "smt_model", "test_run"))
KINDS = frozenset(("bound", "delivery", "token"))


def validate_case(case: dict) -> dict:
    assert isinstance(case.get("id"), str), "case.id missing"
    claim = case["claim"]
    assert claim["kind"] == "universal_model", "Experiment A only supports model-universal planning"
    atoms = claim["scope_atoms"]
    assert atoms and len(set(atoms)) == len(atoms)
    assert claim["deadline_ms"] > 0
    assert isinstance(claim["versions"], dict)
    assert claim["scope_semantics"] and claim["clock_semantics"] and claim["event_semantics"]
    assert claim["methods"] and all(m in METHODS for m in claim["methods"])
    assert case["paths"] and all(p for p in case["paths"])
    declared_edges = set().union(*(set(p) for p in case["paths"]))
    assert set(case["required_delivery"]) <= declared_edges
    assert len(set(case["required_tokens"])) == len(case["required_tokens"])
    assert set(claim["applicability"]) == set(atoms)
    assert all(v in ("SAT", "UNSAT", "UNKNOWN") for v in claim["applicability"].values())
    actions = case["actions"]
    ids = [a["id"] for a in actions]
    assert len(ids) == len(set(ids))
    for obj in case["evidence"] + actions:
        assert obj["kind"] in KINDS
        assert obj["method"] in METHODS
        assert obj["claim_kind"] in ("universal_model", "finite_test", "probabilistic")
        assert set(obj["scope_atoms"])
        assert isinstance(obj["dependencies"], dict)
        if obj["kind"] == "bound":
            assert obj["edge"] in declared_edges and isinstance(obj["bound_ms"], int) and obj["bound_ms"] >= 0
        elif obj["kind"] == "delivery":
            assert obj["edge"] in declared_edges
        else:
            assert obj["token"]
        if obj in actions:
            assert obj["estimated_cost"] >= 0
            assert set(obj.get("requires", [])) <= set(ids)
            assert set(obj.get("excludes", [])) <= set(ids)
            assert obj["id"] not in set(obj.get("requires", [])) | set(obj.get("excludes", []))
    for r in case.get("refutations", []):
        assert r["edge"] in declared_edges and r["observed_ms"] >= 0 and r["validated"] in (True, False)
    return case


def record(kind: str, ident: str, scope: list[str], *, edge: str = "", token: str = "", bound: int = 0,
           dependencies: dict | None = None, method: str = "exhaustive_model", status: str = "proved",
           claim_kind: str = "universal_model", scope_semantics: str = "lux-v1", clock: str = "sim-clock-v1",
           event: str = "hazard-to-brake-v1", reviewed: bool = True, integrity: bool = True,
           estimated_cost: int | None = None, requires: list | None = None, excludes: list | None = None) -> dict:
    obj = dict(id=ident, kind=kind, scope_atoms=list(scope), scope_semantics=scope_semantics,
               claim_kind=claim_kind, method=method, clock_semantics=clock, event_semantics=event,
               dependencies=dict(dependencies or {}), dependency_reviewed=reviewed, integrity=integrity,
               status=status)
    if kind in ("bound", "delivery"):
        obj["edge"] = edge
    if kind == "bound":
        obj["bound_ms"] = bound
    if kind == "token":
        obj["token"] = token
    if estimated_cost is not None:
        obj["estimated_cost"] = estimated_cost
        obj["requires"] = list(requires or [])
        obj["excludes"] = list(excludes or [])
    return obj


def claim(scope: list[str], deadline: int, *, versions: dict | None = None,
          semantics: str = "lux-v1", applicability: dict | None = None,
          assumptions_verified: bool = True, interface_verified: bool = True) -> dict:
    return dict(kind="universal_model", scope_atoms=list(scope), deadline_ms=deadline,
                scope_semantics=semantics, clock_semantics="sim-clock-v1",
                event_semantics="hazard-to-brake-v1", methods=["exhaustive_model", "smt_model"],
                versions=dict(versions or {"perception": "p1", "controller": "c1", "arrival": "a1"}),
                applicability=dict(applicability or {s: "SAT" for s in scope}),
                assumptions_verified=assumptions_verified, interface_verified=interface_verified)


