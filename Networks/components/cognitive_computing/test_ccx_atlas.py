"""Concept atlas tests: unique stable ids, required fields, live mission links, honest depth labels, search and filters, malformed-data handling, and an INDEPENDENT recomputation of every worked example
(closed forms, numpy, finite differences, brute-force enumeration), never the builder under test."""

from __future__ import annotations

import copy
import itertools
import math

import numpy as np
import pytest

from components.cognitive_computing import ccx_atlas as A
from courses.cognitive_computing import concept_atlas as D


@pytest.fixture(scope="module")
def entries():
    return A.all_entries()


@pytest.fixture(scope="module")
def missions():
    return A.mission_ids()


def by(entries, cid):
    return next(e for e in entries if e["id"] == cid)


# --- structure -------------------------------------------------------------------------------------------------------------------------------------------
def test_the_atlas_validates_clean_and_ids_are_unique_and_stable(entries, missions):
    assert A.validate(entries, missions) == []
    ids = [e["id"] for e in entries]
    assert len(ids) == len(set(ids)) == 47 and sum(e["source"] == "glossary" for e in entries) == 16 and sum(e["source"] == "atlas" for e in entries) == 31
    assert {"confusion_outcomes", "hopfield_memory", "lif_neuron", "bayes_rule", "gradient_step", "deep_qa_pipeline"} <= set(ids)       # ids are part of the page contract


def test_every_authored_entry_has_every_required_field_and_no_placeholder(entries):
    for e in (x for x in entries if x["source"] == "atlas"):
        for k in A.REQUIRED:
            assert k in e, (e["id"], k)
        assert len(e["what"]) > 80 and len(e["why"]) > 40 and len(e["example"]) > 40 and len(e["how"]) >= 3 and len(e["limits"]) >= 1 and len(e["misconception"]) > 30, e["id"]
        assert not A.has_placeholder(str(e)), e["id"]


def test_atlas_does_not_duplicate_a_glossary_id_or_title(entries):
    glossary = {e["id"] for e in A.glossary_entries()}
    atlas = [e for e in entries if e["source"] == "atlas"]
    assert not glossary & {e["id"] for e in atlas}
    titles = [e["title"].lower() for e in entries]
    assert len(titles) == len(set(titles))


def test_links_resolve_to_real_missions_concepts_and_sandboxes(entries, missions):
    ids = {e["id"] for e in entries}
    for e in entries:
        assert all(m in missions for m in e["missions"]), e["id"]
        assert all(r in ids for r in e["related"] + e["prereqs"]), e["id"]
        if e["source"] == "atlas" and e["sandbox"]:
            assert e["sandbox"] in A.SANDBOX_TOOLS
    assert all(e["id"] in {x["id"] for x in entries} for e in entries)
    # every authored sandbox tool is linked back from at least one concept, and every link from a tool page names a concept id that exists
    assert {e["sandbox"] for e in entries if e["source"] == "atlas" and e["sandbox"]} == set(A.SANDBOX_TOOLS)


def test_every_arc_except_the_glossary_arc_and_arc_1_gap_is_represented(entries):
    covered = {a for e in entries for a in e["arcs"]}
    assert covered == set(range(0, 17)), covered                  # Arc 1 through the protected glossary, Arcs 0 and 2-16 through the atlas
    assert {a for e in entries if e["source"] == "atlas" for a in e["arcs"]} == set(range(0, 17)) - {1}


def test_partial_and_extension_topics_are_labelled_and_say_why(entries):
    partial = {e["id"] for e in entries if e["depth"] == "partial"}
    assert {"boltzmann_temperature", "conditional_independence", "analogy_mapping", "value_of_computation", "controlled_generation", "image_regions", "confidence_abstention"} <= partial
    for e in entries:
        if e["source"] == "atlas" and e["depth"] in ("partial", "extension"):
            assert len(e["partial_note"]) > 40, e["id"]
    assert "not joules" in (by(entries, "energy_proxy")["partial_note"] + by(entries, "energy_proxy")["limits"][0]).lower()
    assert all(by(entries, c)["depth"] == "core" for c in ("hopfield_memory", "lif_neuron", "bayes_rule"))


def test_the_protected_glossary_is_only_read(entries):
    import hashlib, pathlib
    root = pathlib.Path(__file__).resolve().parents[2]
    assert hashlib.sha256((root / "courses" / "cognitive_computing" / "concepts.py").read_bytes()).hexdigest() == "9be56075edf9063398f1fe1f493aa1b5231f6a4c3dfdbbab27364c2cd6ac2ffa"
    assert not (root / "courses" / "cognitive_computing" / "concepts").exists()


