"""Arc 2 Associative Memory Journal tests: schema, trust model (derived values are recomputed, forged flags are ignored), sanitising, size and
structure limits on import, export/import round trip, and headless persistence through the generic course-artifact API.

Headless tests use an in-memory stand-in for browser storage: they prove the lifecycle logic (hydrate once, save only on change, resume,
corrupt-store tolerance) - NOT real browser local-storage durability."""

from __future__ import annotations

import copy
import json
import pathlib
import re

import pytest

from components.cognitive_computing import cc2_gates as G
from components.cognitive_computing import cc2_journal as J
from components.cognitive_computing import cc2_reference as ref
from components.cognitive_computing import cc2_scenarios as S
from components.cognitive_computing import test_arc2_support as kit

FULL = kit.build_complete_journal()


@pytest.fixture(autouse=True)
def _fresh_backend():
    kit.SHARED_BACKEND.reset()
    yield


def _raw(j):
    return json.dumps(j)


# --- shape and identity ----------------------------------------------------------------------------------------------------------------------------------------------

def test_default_journal_shape_and_separate_artifact_key():
    j = J.default_journal()
    assert (j["artifact_kind"], j["schema_version"], j["course_id"], j["arc"]) == ("cc2_associative_memory_journal", 1, "cognitive_computing", "CC2")
    assert J.ARTIFACT_KEY == "cc2_associative_memory_journal" and J.ARTIFACT_KEY not in ("aster_cognitive_system", "cc1_feedforward_model_card")
    assert j["current_stage"] == J.STAGE_IN_PROGRESS and not any(j["completion_evidence"].values()) and j["gate_evidence"] == {}
    assert J.STAGE_BASELINE == "arc2_associative_memory_baseline"


def test_complete_journal_has_all_eight_checks_and_the_baseline_stage():
    checks = J.arc_checks(FULL)
    assert len(checks) == 8 and all(checks.values()) and FULL["current_stage"] == J.STAGE_BASELINE
    assert FULL["completion_evidence"] == checks


def test_journal_stores_inputs_and_recomputes_everything_else():
    h, b = FULL["hopfield_experiment"], FULL["boltzmann_experiment"]
    assert h["memory_set"] == "alpha_beta" and h["update_schedule"] == "forward" and h["outcome"] == "inverse"
    assert h["initial_hamming_distance"] == 2 and h["final_hamming_distance"] == 4 and h["energy_trace"][0] > h["energy_trace"][-1]
    assert b["temperature"] == 1.0 and b["seed"] == 42 and b["sample_count"] == 500 and b["exact_probabilities_version"] == "boltzmann3_v1"
    assert b["Z"] == pytest.approx(13.9818477402, abs=1e-9) and sum(b["sample_summary"]["counts"].values()) == 500
    assert [p["gate"] for p in FULL["predictions"]] == ["m1_predict", "m4_predict", "m8_predict"]
    assert FULL["limitations"][0]["limitation"] == "inverse" and FULL["failure_diagnoses"][0]["cause"] == "spurious"
    dumped = json.dumps(FULL)
    assert len(dumped) < 20_000 and "Figure" not in dumped and "plotly" not in dumped            # no figures or giant arrays are persisted


def test_forged_flags_and_stage_are_ignored_on_import():
    forged = copy.deepcopy(J.default_journal())
    forged.update({"current_stage": J.STAGE_BASELINE, "validated": True, "completion_evidence": {n: True for n in J.CHECK_NAMES}, "completion": True})
    res = J.parse_import(_raw(forged))
    assert res["ok"] and res["artifact"]["current_stage"] == J.STAGE_IN_PROGRESS and not any(res["artifact"]["completion_evidence"].values())
    assert any("unknown" in w for w in res["warnings"])


def test_forged_derived_values_are_overwritten():
    forged = copy.deepcopy(FULL)
    forged["hopfield_experiment"].update({"outcome": "intended", "final_hamming_distance": 0, "energy_trace": [0, -99]})
    forged["boltzmann_experiment"].update({"Z": 1.0, "sample_summary": {"counts": {"000": 500}, "max_abs_diff": 0}})
    forged["predictions"] = [{"gate": "m1_predict", "value": "forged"}]
    forged["limitations"] = [{"limitation": "spurious", "evidence": "endpoint_spurious"}]
    res = J.parse_import(_raw(forged))["artifact"]
    assert res["hopfield_experiment"]["outcome"] == "inverse" and res["hopfield_experiment"]["final_hamming_distance"] == 4
    assert res["boltzmann_experiment"]["Z"] == pytest.approx(13.9818477402, abs=1e-9)
    assert res["predictions"][0]["value"] == "recovered" and res["limitations"][0]["limitation"] == "inverse"


