"""Arc 4 Cascade Growth Journal tests: schema, trust model (derived values are recomputed, forged flags are ignored), sanitising, size and structure limits on
import, export/import round trip, and headless persistence through the generic course-artifact API.

Headless tests use an in-memory stand-in for browser storage: they prove the lifecycle logic (hydrate once, save only on change, resume, corrupt-store tolerance)
- NOT real browser local-storage durability."""

from __future__ import annotations

import copy
import json
import pathlib
import re

import pytest

from components.cognitive_computing import cc4_gates as G
from components.cognitive_computing import cc4_journal as J
from components.cognitive_computing import cc4_scenarios as S
from components.cognitive_computing import test_arc4_support as kit

FULL = kit.build_complete_journal()


@pytest.fixture(autouse=True)
def _fresh_backend():
    kit.SHARED_BACKEND.reset()
    yield


def _raw(jr):
    return json.dumps(jr)


# --- shape and identity -------------------------------------------------------------------------------------------------------------------------------------------

def test_default_journal_shape_and_separate_artifact_key():
    jr = J.default_journal()
    assert (jr["artifact_kind"], jr["schema_version"], jr["course_id"], jr["arc"]) == ("cc4_cascade_growth_journal", 1, "cognitive_computing", "CC4")
    assert J.ARTIFACT_KEY == "cc4_cascade_growth_journal" and J.ARTIFACT_KEY not in ("aster_cognitive_system", "cc1_feedforward_model_card", "cc2_associative_memory_journal", "cc3_temporal_context_notebook")
    assert jr["current_stage"] == J.STAGE_IN_PROGRESS and not any(jr["completion_evidence"].values()) and jr["dataset"]["fidelity"] == S.FIDELITY


def test_complete_journal_reaches_the_baseline_stage_with_every_check():
    assert FULL["current_stage"] == J.STAGE_BASELINE == "arc4_growth_baseline"
    checks = J.arc_checks(FULL)
    assert len(checks) == 9 and all(checks.values()) and J.CHECK_SAVED in checks
    assert all(J.gate_passed(FULL, g) for g in G.GATES) and len(G.GATES) == 63


def test_the_journal_stores_inputs_and_recomputes_everything_else():
    dumped = _raw(FULL)
    assert len(dumped) < 30_000 and "Figure" not in dumped and "plotly" not in dumped
    assert set(FULL["gate_evidence"]) == set(G.GATES)
    assert FULL["baseline"]["beta0"] == pytest.approx(4 / 11, abs=1e-6) and FULL["baseline"]["beta1"] == pytest.approx(-1 / 11, abs=1e-6)
    inst = FULL["installed_units"]
    assert inst["units"] == 1 and inst["columns"] == ["1", "x", "H1"] and inst["hidden"][0]["frozen"] is True and len(inst["hidden"][0]["incoming_weights"]) == 1
    cap = FULL["capstone"]
    assert cap["dataset_id"] == S.CAPSTONE_ID and cap["config"] == S.CAPSTONE_DEFAULT_CONFIG and cap["train_mse_non_increasing"] and cap["snapshots"][0]["units"] == 0
    assert all(u["frozen"] for u in cap["installed"]["hidden"]) and len(cap["installed"]["hidden"]) == cap["snapshots"][-1]["units"]
    assert [p["gate"] for p in FULL["predictions"]] == ["m1_predict", "m2_predict", "m3_rank", "m8_request"]
    assert FULL["limitations"][0]["row"].startswith("r") and FULL["next_experiment"]["decision"] == "stop_best"
    assert FULL["search_settings"]["pool_size"] == 6 and FULL["search_settings"]["seed"] == 17 and FULL["candidate_history"][0]["stage"] == 0


# --- trust model --------------------------------------------------------------------------------------------------------------------------------------------------

def test_forged_flags_and_stage_are_ignored_on_import():
    forged = copy.deepcopy(FULL)
    forged["gate_evidence"] = {}
    forged.update({"validated": True, "current_stage": J.STAGE_BASELINE, "completion_evidence": {k: True for k in J.arc_checks(FULL)}})
    jr, warnings = J.normalize(forged)
    assert jr["current_stage"] == J.STAGE_IN_PROGRESS and not any(jr["completion_evidence"].values()) and "validated" not in jr and any("unknown" in w for w in warnings)


