"""Arc 8 Time-Window Labbook tests: schema, trust model (derived values are recomputed, forged flags are ignored, unsafe settings and diagnostic runs are never stored), sanitising, size and
structure limits on import, export/import round trip, direct tests of the Streamlit-side state module, and headless persistence through the generic course-artifact API.

Headless tests use an in-memory stand-in for browser storage: they prove the lifecycle logic (hydrate once, save only on change, resume, corrupt-store tolerance) - NOT real browser
local-storage durability."""

from __future__ import annotations

import copy
import json
import types

import pytest

from components.cognitive_computing import cc8_gates as G
from components.cognitive_computing import cc8_journal as J
from components.cognitive_computing import cc8_scenarios as S
from components.cognitive_computing import test_arc8_support as kit

FULL = kit.build_complete_journal()
KEY = f"artifact_v1_{J.COURSE_ID}_{J.ARTIFACT_KEY}"
OTHER_KEYS = ("aster_cognitive_system", "cc1_feedforward_model_card", "cc2_associative_memory_journal", "cc3_temporal_context_notebook", "cc4_cascade_growth_journal", "cc5_error_trail_labbook",
              "cc6_sequence_memory_labbook", "cc7_spike_signal_labbook")


@pytest.fixture(autouse=True)
def _fresh_backend():
    kit.SHARED_BACKEND.reset()
    kit.register()
    yield


# --- shape and identity -----------------------------------------------------------------------------------------------------------------------------------
def test_default_journal_shape_and_separate_artifact_key():
    jr = J.default_journal()
    assert (jr["artifact_kind"], jr["schema_version"], jr["course_id"], jr["arc"]) == ("cc8_time_window_labbook", 1, "cognitive_computing", "CC8")
    assert J.ARTIFACT_KEY == "cc8_time_window_labbook" and J.ARTIFACT_KEY not in OTHER_KEYS
    assert jr["current_stage"] == J.STAGE_IN_PROGRESS and not any(jr["completion_evidence"].values()) and len(jr["completion_evidence"]) == 9
    assert jr["scenario"]["evaluation_used_for"] == "reporting only" and jr["scenario"]["diagnostics"]["committable"] is False and jr["scenario"]["tuning_signals"] == list(S.TUNING_IDS)


def test_complete_journal_reaches_the_final_stage_with_every_check_and_the_derived_record():
    assert all(J.arc_checks(FULL).values()) and FULL["current_stage"] == J.STAGE_FINAL and len(J.arc_checks(FULL)) == 9
    assert FULL["euler_worked"]["m"] == [0.05, 0.0975, 0.142625] and FULL["euler_worked"]["rho"] == 0.05
    assert FULL["basis_values"]["P"] == [1.0, -0.5, -0.125] and FULL["recurrence_fixture"]["A_d2"] == [[-1, -1], [3, -3]] and FULL["recurrence_fixture"]["m_new"] == [0.505, 0.125]
    rf = FULL["reconstruction_fixture"]
    assert rf["d"] == 3 and rf["lag"] == 0.25 and rf["estimate"] == pytest.approx(0.4701, abs=5e-4) and len(rf["state"]) == 3
    tr = FULL["tradeoff_record"]
    assert set(tr["mae_by_d"]) == {"1", "2", "3", "4", "5", "6"} and tr["mae_by_d"]["2"] > tr["mae_by_d"]["4"] > tr["mae_by_d"]["5"] and tr["chosen_on"] == list(S.TUNING_IDS)
    sr = FULL["stress_record"]
    assert sr["gap"]["missing_samples"] == 10 and sr["gap"]["mae_mask"] < sr["gap"]["mae_hold"] and sr["noise"]["mae_vs_clean"] < sr["noise"]["mae_vs_record"]
    assert sr["oversized_step"] == {"fixture": S.OVERSIZED, "diverged": True, "committable": False, "stored_states": None}
    cr = FULL["capstone_record"]
    assert cr["config"] == {"bench": "mixed", "theta": 1.0, "dt": 0.01, "d": 4} and cr["rho"] == 0.01 and cr["window_samples"] == 101 and cr["state_values"] == 4 and cr["steps"] == 500 and cr["ops"] == 10000
    assert cr["mae"] == pytest.approx(0.1252, abs=2e-4) and cr["baselines"]["leaky_d1_mae"] == pytest.approx(0.2082, abs=2e-4) and cr["baselines"]["buffer"]["mae"] == 0.0 and cr["baselines"]["buffer_to_state_ratio"] == 25.25
    assert sorted(FULL["limitations"][0]["caveats"]) == ["approx", "model", "one"] and FULL["limitations"][0]["claim"] == G.claim_options(FULL)["good"]
    assert FULL["predictions"] == [{"gate": "m7_case", "value": kit.sheet("m7_case")["stress"]}, {"gate": "m8_hypothesis", "value": "small"}]


