"""Arc 7 Spike Signal Labbook tests: schema, trust model (derived values are recomputed, forged flags are ignored), sanitising, size and structure limits on import, export/import round trip,
direct tests of the Streamlit-side state module, and headless persistence through the generic course-artifact API.

Headless tests use an in-memory stand-in for browser storage: they prove the lifecycle logic (hydrate once, save only on change, resume, corrupt-store tolerance) - NOT real browser
local-storage durability."""

from __future__ import annotations

import copy
import json
import types

import pytest

from components.cognitive_computing import cc7_gates as G
from components.cognitive_computing import cc7_journal as J
from components.cognitive_computing import cc7_scenarios as S
from components.cognitive_computing import test_arc7_support as kit

FULL = kit.build_complete_journal()
KEY = f"artifact_v1_{J.COURSE_ID}_{J.ARTIFACT_KEY}"
OTHER_KEYS = ("aster_cognitive_system", "cc1_feedforward_model_card", "cc2_associative_memory_journal", "cc3_temporal_context_notebook", "cc4_cascade_growth_journal", "cc5_error_trail_labbook",
              "cc6_sequence_memory_labbook", "cc8_time_window_labbook")


@pytest.fixture(autouse=True)
def _fresh_backend():
    kit.SHARED_BACKEND.reset()
    kit.register()
    yield


# --- shape and identity -----------------------------------------------------------------------------------------------------------------------------------
def test_default_journal_shape_and_separate_artifact_key():
    jr = J.default_journal()
    assert (jr["artifact_kind"], jr["schema_version"], jr["course_id"], jr["arc"]) == ("cc7_spike_signal_labbook", 1, "cognitive_computing", "CC7")
    assert J.ARTIFACT_KEY == "cc7_spike_signal_labbook" and J.ARTIFACT_KEY not in OTHER_KEYS
    assert jr["current_stage"] == J.STAGE_IN_PROGRESS and not any(jr["completion_evidence"].values()) and len(jr["completion_evidence"]) == 9 and jr["scenario"]["heldout_used_for"] == "evaluation only"


def test_complete_journal_reaches_the_final_stage_with_every_check_and_the_derived_record():
    assert all(J.arc_checks(FULL).values()) and FULL["current_stage"] == J.STAGE_FINAL and len(J.arc_checks(FULL)) == 9
    wt = FULL["worked_trace"]
    assert wt["spike_steps"] == [9] and wt["v"][:3] == [0.1, 0.19, 0.271] and wt["v"][8] == pytest.approx(0.6126, abs=5e-5) and len(wt["v"]) == 9
    es = FULL["event_summary"]
    assert es["spike_steps"] == [9, 18, 27, 36] and es["window_9_27"] == {"count": 3, "duration": 19} and es["equality_fires_at"] == 1
    assert FULL["refractory_summary"]["spikes_in_60_steps"] == {"0": 6, "1": 6, "2": 5, "4": 4}
    assert FULL["code_summary"] == {"latency_i09": 10, "isi": [13, 13, 13, 13, 13], "no_spike_latency": None}
    tr = FULL["tuning_record"]
    assert tr["sweep"] == {"lo": 0.0, "hi": 0.8, "n": 9} and tr["peak"] == 0.4 and tr["peak_rate"] == 0.14 and [r["count"] for r in tr["rows"]] == [0, 0, 9, 12, 14, 12, 9, 0, 0]
    dr = FULL["decoder_record"]
    assert dr["isi_threshold"] == 13 and dr["calibration_interval"] == [7, 20] and dr["heldout"]["correct"] == 8 and dr["calibrated_on"] == "calibration cases only" and dr["case"] == 3
    assert FULL["stress_record"]["fail_scale"] == 0.7 and [r["correct"] for r in FULL["stress_record"]["rows"]] == [8, 8, 8, 1, 0]
    assert sorted(FULL["limitations"][0]["caveats"]) == ["model", "small", "synth"] and FULL["limitations"][0]["claim"] == G.claim_options(FULL)["good"]
    assert FULL["predictions"] == [{"gate": "m8_hypothesis", "value": kit.sheet("m8_hypothesis")["code"]}]


