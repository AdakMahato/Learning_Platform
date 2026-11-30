"""Shared render wrapper for the lab bench components: the stage page comes from the shared Arc 9-16 runtime; once a stage's gate has passed the page is redrawn so the held-out reveal appears
straight away (after waiting for the browser-storage write to flush - real-browser finding: an immediate st.rerun() after the localStorage write drops the write)."""

from __future__ import annotations

import time
from typing import Any, Callable

import streamlit as st

from components.cognitive_computing import cc916_runtime as RT
from components.cognitive_computing.cclab_ui import SAVE_FLUSH_SECONDS
from components.cognitive_computing.ccbench_arc import ARC


def make_lab(views: dict[str, Callable]) -> tuple[Callable[[dict[str, Any] | None], None], Callable[[str], bool]]:
    def is_complete(instance_id: str) -> bool:
        return ARC.is_complete(instance_id)

    def render(config: dict[str, Any] | None = None) -> None:
        config = config or {}
        iid = config.get("instance_id", "default")
        before = ARC.state.is_gate_instance_complete(iid)
        RT._render_stage(ARC, config, views.get(config.get("view")), None)
        if not before and ARC.state.is_gate_instance_complete(iid):
            time.sleep(SAVE_FLUSH_SECONDS)
            st.rerun()

    return render, is_complete


# --- gate with a hidden evidence field (CLO3 spiking lab) --------------------------------------------------------------------------------------------------------
# A stage whose gate carries a field of kind "hidden" is rendered here: the panel fills that field's session value with the validated evidence lines, the gate shows only the visible fields,
# and everything else (prepopulation on resume, attempts, hints, feedback, the worked solution after a pass) follows the shared runtime's behaviour.
from components.cognitive_computing.cclab_gates import OK, WRONG  # noqa: E402,F401


def render_gate_hidden(api, gate_id: str, iid: str) -> None:
    gate = api.gates.gates[gate_id]
    state = api.state
    state.register_instance(iid, gate_id)
    jr = state.get_journal()
    RT._prepopulate(api, gate_id, iid, jr)
    st.markdown(f"#### Evidence: {gate.title}")
    st.markdown(gate.prompt)
    fields = api.gates.fields(gate, jr)
    done = state.is_gate_instance_complete(iid)
    editing = bool(st.session_state.get(f"{iid}__editing"))
    for f in fields:
        if f.kind != "hidden":
            RT._render_field(f, iid, disabled=done and not editing)
    last_key = f"{iid}__gate_result"

    def passed_block() -> None:
        st.success(gate.pass_message, icon="✅")
        if gate.worked:
            with st.expander("Worked solution and interpretation", expanded=False):
                st.markdown(gate.worked)

    if done and not editing:
        passed_block()
        if st.button("Edit my answers", key=f"{iid}__edit"):
            st.session_state[f"{iid}__editing"] = True
            st.rerun()
        return
    if st.button("Check my answers", key=f"{iid}__check", type="primary"):
        result = state.commit_gate(iid, gate_id, RT._collect(fields, iid))
        st.session_state[last_key] = result
        if result["passed"]:
            st.session_state[f"{iid}__editing"] = False
    result = st.session_state.get(last_key)
    if result is None:
        return
    if result["passed"]:
        passed_block()
        return
    RT._show_feedback(api, gate, fields, result)
    n = state.attempts(iid)
    if n >= 2 and gate.hints:
        st.info(gate.hints[min(n - 2, len(gate.hints) - 1)], icon="💡")
    if n >= 3 and gate.worked:
        if st.toggle("Show the worked path (this reveals the method and the values)", key=f"{iid}__worked"):
            st.markdown(gate.worked)


def render_stage_hidden(api, config: dict, panel) -> None:
    """The shared `_render_stage` page (briefing, panel, calculator, control notes), ending in `render_gate_hidden`."""
    did = config.get("stage")
    rec = api.stage_index.get(did)
    if rec is None:
        st.error(f"Unknown lab bench stage {did!r} (check the mission YAML 'stage' value).")
        return
    iid = config.get("instance_id", "default")
    api.base.setup({}, banner=False)
    st.markdown(f"**{rec['design_id']} · {rec['title']}**")
    st.markdown(rec["outcome"])
    st.markdown(f'<div class="cclab-banner">ⓘ {api.note}</div>', unsafe_allow_html=True)
    if rec.get("method"):
        with st.expander("Method and background", expanded=True):
            st.markdown(rec["method"])
    ctx = RT.Ctx(api, config, rec)
    if panel is None:
        st.error(f"No panel is registered for view {rec['view']!r} in {rec['component']}.")
    else:
        try:
            panel(ctx)
        except Exception as e:
            st.error(f"{rec['component']} / {rec['view']} could not be drawn: {type(e).__name__}: {e}")
            raise
    if rec["gate"] and any(f.kind == "number" or f.mode == "num" for f in api.gates.gates[rec["gate"]].fields):
        ctx.calculator()
    if rec["controls"]:
        with st.expander("What the controls do", expanded=False):
            for c in rec["controls"]:
                st.markdown(f"- **{c['name']}** ({c['kind']}, {c['range']}; default {c['default']}) - {c['drives']}")
    if rec["gate"]:
        render_gate_hidden(api, rec["gate"], iid)


def make_lab_hidden(views: dict[str, Callable]) -> tuple[Callable[[dict[str, Any] | None], None], Callable[[str], bool]]:
    def is_complete(instance_id: str) -> bool:
        return ARC.is_complete(instance_id)

    def render(config: dict[str, Any] | None = None) -> None:
        config = config or {}
        iid = config.get("instance_id", "default")
        before = ARC.state.is_gate_instance_complete(iid)
        render_stage_hidden(ARC, config, views.get(config.get("view")))
        if not before and ARC.state.is_gate_instance_complete(iid):
            time.sleep(SAVE_FLUSH_SECONDS)
            st.rerun()

    return render, is_complete