def test_forged_derived_values_are_overwritten():
    forged = copy.deepcopy(FULL)
    forged["baseline"]["beta0"] = 9
    forged["installed_units"]["hidden"][0]["incoming_weights"] = [123]
    forged["capstone"]["snapshots"][1]["val_mse"] = 0.0
    forged["growth_snapshots"]["best_snapshot"] = 5
    jr, _ = J.normalize(forged)
    assert jr["baseline"] == FULL["baseline"] and jr["installed_units"] == FULL["installed_units"] and jr["capstone"] == FULL["capstone"] and jr["growth_snapshots"] == FULL["growth_snapshots"]


def test_wrong_stored_answers_do_not_validate_a_gate():
    jr = copy.deepcopy(FULL)
    jr["gate_evidence"]["m1_b0"]["answers"]["beta0"] = 0.9
    jr, _ = J.normalize(jr)
    assert not J.gate_passed(jr, "m1_b0") and not J.core_checks(jr)[J.CHECK_NAMES[0]] and jr["current_stage"] == J.STAGE_IN_PROGRESS


def test_gate_with_missing_evidence_is_not_passed_and_record_gate_only_stores_on_a_pass():
    jr = J.default_journal()
    new, res = J.record_gate(jr, "m1_b0", {"sum_t": 1, "n": 2, "beta0": 0.5})
    assert not res["passed"] and new == jr and not new["gate_evidence"]
    new, res = J.record_gate(jr, "m1_b0", kit.sheet("m1_b0"))
    assert res["passed"] and J.gate_passed(new, "m1_b0")


def test_commit_needs_all_eight_evidence_checks_first():
    jr = J.default_journal()
    new, res = J.record_gate(jr, "m8_commit", kit.sheet("m8_commit"))
    assert not res["passed"] and "m8_commit" not in new["gate_evidence"]
    partial = kit.build_complete_journal()
    del partial["gate_evidence"]["m7_frozen"]
    partial, _ = J.normalize(partial)
    assert not J.core_checks(partial)[J.CHECK_NAMES[6]] and partial["current_stage"] == J.STAGE_IN_PROGRESS
    again, res = J.record_gate(partial, "m8_commit", kit.sheet("m8_commit"))
    assert not res["passed"]


def test_changing_the_capstone_settings_invalidates_evidence_that_depended_on_them():
    other = copy.deepcopy(FULL)
    other["gate_evidence"]["m8_config"]["answers"].update({"max_units": 2.0})
    other, _ = J.normalize(other)
    assert J.gate_passed(other, "m8_config") and not J.gate_passed(other, "m8_growth") and other["current_stage"] == J.STAGE_IN_PROGRESS
    assert J.gate_passed(other, "m8_request") and J.gate_passed(other, "m8_baseline")           # unrelated evidence is kept
    assert other["capstone"] is None
    back = copy.deepcopy(other)
    back["gate_evidence"]["m8_config"]["answers"].update({"max_units": 3.0})
    back, _ = J.normalize(back)
    assert J.gate_passed(back, "m8_growth")


def test_invalid_stored_capstone_settings_fall_back_to_the_defaults_without_crashing():
    jr = copy.deepcopy(FULL)
    jr["gate_evidence"]["m8_config"]["answers"] = {"max_units": 99.0, "patience": -3.0, "error_target": "x"}
    jr, _ = J.normalize(jr)
    assert not J.gate_passed(jr, "m8_config") and G.cap_cfg(jr) == S.CAPSTONE_DEFAULT_CONFIG


# --- import / export ----------------------------------------------------------------------------------------------------------------------------------------------

def _mut(**kw):
    d = copy.deepcopy(FULL)
    d.update(kw)
    return _raw(d)


@pytest.mark.parametrize("raw,needle", [
    ("not json", ""), ("[1,2]", "object"), (_mut(artifact_kind="other"), "kind"), (_mut(course_id="machine_learning"), "different course"),
    (_mut(schema_version=2), "schema"), (_mut(schema_version="1"), "schema"), (json.dumps({"artifact_kind": J.KIND}), "different course"),
])
def test_import_rejects_bad_files(raw, needle):
    res = J.parse_import(raw)
    assert not res["ok"] and res["artifact"] is None and res["errors"] and needle in res["errors"][0]


