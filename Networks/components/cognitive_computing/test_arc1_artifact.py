"""Arc 1 model-card tests: schema, sanitising import, recomputed trust, round trips, and headless persistence through the generic
course-artifact API (in-memory backend only - real browser storage is not exercised here)."""

from __future__ import annotations

import copy
import json

import pytest

from components.cognitive_computing import aster_blueprint as arc0_bp
from components.cognitive_computing import cc1_ffn_card as C
from components.cognitive_computing import cc1_ffn_gates as G
from components.cognitive_computing import cc1_ffn_model as m
from components.cognitive_computing import cc1_ffn_reference as ref
from components.cognitive_computing import cc1_testkit as kit

FULL = kit.build_complete_card()


def _roundtrip(card):
    return C.parse_import(C.export_json(card))


@pytest.fixture(autouse=True)
def _fresh_backend():
    """The stand-in browser storage is shared by every AppTest session in the process; start each test from an empty one."""
    kit.SHARED_BACKEND.reset()
    yield


# --- schema --------------------------------------------------------------------------------------------------------------------------------------------

def test_default_card_shape_and_separate_artifact_key():
    c = C.default_card()
    assert (c["artifact_kind"], c["schema_version"], c["course_id"], c["arc"]) == ("cc1_feedforward_model_card", 1, "cognitive_computing", "CC1")
    assert c["model"]["architecture"] == [2, 2, 1] and c["model"]["parameter_source"] == "explicit_demo_parameters" and c["model"]["decision_threshold"] == 0.5
    assert c["model"]["weights"] == {"W1": [[1.0, 1.0], [1.0, -1.0]], "b1": [-0.8, 0.2], "W2": [[1.2, 0.5]], "b2": [-0.4]}
    assert c["interpretation"]["score_is_calibrated_probability"] is False and c["current_stage"] == "cc1_in_progress"
    assert C.ARTIFACT_KEY != arc0_bp.ARTIFACT_KEY and C.KIND != arc0_bp.ARTIFACT_KIND                    # Arc 0's Blueprint schema is untouched and separate
    assert json.loads(json.dumps(c)) == c                                                        # JSON-safe


def test_complete_card_has_all_checks_and_handover_stage():
    assert all(C.arc_checks(FULL).values()) and len(C.arc_checks(FULL)) == 8
    assert FULL["current_stage"] == "cc1_handover" and FULL["xor_evidence"] == {"four_rows_checked": True, "linear_limitation_explained": True}
    assert FULL["interpretation"]["limitations"] == ["hand_set", "synthetic_features"] and FULL["interpretation"]["next_experiment"] == "heldout_eval"
    assert set(FULL["gate_evidence"]) == set(G.GATES)


def test_card_stores_no_figures_traces_or_flags():
    blob = C.export_json(FULL)
    for forbidden in ("plotly", "figure", "validated", "trace", "heatmap", "z_surface"):
        assert forbidden not in blob.lower(), forbidden
    assert len(blob) < 20_000


# --- trust model: everything is recomputed -------------------------------------------------------------------------------------------------------

def test_forged_flags_and_stage_are_ignored():
    forged = C.default_card()
    forged.update({"validated": True, "current_stage": "cc1_handover", "checks": {"all": True}})
    res = C.parse_import(json.dumps(forged))
    assert res["ok"] and res["artifact"]["current_stage"] == "cc1_in_progress" and not any(C.arc_checks(res["artifact"]).values())
    assert any("unknown" in w for w in res["warnings"])


def test_wrong_stored_answers_do_not_validate_a_gate():
    raw = copy.deepcopy(FULL)
    raw["gate_evidence"]["m5_indep"]["answers"]["s"] = 0.99
    card, _ = C.normalize(raw)
    assert not C.gate_passed(card, "m5_indep") and not all(C.arc_checks(card).values())
    # the dossier gate and the stage collapse with it
    assert card["current_stage"] == "cc1_in_progress"


def test_gate_with_missing_evidence_is_not_passed():
    card = C.default_card()
    assert not any(C.gate_passed(card, g) for g in G.GATES)