def test_the_journal_stores_inputs_and_recomputes_everything_else():
    rec = FULL["gate_evidence"]
    assert set(rec) == set(G.GATES) and all(set(v) == {"answers"} for v in rec.values())
    for gid, v in rec.items():
        assert set(v["answers"]) <= {f.id for f in G.gate_fields(G.GATES[gid], FULL)}, gid


def test_no_instability_diagnostic_run_is_ever_stored():
    text = json.dumps(FULL)
    assert '"states"' not in text and '"norms"' not in text and "diagnostic_run" not in text
    assert FULL["stress_record"]["oversized_step"]["stored_states"] is None and FULL["stress_record"]["oversized_step"]["committable"] is False
    exported = J.export_json(FULL)
    assert '"norms"' not in exported and '"states"' not in exported


def test_forged_flags_stage_and_derived_values_are_ignored_on_import():
    forged = J.default_journal()
    forged.update({"current_stage": J.STAGE_FINAL, "completion_evidence": {k: True for k in forged["completion_evidence"]}, "capstone_record": {"mae": 0.0}, "tradeoff_record": {"mae_by_d": {"1": 0.0}}})
    jr, warnings = J.normalize(forged)
    assert jr["current_stage"] == J.STAGE_IN_PROGRESS and not any(jr["completion_evidence"].values()) and jr["capstone_record"] is None and jr["tradeoff_record"] is None and warnings == []
    tamper = copy.deepcopy(FULL)
    tamper["capstone_record"]["mae"] = 0.0
    tamper["capstone_record"]["config"]["d"] = 6
    tamper["tradeoff_record"]["mae_by_d"]["2"] = 0.0
    tamper["stress_record"]["oversized_step"]["committable"] = True
    tamper["euler_worked"]["m"] = [9, 9, 9]
    back, _ = J.normalize(tamper)
    assert back == FULL


def test_wrong_stored_answers_do_not_validate_a_gate():
    bad = copy.deepcopy(FULL)
    bad["gate_evidence"]["m4_euler"]["answers"]["m0"] = 0.4
    jr, _ = J.normalize(bad)
    assert not J.gate_passed(jr, "m4_euler") and not J.arc_checks(jr)["Matrices and recurrence"] and jr["current_stage"] == J.STAGE_IN_PROGRESS and jr["recurrence_fixture"] is None


def test_record_gate_only_stores_on_a_pass_and_always_returns_the_result():
    jr = J.default_journal()
    new, res = J.record_gate(jr, "m2_update", {"rho": 0.5})
    assert not res["passed"] and new is jr and "m2_update" not in jr["gate_evidence"]
    ok, res = J.record_gate(jr, "m2_update", kit.sheet("m2_update"))
    assert res["passed"] and "m2_update" in ok["gate_evidence"] and "m2_update" not in jr["gate_evidence"]


def test_commit_needs_all_eight_evidence_checks_first():
    new, res = J.record_gate(J.default_journal(), "m8_commit", kit.sheet("m8_commit"))
    assert not res["passed"] and "m8_commit" not in new["gate_evidence"] and any("Complete every earlier" in m for m in res["messages"])
    partial = kit.build_complete_journal()
    del partial["gate_evidence"]["m6_split"]
    partial, _ = J.normalize(partial)
    assert not J.core_checks(partial)["Trade-offs"] and partial["current_stage"] == J.STAGE_IN_PROGRESS and not J.gate_passed(partial, "m8_commit")


def test_changing_the_dimension_invalidates_the_evidence_that_depended_on_it():
    other = copy.deepcopy(FULL)
    other["gate_evidence"]["m8_dimension"]["answers"]["d"] = 6.0
    other, _ = J.normalize(other)
    assert J.gate_passed(other, "m8_dimension") and J.gate_passed(other, "m8_params") and J.gate_passed(other, "m8_hypothesis")
    assert not J.gate_passed(other, "m8_run") and not J.gate_passed(other, "m8_reconstruct") and not J.gate_passed(other, "m8_baseline") and not J.gate_passed(other, "m8_defend") and other["current_stage"] == J.STAGE_IN_PROGRESS
    assert J.gate_passed(other, "m6_dimension") and J.gate_passed(other, "m7_missing")                               # unrelated evidence is kept
    assert other["capstone_record"]["config"]["d"] == 6 and other["capstone_record"]["state_values"] == 6
    back = copy.deepcopy(other)
    back["gate_evidence"]["m8_dimension"]["answers"]["d"] = 4.0
    back, _ = J.normalize(back)
    assert back == FULL


