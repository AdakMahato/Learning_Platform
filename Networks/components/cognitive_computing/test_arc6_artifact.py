"""Arc 6 Sequence Memory Labbook tests: schema, trust model (derived values are recomputed, forged flags are ignored), sanitising, size and structure limits on import, export/import round trip,
direct tests of the Streamlit-side state module, and headless persistence through the generic course-artifact API.

Headless tests use an in-memory stand-in for browser storage: they prove the lifecycle logic (hydrate once, save only on change, resume, corrupt-store tolerance) - NOT real browser
local-storage durability."""

from __future__ import annotations

import copy
import json
import types

import pytest

from components.cognitive_computing import cc6_gates as G
from components.cognitive_computing import cc6_journal as J
from components.cognitive_computing import cc6_scenarios as S
from components.cognitive_computing import test_arc6_support as kit

FULL = kit.build_complete_journal()
KEY = f"artifact_v1_{J.COURSE_ID}_{J.ARTIFACT_KEY}"
OTHER_KEYS = ("aster_cognitive_system", "cc1_feedforward_model_card", "cc2_associative_memory_journal", "cc3_temporal_context_notebook", "cc4_cascade_growth_journal", "cc5_error_trail_labbook",
              "cc7_spike_signal_labbook", "cc8_time_window_labbook")


@pytest.fixture(autouse=True)
def _fresh_backend():
    kit.SHARED_BACKEND.reset()
    kit.register()
    yield


# --- shape and identity -----------------------------------------------------------------------------------------------------------------------------------
def test_default_journal_shape_and_separate_artifact_key():
    jr = J.default_journal()
    assert (jr["artifact_kind"], jr["schema_version"], jr["course_id"], jr["arc"]) == ("cc6_sequence_memory_labbook", 1, "cognitive_computing", "CC6")
    assert J.ARTIFACT_KEY == "cc6_sequence_memory_labbook" and J.ARTIFACT_KEY not in OTHER_KEYS
    assert jr["current_stage"] == J.STAGE_IN_PROGRESS and not any(jr["completion_evidence"].values()) and len(jr["completion_evidence"]) == 9 and jr["scenario"]["validation_used_for"] == "evaluation only"


def test_complete_journal_reaches_the_final_stage_with_every_check_and_the_derived_record():
    assert all(J.arc_checks(FULL).values()) and FULL["current_stage"] == J.STAGE_FINAL and len(J.arc_checks(FULL)) == 9
    assert FULL["worked_product"] == {"factor": 0.4, "after2": 0.16, "after4": 0.0256, "illustrative": True}
    assert FULL["bptt_fixture"]["dWh"] == pytest.approx(G.K().b["grads"]["Wh"][0][0], abs=1e-6) and FULL["ladder"]["first_drop"] == 5 and len(FULL["ladder"]["rows"]) == 10
    rec = FULL["training_record"]
    assert rec["config"]["hidden"] == 1 and rec["delay"] == 4 and rec["config"]["epochs"] == 150 and rec["gradient_sequences"] == [f"s{i}" for i in range(8)]
    assert set(rec["gradient_sequences"]).isdisjoint(rec["evaluation_sequences"])
    assert FULL["gate_diagnostics"]["label"].startswith("hand-set") and FULL["gate_diagnostics"]["profile_behaviour"] == {n: G.profile_behaviour(n) for n in S.PROFILES}
    assert FULL["failure_comparison"]["val_recall_carry_bug"] < FULL["failure_comparison"]["val_recall_reset"] and FULL["limitations"][0]["claim"] in G.CLAIM_TEXT.values()
    assert sorted(FULL["limitations"][0]["caveats"]) == ["handset", "syn", "tiny"] and FULL["predictions"] == [{"gate": "m8_hypothesis", "value": kit.sheet("m8_hypothesis")["risk"]}] and len(FULL["failure_diagnosis"]) == 8


def test_the_journal_stores_inputs_and_recomputes_everything_else():
    rec = FULL["gate_evidence"]
    assert set(rec) == set(G.GATES) and all(set(v) == {"answers"} for v in rec.values())
    for gid, v in rec.items():
        assert set(v["answers"]) <= {f.id for f in G.gate_fields(G.GATES[gid], FULL)}, gid


