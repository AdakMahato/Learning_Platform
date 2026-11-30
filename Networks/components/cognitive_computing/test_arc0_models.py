"""Arc 0 pure-model tests: scenario data, threshold / difference / rate maths, unknown-state handling, the layered policy (against the
independent reference oracle), evidence handling, architecture validation and fault injection. No browser, no Streamlit runtime.

Run:  python -m pytest components/cognitive_computing/test_arc0_models.py -q
"""

from __future__ import annotations

import itertools
import json
import math
from fractions import Fraction

import pytest

from components.cognitive_computing import aster_architecture as arch
from components.cognitive_computing import aster_evidence as ev
from components.cognitive_computing import aster_figures as figs
from components.cognitive_computing import aster_model as model
from components.cognitive_computing import aster_reference as ref
from components.cognitive_computing import aster_scenarios as sc
from components.cognitive_computing.aster_testkit import make_scenario


# --- scenario data ------------------------------------------------------------------------------------------------------------------------------

def test_scenario_ids_and_canonical_values_match_the_specification():
    assert sc.SCENARIO_IDS == ("A", "B", "C", "D", "E")
    for sid in sc.SCENARIO_IDS:
        s = sc.get_scenario(sid)
        assert Fraction(str(s["t07"])) == Fraction(ref.T07[sid]), sid
        assert Fraction(str(s["t03"])) == Fraction(ref.T03[sid]), sid
        assert Fraction(str(s["load_kw"])) == Fraction(ref.LOAD[sid]), sid
        want = ref.SMOKE[sid]
        got = "unknown" if sc.smoke_state(s) == "unknown" else ("1" if sc.smoke_state(s) == "fresh_detected" else "0")
        assert got == want, sid
    assert [(sc.time_label(sc.get_scenario("B"), m), v) for m, v in sc.get_scenario("B")["t07_history"]] == \
        [(t, float(v)) for t, v in ref.B_HISTORY]


def test_unseen_case_has_no_hidden_ground_truth():
    assert sc.get_scenario("E")["hindsight"] is None
    assert sc.get_scenario("E")["later_record"] is None
    assert sc.get_scenario("E")["t07_placement_verified"] is None


def test_scenario_b_probe_status_is_not_transferred_from_a():
    assert sc.get_scenario("A")["t07_placement_verified"] is False
    assert sc.get_scenario("B")["t07_placement_verified"] is True
    assert "probe" not in sc.get_scenario("B")["later_record"]["text"].lower().replace("probe had", "")  # B's diagnosis is the battery connector
    assert "battery" in sc.get_scenario("B")["later_record"]["text"].lower()


def test_unknown_scenario_id_is_a_clear_error():
    with pytest.raises(KeyError, match="Unknown Aster scenario"):
        sc.get_scenario("Z")


def test_stale_smoke_is_unknown_whatever_its_stored_value():
    s = make_scenario(t07=30, t03=30, smoke="0", load=1.0, trend=("status", "flat"), report=False)
    s["smoke"] = {"value": 0, "fresh": False}                    # a stale zero is still not a fresh zero
    assert sc.smoke_state(s) == "unknown"
    s["smoke"] = {"value": 1, "fresh": False}
    assert sc.smoke_state(s) == "unknown"


# --- threshold rule -------------------------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("t07,tau,expected", [(29.9, 30.0, 0), (30.0, 30.0, 1), (30.1, 30.0, 1), (41.0, 41.0, 1), (24.0, 24.0, 1), (23.9, 24.0, 0)])
def test_threshold_boundary_is_inclusive(t07, tau, expected):
    assert model.threshold_alert(t07, tau) == expected == ref.legacy(str(t07), str(tau))


def test_legacy_outputs_for_every_scenario_at_default_threshold():
    for sid, want in ref.LEGACY_AT_30.items():
        assert model.run_legacy(sc.get_scenario(sid))["alert"] == want, sid
    assert model.threshold_alert(32.4, 30.0) == 1          # Scenario A: 32.4 >= 30.0 -> alert
    assert model.threshold_alert(28.4, 30.0) == 0          # Scenario B stays silent


@pytest.mark.parametrize("bad", [True, "30", None, float("nan"), float("inf"), -float("inf")])
def test_threshold_rejects_non_finite_or_non_numeric_inputs(bad):
    with pytest.raises((TypeError, ValueError)):
        model.threshold_alert(bad, 30.0)
    with pytest.raises((TypeError, ValueError)):
        model.threshold_alert(30.0, bad)