def test_record_gate_only_stores_on_a_pass():
    card = C.default_card()
    bad, res = C.record_gate(card, "m1_hand", {**ref.GATE_SHEETS["m1_hand"], "z": 9.0})
    assert not res["passed"] and bad is card and "m1_hand" not in bad["gate_evidence"]
    good, res = C.record_gate(card, "m1_hand", ref.GATE_SHEETS["m1_hand"])
    assert res["passed"] and C.gate_passed(good, "m1_hand") and "m1_hand" not in card["gate_evidence"]       # input card untouched


def test_save_gate_requires_all_earlier_evidence():
    card = C.default_card()
    res = G.check_gate("m8_save", ref.GATE_SHEETS["m8_save"], card)
    assert not res["passed"] and any("earlier evidence" in msg for msg in res["messages"])
    res = G.check_gate("m8_dossier", ref.GATE_SHEETS["m8_dossier"], card)
    assert not res["passed"] and any("cannot be confirmed" in msg for msg in res["messages"])


def test_new_experiment_invalidates_the_old_experiment_evidence():
    assert C.gate_passed(FULL, "m6_record")
    card, err = C.record_experiment(FULL, "b2[1]", 0.0, ["FFN-P1", "FFN-P2"], "increase")
    assert err is None and not C.gate_passed(card, "m6_record") and not all(C.arc_checks(card).values()) and card["current_stage"] == "cc1_in_progress"
    assert len(card["experiments"]) == 2


def test_experiment_validation():
    c = C.default_card()
    for args in (("W1[1,1]", 1.0, ["FFN-P1", "FFN-P2"]),              # no change from the baseline
                 ("W1[1,1]", 1.6, ["FFN-P1"]),                        # only one input
                 ("W9[1,1]", 1.6, ["FFN-P1", "FFN-P2"]),              # unknown parameter
                 ("W1[1,1]", 9.0, ["FFN-P1", "FFN-P2"]),              # out of range
                 ("W1[1,1]", float("nan"), ["FFN-P1", "FFN-P2"]),
                 ("W1[1,1]", 1.6, ["FFN-P1", "NOPE"])):
        card, err = C.record_experiment(c, *args)
        assert err and card is c, args
    cur = c
    for i in range(7):
        cur, err = C.record_experiment(cur, "b1[1]", -0.7 + 0.05 * i, ["FFN-P1", "FFN-P2"], None)
        assert err is None
    assert len(cur["experiments"]) == C.MAX_EXPERIMENTS


def test_experiment_results_are_recomputed_not_trusted():
    raw = copy.deepcopy(FULL)
    raw["experiments"][0]["results"] = [{"input": "FFN-P1", "before": 9.9, "after": 9.9}]
    raw["experiments"][0]["observation"] = "unchanged_all"
    card, _ = C.normalize(raw)
    r = card["experiments"][0]
    assert r["observation"] == "changed_all" and all(0 < x["before"] < 1 and 0 < x["after"] < 1 for x in r["results"])


# --- import rejection --------------------------------------------------------------------------------------------------------------------------------

def _mutated(**changes):
    c = copy.deepcopy(FULL)
    for k, v in changes.items():
        c[k] = v
    return json.dumps(c)


@pytest.mark.parametrize("raw,needle", [
    (_mutated(artifact_kind="aster_cognitive_system_blueprint"), "kind"),
    (_mutated(course_id="machine_learning"), "different course"),
    (_mutated(schema_version=2), "schema"),
    (_mutated(schema_version=0), "schema"),
    (_mutated(model={}), "model"),
    ("[]", "object"),
    ("not json at all", ""),
    ('{"artifact_kind": "cc1_feedforward_model_card", "schema_version": NaN}', "non-finite"),
    (b"\xff\xfe\x00", ""),
])
def test_import_rejects_bad_files(raw, needle):
    res = C.parse_import(raw)
    assert not res["ok"] and res["artifact"] is None and res["errors"], raw
    assert needle in res["errors"][0]