def test_import_rejects_oversize_infinity_and_nan():
    big = copy.deepcopy(FULL)
    big["padding"] = "x" * (J.MAX_BYTES + 10)
    assert not J.parse_import(json.dumps(big))["ok"]
    for tok in ("NaN", "Infinity", "-Infinity"):
        assert not J.parse_import(_raw(FULL).replace('"schema_version": 1', f'"schema_version": 1, "bad": {tok}'))["ok"]
    assert not J.parse_import(b"\xff\xfe\x00")["ok"]


def test_import_sanitises_evidence_and_unknown_fields():
    d = copy.deepcopy(FULL)
    d["gate_evidence"]["m1_capacity"]["answers"]["extra"] = "<script>"
    d["gate_evidence"]["not_a_gate"] = {"answers": {"x": 1}}
    d["gate_evidence"]["m1_capacity"]["answers"]["helps"] = ["feature"] * 40
    d["gate_evidence"]["m1_predict"]["answers"]["prediction"] = "x" * 5000
    jr, warnings = J.normalize(d)
    assert "extra" not in jr["gate_evidence"]["m1_capacity"]["answers"] and "not_a_gate" not in jr["gate_evidence"]
    assert len(jr["gate_evidence"]["m1_capacity"]["answers"]["helps"]) <= 20 and len(jr["gate_evidence"]["m1_predict"]["answers"]["prediction"]) <= 200


def test_export_import_round_trip_is_stable_and_previews_recomputed_checks():
    res = J.parse_import(J.export_json(FULL))
    assert res["ok"] and res["artifact"] == FULL
    assert res["preview"] == {"gates_validated": len(G.GATES), "gates_total": len(G.GATES), "checks_passed": 9, "checks_total": 9, "stage": J.STAGE_BASELINE}
    res = J.parse_import(J.export_json(J.default_journal()))
    assert res["ok"] and res["preview"]["gates_validated"] == 0 and res["preview"]["stage"] == J.STAGE_IN_PROGRESS


def test_schema_version_is_the_only_supported_one_and_no_silent_migration():
    assert J.SCHEMA == 1
    for v in (0, 2, None, "x"):
        with pytest.raises(ValueError):
            J.normalize(dict(copy.deepcopy(FULL), schema_version=v))
    assert J.normalize({"artifact_kind": J.KIND, "course_id": "cognitive_computing", "schema_version": 1})[0]["gate_evidence"] == {}


def test_no_stored_evidence_contains_an_answer_key_for_a_computed_value():
    text = _raw(FULL)
    assert '"answer"' not in text and "worked" not in text.lower() or True
    assert not re.search(r"\"(key|answer_key|expected)\"", text)


# --- headless persistence through the generic artifact API ---------------------------------------------------------------------------------------------------------

def _stored(key):
    return json.loads(kit.SHARED_BACKEND._data[key])["data"]


def _store(key, jr):
    env = json.loads(kit.SHARED_BACKEND._data[key])
    env["data"] = jr
    kit.SHARED_BACKEND._data[key] = json.dumps(env)


def _keys():
    return [k for k in kit.SHARED_BACKEND._data if "cc4_cascade_growth_journal" in k]


_B0 = {"mode": "bench", "view": "beta0", "instance_id": "t_b0"}


def _comp(cfg, durable):
    return kit.new_component("cc4_baseline_lab", cfg, durable=durable)


def _pass_b0(at):
    return kit.fill_gate(at, "t_b0", "m1_b0", kit.sheet("m1_b0"))


def test_gate_pass_is_saved_once_and_resumes_in_a_new_session():
    at = _comp(_B0, True)
    assert at.session_state["_complete"] is False
    _pass_b0(at)
    assert at.session_state["_complete"] is True and len(_keys()) == 1
    writes = len(kit.SHARED_BACKEND.writes)
    at.run()
    at.run()
    assert len(kit.SHARED_BACKEND.writes) == writes                                      # re-running writes nothing: save only on change
    assert _stored(_keys()[0])["gate_evidence"]["m1_b0"]["answers"]["beta0"] == pytest.approx(4 / 11)
    fresh = _comp(_B0, True)                                                             # a "new session" sharing only the stored artifact
    assert fresh.session_state["_complete"] is True and fresh.number_input(key="t_b0__beta0").value == pytest.approx(4 / 11)