def test_threshold_trace_shows_each_step_and_its_limit():
    steps = model.threshold_trace(32.4, 30.0)
    assert [s["step"] for s in steps] == ["input", "threshold", "comparison", "output", "limit"]
    assert "32.4 ≥ 30.0 is true" in steps[2]["text"]
    assert "A = 1" in steps[3]["text"]
    assert "does not identify the physical cause" in steps[4]["text"]
    assert "is false" in model.threshold_trace(28.4, 30.0)[2]["text"]


# --- derived quantities --------------------------------------------------------------------------------------------------------------------------------

def test_sensor_difference_matches_exact_hand_arithmetic():
    assert model.sensor_difference(32.4, 25.1) == 7.3 == float(ref.DELTA["A"])
    for sid in sc.SCENARIO_IDS:
        s = sc.get_scenario(sid)
        assert model.sensor_difference(s["t07"], s["t03"]) == float(ref.DELTA[sid]), sid
    assert model.sensor_difference(25.1, 32.4) == -7.3                  # signed


def test_rate_of_change_scenario_b_is_exactly_point_six():
    assert model.rate_of_change(0, 4, 26.0, 28.4) == 0.6 == float(ref.RATE_B)
    assert model.history_rate(sc.get_scenario("B")["t07_history"]) == 0.6
    assert model.rate_of_change(-2, 0, 27.2, 28.4) == 0.6               # a sub-window gives the same rate here


@pytest.mark.parametrize("start,end", [(5, 5), (5, 4), (0, -3)])
def test_rate_rejects_zero_or_negative_elapsed_time(start, end):
    with pytest.raises(ValueError, match="elapsed time"):
        model.rate_of_change(start, end, 20.0, 25.0)


def test_rate_needs_two_readings():
    with pytest.raises(ValueError):
        model.history_rate(((0, 25.0),))


def test_qualitative_trends_never_get_a_fabricated_number():
    for sid in ("A", "C", "D"):
        assert model.scenario_rate(sc.get_scenario(sid)) == (None, None), sid
    assert model.scenario_rate(sc.get_scenario("E")) == (1.2, None)
    assert model.scenario_rate(sc.get_scenario("B")) == (0.6, None)


def test_invalid_timestamps_do_not_produce_a_fabricated_trend():
    s = make_scenario(t07=28.4, t03=28.1, smoke="0", load=1.0, trend=("status", "flat"), report=False)
    s["trend"] = {"kind": "numeric_from_history", "status": "rising", "rate_c_per_min": None, "note": ""}
    for bad_hist in (((0, 26.0), (0, 28.4)), ((4, 26.0), (0, 28.4)), ((0, 28.4),)):
        s["t07_history"] = bad_hist
        rate, warning = model.scenario_rate(s)
        assert rate is None and warning and "trend unavailable" in warning
        result = model.run_policy(s)
        assert result["rate_c_per_min"] is None
        assert not result["conditions"]["concerning_trend"]["fired"] or result["conditions"]["concerning_trend"]["text"].startswith("trend is")
        assert any("trend unavailable" in w for w in result["warnings"])


# --- layered policy vs the independent oracle ---------------------------------------------------------------------------------------------------------

def test_canonical_scenarios_match_the_hand_derived_expectations():
    for sid in sc.SCENARIO_IDS:
        r = model.run_policy_by_id(sid)
        assert r["response"] == ref.POLICY_DEFAULT[sid], sid
        assert {x.split("_")[0] for x in r["fired_rule_ids"]} == ref.FIRED_DEFAULT[sid], (sid, r["fired_rule_ids"])


def test_the_reference_oracle_agrees_with_its_own_stated_expectations():
    for sid, inp in ref.CANONICAL_INPUTS.items():
        assert ref.LEVEL_NAMES[ref.policy_level(tau="30.0", **inp)] == ref.POLICY_DEFAULT[sid], sid