def _with_weights(**w):
    c = copy.deepcopy(FULL)
    c["model"]["weights"].update(w)
    return json.dumps(c)


@pytest.mark.parametrize("raw", [
    _with_weights(W1=[[1.0, 1.0, 1.0], [1.0, -1.0, 0.0]]),             # wrong columns
    _with_weights(W1=[[1.0, 1.0], [1.0]]),                              # ragged
    _with_weights(b1=[-0.8]),                                           # wrong bias length
    _with_weights(W2=[[1.2, 0.5], [0.1, 0.1]]),                         # wrong rows for a single output
    _with_weights(b2=[-0.4, 0.1]),
    _with_weights(W1=[[1.0, "x"], [1.0, -1.0]]),
    _with_weights(W1=[[9.0, 1.0], [1.0, -1.0]]),                        # shape-valid but not the canonical network
    _with_weights(b1=[-0.8, 0.2000001]),
])
def test_import_rejects_malformed_or_noncanonical_models(raw):
    assert not C.parse_import(raw)["ok"]


def test_import_rejects_infinity_and_oversize():
    assert not C.parse_import(C.export_json(FULL).replace('"W1": [', '"W1": [Infinity,', 1))["ok"]
    big = copy.deepcopy(FULL)
    big["padding"] = "x" * 250_000
    res = C.parse_import(json.dumps(big))
    assert not res["ok"] and "too large" in res["errors"][0]


def test_import_sanitises_evidence():
    raw = copy.deepcopy(FULL)
    raw["gate_evidence"]["not_a_gate"] = {"answers": {"x": 1}}
    raw["gate_evidence"]["m1_hand"]["answers"]["evil"] = "<script>"
    raw["gate_evidence"]["m1_hand"]["answers"]["c1"] = "9" * 5000
    raw["experiments"].append({"parameter": "W1[1,1]", "value": "high", "inputs": ["FFN-P1", "FFN-P2"]})
    card, warnings = C.normalize(raw)
    assert "not_a_gate" not in card["gate_evidence"] and "evil" not in card["gate_evidence"]["m1_hand"]["answers"]
    assert len(card["gate_evidence"]["m1_hand"]["answers"]["c1"]) <= 200 and len(card["experiments"]) == 1 and warnings


def test_export_import_round_trip_is_stable():
    res = _roundtrip(FULL)
    assert res["ok"] and res["artifact"] == FULL
    assert res["preview"] == {"gates_validated": len(G.GATES), "gates_total": len(G.GATES), "experiments": 1, "checks_passed": 8, "checks_total": 8, "stage": "cc1_handover"}
    assert _roundtrip(res["artifact"])["artifact"] == FULL
    d = _roundtrip(C.default_card())
    assert d["ok"] and d["preview"]["gates_validated"] == 0


# --- headless persistence through the generic artifact API -----------------------------------------------------------------------------------------

def _stored(key):
    """The stored card inside the generic artifact envelope ({schema_version, course_id, artifact_key, data})."""
    return json.loads(kit.SHARED_BACKEND._data[key])["data"]


def _store(key, card):
    env = json.loads(kit.SHARED_BACKEND._data[key])
    env["data"] = card
    kit.SHARED_BACKEND._data[key] = json.dumps(env)


def _backend_keys():
    return [k for k in kit.SHARED_BACKEND._data if "cc1_feedforward_model_card" in k]


def _pass_m1_hand(at, iid="t_hand"):
    return kit.fill_gate(at, iid, "m1_hand", ref.GATE_SHEETS["m1_hand"])


def _comp(cfg, durable):
    return kit.new_component("cc1_neuron_lab", cfg, durable=durable)


_HAND = {"mode": "single_neuron", "view": "hand", "instance_id": "t_hand"}


