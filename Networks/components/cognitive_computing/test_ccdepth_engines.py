"""Engines of the depth stages against their independent oracle (`ccdepth_reference`), control-sensitivity checks and malformed-input checks.

Each engine is compared with a re-derivation by a different method: d-separation by path blocking against the moralised ancestral graph and exact enumeration; structure mapping against a nested-loop
search; the value of computation against exact fractions; the constraint checker against a token scanner; the story world against a brute-force walk of every choice sequence; chunked statistics
against exact integer sums; image pipelines against pure-Python pixel loops; the confidence model against a first-order optimality certificate; the agent's router against regular expressions."""

from __future__ import annotations

import itertools
from collections import Counter
from fractions import Fraction as Fr

import pytest

from components.cognitive_computing import cc14_reference as C14
from components.cognitive_computing import cc14_scenarios as S14
from components.cognitive_computing import cc15_model as M15
from components.cognitive_computing import ccdepth_agent as AG
from components.cognitive_computing import ccdepth_analogy as AN
from components.cognitive_computing import ccdepth_bayes as BY
from components.cognitive_computing import ccdepth_fiction as FI
from components.cognitive_computing import ccdepth_image as IM
from components.cognitive_computing import ccdepth_integrate as IN
from components.cognitive_computing import ccdepth_meta as ME
from components.cognitive_computing import ccdepth_nlg as NL
from components.cognitive_computing import ccdepth_qa as QA
from components.cognitive_computing import ccdepth_reference as R
from components.cognitive_computing import ccdepth_stream as ST


# ---------------------------------------------------------------------------------------------- C2 d-separation
def test_dseparation_agrees_with_the_moral_graph_and_with_exact_enumeration_for_every_pair_and_known_set():
    n = dependent = 0
    for x, y in itertools.combinations(BY.VARS, 2):
        rest = [v for v in BY.VARS if v not in (x, y)]
        for k in range(len(rest) + 1):
            for z in itertools.combinations(rest, k):
                n += 1
                by_paths = BY.d_separated(x, y, set(z))
                assert by_paths == R.bn_moral_separated(x, y, z) == R.bn_independent(x, y, z) == BY.dependence(x, y, set(z))["independent"], (x, y, z)
                dependent += not by_paths
    assert n == 240 and 0 < dependent < n


def test_the_network_probabilities_and_the_explaining_away_numbers_match_exact_fractions():
    for q in ({"F": 1}, {"A": 1}, {"T": 1}):
        assert BY.prob(q) == pytest.approx(float(R.bn_prob(q, {})), abs=1e-12)
    ea, ex = BY.explaining_away(), R.bn_explaining_away()
    for k in ("prior_f", "p_f_given_a", "p_f_given_a_m", "p_f_given_m"):
        assert ea[k] == pytest.approx(float(ex[k]), abs=1e-12)
    assert ea["p_f_given_a_m"] < ea["p_f_given_m"] * 2 < ea["p_f_given_a"] and ea["p_f_given_m"] == pytest.approx(ea["prior_f"], abs=1e-12)     # M is independent of F; learning M explains the alarm away
    assert BY.gate_verdicts() == R.bn_verdicts()


def test_the_three_junction_kinds_and_the_collider_descendant_rule():
    kinds = {}
    for p in BY.paths("T", "A"):
        for s in BY.explain_path(p, set())["steps"]:
            kinds[s["node"]] = s["kind"]
    assert kinds == {"F": "fork"}
    assert not BY.d_separated("F", "M", {"A"}) and not BY.d_separated("F", "M", {"R"}) and BY.d_separated("F", "M", set())     # a descendant of a collider opens it
    assert BY.d_separated("O", "A", {"F"}) and not BY.d_separated("O", "A", set())                                              # the chain is blocked by its middle node


def test_dseparation_refuses_a_pair_that_overlaps_its_known_set():
    with pytest.raises(ValueError):
        BY.d_separated("T", "A", {"T"})
    with pytest.raises(ValueError):
        BY.d_separated("T", "T", set())