def test_forged_flags_stage_and_derived_values_are_ignored_on_import():
    forged = J.default_journal()
    forged.update({"current_stage": J.STAGE_FINAL, "completion_evidence": {k: True for k in forged["completion_evidence"]}, "training_record": {"final_val_recall": 1.0}, "ladder": {"first_drop": 99}})
    jr, warnings = J.normalize(forged)
    assert jr["current_stage"] == J.STAGE_IN_PROGRESS and not any(jr["completion_evidence"].values()) and jr["training_record"] is None and jr["ladder"] is None and warnings == []
    tamper = copy.deepcopy(FULL)
    tamper["training_record"]["final_val_recall"] = 0.123
    tamper["ladder"]["first_drop"] = 99
    tamper["failure_comparison"]["val_recall_carry_bug"] = 1.0
    tamper["worked_product"]["after4"] = 0.5
    back, _ = J.normalize(tamper)
    assert back == FULL


def test_wrong_stored_answers_do_not_validate_a_gate():
    bad = copy.deepcopy(FULL)
    bad["gate_evidence"]["m3_product"]["answers"]["p4"] = 0.04
    jr, _ = J.normalize(bad)
    assert not J.gate_passed(jr, "m3_product") and not J.arc_checks(jr)["Gradient paths"] and jr["current_stage"] == J.STAGE_IN_PROGRESS and jr["worked_product"] is None


def test_record_gate_only_stores_on_a_pass_and_always_returns_the_result():
    jr = J.default_journal()
    new, res = J.record_gate(jr, "m3_product", {"p2": 0.5})
    assert not res["passed"] and new is jr and "m3_product" not in jr["gate_evidence"]
    ok, res = J.record_gate(jr, "m3_product", kit.sheet("m3_product"))
    assert res["passed"] and "m3_product" in ok["gate_evidence"] and "m3_product" not in jr["gate_evidence"]


def test_commit_needs_all_eight_evidence_checks_first():
    new, res = J.record_gate(J.default_journal(), "m8_commit", kit.sheet("m8_commit"))
    assert not res["passed"] and "m8_commit" not in new["gate_evidence"] and any("Complete every earlier" in m for m in res["messages"])
    partial = kit.build_complete_journal()
    del partial["gate_evidence"]["m7_range"]
    partial, _ = J.normalize(partial)
    assert not J.core_checks(partial)["Failure diagnosis"] and partial["current_stage"] == J.STAGE_IN_PROGRESS and not J.gate_passed(partial, "m8_commit")


def test_changing_the_capstone_settings_invalidates_evidence_that_depended_on_them():
    other = copy.deepcopy(FULL)
    other["gate_evidence"]["m8_delay"]["answers"]["delay"] = 8.0
    other, _ = J.normalize(other)
    assert J.gate_passed(other, "m8_delay") and not J.gate_passed(other, "m8_failure") and not J.gate_passed(other, "m8_limit") and other["current_stage"] == J.STAGE_IN_PROGRESS
    assert J.gate_passed(other, "m8_hypothesis") and J.gate_passed(other, "m6_ladder") and J.gate_passed(other, "m8_gates")          # unrelated evidence is kept
    assert other["failure_comparison"] is None
    back = copy.deepcopy(other)
    back["gate_evidence"]["m8_delay"]["answers"]["delay"] = 4.0
    back, _ = J.normalize(back)
    assert back == FULL


def test_invalid_stored_capstone_settings_fall_back_to_the_defaults_without_crashing():
    bad = copy.deepcopy(FULL)
    bad["gate_evidence"]["m8_delay"]["answers"]["delay"] = 99.0
    bad["gate_evidence"]["m8_train"]["answers"]["lr"] = "fast"
    jr, _ = J.normalize(bad)
    assert G.cap_cfg(jr) == {"delay": S.DELAY_DEFAULT, "hidden": S.HIDDEN_DEFAULT, "lr": S.LR_DEFAULT, "epochs": S.EPOCHS_DEFAULT} and not J.gate_passed(jr, "m8_delay") and not J.gate_passed(jr, "m8_train")


# --- import -----------------------------------------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("raw,needle", [
    (b"{not json", "Expecting"), (b"[1, 2]", "JSON object"), (b"\xff\xfe\x00", ""), (b"", "Expecting"),
    (json.dumps({**FULL, "artifact_kind": "cc5_error_trail_labbook"}).encode(), "wrong artifact kind"), (json.dumps({**FULL, "course_id": "machine_learning"}).encode(), "different course"),
    (json.dumps({**FULL, "arc": "CC5"}).encode(), "different arc"), (json.dumps({**FULL, "schema_version": 2}).encode(), "schema version"), (json.dumps({**FULL, "schema_version": None}).encode(), "schema version")])