def test_policy_has_three_levels_and_the_required_priority_behaviours():
    assert model.RESPONSE_LEVELS == ("MONITOR", "INSPECT / VERIFY", "URGENT INVESTIGATION")
    assert model.run_policy_by_id("D")["response"] == model.URGENT and "R1_fresh_smoke_detected" in model.run_policy_by_id("D")["fired_rule_ids"]
    b = model.run_policy_by_id("B")                                   # urgent although the temperature threshold is NOT crossed
    assert b["legacy"]["alert"] == 0 and b["response"] == model.URGENT and "R2_corroborated_combination" in b["fired_rule_ids"]
    c = model.run_policy_by_id("C")
    assert c["response"] == model.MONITOR and c["fired_rule_ids"] == ["R6_no_anomaly"] and c["unknowns"] == []


def test_scenario_a_is_verify_even_though_t07_is_above_the_threshold():
    a = model.run_policy_by_id("A")
    assert a["legacy"]["alert"] == 1
    assert a["response"] == model.INSPECT                              # not MONITOR (alert not cancelled), not URGENT (no corroboration)
    assert a["conditions"]["threshold_crossed"]["fired"] and a["conditions"]["large_sensor_difference"]["fired"]
    assert a["sensor_difference_c"] == 7.3


def test_a_discrepancy_never_silently_cancels_an_alert():
    # T07 above the threshold, T03 agreeing / disagreeing: never MONITOR
    for t03 in (25.1, 31.0, 40.0):
        s = make_scenario(t07=33.0, t03=t03, smoke="0", load=1.0, trend=("status", "flat"), report=False)
        assert model.run_policy(s)["response"] != model.MONITOR, t03
    with pytest.raises(ValueError):
        model.validate_settings({"single_discrepant_response": model.MONITOR})   # a lone discrepancy cannot be mapped down to MONITOR


def test_scenario_e_stays_uncertain_and_never_asserts_a_physical_ground_truth():
    e = model.run_policy_by_id("E")
    assert e["unknowns"] == ["smoke"] and e["smoke_state_true"] == "unknown" and e["smoke_state_used"] == "unknown"
    assert e["unknown_preserved"] and model.unknown_preserved(e)
    assert e["response"] in (model.INSPECT, model.URGENT)
    assert "R4_unknown_critical_evidence" in e["fired_rule_ids"]
    assert sc.get_scenario("E")["hindsight"] is None
    # with fewer than two independent concerns the policy asks to verify, it does not escalate on smoke alone
    s = make_scenario(t07=25.0, t03=25.0, smoke="unknown", load=1.0, trend=("status", "flat"), report=False)
    assert model.run_policy(s)["response"] == model.INSPECT


def test_unknown_is_never_silently_coerced_to_zero_and_the_coercion_is_loud():
    e = model.run_policy_by_id("E", {"unknown_handling": model.UNKNOWN_AS_ZERO})
    assert e["smoke_state_true"] == "unknown" and e["smoke_state_used"] == "fresh_zero"
    assert not e["unknown_preserved"] and not model.unknown_preserved(e)
    assert any("converted to 0" in w for w in e["warnings"])
    assert "R4_unknown_critical_evidence" not in e["fired_rule_ids"]


def test_fresh_zero_and_fresh_detection_keep_distinct_meanings():
    zero = make_scenario(t07=25.0, t03=25.0, smoke="0", load=1.0, trend=("status", "stable"), report=False)
    one = make_scenario(t07=25.0, t03=25.0, smoke="1", load=1.0, trend=("status", "stable"), report=False)
    unk = make_scenario(t07=25.0, t03=25.0, smoke="unknown", load=1.0, trend=("status", "stable"), report=False)
    assert [model.run_policy(s)["response"] for s in (zero, one, unk)] == [model.MONITOR, model.URGENT, model.INSPECT]


def test_every_policy_output_carries_an_inspectable_trace():
    for sid in sc.SCENARIO_IDS:
        r = model.run_policy_by_id(sid)
        assert [x["id"][:2] for x in r["rules"]] == ["R1", "R2", "R3", "R4", "R5", "R6"]
        assert all(x["reason"] for x in r["rules"])
        for x in r["rules"]:
            if x["fired"]:
                assert x["evidence_used"], (sid, x["id"])
        trace = model.decision_trace(r)
        assert [t["n"] for t in trace] == list(range(1, 8)) and trace[-1]["rule"] == "FINAL" and trace[-1]["level"] == r["response"]
        # running response is monotone non-decreasing in severity and ends at the final response
        ranks = [model.RESPONSE_RANK.get(t["running_response"], -1) for t in trace]
        assert ranks == sorted(ranks) and trace[-1]["running_response"] == r["response"]


