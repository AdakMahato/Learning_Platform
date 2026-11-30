"""Arc 11 engine tests against the independent oracle (cc11_reference) and the design's hand-derived counts, plus agreement between the gate keys and the engine."""

from __future__ import annotations

import random

import pytest

from components.cognitive_computing import cc11_model as M
from components.cognitive_computing import cc11_reference as R
from components.cognitive_computing import cc11_scenarios as S
from components.cognitive_computing.cc11_keys import KEYS


def K(gid, fid):
    return next(f for f in KEYS[gid]["fields"] if f["id"] == fid)["key"]


def test_solutions_and_spaces_match_brute_force():
    pairs = [(S.CSP1, R.CSP1), (S.CSP2, R.CSP2), (S.CSP3, R.CSP3), (S.CSP4, R.CSP4), (S.H, R.H), (S.HU, R.HU)]
    for e, r in pairs:
        assert len(M.solutions(e)) == len(R.all_solutions(r)), e.name
    assert [len(M.solutions(p)) for p in (S.CSP1, S.CSP2, S.CSP3, S.CSP4, S.H, S.HU)] == [7, 0, 18, 0, 25, 0]
    assert (M.search_space(S.CSP1), M.search_space(S.CSP1, True), M.search_space(S.H), M.search_space(S.H, True)) == (81, 54, 4096, 2304)
    best = M.best_plan(M.solutions(S.CSP1), S.CSP1.vars)
    assert tuple(best.values()) == (1, 2, 1, 2) and M.cost(best) == 6
    assert tuple(M.best_plan(M.solutions(S.H), S.H.vars).values()) == (1, 2, 3, 1, 2, 3)
    assert sorted(M.cost(s) for s in M.solutions(S.CSP1)) == [6, 7, 7, 8, 9, 9, 10]


def test_ac3_against_the_oracle_and_the_design_traces():
    for e, r in ((S.CSP1, R.CSP1), (S.CSP2, R.CSP2), (S.CSP3, R.CSP3), (S.CSP4, R.CSP4), (S.H, R.H), (S.HU, R.HU)):
        a = M.ac3(e)
        ok, dom, steps = R.ac3_steps(r)
        assert (a["ok"], a["steps"]) == (ok, steps), e.name
        if ok:
            assert {v: list(x) for v, x in a["dom"].items()} == {v: list(x) for v, x in dom.items()}
    a = M.ac3(S.CSP1)
    assert a["steps"] == 9 and a["dom"] == {"P": [1, 2], "V": [2, 3], "S": [1, 2], "C": [2, 3]}
    assert [s for s, _, rem, _, _ in a["log"] if rem] == [2, 4, 5] and a["log"][3][4] == [("C", "P")]
    assert a["queue0"][0] == ("C", "P") and a["queue0"][-1] == ("V", "S") and len(a["queue0"]) == 8
    w = M.ac3(S.CSP2)
    assert not w["ok"] and w["wipeout"] == ("V", 6)
    assert M.ac3(S.CSP4)["steps"] == 20 and sum(len(x) for x in M.ac3(S.CSP4)["dom"].values()) == 21
    h = M.ac3(S.H)
    assert h["steps"] == 18 and sum(len(x) for x in apply(S.H)) - sum(len(x) for x in h["dom"].values()) == 7
    assert M.ac3(S.HU)["wipeout"] == ("J2", 5)


def apply(csp):
    return list(M.apply_unary(csp)[0].values())


def test_search_node_counts_match_the_oracle_and_the_design():
    for p, r in ((S.CSP5, None),):
        pass
    counts = {k: M.solve(S.CSP5, *k, find_all=True)["nodes"] for k in (("static", "lex", "none"), ("static", "lex", "fc"), ("mrv", "lex", "fc"), ("mrv_deg", "lex", "fc"))}
    assert list(counts.values()) == [1335, 444, 444, 15]
    r5 = R.problem(S.CSP5.vars, S.CSP5.dom, [], list(S.CSP5.binary))
    assert R.count_nodes(r5, "static", False) == 1335 and R.count_nodes(r5, "static", True) == 444 and R.count_nodes(r5, "mrv_deg", True) == 15
    assert R.count_nodes(R.CSP4, "mrv_deg", True) == M.solve(S.CSP4, "mrv_deg", "lex", "fc", find_all=True)["nodes"] == 15
    assert M.solve(S.CSP4, "static", "lex", "none", find_all=True)["nodes"] == 48
    p1 = [M.solve(S.CSP1, *k) for k in (("static", "lex", "none"), ("static", "lex", "fc"))]
    assert [(r["nodes"], r["backtracks"]) for r in p1] == [(5, 1), (4, 0)] and p1[0]["solution"] == {"P": 1, "V": 2, "S": 1, "C": 2}
    assert [M.solve(S.H, *k)["nodes"] for k in S.STRATEGIES.values()] == [11, 6, 9, 6]
    assert M.solve(S.CSP2, "static", "lex", "none", find_all=True)["nodes"] == 24 and M.solve(S.CSP2, "static", "lex", "fc", find_all=True)["nodes"] == 7
    mrv = M.solve(S.CSP1, "mrv", "lex", "fc")
    assert mrv["nodes"] == 4 and [t[1] for t in mrv["trace"]] == ["V", "P", "C", "S"]
    lcv = M.solve(S.CSP1, "mrv_deg", "lcv", "fc")
    assert lcv["nodes"] == 4 and tuple(lcv["solution"][v] for v in S.CSP1.vars) == (1, 3, 1, 3)
    pre = M.solve(S.CSP1, "static", "lex", "none", preprocess_ac3=True)
    assert pre["nodes"] == 4 and pre["backtracks"] == 0
    rev = M.Csp("rev", tuple(reversed(S.CSP1.vars)), S.CSP1.dom, S.CSP1.unary, S.CSP1.binary)
    assert (M.solve(rev, "static", "lex", "none")["nodes"], M.solve(rev, "static", "lex", "none")["backtracks"]) == (8, 4)
    assert M.solve(rev, "static", "lex", "fc")["nodes"] == 5