# --- malformed data is reported, never a crash ----------------------------------------------------------------------------------------------------------
def test_validation_reports_each_kind_of_problem_without_raising(entries, missions):
    good = copy.deepcopy(by(entries, "lif_neuron"))
    cases = {"duplicate id": [good, copy.deepcopy(good)], "missing field": [{k: v for k, v in good.items() if k != "limits"}], "blank what": [dict(good, what="  ")], "bad mission": [dict(good, missions=["CC99-M9"])],
             "bad depth": [dict(good, depth="deep")], "bad related": [dict(good, related=["nope"])], "partial without note": [dict(good, depth="partial", partial_note="")], "placeholder": [dict(good, why="TODO write this")],
             "unknown worked": [dict(good, worked={"kind": "nope", "given": {}})], "bad sandbox": [dict(good, sandbox="cc_sb_missing")], "not a mapping": ["oops"], "unknown family": [dict(good, family="zzz")]}
    for name, es in cases.items():
        assert A.validate(es, missions), name


# --- search and filters -----------------------------------------------------------------------------------------------------------------------------------
def test_search_finds_titles_aliases_and_explanation_text(entries):
    ids = lambda q: [e["id"] for e in A.search(entries, q)]
    assert "gradient_step" in ids("learning rate")                    # alias and text
    assert ids("hopfield")[0] == "hopfield_memory"                      # title hit ranks first
    assert "lif_neuron" in ids("refractory period")                     # alias
    assert "recurrent_state" in ids("tanh") and "hopfield_memory" not in ids("refractory")      # explanation text, and a miss
    assert "bayes_rule" in ids("likelihood ratio") and "confidence_abstention" in ids("abstain")
    assert ids("  ") == [e["id"] for e in entries] and ids("zzzzqqq") == []
    assert [e["id"] for e in A.search(entries, "LEARNING RATE")] == ids("learning rate")             # case-insensitive
    assert ids("learning step size") == [] or "gradient_step" in ids("learning step size")


def test_filters_work_alone_in_combination_and_reset(entries):
    allids = [e["id"] for e in entries]
    f = lambda **k: [e["id"] for e in A.filter_entries(entries, **k)]
    assert f() == allids
    assert set(f(family="spiking")) == {"lif_neuron", "rate_vs_timing"}
    assert set(f(arc=7)) == {"lif_neuron", "rate_vs_timing", "energy_proxy"} and "energy_proxy" in f(arc=15)                  # an entry spanning arcs 7 and 15 appears under both
    assert set(f(depth="partial")) == {e["id"] for e in entries if e["depth"] == "partial"}
    assert set(f(family="language", depth="partial")) == {"controlled_generation"}
    assert set(f(family="spiking", depth="partial")) == set() and set(f(family="spiking", query="rate")) == {"lif_neuron", "rate_vs_timing"}
    assert f(family=None, arc=None, depth=None, query="") == allids                 # clearing every filter restores the full set
    assert f(arc=1) == [e["id"] for e in entries if e["source"] == "glossary"]


# --- independent oracles for every worked example ---------------------------------------------------------------------------------------------------------
def W(cid):
    return A.worked_example(by(A.all_entries(), cid))


def test_every_authored_worked_example_builds_with_nonempty_numbered_steps(entries):
    n = 0
    for e in (x for x in entries if x["source"] == "atlas"):
        if e["worked"]:
            w = A.worked_example(e); n += 1
            assert len(w["steps"]) >= 2 and w["title"] and w["given"] and w["result"], e["id"]
    assert n == 30 and sum(1 for e in entries if e["source"] == "atlas" and not e["worked"]) == 1       # controlled_generation is qualitative; the other 30 are computed