def test_policy_is_deterministic_for_identical_inputs():
    for sid in sc.SCENARIO_IDS:
        for settings in ({}, {"threshold_c": 36.5}, {"use_trend": False}, {"unknown_handling": model.UNKNOWN_AS_ZERO}):
            first = json.dumps(model.run_policy_by_id(sid, settings), sort_keys=True, default=str)
            second = json.dumps(model.run_policy_by_id(sid, settings), sort_keys=True, default=str)
            assert first == second


@pytest.mark.parametrize("bad", [{"threshold_c": 23.9}, {"threshold_c": 42.5}, {"threshold_c": float("nan")}, {"unknown_handling": "guess"},
                                 {"single_discrepant_response": "MONITOR"}, {"threshold_c": "30"}])
def test_policy_settings_are_bounded(bad):
    with pytest.raises((ValueError, TypeError)):
        model.validate_settings(bad)


def test_named_policy_constants_are_pinned():
    assert (sc.LARGE_DELTA_C, sc.RISING_RATE_C_PER_MIN, sc.LOAD_NORMAL_RANGE_KW) == (5.0, 0.5, (0.8, 1.5))
    assert (sc.DEFAULT_THRESHOLD_C, sc.THRESHOLD_MIN_C, sc.THRESHOLD_MAX_C, sc.THRESHOLD_STEP_C) == (30.0, 24.0, 42.0, 0.5)
    assert model.POLICY_VERSION == "starter_policy_v1"


def test_boundaries_of_the_illustrative_constants():
    base = dict(t03=24.0, smoke="0", load=1.0, trend=("status", "flat"), report=False)
    fired = lambda s, k: model.run_policy(s)["conditions"][k]["fired"]  # noqa: E731
    assert fired(make_scenario(t07=29.0, **base), "large_sensor_difference")            # |29-24| = 5.0 -> inclusive
    assert not fired(make_scenario(t07=28.9, **base), "large_sensor_difference")        # 4.9
    flat = dict(t07=25.0, t03=25.0, smoke="0", trend=("status", "flat"), report=False)
    assert not fired(make_scenario(load=1.5, **flat), "abnormal_load") and fired(make_scenario(load=1.6, **flat), "abnormal_load")
    assert not fired(make_scenario(load=0.8, **flat), "abnormal_load") and fired(make_scenario(load=0.7, **flat), "abnormal_load")
    rate = dict(t07=25.0, t03=25.0, smoke="0", load=1.0, report=False)
    assert fired(make_scenario(trend=("rate", 0.5), **rate), "concerning_trend")        # inclusive
    assert not fired(make_scenario(trend=("rate", 0.4), **rate), "concerning_trend")


def test_threshold_setting_moves_the_policy_and_the_legacy_output_together():
    # T07 = 32.4 (Scenario A): raising tau above it removes the threshold condition and the legacy alert, but the sensor difference remains
    r = model.run_policy_by_id("A", {"threshold_c": 33.0})
    assert r["legacy"]["alert"] == 0 and not r["conditions"]["threshold_crossed"]["fired"]
    assert r["response"] == model.INSPECT and r["conditions"]["large_sensor_difference"]["fired"]
    # with corroboration off as well, nothing remains -> MONITOR (the layered policy genuinely reflects its settings)
    r2 = model.run_policy_by_id("A", {"threshold_c": 33.0, "use_corroboration": False})
    assert r2["response"] == model.MONITOR


def test_single_discrepant_mapping_changes_only_lone_discrepancies():
    assert model.run_policy_by_id("A", {"use_corroboration": False})["response"] == model.INSPECT
    assert model.run_policy_by_id("A", {"use_corroboration": False, "single_discrepant_response": model.URGENT})["response"] == model.URGENT
    assert model.run_policy_by_id("A", {"single_discrepant_response": model.URGENT})["response"] == model.INSPECT   # two conditions: not "single"


def _scenario_grid():
    smokes = ("0", "1", "unknown")
    trends = (("status", "flat"), ("rate", 0.4), ("rate", 0.5), ("status", "rising"), ("status", "rapidly_rising"))
    for t07, delta, smoke, load, trend, report in itertools.product((24.0, 29.5, 30.0, 34.0), (0.0, 4.9, 5.0, 7.3), smokes, (0.7, 0.8, 1.5, 1.6), trends, (False, True)):
        yield t07, round(t07 - delta, 1), smoke, load, trend, report


