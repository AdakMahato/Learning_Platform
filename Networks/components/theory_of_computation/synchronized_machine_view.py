"""The signature synchronized DFA view: graph <-> transition table <->
state meaning <-> execution trace, all views of exactly ONE underlying
machine (Arc 3 spec S9-S10). Consolidates both the "Synchronized Machine
View" and the "DFA String Conveyor" into one component with two modes,
since they share almost all of their rendering (graph/table/meaning) and
differ only in what drives "the current state" - a learner's click
(explore) or a position in a precomputed execution trace (execute).

Selection/stepping is driven entirely by ordinary Streamlit buttons
(never Plotly's own click-selection API - see dfa_graph.py's docstring),
so every interaction here is a plain, robust, AppTest-testable widget.
Execution traces are precomputed in full by toc_dfa_model.run_trace and
then scrubbed by index - no per-step recomputation, no fragile animation
state (spec S10/S61).
"""

from __future__ import annotations

import time
from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import dfa_graph, toc_dfa_model as d, toc_tokens

_NAMESPACE = "toc_sync_machine"


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode", "explore")
    if mode == "explore":
        _render_explore(config)
    elif mode == "execute":
        _render_execute(config)
    else:
        st.error(f"Unknown synchronized_machine_view mode: '{mode}'")


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def _resolve_dfa(config: dict[str, Any]) -> d.DFA:
    ref = config.get("dfa_ref")
    if ref:
        return d.ALL_REFERENCE_DFAS[ref]
    raise ValueError("synchronized_machine_view requires config['dfa_ref']")


def _sel_state(instance_id: str) -> dict[str, Any]:
    return st.session_state.setdefault(f"{_NAMESPACE}_sel_state", {}).setdefault(
        instance_id, {"state": None, "edge": None}
    )


def render_meaning_panel(dfa: d.DFA, state: str | None) -> None:
    if state is None:
        st.caption("Select a state to see its meaning.")
        return
    with st.container(border=True):
        st.markdown(f"**STATE:** {state}")
        st.markdown(f"**FORMAL LABEL:** `{dfa.formal_label(state)}`")
        st.markdown(f"**MEANING:** {dfa.meanings.get(state, '(no meaning recorded)')}")


def render_transition_table(dfa: d.DFA, instance_id: str, selected_state: str | None, selectable: bool = True) -> tuple[str | None, tuple[str, str] | None]:
    """Renders the table as a button grid. Returns (clicked_state,
    clicked_edge) if a click happened this render, else (None, None)."""
    clicked_state, clicked_edge = None, None
    header_cols = st.columns([2] + [1] * len(dfa.alphabet))
    header_cols[0].markdown("**state**")
    for i, a in enumerate(dfa.alphabet):
        header_cols[i + 1].markdown(f"**{a}**")
    for s in dfa.states:
        row_cols = st.columns([2] + [1] * len(dfa.alphabet))
        label = f"➤ {s}" if s == selected_state else s
        if selectable:
            if row_cols[0].button(label, key=f"{instance_id}_row_{s}", use_container_width=True):
                clicked_state = s
        else:
            row_cols[0].markdown(label)
        for i, a in enumerate(dfa.alphabet):
            dest = dfa.transitions.get((s, a))
            cell_label = dest if dest else "—"
            is_sel = selected_state == s
            btn_type = "primary" if is_sel else "secondary"
            if selectable:
                if row_cols[i + 1].button(cell_label, key=f"{instance_id}_cell_{s}_{a}", use_container_width=True, type=btn_type):
                    clicked_state = s
                    if dest:
                        clicked_edge = (s, dest)
            else:
                row_cols[i + 1].markdown(cell_label)
    return clicked_state, clicked_edge


# --- Explore mode: click-driven graph/table/meaning sync ------------------


def _render_explore(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    dfa = _resolve_dfa(config)
    show_formal = config.get("show_formal_labels", False)
    sel = _sel_state(instance_id)

    st.markdown("#### 🕸️ Graph, Table, and Meaning — One Machine")
    st.caption("Click a state or a transition cell. Every view updates together.")

    fig = dfa_graph.render_figure(dfa, current_state=sel["state"], current_edge=sel["edge"], show_formal_labels=show_formal)
    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False}, key=f"{instance_id}_fig")

    clicked_state, clicked_edge = render_transition_table(dfa, instance_id, sel["state"])
    if clicked_state is not None:
        sel["state"] = clicked_state
        sel["edge"] = clicked_edge
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()

    render_meaning_panel(dfa, sel["state"])
    if sel["edge"]:
        s, t = sel["edge"]
        symbols = [a for a in dfa.alphabet if dfa.transitions.get((s, a)) == t]
        st.info(f"**Transition:** from **{s}** ({dfa.meanings.get(s, '')}) on **{','.join(symbols)}** → **{t}** ({dfa.meanings.get(t, '')})")

    if is_complete(instance_id):
        st.caption("✓ Explored the graph/table/meaning synchronization.")


# --- Execute mode: DFA String Conveyor -------------------------------------


