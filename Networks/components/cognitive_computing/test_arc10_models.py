"""Arc 10 engine tests against the independent oracle (cc10_reference) and hand-derived design values, plus agreement between the gate keys and the engine."""

from __future__ import annotations

import random
from fractions import Fraction as Fr

import pytest

from components.cognitive_computing import cc10_model as M
from components.cognitive_computing import cc10_reference as R
from components.cognitive_computing import cc10_scenarios as S
from components.cognitive_computing.cc10_keys import KEYS


def K(gid, fid):
    return next(f for f in KEYS[gid]["fields"] if f["id"] == fid)["key"]


def test_ranking_matches_the_oracle_and_the_design():
    eng = M.rank(S.QUERY)
    ref = R.ranking(R.Q)
    assert [c for c, _ in eng] == [c for _, c in ref] == ["C1", "C7", "C9", "C2", "C6", "C5", "C4", "C3", "C8"]
    assert all(float(s) == pytest.approx(r, abs=1e-9) for (_, s), (r, _) in zip(eng, ref))
    assert M.similarity(S.QUERY, S.CASES["C1"])["S"] == Fr(889, 900)
    assert float(M.similarity(S.QUERY, S.CASES["C9"])["S"]) == pytest.approx(0.942963, abs=1e-6)
    assert [(c, round(float(s), 4)) for c, s in M.rank(S.Q2)[:4]] == [("C8", 0.8822), ("C3", 0.8085), ("C1", 0.6696), ("C5", 0.6685)]
    assert [c for _, c in R.ranking(R.Q2)][:4] == ["C8", "C3", "C1", "C5"]


def test_weights_missing_features_and_ties():
    w0 = dict(S.W, type=0)
    r0 = M.rank(S.QUERY, weights=w0)
    assert [c for c, _ in r0][:3] == ["C5", "C1", "C7"] and [round(float(s), 6) for _, s in r0][:3] == [0.985714, 0.984286, 0.971429]
    assert [c for _, c in R.ranking(R.Q, dict(R.W, type=0))][:3] == ["C5", "C1", "C7"]
    assert float(M.similarity(S.QUERY, S.CASES["C1"], dict(S.W, type=4))["S"]) == pytest.approx(0.99)
    q = {k: v for k, v in S.QUERY.items() if k != "t"}
    assert float(M.similarity(q, S.CASES["C1"])["S"]) == pytest.approx(0.991429, abs=1e-6) and float(M.similarity(q, S.CASES["C7"])["S"]) == pytest.approx(0.985714, abs=1e-6)
    assert M.similarity({}, S.CASES["C1"])["S"] is None
    a = dict(v=Fr(6), t=Fr(20), l=Fr(1, 2), type="centrifugal", age=1)
    b = dict(a, v=Fr(4))
    t = dict(v=Fr(5), t=Fr(20), l=Fr(1, 2), type="centrifugal", age=1)
    assert M.similarity(t, a)["S"] == M.similarity(t, b)["S"] == Fr(29, 30)
    nw = M.normalised_weights(S.W)
    assert nw["v"] == Fr(1, 3) and sum(nw.values()) == 1 and M.normalised_weights({**S.W, "x": 3})["v"] == Fr(1, 4)
    with pytest.raises(M.ValidationError):
        M.normalised_weights({"a": 0})


def test_validation_rejects_and_never_clips():
    assert M.validate_card(dict(v=5.9, t=21, l=0.77, type="centrifugal", age=2))["age"] == 2
    for bad in (dict(t=45), dict(l=77), dict(age=4), dict(type="pump"), dict(v=float("nan")), dict(v=float("inf")), dict(v=-1), dict(age=1.5), dict(v=True)):
        with pytest.raises(M.ValidationError):
            M.validate_card(bad)


def test_adaptation_rounding_bounds_and_compatibility():
    assert M.adapt_interval(30, 6, Fr("5.9"))["interval"] == 31 and M.adapt_interval(30, Fr("5.5"), Fr("5.9"))["interval"] == 28
    r = M.adapt_interval(10, 9, Fr("7.2"))
    assert r["raw"] == Fr(25, 2) and r["interval"] == 13 and M.adapt_interval(10, 9, Fr("7.2"), "even")["interval"] == 12
    c = M.adapt_interval(30, 6, Fr("0.4"))
    assert c["rounded"] == 450 and c["interval"] == 60 and c["clamped"] and c["flags"] == ["clamped"]
    rng = random.Random(10)
    for _ in range(200):
        ov, nv, oi = rng.uniform(1, 10), rng.uniform(0.2, 10), rng.randint(7, 60)
        fo, fn = Fr(ov).limit_denominator(1000), Fr(nv).limit_denominator(1000)
        a = M.adapt_interval(oi, fo, fn)
        assert 7 <= a["interval"] <= 60 and a["rounded"] == R.half_up(float(a["raw"]))
        assert M.adapt_interval(oi, fo, fo)["interval"] == min(max(oi, 7), 60)
    q = S.QUERY
    assert [M.applicable(q, S.CASES[c]) for c in ("C1", "C5", "C8")] == [True, False, False]
    assert [M.compatible(q, S.CASES[c]) for c in ("C1", "C5", "C8")] == [True, False, False]
    assert M.applicable(S.Q2, S.CASES["C8"]) and not M.applicable(S.Q2, S.CASES["C1"])