def test_policy_matches_the_independent_oracle_across_a_sweep():
    checked = 0
    for use_trend, use_corr, unknown, single in itertools.product((True, False), (True, False), (model.UNKNOWN_PRESERVE, model.UNKNOWN_AS_ZERO),
                                                                  (model.INSPECT, model.URGENT)):
        settings = {"use_trend": use_trend, "use_corroboration": use_corr, "unknown_handling": unknown, "single_discrepant_response": single}
        for t07, t03, smoke, load, trend, report in _scenario_grid():
            s = make_scenario(t07=t07, t03=t03, smoke=smoke, load=load, trend=trend, report=report)
            got = model.run_policy(s, settings)["response"]
            tr = ("rate", Fraction(str(trend[1]))) if trend[0] == "rate" else trend
            want = ref.LEVEL_NAMES[ref.policy_level(t07=str(t07), t03=str(t03), tau="30.0", smoke=smoke, load=str(load), trend=tr, report=report,
                                                    use_trend=use_trend, use_corr=use_corr, unknown="zero" if unknown == model.UNKNOWN_AS_ZERO else "preserve",
                                                    single=single)]
            assert got == want, (settings, t07, t03, smoke, load, trend, report, got, want)
            checked += 1
    assert checked == 16 * 4 * 4 * 3 * 4 * 5 * 2


# --- evidence ---------------------------------------------------------------------------------------------------------------------------------------------

def test_evidence_items_are_derived_from_canonical_data():
    items = {i["id"]: i for i in ev.build_evidence("A")}
    assert set(items) == {"A-T07", "A-T03", "A-smoke", "A-load", "A-trend", "A-report", "A-delta", "A-rule", "A-hyp", "A-action", "A-log"}
    assert items["A-T07"]["value_or_summary"] == "32.4 °C" and items["A-T07"]["numeric"] == 32.4
    assert items["A-delta"]["value_or_summary"] == "ΔT = 32.4 - 25.1 = 7.3 °C"
    assert items["A-smoke"]["status"] == "fresh" and items["A-smoke"]["display_state"] == "fresh_zero"
    assert {i["role"] for i in items.values()} == set(ev.ROLES) - set()                         # every role is exercised by Scenario A
    assert all(i["role"] in ev.ROLES and i["source"] in ev.SOURCE_KINDS for i in ev.build_evidence("B"))


def test_unknown_smoke_item_is_unknown_not_fresh_and_not_zero():
    smoke = next(i for i in ev.build_evidence("E") if i["id"] == "E-smoke")
    assert smoke["status"] == "unknown" and smoke["display_state"] == "unknown" and "unknown" in smoke["value_or_summary"]
    assert "0" not in smoke["value_or_summary"].replace("unknown (last update stale)", "")


def test_later_records_are_hidden_until_hindsight_is_requested():
    assert "A-log" not in [i["id"] for i in ev.visible_evidence("A")]
    assert "A-log" in [i["id"] for i in ev.visible_evidence("A", hindsight=True)]
    log = next(i for i in ev.build_evidence("A") if i["id"] == "A-log")
    assert log["available_at_decision"] is False and log["role"] == "later_ground_truth" and log["t"] is None
    assert all(i["available_at_decision"] for i in ev.visible_evidence("A"))
    assert "bracket" not in json.dumps(ev.visible_evidence("A"))                                   # no leak of the hindsight finding


def test_evidence_filters_really_filter():
    items = ev.build_evidence("B")
    assert {i["source"] for i in ev.filter_evidence(items, sources={"sensor"})} == {"sensor"}
    assert all(i["status"] == "derived" for i in ev.filter_evidence(items, statuses={"derived"}))
    early = ev.filter_evidence(items, window=(-4, -1))
    assert [i["id"] for i in early] == ["B-T07@-4", "B-T07@-2"]
    assert ev.filter_evidence(items, window=(1, 2)) == []
    assert "B-log" not in [i["id"] for i in ev.filter_evidence(items, window=(-6, 2))]          # later record has no position in a window
    assert len(ev.filter_evidence(items)) == len(items)


def test_ledger_row_has_the_blueprint_schema():
    row = ev.ledger_row(next(i for i in ev.build_evidence("A") if i["id"] == "A-T07"))
    assert set(row) == {"id", "source", "timestamp", "value_or_summary", "status", "known_limit", "role"}


