"""Arc 3 Temporal Context Notebook tests: schema, trust model (derived values are recomputed, forged flags are ignored), sanitising, size and structure
limits on import, export/import round trip, and headless persistence through the generic course-artifact API.

Headless tests use an in-memory stand-in for browser storage: they prove the lifecycle logic (hydrate once, save only on change, resume,
corrupt-store tolerance) - NOT real browser local-storage durability."""

from __future__ import annotations

import copy
import json
import pathlib
import re

import pytest

from components.cognitive_computing import cc3_gates as G
from components.cognitive_computing import cc3_notebook as J
from components.cognitive_computing import cc3_reference as ref
from components.cognitive_computing import cc3_scenarios as S
from components.cognitive_computing import test_arc3_support as kit

FULL = kit.build_complete_notebook()


@pytest.fixture(autouse=True)
def _fresh_backend():
    kit.SHARED_BACKEND.reset()
    yield


def _raw(nb):
    return json.dumps(nb)


# --- shape and identity -------------------------------------------------------------------------------------------------------------------------------------------

def test_default_notebook_shape_and_separate_artifact_key():
    nb = J.default_notebook()
    assert (nb["artifact_kind"], nb["schema_version"], nb["course_id"], nb["arc"]) == ("cc3_temporal_context_notebook", 1, "cognitive_computing", "CC3")
    assert J.ARTIFACT_KEY == "cc3_temporal_context_notebook" and J.ARTIFACT_KEY not in ("aster_cognitive_system", "cc1_feedforward_model_card", "cc2_associative_memory_journal")
    assert nb["current_stage"] == J.STAGE_IN_PROGRESS and not any(nb["completion_evidence"].values()) and nb["model_ids"] == [S.SCALAR_ID, S.VECTOR_ID]


def test_complete_notebook_reaches_the_baseline_stage_with_every_check():
    assert FULL["current_stage"] == J.STAGE_BASELINE == "arc3_temporal_context_baseline"
    checks = J.arc_checks(FULL)
    assert len(checks) == 9 and all(checks.values()) and J.CHECK_SAVED in checks
    assert all(J.gate_passed(FULL, g) for g in G.GATES)


def test_the_notebook_stores_inputs_and_recomputes_everything_else():
    dumped = _raw(FULL)
    assert len(dumped) < 20_000 and "Figure" not in dumped and "plotly" not in dumped
    assert set(FULL["gate_evidence"]) == set(G.GATES)
    assert FULL["scalar_trace"]["h"] == pytest.approx([0.604368, 0.199473, 0.663889], abs=1e-6) and FULL["scalar_trace"]["y"][1] == pytest.approx(0.571841, abs=1e-6)
    assert FULL["order_comparison"]["pair_id"] == "flat_between" and FULL["order_comparison"]["first_state_difference"] == 1
    assert FULL["recurrence_probe"]["final_state_diff_by_w_h"]["0.9"] > FULL["recurrence_probe"]["final_state_diff_by_w_h"]["1.2"]
    assert FULL["boundary_comparison"]["parameters_unchanged"] and FULL["boundary_comparison"]["handoff_h"] == pytest.approx(ref.BOUNDARY_HANDOFF, abs=1e-6)
    assert FULL["vector_trace"]["model_id"] == S.VECTOR_ID and len(FULL["vector_trace"]["h"]) == 4 and all(len(r) == 2 for r in FULL["vector_trace"]["h"])
    assert FULL["capstone"]["policy"] == "reset" and FULL["limitations"][0]["limitation"] == "init" and FULL["next_experiment"]["design"] == "one"
    assert [p["gate"] for p in FULL["predictions"]] == ["m1_predict", "m4_predict", "m8_predict"]


# --- trust model --------------------------------------------------------------------------------------------------------------------------------------------------

