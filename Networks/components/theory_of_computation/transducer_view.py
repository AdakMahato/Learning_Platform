"""Arc 5 TOC-5.5 ("When the Machine Produces an Answer") + TOC-5.6 ("Put
the Output on the Move") execution/exploration views, plus Sandbox Moore
Explorer / Mealy Explorer - one shared component, many modes.

The two timing facts this file exists to make impossible to miss (spec
S31/S38, the arc's highest-risk knowledge gaps): a Moore machine already
has an output before any input is read (`_render_moore_execute` always
shows step 0's output); a Mealy machine has NO output before the first
input symbol (`_render_mealy_execute` always shows step 0's output as
"none yet").
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import moore_mealy_graph as mmg
from components.theory_of_computation import toc_mealy_model as me
from components.theory_of_computation import toc_moore_model as mo
from components.theory_of_computation import toc_transducer_conversion as conv

_NAMESPACE = "toc_transducer_view"

_MOORE_REFS = {"parity": mo.MOORE_PARITY}
_MEALY_REFS = {"parity": conv.MEALY_PARITY, "needs_splitting": conv.MEALY_NEEDS_SPLITTING}


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode", "moore_explore")
    dispatch = {
        "moore_explore": _render_moore_explore, "moore_execute": _render_moore_execute,
        "moore_timing": _render_moore_timing,
        "mealy_explore": _render_mealy_explore, "mealy_execute": _render_mealy_execute,
        "moore_vs_mealy": _render_moore_vs_mealy,
    }
    fn = dispatch.get(mode)
    if fn is None:
        st.error(f"Unknown transducer_view mode: '{mode}'")
        return
    fn(config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def _mark(instance_id: str) -> None:
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)


def _sel_state(instance_id: str) -> dict[str, Any]:
    return st.session_state.setdefault(f"{_NAMESPACE}_sel", {}).setdefault(instance_id, {"state": None})


def _exec_state(instance_id: str) -> dict[str, Any]:
    return st.session_state.setdefault(f"{_NAMESPACE}_exec", {}).setdefault(instance_id, {"position": 0})


def _render_moore_explore(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    moore = _MOORE_REFS[config.get("moore_ref", "parity")]
    st.markdown("#### 🕸️ Explore the Moore Machine")
    st.caption("Every state already shows its own output - state output is never hidden behind a hover.")
    sel = _sel_state(instance_id)
    fig = mmg.render_moore_figure(moore, active_state=sel["state"])
    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False}, key=f"{instance_id}_fig")
    cols = st.columns(len(moore.states))
    for col, s in zip(cols, moore.states):
        with col:
            if st.button(f"{s} (out={moore.state_output[s]})", key=f"{instance_id}_pick_{s}"):
                sel["state"] = s
                _mark(instance_id)
                st.rerun()
    if sel["state"]:
        s = sel["state"]
        st.markdown(f"**{s}** — output `{moore.state_output[s]}` — {moore.meanings.get(s, '')}")
        for a in moore.input_alphabet:
            st.markdown(f"- on `{a}` → `{moore.transitions[(s, a)]}`")
    if is_complete(instance_id):
        st.caption("✓ Explored a Moore machine's states and their outputs.")


def _render_moore_execute(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    moore = _MOORE_REFS[config.get("moore_ref", "parity")]
    options = config.get("input_options", ["", "1", "101", "1010"])
    state = _exec_state(instance_id)
    st.markdown("#### ▶️ Moore Output Conveyor")
    input_str = st.selectbox("Input:", options, key=f"{instance_id}_input", format_func=lambda w: w or "ε")
    trace = mo.run_trace(moore, input_str)
    position = max(0, min(state["position"], len(trace) - 1))
    state["position"] = position
    step = trace[position]

    if position == 0:
        st.info(f"**Before any input is read**, the machine is already in state `{step['state']}` and already outputs `{step['output']}`. This is the initial output.")
    else:
        st.markdown(f"After reading `{step['symbol_read']}`: state = `{step['state']}`, output = `{step['output']}`")

    fig = mmg.render_moore_figure(moore, active_state=step["state"])
    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False}, key=f"{instance_id}_fig")

    nav1, nav2, nav3 = st.columns(3)
    if nav1.button("◀ Previous", key=f"{instance_id}_prev", disabled=position == 0):
        state["position"] = position - 1
        _mark(instance_id)
        st.rerun()
    if nav2.button("Next ▶", key=f"{instance_id}_next", disabled=position == len(trace) - 1):
        state["position"] = position + 1
        _mark(instance_id)
        st.rerun()
    if nav3.button("Reset", key=f"{instance_id}_reset"):
        state["position"] = 0
        st.rerun()

    output_seq = mo.output_sequence(trace)
    st.markdown(f"**Full output sequence so far the trace covers:** {output_seq}  (length {len(output_seq)} = input length {len(input_str)} + 1 for the initial output)")
    if is_complete(instance_id):
        st.caption("✓ Executed a Moore machine and saw the initial output explicitly.")


def _render_moore_timing(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    moore = _MOORE_REFS[config.get("moore_ref", "parity")]
    input_str = config.get("input_string", "10")
    st.markdown("#### ⏱️ Moore Output Timing")
    trace = mo.run_trace(moore, input_str)
    for step in trace:
        consumed = "none" if step["position"] == 0 else f"`{input_str[:step['position']]}`"
        read = "—" if step["symbol_read"] is None else f"`{step['symbol_read']}`"
        st.markdown(f"**Time {step['position']}:** input consumed = {consumed} · just read = {read} · state = `{step['state']}` · output = `{step['output']}`")
    st.warning("At Time 0, no input has been consumed yet - but the machine is already in its start state, and that state already has an output.")
    if st.button("I understand the timing", key=f"{instance_id}_ack"):
        _mark(instance_id)
    if is_complete(instance_id):
        st.caption("✓ Walked through Moore output timing explicitly, time step by time step.")


def _render_mealy_explore(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    mealy = _MEALY_REFS[config.get("mealy_ref", "parity")]
    st.markdown("#### 🕸️ Explore the Mealy Machine")
    st.caption("Output lives on the EDGES here (`symbol/output`), never inside a state circle.")
    sel = _sel_state(instance_id)
    fig = mmg.render_mealy_figure(mealy, active_state=sel["state"])
    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False}, key=f"{instance_id}_fig")
    cols = st.columns(len(mealy.states))
    for col, s in zip(cols, mealy.states):
        with col:
            if st.button(s, key=f"{instance_id}_pick_{s}"):
                sel["state"] = s
                _mark(instance_id)
                st.rerun()
    if sel["state"]:
        s = sel["state"]
        st.markdown(f"**{s}** — {mealy.meanings.get(s, '')}")
        for a in mealy.input_alphabet:
            st.markdown(f"- on `{a}` → `{mealy.transitions[(s, a)]}`, output `{mealy.transition_output[(s, a)]}`")
    if is_complete(instance_id):
        st.caption("✓ Explored a Mealy machine's transition-attached outputs.")


def _render_mealy_execute(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    mealy = _MEALY_REFS[config.get("mealy_ref", "parity")]
    options = config.get("input_options", ["", "1", "101", "1010"])
    state = _exec_state(instance_id)
    st.markdown("#### ▶️ Mealy Output Conveyor")
    input_str = st.selectbox("Input:", options, key=f"{instance_id}_input", format_func=lambda w: w or "ε")
    trace = me.run_trace(mealy, input_str)
    position = max(0, min(state["position"], len(trace) - 1))
    state["position"] = position
    step = trace[position]

    if position == 0:
        st.info(f"**Before any input is read**, the machine is in state `{step['state']}` — but NO transition has fired yet, so there is no output to report.")
    else:
        st.markdown(f"Reading `{step['symbol_read']}` fires a transition to `{step['state']}`, producing output `{step['output']}` **at that same moment**.")

    fig = mmg.render_mealy_figure(mealy, active_state=step["state"])
    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False}, key=f"{instance_id}_fig")

    nav1, nav2, nav3 = st.columns(3)
    if nav1.button("◀ Previous", key=f"{instance_id}_prev", disabled=position == 0):
        state["position"] = position - 1
        _mark(instance_id)
        st.rerun()
    if nav2.button("Next ▶", key=f"{instance_id}_next", disabled=position == len(trace) - 1):
        state["position"] = position + 1
        _mark(instance_id)
        st.rerun()
    if nav3.button("Reset", key=f"{instance_id}_reset"):
        state["position"] = 0
        st.rerun()

    output_seq = me.output_sequence(trace)
    st.markdown(f"**Full output sequence:** {output_seq}  (length {len(output_seq)} = input length {len(input_str)}, never +1)")
    if is_complete(instance_id):
        st.caption("✓ Executed a Mealy machine and confirmed no output exists before the first input symbol.")


def _render_moore_vs_mealy(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    moore = _MOORE_REFS[config.get("moore_ref", "parity")]
    mealy = _MEALY_REFS[config.get("mealy_ref", "parity")]
    options = config.get("input_options", ["101", "1010", "0000"])
    st.markdown("#### ⚖️ Moore vs Mealy — Same Behavior, Different Timing")
    input_str = st.selectbox("Input:", options, key=f"{instance_id}_input")
    moore_trace = mo.run_trace(moore, input_str)
    mealy_trace = me.run_trace(mealy, input_str)
    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**Moore** (output on state)")
        fig = mmg.render_moore_figure(moore, active_state=moore_trace[-1]["state"])
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False}, key=f"{instance_id}_moore_fig")
        st.markdown(f"Output sequence: `{mo.output_sequence(moore_trace)}` (length {len(mo.output_sequence(moore_trace))})")
    with col2:
        st.markdown("**Mealy** (output on transition)")
        fig = mmg.render_mealy_figure(mealy, active_state=mealy_trace[-1]["state"])
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False}, key=f"{instance_id}_mealy_fig")
        st.markdown(f"Output sequence: `{me.output_sequence(mealy_trace)}` (length {len(me.output_sequence(mealy_trace))})")
    st.warning(
        "The Moore sequence is exactly one entry longer than the Mealy sequence - the extra entry is Moore's "
        "initial output, which Mealy has no equivalent for. This is not an error in either machine; it is a real "
        "timing difference between the two models."
    )
    if st.button("I see the timing difference", key=f"{instance_id}_ack"):
        _mark(instance_id)
    if is_complete(instance_id):
        st.caption("✓ Compared Moore and Mealy output timing on the same input, side by side.")