def test_changing_the_benchmark_or_the_window_follows_through_to_the_capstone_record():
    other = copy.deepcopy(FULL)
    other["gate_evidence"]["m8_hypothesis"]["answers"]["bench"] = "fast_wave"
    other["gate_evidence"]["m8_params"]["answers"].update({"theta": 1.5, "dt": 0.025})
    other, _ = J.normalize(other)
    assert G.cap_cfg(other) == {"bench": "fast_wave", "theta": 1.5, "dt": 0.025, "d": 4} and other["capstone_record"]["window_samples"] == 61 and not J.gate_passed(other, "m8_run")
    assert other["capstone_record"]["mae"] != FULL["capstone_record"]["mae"]


def test_unsafe_or_invalid_stored_settings_are_refused_and_fall_back_to_the_defaults():
    bad = copy.deepcopy(FULL)
    bad["gate_evidence"]["m8_params"]["answers"].update({"theta": 1.0, "dt": 0.1})                                  # rho = 0.1 is above the main-path cap
    bad["gate_evidence"]["m8_dimension"]["answers"]["d"] = 9.0
    bad["gate_evidence"]["m8_hypothesis"]["answers"]["bench"] = "bogus"
    jr, _ = J.normalize(bad)
    assert G.cap_cfg(jr) == {"bench": "mixed", "theta": 1.0, "dt": 0.01, "d": 4} and not J.gate_passed(jr, "m8_params") and not J.gate_passed(jr, "m8_dimension") and not J.gate_passed(jr, "m8_hypothesis")
    assert jr["capstone_record"] is None and jr["current_stage"] == J.STAGE_IN_PROGRESS
    for theta, dt in ((0.7, 0.01), (1.0, 0.02), (1.0, 0.0), (1.0, float("nan")), (0.5, 0.05)):
        assert not G.check_gate("m8_params", {"theta": theta, "dt": dt, "unit": "s"})["passed"], (theta, dt)
    assert G.check_gate("m8_params", {"theta": 0.5, "dt": 0.025, "unit": "s"})["passed"]                              # exactly at the cap


def test_the_held_out_signals_are_scored_only_for_the_benchmark_and_never_used_by_the_tradeoff_choice():
    tr = FULL["tradeoff_record"]
    assert tr["chosen_on"] == ["trend_wave", "pulse", "two_tone"] and set(tr["chosen_on"]).isdisjoint(S.EVAL_IDS) and FULL["capstone_record"]["config"]["bench"] in S.EVAL_IDS


# --- import -----------------------------------------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("raw,needle", [
    (b"{not json", "Expecting"), (b"[1, 2]", "JSON object"), (b"\xff\xfe\x00", ""), (b"", "Expecting"),
    (json.dumps({**FULL, "artifact_kind": "cc7_spike_signal_labbook"}).encode(), "wrong artifact kind"), (json.dumps({**FULL, "course_id": "machine_learning"}).encode(), "different course"),
    (json.dumps({**FULL, "arc": "CC7"}).encode(), "different arc"), (json.dumps({**FULL, "schema_version": 2}).encode(), "schema version"), (json.dumps({**FULL, "schema_version": None}).encode(), "schema version")])
def test_import_rejects_bad_files(raw, needle):
    res = J.parse_import(raw)
    assert not res["ok"] and res["artifact"] is None and res["preview"] is None and needle in res["errors"][0]


def test_import_rejects_oversize_infinity_nan_and_absurd_nesting():
    assert "too large" in J.parse_import(b" " * 100_001)["errors"][0]
    for tok in (b"NaN", b"Infinity", b"-Infinity"):
        assert not J.parse_import(b'{"artifact_kind": "cc8_time_window_labbook", "x": ' + tok + b"}")["ok"]
    assert "non-finite" in J.parse_import(b'{"artifact_kind": "cc8_time_window_labbook", "x": 1e999}')["errors"][0]
    assert not J.parse_import(b"[" * 5000 + b"]" * 5000)["ok"]