def test_trust_confidence_and_archive_maintenance():
    assert M.trust(1, 0) == Fr(2, 3) and M.trust(2, 0) == Fr(3, 4) and M.trust(1, 1) == Fr(1, 2) and M.trust(0, 1) == Fr(1, 3)
    assert float(M.retrieval_confidence(Fr(889, 900), M.trust(1, 0))) == pytest.approx(0.658519, abs=1e-6)
    top = M.rank(S.Q2)[0][1]
    assert float(M.retrieval_confidence(top, M.trust(1, 0))) == pytest.approx(0.588148, abs=1e-6)
    assert float(M.retrieval_confidence(top, M.trust(1, 0), True)) == pytest.approx(0.294074, abs=1e-6)
    assert [c for c, v in S.CASES.items() if M.is_stale(v)] == ["C3", "C6", "C8"] and not M.is_stale(dict(days=730)) and M.is_stale(dict(days=731))
    d = M.duplicates()
    assert [(a, b) for a, b, _ in d] == [("C2", "C9")] and float(d[0][2]) == pytest.approx(0.998889, abs=1e-6)
    assert M.duplicates(threshold=Fr(999, 1000)) == []
    k = M.contradictions()
    assert [(a, b) for a, b, _ in k] == [("C1", "C7")] and float(k[0][2]) == pytest.approx(0.965556, abs=1e-6)
    assert M.capacity_plan(7) == ["C2", "C8"] and M.capacity_plan(6) == ["C2", "C8", "C6"]
    assert not any(c in M.capacity_plan(2) for c in ("C5", "C7", "C1"))
    assert M.retain(Fr(987, 1000), True) is False and M.retain(Fr(987, 1000), False) is True and M.retain(Fr(9, 10), True) is True


def test_analogy_search_matches_brute_force_filtering():
    for tgt_obj, tgt_rel in ((S.S9_OBJ, S.S9_REL), (S.S12_OBJ, S.S12_REL)):
        eng = M.search_all(S.ALPHA_OBJ, tgt_obj, S.ALPHA_REL, tgt_rel)
        assert eng["histogram"] == R.brute_histogram(S.ALPHA_OBJ, tgt_obj, S.ALPHA_REL, tgt_rel) and eng["count"] == 120
    e9 = M.search_all(S.ALPHA_OBJ, S.S9_OBJ, S.ALPHA_REL, S.S9_REL)
    assert e9["histogram"] == {0: 102, 1: 14, 2: 3, 4: 1} and e9["best"] == [S.M_BEST]
    assert len(M.preserved(S.M_KEY, S.ALPHA_REL, S.S9_REL)) == 2 and len(M.preserved(S.M_BEST, S.ALPHA_REL, S.S9_REL)) == 4
    e12 = M.search_all(S.ALPHA_OBJ, S.S12_OBJ, S.ALPHA_REL, S.S12_REL)
    assert e12["best_score"] == 5 and len(e12["best"]) == 1
    assert [M.strength(s, 5) for s in (5, 4, 3, 2)] == ["strong", "usable with caution", "weak", "reject"]
    ci = M.candidate_inferences(S.M_BEST, S.ALPHA_REL, S.S9_REL)
    assert ci["candidates"] == [("inspects", "technician", "compressor")] and ci["unexplained_target"] == [("reads", "technician", "gauge")]
    ren = {o: f"x{i}" for i, o in enumerate(S.S9_OBJ)}                      # renaming invariance: the relational score ignores object names
    tgt = [(r, ren[a], ren[b]) for r, a, b in S.S9_REL]
    assert len(M.preserved({k: ren[v] for k, v in S.M_BEST.items()}, S.ALPHA_REL, tgt)) == 4


def test_gate_keys_reproduce_the_engine():
    assert K("m3_c1", "similarity") == pytest.approx(889 / 900, abs=1e-6)
    assert K("m3_w4", "c5") == pytest.approx(float(M.similarity(S.QUERY, S.CASES["C5"], dict(S.W, type=4))["S"]), abs=1e-6)
    assert K("m4_topk", "fourth_sim") == pytest.approx(float(M.rank(S.QUERY)[3][1]), abs=1e-6)
    assert K("m4_margin", "margin") == pytest.approx(float(M.margin(M.rank(S.QUERY))), abs=1e-6)
    assert K("m5_ad1", "adapted") == 31 and K("m5_boundary", "adapted") == 13 and K("m8_adapt", "interval") == 13
    assert K("m8_retrieve", "margin") == pytest.approx(float(M.margin(M.rank(S.Q2))), abs=1e-6) and K("m8_conf", "rc_adj") == pytest.approx(0.294074, abs=1e-6)
    assert K("m7_trust", "c1_success") == 0.75 and K("m6_search", "n_zero") == 102