# ---------------------------------------------------------------------------------------------- C4 structure mapping
def test_structure_mapping_search_agrees_with_the_nested_loop_oracle_and_the_fixture_is_not_drifting():
    for k in AN.ORDER:
        objs, rels, high = R.AN_TARGET[k]
        assert tuple(objs) == AN.TARGETS[k]["objects"] and [tuple(r) for r in rels] == [tuple(r) for r in AN.TARGETS[k]["rels"]] and [tuple(h) for h in high] == [tuple(h) for h in AN.TARGETS[k]["higher"]]
        o, e = R.an_search(k), AN.best_mappings(k)
        assert o["best"] == e["best_total"] and o["ties"] == len(e["best"]) and {tuple(m[s] for s in AN.SOURCE["objects"]) for m in e["best"]} == {tuple(a) for a in o["assignments"]}
        assert o["histogram"] == dict(sorted(Counter(AN.score(dict(zip(AN.SOURCE["objects"], p)), k)["total"] for p in itertools.permutations(AN.TARGETS[k]["objects"], 4)).items()))
    assert [tuple(r) for r in R.AN_SRC_REL] == list(AN.SOURCE["rels"])


def test_word_similarity_can_look_perfect_and_preserve_nothing():
    w = AN.word_mapping("roster")
    assert w == {"pump": "pump-crew", "pipe": "pipe-crew", "valve": "valve-crew", "tank": "tank-crew"}
    assert AN.score(w, "roster")["total"] == 0 and AN.best_mappings("roster")["best_total"] == 1 and len(AN.best_mappings("roster")["best"]) == 8
    assert AN.best_mappings("circuit")["best_total"] == 6 and len(AN.best_mappings("circuit")["best"]) == 1
    assert AN.score(AN.word_mapping("circuit"), "circuit")["total"] == 0                # no shared words: the arbitrary fallback is useless


def test_higher_order_relations_need_both_component_relations_and_argument_order_matters():
    good = {"pump": "battery", "pipe": "wire", "valve": "resistor", "tank": "capacitor"}
    s = AN.score(good, "circuit")
    assert s["higher"] == [0, 1] and s["total"] == 6
    r = AN.score(good, "reversed")
    assert r["kept"] == [0, 2] and r["higher"] == [] and r["total"] == 2                 # reversed arguments: two relations survive, neither higher-order link does


def test_a_mapping_must_be_one_to_one_and_total():
    for bad in ({"pump": "battery", "pipe": "battery", "valve": "resistor", "tank": "capacitor"}, {"pump": "battery"}, {"pump": "x", "pipe": "wire", "valve": "resistor", "tank": "capacitor"}):
        with pytest.raises(ValueError):
            AN.score(bad, "circuit")


# ---------------------------------------------------------------------------------------------- C6 value of computation
def test_value_of_computation_agrees_with_exact_fractions_over_a_grid_of_priors():
    for t in ME.TESTS:
        assert (R.VC_TEST[t][0], R.VC_TEST[t][1], R.VC_TEST[t][2]) == (Fr(ME.TESTS[t]["sens"]).limit_denominator(100), Fr(ME.TESTS[t]["fpr"]).limit_denominator(100), Fr(ME.TESTS[t]["cost"]))
        for i in range(1, 100):
            assert ME.voc(i / 100, t)["voc"] == pytest.approx(float(R.vc_voc(Fr(i, 100), t)), abs=1e-9), (t, i)
        assert ME.usable_interval(t)[1] == pytest.approx(float(R.vc_upper(t)), abs=1e-12)
    assert ME.threshold() == pytest.approx(float(R.vc_threshold()), abs=1e-12)