def test_import_rejects_bad_files(raw, needle):
    res = J.parse_import(raw)
    assert not res["ok"] and res["artifact"] is None and res["preview"] is None and needle in res["errors"][0]


def test_import_rejects_oversize_infinity_nan_and_absurd_nesting():
    assert "too large" in J.parse_import(b" " * 100_001)["errors"][0]
    for tok in (b"NaN", b"Infinity", b"-Infinity"):
        assert not J.parse_import(b'{"artifact_kind": "cc6_sequence_memory_labbook", "x": ' + tok + b"}")["ok"]
    assert "non-finite" in J.parse_import(b'{"artifact_kind": "cc6_sequence_memory_labbook", "x": 1e999}')["errors"][0]
    assert not J.parse_import(b"[" * 5000 + b"]" * 5000)["ok"]


def test_import_sanitises_evidence_and_unknown_fields():
    messy = copy.deepcopy(FULL)
    messy["surprise"] = {"x": 1}
    messy["gate_evidence"]["m3_product"]["answers"]["extra"] = 5.0
    messy["gate_evidence"]["m3_product"]["answers"]["p4"] = {"nested": 1}
    messy["gate_evidence"]["m2_shared"]["answers"]["rows"]["Wx"] = "shared" * 200
    messy["gate_evidence"]["bogus_gate"] = {"answers": {"a": 1}}
    res = J.parse_import(json.dumps(messy).encode())
    assert res["ok"] and any("unknown field" in w for w in res["warnings"])
    jr = res["artifact"]
    assert "surprise" not in jr and "bogus_gate" not in jr["gate_evidence"] and "extra" not in jr["gate_evidence"]["m3_product"]["answers"]
    assert len(jr["gate_evidence"]["m2_shared"]["answers"]["rows"]["Wx"]) <= 200 and not J.gate_passed(jr, "m2_shared") and not J.gate_passed(jr, "m3_product")


def test_export_import_round_trip_is_stable_and_previews_recomputed_checks():
    res = J.parse_import(J.export_json(FULL).encode())
    assert res["ok"] and res["artifact"] == FULL and res["warnings"] == []
    assert res["preview"] == {"gates_validated": 63, "gates_total": 63, "checks_passed": 9, "checks_total": 9, "stage": J.STAGE_FINAL}
    half = kit.build_complete_journal("m5_reset")
    p = J.parse_import(J.export_json(half).encode())["preview"]
    assert p["gates_validated"] == list(G.GATES).index("m5_reset") and p["stage"] == J.STAGE_IN_PROGRESS and p["checks_passed"] == 4
    assert J.export_json(FULL) == J.export_json(J.normalize(json.loads(J.export_json(FULL)))[0])


def test_no_stored_evidence_contains_an_answer_key_or_forbidden_language():
    text = json.dumps(FULL)
    assert not any(f'"{w}"' in text for w in ("answer_key", "expected", "key"))
    assert "trained comparator" not in text and all("trained" not in c for c in FULL["limitations"][0]["caveats"])


def test_rows_answers_survive_normalisation_and_revalidate():
    jr, _ = J.normalize(json.loads(J.export_json(FULL)))
    assert J.gate_answers(jr, "m2_back")["order"] == {"dy": "1", "d2": "2", "d1": "3", "d0": "4"} and J.gate_passed(jr, "m4_profiles") and J.gate_passed(jr, "m7_clip_trunc")


# --- direct tests of the Streamlit-side state module -------------------------------------------------------------------------------------------------------
@pytest.fixture
def state(monkeypatch):
    from components.cognitive_computing import cc6_state as cs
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
    bad = cs.commit_gate("i1", "m3_product", {"p2": 9.0})
    assert not bad["passed"] and cs.attempts("i1") == 1 and "m3_product" not in cs.get_journal()["gate_evidence"] and kit.SHARED_BACKEND.writes == [] and not cs.is_gate_instance_complete("i1")
    cs.register_instance("i1", "m3_product")
    assert _commit(cs, "i1", "m3_product")["passed"] and cs.attempts("i1") == 2 and cs.is_gate_instance_complete("i1") and len(kit.SHARED_BACKEND.writes) == 1
    cs.replace_journal(copy.deepcopy(cs.get_journal()))
    assert len(kit.SHARED_BACKEND.writes) == 1 and cs.attempts("other") == 0