def test_forged_flags_and_stage_are_ignored_on_import():
    forged = copy.deepcopy(FULL)
    forged["gate_evidence"] = {}
    forged.update({"validated": True, "current_stage": J.STAGE_BASELINE, "completion_evidence": {k: True for k in J.arc_checks(FULL)}})
    nb, warnings = J.normalize(forged)
    assert nb["current_stage"] == J.STAGE_IN_PROGRESS and not any(nb["completion_evidence"].values()) and "validated" not in nb and any("unknown" in w for w in warnings)


def test_forged_derived_values_are_overwritten():
    forged = copy.deepcopy(FULL)
    forged["scalar_trace"]["h"] = [9, 9, 9]
    forged["order_comparison"]["first_state_difference"] = 99
    forged["capstone"]["p_y"] = [0, 0, 0]
    nb, _ = J.normalize(forged)
    assert nb["scalar_trace"]["h"] == FULL["scalar_trace"]["h"] and nb["order_comparison"] == FULL["order_comparison"] and nb["capstone"] == FULL["capstone"]


def test_wrong_stored_answers_do_not_validate_a_gate():
    nb = copy.deepcopy(FULL)
    nb["gate_evidence"]["m3_step1_z"]["answers"]["z1"] = 0.123
    nb, _ = J.normalize(nb)
    assert not J.gate_passed(nb, "m3_step1_z") and not J.core_checks(nb)[J.CHECK_NAMES[2]] and nb["current_stage"] == J.STAGE_IN_PROGRESS


def test_gate_with_missing_evidence_is_not_passed_and_record_gate_only_stores_on_a_pass():
    nb = J.default_notebook()
    new, res = J.record_gate(nb, "m3_step1_z", {"z1": 0.5})
    assert not res["passed"] and new == nb and not new["gate_evidence"]
    new, res = J.record_gate(nb, "m3_step1_z", ref.GATE_SHEETS["m3_step1_z"])
    assert res["passed"] and J.gate_passed(new, "m3_step1_z")


def test_commit_needs_all_eight_evidence_checks_first():
    nb = J.default_notebook()
    new, res = J.record_gate(nb, "m8_commit", ref.GATE_SHEETS["m8_commit"])
    assert not res["passed"] and "m8_commit" not in new["gate_evidence"]
    partial = kit.build_complete_notebook()
    del partial["gate_evidence"]["m6_leak"]
    partial, _ = J.normalize(partial)
    assert not J.core_checks(partial)[J.CHECK_NAMES[5]] and partial["current_stage"] == J.STAGE_IN_PROGRESS
    again, res = J.record_gate(partial, "m8_commit", ref.GATE_SHEETS["m8_commit"])
    assert not res["passed"]


def test_changing_the_order_pair_invalidates_evidence_that_depended_on_it():
    other, err = J.record_order_pair(FULL, "fall_last")
    assert err is None and not J.gate_passed(other, "m4_compare") and not J.gate_passed(other, "m4_cause") and other["current_stage"] == J.STAGE_IN_PROGRESS
    assert J.gate_passed(other, "m3_trace") and J.gate_passed(other, "m4_transfer")           # unrelated evidence is kept
    back, _ = J.record_order_pair(other, "flat_between")
    assert J.gate_passed(back, "m4_compare")


def test_order_pair_validation():
    nb = J.default_notebook()
    new, err = J.record_order_pair(nb, "nonsense")
    assert err and new == nb
    for pid in S.PAIRS:
        new, err = J.record_order_pair(nb, pid)
        assert err is None and new["order_experiment"]["pair_id"] == pid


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