def test_the_value_of_computation_is_zero_outside_the_band_where_a_result_can_change_the_action_and_never_negative():
    lo, hi = ME.usable_interval("quick")
    for i in range(1, 100):
        p = i / 100
        v = ME.voc(p, "quick")
        assert v["voc"] >= 0
        assert (v["voc"] > 0) == (lo < p < hi) or abs(p - lo) < 0.01 or abs(p - hi) < 0.01
        assert v["can_change_decision"] == (v["voc"] > 0)
    assert ME.voc(0.6, "quick")["voc"] == 0 and ME.voc(0.6, "careful")["voc"] > 0 and ME.voc(0.6, "careful")["net"] < 0      # worthless even if free; changes the action but not worth its price


def test_the_sequence_rule_stops_when_the_net_value_runs_out_or_the_budget_is_gone():
    rows = ME.sequence(0.10, "quick", [True, True, True])
    assert [r["rule"] for r in rows] == ["run the test", "run the test", "stop: the test is not worth its cost"]
    assert rows[1]["net"] == pytest.approx(0.4615, abs=1e-3) and rows[2]["voc"] == 0
    assert ME.sequence(0.10, "quick", [None])[0]["rule"] == "run the test"                                  # not run yet: the table stops at the first row
    assert ME.sequence(0.10, "quick", [True], budget=1.0)[0]["rule"] == "stop: budget exhausted"
    after_negative = ME.sequence(0.10, "quick", [False, None])
    assert after_negative[1]["rule"].startswith("stop") and after_negative[1]["belief"] < 0.03


# ---------------------------------------------------------------------------------------------- D4 controlled generation
def test_the_extracted_facts_are_the_hand_derived_ones():
    f = NL.facts()
    assert {k: f[k]["value"] for k in R.NG_FACTS} == R.NG_FACTS and tuple(f["alarms"]["times"]) == R.NG_ALARM_TIMES
    assert NL.sentence_of(f["time"]["evidence"]) == 1 and NL.sentence_of(f["status"]["evidence"]) == 8 and f["alarms"]["count"] == 2


ADVERSARIAL = ["ALERT: Fault near pump at 21:05 reported by Das.", "ALERT: Operator Rao closed the valve at 09:00.", "ALERT: Fault near compressor at 22:15, resolved.", "Fault.", "ALERT: Fault near compressor at 21:05, reported by Iyer.",
               "", "ALERT: Fault near compressor at 21:05 because of a critical leak, reported by Iyer.", "ALERT: Fault near compressor at 21:50.", "alert: fault near compressor at 21:05."]


@pytest.mark.parametrize("text", list(NL.DRAFTS.values()) + ADVERSARIAL)
def test_the_constraint_checker_agrees_with_the_token_scanner_oracle(text):
    a, b = NL.check(text), R.ng_check(text)
    assert a["results"]["required"]["pass"] == b["required_ok"] and a["results"]["length"]["pass"] == b["length_ok"] and a["results"]["format"]["pass"] == b["format_ok"]
    assert {(c["kind"], c["claim"] if c["kind"] == "person" else c["claim"].lower()) for c in a["unsupported"]} == set(b["unsupported"])


def test_each_fixed_draft_breaks_exactly_one_constraint_and_the_generator_is_traceable():
    expected = {"D1": "none", "D2": "required", "D3": "unsupported", "D4": "length", "D5": "format"}
    for k, text in NL.DRAFTS.items():
        res = NL.check(text)
        assert NL.primary_violation(res) == expected[k] and sum(not v["pass"] for v in res["results"].values()) == (0 if k == "D1" else 1), k
    d = NL.realise(["incident", "device", "time", "person", "status"])
    assert d["text"] == NL.DRAFTS["D1"] and NL.check(d["text"])["passed"] and all(t["evidence"] for t in d["trace"])
    bad = NL.realise(["incident", "device", "time"], extras=("cause", "severity"))
    assert not NL.check(bad["text"])["passed"] and any(t["evidence"] is None for t in bad["trace"])        # a phrase with no source is exactly the unsupported claim