def test_a_non_durable_session_keeps_the_journal_in_memory_without_writing(state):
    cs = state.cs
    state.durable = False
    assert _commit(cs, "i1", "m3_product")["passed"]
    assert kit.SHARED_BACKEND._data == {} and J.gate_passed(cs.get_journal(), "m3_product")


def test_instance_completion_resumes_from_stored_evidence_and_unregistered_instances_are_not_complete(state):
    cs = state.cs
    cs.replace_journal(copy.deepcopy(kit.build_complete_journal("m3_clip")))
    cs.register_instance("resumed", "m3_product")
    cs.register_instance("fresh", "m3_clip")
    assert cs.is_gate_instance_complete("resumed") and not cs.is_gate_instance_complete("fresh") and not cs.is_gate_instance_complete("never_registered")


def test_changing_a_capstone_setting_forgets_session_passes_of_the_gates_that_depend_on_it(state):
    cs = state.cs
    cs.replace_journal(copy.deepcopy(kit.build_complete_journal("m8_delay")))
    assert _commit(cs, "dly", "m8_delay")["passed"]
    for iid, gid in (("base", "m8_baseline"), ("train", "m8_train"), ("hyp", "m8_hypothesis")):
        cs.register_instance(iid, gid)
        assert _commit(cs, iid, gid)["passed"]
    passed = cs.names._PASSED
    same = _commit(cs, "dly", "m8_delay")                                                    # same settings as stored: nothing is forgotten
    assert same["passed"] and {"base", "train", "hyp"} <= set(state.cclab.st.session_state[passed])
    changed = cs.commit_gate("dly", "m8_delay", {**kit.sheet("m8_delay"), "delay": 8})
    assert changed["passed"] and cs.get_journal()["gate_evidence"]["m8_delay"]["answers"]["delay"] == 8.0
    left = set(state.cclab.st.session_state[passed])
    assert "base" not in left and "train" not in left and "hyp" in left


def test_a_failed_setting_attempt_forgets_nothing(state):
    cs = state.cs
    cs.replace_journal(copy.deepcopy(kit.build_complete_journal("m8_delay")))
    _commit(cs, "dly", "m8_delay")
    cs.register_instance("base", "m8_baseline")
    assert _commit(cs, "base", "m8_baseline")["passed"]
    res = cs.commit_gate("dly", "m8_delay", {**kit.sheet("m8_delay"), "delay": 99})
    assert not res["passed"] and cs.is_gate_instance_complete("base")


def test_exploration_tracking_counts_distinct_values_per_instance_and_never_touches_the_journal(state):
    cs = state.cs
    before = json.dumps(cs.get_journal(), sort_keys=True)
    assert cs.observe("a", "slider", 1) == 1 and cs.observe("a", "slider", 1) == 1 and cs.observe("a", "slider", 2) == 2 and cs.observe("a", "other", "x") == 1 and cs.observe("b", "slider", 1) == 1
    assert cs.observed("a", "slider") == 2 and cs.observed("a", "missing") == 0 and cs.observed("zzz", "slider") == 0 and not cs.is_explored("a")
    cs.mark_done("a")
    assert cs.is_explored("a") and not cs.is_explored("b") and json.dumps(cs.get_journal(), sort_keys=True) == before and kit.SHARED_BACKEND.writes == []


def test_import_is_staged_for_preview_and_only_a_confirm_replaces_the_journal(state):
    cs = state.cs
    cs.replace_journal(copy.deepcopy(kit.build_complete_journal("m5_reset")))
    stored = copy.deepcopy(cs.get_journal())
    writes = len(kit.SHARED_BACKEND.writes)
    staged = cs.stage_import(J.export_json(FULL).encode())
    assert staged["ok"] and cs.pending_import() is staged and cs.get_journal() == stored and len(kit.SHARED_BACKEND.writes) == writes
    cs.cancel_import()
    assert cs.pending_import() is None and cs.get_journal() == stored and not cs.confirm_import()
    cs.stage_import(J.export_json(FULL).encode())
    state.cclab.st.session_state[cs.names._PASSED] = {"old": "m1_delay"}
    assert cs.confirm_import() and cs.pending_import() is None and J.arc_checks(cs.get_journal()) == J.arc_checks(FULL) and len(kit.SHARED_BACKEND.writes) == writes + 1
    assert cs.names._PASSED not in state.cclab.st.session_state and not cs.confirm_import()