# --- architecture -----------------------------------------------------------------------------------------------------------------------------------------

def _failing(state):
    return {c["id"] for c in arch.validate_pipeline(state) if not c["passed"]}


def test_starter_pipeline_passes_every_check():
    s = arch.new_state(ref.STARTER_PIPELINE)
    assert arch.pipeline_is_valid(s) and _failing(s) == set()
    assert ref.STARTER_PIPELINE == arch.STARTER_PIPELINE


@pytest.mark.parametrize("drop,expected", [("data_quality", {"keeps_timestamp", "preserves_unknown"}), ("signal_checks", {"has_signal_checks", "has_evidence_layer"}),
                                          ("evidence_ledger", {"has_evidence_layer", "has_response_layer"}), ("response_policy", {"has_response_layer", "has_action"}),
                                          ("outcome_feedback", {"records_outcome"}), ("action_monitoring", {"has_action", "records_outcome"})])
def test_removing_a_responsibility_fails_the_matching_checks(drop, expected):
    s = arch.new_state([c for c in ref.STARTER_PIPELINE if c != drop])
    assert expected <= _failing(s), (_failing(s))


def test_each_fault_changes_the_graph_the_checks_and_the_trace():
    base = arch.new_state(ref.STARTER_PIPELINE)
    g0 = arch.build_graph(base)
    # 1. discard timestamps
    f1 = arch.inject_fault(base, "discard_timestamps")
    assert "keeps_timestamp" in _failing(f1) and "preserves_unknown" not in _failing(f1)
    assert next(n for n in arch.build_graph(f1)["nodes"] if n["id"] == "data_quality")["attrs"]["timestamps_kept"] is False
    t0, t1 = arch.trace_value(base, "B"), arch.trace_value(f1, "B")
    assert t0["rate_available"] and not t1["rate_available"]
    assert "0.6 °C/min" in next(s for s in t0["steps"] if s["component"] == "signal_checks")["text"]
    assert "CANNOT be computed" in next(s for s in t1["steps"] if s["component"] == "signal_checks")["text"]
    # 2. unknown -> zero
    f2 = arch.inject_fault(base, "unknown_to_zero")
    assert "preserves_unknown" in _failing(f2) and "keeps_timestamp" not in _failing(f2)
    assert arch.trace_value(base, "E")["unknown_preserved"] and not arch.trace_value(f2, "E")["unknown_preserved"]
    assert "converted to 0" in next(s for s in arch.trace_value(f2, "E")["steps"] if s["component"] == "data_quality")["text"]
    # 3. detector acts directly
    f3 = arch.inject_fault(base, "detector_direct_action")
    assert "has_response_layer" in _failing(f3)
    g3 = arch.build_graph(f3)
    assert [e for e in g3["edges"] if e["kind"] == "bypass"] == [{"src": "signal_checks", "dst": "action_monitoring", "kind": "bypass"}]
    assert len(g3["edges"]) == len(g0["edges"]) + 1
    assert arch.trace_value(base, "A")["final_response"] == model.INSPECT
    assert arch.trace_value(f3, "A")["final_response"] == model.URGENT              # one reading, no corroboration, severe action
    assert next(s for s in arch.trace_value(f3, "A")["steps"] if s["component"] == "response_policy")["status"] == "bypassed"


def test_repairs_only_work_when_they_restore_the_safeguard():
    # the single effective repair per fault is stated here independently of arch.REPAIRS
    effective_repair = {"discard_timestamps": "restore_timestamps", "unknown_to_zero": "preserve_unknown", "detector_direct_action": "route_through_policy"}
    base = arch.new_state(ref.STARTER_PIPELINE)
    assert set(arch.REPAIRS) == set(effective_repair) == set(arch.FAULTS)
    for fault, repairs in arch.REPAIRS.items():
        broken = arch.inject_fault(base, fault)
        assert len(repairs) == 3
        for rid, _label, _flag in repairs:
            new, ok = arch.apply_repair(broken, fault, rid)
            assert ok == (rid == effective_repair[fault]), (fault, rid)
            assert arch.pipeline_is_valid(new) == (rid == effective_repair[fault])
            if rid != effective_repair[fault]:
                assert new["faults"] == broken["faults"] == [fault]        # a wrong repair leaves the fault exactly as it was
    with pytest.raises(KeyError):
        arch.apply_repair(base, "unknown_to_zero", "nonsense")
    with pytest.raises(KeyError):
        arch.inject_fault(base, "nonsense")


