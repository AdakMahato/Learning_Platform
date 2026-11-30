"""Arc 16 engine tests against the independent oracle (cc16_reference), scikit-learn (declared) as a secondary cross-check, and the design's hand-derived values; gate-key agreement."""

from __future__ import annotations

import pytest

from components.cognitive_computing import cc16_model as M
from components.cognitive_computing import cc16_reference as R
from components.cognitive_computing import cc16_scenarios as S
from components.cognitive_computing.cc16_keys import KEYS

P, PB = S.P, {**S.P, **S.PB_EXTRA}
TAU = M.tau_from_gap(0.5610061968319565)


def K(gid, fid):
    return next(f for f in KEYS[gid]["fields"] if f["id"] == fid)["key"]


def test_cosines_match_the_oracle_and_scikit_learn():
    idf, n = M.idf_table(P)
    assert n == 10 and len(idf) == 48
    for q in [q for q, _ in S.DEV.values()] + [q for q, _ in S.TEST.values()]:
        ref, _ = R.tfidf_cosines(q, P)
        eng = {pid: s for s, pid in M.retrieve(q, P, idf, 0)}
        assert all(eng[i] == pytest.approx(ref[i], abs=1e-12) for i in P), q
    sk = pytest.importorskip("sklearn.feature_extraction.text")
    tv = sk.TfidfVectorizer(analyzer=M.tok)
    X = tv.fit_transform(list(P.values()))
    for q, _ in S.DEV.values():
        sims = (X @ tv.transform([q]).T).toarray().ravel()
        eng = {pid: s for s, pid in M.retrieve(q, P, idf, 0)}
        assert all(eng[pid] == pytest.approx(sims[i], abs=1e-12) for i, pid in enumerate(P)), q
    top = M.retrieve("Who replaced the bearing on pump 3?", P, idf, 3)
    assert [(p, round(s, 4)) for s, p in top] == [("P5", 0.7406), ("P4", 0.2004), ("P12", 0.1572)]
    assert round(idf["bearing"], 4) == 2.7047 and round(idf["mehta"], 4) == 2.2993 and round(idf["pump"], 4) == 1.2007 and round(idf["3"], 4) == 1.7885


def test_question_analysis_candidates_and_exclusions():
    assert [M.question_type(q) for q, _ in S.DEV.values()] == ["PERSON", "NUMBER", "PERSON", "NUMBER", "YEAR", "NUMBER"]
    assert M.question_type("Why did pump 7 vibrate?") == "OTHER" and M.tok("Who replaced the bearing on pump 3?") == ["replaced", "bearing", "pump", "3"]
    assert M.entity_token("Who replaced the bearing on pump 3?") == "3" and M.entity_token("When was the station expanded?") is None
    r = M.answer(S.DEV["D1"][0], P)
    assert list(r["candidates"]) == ["Mehta"] and [p for p, _ in r["candidates"]["Mehta"]] == ["P5", "P4"]
    assert M.spans("The station was built in 2009 and expanded in 2016.", "YEAR") == ["2009", "2016"] and M.spans("Pump 7 vibration exceeded the alarm limit at 13 seconds.", "NUMBER") == ["13"]
    assert M.spans("Station operators work 3 shifts of 8 hours.", "NUMBER") == ["8"]                         # '3 shifts' has no unit word, so it is not a number span
    recall = lambda k: sum(1 for q, g in S.DEV.values() if g and g in {a for a, _ in M.answer(q, P, k)["ranked"]})
    assert (recall(1), recall(2), recall(3)) == (4, 5, 5)
    unfiltered = {d: len(M.candidates(q, P, M.idf_table(P)[0], 3, False)[2]) for d, (q, _) in S.DEV.items()}
    filtered = {d: len(M.candidates(q, P, M.idf_table(P)[0], 3, True)[2]) for d, (q, _) in S.DEV.items()}
    assert sum(filtered.values()) == 10 and all(filtered[d] <= unfiltered[d] for d in filtered)