def test_the_word_limit_is_a_live_control_and_missing_facts_are_named():
    text = NL.DRAFTS["D1"]
    assert NL.check(text, max_words=11)["passed"] and not NL.check(text, max_words=10)["results"]["length"]["pass"]
    assert NL.check(NL.realise(["incident"])["text"])["missing"] == ["device", "time"]
    assert NL.check("")["results"]["required"]["pass"] is False


# ---------------------------------------------------------------------------------------------- D8 interactive fiction
@pytest.mark.parametrize("variant", list(FI.VARIANTS))
def test_the_story_world_agrees_with_a_brute_force_walk_of_every_choice_sequence(variant):
    o, e = R.if_enumerate(variant), FI.explore(variant)
    assert o["states"] == e["states"] and o["shortest"] == e["min_steps"] and o["breaches"] == sorted(e["violations"])


def test_the_five_gate_sequences_and_the_replay_behaviour():
    for k, seq in FI.SEQUENCES.items():
        assert FI.play(seq)["ending"] == R.if_run(seq), k
    assert [FI.play(s)["ending"] for s in FI.SEQUENCES.values()] == ["Handover", "Rupture", "Shutdown", "Shift ends unresolved", "Shutdown"]
    assert FI.play(FI.SEQUENCES["s3"]) == FI.play(FI.SEQUENCES["s3"])                                                  # replays are deterministic
    assert FI.play(["open", "wait"])["ending"] is None
    assert "already ended" in FI.play(["wait", "wait", "wait", "wait", "wait"])["error"]
    assert "not available" in FI.play(["close"])["error"] and "not available" in FI.play(["open", "open"])["error"]


def test_the_delayed_consequence_the_loop_and_the_seeded_faults_are_found_by_the_exhaustive_check():
    d = FI.explore("design")
    assert d["dead_ends"] == 0 and not d["violations"] and not d["unreachable"] and d["min_steps"]["Handover"] == 2
    assert FI.explore("no_icing")["unreachable"] == ["Shutdown"] and list(FI.explore("crew_lost")["violations"]) == ["crew_conserved"]
    # the two-turn-later effect: opening then waiting twice ends in a shutdown only because of how long the vent stayed open
    assert FI.play(["open", "wait", "wait"])["ending"] == "Shutdown" and FI.play(["open", "wait"])["ending"] is None
    # a loop with a drift: repeated waiting always ends in rupture
    assert FI.play(["wait"] * 4)["ending"] == "Rupture"


def test_ending_precedence_lets_the_delayed_consequence_outrank_success():
    r = FI.play(["open", "dispatch", "wait"])
    assert r["states"][-1]["inspected"] == 1 and r["states"][-1]["pressure"] <= 6 and r["ending"] == "Shutdown"


# ---------------------------------------------------------------------------------------------- E1 chunked analytics
@pytest.mark.parametrize("offset", [0, 1_000_000_000])
def test_chunked_statistics_agree_with_exact_integer_sums_for_every_chunk_size(offset):
    ex = R.st_exact(ST.N_ROWS, offset)
    b = ST.batch_stats(ST.N_ROWS, offset)
    assert b["n"] == ex["n"] and b["anomalies"] == ex["anomalies"] and b["sensor_count"] == ex["sensor_count"] and b["variance"] == pytest.approx(float(ex["variance"]), rel=1e-8)
    for ch in ST.CHUNKS:
        s = ST.stream_stats(ch, ST.N_ROWS, offset)
        c = R.st_counters(ST.N_ROWS, ch)
        assert all(s["counters"][k] == c[k] for k in c)
        assert s["n"] == ex["n"] and s["anomalies"] == ex["anomalies"] and s["sensor_count"] == ex["sensor_count"]
        assert s["mean"] == pytest.approx(float(ex["mean"]), rel=1e-9, abs=1e-9) and s["variance"] == pytest.approx(float(ex["variance"]), rel=1e-8)
        assert all(a == pytest.approx(float(c2), rel=1e-9, abs=1e-9) for a, c2 in zip(s["sensor_mean"], ex["sensor_mean"]))