def test_the_journal_stores_inputs_and_recomputes_everything_else():
    rec = FULL["gate_evidence"]
    assert set(rec) == set(G.GATES) and all(set(v) == {"answers"} for v in rec.values())
    for gid, v in rec.items():
        assert set(v["answers"]) <= {f.id for f in G.gate_fields(G.GATES[gid], FULL)}, gid


def test_forged_flags_stage_and_derived_values_are_ignored_on_import():
    forged = J.default_journal()
    forged.update({"current_stage": J.STAGE_FINAL, "completion_evidence": {k: True for k in forged["completion_evidence"]}, "decoder_record": {"heldout": {"correct": 8}}, "tuning_record": {"peak": 0.9}})
    jr, warnings = J.normalize(forged)
    assert jr["current_stage"] == J.STAGE_IN_PROGRESS and not any(jr["completion_evidence"].values()) and jr["decoder_record"] is None and jr["tuning_record"] is None and warnings == []
    tamper = copy.deepcopy(FULL)
    tamper["decoder_record"]["heldout"]["correct"] = 3
    tamper["tuning_record"]["peak"] = 0.9
    tamper["stress_record"]["fail_scale"] = 0.1
    tamper["event_summary"]["spike_steps"] = [1, 2, 3]
    tamper["refractory_summary"]["spikes_in_60_steps"]["4"] = 99
    back, _ = J.normalize(tamper)
    assert back == FULL


def test_wrong_stored_answers_do_not_validate_a_gate():
    bad = copy.deepcopy(FULL)
    bad["gate_evidence"]["m3_count"]["answers"]["rate"] = 0.5
    jr, _ = J.normalize(bad)
    assert not J.gate_passed(jr, "m3_count") and not J.arc_checks(jr)["Spike events"] and jr["current_stage"] == J.STAGE_IN_PROGRESS


def test_record_gate_only_stores_on_a_pass_and_always_returns_the_result():
    jr = J.default_journal()
    new, res = J.record_gate(jr, "m3_count", {"n": 1.0})
    assert not res["passed"] and new is jr and "m3_count" not in jr["gate_evidence"]
    ok, res = J.record_gate(jr, "m3_count", kit.sheet("m3_count"))
    assert res["passed"] and "m3_count" in ok["gate_evidence"] and "m3_count" not in jr["gate_evidence"]


def test_commit_needs_all_eight_evidence_checks_first():
    new, res = J.record_gate(J.default_journal(), "m8_commit", kit.sheet("m8_commit"))
    assert not res["passed"] and "m8_commit" not in new["gate_evidence"] and any("Complete every earlier" in m for m in res["messages"])
    partial = kit.build_complete_journal()
    del partial["gate_evidence"]["m6_claim"]
    partial, _ = J.normalize(partial)
    assert not J.core_checks(partial)["Timing codes"] and partial["current_stage"] == J.STAGE_IN_PROGRESS and not J.gate_passed(partial, "m8_commit")


def test_changing_the_sweep_invalidates_the_evidence_that_depended_on_it():
    other = copy.deepcopy(FULL)
    other["gate_evidence"]["m7_sweep"]["answers"].update({"lo": 0.45, "hi": 0.8, "n": 6.0})
    other, _ = J.normalize(other)
    assert J.gate_passed(other, "m7_sweep") and not J.gate_passed(other, "m7_measure") and not J.gate_passed(other, "m7_peak") and not J.gate_passed(other, "m7_extrapolate")
    assert J.gate_passed(other, "m7_report")                                                                        # the claim is chosen by id; its text is recomputed from the new sweep
    assert "0.45-0.8" in G.report_claim(other)["good"] and "0-0.8" in G.report_claim(FULL)["good"] and other["current_stage"] == J.STAGE_IN_PROGRESS
    assert J.gate_passed(other, "m7_gain") and J.gate_passed(other, "m5_tuning") and J.gate_passed(other, "m8_stress")          # unrelated evidence is kept
    assert other["tuning_record"] is None
    back = copy.deepcopy(other)
    back["gate_evidence"]["m7_sweep"]["answers"].update({"lo": 0.0, "hi": 0.8, "n": 9.0})
    back, _ = J.normalize(back)
    assert back == FULL


