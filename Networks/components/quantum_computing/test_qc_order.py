"""Ordering control (QC0-M1-S2, QC0-M3-S6, QC0-M8 chain): pure state transitions, partial/boundary behaviour and the AppTest journey."""
import pathlib
import sys

from streamlit.testing.v1 import AppTest

from components.quantum_computing import qc_content, qc_order
from components.quantum_computing.qc_test_support import place_order

ROOT = pathlib.Path(__file__).resolve().parents[2]


def _app(mid):
    code = f"import sys; sys.path.insert(0, r'{ROOT}')\nfrom components.quantum_computing.qc_stage_ui import render_mission\nrender_mission('{mid}')"
    return AppTest.from_string(code, default_timeout=120).run()


def test_pure_transitions():
    assert qc_order.apply_place([], "a") == (["a"], "Placed at position 1 of the order.")
    assert qc_order.apply_place(["a"], "a")[0] == ["a"]                          # no duplicates
    assert qc_order.apply_place(["a"], None)[0] == ["a"]
    assert qc_order.apply_move(["a", "b", "c"], "b", -1)[0] == ["b", "a", "c"]
    assert qc_order.apply_move(["a", "b", "c"], "b", +1)[0] == ["a", "c", "b"]
    assert qc_order.apply_move(["a", "b"], "a", -1)[0] == ["a", "b"]             # first cannot move up
    assert qc_order.apply_move(["a", "b"], "b", +1)[0] == ["a", "b"]             # last cannot move down
    assert qc_order.apply_move(["a", "b"], None, +1)[0] == ["a", "b"]
    assert qc_order.apply_remove(["a", "b"], "a")[0] == ["b"]
    assert qc_order.apply_remove(["a", "b"], "z")[0] == ["a", "b"]


def test_s2_partial_order_cannot_submit_then_full_wrong_and_right():
    at = _app("QC0-M1")
    sid, gk = "QC0-M1-S2", qc_content.load_mission("QC0-M1")["stages"][1]["gate"]["key"]
    key = f"qc_{sid}_order"
    sub = lambda: next(b for b in at.button if b.key == f"qc_{sid}_submit")
    assert sub().disabled
    place_order(at, key, gk[:3])
    assert sub().disabled                                                      # partial order: Submit stays disabled
    place_order(at, key, gk)
    assert not sub().disabled and at.session_state[key] == gk
    # boundaries: first card cannot move up; last cannot move down
    at.radio(key=key + "_sel").set_value(gk[0]).run()
    assert next(b for b in at.button if b.key == key + "_up").disabled and not next(b for b in at.button if b.key == key + "_down").disabled
    at.radio(key=key + "_sel").set_value(gk[-1]).run()
    assert next(b for b in at.button if b.key == key + "_down").disabled
    sub().click().run()
    assert at.session_state["qc_evidence"][sid] is True
    next(b for b in at.button if b.key == f"qc_{sid}_reset").click().run()
    assert (key not in at.session_state or at.session_state[key] == []) and sid not in at.session_state["qc_evidence"]


def test_move_up_changes_the_arrangement_and_wrong_order_fails():
    at = _app("QC0-M1")
    sid = "QC0-M1-S2"
    gk = qc_content.load_mission("QC0-M1")["stages"][1]["gate"]["key"]
    key = f"qc_{sid}_order"
    place_order(at, key, gk)
    at.radio(key=key + "_sel").set_value(gk[3]).run()
    next(b for b in at.button if b.key == key + "_up").click().run()
    assert at.session_state[key][2] == gk[3] and at.session_state[key][3] == gk[2]
    next(b for b in at.button if b.key == f"qc_{sid}_submit").click().run()
    assert "qc_evidence" not in at.session_state or sid not in at.session_state["qc_evidence"]
    assert at.session_state["qc_attempts"][sid].last.passed is False


def test_both_ordering_stages_use_the_new_control_not_a_multiselect():
    for mid in ("QC0-M1", "QC0-M3"):
        at = _app(mid)
        assert len(at.multiselect) == 0
        assert any(r.key.endswith("_order_next") for r in at.radio)
