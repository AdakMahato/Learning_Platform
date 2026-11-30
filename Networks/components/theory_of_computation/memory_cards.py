"""TOC-2.2: history compression, the STATE concept, Memory Card stepping,
the initial-state/epsilon connection, and state updates including the
self-loop (no-change) misconception (Arc 2 spec S12-S19).

Modes via config["mode"]:
    "history_compare" - two different histories, same relevant memory.
    "state_intro"      - formal introduction of "state" as a named memory
                        situation, semantic labels first.
    "memory_cards"     - the signature stepping interaction: a precomputed
                        trace (toc_memory_model.MemoryMachine.run_trace),
                        scrubbed step by step, never animated.
    "initial_state"    - connects Arc 1's epsilon to "the state before any
                        symbol is read."
    "state_update"     - teaches transitions and explicitly defeats the
                        "every symbol must change the state" misconception.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import case_file, toc_memory_model as mm, toc_tokens

_NAMESPACE = "toc_memory_cards"


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode")
    dispatch = {
        "history_compare": _render_history_compare,
        "state_intro": _render_state_intro,
        "memory_cards": _render_memory_cards,
        "initial_state": _render_initial_state,
        "state_update": _render_state_update,
    }
    fn = dispatch.get(mode)
    if fn is None:
        st.error(f"Unknown memory_cards mode: '{mode}'")
        return
    fn(config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def _machine(config: dict[str, Any]) -> mm.MemoryMachine:
    return mm.ALL_MACHINES[config.get("case_id", "case_a")]


# --- History comparison ---------------------------------------------------


def _render_history_compare(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    machine = _machine(config)
    a, b = config.get("history_a", "10"), config.get("history_b", "110")

    st.markdown("#### 🔎 Do We Need the Exact History?")
    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**History A**")
        toc_tokens.render_token_strip(a)
    with col2:
        st.markdown("**History B**")
        toc_tokens.render_token_strip(b)

    prediction = st.radio(
        "Do these two histories currently require the same relevant memory, or different memory?",
        ["The same", "Different"], key=f"{instance_id}_pred", index=None,
    )
    if st.button("Reveal", key=f"{instance_id}_reveal") and prediction is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        info_a, info_b = machine.state_after(a), machine.state_after(b)
        st.markdown(f"**Relevant information after A:** {info_a}")
        st.markdown(f"**Relevant information after B:** {info_b}")
        if info_a == info_b:
            st.success(
                f"These histories are different, but they currently require the same relevant "
                f"memory ({info_a})."
            )
        else:
            st.warning("These histories currently require different relevant memory.")

    if is_complete(instance_id):
        st.caption("✓ Compared two histories' relevant information.")


# --- State introduction ------------------------------------------------


def _render_state_intro(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    machine = _machine(config)

    st.markdown("#### 🏷️ State")
    st.markdown(
        "A **state** is a named memory situation. It summarizes the information from the input "
        "seen so far that the machine still needs for future decisions."
    )
    ex_a, ex_b = "110", "101"
    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**history:**")
        toc_tokens.render_token_strip(ex_a)
        st.markdown(f"↓\n\n**state:** {machine.state_after(ex_a)}")
    with col2:
        st.markdown("**history:**")
        toc_tokens.render_token_strip(ex_b)
        st.markdown(f"↓\n\n**state:** {machine.state_after(ex_b)}")

    st.info("The state does not store the whole history.")

    choice = st.radio("Does a state store the complete history, or just a summary?",
                       ["The complete history", "Just a summary"], key=f"{instance_id}_check", index=None)
    if st.button("Check", key=f"{instance_id}_check_btn") and choice is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if choice == "Just a summary":
            st.success("Correct - a state is a compact summary, never the full history.")
        else:
            st.warning("Not quite - a state never stores the whole history, only a summary.")

    if is_complete(instance_id):
        st.caption("✓ Introduced the state concept.")


# --- Memory Cards: the signature stepping interaction -----------------


def _cards_state(instance_id: str) -> dict[str, Any]:
    return st.session_state.setdefault(f"{_NAMESPACE}_cards_instances", {}).setdefault(instance_id, {"position": 0})


def _render_memory_cards(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    machine = _machine(config)
    input_str = config.get("input_string", "1011")
    state = _cards_state(instance_id)

    case_id = config.get("case_id", "case_a")
    case_file.ensure_case(mm.ALL_MEMORY_CASES[case_id])
    for s in machine.states:
        case_file.set_state_meaning(case_id, s.name, s.meaning)

    st.markdown("#### 🗂️ Memory Cards")
    st.caption("Step through the input. Watch which memory card is active.")

    st.markdown("**Available memory cards:**")
    cols = st.columns(len(machine.states))
    for col, s in zip(cols, machine.states):
        with col:
            with st.container(border=True):
                st.markdown(f"**{s.name}**")
                st.caption(s.meaning)

    trace = machine.run_trace(input_str)
    position = max(0, min(state["position"], len(trace) - 1))
    state["position"] = position
    step = trace[position]

    nav1, nav2, nav3 = st.columns(3)
    # NOTE: these keys are deliberately NOT "{instance_id}_next"/"_previous" -
    # instance_id defaults to "{mission_id}_{stage_index}", the exact same
    # string mission_ui.render_navigation uses as its own key_prefix, so
    # "_next" would collide with the mission's own Next button key.
    if nav1.button("◀ Previous", key=f"{instance_id}_cards_prev", disabled=position == 0):
        state["position"] = position - 1
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()
    if nav2.button("Next ▶", key=f"{instance_id}_cards_next", disabled=position == len(trace) - 1):
        state["position"] = position + 1
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()
    if nav3.button("Reset", key=f"{instance_id}_cards_reset"):
        state["position"] = 0
        st.rerun()

    read_so_far = input_str[:position]
    case_file.record_tested_history(case_id, read_so_far, step["next_state"])
    st.markdown(f"**History read so far:** `{read_so_far or '(nothing yet)'}`")
    if step["symbol"] is not None:
        st.caption(f"Just read: '{step['symbol']}' — {step['prev_state']} → {step['next_state']}")
    else:
        st.caption("Before any symbol is read.")

    with st.container(border=True):
        st.markdown(f"### ➤ Current card: {step['next_state']}")
        st.markdown(machine.meaning_of(step["next_state"]))

    if is_complete(instance_id):
        st.caption("✓ Stepped through the Memory Cards.")


# --- Initial state / epsilon connection ---------------------------------


def _render_initial_state(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    machine = _machine(config)

    st.markdown("#### 🌱 Before Any Symbol Is Read")
    st.markdown("Before any symbol is read, the machine is already in one memory situation.")
    st.markdown(
        "Recall from Arc 1: **ε** is the input with no symbols. No symbols read means zero 1s "
        "have been seen. Zero is even."
    )
    choice = st.radio("So, before reading anything, what should the memory situation be?",
                       machine.state_names(), key=f"{instance_id}_pred", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if choice == machine.start:
            st.success(f"Correct - the machine starts in {machine.start}.")
        else:
            st.warning(f"Actually, the machine starts in {machine.start}: {machine.meaning_of(machine.start)}")
        st.info(
            f"We call this the **starting state**: the memory situation before any input is read. "
            f"For this language, that is {machine.start}."
        )

    if is_complete(instance_id):
        st.caption("✓ Connected ε to the starting state.")


# --- State update / self-loop misconception ------------------------------


def _render_state_update(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    machine = _machine(config)

    st.markdown("#### 🔁 State Update")
    st.markdown("When the machine reads a new symbol, its memory situation may change.")

    st.markdown("**Predict each update before revealing it:**")
    pairs = sorted(machine.transition.keys())
    answered = 0
    for (state_name, symbol) in pairs:
        key = f"{instance_id}_{state_name}_{symbol}"
        pred = st.selectbox(
            f"current memory: {state_name}  +  symbol: {symbol}  →  ?",
            machine.state_names(), key=key, index=None, placeholder="predict the next memory...",
        )
        if pred is not None:
            answered += 1
            actual = machine.transition[(state_name, symbol)]
            if pred == actual:
                if actual == state_name:
                    st.success(f"Correct — {actual}. This symbol did not change the memory situation.")
                else:
                    st.success(f"Correct — {actual}.")
            else:
                st.warning(f"Actually {actual}.")

    if answered == len(pairs):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)

    st.caption(
        "Notice: an input symbol does not have to change the state. Not every symbol moves the "
        "machine somewhere else."
    )

    if is_complete(instance_id):
        st.caption("✓ Predicted every state update, including the ones that don't change anything.")