def test_changing_the_calibrated_threshold_invalidates_the_held_out_evidence_and_recomputes_the_claim():
    other = copy.deepcopy(FULL)
    other["gate_evidence"]["m8_calibrate"]["answers"]["isi_thr"] = 7.0
    other, _ = J.normalize(other)
    assert J.gate_passed(other, "m8_calibrate") and not J.gate_passed(other, "m8_heldout") and other["current_stage"] == J.STAGE_IN_PROGRESS and not J.core_checks(other)["Pulse forensics evidence"]
    assert J.gate_passed(other, "m8_feature") and J.gate_passed(other, "m8_hypothesis")
    # the threshold that fails on held-out changes the key, never the stored learner answers; the claim text is recomputed from the new score
    assert G.held_eval(other)["correct"] == 7 and G.forensics_cfg(other)["isi_thr"] == 7 and "7 of 8" in other["limitations"][0]["claim"] and "8 of 8" in FULL["limitations"][0]["claim"]


def test_invalid_stored_settings_fall_back_to_the_defaults_without_crashing():
    bad = copy.deepcopy(FULL)
    bad["gate_evidence"]["m7_sweep"]["answers"].update({"lo": 0.7, "hi": 0.71, "n": "many"})
    bad["gate_evidence"]["m8_calibrate"]["answers"]["isi_thr"] = 999.0
    bad["gate_evidence"]["m8_raster"]["answers"]["case"] = "zz"
    jr, _ = J.normalize(bad)
    assert G.sweep_cfg(jr) == {"lo": 0.0, "hi": 0.8, "n": 9} and G.forensics_cfg(jr) == {"case": 3, "isi_thr": 13}
    assert not J.gate_passed(jr, "m7_sweep") and not J.gate_passed(jr, "m8_calibrate") and not J.gate_passed(jr, "m8_raster")


# --- import -----------------------------------------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("raw,needle", [
    (b"{not json", "Expecting"), (b"[1, 2]", "JSON object"), (b"\xff\xfe\x00", ""), (b"", "Expecting"),
    (json.dumps({**FULL, "artifact_kind": "cc6_sequence_memory_labbook"}).encode(), "wrong artifact kind"), (json.dumps({**FULL, "course_id": "machine_learning"}).encode(), "different course"),
    (json.dumps({**FULL, "arc": "CC6"}).encode(), "different arc"), (json.dumps({**FULL, "schema_version": 2}).encode(), "schema version"), (json.dumps({**FULL, "schema_version": None}).encode(), "schema version")])
def test_import_rejects_bad_files(raw, needle):
    res = J.parse_import(raw)
    assert not res["ok"] and res["artifact"] is None and res["preview"] is None and needle in res["errors"][0]


def test_import_rejects_oversize_infinity_nan_and_absurd_nesting():
    assert "too large" in J.parse_import(b" " * 100_001)["errors"][0]
    for tok in (b"NaN", b"Infinity", b"-Infinity"):
        assert not J.parse_import(b'{"artifact_kind": "cc7_spike_signal_labbook", "x": ' + tok + b"}")["ok"]
    assert "non-finite" in J.parse_import(b'{"artifact_kind": "cc7_spike_signal_labbook", "x": 1e999}')["errors"][0]
    assert not J.parse_import(b"[" * 5000 + b"]" * 5000)["ok"]


