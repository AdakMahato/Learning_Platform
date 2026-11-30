"""QC0-M1 content, grader and AppTest checks."""
import pathlib
from fractions import Fraction

import pytest
from streamlit.testing.v1 import AppTest

from components.quantum_computing import qc_content, qc_gate, qc_models
from components.quantum_computing.qc_test_support import place_order

ROOT = pathlib.Path(__file__).resolve().parents[2]
M = qc_content.load_mission("QC0-M1")
S = {s["id"]: s for s in M["stages"]}


def test_six_stages_classes_match_contract():
    assert [s["id"] for s in M["stages"]] == [f"QC0-M1-S{i}" for i in range(1, 7)]
    assert {k: v["cls"] for k, v in S.items()} == {"QC0-M1-S1": "F", "QC0-M1-S2": "G", "QC0-M1-S3": "F", "QC0-M1-S4": "F", "QC0-M1-S5": "G", "QC0-M1-S6": "G"}


def test_search_toy_numbers():
    m = qc_models.classical_scan(4)
    assert m["mean"] == Fraction(5, 2) and m["worst"] == 4
    assert sum(range(1, 5)) / 4 == float(m["mean"])
    with pytest.raises(ValueError):
        qc_models.classical_scan(0)


def test_order_gate():
    g = {**S["QC0-M1-S2"]["gate"], "id": "x"}
    key = g["key"]
    assert qc_gate.grade(g, key).passed
    bad = list(key)
    bad[4], bad[5] = bad[5], bad[4]
    r = qc_gate.grade(g, bad)
    assert not r.passed and r.failed == ("measurement",)
    assert not qc_gate.grade(g, key[:-1] + [key[0]]).passed


def test_evidence_gate_rules():
    g = {**S["QC0-M1-S5"]["gate"], "id": "x"}
    assert qc_gate.grade(g, ["baseline", "quality"]).passed
    assert qc_gate.grade(g, ["runtime", "scaling", "baseline"]).passed
    assert not qc_gate.grade(g, ["baseline"]).passed
    r = qc_gate.grade(g, ["baseline", "quality", "hardware_brand"])
    assert not r.passed and "hardware_brand" in r.failed
    with pytest.raises(qc_gate.GateSpecError):
        qc_gate.grade(g, ["nonsense"])


def test_classify_gate():
    g = {**S["QC0-M1-S6"]["gate"], "id": "x"}
    assert qc_gate.grade(g, dict(g["key"])).passed
    wrong = dict(g["key"])
    wrong["baseline"] = "component"
    r = qc_gate.grade(g, wrong)
    assert not r.passed and r.failed == ("baseline",)
    assert not qc_gate.grade(g, {}).passed


def test_hints_and_reveal_semantics():
    att = qc_gate.GateAttempts({**S["QC0-M1-S6"]["gate"], "id": "x"})
    assert not att.can_reveal() and not att.reveal() and att.hints_visible() == []
    att.submit({})
    assert len(att.hints_visible()) == 1
    att.submit({})
    assert len(att.hints_visible()) == 2
    assert att.reveal() and not att.passed
    att.submit(dict(att.gate["key"]))
    assert att.passed


def test_validation_rejects_placeholders():
    bad = {"mission": {"id": "QC0-M1"}, "stages": [{"id": "QC0-M1-S1", "cls": "F", "title": "t", "teaching": " ", "interaction": {"kind": "predict"}}]}
    with pytest.raises(qc_content.ContentError):
        qc_content.validate_mission(bad, "QC0-M1")


def _app():
    code = f"import sys; sys.path.insert(0, r'{ROOT}')\nfrom components.quantum_computing.qc_stage_ui import render_mission\nrender_mission('QC0-M1')"
    return AppTest.from_string(code, default_timeout=60).run()


def test_exploration_changes_model_but_grants_nothing():
    at = _app()
    assert not at.exception
    at.slider(key="qc_QC0-M1-S3_n").set_value(9).run()
    assert at.metric[0].value == "5" and at.metric[1].value == "9"
    assert not at.session_state["qc_evidence"] if "qc_evidence" in at.session_state else True


def test_order_gate_end_to_end_in_app():
    at = _app()
    place_order(at, "qc_QC0-M1-S2_order", list(S["QC0-M1-S2"]["gate"]["key"]))
    next(b for b in at.button if b.key == "qc_QC0-M1-S2_submit").click().run()
    assert at.session_state["qc_evidence"]["QC0-M1-S2"] is True
    next(b for b in at.button if b.key == "qc_QC0-M1-S2_reset").click().run()
    assert "QC0-M1-S2" not in at.session_state["qc_evidence"]