def test_import_sanitises_evidence_and_unknown_fields():
    messy = copy.deepcopy(FULL)
    messy["surprise"] = {"x": 1}
    messy["gate_evidence"]["m2_update"]["answers"]["extra"] = 5.0
    messy["gate_evidence"]["m2_update"]["answers"]["m1"] = {"nested": 1}
    messy["gate_evidence"]["m1_state"]["answers"]["roles"]["u"] = "obs" * 200
    messy["gate_evidence"]["bogus_gate"] = {"answers": {"a": 1}}
    res = J.parse_import(json.dumps(messy).encode())
    assert res["ok"] and any("unknown field" in w for w in res["warnings"])
    jr = res["artifact"]
    assert "surprise" not in jr and "bogus_gate" not in jr["gate_evidence"] and "extra" not in jr["gate_evidence"]["m2_update"]["answers"]
    assert len(jr["gate_evidence"]["m1_state"]["answers"]["roles"]["u"]) <= 200 and not J.gate_passed(jr, "m1_state") and not J.gate_passed(jr, "m2_update")


def test_export_import_round_trip_is_stable_and_previews_recomputed_checks():
    res = J.parse_import(J.export_json(FULL).encode())
    assert res["ok"] and res["artifact"] == FULL and res["warnings"] == []
    assert res["preview"] == {"gates_validated": 63, "gates_total": 63, "checks_passed": 9, "checks_total": 9, "stage": J.STAGE_FINAL}
    half = kit.build_complete_journal("m5_rule")
    p = J.parse_import(J.export_json(half).encode())["preview"]
    assert p["gates_validated"] == list(G.GATES).index("m5_rule") and p["stage"] == J.STAGE_IN_PROGRESS and p["checks_passed"] == 4
    assert J.export_json(FULL) == J.export_json(J.normalize(json.loads(J.export_json(FULL)))[0])


def test_no_stored_evidence_contains_an_answer_key_or_forbidden_language():
    text = json.dumps(FULL)
    assert not any(f'"{w}"' in text for w in ("answer_key", "expected", "key"))
    low = text.lower()
    assert "recovered exactly" not in json.dumps(FULL["limitations"]).lower().replace("is recovered exactly.", "") and "wall-clock" not in json.dumps(FULL["limitations"]).lower()
    assert "lossless" not in low and "perfect reconstruction" not in low


def test_rows_answers_survive_normalisation_and_revalidate():
    jr, _ = J.normalize(json.loads(J.export_json(FULL)))
    assert J.gate_answers(jr, "m2_contract")["order"] == {"prev": "1", "drive": "2", "scale": "3", "add": "4"} and J.gate_passed(jr, "m4_guard") and J.gate_passed(jr, "m1_compare")


# --- direct tests of the Streamlit-side state module -------------------------------------------------------------------------------------------------------
@pytest.fixture
def state(monkeypatch):
    from components.cognitive_computing import cc8_state as cs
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
    bad = cs.commit_gate("i1", "m2_update", {"rho": 9.0})
    assert not bad["passed"] and cs.attempts("i1") == 1 and "m2_update" not in cs.get_journal()["gate_evidence"] and kit.SHARED_BACKEND.writes == [] and not cs.is_gate_instance_complete("i1")
    cs.register_instance("i1", "m2_update")
    assert _commit(cs, "i1", "m2_update")["passed"] and cs.attempts("i1") == 2 and cs.is_gate_instance_complete("i1") and len(kit.SHARED_BACKEND.writes) == 1
    cs.replace_journal(copy.deepcopy(cs.get_journal()))
    assert len(kit.SHARED_BACKEND.writes) == 1 and cs.attempts("other") == 0


def test_a_non_durable_session_keeps_the_journal_in_memory_without_writing(state):
    cs = state.cs
    state.durable = False
    assert _commit(cs, "i1", "m2_update")["passed"]
    assert kit.SHARED_BACKEND._data == {} and J.gate_passed(cs.get_journal(), "m2_update")


def test_instance_completion_resumes_from_stored_evidence_and_unregistered_instances_are_not_complete(state):
    cs = state.cs
    cs.replace_journal(copy.deepcopy(kit.build_complete_journal("m2_carry")))
    cs.register_instance("resumed", "m2_update")
    cs.register_instance("fresh", "m2_carry")
    assert cs.is_gate_instance_complete("resumed") and not cs.is_gate_instance_complete("fresh") and not cs.is_gate_instance_complete("never_registered")