def test_budget_status_and_net_value():
    capped = M.solve(S.CSP5, "static", "lex", "none", node_limit=100, find_all=True)
    assert capped["status"] == "budget exhausted" and capped["nodes"] == 100 and capped["backtracks"] == 98 and capped["solutions"] == 0
    assert M.net_value(capped, 100) == pytest.approx(-5.0)
    done = M.solve(S.CSP5, "mrv_deg", "lex", "fc", node_limit=100, find_all=True)
    assert done["status"] == "unsatisfiable" and M.net_value(done, done["nodes"]) == pytest.approx(59.25)
    assert M.net_value("solved", 7) == pytest.approx(59.65) and M.net_value("solved", 6) == pytest.approx(59.7)
    assert M.net_value("unsatisfiable", 0, 6) == pytest.approx(59.88)
    assert sum(3 ** k for k in range(1, 8)) == 3279 and 3279 * 0.05 == pytest.approx(163.95)
    for cap in (10, 14):
        assert M.solve(S.CSP5, "mrv_deg", "lex", "fc", node_limit=cap, find_all=True)["status"] == "budget exhausted"
    assert M.solve(S.CSP5, "mrv_deg", "lex", "fc", node_limit=15, find_all=True)["status"] == "unsatisfiable"


def test_conflict_sets_repairs_and_validation():
    cs = M.minimal_conflict_set(S.HU)
    assert cs == ["J1<J2", "J2<J3", "J3<J1"] and R.smallest_conflict_size(R.HU) == 3
    k4 = M.minimal_conflict_set(S.CSP4)
    assert sorted(k4) == sorted(["R1!=R2", "R1!=R3", "R2!=R3", "R2!=R4", "R3!=R4", "R1!=R4"]) and R.smallest_conflict_size(R.CSP4) == 6
    assert M.minimal_conflict_set(S.CSP1) is None
    typo = S.CSP1.replace_binary("V!=S", ("V", "<", "S"))
    assert len(M.solutions(typo)) == 0 and sorted(M.minimal_conflict_set(typo)) == ["P<V", "S<C", "V<S"]
    assert [len(M.solutions(q)) for q in (S.CSP2.with_domain((1, 2, 3, 4)), S.CSP2.without("P<V"), S.CSP2.without("V<S"), S.CSP2.without("S<C"))] == [1, 3, 9, 3]
    assert len(M.solutions(S.HU.with_domain((1, 2, 3, 4, 5)))) == 0
    assert [M.tightness(S.CSP1, "P", "<", "V"), M.tightness(S.CSP1, "V", "!=", "S")] == pytest.approx([1 / 3, 2 / 3])
    for bad in (M.Csp("x", (), {}, (), ()), M.Csp("x", ("A",), {"A": ()}, (), ()), M.Csp("x", ("A", "B"), {"A": (1,), "B": (1,)}, (), (("A", "<", "Z"),)),
                M.Csp("x", ("A", "B"), {"A": (1,), "B": (1,)}, (), (("A", "<", "B"), ("A", "<", "B"))), M.Csp("x", ("A", "B"), {"A": (1,), "B": (1,)}, (), (("A", "~", "B"),))):
        with pytest.raises(M.ModelError):
            M.validate(bad)


def test_random_models_agree_with_brute_force_and_fc_never_costs_more():
    rng = random.Random(11)
    for _ in range(60):
        n = rng.randint(3, 5)
        vs = tuple("ABCDE"[:n])
        cons = tuple((a, rng.choice(["<", "!="]), b) for a in vs for b in vs if a < b and rng.random() < 0.5)
        p = M.Csp("rnd", vs, {v: (1, 2, 3) for v in vs}, (), cons)
        r = R.problem(vs, p.dom, [], list(cons))
        assert len(M.solutions(p)) == len(R.all_solutions(r))
        a = M.ac3(p)
        assert a["ok"] == R.ac3_steps(r)[0]
        if not a["ok"]:
            assert len(M.solutions(p)) == 0                        # AC-3 never reports unsatisfiable for a satisfiable CSP
        else:
            sols = M.solutions(p)
            assert all(s[v] in a["dom"][v] for s in sols for v in vs)       # AC-3 never removes a value that occurs in a solution
        plain, fc = M.solve(p, "static", "lex", "none", find_all=True), M.solve(p, "static", "lex", "fc", find_all=True)
        assert fc["nodes"] <= plain["nodes"] and plain["solutions"] == fc["solutions"] == len(M.solutions(p))
        assert M.solve(p, "static", "lex", "none", find_all=True)["trace"] == plain["trace"]          # deterministic


def test_gate_keys_reproduce_the_engine():
    assert K("m1_count", "solutions") == len(M.solutions(S.CSP1)) and K("m5_compare", "mrv_deg_fc") == M.solve(S.CSP5, "mrv_deg", "lex", "fc", find_all=True)["nodes"]
    assert K("m4_report", "steps") == M.ac3(S.CSP1)["steps"] and K("m8_solutions", "count") == 25 and K("m8_ac3", "steps") == M.ac3(S.H)["steps"]
    assert K("m6_wipeout", "step") == M.ac3(S.CSP2)["wipeout"][1] and K("m6_repairs", "B") == len(M.solutions(S.CSP2.without("P<V")))
    assert K("m8_choice", "net_B") == pytest.approx(M.net_value(M.solve(S.H, "static", "lex", "fc"), 6))
    assert K("m7_sweep", "smallest_cap") == 15
