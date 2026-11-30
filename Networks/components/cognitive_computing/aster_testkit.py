"""Shared helpers for the Arc 0 tests: scenario construction, a fully-completed Blueprint, and AppTest drivers for the real Mission Engine.
Test-support code only (never imported by the learner-facing app)."""

from __future__ import annotations

import copy
from typing import Any

from components.cognitive_computing import aster_architecture as arch
from components.cognitive_computing import aster_blueprint as bp
from components.cognitive_computing import aster_reference as ref


def make_scenario(*, t07: float, t03: float, smoke: str, load: float, trend: tuple, report: bool, sid: str = "X") -> dict[str, Any]:
    """Build a custom scenario dict in the production schema from plain test inputs (smoke: '0' | '1' | 'unknown')."""
    sm = {"0": {"value": 0, "fresh": True}, "1": {"value": 1, "fresh": True}, "unknown": {"value": None, "fresh": False}}[smoke]
    if trend[0] == "rate":
        tr = {"kind": "stated_rate", "status": "rising", "rate_c_per_min": float(trend[1]), "note": "test"}
    else:
        tr = {"kind": "qualitative", "status": trend[1], "rate_c_per_min": None, "note": "test"}
    return {"id": sid, "title": "custom", "clock_label": None, "decision_clock": None, "t07": t07, "t03": t03,
            "t07_history": ((0, t07),), "t03_history": ((0, t03),), "smoke": sm, "load_kw": load, "trend": tr,
            "report": {"text": "r", "concerning": report, "t": 0}, "later_record": None, "hindsight": None, "t07_placement_verified": None}


def build_complete_blueprint() -> dict[str, Any]:
    """Drive the pure Blueprint API through the whole arc using the hand-written answer sheets."""
    art = bp.default_blueprint()
    for gid in ref.FLOW_ORDER:
        if gid == "m6_save":
            art = bp.set_architecture(art, arch.new_state(ref.STARTER_PIPELINE))
        if gid == "m7_save":
            art = bp.set_policy_runs(art, {}, ["A", "B", "C", "D"])
        art, result = bp.record_gate(art, gid, copy.deepcopy(ref.GATE_SHEETS[gid]))
        assert result["passed"], (gid, result)
    return art


# --- AppTest drivers (real Mission Engine, real registry, real components) ----------------------------------------------------------------------------

from streamlit.testing.v1 import AppTest  # noqa: E402

from components.cognitive_computing import aster_gates as _g  # noqa: E402
from core import persistence as _p  # noqa: E402

class CountingBackend(_p.InMemoryStorageBackend):
    """In-memory stand-in for browser storage that records writes, so tests can prove 'save only when changed'."""

    def __init__(self) -> None:
        super().__init__()
        self.writes: list[str] = []

    def set_item(self, key: str, value: str) -> None:
        self.writes.append(key)
        super().set_item(key, value)

    def reset(self) -> None:
        self._data.clear()
        self.writes.clear()


SHARED_BACKEND = CountingBackend()      # stands in for browser storage across "sessions" (headless tests cannot touch real local storage)


def install_backend(durable: bool = True) -> None:
    """Called from inside an AppTest script: route the generic artifact API to SHARED_BACKEND."""
    from components.cognitive_computing import aster_testkit as kit
    from core import persistence as p
    p.get_session_backend = lambda: (kit.SHARED_BACKEND, durable)


def mission_app() -> None:
    import streamlit as st
    from components.cognitive_computing import aster_testkit as kit
    if st.session_state.get("_durable") is not None:
        kit.install_backend(bool(st.session_state["_durable"]))
    from core.course_context import set_active_course
    from core.course_loader import load_course
    from core.mission_engine import render_mission
    from core.mission_loader import load_mission
    course = load_course("cognitive_computing")
    set_active_course(course)
    render_mission(load_mission("cognitive_computing", st.session_state["_mid"]), course)


def component_app() -> None:
    import streamlit as st
    from components.cognitive_computing import aster_testkit as kit
    if st.session_state.get("_durable") is not None:
        kit.install_backend(bool(st.session_state["_durable"]))
    from components.visualization_registry import is_visualization_complete, render_visualization
    cfg = dict(st.session_state["_cfg"])
    render_visualization(st.session_state["_comp"], cfg)
    st.session_state["_complete"] = is_visualization_complete(st.session_state["_comp"], cfg.get("instance_id", "default"))