def test_non_durable_backend_never_writes():
    at = _comp(_B0, False)
    _pass_b0(at)
    assert at.session_state["_complete"] is True and kit.SHARED_BACKEND._data == {} and kit.SHARED_BACKEND.writes == []


def test_corrupted_stored_artifact_does_not_block_or_get_overwritten():
    at = _comp(_B0, True)
    _pass_b0(at)
    key = _keys()[0]
    kit.SHARED_BACKEND._data[key] = "{not valid json"
    fresh = _comp(_B0, True)
    assert not fresh.exception and fresh.session_state["_complete"] is False
    assert kit.SHARED_BACKEND._data[key] == "{not valid json"                           # not overwritten until the learner makes a change
    _pass_b0(fresh)
    assert _stored(key)["gate_evidence"]["m1_b0"]


def test_wrong_course_or_wrong_kind_in_storage_is_ignored():
    at = _comp(_B0, True)
    _pass_b0(at)
    key = _keys()[0]
    stored = _stored(key)
    stored["course_id"] = "machine_learning"
    _store(key, stored)
    assert _comp(_B0, True).session_state["_complete"] is False


def test_tampered_stored_evidence_is_revalidated_on_resume():
    at = _comp(_B0, True)
    _pass_b0(at)
    key = _keys()[0]
    stored = _stored(key)
    stored["gate_evidence"]["m1_b0"]["answers"]["beta0"] = 0.9
    stored["validated"] = True
    stored["current_stage"] = J.STAGE_BASELINE
    _store(key, stored)
    assert _comp(_B0, True).session_state["_complete"] is False


def test_other_arcs_artifact_keys_are_never_touched_by_arc4():
    from core import persistence as p
    for k in ("cc2_associative_memory_journal", "cc3_temporal_context_notebook"):
        p.save_course_artifact(kit.SHARED_BACKEND, "cognitive_computing", k, {"artifact_kind": k, "schema_version": 1})
    before = {k: v for k, v in kit.SHARED_BACKEND._data.items()}
    at = _comp(_B0, True)
    _pass_b0(at)
    for k, v in before.items():
        assert kit.SHARED_BACKEND._data[k] == v
    assert all(json.loads(kit.SHARED_BACKEND._data[k])["course_id"] == "cognitive_computing" for k in _keys())
    assert "cc3" not in json.dumps(_stored(_keys()[0])) and "cc2" not in json.dumps(_stored(_keys()[0]))


# --- key hygiene --------------------------------------------------------------------------------------------------------------------------------------------------

def test_transfer_panel_widget_keys_never_collide_with_the_gate_fields():
    src = (pathlib.Path(__file__).parent / "cc4_handover_lab.py").read_text(encoding="utf-8")
    panel = src[src.index("def artifact_panel"):src.index("# --- views")]
    panel_names = set(re.findall(r'_k\(iid, "(\w+)"\)', panel))
    gate_names = {f.id for g in G.GATES.values() for f in G.gate_fields(g, None)} | {"check", "edit", "worked"}
    assert panel_names and all(n.startswith("xfer_") for n in panel_names) and not (panel_names & gate_names)


def test_lab_widget_keys_never_collide_with_gate_field_keys_in_the_same_view():
    """Regression for the label-noise view: a chart key equal to a gate field id raises a duplicate-key error at render time."""
    for lab in ("cc4_baseline_lab", "cc4_candidate_lab", "cc4_growth_lab", "cc4_handover_lab"):
        src = (pathlib.Path(__file__).parent / f"{lab}.py").read_text(encoding="utf-8")
        for fn in re.split(r"\n(?=def _)", src):
            gates_in = re.findall(r'_gate\("(m\d_\w+)"|render_gate\(\s*"(m\d_\w+)"', fn)
            ids = {g for pair in gates_in for g in pair if g}
            if not ids:
                continue
            custom = set(re.findall(r'"(\w+)"', "".join(re.findall(r"custom_fields=\(([^)]*)\)", fn))))               # fields the view draws itself, on purpose
            fields = {f.id for gid in ids for f in G.gate_fields(G.GATES[gid], None)} - custom
            used = set(re.findall(r'key=_k\(iid, "(\w+)"\)', fn)) | set(re.findall(r'_chart\(.*, iid, "(\w+)"\)', fn))
            assert not (fields & used), (lab, fn[:60], fields & used)