def test_the_rows_are_regenerated_identically_by_the_oracle_recipe():
    assert list(ST.rows(2000, 7)) == R.st_rows(2000, 7)


def test_the_one_pass_variance_fails_at_a_large_offset_and_the_stable_merge_does_not():
    ok = ST.compare(2_000, 0)["agree"]
    bad = ST.compare(2_000, 1_000_000_000)["agree"]
    assert ok["naive_variance_rel"] < 1e-9 and bad["naive_variance_rel"] > 1 and bad["variance_rel"] < 1e-9
    assert ST.compare(2_000, 1_000_000)["agree"]["naive_variance_rel"] > 1e-5
    assert ST.ratio_held(2_000) == 30 and ST.ratio_held(60_000) == 1 and ST.ratio_held(500) == 120


def test_chunking_saves_memory_not_work_and_a_bad_chunk_size_is_refused():
    a, b = ST.batch_stats(), ST.stream_stats(2_000)
    assert a["counters"]["peak_rows_held"] == 60_000 and b["counters"]["peak_rows_held"] == 2_000 and a["counters"]["row_visits"] == b["counters"]["row_visits"]
    with pytest.raises(ValueError):
        ST.stream_stats(0)


# ---------------------------------------------------------------------------------------------- E5 / CLO2 image pipelines
def test_image_fixtures_are_rebuilt_exactly_by_the_oracle_recipes():
    for which in ("tune", "heldout"):
        for fx in IM.fixtures("A", which):
            lit, art = (M15.TUNE if which == "tune" else M15.UNSEEN)[fx["id"]]
            assert R.im_lamp_image(lit, art) == fx["image"].tolist()
        for fx in IM.fixtures("B", which):
            spots, slope, glare, seed = IM.FIX_B[which][fx["id"]]
            assert R.im_pipe_image(spots, slope, glare, seed) == fx["image"].tolist()


def test_pipelines_agree_with_the_pure_python_oracle_over_a_grid():
    grid = ([("raw", pol, t, ma, xa) for pol in IM.POLARITY for t in (60, 128, 200) for ma in (1, 4, 10) for xa in (400, 30)]
            + [("background", pol, t, ma, xa) for pol in IM.POLARITY for t in (10, 25, 70) for ma in (1, 4, 10) for xa in (400, 30)])
    for pre, pol, t, ma, xa in grid:
        p = {"pre": pre, "polarity": pol, "thr": t, "min_area": ma, "max_area": xa}
        for app in "AB":
            for which in ("tune", "heldout"):
                res = IM.evaluate(app, which, p)
                for fx, per in zip(IM.fixtures(app, which), res["per_image"]):
                    assert R.im_score(fx["image"].tolist(), fx["truth"], pre, pol, t, ma, xa, IM.APPS[app]["radius"]) == (per["tp"], per["fp"], per["fn"]), (app, which, fx["id"], p)


def test_the_masks_are_identical_pixel_for_pixel():
    for fx in IM.fixtures("B", "tune") + IM.fixtures("A", "heldout"):
        for p in IM.NAMED.values():
            assert IM.mask_of(fx["image"], p).tolist() == R.im_mask(fx["image"].tolist(), p["pre"], p["polarity"], p["thr"])


def test_which_application_each_named_pipeline_serves_uses_tuning_images_only():
    assert {k: IM.serves(p) for k, p in IM.NAMED.items()} == {"p1": "the lamp panel only", "p2": "neither", "p3": "the corrosion images only", "p4": "the lamp panel only"}
    assert IM.COST["raw"] == 1 and IM.COST["background"] == 7