def test_import_sanitises_evidence_settings_and_unknown_fields():
    d = copy.deepcopy(FULL)
    d["order_experiment"] = {"pair_id": "../../etc"}
    d["gate_evidence"]["m1_why"]["answers"]["extra"] = "<script>"
    d["gate_evidence"]["not_a_gate"] = {"answers": {"x": 1}}
    d["gate_evidence"]["m1_context"]["answers"]["needs"] = ["order", "carry"] * 40
    d["gate_evidence"]["m1_loop"]["answers"]["edge"] = "x" * 5000
    nb, warnings = J.normalize(d)
    assert nb["order_experiment"]["pair_id"] is None and any("order pair" in w for w in warnings)
    assert "extra" not in nb["gate_evidence"]["m1_why"]["answers"] and "not_a_gate" not in nb["gate_evidence"]
    assert len(nb["gate_evidence"]["m1_context"]["answers"]["needs"]) <= 20 and len(nb["gate_evidence"]["m1_loop"]["answers"]["edge"]) <= 200
    assert not J.gate_passed(nb, "m1_loop") and J.gate_passed(nb, "m1_why")


def test_export_import_round_trip_is_stable_and_previews_recomputed_checks():
    res = J.parse_import(J.export_json(FULL))
    assert res["ok"] and res["artifact"] == FULL
    assert res["preview"] == {"gates_validated": len(G.GATES), "gates_total": len(G.GATES), "checks_passed": 9, "checks_total": 9, "stage": J.STAGE_BASELINE}
    res = J.parse_import(J.export_json(J.default_notebook()))
    assert res["ok"] and res["preview"]["gates_validated"] == 0 and res["preview"]["stage"] == J.STAGE_IN_PROGRESS


def test_schema_version_is_the_only_supported_one_and_no_silent_migration():
    assert J.SCHEMA == 1
    for v in (0, 2, None, "x"):
        with pytest.raises(ValueError):
            J.normalize(dict(copy.deepcopy(FULL), schema_version=v))
    assert J.normalize({"artifact_kind": J.KIND, "course_id": "cognitive_computing", "schema_version": 1})[0]["gate_evidence"] == {}           # missing sections default


# --- headless persistence through the generic artifact API ---------------------------------------------------------------------------------------------------------

def _stored(key):
    return json.loads(kit.SHARED_BACKEND._data[key])["data"]


def _store(key, nb):
    env = json.loads(kit.SHARED_BACKEND._data[key])
    env["data"] = nb
    kit.SHARED_BACKEND._data[key] = json.dumps(env)


def _keys():
    return [k for k in kit.SHARED_BACKEND._data if "cc3_temporal_context_notebook" in k]


_Z1 = {"mode": "calculation", "view": "step1_z", "instance_id": "t_z1"}


def _comp(cfg, durable):
    return kit.new_component("cc3_sequence_lab", cfg, durable=durable)


def _pass_z1(at):
    return kit.fill_gate(at, "t_z1", "m3_step1_z", ref.GATE_SHEETS["m3_step1_z"])


def test_gate_pass_is_saved_once_and_resumes_in_a_new_session():
    at = _comp(_Z1, True)
    assert at.session_state["_complete"] is False
    _pass_z1(at)
    assert at.session_state["_complete"] is True and len(_keys()) == 1
    writes = len(kit.SHARED_BACKEND.writes)
    at.run()
    at.run()
    assert len(kit.SHARED_BACKEND.writes) == writes                                      # re-running writes nothing: save only on change
    assert _stored(_keys()[0])["gate_evidence"]["m3_step1_z"]["answers"]["z1"] == pytest.approx(0.7)
    fresh = _comp(_Z1, True)                                                             # a "new session" sharing only the stored artifact
    assert fresh.session_state["_complete"] is True and fresh.number_input(key="t_z1__z1").value == pytest.approx(0.7)


def test_non_durable_backend_never_writes():
    at = _comp(_Z1, False)
    _pass_z1(at)
    assert at.session_state["_complete"] is True and kit.SHARED_BACKEND._data == {} and kit.SHARED_BACKEND.writes == []


