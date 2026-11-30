"""Arc 14 engine tests against the independent oracle (cc14_reference, pure Python), secondary cross-checks with scikit-learn and networkx (both declared dependencies) and the design's
hand-derived values, plus gate-key agreement."""

from __future__ import annotations

import itertools

import numpy as np
import pytest

from components.cognitive_computing import cc14_model as M
from components.cognitive_computing import cc14_reference as R
from components.cognitive_computing import cc14_scenarios as S
from components.cognitive_computing.cc14_keys import KEYS


def K(gid, fid):
    return next(f for f in KEYS[gid]["fields"] if f["id"] == fid)["key"]


def test_counts_extraction_and_sentiment():
    d = S.R14
    assert (len(d), sum(len(s.split()) for s in d), sum(len(M.alpha_tokens(s)) for s in d), sum(len(M.content_tokens(s)) for s in d)) == (10, 106, 99, 50)
    ex = [M.extract(s) for s in d]
    assert {k: sum(len(e[k]) for e in ex) for k in ex[0]} == {"time": 6, "person": 4, "device": 12, "incident": 5, "action": 4}
    assert ex[0]["time"][0] == ("06:40", 3, 8) and d[0][3:8] == "06:40" and ex[0]["person"][0] == ("Rao", 22, 25)
    for e, s in zip(ex, d):
        for lst in e.values():
            assert all(s.lower()[a:b] == t.lower() for t, a, b in lst)                              # the substring at [start, end) equals the matched text
    assert [M.sentence_score(s)[0] for s in d] == [-1.0, 0.0, -2.0, 0.0, -4.0, 0.0, 3.0, -2.0, 1.0, 3.0]
    for text in ("24:10", "07:61", "7:05"):
        assert not M.TIME_RE.fullmatch(text)
    assert M.TIME_RE.fullmatch("06:40")
    assert M.sentence_score("The pump is not stable.")[0] == -0.5 and M.sentence_score("The leak was not serious at first.")[0] == 0.0
    assert M.sentence_score("it is very dangerous")[0] == -3.0 and M.label(0.4) == "neutral" and M.label(-0.5) == "negative" and M.label(0.5) == "positive"
    s15 = [M.sentence_score(s)[0] for s in S.R15]
    labs = [M.label(x) for x in s15]
    assert sum(a == b for a, b in zip(labs, S.HUM15)) / 8 == 0.75 and [i + 1 for i in range(8) if labs[i] != S.HUM15[i]] == [2, 7]
    e15 = [M.extract(s) for s in S.R15]
    assert {k: sum(len(e[k]) for e in e15) for k in e15[0]} == {"time": 5, "person": 3, "device": 8, "incident": 4, "action": 3}


def test_tfidf_centroid_mmr_and_textrank_against_the_oracle_and_libraries():
    vocab, idf, Mx, df = M.tfidf(S.R14)
    rvocab, ridf, rrows = R.tfidf_rows(S.R14)
    assert vocab == rvocab and len(vocab) == 35
    for i, row in enumerate(rrows):
        for j, w in enumerate(vocab):
            assert Mx[i, j] == pytest.approx(row.get(w, 0.0), abs=1e-12)
    sc = M.centroid_scores(Mx)
    assert sc == pytest.approx(R.centroid_scores(rrows, vocab), abs=1e-12)
    assert [i + 1 for i in M.rank_desc(sc)] == [1, 6, 3, 9, 2, 7, 8, 4, 5, 10]
    sel, trace = M.mmr(Mx, sc, 3, 0.7)
    assert [i + 1 for i in sel] == [1, 6, 8] and [i + 1 for i in M.rank_desc(sc)[:3]] == [1, 6, 3]
    assert [[i + 1 for i in M.mmr(Mx, sc, 3, lam)[0]] for lam in (1.0, 0.7, 0.5)] == [[1, 6, 3], [1, 6, 8], [1, 2, 5]]
    tr = M.textrank(Mx)
    assert tr == pytest.approx(R.pagerank(rrows), abs=1e-8) and abs(tr.sum() - 1) < 1e-9
    assert round(float(idf["dangerous"]), 6) == 2.704748 and round(float(sc[0]), 6) == 0.534658
    sk = pytest.importorskip("sklearn.feature_extraction.text")
    tv = sk.TfidfVectorizer(lowercase=True, token_pattern=r"[a-z]+", stop_words=sorted(S.STOP), norm="l2", smooth_idf=True, sublinear_tf=False)
    X = tv.fit_transform(S.R14).toarray()
    assert list(tv.get_feature_names_out()) == vocab and float(np.abs(X - Mx).max()) < 1e-12
    nx = pytest.importorskip("networkx")
    Sm = Mx @ Mx.T
    np.fill_diagonal(Sm, 0)
    g = nx.Graph()
    g.add_nodes_from(range(len(Mx)))
    for i, j in itertools.combinations(range(len(Mx)), 2):
        if Sm[i, j] > 1e-12:
            g.add_edge(i, j, weight=float(Sm[i, j]))
    pr = nx.pagerank(g, alpha=0.85, weight="weight", tol=1e-12, max_iter=1000)
    assert max(abs(pr[i] - tr[i]) for i in range(len(Mx))) < 1e-8


