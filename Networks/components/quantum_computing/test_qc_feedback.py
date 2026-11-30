"""Specific-wrong-value diagnostics for numeric gates (independent expectations)."""
import pytest
from components.quantum_computing import qc_gate


def d(key, ans, **kw):
    return qc_gate.diagnose_numeric({"kind": "numeric", "key": key, **kw}, ans)


def test_sign_error():
    assert "sign" in d({"x": 0.5}, {"x": -0.5})["x"]
    assert "sign" in d({"im": -4}, {"im": 4})["im"]


def test_square_and_root_confusion():
    assert "square of" in d({"mod": 5}, {"mod": 25})["mod"] or "square root" in d({"mod": 5}, {"mod": 25})["mod"]
    assert "square" in d({"modsq": 25}, {"modsq": 5})["modsq"]                 # gave the root where the square is wanted


def test_complement_and_factor_two_and_half():
    assert "complement" in d({"p": 0.36}, {"p": 0.64})["p"]
    assert "twice" in d({"p": 0.3}, {"p": 0.6})["p"] or "complement" in d({"p": 0.3}, {"p": 0.6})["p"]
    assert "half" in d({"n": 1.4}, {"n": 0.7})["n"]


def test_swap_between_fields_and_probability_for_count():
    assert "different field" in d({"a": 0.75, "b": 0.25}, {"a": 0.25, "b": 0.75})["a"]
    assert "multiply by N" in d({"e0": 75}, {"e0": 0.75})["e0"]


def test_rounding_slip_and_no_message_for_correct_or_garbage():
    assert "rounding" in d({"x": 1.0}, {"x": 1.001})["x"]
    assert d({"x": 0.75}, {"x": 0.75}) == {} and d({"x": 0.75}, {"x": "abc"}) == {} and d({"x": 0.75}, {"x": float("nan")}) == {}


def test_diagnostics_never_echo_the_key():
    msgs = d({"p": 0.36, "q": 0.64}, {"p": 0.64, "q": 0.36})
    assert all("0.36" not in m and "0.64" not in m for m in msgs.values())


def test_absolute_mode_respected():
    assert d({"sd": 13.693}, {"sd": 13.6935}, tol=1e-3, mode="absolute") == {}


# ---- item-level echo feedback in the real UI ---------------------------------------------------------------------------
import pathlib
from streamlit.testing.v1 import AppTest

_ROOT = pathlib.Path(__file__).resolve().parents[2]


def _app(mid):
    code = f"import sys; sys.path.insert(0, r'{_ROOT}')\nfrom components.quantum_computing.qc_stage_ui import render_mission\nrender_mission('{mid}')"
    return AppTest.from_string(code, default_timeout=90).run()


def test_classify_gate_without_authored_map_names_the_misplaced_item_and_its_category():
    at = _app("QC3-M5")
    sid = "QC3-M5-S1"
    at.radio(key=f"qc_{sid}_ev_plus").set_value("neg")           # |+> placed under the wrong eigenvalue
    at.radio(key=f"qc_{sid}_ev_minus").set_value("pos")
    at.run()
    next(b for b in at.button if b.key == f"qc_{sid}_submit").click().run()
    texts = [w.value for w in at.warning]
    assert any('"|+>" is placed under' in t and "X v = -v" in t for t in texts)
    assert not any("X v = +v" in t and "|+>" in t and "correct" in t.lower() for t in texts)    # does not announce the right category


def test_multiselect_gate_names_a_wrongly_selected_option():
    at = _app("QC0-M7")
    sid = "QC0-M7-S5"
    for k in ("seed", "backend", "version", "shots"):
        at.checkbox(key=f"qc_{sid}_core_{k}").set_value(True)
    at.checkbox(key=f"qc_{sid}_core_chart").set_value(True)         # a decoy: the chart IS reported
    at.checkbox(key=f"qc_{sid}_extra_timing").set_value(True)
    at.run()
    next(b for b in at.button if b.key == f"qc_{sid}_submit").click().run()
    assert any('"Headline chart" is selected' in w.value for w in at.warning)