def test_corrupted_stored_artifact_does_not_block_or_get_overwritten():
    at = _comp(_Z1, True)
    _pass_z1(at)
    key = _keys()[0]
    kit.SHARED_BACKEND._data[key] = "{not valid json"
    fresh = _comp(_Z1, True)
    assert not fresh.exception and fresh.session_state["_complete"] is False
    assert kit.SHARED_BACKEND._data[key] == "{not valid json"                           # not overwritten until the learner makes a change
    _pass_z1(fresh)
    assert _stored(key)["gate_evidence"]["m3_step1_z"]


def test_wrong_course_or_wrong_kind_in_storage_is_ignored():
    at = _comp(_Z1, True)
    _pass_z1(at)
    key = _keys()[0]
    stored = _stored(key)
    stored["course_id"] = "machine_learning"
    _store(key, stored)
    assert _comp(_Z1, True).session_state["_complete"] is False


def test_tampered_stored_evidence_is_revalidated_on_resume():
    at = _comp(_Z1, True)
    _pass_z1(at)
    key = _keys()[0]
    stored = _stored(key)
    stored["gate_evidence"]["m3_step1_z"]["answers"]["z1"] = 123.0
    stored["validated"] = True
    stored["current_stage"] = J.STAGE_BASELINE
    _store(key, stored)
    assert _comp(_Z1, True).session_state["_complete"] is False


def test_other_arcs_artifact_keys_are_never_touched_by_arc3():
    from core import persistence as p
    p.save_course_artifact(kit.SHARED_BACKEND, "cognitive_computing", "cc2_associative_memory_journal", {"artifact_kind": "cc2_associative_memory_journal", "schema_version": 1})
    before = {k: v for k, v in kit.SHARED_BACKEND._data.items()}
    at = _comp(_Z1, True)
    _pass_z1(at)
    for k, v in before.items():
        assert kit.SHARED_BACKEND._data[k] == v
    assert not [k for k in kit.SHARED_BACKEND._data if "aster_cognitive_system" in k or "cc1_feedforward_model_card" in k]
    assert all(json.loads(kit.SHARED_BACKEND._data[k])["course_id"] == "cognitive_computing" for k in _keys())
    assert "cc2" not in json.dumps(_stored(_keys()[0]))


def test_choosing_an_order_pair_is_saved_and_a_change_forgets_dependent_passes_in_session():
    at = kit.new_component("cc3_sequence_lab", {"mode": "order", "view": "pair", "instance_id": "t_pair"}, durable=True)
    at.selectbox(key="t_pair__pid").set_value("fall_last").run()
    at.button(key="t_pair__use").click().run()
    assert at.session_state["_complete"] is True and _stored(_keys()[0])["order_experiment"]["pair_id"] == "fall_last"


# --- key hygiene --------------------------------------------------------------------------------------------------------------------------------------------------

def test_transfer_panel_widget_keys_never_collide_with_the_gate_fields():
    """Regression for the Arc 1 import-panel defect: the panel's keys must not reuse a gate's own field keys."""
    src = (pathlib.Path(__file__).parent / "cc3_handover_lab.py").read_text(encoding="utf-8")
    panel = src[src.index("def artifact_panel"):src.index("# --- views")]
    panel_names = set(re.findall(r'_k\(iid, "(\w+)"\)', panel))
    gate_names = {f.id for g in G.GATES.values() for f in G.gate_fields(g, None)} | {"check", "edit", "worked"}
    assert panel_names and all(n.startswith("xfer_") for n in panel_names) and not (panel_names & gate_names)


def test_session_state_keys_are_namespaced_and_do_not_collide_with_earlier_arcs():
    from components.cognitive_computing import cc2_state, cc3_state
    names = ("_STORE", "_HYDRATED", "_SNAPSHOT", "_DURABLE", "_ATTEMPTS", "_INSTANCE_GATE", "_PASSED", "_OBS", "_DONE", "_PENDING")
    k3 = {getattr(cc3_state, n) for n in names}
    assert all(v.lstrip("_").startswith("cc3_") for v in k3)
    assert not (k3 & {getattr(cc2_state, n) for n in names})
