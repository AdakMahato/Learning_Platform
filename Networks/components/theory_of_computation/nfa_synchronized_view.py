"""The shared NFA synchronized view: explore mode (click a state, inspect
its meaning and outgoing transitions, graph highlights the selection) and
execute mode (the NFA String Conveyor - step a real input through the
machine one symbol at a time, watching the active state set evolve).
Mirrors Arc 3's synchronized_machine_view.py architecture (one component,
two modes, since they share almost all of their graph/panel rendering and
differ only in what drives the highlighted state(s)) - extended here for
NFA's genuinely different data shape: a whole ACTIVE SET highlighted at
once, never a single current state (Arc 4 spec S8, S11, S35).

Execution is precomputed in full by toc_nfa_model.run_trace and then
scrubbed by index - no per-step recomputation, matching Arc 3's own
"never make continuous animation a correctness dependency" principle
(spec S67/S62).
"""

from __future__ import annotations

import time
from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import nfa_graph, toc_nfa_model as n

_NAMESPACE = "toc_nfa_sync"


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode", "explore")
    if mode == "explore":
        _render_explore(config)
    elif mode == "execute":
        _render_execute(config)
    else:
        st.error(f"Unknown nfa_synchronized_view mode: '{mode}'")


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def _resolve_nfa(config: dict[str, Any]) -> n.NFA:
    ref = config.get("nfa_ref")
    if ref:
        return n.ALL_REFERENCE_NFAS[ref]
    raise ValueError("nfa_synchronized_view requires config['nfa_ref']")


# --- Explore mode: click a state, inspect it ------------------------------


def _sel_state(instance_id: str) -> dict[str, Any]:
    return st.session_state.setdefault(f"{_NAMESPACE}_sel_state", {}).setdefault(instance_id, {"state": None})


def _render_explore(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    nfa = _resolve_nfa(config)
    show_formal = config.get("show_formal_labels", False)
    sel = _sel_state(instance_id)

    st.markdown("#### 🕸️ Explore the Machine")
    st.caption("Click a state below. Its meaning and outgoing transitions appear together with the graph.")

    fig = nfa_graph.render_figure(nfa, active_states={sel["state"]} if sel["state"] else set(), show_formal_labels=show_formal)
    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False}, key=f"{instance_id}_fig")

    cols = st.columns(len(nfa.states))
    clicked = None
    for col, s in zip(cols, nfa.states):
        with col:
            label = f"➤ {s}" if s == sel["state"] else s
            if st.button(label, key=f"{instance_id}_pick_{s}", use_container_width=True):
                clicked = s
    if clicked is not None:
        sel["state"] = clicked
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()

    if sel["state"] is not None:
        s = sel["state"]
        with st.container(border=True):
            st.markdown(f"**STATE:** {s}  ·  **FORMAL LABEL:** `{nfa.formal_label(s)}`")
            st.markdown(f"**MEANING:** {nfa.meanings.get(s, '(no meaning recorded)')}")
            st.markdown(f"**ACCEPTING:** {'yes' if s in nfa.accept else 'no'}")
            st.markdown("**Outgoing transitions:**")
            any_out = False
            for a in nfa.alphabet:
                dests = nfa.destinations(s, a)
                if dests:
                    any_out = True
                    st.markdown(f"- on `{a}` → {{{', '.join(sorted(dests))}}}")
            eps = nfa.epsilon_destinations(s)
            if eps:
                any_out = True
                st.markdown(f"- on **ε** (no input consumed) → {{{', '.join(sorted(eps))}}}")
            if not any_out:
                st.caption("No outgoing transitions - any possibility reaching this state (other than by finishing here) ends here.")
    else:
        st.caption("Select a state to see its meaning.")

    if is_complete(instance_id):
        st.caption("✓ Explored the machine's states and transitions.")


# --- Execute mode: the NFA String Conveyor --------------------------------


def _exec_state(instance_id: str) -> dict[str, Any]:
    return st.session_state.setdefault(f"{_NAMESPACE}_exec_state", {}).setdefault(
        instance_id, {"position": 0, "playing": False}
    )


