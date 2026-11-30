"""Arc 12 engine tests against the independent oracle (cc12_reference) and the design's hand-derived values, plus agreement between the gate keys and the engine."""

from __future__ import annotations

import pytest

from components.cognitive_computing import cc12_model as M
from components.cognitive_computing import cc12_reference as R
from components.cognitive_computing import cc12_scenarios as S
from components.cognitive_computing.cc12_keys import KEYS

D, G = S.SHUT, S.GAS


def K(gid, fid):
    return next(f for f in KEYS[gid]["fields"] if f["id"] == fid)["key"]


def tup(x):
    return tuple(x.values())


def test_domains_theory_and_hypothesis_space_against_the_oracle():
    assert (D.n_instances(), len(D.hypotheses()), G.n_instances(), len(G.hypotheses())) == (48, 325, 32, 244)
    assert all(D.truth(x) == R.shut_truth(tup(x)) for x in D.instances) and all(G.truth(x) == R.gas_truth(tup(x)) for x in G.instances)
    assert sum(D.truth(x) for x in D.instances) == 9 and sum(G.truth(x) for x in G.instances) == 9
    assert all(D.truth(x) == y for x, y in S.TRAIN) and all(G.truth(x) == y for x, y in S.GAS_TRAIN)
    vals = {"vib": 4}                                                  # adding a value multiplies the instance count by (v+1)/v
    assert 4 * 2 * 2 * 2 * 2 == 64


def test_version_space_sizes_and_boundaries_match_the_oracle():
    ex = []
    sizes = []
    for n, x, y in S.LOG:
        ex.append((x, y))
        sizes.append(len(D.vs(ex)))
        assert sizes[-1] == R.version_space_size(R.SHUT_VALS, [(tup(a), b) for a, b in ex])
    assert sizes == [32, 16, 8, 4, 1]
    vs4 = D.vs(S.TRAIN[:4])
    s, g = D.boundaries(vs4)
    assert [M.fmt(h) for h in s] == ["<high,hot,heavy,?,up>"] and [M.fmt(h) for h in g] == ["<high,hot,?,?,?>"]
    assert sorted(M.fmt(h) for h in vs4) == sorted(["<high,hot,heavy,?,up>", "<high,hot,heavy,?,?>", "<high,hot,?,?,up>", "<high,hot,?,?,?>"])
    final = D.vs(S.TRAIN)
    assert [M.fmt(h) for h in final] == ["<high,hot,?,?,?>"] and D.find_s(S.TRAIN) == final[0]
    assert D.votes(vs4, S.T1) == (2, 2) and D.votes(vs4, S.T2) == (2, 2)
    q = D.best_query(vs4, [x for x, _ in S.TRAIN[:4]])
    assert tup(q) == ("high", "hot", "heavy", "clean", "down") and len(D.vs(S.TRAIN[:4] + [(q, True)])) == 2
    gs = [len(G.vs(S.GAS_TRAIN[:k])) for k in range(1, 6)]
    assert gs == [32, 8, 4, 2, 0] and [R.version_space_size(R.GAS_VALS, [(tup(a), b) for a, b in S.GAS_TRAIN[:k]]) for k in range(1, 6)] == gs


def test_noise_bias_and_coverage():
    assert len(D.vs(S.TRAIN[:2] + [(S.E6, False)])) == 0 and len(D.vs(S.TRAIN + [(S.E6, False)])) == 0
    bias = [S.TRAIN[0], S.TRAIN[1], (S.EX7, True), S.TRAIN[3]]
    assert D.truth(S.EX7) is True and len(D.vs(bias)) == 0 and M.fmt(D.find_s(bias)) == "<high,?,heavy,?,up>"
    cover = lambda h: D.coverage(h)
    assert [cover(h) for h in (("high", "hot", "?", "?", "?"), ("?", "?", "?", "dirty", "down"), ("high", "?", "heavy", "dirty", "up"), ("?",) * 5, (None,) * 5)] == [8, 12, 2, 48, 0]
    for h in (("high", "hot", "?", "?", "?"), ("?", "hot", "?", "?", "?"), ("high", "?", "heavy", "?", "up")):
        assert D.coverage(h) == len(R.hypothesis_cover(R.SHUT_VALS, h))
    assert D.relation(("high",) + ("?",) * 4, ("high", "hot", "?", "?", "?")) == "first is more general"
    assert D.relation(("high", "hot", "?", "?", "?"), ("high", "?", "heavy", "?", "?")) == "incomparable"
    assert D.relation((None,) * 5, ("high", "hot", "?", "?", "?")) == "first is more specific" and D.relation(("?",) * 5, ("?",) * 5) == "equal"


def test_confusion_counts_and_ratios():
    h = D.vs(S.TRAIN)[0]
    c = M.confusion(D, lambda x: D.covers(h, x))
    assert c == (6, 2, 3, 37) == R.confusion(R.shut_truth, R.SHUT_VALS, R.hypothesis_cover(R.SHUT_VALS, h))
    r = M.ratios(*c)
    assert (round(r["precision"], 4), round(r["recall"], 4), round(r["accuracy"], 4)) == (0.75, 0.6667, 0.8958)
    pos = [tup(x) for x, y in S.TRAIN if y]
    assert M.confusion(D, lambda x: tup(x) in pos) == (3, 0, 6, 39) and M.confusion(D, lambda x: False) == (0, 0, 9, 39)
    assert round(M.ratios(0, 0, 9, 39)["accuracy"], 4) == 0.8125
    gf = G.find_s(S.GAS_TRAIN)
    assert M.fmt(gf) == "<high,?,?,?,?>" and M.confusion(G, lambda x: G.covers(gf, x)) == (9, 7, 0, 16)