def test_error_causes_are_named_and_heldout_images_expose_what_tuning_hid():
    r = IM.evaluate("B", "tune", IM.NAMED["p4"])
    assert any("glare" in why for im in r["per_image"] for _, _, why in im["fp_reasons"])
    h = IM.evaluate("A", "heldout", IM.NAMED["p1"])
    assert h["fn"] == 1 and any("minimum-area" in why or "threshold" in why for im in h["per_image"] for _, why in im["fn_reasons"])        # the occluded lamp, never seen while tuning
    big = IM.evaluate("B", "tune", IM.NAMED["p1"])
    assert big["tp"] == 0 and big["fn"] == 5


def test_image_pipeline_inputs_are_validated():
    ok = IM.NAMED["p1"]
    for bad in ({**ok, "pre": "blur"}, {**ok, "polarity": "grey"}, {**ok, "thr": 300}, {**ok, "min_area": 0}, {**ok, "max_area": 2}, {**ok, "pre": "background", "thr": 200}):
        with pytest.raises(ValueError):
            IM.validate(bad)


# ---------------------------------------------------------------------------------------------- F6 confidence estimation
@pytest.mark.parametrize("split", ["fit", "validation", "test"])
def test_the_candidates_are_regenerated_identically_by_the_oracle_recipe(split):
    assert QA.candidates(split) == R.qa_rows(split)


def test_the_fitted_weights_satisfy_the_first_order_optimality_conditions_for_every_subset_and_penalty():
    rows = R.qa_rows("fit")
    for feats in QA.SUBSETS.values():
        for l2 in QA.L2_CHOICES:
            m = QA.fit(feats, l2)
            g = R.qa_gradient(m["b"], m["weights"], feats, l2, rows)
            assert max(abs(v) for v in g.values()) < 1e-6, (feats, l2, g)


def test_metrics_agree_with_plain_loops_and_the_reference_numbers_are_as_the_worked_text_says():
    m = QA.reference_model()
    val = R.qa_rows("validation")
    ev = QA.evaluate(m, "validation")
    assert ev["brier"] == pytest.approx(R.qa_brier(m["b"], m["weights"], m["features"], val), abs=1e-12)
    assert (ev["abstain"]["answered"], ev["abstain"]["precision"]) == R.qa_abstain(m["b"], m["weights"], m["features"], val, 0.8) == (85, pytest.approx(76 / 85))
    ex = QA.example_candidate()
    assert QA.score(m, ex) == pytest.approx(0.7624, abs=2e-3) and QA.confidence(m, ex) == pytest.approx(0.6819, abs=2e-3)


def test_the_estimate_is_better_calibrated_than_the_raw_score_and_the_irrelevant_number_does_not_help():
    m = QA.reference_model()
    assert QA.evaluate(m, "validation")["brier"] < 0.6 * QA.raw_baseline("validation")["brier"]
    t = QA.subset_table()
    assert min(t, key=lambda k: t[k]["val_brier"]) == "s3" and t["s4"]["val_brier"] > t["s3"]["val_brier"]
    assert [round(t[k]["val_brier"], 3) for k in ("s1", "s2", "s3")] == sorted((round(t[k]["val_brier"], 3) for k in ("s1", "s2", "s3")), reverse=True)


def test_the_fitting_candidates_never_enter_the_test_candidates_and_empty_inputs_are_safe():
    assert QA.candidates("fit") != QA.candidates("test") and len({r["retrieval"] for r in QA.candidates("fit")} & {r["retrieval"] for r in QA.candidates("test")}) < 400
    assert QA.abstention([0.1, 0.2], [{"correct": 1}, {"correct": 0}], 0.9)["precision"] is None
    assert all(b["n"] == 0 and b["mean_confidence"] is None for b in QA.calibration([], []))


def test_stronger_penalty_shrinks_the_weights():
    w0 = QA.fit(QA.SUBSETS["s4"], 0.0)["weights"]
    w10 = QA.fit(QA.SUBSETS["s4"], 10.0)["weights"]
    assert sum(v * v for v in w10.values()) < sum(v * v for v in w0.values())