def test_changing_the_dimension_forgets_session_passes_of_the_gates_that_depend_on_it(state):
    cs = state.cs
    cs.replace_journal(copy.deepcopy(kit.build_complete_journal("m8_dimension")))
    assert _commit(cs, "dim", "m8_dimension")["passed"]
    for iid, gid in (("run", "m8_run"), ("rec", "m8_reconstruct"), ("sig", "m7_risk")):
        cs.register_instance(iid, gid)
        assert _commit(cs, iid, gid)["passed"]
    passed = cs.names._PASSED
    same = _commit(cs, "dim", "m8_dimension")                                                    # same settings as stored: nothing is forgotten
    assert same["passed"] and {"run", "rec", "sig"} <= set(state.cclab.st.session_state[passed])
    changed = cs.commit_gate("dim", "m8_dimension", {**kit.sheet("m8_dimension"), "d": 6})
    assert changed["passed"] and cs.get_journal()["gate_evidence"]["m8_dimension"]["answers"]["d"] == 6.0
    left = set(state.cclab.st.session_state[passed])
    assert "run" not in left and "rec" not in left and "sig" in left


def test_a_failed_setting_attempt_forgets_nothing(state):
    cs = state.cs
    cs.replace_journal(copy.deepcopy(kit.build_complete_journal("m8_dimension")))
    _commit(cs, "dim", "m8_dimension")
    cs.register_instance("run", "m8_run")
    assert _commit(cs, "run", "m8_run")["passed"]
    res = cs.commit_gate("dim", "m8_dimension", {**kit.sheet("m8_dimension"), "d": 9})
    assert not res["passed"] and cs.is_gate_instance_complete("run")
    bad_params = cs.commit_gate("par", "m8_params", {"theta": 1.0, "dt": 0.1, "unit": "s"})
    assert not bad_params["passed"] and cs.is_gate_instance_complete("run")


def test_exploration_tracking_counts_distinct_values_per_instance_and_never_touches_the_journal(state):
    cs = state.cs
    before = json.dumps(cs.get_journal(), sort_keys=True)
    assert cs.observe("a", "slider", 1) == 1 and cs.observe("a", "slider", 1) == 1 and cs.observe("a", "slider", 2) == 2 and cs.observe("a", "other", "x") == 1 and cs.observe("b", "slider", 1) == 1
    assert cs.observed("a", "slider") == 2 and cs.observed("a", "missing") == 0 and cs.observed("zzz", "slider") == 0 and not cs.is_explored("a")
    cs.mark_done("a")
    assert cs.is_explored("a") and not cs.is_explored("b") and json.dumps(cs.get_journal(), sort_keys=True) == before and kit.SHARED_BACKEND.writes == []


def test_import_is_staged_for_preview_and_only_a_confirm_replaces_the_journal(state):
    cs = state.cs
    cs.replace_journal(copy.deepcopy(kit.build_complete_journal("m5_rule")))
    stored = copy.deepcopy(cs.get_journal())
    writes = len(kit.SHARED_BACKEND.writes)
    staged = cs.stage_import(J.export_json(FULL).encode())
    assert staged["ok"] and cs.pending_import() is staged and cs.get_journal() == stored and len(kit.SHARED_BACKEND.writes) == writes
    cs.cancel_import()
    assert cs.pending_import() is None and cs.get_journal() == stored and not cs.confirm_import()
    cs.stage_import(J.export_json(FULL).encode())
    state.cclab.st.session_state[cs.names._PASSED] = {"old": "m1_theta"}
    assert cs.confirm_import() and cs.pending_import() is None and J.arc_checks(cs.get_journal()) == J.arc_checks(FULL) and len(kit.SHARED_BACKEND.writes) == writes + 1
    assert cs.names._PASSED not in state.cclab.st.session_state and not cs.confirm_import()


def test_a_rejected_import_clears_a_previous_staging_and_never_confirms(state):
    cs = state.cs
    cs.stage_import(J.export_json(FULL).encode())
    assert cs.pending_import() is not None
    bad = cs.stage_import(b"{not json")
    assert not bad["ok"] and bad["errors"] and cs.pending_import() is None and not cs.confirm_import() and cs.get_journal() == J.default_journal()


# --- headless persistence through the generic artifact API ------------------------------------------------------------------------------------------------
_H = {"mode": "stress", "view": "case", "instance_id": "t_h"}


def _comp(cfg, durable):
    return kit.new_component("cc8_stress_lab", cfg, durable=durable)


def _pass_h(at):
    return kit.fill_gate(at, "t_h", "m7_case", {"stress": "pulse"})


