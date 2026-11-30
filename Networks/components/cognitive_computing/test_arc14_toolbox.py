"""Arc 14 toolbox claim: the full-report summariser step really calls scikit-learn's TfidfVectorizer and networkx.pagerank (both declared in requirements.txt), and the claim made in the
mission text is true. The library results are checked against the arc's pure-Python reference (`cc14_reference`, which imports neither library) and against the arc's own NumPy hand computation;
edge cases (no text, only stop words, one sentence, repeated sentences) behave deterministically."""

from __future__ import annotations

import ast
import pathlib

import numpy as np
import pytest
import yaml

from components.cognitive_computing import aster_testkit as kit_ui
from components.cognitive_computing import cc14_model as M
from components.cognitive_computing import cc14_reference as R
from components.cognitive_computing import cc14_scenarios as S
from components.cognitive_computing import test_arc9_16_support as kit

PKG = pathlib.Path(__file__).resolve().parent
ROOT = PKG.parents[1]


def test_library_tfidf_matches_the_independent_reference_and_the_hand_computation():
    vocab, X = M.tfidf_toolbox(S.R14)
    rvocab, ridf, rrows = R.tfidf_rows(S.R14)
    assert vocab == rvocab and X.shape == (10, 35)
    for i, row in enumerate(rrows):
        for j, w in enumerate(vocab):
            assert X[i, j] == pytest.approx(row.get(w, 0.0), abs=1e-9)
    hv, _idf, Mx, _df = M.tfidf(S.R14)
    assert hv == vocab and float(np.abs(X - Mx).max()) < 1e-12
    sc = M.centroid_scores(X)
    assert sc == pytest.approx(R.centroid_scores(rrows, vocab), abs=1e-9)
    assert [i + 1 for i in M.rank_desc(sc)] == [1, 6, 3, 9, 2, 7, 8, 4, 5, 10]


def test_library_textrank_matches_the_independent_reference():
    _vocab, X = M.tfidf_toolbox(S.R14)
    tr = M.textrank_toolbox(X)
    _v, _i, rrows = R.tfidf_rows(S.R14)
    assert tr == pytest.approx(R.pagerank(rrows), abs=1e-8) and abs(float(tr.sum()) - 1) < 1e-9
    assert tr == pytest.approx(M.textrank(X), abs=1e-8)


def test_edge_cases_are_deterministic_and_do_not_fail():
    vocab, X = M.tfidf_toolbox([])
    assert vocab == [] and X.shape == (0, 0) and len(M.textrank_toolbox(X)) == 0
    vocab, X = M.tfidf_toolbox(["the a an of at", "to and is was"])          # only stop words: scikit-learn refuses an empty vocabulary; the arc yields zero rows
    assert vocab == [] and X.shape == (2, 0) and M.centroid_scores(X) == [0.0, 0.0]
    vocab, X = M.tfidf_toolbox(["pump leak near valve"])
    assert vocab == ["leak", "pump", "valve"] and float(np.linalg.norm(X[0])) == pytest.approx(1.0) and M.textrank_toolbox(X) == pytest.approx([1.0])
    twice = ["pump leak valve", "pump leak valve", "tank pressure dropped"]
    v1, X1 = M.tfidf_toolbox(twice)
    v2, X2 = M.tfidf_toolbox(twice)
    assert v1 == v2 and np.array_equal(X1, X2) and np.array_equal(X1[0], X1[1])
    sc = M.centroid_scores(X1)
    assert sc[0] == pytest.approx(sc[1]) and M.rank_desc(sc)[:2] == [0, 1]          # equal scores: the lower sentence number first
    tr = M.textrank_toolbox(X1)
    assert tr[0] == pytest.approx(tr[1], abs=1e-9) and abs(float(tr.sum()) - 1) < 1e-9


def test_the_summariser_pages_call_the_named_libraries(monkeypatch):
    import networkx
    import sklearn.feature_extraction.text as sk_text

    kit.register(14)
    calls = {"tfidf": 0, "pagerank": 0}
    real_vec, real_pr = sk_text.TfidfVectorizer, networkx.pagerank

    class Spy(real_vec):
        def fit_transform(self, *a, **k):
            calls["tfidf"] += 1
            return super().fit_transform(*a, **k)

    def spy_pagerank(*a, **k):
        calls["pagerank"] += 1
        return real_pr(*a, **k)

    monkeypatch.setattr(sk_text, "TfidfVectorizer", Spy)
    monkeypatch.setattr(networkx, "pagerank", spy_pagerank)
    comp, cfg = kit.stage_config(14, "CC14-M4-S4")
    at = kit_ui.new_component(comp, cfg)
    assert not at.exception and calls == {"tfidf": 1, "pagerank": 0}
    page = "\n".join(m.value for m in at.markdown)
    assert "TfidfVectorizer" in page and "largest absolute difference" in page
    comp, cfg = kit.stage_config(14, "CC14-M4-S7")
    at = kit_ui.new_component(comp, cfg)
    assert not at.exception and calls["pagerank"] >= 1
    assert "networkx.pagerank" in "\n".join(m.value for m in at.markdown)


def test_the_mission_text_and_dependencies_back_the_claim():
    y = yaml.safe_load((ROOT / "courses" / "cognitive_computing" / "missions" / "CC14-M4.yaml").read_text(encoding="utf-8"))
    assert "TfidfVectorizer" in y["short_description"] and "networkx.pagerank" in y["short_description"] and not y["short_description"].count("The learner")
    reqs = (ROOT / "requirements.txt").read_bytes()
    text = reqs.decode("utf-16") if reqs[:2] in (b"\xff\xfe", b"\xfe\xff") else reqs.decode("utf-8")
    assert "scikit-learn" in text and "networkx" in text                       # declared; nothing was added for this change
    tree = ast.parse((PKG / "cc14_model.py").read_text(encoding="utf-8"))
    fn = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}
    called = {name: {(a.module or "") if isinstance(a, ast.ImportFrom) else a.names[0].name for a in ast.walk(fn[name]) if isinstance(a, (ast.Import, ast.ImportFrom))} for name in ("tfidf_toolbox", "textrank_toolbox")}
    assert called == {"tfidf_toolbox": {"sklearn.feature_extraction.text"}, "textrank_toolbox": {"networkx"}}      # imported inside the helpers, so nothing else pays for the libraries
    for n in tree.body:
        if isinstance(n, ast.Import):
            assert not any(a.name.startswith(("sklearn", "networkx")) for a in n.names)
        if isinstance(n, ast.ImportFrom):
            assert not (n.module or "").startswith(("sklearn", "networkx"))
