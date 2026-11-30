"""Arc 8, Mission 8.1 ("Finite Memory, Infinite Length") - dispatched by
config["mode"].

The Pumping Machine: a REAL DFA (toc_dfa_model.ALL_REFERENCE_DFAS["case_c"],
"exactly two a's") is executed on a witness string, the forced state
repetition within the first p = len(states) symbols is located, and the
learner extracts the resulting x/y/z decomposition and pumps it - watching
that, because y corresponds to a genuine cycle in a REAL machine, every
pumped string stays in the language. This is the concrete, worked case
Arc 8's non-regularity missions (8.2/8.3) will contrast against.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import case_file, dfa_graph
from components.theory_of_computation import toc_dfa_model as dm
from components.theory_of_computation import toc_pumping_model as pm

_NAMESPACE = "pumping_machine"
_STATE_KEY = f"{_NAMESPACE}_local_state"

_DFA = dm.ALL_REFERENCE_DFAS["case_c"]
_PRED = dm.INDEPENDENT_PREDICATES["case_c"]
_CASE = None  # resolved lazily below to avoid a hard import-order dependency
_WITNESS = "baabb"
_P = len(_DFA.states)  # 4


def _case():
    global _CASE
    if _CASE is None:
        from components.theory_of_computation import toc_model as m
        _CASE = m.CASE_C
    return _CASE


def _state(instance_id: str) -> dict[str, Any]:
    return st.session_state.setdefault(_STATE_KEY, {}).setdefault(instance_id, {})


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode", "repetition_motivation")
    dispatch = {
        "repetition_motivation": _render_repetition_motivation,
        "locate_repeat": _render_locate_repeat,
        "extract_xyz": _render_extract_xyz,
        "pump_it": _render_pump_it,
        "why_always_true": _render_why_always_true,
        "constraint_check": _render_constraint_check,
        "formal_statement_match": _render_formal_statement_match,
        "case_file_record": _render_case_file_record,
    }
    renderer = dispatch.get(mode)
    if renderer is None:
        st.error(f"Unknown pumping_machine mode: '{mode}'")
        return
    case_file.ensure_case(_case(), arc_label="Arc 8")
    renderer(config)


def _trace_states(w: str) -> list[str]:
    states = [_DFA.start]
    cur = _DFA.start
    for ch in w:
        cur = dm.step(_DFA, cur, ch)
        states.append(cur)
    return states


# --- 8.1.1: motivation - forced repetition -----------------------------------


def _render_repetition_motivation(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "motivation")
    st.markdown("#### ⚙️ The Pumping Machine")
    st.markdown(f"**Language:** {dm.LANGUAGE_DESCRIPTIONS['case_c']}. This machine has "
                f"**{_P} states**: {', '.join(_DFA.states)}.")
    st.plotly_chart(dfa_graph.render_figure(_DFA), use_container_width=True, key=f"{instance_id}_g")

    st.markdown(f"**Witness string:** `{_WITNESS}` (in the language: {_PRED(_WITNESS)}). "
                f"Look at the first **p = {_P}** symbols: `{_WITNESS[:_P]}`.")
    trace = _trace_states(_WITNESS[:_P])
    st.markdown(f"Reading those {_P} symbols visits **{len(trace)} configurations** "
                f"(the start state plus one after each symbol): {' -> '.join(trace)}")

    choice = st.radio(
        "This machine has only 4 distinct states, but reading the first 4 symbols visits 5 configurations. What must happen?",
        ["Some state must repeat somewhere in that sequence (pigeonhole).",
         "Nothing special - 5 configurations across 4 states is always possible without repeats.",
         "The machine must be broken."],
        key=f"{instance_id}_choice", index=None,
    )
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice.startswith("Some state must repeat"):
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success("Exactly - this is the same pigeonhole argument from Arc 7, now applied inside a single run.")
        else:
            st.warning("Reconsider: 5 configurations cannot all be distinct among only 4 states.")

    if is_complete(instance_id):
        st.caption("✓ Connected the pigeonhole principle to forced state repetition within one run.")


# --- 8.1.2: locate the actual repeat -----------------------------------------


def _render_locate_repeat(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "locate")
    st.markdown("#### 🔁 Locate the Repeat")
    prefix = _WITNESS[:_P]
    trace = _trace_states(prefix)
    st.markdown(f"Witness prefix: `{prefix}` — configurations: {' -> '.join(f'q{i}={s}' for i, s in enumerate(trace))}")
    positions = list(range(len(trace)))
    col1, col2 = st.columns(2)
    with col1:
        pos_a = st.selectbox("Earlier position where a state is first seen:", positions,
                              key=f"{instance_id}_a", index=None, format_func=lambda i: f"q{i} = {trace[i]}")
    with col2:
        pos_b = st.selectbox("Later position where the SAME state repeats:", positions,
                              key=f"{instance_id}_b", index=None, format_func=lambda i: f"q{i} = {trace[i]}")
    if st.button("Check", key=f"{instance_id}_check") and pos_a is not None and pos_b is not None:
        if pos_a < pos_b and trace[pos_a] == trace[pos_b]:
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success(f"Correct: state {trace[pos_a]!r} repeats at positions {pos_a} and {pos_b}.")
        else:
            st.warning("Pick two positions, earlier before later, where the machine is in the exact same state.")

    if is_complete(instance_id):
        st.caption("✓ Located a genuine repeated configuration.")


# --- 8.1.3: extract x, y, z --------------------------------------------------


def _render_extract_xyz(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "extract")
    st.markdown("#### ✂️ Extract x, y, z")
    prefix = _WITNESS[:_P]
    st.markdown(f"Witness: `{_WITNESS}` — the repeat you found sits inside the prefix `{prefix}` "
                f"(state `ZERO` at position 0 and position 1, since the first symbol is 'b').")
    st.markdown("Split `w` into three pieces: **x** (before the repeat), **y** (the repeated loop), **z** (everything after).")
    x = st.text_input("x:", key=f"{instance_id}_x", placeholder="")
    y = st.text_input("y:", key=f"{instance_id}_y", placeholder="b")
    z = st.text_input("z:", key=f"{instance_id}_z", placeholder="aabb")
    if st.button("Check decomposition", key=f"{instance_id}_check"):
        v = pm.validate_decomposition(_WITNESS, _P, pm.PumpingDecomposition(x, y, z))
        if v.valid and x == "" and y == "b":
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success("Correct: x='' , y='b' (the self-loop on ZERO), z='aabb'.")
        elif v.valid:
            st.info("That decomposition satisfies the constraints, but doesn't match the specific repeat you located. "
                     "Try x='', y='b', z='aabb'.")
        else:
            st.warning("Reasons this split fails: " + "; ".join(r for r in v.reasons if "correctly" not in r and "<=" not in r and "> 0" not in r))
            for r in v.reasons:
                st.caption(r)

    if is_complete(instance_id):
        st.caption("✓ Extracted a real x/y/z decomposition from the repeated configuration.")


# --- 8.1.4: pump it -----------------------------------------------------------


def _render_pump_it(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "pump")
    st.markdown("#### 🔄 Pump It")
    d = pm.PumpingDecomposition("", "b", "aabb")
    i = st.slider("Choose a pumping amount i:", 0, 5, 1, key=f"{instance_id}_i")
    pumped = d.pump(i)
    st.markdown(f"`xy^{i}z` = `{pumped}`")
    predicted = st.radio("Will this pumped string still be in the language (exactly two a's)?",
                          ["Yes, it stays in the language", "No, it leaves the language"],
                          key=f"{instance_id}_predict", index=None)
    if st.button("Reveal", key=f"{instance_id}_reveal") and predicted is not None:
        actual = _PRED(pumped)
        correct = ("Yes" in predicted) == actual
        st.markdown(f"Actual membership of `{pumped}`: **{'IN' if actual else 'NOT IN'}** language.")
        if correct:
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success("Your prediction matched - pumping 'b' never touches the a-count.")
        else:
            st.warning("Reconsider - y='b' never changes the number of a's in the string.")

    if is_complete(instance_id):
        st.caption("✓ Verified pumping this y leaves the a-count (and thus membership) unchanged.")


# --- 8.1.5: why always true ---------------------------------------------------


def _render_why_always_true(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "why")
    st.markdown("#### 💡 Why Does It Always Stay In?")
    st.markdown("y = 'b' takes the machine from state ZERO back to state ZERO - it is a genuine **cycle** in the graph.")
    choice = st.radio(
        "Why must xy^i z be accepted for EVERY i, whenever y corresponds to a real cycle back to the same state?",
        ["Because repeating a cycle just re-enters the same state, so the rest of the computation (z) proceeds identically.",
         "Because the machine happens to accept most strings.",
         "It isn't always true - it only worked for this specific i."],
        key=f"{instance_id}_choice", index=None,
    )
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice.startswith("Because repeating a cycle"):
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success("Exactly - a cycle back to the same state can be looped any number of times without changing what happens next.")
        else:
            st.warning("Think about what a cycle back to the SAME state means for the rest of the run.")

    if is_complete(instance_id):
        st.caption("✓ Connected 'y is a cycle back to the same state' to 'xy^i z accepted for every i'.")


# --- 8.1.6: constraint check on several candidate decompositions -------------


_CANDIDATES = [
    ("", "ba", "abb", False, "|y|=2 but 'ba' is not a self-loop pattern in this proof - still, check the FORMAL constraints, not intuition."),
    ("ba", "", "abb", False, "|y| = 0, which the Pumping Lemma constraint |y| > 0 forbids."),
    ("baab", "b", "", True, "|xy| = 5 > p = 4 - this violates |xy| <= p."),
    ("", "b", "aabb", True, "x+y+z reconstructs w, |xy|=1<=4, |y|=1>0 - all constraints hold."),
]


def _render_constraint_check(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "constraints")
    st.markdown("#### ✅ Constraint Check")
    st.markdown(f"For w = `{_WITNESS}`, p = {_P}, classify each candidate decomposition as VALID or INVALID "
                "against the Pumping Lemma's own constraints (w=xyz, |xy|<=p, |y|>0).")
    answers = []
    for idx, (x, y, z, expected_valid, _reason) in enumerate(_CANDIDATES):
        label = f"x={x!r}, y={y!r}, z={z!r}"
        pick = st.radio(label, ["VALID", "INVALID"], key=f"{instance_id}_c{idx}", index=None, horizontal=True)
        answers.append(pick)
    if st.button("Check all", key=f"{instance_id}_check"):
        results = []
        for (x, y, z, expected_valid, reason), pick in zip(_CANDIDATES, answers):
            actual_valid = pm.validate_decomposition(_WITNESS, _P, pm.PumpingDecomposition(x, y, z)).valid
            expected_label = "VALID" if actual_valid else "INVALID"
            results.append(pick == expected_label)
        if all(results) and None not in answers:
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success("All correct.")
        else:
            st.warning("Some classifications are off - recheck |xy|<=p and |y|>0 for each.")
            for (x, y, z, expected_valid, reason), pick, ok in zip(_CANDIDATES, answers, results):
                if not ok:
                    st.caption(f"x={x!r}, y={y!r}, z={z!r}: {reason}")

    if is_complete(instance_id):
        st.caption("✓ Correctly classified every candidate decomposition against the formal constraints.")


# --- 8.1.7: match the formal statement ---------------------------------------


def _render_formal_statement_match(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "match")
    st.markdown("#### 📜 Match the Formal Statement")
    st.markdown("Match each piece of the Pumping Lemma's formal statement to its plain-English meaning.")
    quantifiers = list(pm.PUMPING_LEMMA_QUANTIFIERS)
    descriptions = [q.description for q in quantifiers]
    picks = []
    for q in quantifiers:
        pick = st.selectbox(f"`{q.symbol}` means:", descriptions, key=f"{instance_id}_{q.id}", index=None)
        picks.append(pick)
    if st.button("Check", key=f"{instance_id}_check"):
        if picks == descriptions:
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success("All matched correctly - this is the full formal Pumping Lemma statement.")
        else:
            st.warning("Some matches are off - re-read each symbol carefully.")

    if is_complete(instance_id):
        st.caption("✓ Matched every symbol in the formal statement to its meaning.")


# --- 8.1.8: Case File record ---------------------------------------------------


def _render_case_file_record(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "record")
    st.markdown("#### 🗂️ Case File: Record the Pumping Setup")
    st.markdown(f"Case **{_case().title}** ({_case().case_number}) now has a genuine pumping decomposition on record.")
    if st.button("Record to Case File", key=f"{instance_id}_record"):
        case_file.set_arc8_pumping_setup(_case().id, _P, _WITNESS)
        case_file.record_arc8_decomposition(_case().id, "", "b", "aabb")
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.success("Recorded pumping length, witness, and decomposition to the Case File.")

    if is_complete(instance_id):
        st.caption("✓ Case File updated with this mission's pumping setup.")
    case_file.render_summary(_case().id)