def test_ordering_duplicates_stage_counts_and_planned_components():
    order = list(ref.STARTER_PIPELINE)
    order[3], order[4] = order[4], order[3]                                               # response policy before the evidence layer
    assert {"order_valid", "has_response_layer"} <= _failing(arch.new_state(order))
    assert "no_duplicates" in _failing(arch.new_state(ref.STARTER_PIPELINE + ["signal_checks"]))
    assert "stage_count" in _failing(arch.new_state(ref.STARTER_PIPELINE[:4]))
    assert "stage_count" in _failing(arch.new_state(ref.STARTER_PIPELINE + ["language_extractor"]))
    assert "known_components" in _failing(arch.new_state(["sources", "made_up"]))
    assert "starts_with_sources" in _failing(arch.new_state(ref.STARTER_PIPELINE[1:]))
    # a planned component placed in a valid slot does not satisfy any responsibility on its own
    swap = [c if c != "signal_checks" else "pattern_detector" for c in ref.STARTER_PIPELINE]
    assert "has_signal_checks" in _failing(arch.new_state(swap))
    assert arch.CATALOG["pattern_detector"]["readiness"] == arch.PLANNED and arch.CATALOG["signal_checks"]["readiness"] == arch.RUNS


def test_graph_is_generated_from_the_learners_selections():
    s = arch.new_state(["sources", "data_quality", "signal_checks", "evidence_ledger", "response_policy", "action_monitoring", "outcome_feedback"])
    g = arch.build_graph(s)
    assert [n["id"] for n in g["nodes"]] == s["stages"]
    assert [(e["src"], e["dst"]) for e in g["edges"] if e["kind"] == "flow"] == list(zip(s["stages"], s["stages"][1:]))
    assert [(e["src"], e["dst"]) for e in g["edges"] if e["kind"] == "feedback"] == [("outcome_feedback", "response_policy")]
    shorter = arch.build_graph(arch.new_state(["sources", "data_quality"]))
    assert len(shorter["nodes"]) == 2 and len(shorter["edges"]) == 1
    # stored form keeps stable component ids and drops faults
    stored = arch.to_artifact(arch.inject_fault(s, "unknown_to_zero"))
    assert [n["id"] for n in stored["nodes"]] == s["stages"] and arch.state_from_artifact(stored)["faults"] == []


# --- figures use the engine's numbers --------------------------------------------------------------------------------------------------------------------

def test_timeline_figure_plots_the_canonical_values_and_marks_unknown_explicitly():
    fig = figs.timeline_figure("B")
    t07 = next(t for t in fig.data if t.name == "T07 (°C)")
    assert list(t07.x) == [-4, -2, 0] and list(t07.y) == [26.0, 27.2, 28.4]
    assert fig.layout.yaxis.title.text == "Temperature (°C)" and "time" in fig.layout.xaxis2.title.text
    assert any(a.text and "τ = 30.0" in a.text for a in fig.layout.annotations)
    e = figs.timeline_figure("E")
    smoke = next(t for t in e.data if t.name == "Smoke detector")
    assert smoke.text[0] == "unknown (stale)" and smoke.marker.symbol == "x" and list(smoke.y) == ["Smoke detector"]
    a = figs.timeline_figure("A")
    assert next(t for t in a.data if t.name == "Smoke detector").text[0] == "0 (fresh)"       # fresh zero is visibly different from unknown
    assert next(t for t in a.data if t.name == "Smoke detector").marker.symbol != smoke.marker.symbol


def test_timeline_signal_selection_and_time_window_change_the_plotted_data():
    full = figs.timeline_data("B")
    only = figs.timeline_data("B", signals=["T07"])
    assert full["temps"]["T03"] and not only["temps"]["T03"] and not only["lanes"]
    win = figs.timeline_data("B", window=(-4, -1))
    assert [p[0] for p in win["temps"]["T07"]] == [-4, -2] and win["temps"]["T03"] == [] and win["lanes"] == []
    assert not any(l["lane"] == "later_record" for l in figs.timeline_data("A")["lanes"])
    assert any(l["lane"] == "later_record" for l in figs.timeline_data("A", hindsight=True)["lanes"])
    assert not any(l["lane"] == "later_record" for l in figs.timeline_data("E", hindsight=True)["lanes"])    # E has no later record to leak
    focused = figs.timeline_figure("A", focus="T07")
    assert next(t for t in focused.data if t.name == "T07 (°C)").line.width > next(t for t in focused.data if t.name == "T03 (°C)").line.width