def new_component(comp: str, cfg: dict, durable: bool | None = None, timeout: int = 90) -> AppTest:
    at = AppTest.from_function(component_app, default_timeout=timeout)
    at.session_state["_comp"], at.session_state["_cfg"] = comp, cfg
    if durable is not None:
        at.session_state["_durable"] = durable
    return at.run()


def new_mission(mid: str = "CC0-M1", durable: bool | None = None, timeout: int = 120) -> AppTest:
    at = AppTest.from_function(mission_app, default_timeout=timeout)
    at.session_state["_mid"] = mid
    if durable is not None:
        at.session_state["_durable"] = durable
    return at.run()


def goto(at: AppTest, mid: str) -> AppTest:
    at.session_state["_mid"] = mid
    return at.run()


def stage_index(at: AppTest, mid: str) -> int:
    return at.session_state["mission_states"][mid]["stage_index"]


def widget_value(at: AppTest, kind: str, key: str):
    return getattr(at, kind)(key=key)


def fill_gate(at: AppTest, iid: str, gate_id: str, answers: dict, submit: bool = True) -> AppTest:
    """Set a gate's widgets from `answers` (raw option values) and optionally press 'Check my answers'.
    Dynamic gates reveal fields after an earlier answer triggers a rerun, so the form is settled in passes."""
    gate = _g.GATES[gate_id]
    for _ in range(3):
        fields = gate.dynamic(answers) if gate.dynamic else gate.fields
        for f in fields:
            if f.id not in answers:
                continue
            try:
                if f.kind == "single":
                    at.radio(key=f"{iid}__{f.id}").set_value(answers[f.id])
                elif f.kind == "multi":
                    at.multiselect(key=f"{iid}__{f.id}").set_value(list(answers[f.id]))
                elif f.kind == "number":
                    at.number_input(key=f"{iid}__{f.id}").set_value(float(answers[f.id]))
                elif f.kind == "rows":
                    for rid, v in answers[f.id].items():
                        at.selectbox(key=f"{iid}__{f.id}__{rid}").set_value(v)
            except KeyError:
                continue                                  # a dynamic field that has not appeared yet
        at.run()
    if submit:
        at.button(key=f"{iid}__check").click().run()
    return at


def click_next(at: AppTest, mid: str) -> AppTest:
    idx = stage_index(at, mid)
    btn = at.button(key=f"{mid}_{idx}_next")
    assert not btn.disabled, f"Next is disabled on {mid} stage {idx}"
    btn.click().run()
    return at


def next_is_disabled(at: AppTest, mid: str) -> bool:
    return at.button(key=f"{mid}_{stage_index(at, mid)}_next").disabled


# --- a learner-flow "player": performs the genuine interaction each stage asks for ---------------------------------------------------------------------

from components.cognitive_computing import aster_architecture as _arch  # noqa: E402
from components.cognitive_computing import aster_reference as _ref  # noqa: E402
from core.mission_loader import load_mission as _load_mission  # noqa: E402


def _run(at: AppTest) -> AppTest:
    return at.run()


def _solve_incident_room(at, iid, mode, cfg):
    if mode == "incident_header":
        return
    if mode == "incident_overview":
        for sig in ("T07", "T03", "smoke"):
            at.radio(key=f"{iid}__focus").set_value(sig).run()
        at.slider(key=f"{iid}__window").set_value((-5, 1)).run()
    elif mode == "evidence_wall":
        at.multiselect(key=f"{iid}__src").set_value(["sensor", "derived"]).run()
        for tile in ("A-T07", "A-T03", "A-smoke"):
            at.selectbox(key=f"{iid}__sel").set_value(tile)
            at.run()
    elif mode == "hindsight_reveal":
        at.toggle(key=f"{iid}__hind").set_value(True).run()
        fill_gate(at, iid, "m4_reveal", _ref.GATE_SHEETS["m4_reveal"])
    elif mode == "scenario_comparison":
        for f in ("threshold_alert", "requires_investigation"):
            at.radio(key=f"{iid}__filter").set_value(f).run()


def _solve_threshold(at, iid, mode, cfg):
    if mode == "rule_definition":
        for sid in ("B", "A"):
            at.selectbox(key=f"{iid}__scenario").set_value(sid).run()
    else:
        at.slider(key=f"{iid}__tau").set_value(33.0).run()
        fill_gate(at, f"{iid}_boundary", "m3_boundary", _ref.GATE_SHEETS["m3_boundary"])


