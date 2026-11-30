"""Mission 5.7 "Two Faces of the Same Parser": recursive descent as a
second, genuinely independent operational representation of the same
predictive decisions - real call/return semantics, compared against the
table-driven engine, never one silently wrapping the other.

Modes via config["mode"]:
    "meet_second_face"    - 5.7.1
    "nt_becomes_call"     - 5.7.2
    "lookahead_branch"    - 5.7.3
    "match_routine"       - 5.7.4
    "epsilon_return"      - 5.7.5
    "watch_call_stack"    - 5.7.6
    "table_vs_callstack"  - 5.7.7
    "find_divergence"     - 5.7.8
    "map_cell_to_branch"  - 5.7.9
    "run_both_views"      - 5.7.10
    "explain_equivalence" - 5.7.11
"""

from __future__ import annotations

import dataclasses
from typing import Any

import streamlit as st

from components import interaction_tracking
from components.compiler_construction import cc_arc4_syntax_model as sx
from components.compiler_construction import cc_arc5_parser_model as pmod
from components.compiler_construction import cc_arc5_recursive_descent_model as rd
from components.compiler_construction import cc_arc5_parser_visuals as viz
from components.compiler_construction import cc_arc5_runtime as rt

_NAMESPACE = "cc_arc5_two_faces"
_G = sx.GRAMMAR
_SRC = "print(x + 2 * 3);"


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode")
    dispatch = {
        "meet_second_face": _render_meet_second_face,
        "nt_becomes_call": _render_nt_becomes_call,
        "lookahead_branch": _render_lookahead_branch,
        "match_routine": _render_match_routine,
        "epsilon_return": _render_epsilon_return,
        "watch_call_stack": _render_watch_call_stack,
        "table_vs_callstack": _render_table_vs_callstack,
        "find_divergence": _render_find_divergence,
        "map_cell_to_branch": _render_map_cell_to_branch,
        "run_both_views": _render_run_both_views,
        "explain_equivalence": _render_explain_equivalence,
        "faces_observatory_sandbox": _render_faces_observatory_sandbox,
    }
    fn_ = dispatch.get(mode)
    if fn_ is None:
        st.error(f"Unknown cc_arc5_two_faces mode: '{mode}'")
        return
    fn_(config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


# --- 5.7.1: Meet the Second Face --------------------------------------------------


def _render_meet_second_face(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🎭 Meet the Second Face")
    st.caption("Same predictive decisions. Different execution mechanism: an explicit data stack vs. the language's own call stack.")
    rdt = rt.cached_recursive_descent(instance_id, "print(2);")
    viz.render_recursive_descent_mirror(rdt)
    if st.button("I met the recursive-descent view of the same parser", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Introduced to recursive descent as a second operational representation.")


# --- 5.7.2: Nonterminal Becomes a Call --------------------------------------------


def _render_nt_becomes_call(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 📞 Nonterminal Becomes a Call")
    rdt = rt.cached_recursive_descent(instance_id, "int x = 3;")
    call = next(e for e in rdt.events if e.event == rd.EVENT_CALL and e.nonterminal == "declaration")
    st.markdown(f"Event: `{call.event}` — `{call.nonterminal}()` called with lookahead `{call.lookahead}`.")
    picked = st.radio("In table-driven terms, what does this call correspond to?", ["A nonterminal appearing on top of the stack", "A terminal being matched"], key=f"{instance_id}_pick", index=None)
    if picked:
        if picked.startswith("A nonterminal"):
            st.success("Correct - every nonterminal call corresponds exactly to that nonterminal being on top of the table-driven stack.")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error("A CALL event only ever happens for a nonterminal.")
    if is_complete(instance_id):
        st.caption("✓ Mapped a recursive-descent CALL to its table-driven stack-top equivalent.")


# --- 5.7.3: Lookahead Chooses a Branch --------------------------------------------


def _render_lookahead_branch(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🌿 Lookahead Chooses a Branch")
    rdt = rt.cached_recursive_descent(instance_id, "print(2);")
    branch_event = next(e for e in rdt.events if e.event == rd.EVENT_EXPAND)
    st.markdown(f"`{branch_event.nonterminal}()` sees lookahead `{branch_event.lookahead}` and takes branch `{branch_event.production.rhs_display()}`.")
    picked = st.radio("What decides which branch a recursive-descent function takes?", ["A coin flip / arbitrary choice", "The same table lookup M[nonterminal, lookahead]"], key=f"{instance_id}_pick", index=None)
    if picked:
        if picked.startswith("The same"):
            st.success("Correct - branch selection consults the IDENTICAL table used by the table-driven engine.")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error("Branch selection is fully determined by the same real table cell.")
    if is_complete(instance_id):
        st.caption("✓ Confirmed recursive-descent branch selection uses the same table as the table-driven parser.")


# --- 5.7.4: Match Routine -----------------------------------------------------------


def _render_match_routine(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ✅ Match Routine")
    rdt = rt.cached_recursive_descent(instance_id, "print(2);")
    match_event = next(e for e in rdt.events if e.event == rd.EVENT_MATCH)
    st.markdown(f"`match('{match_event.terminal}')` consumes one real input token, exactly like a table-driven MATCH.")
    if st.button("I inspected a real match() call", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Connected recursive-descent's match() routine to real terminal consumption.")


# --- 5.7.5: Epsilon Becomes Return --------------------------------------------------


def _render_epsilon_return(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ↩️ Epsilon Becomes Return")
    rdt = rt.cached_recursive_descent(instance_id, "int x = 3;")
    eps_event = next(e for e in rdt.events if e.event == rd.EVENT_EPSILON)
    st.markdown(f"`{eps_event.nonterminal}()` takes the ε-branch and returns immediately, with NO recursive call.")
    picked = st.radio("Does an ε-branch make any further function call?", ["Yes, it calls a helper function", "No - it returns immediately"], key=f"{instance_id}_pick", index=None)
    if picked:
        if picked.startswith("No"):
            st.success("Correct - the ε-production means the function body is empty; it returns right away.")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error("An ε-production's RHS is empty - there's nothing left to call.")
    if is_complete(instance_id):
        st.caption("✓ Confirmed an ε-branch corresponds to an immediate function return.")


# --- 5.7.6: Watch the Call Stack ------------------------------------------------------


def _render_watch_call_stack(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 📚 Watch the Call Stack")
    rdt = rt.cached_recursive_descent(instance_id, "print((x + 2) * 3);")
    calls = [e for e in rdt.events if e.event == rd.EVENT_CALL]
    deepest = max(calls, key=lambda e: len(e.call_stack))
    st.markdown(f"Deepest call stack reached: {deepest.call_stack}")
    if st.button("I watched the real call stack grow with nested parentheses", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Watched genuine recursive call-stack growth for a nested expression.")


# --- 5.7.7: Table vs Call Stack ------------------------------------------------------


def _render_table_vs_callstack(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ⚖️ Table vs Call Stack")
    trace, tokens, terms = rt.cached_run(instance_id, "print(2);")
    rdt = rt.cached_recursive_descent(instance_id, "print(2);")
    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**Table-driven stack (final)**")
        st.code(" ".join(trace.final_stack), language=None)
    with col2:
        st.markdown("**Recursive-descent call stack (peak)**")
        peak = max((e.call_stack for e in rdt.events if e.event == rd.EVENT_CALL), key=len, default=())
        st.code(" ".join(peak), language=None)
    picked = st.radio("Are these two mechanisms the SAME data structure?", ["Yes, identical", "No - one is explicit data, the other is the real language call stack"], key=f"{instance_id}_pick", index=None)
    if picked:
        if picked.startswith("No"):
            st.success("Correct - different mechanisms, same underlying predictive decisions.")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error("They are mechanistically different, even though they encode the same decisions.")
    if is_complete(instance_id):
        st.caption("✓ Distinguished the two engines' underlying mechanisms while recognizing their shared decisions.")


# --- 5.7.8: Find the Divergence -----------------------------------------------------


def _render_find_divergence(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔎 Find the Divergence")
    trace, tokens, terms = rt.cached_run(instance_id, "print x;")
    rdt = rd.run_recursive_descent(_G, sx.TABLE, terms)
    st.markdown(f"Table-driven status: {trace.status}")
    st.markdown(f"Recursive-descent status: {rdt.status}")
    picked = st.radio("Do both engines fail on this invalid program?", ["Yes, both fail", "No, only one fails"], key=f"{instance_id}_pick", index=None)
    if picked:
        if picked.startswith("Yes") and not trace.accepted and rdt.status != rd.STATUS_ACCEPTED:
            st.success("Correct - both engines independently reject the same invalid input, since they consult the same table.")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error("Check both statuses above again.")
    if is_complete(instance_id):
        st.caption("✓ Confirmed both engines agree even on a failing input.")


# --- 5.7.9: Map Table Cell to Branch ------------------------------------------------


def _render_map_cell_to_branch(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🗺️ Map Table Cell to Branch")
    cell = sx.TABLE.cell("factor", "LPAREN")
    st.markdown(f"M[factor, LPAREN] = `{cell.productions[0].rhs_display()}`")
    real_calls = [f"match('{s}')" if _G.is_terminal(s) else f"{s}()" for s in cell.productions[0].rhs]
    options = list(real_calls) + ["term()"]
    picked = st.multiselect("What would the equivalent recursive-descent branch inside factor() call, IN ORDER?", options, key=f"{instance_id}_guess")
    if picked:
        if picked == real_calls:
            st.success(f"Correct - factor() would call: {real_calls}")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error(f"Real branch calls: {real_calls}")
    if is_complete(instance_id):
        st.caption("✓ Mapped a real table cell directly onto its recursive-descent branch body.")


# --- 5.7.10: Run Both Views -----------------------------------------------------------


def _render_run_both_views(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🏁 Run Both Views")
    src = "int x = 3 + 4 * 2;"
    trace, tokens, terms = rt.cached_run(instance_id, src)
    rdt = rt.cached_recursive_descent(instance_id, src)
    eq = rd.compare_traces(trace, rdt)
    st.markdown(f"Table-driven accepted: {trace.accepted}  |  Recursive-descent accepted: {rdt.status == rd.STATUS_ACCEPTED}")
    st.markdown(f"Equivalent decision sequences: {eq.equivalent}")
    if st.button("Run both engines and compare", key=f"{instance_id}_run"):
        if eq.equivalent:
            st.success("Both engines independently produced IDENTICAL production-selection and match sequences.")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error(f"Divergence: {eq.issues}")
    if is_complete(instance_id):
        st.caption("✓ Ran both engines on the same program and confirmed real decision-level equivalence.")


# --- 5.7.11: Explain the Equivalence ---------------------------------------------------


def _render_explain_equivalence(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🗣️ Explain the Equivalence")
    explanation = st.text_area(
        "In your own words: why do table-driven parsing and recursive descent make the SAME predictive decisions despite using different execution mechanisms?",
        key=f"{instance_id}_explain",
    )
    if len(explanation.strip()) >= 25:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.success("Recorded.")
    if is_complete(instance_id):
        st.caption("✓ Explained the operational equivalence between the two parsing representations.")


# --- Sandbox 4: Parser Faces Observatory -----------------------------------------


_OBSERVATORY_PROGRAMS = ["print(2);", "int x = 3;", "int x = 3 + 4 * 2;", "print(x + 4);", "print((x + 2) * 3);"]


def _render_faces_observatory_sandbox(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔭 Parser Faces Observatory")
    st.caption("Same input, two independently-executing engines. Step through and compare their real decisions side by side.")
    src = st.selectbox("Program", _OBSERVATORY_PROGRAMS, key=f"{instance_id}_src")
    trace, tokens, terms = rt.cached_run(instance_id, src)
    rdt = rt.cached_recursive_descent(instance_id, src)
    eq = rd.compare_traces(trace, rdt)
    pos_key = f"{instance_id}_pos_{src}"
    pos = st.session_state.get(pos_key, 0)
    pos = max(0, min(pos, len(trace.steps) - 1))
    step = trace.steps[pos]
    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**TABLE-DRIVEN**")
        viz.render_action_footer(step)
        viz.render_stack(step.stack_after)
    with col2:
        st.markdown("**RECURSIVE-DESCENT**")
        viz.render_recursive_descent_mirror(rdt)
    c1, c2 = st.columns(2)
    if c1.button("◀ Prev", key=f"{instance_id}_prev", disabled=pos <= 0):
        st.session_state[pos_key] = pos - 1
        st.rerun()
    if c2.button("Next ▶", key=f"{instance_id}_step_next", disabled=pos >= len(trace.steps) - 1):
        st.session_state[pos_key] = pos + 1
        st.rerun()
    st.markdown(f"**Equivalence across the whole run:** {eq.equivalent}")
    if st.button("I compared both faces of this parser", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Compared table-driven and recursive-descent execution on the same real program.")