def test_import_sanitises_evidence_and_unknown_fields():
    messy = copy.deepcopy(FULL)
    messy["surprise"] = {"x": 1}
    messy["gate_evidence"]["m3_count"]["answers"]["extra"] = 5.0
    messy["gate_evidence"]["m3_count"]["answers"]["rate"] = {"nested": 1}
    messy["gate_evidence"]["m1_event_signal"]["answers"]["kinds"]["v"] = "real" * 200
    messy["gate_evidence"]["bogus_gate"] = {"answers": {"a": 1}}
    res = J.parse_import(json.dumps(messy).encode())
    assert res["ok"] and any("unknown field" in w for w in res["warnings"])
    jr = res["artifact"]
    assert "surprise" not in jr and "bogus_gate" not in jr["gate_evidence"] and "extra" not in jr["gate_evidence"]["m3_count"]["answers"]
    assert len(jr["gate_evidence"]["m1_event_signal"]["answers"]["kinds"]["v"]) <= 200 and not J.gate_passed(jr, "m1_event_signal") and not J.gate_passed(jr, "m3_count")


def test_export_import_round_trip_is_stable_and_previews_recomputed_checks():
    res = J.parse_import(J.export_json(FULL).encode())
    assert res["ok"] and res["artifact"] == FULL and res["warnings"] == []
    assert res["preview"] == {"gates_validated": 63, "gates_total": 63, "checks_passed": 9, "checks_total": 9, "stage": J.STAGE_FINAL}
    half = kit.build_complete_journal("m5_count")
    p = J.parse_import(J.export_json(half).encode())["preview"]
    assert p["gates_validated"] == list(G.GATES).index("m5_count") and p["stage"] == J.STAGE_IN_PROGRESS and p["checks_passed"] == 4
    assert J.export_json(FULL) == J.export_json(J.normalize(json.loads(J.export_json(FULL)))[0])


def test_no_stored_evidence_contains_an_answer_key_or_forbidden_language():
    text = json.dumps(FULL)
    assert not any(f'"{w}"' in text for w in ("answer_key", "expected", "key"))
    low = text.lower()
    assert "real neurons read" not in low and "energy saving" not in low and "surrogate" not in json.dumps(FULL["limitations"])


def test_rows_answers_survive_normalisation_and_revalidate():
    jr, _ = J.normalize(json.loads(J.export_json(FULL)))
    assert J.gate_answers(jr, "m1_event_signal")["kinds"] == {"v": "real", "s": "event", "i": "real", "n": "count"} and J.gate_passed(jr, "m4_indep") and J.gate_passed(jr, "m7_extrapolate")


def test_the_forensics_case_is_stored_as_a_learner_choice_and_its_count_is_rechecked():
    jr = copy.deepcopy(FULL)
    jr["gate_evidence"]["m8_raster"]["answers"]["count"] = 99.0
    back, _ = J.normalize(jr)
    assert not J.gate_passed(back, "m8_raster") and not J.core_checks(back)["Pulse forensics evidence"]
    jr2 = copy.deepcopy(FULL)
    jr2["gate_evidence"]["m8_raster"]["answers"].update({"case": "7", "count": float(len(kit._case_spikes(*S.CASES["heldout"][6])))})
    ok, _ = J.normalize(jr2)
    assert J.gate_passed(ok, "m8_raster") and ok["decoder_record"]["case"] == 7


# --- direct tests of the Streamlit-side state module -------------------------------------------------------------------------------------------------------
@pytest.fixture
def state(monkeypatch):
    from components.cognitive_computing import cc7_state as cs
    from components.cognitive_computing import cclab_state
    from core import persistence as p
    holder = types.SimpleNamespace(durable=True, session={})
    monkeypatch.setattr(cclab_state, "st", types.SimpleNamespace(session_state=holder.session))
    monkeypatch.setattr(p, "get_session_backend", lambda: (kit.SHARED_BACKEND, holder.durable))
    holder.cs, holder.cclab = cs, cclab_state
    return holder


def _commit(cs, iid, gid):
    return cs.commit_gate(iid, gid, kit.sheet(gid, cs.get_journal()))