def _exec_state(instance_id: str) -> dict[str, Any]:
    return st.session_state.setdefault(f"{_NAMESPACE}_exec_state", {}).setdefault(
        instance_id, {"position": 0, "playing": False}
    )


def _render_execute(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    dfa = _resolve_dfa(config)
    input_str = config.get("input_string", "101101")
    allow_custom_input = config.get("allow_custom_input", False)
    state = _exec_state(instance_id)

    st.markdown("#### ▶️ DFA String Conveyor")

    if allow_custom_input:
        options = config.get("input_options", [input_str])
        input_str = st.selectbox("Choose an input string:", options, key=f"{instance_id}_input_choice")

    trace = d.run_trace(dfa, input_str)
    position = max(0, min(state["position"], len(trace) - 1))
    state["position"] = position
    step_data = trace[position]

    st.markdown("**INPUT**")
    cols = st.columns(len(input_str) or 1)
    if input_str:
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
    st.caption(f"consumed: `{input_str[:position]}` · current: `{input_str[position] if position < len(input_str) else '(end)'}` · remaining: `{input_str[position + 1:] if position < len(input_str) else ''}`")

    require_prediction = config.get("require_prediction", False)
    prediction_satisfied = True
    if require_prediction and position < len(trace) - 1:
        pred_submitted_key = f"{instance_id}_pred_submitted_{position}"
        st.markdown(f"**Predict: after reading '{input_str[position]}', which state will the machine be in?**")
        pred = st.selectbox("Your prediction", dfa.states, key=f"{instance_id}_pred_{position}", index=None)
        if st.button("Check prediction", key=f"{instance_id}_predcheck_{position}") and pred is not None:
            st.session_state[pred_submitted_key] = True
            actual = trace[position + 1]["next_state"]
            if pred == actual:
                st.success(f"Correct — {actual}.")
            else:
                st.warning(f"Actually {actual}. {dfa.meanings.get(actual, '')}")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        prediction_satisfied = st.session_state.get(pred_submitted_key, False)
        if not prediction_satisfied:
            st.caption("Submit a prediction before advancing to the next step.")

    current_state = step_data["next_state"]
    current_edge = (step_data["prev_state"], step_data["next_state"]) if step_data["symbol"] is not None and step_data["defined"] else None

    st.markdown("**CURRENT STATE**")
    if current_state is not None:
        st.markdown(f"### {current_state}")
        st.caption(f"MEANING: {dfa.meanings.get(current_state, '')}")
    else:
        st.error(f"No transition is defined for this input at this point - the machine has reached an undefined situation.")

    fig = dfa_graph.render_figure(dfa, current_state=current_state, current_edge=current_edge)
    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False}, key=f"{instance_id}_fig")

    nav1, nav2, nav3, nav4 = st.columns(4)
    if nav1.button("◀ Previous", key=f"{instance_id}_conv_prev", disabled=position == 0):
        state["position"] = position - 1
        state["playing"] = False
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()
    if nav2.button("Next ▶", key=f"{instance_id}_conv_next", disabled=position == len(trace) - 1 or not prediction_satisfied):
        state["position"] = position + 1
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()
    play_label = "⏸ Pause" if state["playing"] else "▶️ Play"
    if nav3.button(play_label, key=f"{instance_id}_conv_play", disabled=(position == len(trace) - 1 and not state["playing"]) or not prediction_satisfied):
        state["playing"] = not state["playing"]
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()
    if nav4.button("Reset", key=f"{instance_id}_conv_reset"):
        state["position"] = 0
        state["playing"] = False
        st.rerun()

    if len(trace) > 1:
        # A slider needs a genuine range - the empty-string input (ε)
        # produces a single-entry trace (just the start state), which
        # would otherwise make min_value == max_value and raise.
        jump = st.slider("Jump to step:", 0, len(trace) - 1, position, key=f"{instance_id}_conv_jump")
        if jump != position:
            state["position"] = jump
            state["playing"] = False
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.rerun()

    st.markdown("**TRACE**")
    rows = ["Step | Symbol | Before | After"]
    for i, t in enumerate(trace):
        marker = "→ " if i == position else "  "
        before = t["prev_state"] or "—"
        after = t["next_state"] if t["defined"] else "UNDEFINED"
        symbol = t["symbol"] if t["symbol"] is not None else "—"
        rows.append(f"{marker}{i}    | {symbol}      | {before}   | {after}")
    st.code("\n".join(rows), language=None)

    if position == len(trace) - 1 and step_data["defined"]:
        verdict = "ACCEPT" if current_state in dfa.accept else "REJECT"
        st.success(f"Final state: **{current_state}** → **{verdict}**")

    if state["playing"] and position < len(trace) - 1 and prediction_satisfied:
        time.sleep(0.5)
        state["position"] = position + 1
        st.rerun()
    elif state["playing"] and position == len(trace) - 1:
        state["playing"] = False

    if is_complete(instance_id):
        st.caption("✓ Executed the DFA on a real input.")