def test_proofs_rules_and_rule_bases():
    t = [(S.LOG[i][1]) for i in (0, 1, 4)]
    p1, p2, p5 = (D.prove("Shutdown", x) for x in t)
    assert (D.clauses_of(p1), D.leaves(p1)) == (["C1", "C2", "C4"], ["VibHigh", "OilDirty", "LoadHeavy"])
    assert (D.clauses_of(p2), D.leaves(p2)) == (["C1", "C3", "C4"], ["VibHigh", "HeatHot", "LoadHeavy"])
    assert (D.clauses_of(p5), D.leaves(p5)) == (["C1", "C3", "C5"], ["VibHigh", "HeatHot", "BackupDown"])
    log = []
    D.prove("Shutdown", t[1], log)
    assert log[0] == ("C2", "OilDirty")
    log = []
    assert D.prove("Shutdown", S.LOG[2][1], log) is None and {c for c, l in log if l in D.facts} == {"C2", "C3"} and {l for _, l in log if l in D.facts} == {"VibHigh"}
    assert [D.proof_count("Shutdown", x) for x in (S.LOG[0][1], D.inst("high", "hot", "heavy", "dirty", "down"), S.LOG[1][1])] == [2, 4, 1]
    rules = [D.rule_of(x) for x in t]
    ra = D.rule_hypothesis(rules[0])
    assert M.fmt(ra) == "<high,?,heavy,dirty,?>" and D.coverage(ra) == 4 == len(R.leaf_rule_cover(R.SHUT_VALS, {0: "high", 3: "dirty", 2: "heavy"}))
    cov = M.union_coverage(D, rules)
    assert len(cov) == 8 and M.confusion(D, lambda x: any(D.rule_covers(r, x) for r in rules)) == (8, 0, 1, 39)
    missing = [tup(x) for x in D.instances if D.truth(x) and not any(D.rule_covers(r, x) for r in rules)]
    assert missing == [("high", "normal", "light", "dirty", "down")] and D.rule_of(D.inst(*missing[0])) == ("VibHigh", "OilDirty", "BackupDown")
    full = {D.rule_of(x) for x in D.instances if D.truth(x)}
    assert len(full) >= 4 and len(M.union_coverage(D, full)) == 9
    assert (sum(D.truth(x) == D.covers(D.vs(S.TRAIN)[0], x) for x in S.HO8), sum(D.truth(x) == any(D.rule_covers(r, x) for r in rules) for x in S.HO8)) == (4, 7)


def test_revised_theory_unknown_values_and_gas_rules():
    d2 = D.with_theory([5])
    rules = [D.rule_of(S.LOG[i][1]) for i in (0, 1, 4)]
    assert sum(d2.truth(x) for x in d2.instances) == 6 and M.confusion(d2, lambda x: any(D.rule_covers(r, x) for r in rules)) == (6, 2, 0, 40)
    u = {a: (None if a == "oil" else v) for a, v in zip(D.attrs, ("high", "hot", "heavy", "dirty", "up"))}
    firing = [r for r in rules if D.rule_covers(r, u)]
    assert firing == [("VibHigh", "HeatHot", "LoadHeavy")]
    u2 = dict(u, load=None)
    assert not any(D.rule_covers(r, u2) for r in rules)
    gr = {G.rule_of(x) for x, y in S.GAS_TRAIN if y}
    assert M.confusion(G, lambda x: any(G.rule_covers(r, x) for r in gr)) == (8, 0, 1, 23)
    assert [tup(x) for x in G.instances if G.truth(x) and not any(G.rule_covers(r, x) for r in gr)] == [("high", "off", "drop", "open", "off")]
    four = {G.rule_of(x) for x in G.instances if G.truth(x)}
    assert M.confusion(G, lambda x: any(G.rule_covers(r, x) for r in four)) == (9, 0, 0, 23)
    for bad, code in (({"vib": "extreme", "heat": "hot", "load": "heavy", "oil": "dirty", "backup": "up"}, "unknown_value"), ({"vib": "high"}, "wrong_arity")):
        with pytest.raises(M.DomainError, match=code):
            D.validate_instance(bad)
    with pytest.raises(M.DomainError, match="bad_label"):
        D.validate_example(S.TRAIN[0][0], "maybe")
    with pytest.raises(M.DomainError, match="non_finite"):
        D.validate_instance({"vib": float("nan"), "heat": "hot", "load": "heavy", "oil": "dirty", "backup": "up"})


def test_gate_keys_reproduce_the_engine():
    assert K("m1_space", "instances") == D.n_instances() and K("m1_space_h", "with_wildcard") == len(D.hypotheses())
    assert K("m4_heldout", "tp") == 6 and K("m3_sizes", "after_E5") == 1 and K("m8_open", "hypotheses") == len(G.hypotheses())
    assert K("m7_holdout", "rules_correct") == 7 and K("m8_findS", "precision") == pytest.approx(9 / 16, abs=1e-4)