def test_state_hydrates_once_from_the_store_and_reports_durability(state):
    cs = state.cs
    assert cs.get_journal() == J.default_journal() and cs.is_durable() and "this browser" in cs.persistence_note()
    kit.SHARED_BACKEND.set_item(KEY, json.dumps({"schema_version": 1, "course_id": J.COURSE_ID, "artifact_key": J.ARTIFACT_KEY, "data": FULL}))
    assert cs.get_journal() == J.default_journal()
    state.cclab.st.session_state = {}
    assert cs.get_journal() == FULL
    state.durable = False
    state.cclab.st.session_state = {}
    assert not cs.is_durable() and "session only" in cs.persistence_note()


def test_commit_gate_stores_only_a_pass_counts_every_attempt_and_saves_once(state):
    cs = state.cs
    bad = cs.commit_gate("i1", "m3_count", {"n": 9.0})
    assert not bad["passed"] and cs.attempts("i1") == 1 and "m3_count" not in cs.get_journal()["gate_evidence"] and kit.SHARED_BACKEND.writes == [] and not cs.is_gate_instance_complete("i1")
    cs.register_instance("i1", "m3_count")
    assert _commit(cs, "i1", "m3_count")["passed"] and cs.attempts("i1") == 2 and cs.is_gate_instance_complete("i1") and len(kit.SHARED_BACKEND.writes) == 1
    cs.replace_journal(copy.deepcopy(cs.get_journal()))
    assert len(kit.SHARED_BACKEND.writes) == 1 and cs.attempts("other") == 0


def test_a_non_durable_session_keeps_the_journal_in_memory_without_writing(state):
    cs = state.cs
    state.durable = False
    assert _commit(cs, "i1", "m3_count")["passed"]
    assert kit.SHARED_BACKEND._data == {} and J.gate_passed(cs.get_journal(), "m3_count")


def test_instance_completion_resumes_from_stored_evidence_and_unregistered_instances_are_not_complete(state):
    cs = state.cs
    cs.replace_journal(copy.deepcopy(kit.build_complete_journal("m3_audit")))
    cs.register_instance("resumed", "m3_count")
    cs.register_instance("fresh", "m3_audit")
    assert cs.is_gate_instance_complete("resumed") and not cs.is_gate_instance_complete("fresh") and not cs.is_gate_instance_complete("never_registered")


def test_changing_the_sweep_forgets_session_passes_of_the_gates_that_depend_on_it(state):
    cs = state.cs
    cs.replace_journal(copy.deepcopy(kit.build_complete_journal("m7_sweep")))
    assert _commit(cs, "swp", "m7_sweep")["passed"]
    for iid, gid in (("meas", "m7_measure"), ("peak", "m7_peak"), ("gain", "m7_gain")):
        cs.register_instance(iid, gid)
        assert _commit(cs, iid, gid)["passed"]
    passed = cs.names._PASSED
    same = _commit(cs, "swp", "m7_sweep")                                                    # same settings as stored: nothing is forgotten
    assert same["passed"] and {"meas", "peak", "gain"} <= set(state.cclab.st.session_state[passed])
    changed = cs.commit_gate("swp", "m7_sweep", {**kit.sheet("m7_sweep"), "lo": 0.2, "hi": 0.8, "n": 7})
    assert changed["passed"] and cs.get_journal()["gate_evidence"]["m7_sweep"]["answers"]["lo"] == 0.2
    left = set(state.cclab.st.session_state[passed])
    assert "meas" not in left and "peak" not in left and "gain" in left


def test_changing_the_threshold_forgets_the_held_out_and_stress_passes(state):
    cs = state.cs
    cs.replace_journal(copy.deepcopy(kit.build_complete_journal("m8_calibrate")))
    assert _commit(cs, "cal", "m8_calibrate")["passed"]
    for iid, gid in (("held", "m8_heldout"), ("str", "m8_stress"), ("hyp", "m8_hypothesis")):
        cs.register_instance(iid, gid)
        assert _commit(cs, iid, gid)["passed"]
    assert cs.commit_gate("cal", "m8_calibrate", {**kit.sheet("m8_calibrate"), "isi_thr": 9})["passed"]
    left = set(state.cclab.st.session_state[cs.names._PASSED])
    assert "held" not in left and "str" not in left and "hyp" in left