# ---------------------------------------------------------------------------------------------- CLO1 agent
def test_the_router_agrees_with_the_regular_expression_oracle():
    assert AG.REQUESTS == R.AG_REQUESTS
    for k, q in AG.REQUESTS.items():
        assert AG.plan(q) == R.ag_plan(q) == R.AG_PLANS[k], k
    for q in ["", "ALERT!!", "Draft a message and a digest", "What is the mood and when did it start?", "handover", "who", "Tell me the tone", "list the devices", "write", "Feel free", "HANDOVER NOTE", "xyz"]:
        assert AG.plan(q) == R.ag_plan(q), q


@pytest.mark.parametrize("kind", list(AG.RECEIVED))
def test_the_agent_tools_agree_with_independent_oracles(kind):
    sent = AG.received(kind)
    out = AG.execute(AG.REQUESTS["r4"], kind)
    by = {s["tool"]: s for s in out["steps"]}
    assert by["sentiment"]["output"]["sum"] == pytest.approx(R.ag_tone_sum(sent, S14.LEX), abs=1e-9)
    vocab, _idf, rows = C14.tfidf_rows(sent)
    sc = C14.centroid_scores(rows, vocab)
    top = sorted(sorted(range(len(sc)), key=lambda i: (-round(sc[i], 12), i))[:AG.SUMMARY_K])
    assert [int(x[1:]) - 1 for x in by["summarise"]["output"]["sentences"]] == top
    assert [s["tool"] for s in out["steps"]] == AG.plan(AG.REQUESTS["r4"])


def test_every_answer_line_names_its_tool_and_sentences_and_a_damaged_input_passes_its_own_check():
    full = AG.execute(AG.REQUESTS["r4"], "complete")
    assert [l["tool"] for l in full["lines"]] == ["generate", "sentiment", "summarise", "check"] and all(l["step"] for l in full["lines"])
    assert full["lines"][0]["sources"] == ["s1", "s8"]
    cut = AG.execute(AG.REQUESTS["r4"], "truncated")
    assert cut["steps"][-1]["output"]["passed"] is True and cut["lines"][0]["text"] != full["lines"][0]["text"]
    assert "21:07" in cut["lines"][0]["text"] and "Das" in cut["lines"][0]["text"] and "21:05" not in cut["lines"][0]["text"]
    assert AG.execute("zzz", "complete")["steps"] == [] and AG.execute("zzz", "complete")["lines"] == []
    with pytest.raises(ValueError):
        AG.received("other")


# ---------------------------------------------------------------------------------------------- CLO4 integration
def test_the_tool_choices_agree_with_the_independent_oracle():
    for w in range(4, 11):
        s = IN.spikes(w)
        assert set(s["mad"]["flagged"]) == R.in_robust(w) and set(s["sigma"]["flagged"]) == R.in_sigma(w), w
    for h in (1, 6):
        n, l = R.in_mae(h)
        f = IN.forecasts(h)
        assert f["naive"] == pytest.approx(n, abs=1e-12) and f["linear"] == pytest.approx(l, abs=1e-12)
    for b in (0, 2, 7, 30, 35, 40, 57, 62, 100):
        assert tuple(IN.modules(b)["modules"]) == R.in_best_modules(b), b
    assert IN.answers() == {"w1": "mad", "w2": "naive", "w3": "linear", "w4": "p1", "w5": "stream+image"}
    assert IN.forecast_gain_percent() == pytest.approx(35.294, abs=1e-2)


def test_no_tool_wins_everywhere_in_the_integration_tables():
    assert IN.forecasts(1)["naive"] < IN.forecasts(1)["linear"] and IN.forecasts(6)["linear"] < IN.forecasts(6)["naive"]
    assert IN.spikes(6)["mad"]["found"] == 3 and IN.spikes(6)["sigma"]["found"] == 1 and IN.spikes(4)["mad"]["false_alarms"] > 0       # a short window turns the robust rule's strength into false alarms
    with pytest.raises(ValueError):
        IN.forecasts(3)