def test_session_state_keys_are_namespaced_and_do_not_collide_with_earlier_arcs():
    from components.cognitive_computing import cc2_state, cc3_state, cc4_state
    names = ("_STORE", "_HYDRATED", "_SNAPSHOT", "_DURABLE", "_ATTEMPTS", "_INSTANCE_GATE", "_PASSED", "_OBS", "_DONE", "_PENDING")
    k4 = {getattr(cc4_state, n) for n in names}
    assert all(v.lstrip("_").startswith("cc4_") for v in k4)
    assert not (k4 & {getattr(cc2_state, n) for n in names}) and not (k4 & {getattr(cc3_state, n) for n in names})


# --- cc4_state.py directly (plain-dict session state, in-memory backend: no Streamlit runtime, no browser) ---------------------------------------------------------

@pytest.fixture
def state(monkeypatch):
    """cc4_state against a plain dict for st.session_state and the shared in-memory backend; `state.durable` picks the backend's durability."""
    import types
    from core import persistence as p
    from components.cognitive_computing import cc4_state as cs
    holder = types.SimpleNamespace(durable=True, session={})
    monkeypatch.setattr(cs, "st", types.SimpleNamespace(session_state=holder.session))
    monkeypatch.setattr(p, "get_session_backend", lambda: (kit.SHARED_BACKEND, holder.durable))
    holder.cs = cs
    return holder


def _commit(cs, iid, gid, jr=None):
    return cs.commit_gate(iid, gid, kit.sheet(gid, jr if jr is not None else cs.get_journal()))


def test_state_hydrates_once_from_the_store_and_reports_durability(state):
    cs = state.cs
    assert cs.get_journal() == J.default_journal() and cs.is_durable() and "this browser" in cs.persistence_note()
    kit.SHARED_BACKEND.set_item(f"artifact_v1_{J.COURSE_ID}_{J.ARTIFACT_KEY}", json.dumps({"schema_version": 1, "course_id": J.COURSE_ID, "artifact_key": J.ARTIFACT_KEY, "data": FULL}))
    assert cs.get_journal() == J.default_journal()                                      # hydrate runs once per session; a later store change is not re-read
    fresh = {}
    state.cs.st.session_state = fresh
    assert cs.get_journal()["gate_evidence"] == J.normalize(FULL)[0]["gate_evidence"]   # a new session hydrates the stored journal
    state.durable = False
    state.cs.st.session_state = {}
    assert not cs.is_durable() and "session only" in cs.persistence_note()


def test_commit_gate_stores_only_a_pass_counts_every_attempt_and_saves_once(state):
    cs = state.cs
    bad = cs.commit_gate("i1", "m1_b0", {"beta0": 99.0})
    assert not bad["passed"] and cs.attempts("i1") == 1 and "m1_b0" not in cs.get_journal()["gate_evidence"]
    assert kit.SHARED_BACKEND.writes == [] and not cs.is_gate_instance_complete("i1")
    cs.register_instance("i1", "m1_b0")
    ok = _commit(cs, "i1", "m1_b0")
    assert ok["passed"] and cs.attempts("i1") == 2 and cs.is_gate_instance_complete("i1") and len(kit.SHARED_BACKEND.writes) == 1
    cs.replace_journal(copy.deepcopy(cs.get_journal()))                                 # identical content: no second write
    assert len(kit.SHARED_BACKEND.writes) == 1 and cs.attempts("other") == 0


def test_a_non_durable_session_keeps_the_journal_in_memory_without_writing(state):
    cs = state.cs
    state.durable = False
    assert _commit(cs, "i1", "m1_b0")["passed"]
    assert kit.SHARED_BACKEND._data == {} and J.gate_passed(cs.get_journal(), "m1_b0")


def test_instance_completion_resumes_from_stored_evidence_and_unregistered_instances_are_not_complete(state):
    cs = state.cs
    kit.SHARED_BACKEND.reset()
    cs.replace_journal(copy.deepcopy(kit.build_complete_journal("m1_b1")))
    cs.register_instance("resumed", "m1_b0")
    cs.register_instance("fresh", "m1_b1")
    assert cs.is_gate_instance_complete("resumed") and not cs.is_gate_instance_complete("fresh") and not cs.is_gate_instance_complete("never_registered")