def test_wrong_stored_answers_do_not_validate_a_gate():
    j = copy.deepcopy(FULL)
    j["gate_evidence"]["m4_target"]["answers"]["E"] = 1.5
    assert not J.gate_passed(j, "m4_target") and not J.arc_checks(j)["Energy calculation and descent"]
    assert not all(J.arc_checks(J.recompute(j)).values()) and J.recompute(j)["current_stage"] == J.STAGE_IN_PROGRESS


def test_gate_with_missing_evidence_is_not_passed_and_record_gate_only_stores_on_a_pass():
    j = J.default_journal()
    assert not J.gate_passed(j, "m2_hebb")
    same, res = J.record_gate(j, "m2_hebb", {"w12": 9})
    assert same is j and not res["passed"] and "m2_hebb" not in j["gate_evidence"]
    new, res = J.record_gate(j, "m2_hebb", ref.GATE_SHEETS["m2_hebb"])
    assert res["passed"] and J.gate_passed(new, "m2_hebb") and "m2_hebb" not in j["gate_evidence"]       # original is not mutated


def test_defend_needs_the_dossier_and_dossier_needs_the_seven_checks():
    j = J.default_journal()
    for gid in ("m8_dossier", "m8_defend"):
        new, res = J.record_gate(j, gid, ref.GATE_SHEETS[gid])
        assert not res["passed"] and gid not in new["gate_evidence"]
    partial = copy.deepcopy(FULL)
    partial["gate_evidence"].pop("m6_norm")
    assert not J.arc_checks(J.recompute(partial))["Boltzmann probability from energy and Z"]
    assert not J.gate_passed(J.recompute(partial), "m8_dossier") and J.recompute(partial)["current_stage"] == J.STAGE_IN_PROGRESS


def test_changing_the_configuration_invalidates_evidence_that_depended_on_it():
    j, err = J.record_hopfield(FULL, "alpha_beta_gamma", "interleaved")
    assert err is None and not J.gate_passed(j, "m8_run") and J.recompute(j)["current_stage"] == J.STAGE_IN_PROGRESS
    j2, _ = J.record_boltzmann(FULL, 2.0, 42, 500)
    assert not J.gate_passed(j2, "m8_compare")                                          # P(111) at the new temperature differs from the stored answer
    assert not J.arc_checks(j2)["A supported model comparison with a limitation"]


def test_configuration_validation():
    j = J.default_journal()
    for ms, sc in (("alpha", "forward"), ("alpha_beta", "sideways"), (None, "forward"), ("", ""), (3, 4)):
        _, err = J.record_hopfield(j, ms, sc)
        assert err
    for T, seed, n in ((0.0, 1, 500), (-1, 1, 500), (99, 1, 500), (float("nan"), 1, 500), (1.0, -1, 500), (1.0, 10_000, 500), (1.0, 1.5, 500), (1.0, 1, 7), (True, 1, 500), ("1", 1, 500)):
        _, err = J.record_boltzmann(j, T, seed, n)
        assert err, (T, seed, n)
    new, err = J.record_boltzmann(j, 1.04, 7, 1000)
    assert err is None and new["boltzmann_experiment"]["temperature"] == 1.04 and new["boltzmann_experiment"]["sample_count"] == 1000


# --- import ----------------------------------------------------------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("raw, needle", [
    ("not json", "Expecting"), ("[]", "JSON object"), ("{}", "artifact kind"),
    (json.dumps({"artifact_kind": "cc1_feedforward_model_card", "schema_version": 1, "course_id": "cognitive_computing"}), "artifact kind"),
    (json.dumps({"artifact_kind": J.KIND, "schema_version": 1, "course_id": "machine_learning"}), "different course"),
    (json.dumps({"artifact_kind": J.KIND, "schema_version": 2, "course_id": "cognitive_computing"}), "schema version"),
    (json.dumps({"artifact_kind": J.KIND, "schema_version": "1", "course_id": "cognitive_computing"}), "schema version"),
])
def test_import_rejects_bad_files(raw, needle):
    res = J.parse_import(raw)
    assert not res["ok"] and res["artifact"] is None and needle in " ".join(res["errors"])