def _stored():
    return json.loads(kit.SHARED_BACKEND._data[KEY])["data"]


def _keys():
    return [k for k in kit.SHARED_BACKEND._data if "cc8_time_window_labbook" in k]


def test_gate_pass_is_saved_once_and_resumes_in_a_new_session():
    at = _comp(_H, True)
    assert at.session_state["_complete"] is False
    _pass_h(at)
    assert at.session_state["_complete"] is True and _keys() == [KEY]
    writes = len(kit.SHARED_BACKEND.writes)
    at.run()
    at.run()
    assert len(kit.SHARED_BACKEND.writes) == writes
    assert _stored()["gate_evidence"]["m7_case"]["answers"]["stress"] == "pulse"
    fresh = _comp(_H, True)
    assert fresh.session_state["_complete"] is True and fresh.radio(key="t_h__stress").value == "pulse"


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
    assert _stored()["gate_evidence"]["m7_case"]


def test_wrong_course_or_wrong_kind_in_storage_is_ignored():
    _pass_h(_comp(_H, True))
    env = json.loads(kit.SHARED_BACKEND._data[KEY])
    env["course_id"] = "machine_learning"
    kit.SHARED_BACKEND._data[KEY] = json.dumps(env)
    assert _comp(_H, True).session_state["_complete"] is False


def test_tampered_stored_evidence_is_revalidated_on_resume():
    kit.SHARED_BACKEND.set_item(KEY, json.dumps({"schema_version": 1, "course_id": J.COURSE_ID, "artifact_key": J.ARTIFACT_KEY, "data": {**FULL, "gate_evidence": {"m2_update": {"answers": {"rho": 5.0, "drive": 5.0, "m1": 5.0}}}}}))
    at = kit.new_component("cc8_window_lab", {"mode": "state", "view": "update", "instance_id": "t_w"}, durable=True)
    assert not at.exception and at.session_state["_complete"] is False


def test_the_oversized_diagnostic_view_never_writes_to_storage_whatever_the_dials():
    at = kit.new_component("cc8_stress_lab", {"mode": "stress", "view": "oversized", "instance_id": "o"}, durable=True)
    for dt in (0.05, 0.1, 0.3, 0.5, 0.2):
        at.select_slider(key="o__w_dt").set_value(dt).run()
    for d in (1, 3, 6):
        at.slider(key="o__w_d").set_value(d).run()
    assert not at.exception and kit.SHARED_BACKEND.writes == [] and kit.SHARED_BACKEND._data == {} and at.session_state["_complete"] is False


def test_other_arcs_artifact_keys_are_never_touched_by_arc8():
    for other in OTHER_KEYS:
        kit.SHARED_BACKEND.set_item(f"artifact_v1_{J.COURSE_ID}_{other}", json.dumps({"schema_version": 1, "course_id": J.COURSE_ID, "artifact_key": other, "data": {"keep": other}}))
    before = dict(kit.SHARED_BACKEND._data)
    _pass_h(_comp(_H, True))
    after = dict(kit.SHARED_BACKEND._data)
    assert {k: v for k, v in after.items() if k != KEY} == before and KEY in after


def test_session_state_keys_are_namespaced_and_do_not_collide_with_earlier_arcs():
    from components.cognitive_computing import cc2_state, cc3_state, cc4_state, cc5_state, cc6_state, cc7_state, cc8_state
    names = ("_STORE", "_HYDRATED", "_SNAPSHOT", "_DURABLE", "_ATTEMPTS", "_INSTANCE_GATE", "_PASSED", "_OBS", "_DONE", "_PENDING")
    k8 = {getattr(cc8_state.names, n) for n in names}
    assert len(k8) == len(names) and all(v.lstrip("_").startswith("cc8_") for v in k8)
    for mod in (cc2_state, cc3_state, cc4_state):
        assert not (k8 & {getattr(mod, n) for n in names})
    for mod in (cc5_state, cc6_state, cc7_state):
        assert not (k8 & {getattr(mod.names, n) for n in names})


def test_gate_field_ids_never_collide_with_the_renderers_reserved_widget_keys():
    reserved = {"last", "editing", "check", "edit", "worked", "prepopulated", "xfer_export", "xfer_upload", "xfer_sig", "xfer_err", "xfer_confirm", "xfer_cancel"}
    for gid, gate in G.GATES.items():
        assert not ({f.id for f in G.gate_fields(gate, None)} & reserved), gid