def test_a_rejected_import_clears_a_previous_staging_and_never_confirms(state):
    cs = state.cs
    cs.stage_import(J.export_json(FULL).encode())
    assert cs.pending_import() is not None
    bad = cs.stage_import(b"{not json")
    assert not bad["ok"] and bad["errors"] and cs.pending_import() is None and not cs.confirm_import() and cs.get_journal() == J.default_journal()


# --- headless persistence through the generic artifact API ------------------------------------------------------------------------------------------------
_H = {"mode": "capstone", "view": "hypothesis", "instance_id": "t_h"}


def _comp(cfg, durable):
    return kit.new_component("cc6_trial_lab", cfg, durable=durable)


def _pass_h(at):
    return kit.fill_gate(at, "t_h", "m8_hypothesis", {"risk": "grad"})


def _stored():
    return json.loads(kit.SHARED_BACKEND._data[KEY])["data"]


def _keys():
    return [k for k in kit.SHARED_BACKEND._data if "cc6_sequence_memory_labbook" in k]


def test_gate_pass_is_saved_once_and_resumes_in_a_new_session():
    at = _comp(_H, True)
    assert at.session_state["_complete"] is False
    _pass_h(at)
    assert at.session_state["_complete"] is True and _keys() == [KEY]
    writes = len(kit.SHARED_BACKEND.writes)
    at.run()
    at.run()
    assert len(kit.SHARED_BACKEND.writes) == writes
    assert _stored()["gate_evidence"]["m8_hypothesis"]["answers"]["risk"] == "grad"
    fresh = _comp(_H, True)
    assert fresh.session_state["_complete"] is True and fresh.radio(key="t_h__risk").value == "grad"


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
    kit.SHARED_BACKEND.set_item(KEY, json.dumps({"schema_version": 1, "course_id": J.COURSE_ID, "artifact_key": J.ARTIFACT_KEY, "data": {**FULL, "gate_evidence": {"m3_product": {"answers": {"p2": 5.0, "p4": 5.0}}}}}))
    at = kit.new_component("cc6_bptt_lab", {"mode": "trail", "view": "product", "instance_id": "t_w"}, durable=True)
    assert not at.exception and at.session_state["_complete"] is False


def test_other_arcs_artifact_keys_are_never_touched_by_arc6():
    for other in OTHER_KEYS:
        kit.SHARED_BACKEND.set_item(f"artifact_v1_{J.COURSE_ID}_{other}", json.dumps({"schema_version": 1, "course_id": J.COURSE_ID, "artifact_key": other, "data": {"keep": other}}))
    before = dict(kit.SHARED_BACKEND._data)
    _pass_h(_comp(_H, True))
    after = dict(kit.SHARED_BACKEND._data)
    assert {k: v for k, v in after.items() if k != KEY} == before and KEY in after


def test_session_state_keys_are_namespaced_and_do_not_collide_with_earlier_arcs():
    from components.cognitive_computing import cc2_state, cc3_state, cc4_state, cc5_state, cc6_state
    names = ("_STORE", "_HYDRATED", "_SNAPSHOT", "_DURABLE", "_ATTEMPTS", "_INSTANCE_GATE", "_PASSED", "_OBS", "_DONE", "_PENDING")
    k6 = {getattr(cc6_state.names, n) for n in names}
    assert len(k6) == len(names) and all(v.lstrip("_").startswith("cc6_") for v in k6)
    for mod in (cc2_state, cc3_state, cc4_state):
        assert not (k6 & {getattr(mod, n) for n in names})
    assert not (k6 & {getattr(cc5_state.names, n) for n in names})


def test_gate_field_ids_never_collide_with_the_renderers_reserved_widget_keys():
    reserved = {"last", "editing", "check", "edit", "worked", "prepopulated", "xfer_export", "xfer_upload", "xfer_sig", "xfer_err", "xfer_confirm", "xfer_cancel"}
    for gid, gate in G.GATES.items():
        assert not ({f.id for f in G.gate_fields(gate, None)} & reserved), gid