def test_import_rejects_oversize_infinity_and_nan():
    assert not J.parse_import(" " * (J.MAX_BYTES + 1))["ok"]
    for bad in ("Infinity", "-Infinity", "NaN"):
        raw = '{"artifact_kind": "%s", "schema_version": 1, "course_id": "cognitive_computing", "x": %s}' % (J.KIND, bad)
        assert not J.parse_import(raw)["ok"]
    assert not J.parse_import(b"\xff\xfe\x00bad")["ok"]
    assert not J.parse_import("[" * 100_000)["ok"]                                    # deep nesting must not crash the parser


def test_import_sanitises_evidence_settings_and_unknown_fields():
    raw = copy.deepcopy(FULL)
    raw["gate_evidence"]["not_a_gate"] = {"answers": {"x": 1}}
    raw["gate_evidence"]["m2_hebb"]["answers"].update({"__proto__": 1, "w12": {"nested": 1}, "extra": "z" * 5000})
    raw["gate_evidence"]["m3_tie"] = "oops"
    raw["hopfield_experiment"].update({"memory_set": "alpha", "update_schedule": "forward"})
    raw["boltzmann_experiment"].update({"temperature": 1e9, "seed": 1, "sample_count": 500})
    raw["surprise"] = {"deep": [1, 2, 3]}
    res = J.parse_import(_raw(raw))
    assert res["ok"]
    art = res["artifact"]
    assert "not_a_gate" not in art["gate_evidence"] and "m3_tie" not in art["gate_evidence"] and "surprise" not in art
    assert set(art["gate_evidence"]["m2_hebb"]["answers"]) <= {f.id for f in G.GATES["m2_hebb"].fields} and not J.gate_passed(art, "m2_hebb")
    assert art["hopfield_experiment"]["memory_set"] is None and art["boltzmann_experiment"]["temperature"] is None
    assert any("dropped" in w for w in res["warnings"]) and any("unknown" in w for w in res["warnings"])


def test_export_import_round_trip_is_stable_and_previews_recomputed_checks():
    res = J.parse_import(J.export_json(FULL))
    assert res["ok"] and res["artifact"] == FULL
    assert res["preview"] == {"gates_validated": 32, "gates_total": 32, "checks_passed": 8, "checks_total": 8, "stage": J.STAGE_BASELINE}
    empty = J.parse_import(J.export_json(J.default_journal()))
    assert empty["ok"] and empty["preview"]["gates_validated"] == 0 and empty["preview"]["stage"] == J.STAGE_IN_PROGRESS


def test_schema_version_is_the_only_supported_one_and_no_silent_migration():
    old = copy.deepcopy(FULL)
    old["schema_version"] = 0
    assert not J.parse_import(_raw(old))["ok"]                                         # there is no v0; an unknown version is refused, never guessed at


# --- headless persistence through the generic artifact API --------------------------------------------------------------------------------------------------

def _stored(key):
    return json.loads(kit.SHARED_BACKEND._data[key])["data"]


def _store(key, j):
    env = json.loads(kit.SHARED_BACKEND._data[key])
    env["data"] = j
    kit.SHARED_BACKEND._data[key] = json.dumps(env)


def _keys():
    return [k for k in kit.SHARED_BACKEND._data if "cc2_associative_memory_journal" in k]


_HEBB = {"mode": "weight_matrix", "view": "hebb", "instance_id": "t_hebb"}


def _comp(cfg, durable):
    return kit.new_component("cc2_memory_lab", cfg, durable=durable)


def _pass_hebb(at):
    return kit.fill_gate(at, "t_hebb", "m2_hebb", ref.GATE_SHEETS["m2_hebb"])


def test_gate_pass_is_saved_once_and_resumes_in_a_new_session():
    at = _comp(_HEBB, True)
    assert at.session_state["_complete"] is False
    _pass_hebb(at)
    assert at.session_state["_complete"] is True and len(_keys()) == 1
    writes = len(kit.SHARED_BACKEND.writes)
    at.run()
    at.run()
    assert len(kit.SHARED_BACKEND.writes) == writes                                      # re-running writes nothing: save only on change
    stored = _stored(_keys()[0])
    assert stored["gate_evidence"]["m2_hebb"]["answers"]["w12"] == 0.25
    fresh = _comp(_HEBB, True)                                                           # a "new session" sharing only the stored artifact
    assert fresh.session_state["_complete"] is True and fresh.number_input(key="t_hebb__w12").value == 0.25