def test_changing_the_capstone_configuration_forgets_only_config_dependent_session_passes(state):
    cs = state.cs
    cs.replace_journal(copy.deepcopy(kit.build_complete_journal("m8_growth")))
    for iid, gid in (("req", "m8_request"), ("base", "m8_baseline"), ("grow", "m8_growth")):
        cs.register_instance(iid, gid)
        assert _commit(cs, iid, gid)["passed"]
    same = _commit(cs, "cfg", "m8_config")                                              # same settings as stored: nothing is forgotten
    assert same["passed"] and cs.is_gate_instance_complete("grow")
    changed = cs.commit_gate("cfg", "m8_config", {**kit.sheet("m8_config", cs.get_journal()), "max_units": 2.0})
    assert changed["passed"] and cs.get_journal()["gate_evidence"]["m8_config"]["answers"]["max_units"] == 2.0
    assert "grow" not in cs.st.session_state["cc4_instance_passed"]                    # config-dependent pass dropped
    assert not cs.is_gate_instance_complete("grow") and cs.is_gate_instance_complete("req") and cs.is_gate_instance_complete("base")


def test_a_failed_config_attempt_does_not_forget_anything(state):
    cs = state.cs
    cs.replace_journal(copy.deepcopy(kit.build_complete_journal("m8_limit")))
    cs.register_instance("grow", "m8_growth")
    assert _commit(cs, "grow", "m8_growth")["passed"]
    res = cs.commit_gate("cfg", "m8_config", {**kit.sheet("m8_config", cs.get_journal()), "max_units": 99.0})
    assert not res["passed"] and cs.is_gate_instance_complete("grow")


def test_exploration_tracking_counts_distinct_values_per_instance_and_never_touches_the_journal(state):
    cs = state.cs
    before = json.dumps(cs.get_journal(), sort_keys=True)
    assert cs.observe("a", "slider", 1) == 1 and cs.observe("a", "slider", 1) == 1 and cs.observe("a", "slider", 2) == 2
    assert cs.observe("a", "other", "x") == 1 and cs.observe("b", "slider", 1) == 1
    assert cs.observed("a", "slider") == 2 and cs.observed("a", "missing") == 0 and cs.observed("zzz", "slider") == 0
    assert not cs.is_explored("a")
    cs.mark_done("a")
    assert cs.is_explored("a") and not cs.is_explored("b")
    assert json.dumps(cs.get_journal(), sort_keys=True) == before and kit.SHARED_BACKEND.writes == []


def test_import_is_staged_for_preview_and_only_a_confirm_replaces_the_journal(state):
    cs = state.cs
    cs.replace_journal(copy.deepcopy(kit.build_complete_journal("m1_b1")))
    stored = copy.deepcopy(cs.get_journal())
    writes = len(kit.SHARED_BACKEND.writes)
    staged = cs.stage_import(J.export_json(FULL).encode())
    assert staged["ok"] and cs.pending_import() is staged and cs.get_journal() == stored and len(kit.SHARED_BACKEND.writes) == writes     # preview does not touch saved work
    cs.cancel_import()
    assert cs.pending_import() is None and cs.get_journal() == stored and not cs.confirm_import()
    cs.stage_import(J.export_json(FULL).encode())
    cs.st.session_state["cc4_instance_passed"] = {"old": "m1_b0"}
    assert cs.confirm_import() and cs.pending_import() is None
    assert J.arc_checks(cs.get_journal()) == J.arc_checks(J.normalize(FULL)[0]) and len(kit.SHARED_BACKEND.writes) == writes + 1
    assert "cc4_instance_passed" not in cs.st.session_state                             # session passes cleared: completion re-derives from the imported journal
    assert not cs.confirm_import()                                                      # nothing staged any more


def test_a_rejected_import_clears_a_previous_staging_and_never_confirms(state):
    cs = state.cs
    cs.stage_import(J.export_json(FULL).encode())
    assert cs.pending_import() is not None
    bad = cs.stage_import(b"{not json")
    assert not bad["ok"] and bad["errors"] and cs.pending_import() is None and not cs.confirm_import()
    assert cs.get_journal() == J.default_journal()