def _solve_architecture(at, iid, mode, cfg):
    if mode == "component_tray":
        for cid in ("sources", "signal_checks", "pattern_detector"):
            at.selectbox(key=f"{iid}__sel").set_value(cid).run()
    elif mode == "pipeline_builder":
        at.slider(key=f"{iid}__n").set_value(7).run()
        for k, cid in enumerate(_ref.STARTER_PIPELINE):
            at.selectbox(key=f"{iid}__slot{k}").set_value(cid)
        at.run()
    elif mode == "value_trace":
        fill_gate(at, f"{iid}_reason", "m6_trace_reason", _ref.GATE_SHEETS["m6_trace_reason"])
    elif mode == "break_pipeline":
        for f in _arch.FAULTS:
            at.radio(key=f"{iid}__fault").set_value(f).run()
        fill_gate(at, f"{iid}_lost", "m6_break", _ref.GATE_SHEETS["m6_break"])
    elif mode == "repair_pipeline":
        good = {"discard_timestamps": "restore_timestamps", "unknown_to_zero": "preserve_unknown", "detector_direct_action": "route_through_policy"}
        for fault, repair in good.items():
            at.radio(key=f"{iid}__fault").set_value(fault).run()
            at.radio(key=f"{iid}__repair_{fault}").set_value(repair).run()
            at.button(key=f"{iid}__apply_{fault}").click().run()


def _solve_policy(at, iid, mode, cfg):
    if mode == "configure_policy":
        at.slider(key=f"{iid}__tau").set_value(32.0).run()
        at.toggle(key=f"{iid}__trend").set_value(False).run()
    elif mode == "scenario_trace":
        for sid in ("B", "D"):
            at.selectbox(key=f"{iid}__scenario").set_value(sid).run()
            for _ in range(8):
                at.button(key=f"{iid}__next").click().run()
    elif mode == "policy_comparison":
        fill_gate(at, f"{iid}_compare", "m7_compare", _ref.GATE_SHEETS["m7_compare"])


def _solve_workbench(at, iid, mode, cfg):
    sheets = _ref.GATE_SHEETS
    if mode == "gate":
        fill_gate(at, iid, cfg["gate"], sheets[cfg["gate"]])
    elif mode == "mechanism_compare":
        for m in ("rule", "learned", "retrieval", "probabilistic"):
            at.radio(key=f"{iid}__mech").set_value(m).run()
    elif mode == "mechanism_map":
        for m in ("threshold", "pattern", "temporal", "retrieval"):
            at.radio(key=f"{iid}__sel").set_value(m).run()
    elif mode == "blueprint_view":
        fill_gate(at, iid, "m8_basis", sheets["m8_basis"])
    elif mode == "handover_dossier":
        fill_gate(at, iid, "m8_dossier", sheets["m8_dossier"])
    elif mode == "commit":
        fill_gate(at, iid, "m8_commit", sheets["m8_commit"])


_SOLVERS = {"aster_incident_room": _solve_incident_room, "aster_threshold_lab": _solve_threshold,
            "aster_architecture_builder": _solve_architecture, "aster_policy_lab": _solve_policy, "aster_workbench": _solve_workbench}


def solve_current_stage(at: AppTest, mid: str) -> dict:
    """Do what a learner must do on the current stage (no shortcuts: real widget events), and return the stage definition."""
    idx = stage_index(at, mid)
    stage = _load_mission("cognitive_computing", mid).stages[idx]
    if stage["type"] == "visualization":
        cfg = stage.get("config", {})
        _SOLVERS[stage["component"]](at, f"{mid}_{idx}", cfg.get("mode"), cfg)
    return stage


def play_mission(at: AppTest, mid: str, observe=None) -> list[dict]:
    """Play every stage of a mission through the real Mission Engine, pressing Next only when the engine enables it."""
    stages = _load_mission("cognitive_computing", mid).stages
    played = []
    for idx, stage in enumerate(stages):
        assert stage_index(at, mid) == idx, (mid, idx, stage_index(at, mid))
        assert not at.exception, (mid, idx, [e.message for e in at.exception])
        if stage["type"] == "completion":
            played.append(stage)
            break
        if observe:
            observe(at, mid, idx)
        solve_current_stage(at, mid)
        assert not at.exception, (mid, idx, [e.message for e in at.exception])
        if observe:
            observe(at, mid, idx)
        click_next(at, mid)
        played.append(stage)
    return played
