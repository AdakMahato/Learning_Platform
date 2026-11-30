"""Server-side accepted answers for the Cognitive Computing depth stages (never shown to learners, never serialised into artifacts). `mode` and `tol` are described in `cc916_core`.

Unlike the hand-typed literals of the older key modules, every numeric or structural key here is *computed from the stage's deterministic engine* when the module loads, and the tests recompute
each one with the independent oracle `ccdepth_reference` and compare. Choice keys are `core.norm_str` of the option text, so the option wording lives in `content/depth.json` and a test checks that
each key is one of the options. No key reads a held-out result."""

from __future__ import annotations

from components.cognitive_computing import ccdepth_agent as AGENT
from components.cognitive_computing import ccdepth_analogy as ANALOGY
from components.cognitive_computing import ccdepth_bayes as BAYES
from components.cognitive_computing import ccdepth_fiction as FICTION
from components.cognitive_computing import ccdepth_image as IMAGE
from components.cognitive_computing import ccdepth_integrate as INTEGRATE
from components.cognitive_computing import ccdepth_meta as META
from components.cognitive_computing import ccdepth_nlg as NLG
from components.cognitive_computing import ccdepth_qa as QA
from components.cognitive_computing import ccdepth_stream as STREAM

PLACEHOLDER = {"fields": [{"id": "note", "mode": "shape", "key": None, "tol": 0.0}]}      # development only: a test fails while any gate still uses it
GATE_IDS = ("bayes_dsep", "analogy_map", "meta_voc", "nlg_control", "agent_flow", "fiction_state", "bigdata_chunk", "image_frame", "qa_estimate", "depth_commit")

BUILT: dict[str, dict] = {}

_ea = BAYES.explaining_away()
BUILT["bayes_dsep"] = {"fields": [
    {"id": "verdicts", "mode": "map", "key": BAYES.gate_verdicts(), "tol": 0.0},
    {"id": "p_f_a", "mode": "num", "key": round(_ea["p_f_given_a"], 6), "tol": 0.0005},
    {"id": "p_f_am", "mode": "num", "key": round(_ea["p_f_given_a_m"], 6), "tol": 0.0005},
    {"id": "claim", "mode": "str", "key": "both are driven by the fault, so they move together; once the fault status is known, the heat reading tells nothing more about the alarm", "tol": 0.0},
    {"id": "guarantee", "mode": "str", "key": "if every path is blocked by the known set, independence follows from the graph; an open path only makes dependence possible, and the arrows themselves are modelling assumptions", "tol": 0.0}]}

_best = ANALOGY.best_mappings("circuit")
assert len(_best["best"]) == 1, "the circuit analogy must have exactly one best mapping"
_roster = ANALOGY.best_mappings("roster")
BUILT["analogy_map"] = {"fields": [
    {"id": "circuit_map", "mode": "map", "key": {f"r{i + 1}": _best["best"][0][o] for i, o in enumerate(ANALOGY.SOURCE["objects"])}, "tol": 0.0},
    {"id": "roster_best", "mode": "num", "key": float(_roster["best_total"]), "tol": 0.0},
    {"id": "roster_ties", "mode": "num", "key": float(len(_roster["best"])), "tol": 0.0},
    {"id": "better", "mode": "str", "key": "the control-cabinet circuit: one mapping preserves all four relations and both higher-order relations, although none of its parts shares a word with the water loop", "tol": 0.0},
    {"id": "reversed_flaw", "mode": "str", "key": "two relations point the opposite way, so the push no longer causes the delivery: argument order is part of the structure", "tol": 0.0},
    {"id": "inference", "mode": "str", "key": "as a hypothesis to test in the target: the analogy suggests it, but only a check in the target can confirm it", "tol": 0.0}]}

_q = META.voc(0.10, "quick")
_second = META.sequence(0.10, "quick", [True, True])[1]
BUILT["meta_voc"] = {"fields": [
    {"id": "p_star", "mode": "num", "key": META.threshold(), "tol": 0.0005},
    {"id": "voc_low", "mode": "num", "key": round(_q["voc"], 6), "tol": 0.01},
    {"id": "upper", "mode": "num", "key": round(META.usable_interval("quick")[1], 6), "tol": 0.002},
    {"id": "net2", "mode": "num", "key": round(_second["net"], 6), "tol": 0.01},
    {"id": "better_test", "mode": "str", "key": "the careful test: its larger value of computation (12.4) outweighs its higher cost, so its net value (6.4) beats the quick test's (5.6)", "tol": 0.0},
    {"id": "zero_why", "mode": "str", "key": "whatever the result, the belief stays above the threshold, so the best action is still to send the crew; a result that cannot change the action has no value", "tol": 0.0},
    {"id": "rule", "mode": "str", "key": "run it only if its expected improvement in the decision exceeds its cost and the budget still covers it; compare the value of computation with the cost, not accuracy with the cost", "tol": 0.0}]}

