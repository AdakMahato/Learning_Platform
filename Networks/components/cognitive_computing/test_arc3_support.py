"""Test-support code for Arc 3 (never imported by the learner-facing app). It is named test_arc3_support so the Arc 0 package-hygiene scan treats it as test
code, like the test files. AppTest drivers perform the genuine interaction each Arc 3 stage asks for, using real widget events, plus a complete notebook built
from the independent oracle's hand-written gate sheets. Reuses the generic AppTest helpers of the Arc 0 test kit without modifying it."""

from __future__ import annotations

from streamlit.testing.v1 import AppTest

from components.cognitive_computing import cc3_gates as G
from components.cognitive_computing import cc3_notebook as J
from components.cognitive_computing import cc3_reference as ref
from components.cognitive_computing.aster_testkit import (  # noqa: F401  (re-exported for the tests)
    SHARED_BACKEND, click_next, goto, new_component, new_mission, next_is_disabled, stage_index)
from core.mission_loader import load_mission


def build_complete_notebook() -> dict:
    """Drive the pure notebook API through the whole arc with the hand-written sheets."""
    nb = J.default_notebook()
    nb, err = J.record_order_pair(nb, ref.SHEET_PAIR)
    assert err is None
    for gid in G.GATES:
        nb, res = J.record_gate(nb, gid, ref.GATE_SHEETS[gid])
        assert res["passed"], (gid, res)
    return nb


def field_kind(gate_id: str, fid: str) -> str:
    for f in G.gate_fields(G.GATES[gate_id], None):
        if f.id == fid:
            return f.kind
    raise KeyError((gate_id, fid))


def fill_gate(at: AppTest, iid: str, gate_id: str, answers: dict, submit: bool = True) -> AppTest:
    for fid, value in answers.items():
        kind = field_kind(gate_id, fid)
        key = f"{iid}__{fid}"
        if kind == "single":
            at.radio(key=key).set_value(value)
        elif kind == "multi":
            at.multiselect(key=key).set_value(list(value))
        elif kind == "number":
            at.number_input(key=key).set_value(float(value))
    at.run()
    if submit:
        at.button(key=f"{iid}__check").click().run()
    return at


def _sheet(gate_id: str) -> dict:
    return ref.GATE_SHEETS[gate_id]


def _sl(at: AppTest, key: str, *values) -> None:
    for v in values:
        at.select_slider(key=key).set_value(v).run()


def _slide(at: AppTest, key: str, *values) -> None:
    for v in values:
        at.slider(key=key).set_value(v).run()


def _radio(at: AppTest, key: str, *values) -> None:
    for v in values:
        at.radio(key=key).set_value(v).run()


GATE_VIEWS = {
    ("incident", "predict"): "m1_predict", ("incident", "why"): "m1_why", ("incident", "context"): "m1_context", ("incident", "loop"): "m1_loop", ("incident", "transfer"): "m1_transfer",
    ("incident", "reflect"): "m1_reflect", ("architecture", "feedforward"): "m2_ff", ("architecture", "build"): "m2_build", ("architecture", "handoff"): "m2_handoff",
    ("architecture", "terms"): "m2_terms", ("architecture", "dims"): "m2_dims", ("architecture", "lanes"): "m2_lanes", ("architecture", "weight_state"): "m2_weight_state",
    ("architecture", "mechanism"): "m2_mech", ("calculation", "contract"): "m3_ack", ("calculation", "terms"): "m3_terms", ("calculation", "step1_z"): "m3_step1_z",
    ("calculation", "step1_h"): "m3_step1_h", ("calculation", "step2_rec"): "m3_step2_rec", ("calculation", "step2_h"): "m3_step2_h", ("calculation", "output"): "m3_out",
    ("calculation", "trace"): "m3_trace", ("order", "predict"): "m4_predict", ("order", "compare"): "m4_compare", ("order", "cause"): "m4_cause", ("order", "transfer"): "m4_transfer",
    ("recurrence", "decay"): "m5_decay", ("recurrence", "step"): "m5_step", ("recurrence", "sensitivity"): "m5_sens", ("recurrence", "claim"): "m5_claim", ("recurrence", "limits"): "m5_limit",
    ("boundary", "define"): "m6_boundary", ("boundary", "reset"): "m6_reset", ("boundary", "compare"): "m6_compare", ("boundary", "policy"): "m6_policy", ("boundary", "leak"): "m6_leak",
    ("boundary", "repair"): "m6_repair", ("vector", "dims"): "m7_dims", ("vector", "step"): "m7_step", ("vector", "contrast"): "m7_contrast", ("vector", "limits"): "m7_limits",
    ("vector", "claims"): "m7_claims", ("capstone", "request"): "m8_ack", ("capstone", "define"): "m8_define", ("capstone", "predict"): "m8_predict", ("capstone", "trace"): "m8_trace",
    ("capstone", "boundary"): "m8_boundary", ("capstone", "limits"): "m8_limit", ("capstone", "next"): "m8_next", ("capstone", "commit"): "m8_commit",
}