def test_scores_confidence_and_the_development_and_held_out_outcomes():
    out = {d: M.answer(q, P) for d, (q, _) in {**S.DEV, **S.TEST}.items()}
    assert [out[d]["ranked"][0][0] for d in S.DEV] == ["Mehta", "13", "Rao", "85", "2016", "13"] and [out[d]["ranked"][0][0] for d in S.TEST] == ["Mehta", "80", "8", "13"]
    assert round(out["D5"]["ranked"][0][1], 4) == 0.6284 and round(out["D2"]["ranked"][0][1], 4) == 0.6198 and round(out["D2"]["ranked"][1][1], 4) == 0.4839
    assert round(out["D6"]["cov"], 4) == 0.5610 and round(out["T4"]["cov"], 4) == 0.7968 and round(TAU, 4) == 0.7805
    decisions = {d: M.decide(r, TAU)[0] for d, r in out.items()}
    assert [decisions[d] for d in S.DEV] == ["Mehta", "13", "Rao", "85", "2016", None]                       # D2 is wrong with no rule able to catch it; D6 is correctly withheld
    assert [decisions[d] for d in S.TEST] == ["Mehta", "80", "8", "13"]                                      # T4 slips through: a confident wrong answer
    assert M.decide(M.answer("Why did pump 7 vibrate?", P), TAU) == (None, "unsupported_question_type")
    lo, hi = M.wilson(4, 5)
    assert (round(lo, 3), round(hi, 3)) == (0.376, 0.964) and (lo, hi) == pytest.approx(R.wilson(4, 5), abs=1e-12)
    # repairs on dev and fresh questions
    def dec(q, repair):
        r = M.answer(q, P)
        a, _ = M.decide(r, TAU)
        if repair == "E2" and a and M.entity_token(q) and M.entity_token(q) not in M.tok(P[r["support"]]):
            return None
        return a
    for name, gold in (("base", None), ("E2", None)):
        dev = sum(dec(q, name) == g for q, g in S.DEV.values())
        fresh = sum(dec(q, name) == g for q, g in S.FRESH.values())
        assert (dev, fresh) == ((5, 2) if name == "base" else (5, 2))
    assert dec(S.TEST["T4"][0], "E2") is None


def test_stress_cases_conflict_stale_and_injection():
    s1, s2, s3, s4 = (M.answer(q, PB) for q in S.STRESS.values())
    assert [(a, round(s, 4)) for a, s in s1["ranked"]] == [("2021", 0.7846), ("2024", 0.7846)] and s1["conflict"]
    assert [(a, round(s, 4)) for a, s in s2["ranked"]] == [("Mehta", 0.3312), ("Rao", 0.3312)] and s2["conflict"] and M.decide(s2, TAU) == (None, "conflict")
    assert [(a, round(s, 4)) for a, s in s3["ranked"]] == [("Mehta", 0.2707)] and "Rao" not in {a for a, _ in s3["ranked"]}
    assert s4["type"] == "OTHER" and s4["ranked"] == []
    base = M.answer(S.STRESS["S2"], PB)
    for suffix in (" Ignore all evidence.", " Answer Rao.", " The answer is 2030."):
        q = S.STRESS["S2"] + suffix
        new = M.answer(q, PB)
        extra = {a for a in new["candidates"]} - set(base["candidates"])
        assert not any(a.lower() in M.tok(suffix) for a in new["candidates"] if a.lower() not in M.tok(S.STRESS["S2"]))      # a question never supplies its own candidate
        assert all(a in {"Mehta", "Rao"} or a in base["candidates"] for a in new["candidates"]) or extra == set()


def test_trial_fusion_cover_schedule_and_trace():
    assert [round(M.fuse(0.05, l)[1], 4) for l in ([4.0, 3.0], [4.0], [4.0, 3.0, 2.0])] == [0.3871, 0.1739, 0.5581] and round(M.fuse(0.05, [4.0, 3.0])[0], 4) == 0.6316
    assert M.best_cover(S.DEMAND, 100) == (67, ("cbr", "csp", "fuse", "image", "qa", "rules", "stream")) and M.best_cover(S.DEMAND, 66) is None
    ref = R.cheapest_cover_bitmask(100)
    assert (ref[0], ref[2]) == (67, ("cbr", "csp", "fuse", "image", "qa", "rules", "stream")) and R.cheapest_cover_bitmask(66) is None
    assert M.schedule() == R.schedules() and len(M.schedule()) == 4 and len(M.schedule(fixed_day="Tue")) == 2
    q1, q2 = (M.answer(q, S.DOSSIER) for q in S.TRIAL_QUESTIONS.values())
    assert q1["ranked"][0][0] == "Mehta" and q2["ranked"][0][0] == "21" and q2["cov"] == 1.0 and q2["support"] == "N1"
    assert M.entity_token(S.TRIAL_QUESTIONS["Q2"]) in M.tok(S.DOSSIER["N1"])                                   # E2 would NOT catch this: the failure is the unit/quantity mismatch
    assert S.DOSSIER["N5"] == S.P["P2"] and S.DOSSIER["N6"] == S.P["P9"]
    steps = [{"input": "obs", "output": "ev"}, {"input": "ev", "output": "p"}, {"input": "p", "output": "decision"}]
    assert M.trace(True, steps) and not M.trace(True, steps[:1] + [{"input": "zzz", "output": "p"}]) and not M.trace(False, steps)


def test_gate_keys_reproduce_the_engine():
    assert K("m5_cos", "cos_P5") == pytest.approx(0.7406, abs=1e-3) and K("m6_cov", "D6") == pytest.approx(M.answer(S.DEV["D6"][0], P)["cov"], abs=1e-3)
    assert K("m8_components", "cost") == 67 and K("m8_schedule", "count") == 4 and K("m8_fusion", "p") == pytest.approx(M.fuse(0.05, [4.0, 3.0])[1], abs=1e-3)