def test_summary_metrics_and_evaluation():
    d = S.R14
    Mx = M.tfidf(d)[2]
    sc = M.centroid_scores(Mx)
    plain, mm = M.rank_desc(sc)[:3], M.mmr(Mx, sc, 3, 0.7)[0]
    assert M.overlap(" ".join(d[i] for i in sorted(plain)), S.REF14) == (6, 15, 17) and M.overlap(" ".join(d[i] for i in sorted(mm)), S.REF14) == (10, 15, 15)
    assert [round(x, 4) for x in M.prf(mm, S.GOLD14)[1:]] == [0.6667, 0.6667, 0.6667] and round(M.prf(M.mmr(Mx, sc, 4, 0.7)[0], S.GOLD14)[3], 4) == 0.8571
    assert round(M.prf(M.mmr(Mx, sc, 3, 1.0)[0], S.GOLD14)[3], 4) == 0.3333
    vocab15, _, M15, _ = M.tfidf(S.R15)
    sc15 = M.centroid_scores(M15)
    assert [i + 1 for i in M.mmr(M15, sc15, 3, 0.7)[0]] == [1, 2, 6] and [i + 1 for i in M.rank_desc(sc15)[:3]] == [1, 2, 5]
    assert M.prf([0, 1, 5], S.GOLD15)[3] == pytest.approx(2 / 3) and M.prf([], S.GOLD15) == (0, 0.0, 0.0, 0.0)


def test_generation_is_evidence_bound():
    r = M.fill(S.R14)
    assert r["message"] == "ALERT: leak near valve at 06:40, reported by Rao. Latest status: safe." and len(r["message"]) == 70 and r["flags"] == []
    assert [c[0] for c in r["claims"]] == list(S.SLOTS) and all(c[2] for c in r["claims"]) and r["claims"][0][2] == ["s1:37-41"]
    assert M.fill(S.R15)["message"] == "ALERT: fault near compressor at 21:05, reported by Iyer. Latest status: safe."
    one = M.fill([S.R14[1]])
    assert "not reported" in one["message"] and one["flags"] == ["missing_slot"] and sum(1 for c in one["claims"] if c[2]) == 3 and one["values"]["status"] == "unknown"
    brief = M.fill(S.R14, S.TEMPLATE_T2)
    assert len(brief["message"]) == 42 and [c[1:] for c in brief["claims"]] == [c[1:] for c in r["claims"]]       # style changes wording, never the claims
    assert M.fill(["nothing relevant happened here."])["flags"] == ["missing_slot"]


def test_story_graph_matches_the_exhaustive_reference_and_checks():
    assert len(S.STORY_NODES) == 8 and len(S.STORY_EDGES) == 10
    v14, v15 = M.story_variables(S.R14), M.story_variables(S.R15)
    assert v14 == {"leak": True, "contained": True, "repeat": True, "mood": -2} and v15["contained"] is False and v15["mood"] == 2
    assert M.story_path(v14) == ["N1", "N2", "N4", "N5", "N8"] and M.story_path(v14, -3) == ["N1", "N2", "N4", "N5", "N6"] and M.story_path(v15) == ["N1", "N2", "N3", "N4", "N5", "N6"]
    for leak, contained, repeat, mood in itertools.product((True, False), (True, False), (True, False), range(-4, 4)):
        v = {"leak": leak, "contained": contained, "repeat": repeat, "mood": mood}
        assert M.story_path(v) == R.story_end(leak, contained, repeat, mood), v
    assert all(M.story_checks()[k] == "pass" for k in ("complete", "deterministic", "reachable", "no_dead_end"))
    bad = M.story_checks(S.STORY_NODES + ("N9",), tuple(e for e in S.STORY_EDGES if e[2] != "no leak"))
    assert bad["complete"] == "fail" and bad["incomplete_nodes"] == ["N2"] and "N9" in bad["unreachable_nodes"] and bad["reachable"] == "fail"


def test_gate_keys_reproduce_the_engine():
    assert K("m1_counts", "alphabetic_tokens") == 99 and K("m4_mmr", "picks") == [1.0, 6.0, 8.0] and K("m6_fill", "length") == 70
    assert K("m5_prf", "mmr_f1") == pytest.approx(M.prf([0, 5, 7], S.GOLD14)[3], abs=1e-4) and K("m8_extract", "tp") == 21 and K("m7_threshold", "ending") == "n6"