def _solve_explore(at: AppTest, iid: str, mode: str, view: str) -> None:
    key = (mode, view)
    if key == ("incident", "opener"):
        _radio(at, f"{iid}__a", 3)
        _radio(at, f"{iid}__b", 3)
    elif key == ("incident", "inspect"):
        _sl(at, f"{iid}__t", 1, 2)
        _radio(at, f"{iid}__which", "B (after cooling)")
        _sl(at, f"{iid}__t", 2)
    elif key == ("order", "pair"):
        at.selectbox(key=f"{iid}__pid").set_value(ref.SHEET_PAIR).run()
        at.button(key=f"{iid}__use").click().run()
    elif key in (("order", "run_a"), ("order", "run_b")):
        _sl(at, f"{iid}__t", 2)
    elif key == ("order", "permute"):
        for i in (1, 2, 3):
            at.selectbox(key=f"{iid}__perm").select_index(i).run()
    elif key == ("recurrence", "setup"):
        _sl(at, f"{iid}__h0", 0.5, 0.2)
    elif key == ("recurrence", "vary"):
        _slide(at, f"{iid}__w", 0.1, 0.2, 0.3)
    elif key == ("recurrence", "compare"):
        for ws in ([0.5], [0.9], [1.2]):
            at.multiselect(key=f"{iid}__ws").set_value(ws).run()
    elif key == ("boundary", "run_a"):
        _sl(at, f"{iid}__t", 2)
    elif key == ("boundary", "carry"):
        at.checkbox(key=f"{iid}__show").set_value(True).run()
    elif key == ("vector", "load"):
        at.checkbox(key=f"{iid}__ack").set_value(True).run()
    elif key == ("vector", "heatmap"):
        _sl(at, f"{iid}__t", 2)
        _sl(at, f"{iid}__u", 2)
        _sl(at, f"{iid}__t", 3)
    elif key == ("vector", "linked"):
        _sl(at, f"{iid}__t", 2, 3)
    else:
        raise AssertionError(key)


def solve_stage(at: AppTest, iid: str, cfg: dict) -> None:
    mode, view = cfg.get("mode"), cfg.get("view")
    if (mode, view) in GATE_VIEWS:
        gid = GATE_VIEWS[(mode, view)]
        fill_gate(at, iid, gid, _sheet(gid))
    else:
        _solve_explore(at, iid, mode, view)


def solve_current_stage(at: AppTest, mid: str) -> dict:
    idx = stage_index(at, mid)
    stage = load_mission("cognitive_computing", mid).stages[idx]
    if stage["type"] == "visualization":
        solve_stage(at, f"{mid}_{idx}", stage.get("config", {}))
    return stage


def play_mission(at: AppTest, mid: str, observe=None) -> list[dict]:
    """Play every stage of a mission through the real Mission Engine, pressing Next only when the engine enables it."""
    stages = load_mission("cognitive_computing", mid).stages
    played = []
    for idx, stage in enumerate(stages):
        assert stage_index(at, mid) == idx, (mid, idx, stage_index(at, mid))
        assert not at.exception, (mid, idx, [e.message for e in at.exception])
        if stage["type"] == "completion":
            played.append(stage)
            break
        if observe:
            observe(at, mid, idx, stage)
        solve_current_stage(at, mid)
        assert not at.exception, (mid, idx, [e.message for e in at.exception])
        click_next(at, mid)
        played.append(stage)
    return played