def test_gate_pass_is_saved_once_and_resumes_in_a_new_session():
    kit.SHARED_BACKEND.reset()
    at = _comp(_HAND, True)
    assert at.session_state["_complete"] is False
    _pass_m1_hand(at)
    assert at.session_state["_complete"] is True and len(_backend_keys()) == 1
    writes = len(kit.SHARED_BACKEND.writes)
    at.run()
    at.run()
    assert len(kit.SHARED_BACKEND.writes) == writes                   # re-running writes nothing: save only on change
    stored = _stored(_backend_keys()[0])
    assert "m1_hand" in stored["gate_evidence"] and stored["gate_evidence"]["m1_hand"]["answers"]["z"] == 0.5
    fresh = _comp(_HAND, True)                                         # a "new session" sharing only the stored artifact
    assert fresh.session_state["_complete"] is True                    # evidence re-validates -> stage not blocked
    assert fresh.number_input(key="t_hand__z").value == 0.5            # the saved answers are shown again


def test_non_durable_backend_never_writes():
    kit.SHARED_BACKEND.reset()
    at = _comp(_HAND, False)
    _pass_m1_hand(at)
    assert at.session_state["_complete"] is True and kit.SHARED_BACKEND._data == {} and kit.SHARED_BACKEND.writes == []


def test_corrupted_stored_artifact_does_not_block_or_get_overwritten():
    kit.SHARED_BACKEND.reset()
    at = _comp(_HAND, True)
    _pass_m1_hand(at)
    key = _backend_keys()[0]
    kit.SHARED_BACKEND._data[key] = "{not valid json"
    fresh = _comp(_HAND, True)
    assert not fresh.exception and fresh.session_state["_complete"] is False
    assert kit.SHARED_BACKEND._data[key] == "{not valid json"          # not overwritten until the learner makes a change
    _pass_m1_hand(fresh)
    assert _stored(key)["gate_evidence"]["m1_hand"]


def test_tampered_stored_evidence_is_revalidated_on_resume():
    kit.SHARED_BACKEND.reset()
    at = _comp(_HAND, True)
    _pass_m1_hand(at)
    key = _backend_keys()[0]
    stored = _stored(key)
    stored["gate_evidence"]["m1_hand"]["answers"]["z"] = 123.0
    stored["validated"] = True
    _store(key, stored)
    fresh = _comp(_HAND, True)
    assert fresh.session_state["_complete"] is False


def test_arc0_artifact_key_is_never_touched_by_arc1():
    kit.SHARED_BACKEND.reset()
    at = _comp(_HAND, True)
    _pass_m1_hand(at)
    assert not [k for k in kit.SHARED_BACKEND._data if "aster_cognitive_system" in k]


def test_a_custom_check_failure_blocks_a_gate_even_when_every_field_is_right(monkeypatch):
    from components.cognitive_computing.aster_gates import O
    probe = G.Gate("probe", "CC1-MX", "probe", "p", (G.one("a", "A", O(("y", "y"), ("n", "n")), "y"),),
                   custom=lambda answers, card: {"ok": False, "fields": {}, "messages": ["blocked by the custom check"]})
    monkeypatch.setitem(G.GATES, "probe", probe)
    res = G.check_gate("probe", {"a": "y"}, C.default_card())
    assert res["fields"]["a"]["state"] == "ok" and not res["passed"] and res["messages"] == ["blocked by the custom check"]
    monkeypatch.setitem(G.GATES, "probe", G.Gate("probe", "CC1-MX", "probe", "p", probe.fields, custom=lambda a, c: {"ok": True, "fields": {}, "messages": []}))
    assert G.check_gate("probe", {"a": "y"}, C.default_card())["passed"]


def test_transfer_panel_widget_keys_never_collide_with_the_dossier_gate_fields():
    """Regression for a defect found in the real browser: the import 'confirm' button reused the dossier gate's own field key."""
    import re
    import pathlib
    src = (pathlib.Path(__file__).parent / "cc1_handover_lab.py").read_text(encoding="utf-8")
    panel = src[src.index("def artifact_panel"):src.index("# --- views")]
    panel_names = set(re.findall(r'_k\(iid, "(\w+)"\)', panel))
    gate_names = {f.id for gid in ("m8_dossier", "m8_save") for f in G.GATES[gid].fields} | {"check", "edit", "worked"}
    assert panel_names and not (panel_names & gate_names), panel_names & gate_names