def test_a_failed_setting_attempt_forgets_nothing(state):
    cs = state.cs
    cs.replace_journal(copy.deepcopy(kit.build_complete_journal("m7_sweep")))
    _commit(cs, "swp", "m7_sweep")
    cs.register_instance("meas", "m7_measure")
    assert _commit(cs, "meas", "m7_measure")["passed"]
    res = cs.commit_gate("swp", "m7_sweep", {**kit.sheet("m7_sweep"), "lo": 0.5, "hi": 0.6})
    assert not res["passed"] and cs.is_gate_instance_complete("meas")


def test_exploration_tracking_counts_distinct_values_per_instance_and_never_touches_the_journal(state):
    cs = state.cs
    before = json.dumps(cs.get_journal(), sort_keys=True)
    assert cs.observe("a", "slider", 1) == 1 and cs.observe("a", "slider", 1) == 1 and cs.observe("a", "slider", 2) == 2 and cs.observe("a", "other", "x") == 1 and cs.observe("b", "slider", 1) == 1
    assert cs.observed("a", "slider") == 2 and cs.observed("a", "missing") == 0 and cs.observed("zzz", "slider") == 0 and not cs.is_explored("a")
    cs.mark_done("a")
    assert cs.is_explored("a") and not cs.is_explored("b") and json.dumps(cs.get_journal(), sort_keys=True) == before and kit.SHARED_BACKEND.writes == []


def test_import_is_staged_for_preview_and_only_a_confirm_replaces_the_journal(state):
    cs = state.cs
    cs.replace_journal(copy.deepcopy(kit.build_complete_journal("m5_count")))
    stored = copy.deepcopy(cs.get_journal())
    writes = len(kit.SHARED_BACKEND.writes)
    staged = cs.stage_import(J.export_json(FULL).encode())
    assert staged["ok"] and cs.pending_import() is staged and cs.get_journal() == stored and len(kit.SHARED_BACKEND.writes) == writes
    cs.cancel_import()
    assert cs.pending_import() is None and cs.get_journal() == stored and not cs.confirm_import()
    cs.stage_import(J.export_json(FULL).encode())
    state.cclab.st.session_state[cs.names._PASSED] = {"old": "m1_threshold"}
    assert cs.confirm_import() and cs.pending_import() is None and J.arc_checks(cs.get_journal()) == J.arc_checks(FULL) and len(kit.SHARED_BACKEND.writes) == writes + 1
    assert cs.names._PASSED not in state.cclab.st.session_state and not cs.confirm_import()


def test_a_rejected_import_clears_a_previous_staging_and_never_confirms(state):
    cs = state.cs
    cs.stage_import(J.export_json(FULL).encode())
    assert cs.pending_import() is not None
    bad = cs.stage_import(b"{not json")
    assert not bad["ok"] and bad["errors"] and cs.pending_import() is None and not cs.confirm_import() and cs.get_journal() == J.default_journal()


# --- headless persistence through the generic artifact API ------------------------------------------------------------------------------------------------
_H = {"mode": "forensics", "view": "hypothesis", "instance_id": "t_h"}


def _comp(cfg, durable):
    return kit.new_component("cc7_decode_lab", cfg, durable=durable)


def _pass_h(at):
    return kit.fill_gate(at, "t_h", "m8_hypothesis", {"code": "timing"})


def _stored():
    return json.loads(kit.SHARED_BACKEND._data[KEY])["data"]


def _keys():
    return [k for k in kit.SHARED_BACKEND._data if "cc7_spike_signal_labbook" in k]