def _render_execute(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    nfa = _resolve_nfa(config)
    input_str = config.get("input_string", "")
    allow_custom_input = config.get("allow_custom_input", False)
    show_formal = config.get("show_formal_labels", False)
    state = _exec_state(instance_id)

    st.markdown("#### ▶️ NFA String Conveyor")

    if allow_custom_input:
        options = config.get("input_options", [input_str])
        input_str = st.selectbox("Choose an input string:", options, key=f"{instance_id}_input_choice", format_func=lambda w: w or "ε")

    trace = n.run_trace(nfa, input_str)
    position = max(0, min(state["position"], len(trace) - 1))
    state["position"] = position
    step_data = trace[position]

    st.markdown("**INPUT**")
    if input_str:
        cols = st.columns(len(input_str))
        for i, (col, ch) in enumerate(zip(cols, input_str)):
            with col:
                if i < position:
                    st.markdown(f"~~`{ch}`~~")
                elif i == position:
                    st.markdown(f"**`[{ch}]`**")
                else:
                    st.markdown(f"`{ch}`")
    else:
        st.caption("ε (no symbols)")
    st.caption(f"consumed: `{input_str[:position]}` · next: `{input_str[position] if position < len(input_str) else '(end)'}`")

    st.markdown("**ACTIVE STATES**")
    active = step_data["active_after_closure"]
    if active:
        st.markdown(" ".join(f"`{s}`" for s in sorted(active)))
    else:
        st.error("∅ - no possibility survives. Every branch has died.")

    if position > 0 and step_data["active_after_symbol"] != step_data["active_after_closure"]:
        st.info(
            f"Right after consuming `{step_data['symbol']}`: {{{', '.join(sorted(step_data['active_after_symbol'])) or '∅'}}} "
            f"- then ε-closure adds more: {{{', '.join(sorted(step_data['active_after_closure'])) or '∅'}}}."
        )

    fig = nfa_graph.render_figure(nfa, active_states=active, show_formal_labels=show_formal)
    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False}, key=f"{instance_id}_fig")
    if show_formal:
        st.caption(" · ".join(f"{nfa.formal_label(s)}={s}" for s in nfa.states))

    nav1, nav2, nav3, nav4 = st.columns(4)
    if nav1.button("◀ Previous", key=f"{instance_id}_conv_prev", disabled=position == 0):
        state["position"] = position - 1
        state["playing"] = False
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()
    if nav2.button("Next ▶", key=f"{instance_id}_conv_next", disabled=position == len(trace) - 1):
        state["position"] = position + 1
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()
    play_label = "⏸ Pause" if state["playing"] else "▶️ Play"
    if nav3.button(play_label, key=f"{instance_id}_conv_play", disabled=(position == len(trace) - 1 and not state["playing"])):
        state["playing"] = not state["playing"]
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()
    if nav4.button("Reset", key=f"{instance_id}_conv_reset"):
        state["position"] = 0
        state["playing"] = False
        st.rerun()

    if len(trace) > 1:
        jump = st.slider("Jump to step:", 0, len(trace) - 1, position, key=f"{instance_id}_conv_jump")
        if jump != position:
            state["position"] = jump
            state["playing"] = False
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.rerun()

    st.markdown("**TRACE**")
    rows = ["Step | Symbol | Active before | Active after"]
    for i, t in enumerate(trace):
        marker = "→ " if i == position else "  "
        before = ", ".join(sorted(t["active_before"])) or "-"
        after = ", ".join(sorted(t["active_after_closure"])) or "∅"
        symbol = t["symbol"] if t["symbol"] is not None else "-"
        rows.append(f"{marker}{i}    | {symbol}      | {before}   | {after}")
    st.code("\n".join(rows), language=None)

    if position == len(trace) - 1:
        verdict = "ACCEPT" if active & nfa.accept else "REJECT"
        st.success(f"Final active states: {{{', '.join(sorted(active)) or '∅'}}} → **{verdict}**")

    if state["playing"] and position < len(trace) - 1:
        time.sleep(0.6)
        state["position"] = position + 1
        st.rerun()
    elif state["playing"] and position == len(trace) - 1:
        state["playing"] = False

    if is_complete(instance_id):
        st.caption("✓ Executed the NFA on a real input, tracking the active state set.")