_VERDICT_TEXT = {"none": "passes every constraint", "required": "omits a required fact", "unsupported": "makes an unsupported claim", "length": "is too long", "format": "breaks the format"}
_d3 = NLG.check(NLG.DRAFTS["D3"])
BUILT["nlg_control"] = {"fields": [
    {"id": "drafts", "mode": "map", "key": {k.lower(): _VERDICT_TEXT[NLG.primary_violation(NLG.check(t))] for k, t in NLG.DRAFTS.items()}, "tol": 0.0},
    {"id": "unsupported_n", "mode": "num", "key": float(len(_d3["unsupported"])), "tol": 0.0},
    {"id": "time_sentence", "mode": "num", "key": float(NLG.sentence_of(NLG.facts()["time"]["evidence"])), "tol": 0.0},
    {"id": "why_constraints", "mode": "str", "key": "fluency is not support: a draft can read well and still state something no fact supports, so each claim is compared with the represented facts and its source", "tol": 0.0},
    {"id": "checker_limit", "mode": "str", "key": "it reads surface forms against small word lists, so an unsupported claim in words it does not list would pass, and passing says nothing about whether the facts themselves are right", "tol": 0.0}]}

BUILT["fiction_state"] = {"fields": [
    {"id": "endings", "mode": "map", "key": {k: FICTION.play(seq)["ending"].lower() for k, seq in FICTION.SEQUENCES.items()}, "tol": 0.0},
    {"id": "min_win", "mode": "num", "key": float(FICTION.explore("design")["min_steps"]["Handover"]), "tol": 0.0},
    {"id": "unreachable", "mode": "str", "key": FICTION.explore("no_icing")["unreachable"][0].lower(), "tol": 0.0},
    {"id": "delay_why", "mode": "str", "key": "the effect of opening the vent depends on how long it stays open: nothing was wrong at the time of the choice, and the consequence arrives when the open-vent counter reaches three", "tol": 0.0},
    {"id": "invariant_fail", "mode": "str", "key": "the crew is conserved: after the inspection it is neither at the station nor out inspecting, so it has been lost", "tol": 0.0}]}
assert len(FICTION.explore("no_icing")["unreachable"]) == 1 and list(FICTION.explore("crew_lost")["violations"]) == ["crew_conserved"] and not FICTION.explore("design")["violations"]

_st = STREAM.stream_stats(2_000)
BUILT["bigdata_chunk"] = {"fields": [
    {"id": "held_ratio", "mode": "num", "key": STREAM.ratio_held(2_000), "tol": 0.0},
    {"id": "merges", "mode": "num", "key": float(_st["counters"]["merges"]), "tol": 0.0},
    {"id": "agree", "mode": "set", "key": ["the row count, the per-sensor counts and the anomaly count agree exactly",
                                         "the mean and the stable-merge variance agree with the in-memory values to within rounding error"], "tol": 0.0},
    {"id": "naive_why", "mode": "str", "key": "it subtracts two huge, almost equal numbers (the sum of squares and the square of the sum over n), so what is left is mostly rounding error; the stable merge never forms that difference", "tol": 0.0},
    {"id": "scale_limit", "mode": "str", "key": "that the method works as a design: it does not show a distributed platform, input and output cost, failure handling or timing at real scale", "tol": 0.0}]}

BUILT["image_frame"] = {"fields": [
    {"id": "serves", "mode": "map", "key": {k: IMAGE.serves(p) for k, p in IMAGE.NAMED.items()}, "tol": 0.0},
    {"id": "miss_why", "mode": "str", "key": "the spots are darker than their surroundings, so a rule for bright objects looks for the wrong polarity, and the lit side of the pipe is one huge bright region that the area limit removes", "tol": 0.0},
    {"id": "glare_why", "mode": "str", "key": "the glare patch stands out from its surroundings in the same way a bright lamp does, so any rule for bright objects reports it", "tol": 0.0},
    {"id": "edge_pick", "mode": "str", "key": "p1: it makes no error on the lamp tuning images and costs 1 operation per pixel, inside the budget", "tol": 0.0},
    {"id": "limits", "mode": "str", "key": "a few synthetic images per application show that polarity, lighting and area limits matter; they do not show accuracy on real photographs, other defects or cameras, or a learned vision model", "tol": 0.0}]}