def test_gate_pass_is_saved_once_and_resumes_in_a_new_session():
    at = _comp(_H, True)
    assert at.session_state["_complete"] is False
    _pass_h(at)
    assert at.session_state["_complete"] is True and _keys() == [KEY]
    writes = len(kit.SHARED_BACKEND.writes)
    at.run()
    at.run()
    assert len(kit.SHARED_BACKEND.writes) == writes
    assert _stored()["gate_evidence"]["m8_hypothesis"]["answers"]["code"] == "timing"
    fresh = _comp(_H, True)
    assert fresh.session_state["_complete"] is True and fresh.radio(key="t_h__code").value == "timing"


def test_non_durable_backend_never_writes():
    at = _comp(_H, False)
    _pass_h(at)
    assert at.session_state["_complete"] is True and kit.SHARED_BACKEND._data == {} and kit.SHARED_BACKEND.writes == []


def test_corrupted_stored_artifact_does_not_block_or_get_overwritten():
    _pass_h(_comp(_H, True))
    kit.SHARED_BACKEND._data[KEY] = "{not valid json"
    fresh = _comp(_H, True)
    assert not fresh.exception and fresh.session_state["_complete"] is False
    assert kit.SHARED_BACKEND._data[KEY] == "{not valid json"
    _pass_h(fresh)
    assert _stored()["gate_evidence"]["m8_hypothesis"]


def test_wrong_course_or_wrong_kind_in_storage_is_ignored():
    _pass_h(_comp(_H, True))
    env = json.loads(kit.SHARED_BACKEND._data[KEY])
    env["course_id"] = "machine_learning"
    kit.SHARED_BACKEND._data[KEY] = json.dumps(env)
    assert _comp(_H, True).session_state["_complete"] is False


def test_tampered_stored_evidence_is_revalidated_on_resume():
    kit.SHARED_BACKEND.set_item(KEY, json.dumps({"schema_version": 1, "course_id": J.COURSE_ID, "artifact_key": J.ARTIFACT_KEY, "data": {**FULL, "gate_evidence": {"m3_count": {"answers": {"n": 5.0, "T": 5.0, "rate": 5.0}}}}}))
    at = kit.new_component("cc7_event_lab", {"mode": "events", "view": "count", "instance_id": "t_w"}, durable=True)
    assert not at.exception and at.session_state["_complete"] is False


def test_other_arcs_artifact_keys_are_never_touched_by_arc7():
    for other in OTHER_KEYS:
        kit.SHARED_BACKEND.set_item(f"artifact_v1_{J.COURSE_ID}_{other}", json.dumps({"schema_version": 1, "course_id": J.COURSE_ID, "artifact_key": other, "data": {"keep": other}}))
    before = dict(kit.SHARED_BACKEND._data)
    _pass_h(_comp(_H, True))
    after = dict(kit.SHARED_BACKEND._data)
    assert {k: v for k, v in after.items() if k != KEY} == before and KEY in after


def test_session_state_keys_are_namespaced_and_do_not_collide_with_earlier_arcs():
    from components.cognitive_computing import cc2_state, cc3_state, cc4_state, cc5_state, cc6_state, cc7_state
    names = ("_STORE", "_HYDRATED", "_SNAPSHOT", "_DURABLE", "_ATTEMPTS", "_INSTANCE_GATE", "_PASSED", "_OBS", "_DONE", "_PENDING")
    k7 = {getattr(cc7_state.names, n) for n in names}
    assert len(k7) == len(names) and all(v.lstrip("_").startswith("cc7_") for v in k7)
    for mod in (cc2_state, cc3_state, cc4_state):
        assert not (k7 & {getattr(mod, n) for n in names})
    for mod in (cc5_state, cc6_state):
        assert not (k7 & {getattr(mod.names, n) for n in names})


def test_gate_field_ids_never_collide_with_the_renderers_reserved_widget_keys():
    reserved = {"last", "editing", "check", "edit", "worked", "prepopulated", "xfer_export", "xfer_upload", "xfer_sig", "xfer_err", "xfer_confirm", "xfer_cancel"}
    for gid, gate in G.GATES.items():
        assert not ({f.id for f in G.gate_fields(gate, None)} & reserved), gid