def test_non_durable_backend_never_writes():
    at = _comp(_HEBB, False)
    _pass_hebb(at)
    assert at.session_state["_complete"] is True and kit.SHARED_BACKEND._data == {} and kit.SHARED_BACKEND.writes == []


def test_corrupted_stored_artifact_does_not_block_or_get_overwritten():
    at = _comp(_HEBB, True)
    _pass_hebb(at)
    key = _keys()[0]
    kit.SHARED_BACKEND._data[key] = "{not valid json"
    fresh = _comp(_HEBB, True)
    assert not fresh.exception and fresh.session_state["_complete"] is False
    assert kit.SHARED_BACKEND._data[key] == "{not valid json"                           # not overwritten until the learner makes a change
    _pass_hebb(fresh)
    assert _stored(key)["gate_evidence"]["m2_hebb"]


def test_tampered_stored_evidence_is_revalidated_on_resume():
    at = _comp(_HEBB, True)
    _pass_hebb(at)
    key = _keys()[0]
    stored = _stored(key)
    stored["gate_evidence"]["m2_hebb"]["answers"]["w12"] = 123.0
    stored["validated"] = True
    stored["current_stage"] = J.STAGE_BASELINE
    _store(key, stored)
    fresh = _comp(_HEBB, True)
    assert fresh.session_state["_complete"] is False


def test_other_arcs_artifact_keys_are_never_touched_by_arc2():
    at = _comp(_HEBB, True)
    _pass_hebb(at)
    assert not [k for k in kit.SHARED_BACKEND._data if "aster_cognitive_system" in k or "cc1_feedforward_model_card" in k]
    assert all(json.loads(kit.SHARED_BACKEND._data[k])["course_id"] == "cognitive_computing" for k in _keys())


def test_arc2_does_not_read_other_arcs_artifacts():
    """An Arc 1 model card in storage never appears in, or alters, the Arc 2 journal."""
    from core import persistence as p
    p.save_course_artifact(kit.SHARED_BACKEND, "cognitive_computing", "cc1_feedforward_model_card", {"artifact_kind": "cc1_feedforward_model_card", "schema_version": 1})
    at = _comp(_HEBB, True)
    _pass_hebb(at)
    assert _stored(_keys()[0])["artifact_kind"] == J.KIND and "model" not in _stored(_keys()[0])


def test_a_configuration_change_in_a_session_forgets_the_old_passes():
    at = kit.new_component("cc2_handover_lab", {"mode": "comparison", "view": "configure", "instance_id": "t_cfg"}, durable=True)
    at.selectbox(key="t_cfg__set").set_value("alpha_beta").run()
    at.selectbox(key="t_cfg__sched").set_value("forward").run()
    at.button(key="t_cfg__use").click().run()
    assert at.session_state["_complete"] is True
    stored = _stored(_keys()[0])
    assert stored["hopfield_experiment"]["memory_set"] == "alpha_beta" and stored["hopfield_experiment"]["update_schedule"] == "forward"


# --- widget-key hygiene -----------------------------------------------------------------------------------------------------------------------------------------------

def test_transfer_panel_widget_keys_never_collide_with_the_gate_fields():
    """Regression for the Arc 1 import-panel defect (found in a real browser): the panel's keys must not reuse a gate's own field keys."""
    src = (pathlib.Path(__file__).parent / "cc2_handover_lab.py").read_text(encoding="utf-8")
    panel = src[src.index("def artifact_panel"):src.index("# --- views")]
    panel_names = set(re.findall(r'_k\(iid, "(\w+)"\)', panel))
    gate_names = {f.id for g in G.GATES.values() for f in g.fields} | {"check", "edit", "worked"}
    assert panel_names and all(n.startswith("xfer_") for n in panel_names) and not (panel_names & gate_names)


def test_session_state_keys_are_namespaced():
    from components.cognitive_computing import cc2_state
    for name in ("_STORE", "_HYDRATED", "_SNAPSHOT", "_DURABLE", "_ATTEMPTS", "_INSTANCE_GATE", "_PASSED", "_OBS", "_DONE", "_PENDING"):
        assert getattr(cc2_state, name).lstrip("_").startswith("cc2_")