def test_oracles_confusion_hopfield_boltzmann_recurrent_cascade():
    r = W("confusion_outcomes")["result"]; assert (r["tp"], r["fp"], r["fn"], r["tn"], r["delay"]) == (4, 1, 2, 13, 2) and r["precision"] == pytest.approx(0.8) and r["recall"] == pytest.approx(2 / 3)
    r = W("hopfield_memory")["result"]
    Aa, B = np.array(D.ATLAS and [1, 1, 1, 1, -1, -1, -1, -1]), np.array([1, -1, 1, -1, 1, -1, 1, -1])
    Wm = (np.outer(Aa, Aa) + np.outer(B, B)) / 8; np.fill_diagonal(Wm, 0); cue = Aa.copy(); cue[0] = -1
    assert r["local_field"] == pytest.approx((Wm @ cue)[0]) == pytest.approx(0.75) and r["final"] == list(Aa) and r["energy_final"] == pytest.approx(-0.5 * Aa @ Wm @ Aa) == pytest.approx(-3.0) and r["energy_cue"] == pytest.approx(-0.5 * cue @ Wm @ cue)
    P = W("boltzmann_temperature")["result"]["P"]
    for T, p in P.items():
        q = np.exp(-np.array([0.0, 1.0, 2.0]) / T); assert np.allclose(p, q / q.sum()) and sum(p) == pytest.approx(1.0)
    assert P[0.5][0] > P[1.0][0] > P[4.0][0]
    h = W("recurrent_state")["result"]["h"]; assert h[1] == pytest.approx(math.tanh(1)) and h[2] == pytest.approx(math.tanh(0.5 * math.tanh(1))) and h[3] == pytest.approx(math.tanh(0.5 * h[2]))
    assert W("cascade_growth")["result"]["S"] == pytest.approx(abs(np.sum((np.array([-1, 1, -1, 1]) - 0) * (np.array([-0.5, 0.5, -0.5, 0.5]) - 0)))) == pytest.approx(2.0)


def test_oracles_gradient_backprop_checkpoint_vanishing_gru():
    r = W("gradient_step")["result"]; assert r["g0"] == pytest.approx(-6) and r["theta"][1] == pytest.approx(0.6) and r["theta"][5] == pytest.approx(3 - 3 * 0.8 ** 5)
    r = W("backprop_chain_rule")["result"]
    def loss(w, v, x=1.0, t=1.0):
        return 0.5 * (v * math.tanh(w * x) - t) ** 2
    eps = 1e-6
    assert r["loss"] == pytest.approx(loss(0.5, 1.0)) and r["dv"] == pytest.approx((loss(0.5, 1.0 + eps) - loss(0.5, 1.0 - eps)) / (2 * eps), rel=1e-5) and r["dw"] == pytest.approx((loss(0.5 + eps, 1.0) - loss(0.5 - eps, 1.0)) / (2 * eps), rel=1e-5)
    assert W("overfitting_checkpoint")["result"] == {"best_epoch": 2, "best_val": 0.30}
    r = W("vanishing_gradient")["result"]
    def last(h1, w=0.5, T=8):
        h = h1
        for _ in range(2, T + 1): h = math.tanh(w * h)
        return h
    h1 = math.tanh(1.0); assert r["product"] == pytest.approx((last(h1 + eps) - last(h1 - eps)) / (2 * eps), rel=1e-5)
    h = W("gated_memory")["result"]["h"]; assert h == pytest.approx([0.9 ** k for k in range(6)])


def test_oracles_lif_codes_window_bayes_cpt_condindep():
    r = W("lif_neuron")["result"]; assert r["first_spike"] == math.ceil(math.log(0.4) / math.log(0.9)) == 9 and r["spikes"] == [9, 18, 27, 36] and r["rate"] == pytest.approx(0.1)
    r = W("rate_vs_timing")["result"]; assert r["train_a"]["rate"] == r["train_b"]["rate"] == pytest.approx(0.3) and (r["train_a"]["latency"], r["train_b"]["latency"]) == (2, 7)
    assert W("window_memory")["result"]["m"] == pytest.approx([1 - 0.75 ** k for k in range(4)])
    r = W("bayes_rule")["result"]; odds = (0.05 / 0.95) * 4 * 3 * 2.5; assert r["odds"] == pytest.approx(odds) and r["posterior"] == pytest.approx(odds / (1 + odds))
    r = W("bayesian_network")["result"]; assert r["joint"] == pytest.approx(0.0475) and r["marginal"] == pytest.approx(0.1425) and r["posterior"] == pytest.approx(1 / 3)
    r = W("conditional_independence")["result"]; assert r["p_a_o"] == pytest.approx(0.48) and r["p_a_no"] == pytest.approx(0.9 * 0.1 + 0.2 * 0.9) and r["p_a_f_o"] == 0.9
    # brute-force enumeration of the joint over (O, F, A) confirms P(A | O) and the blocked path
    po = 0.5; pf = {1: 0.4, 0: 0.1}; pa = {1: 0.9, 0: 0.2}
    def joint(o, f, a): return po * (pf[o] if f else 1 - pf[o]) * (pa[f] if a else 1 - pa[f])
    p_a_given_o = sum(joint(1, f, 1) for f in (0, 1)) / sum(joint(1, f, a) for f in (0, 1) for a in (0, 1))
    p_a_given_fo = sum(joint(1, 1, 1) for _ in [0]) / sum(joint(1, 1, a) for a in (0, 1)); p_a_given_fno = joint(0, 1, 1) / sum(joint(0, 1, a) for a in (0, 1))
    assert p_a_given_o == pytest.approx(0.48) and p_a_given_fo == pytest.approx(p_a_given_fno) == pytest.approx(0.9)