assert [IMAGE.evaluate("A", "tune", IMAGE.NAMED[k])["errors"] == 0 and IMAGE.COST[IMAGE.NAMED[k]["pre"]] <= IMAGE.APPS["A"]["budget"] for k in IMAGE.NAMED] == [True, False, False, False]

_ref = QA.reference_model()
_ex = QA.example_candidate()
_tab = QA.subset_table()
_best_subset = min(_tab, key=lambda k: _tab[k]["val_brier"])
_srt = sorted(v["val_brier"] for v in _tab.values())
assert _srt[1] - _srt[0] > 5e-4, "the best set of numbers must lead by a visible margin"
BUILT["qa_estimate"] = {"fields": [
    {"id": "z_example", "mode": "num", "key": round(QA.score(_ref, _ex), 6), "tol": 0.01},
    {"id": "p_example", "mode": "num", "key": round(QA.confidence(_ref, _ex), 6), "tol": 0.005},
    {"id": "precision", "mode": "num", "key": round(QA.evaluate(_ref, "validation", 0.8)["abstain"]["precision"], 6), "tol": 0.005},
    {"id": "best_subset", "mode": "str", "key": QA.SUBSET_TEXT[_best_subset], "tol": 0.0},
    {"id": "calib", "mode": "str", "key": "the raw score is not a calibrated probability: used as one it scores far worse, while the estimated model's confidence matches how often candidates are right", "tol": 0.0},
    {"id": "limits", "mode": "str", "key": "it says how often candidates like these were right on this synthetic data, not that a particular answer is right; it is neither the watson service nor a reproduction of any watson estimator", "tol": 0.0}]}

_SHORT = {"extract": "extractor", "sentiment": "sentiment scorer", "summarise": "summariser", "generate": "generator", "check": "checker"}
_handover = AGENT.execute(AGENT.REQUESTS["r4"], "complete")
assert [l["tool"] for l in _handover["lines"]] == ["generate", "sentiment", "summarise", "check"]
BUILT["agent_flow"] = {"fields": [
    {"id": "route", "mode": "map", "key": {k: " + ".join(_SHORT[t] for t in AGENT.plan(AGENT.REQUESTS[k])) for k in ("r1", "r2", "r3", "r4")}, "tol": 0.0},
    {"id": "line_tool", "mode": "map", "key": {f"l{i + 1}": AGENT.TOOL_TEXT[l["tool"]] for i, l in enumerate(_handover["lines"])}, "tol": 0.0},
    {"id": "status_sentence", "mode": "num", "key": float(NLG.sentence_of(NLG.facts()["status"]["evidence"])), "tol": 0.0},
    {"id": "lost_effect", "mode": "str", "key": "the check compares the draft with the facts the extractor produced from the shortened report, not with the truth, so a wrong fact passes; the provenance shows which sentence it came from", "tol": 0.0},
    {"id": "limits", "mode": "str", "key": "a rule-based router over local, deterministic tools: keywords decide the route, nothing is understood or deployed outside this app, and a wrong tool output flows on unless something checks it", "tol": 0.0}]}

_pick = INTEGRATE.answers()
BUILT["depth_commit"] = {"fields": [
    {"id": "choices", "mode": "map", "key": {k: INTEGRATE.TOOLS[v].lower() for k, v in _pick.items()}, "tol": 0.0},
    {"id": "forecast_gain", "mode": "num", "key": round(INTEGRATE.forecast_gain_percent(), 4), "tol": 0.5},
    {"id": "masked", "mode": "str", "key": "once the first spike is inside the window, the standard deviation inflates, so the next spikes are no longer 3σ away: the spike masks its successors, while the median and mad barely move", "tol": 0.0},
    {"id": "no_best", "mode": "str", "key": "no tool wins everywhere: the last value is better one step ahead and the trend six steps ahead, so the choice depends on the task and must be checked on data not used to build the tool", "tol": 0.0},
    {"id": "claim", "mode": "str", "key": "that you operated each depth workflow on fixed teaching data and answered from the engines' results; it does not show performance on real data, a production platform or measured hardware", "tol": 0.0}]}

KEYS = {g: BUILT.get(g, PLACEHOLDER) for g in GATE_IDS}