def test_threshold_figure_line_and_points_follow_the_configured_threshold():
    for tau in (24.0, 30.0, 33.5, 41.0, 42.0):
        fig = figs.threshold_figure(tau, "A")
        line = next(s for s in fig.layout.shapes if s.type == "line")
        assert line.y0 == line.y1 == tau
        pts = figs.threshold_points(tau)
        assert [p["alert"] for p in pts] == [model.threshold_alert(sc.get_scenario(p["scenario_id"])["t07"], tau) for p in pts]
        trace = fig.data[0]
        assert list(trace.y) == [sc.get_scenario(p["scenario_id"])["t07"] for p in pts] and len(trace.y) >= 4
        assert [("ALERT" in t) for t in trace.text] == [bool(p["alert"]) for p in pts]
    assert fig.layout.yaxis.title.text == "T07 temperature (°C)"
    assert [p["alert"] for p in figs.threshold_points(41.0)][3] == 1                    # D: T07 == tau -> alert (inclusive)


def test_architecture_figure_nodes_and_edges_equal_the_learners_graph():
    s = arch.inject_fault(arch.new_state(ref.STARTER_PIPELINE), "detector_direct_action")
    d = figs.architecture_data(s)
    assert [n["id"] for n in d["nodes"]] == ref.STARTER_PIPELINE and len(d["edges"]) == 6 + 1 + 1
    fig = figs.architecture_figure(s)
    assert list(fig.data[0].customdata) == ref.STARTER_PIPELINE
    labels = " ".join(a.text or "" for a in fig.layout.annotations)
    assert "DIRECT severe action" in labels and "feedback" in labels
    assert any("FAULT" in t for t in fig.data[0].text)
    clean = figs.architecture_figure(arch.new_state(ref.STARTER_PIPELINE))
    assert not any("FAULT" in t for t in clean.data[0].text)
    assert figs.architecture_positions(7) == [(0, 0), (1, 0), (2, 0), (3, 0), (0, -1), (1, -1), (2, -1)]            # stable layout


def test_decision_ladder_equals_the_policy_engines_rules():
    r = model.run_policy_by_id("B")
    for upto in range(0, 8):
        rows = figs.ladder_data(r, upto)
        assert rows == model.decision_trace(r)[:upto]
    fig = figs.decision_ladder_figure(r, 7)
    rules = [x for x in model.decision_trace(r) if x["rule"] != "FINAL"]
    assert list(fig.data[0].y) == [x["rule"] for x in rules]
    assert [("FIRED" in t) for t in fig.data[0].text] == [x["fired"] for x in rules]
    assert any(model.URGENT in (a.text or "") for a in fig.layout.annotations)
    assert not figs.decision_ladder_figure(r, 3).layout.annotations                       # no final verdict before the last step


def test_comparison_tables_equal_the_engines():
    for row in figs.policy_matrix_rows():
        r = model.run_policy_by_id(row["scenario"])
        assert row["layered response"] == r["response"] and row["legacy output"] == r["legacy"]["output"]
        assert row["rules fired"] == ", ".join(x.split("_")[0] for x in r["fired_rule_ids"])
    rows = figs.scenario_comparison_rows(hindsight=False)
    assert all("hindsight label (later)" not in r for r in rows)                           # no hindsight before it is requested
    assert all("hindsight label (later)" in r for r in figs.scenario_comparison_rows(hindsight=True))
    assert [r["scenario"] for r in rows] == ["A", "B", "C", "D"]                           # E is never shown before the capstone
    assert [r["is_threshold_alert"] for r in rows] == [True, False, False, True]
    assert [r["needs_investigation"] for r in rows] == [True, True, False, True]
    assert [r["scenario"] for r in figs.scenario_comparison_rows(threshold_c=36.0) if r["is_threshold_alert"]] == ["D"]
    for p in figs.mechanism_map_data():
        assert (p["status"] == "worked") == (p["id"] == "threshold")                         # only the threshold rule is "worked in Arc 0"
        assert math.isclose(p["x"] ** 2 + p["y"] ** 2, 1.0, abs_tol=1e-3)