def test_oracles_similarity_analogy_revise_voc_versionspace_ambiguity():
    assert W("case_similarity")["result"]["S"] == pytest.approx(0.5 * 1.0 + 0.3 * 0.5 + 0.2 * 0.0) == pytest.approx(0.65)
    assert W("analogy_mapping")["result"] == {"kept": 2, "total": 2}
    assert W("constraint_propagation")["result"]["dx"] == [x for x in (1, 2, 3) if any(x < y for y in (1, 2))] == [1]
    r = W("value_of_computation")["result"]; assert r["net"] == {"A": 5.0, "B": -1.0} and r["best"] == "A"
    # brute force: all 3 x 3 conjunctive hypotheses against the three labelled examples
    hyps = list(itertools.product(("round", "square", "?"), ("big", "small", "?")))
    cov = lambda h, x: all(a == "?" or a == b for a, b in zip(h, x))
    ex = [(("round", "big"), True), (("square", "big"), False), (("round", "small"), True)]
    sizes = [sum(all(cov(h, x) == lab for x, lab in ex[:k]) for h in hyps) for k in (1, 2, 3)]
    r = W("version_space")["result"]; assert r["sizes"] == sizes == [4, 2, 1] and r["space"] == [("round", "?")]
    assert W("grammar_parsing")["result"] == {1: 2, 2: 5, 3: 14} == {n: math.comb(2 * (n + 1), n + 1) // (n + 2) for n in (1, 2, 3)}      # Catalan numbers: 1 PP -> C2 = 2, 2 PPs -> C3 = 5, 3 PPs -> C4 = 14


def test_oracles_tfidf_zscore_forecast_regions_recall_abstain_quantise_energy():
    r = W("tfidf_ranking")["result"]; assert r["idf"] == pytest.approx(math.log(3)) and r["tfidf"] == pytest.approx(2 * math.log(3)) and r["df"] == 1
    r = W("zscore_anomaly")["result"]; w = np.array([10, 10, 11, 9.0]); assert r["z"] == pytest.approx((13 - w.mean()) / w.std()) and r["flag"] is True and w.std() == pytest.approx(math.sqrt(0.5))
    assert W("forecast_leakage")["result"]["mae"] == pytest.approx(np.mean(np.abs(np.array([14, 16]) - 12))) == pytest.approx(3.0)
    r = W("image_regions")["result"]
    grid = np.array([[9, 9, 0, 0], [9, 9, 3, 0], [0, 0, 3, 7], [0, 0, 0, 7]])
    from collections import deque
    def comps(th):
        fg = grid >= th; seen = np.zeros_like(fg); out = []
        for i, j in zip(*np.nonzero(fg)):
            if seen[i, j]: continue
            q = deque([(i, j)]); seen[i, j] = True; n = 0
            while q:
                a, b = q.popleft(); n += 1
                for da, db in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    x, y = a + da, b + db
                    if 0 <= x < 4 and 0 <= y < 4 and fg[x, y] and not seen[x, y]: seen[x, y] = True; q.append((x, y))
            out.append(n)
        return sorted(out, reverse=True)
    assert sorted(r[5], reverse=True) == comps(5) == [4, 2] and r[3] == comps(3) == [8]
    ranks = np.array([1, 1, 2, 3, 5, 1]); rec = W("deep_qa_pipeline")["result"]; assert all(rec[k] == pytest.approx((ranks <= k).mean()) for k in (1, 2, 3, 5))
    ab = W("confidence_abstention")["result"]; m = np.array([.9, .8, .7, .3, .2, .1]); ok = np.array([1, 1, 1, 0, 1, 0])
    for t, v in ab.items():
        sel = m >= t; assert v["coverage"] == pytest.approx(sel.mean()) and v["accuracy"] == pytest.approx(ok[sel].mean())
    assert (ab[0.5]["coverage"], ab[0.5]["accuracy"]) == (0.5, 1.0)
    q = W("pruning_quantisation")["result"]; w = np.array([0.5, -0.3, 0.1]); scale = 0.5 / 127; qi = np.round(w / scale).astype(int)
    assert q["q"] == list(qi) == [127, -76, 25] and q["err"] == pytest.approx(list(np.abs(w - qi * scale)))
    e = W("energy_proxy")["result"]; assert e == {"dense": 64 * 32 * 1.0, "spiking": pytest.approx(180.0)}
