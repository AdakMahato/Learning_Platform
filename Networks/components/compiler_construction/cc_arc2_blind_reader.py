"""Mission 2.1 "The Blind Reader": creates the lexical-analysis problem
before regex/automata are introduced - a raw character stream, a moving
source cursor, and the "recognize vs. classify vs. advance" distinction.

Modes via config["mode"]:
    "unreadable_tape"    - 2.1.1: raw character stream + cursor.
    "where_does_it_end"  - 2.1.2: boundary marking, answer withheld.
    "false_start"        - 2.1.3: whitespace-only scanning fails.
    "character_by_character" - 2.1.4: scanner-pointer visualization.
    "what_is_a_lexical_rule" - 2.1.5.
    "recognition_before_naming" - 2.1.6: toy "one or more digits" rule.
    "recognizers_job"    - 2.1.7: recognition vs. meaning (misconception).
    "three_jobs"         - 2.1.8: recognize/classify/advance, learner-driven.
    "formalize"          - 2.1.9.
    "completion_check"   - 2.1.10: structured demonstration, not MCQ.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.compiler_construction import cc_forge_state as forge

_NAMESPACE = "cc_arc2_blind_reader"

_PRIMARY_SOURCE = "int total = 25;"


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode")
    dispatch = {
        "unreadable_tape": _render_unreadable_tape,
        "where_does_it_end": _render_where_does_it_end,
        "false_start": _render_false_start,
        "character_by_character": _render_character_by_character,
        "what_is_a_lexical_rule": _render_what_is_a_lexical_rule,
        "recognition_before_naming": _render_recognition_before_naming,
        "recognizers_job": _render_recognizers_job,
        "three_jobs": _render_three_jobs,
        "formalize": _render_formalize,
        "completion_check": _render_completion_check,
    }
    fn = dispatch.get(mode)
    if fn is None:
        st.error(f"Unknown cc_arc2_blind_reader mode: '{mode}'")
        return
    fn(config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


# --- 2.1.1: The Unreadable Tape ----------------------------------------------


def _render_unreadable_tape(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 📼 The Unreadable Tape")
    st.markdown(
        "The Reader Bay just received this raw character stream. No boundaries, no names - "
        "just characters, one after another."
    )
    st.code(" ".join(_PRIMARY_SOURCE), language=None)
    idx = st.slider("Move the source cursor", 0, len(_PRIMARY_SOURCE) - 1, 0, key=f"{instance_id}_cursor")
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    window_start, window_end = max(0, idx - 4), min(len(_PRIMARY_SOURCE), idx + 5)
    window = "".join(f"[{ch}]" if i == idx else ch for i, ch in enumerate(_PRIMARY_SOURCE[window_start:window_end], start=window_start))
    st.code(f"...{window}...", language=None)
    st.caption(f"Cursor at index {idx}. No meaningful pieces have been identified yet - that's the problem we're about to solve.")
    if is_complete(instance_id):
        st.caption("✓ Explored the raw, unreadable character tape.")


# --- 2.1.2: Where Does One Thing End? ----------------------------------------


_BOUNDARY_EXAMPLES = ("total", "25", "int", "int2", "print2", "// total")


def _render_where_does_it_end(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    state = st.session_state.setdefault(f"{_NAMESPACE}_boundary_instances", {}).setdefault(instance_id, {})
    st.markdown("#### ❓ Where Does One Thing End?")
    st.caption("Inspect each fragment. Mark where YOU think it ends, before any answer is revealed.")
    for ex in _BOUNDARY_EXAMPLES:
        st.code(ex, language=None)
        key = f"{instance_id}_{ex}"
        guess = st.slider(f"End position for `{ex}`", 1, len(ex), len(ex), key=key)
        state[ex] = guess
    if len(state) == len(_BOUNDARY_EXAMPLES):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.info("Hold onto your guesses - the next stage will show why 'scan until whitespace' alone can't answer this reliably.")
    if is_complete(instance_id):
        st.caption("✓ Marked boundaries for every fragment.")


# --- 2.1.3: The False Start ---------------------------------------------------


def _render_false_start(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🚫 The False Start")
    st.markdown("**Hypothesis being tested:** \"Just scan until whitespace.\"")
    for src in ("x=4;", "print(x);"):
        st.code(src, language=None)
    st.markdown("**How many separate lexical units do you think are in `x=4;`?**")
    guess = st.number_input("Your count", min_value=1, max_value=10, step=1, key=f"{instance_id}_count")
    if st.button("Reveal", key=f"{instance_id}_reveal"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.warning(
            f"There are actually **4** units here (`x`, `=`, `4`, `;`) - all with **zero whitespace** between them. "
            "'Scan until whitespace' would treat the whole thing as one blob. Whitespace is not required to "
            "separate lexical units."
        )
    if is_complete(instance_id):
        st.caption("✓ Refuted the 'scan until whitespace' hypothesis.")


# --- 2.1.4: Character by Character -------------------------------------------


def _scanner_state(instance_id: str) -> dict[str, Any]:
    return st.session_state.setdefault(f"{_NAMESPACE}_scanner_instances", {}).setdefault(instance_id, {"pos": 0})


def _render_character_by_character(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    state = _scanner_state(instance_id)
    src = "x=4;"
    pos = state["pos"]
    st.markdown("#### 🔍 Character by Character")
    consumed = src[:pos]
    current = src[pos] if pos < len(src) else "(end)"
    candidate = src[pos:pos + 1]
    line, col = 1, pos + 1
    st.markdown(f"**Consumed prefix:** `{consumed}`  **Current character:** `{current}`  **Candidate region:** `{candidate}`")
    st.caption(f"Line {line}, Column {col}")
    b1, b2 = st.columns(2)
    if b1.button("Advance cursor →", key=f"{instance_id}_adv", disabled=pos >= len(src)):
        state["pos"] = pos + 1
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()
    if b2.button("Reset", key=f"{instance_id}_reset"):
        state["pos"] = 0
        st.rerun()
    if is_complete(instance_id):
        st.caption("✓ Built the first scanner-pointer visualization.")


# --- 2.1.5: What Is a Lexical Rule? ------------------------------------------


def _render_what_is_a_lexical_rule(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 📖 What Is a Lexical Rule?")
    st.markdown(
        "**Lexical rule** — a precise description of what characters form one valid lexical unit.\n\n"
        "**Pattern** — the shape a lexical rule describes (formalized as regex starting next mission).\n\n"
        "**Recognizer** — the mechanism that checks whether a candidate region fits a pattern.\n\n"
        "**Lexeme** — the actual matched characters (already defined in Arc 1)."
    )
    st.caption("This connects directly to Arc 1's frozen language contract - every keyword, identifier, literal, operator, and delimiter rule you wrote there is a lexical rule.")
    if st.button("I understand lexical rule / pattern / recognizer", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Lexical rule vocabulary introduced.")


# --- 2.1.6: Recognition Before Naming ----------------------------------------


def _one_or_more_digits(s: str) -> bool:
    return len(s) > 0 and all(ch.isdigit() for ch in s)


_TOY_CANDIDATES = ("7", "42", "007", "4x", "")


def _render_recognition_before_naming(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    state = st.session_state.setdefault(f"{_NAMESPACE}_toy_instances", {}).setdefault(instance_id, {})
    st.markdown("#### 🔢 Recognition Before Naming")
    st.caption("Toy rule: **one or more digits.** (Not regex yet - just the plain idea.)")
    for c in _TOY_CANDIDATES:
        label = c if c else "(empty string)"
        key = f"{instance_id}_{c}"
        choice = st.radio(f"`{label}` fits the rule?", ["Yes", "No"], key=key, index=None)
        if choice is not None:
            state[c] = choice
            actual = _one_or_more_digits(c)
            correct = (choice == "Yes") == actual
            st.success("Correct.") if correct else st.warning(f"Actually {'fits' if actual else 'does not fit'} the rule.")
    if len(state) == len(_TOY_CANDIDATES):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Tested the toy digit rule without any regex.")


# --- 2.1.7: The Recognizer's Job ----------------------------------------------


def _render_recognizers_job(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ⚖️ The Recognizer's Job")
    st.warning("Misconception check: a lexer determines what a PROGRAM MEANS. This is false.")
    choice = st.radio(
        "\"Does this region fit this rule?\" is a question about:",
        ["What the whole program computes", "Whether a candidate region matches a pattern - nothing more"],
        key=f"{instance_id}_q", index=None,
    )
    if choice is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if choice.startswith("Whether"):
            st.success("Correct — a recognizer only answers a narrow, local pattern-matching question. Program MEANING is a much later compiler phase's job.")
        else:
            st.error("A recognizer never determines meaning - it only checks pattern-fit for one candidate region.")
    if is_complete(instance_id):
        st.caption("✓ Separated recognition from meaning.")


# --- 2.1.8: Three Jobs --------------------------------------------------------


def _three_jobs_state(instance_id: str) -> dict[str, Any]:
    return st.session_state.setdefault(f"{_NAMESPACE}_threejobs_instances", {}).setdefault(instance_id, {"pos": 0, "log": []})


def _render_three_jobs(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    state = _three_jobs_state(instance_id)
    src = "int x"
    pos = state["pos"]
    st.markdown("#### 🎛️ Three Jobs: Recognize, Classify, Advance")
    st.code(src, language=None)
    st.markdown(f"**Position:** {pos} / {len(src)}")
    c1, c2, c3 = st.columns(3)
    if c1.button("1. Recognize", key=f"{instance_id}_rec"):
        state["log"].append(f"Recognized a candidate region starting at {pos}.")
    if c2.button("2. Classify", key=f"{instance_id}_cls"):
        state["log"].append("Classified the candidate as a lexical category.")
    if c3.button("3. Advance", key=f"{instance_id}_adv", disabled=pos >= len(src)):
        state["pos"] = min(len(src), pos + 3)
        state["log"].append(f"Advanced the cursor to {state['pos']}.")
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    for entry in state["log"][-5:]:
        st.caption(f"• {entry}")
    if is_complete(instance_id):
        st.caption("✓ Controlled recognize/classify/advance yourself.")


# --- 2.1.9: Formalize the Problem --------------------------------------------


def _render_formalize(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 📐 Formalize the Problem")
    st.markdown(
        "**Lexical analysis** — the compiler phase that divides source characters into meaningful units.\n\n"
        "**Scanner** — the component that performs lexical analysis.\n\n"
        "**Tokenization** — the process of producing a stream of classified units from characters.\n\n"
        "**Candidate match** — a region of source text a rule might accept, before arbitration decides."
    )
    if st.button("Formal vocabulary understood", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Introduced formal lexical-analysis vocabulary.")


# --- 2.1.10: Completion Check --------------------------------------------------


def _render_completion_check(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    state = st.session_state.setdefault(f"{_NAMESPACE}_final_instances", {}).setdefault(instance_id, {})
    st.markdown("#### ✅ Demonstrate Your Understanding")
    st.markdown("**1. Identify a lexical boundary:** where does `int2` end as ONE unit?")
    b1 = st.slider("Boundary position", 1, 4, 4, key=f"{instance_id}_b1")
    state["b1"] = b1

    st.markdown("**2. Distinguish recognition from meaning:** which question does a recognizer answer?")
    b2 = st.radio("Choose", ["Does this region fit the pattern?", "What will this program output?"], key=f"{instance_id}_b2", index=None)
    if b2 is not None:
        state["b2"] = b2

    st.markdown("**3. Explain in your own words: what must a scanner know to do its job?**")
    b3 = st.text_area("Your explanation", key=f"{instance_id}_b3")
    if b3.strip():
        state["b3"] = b3.strip()

    if "b1" in state and state.get("b2") == "Does this region fit the pattern?" and state.get("b3"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        forge.record_checkpoint("arc2_blind_reader", "Established the lexical-analysis problem: boundaries, recognition vs. meaning, and what a scanner needs to know.")
        st.success("Demonstrated understanding of the lexical-analysis problem.")
    elif "b2" in state and state["b2"] != "Does this region fit the pattern?":
        st.warning("Reconsider question 2 - a recognizer never answers what a program will output.")
    if is_complete(instance_id):
        st.caption("✓ Completed the Mission 2.1 demonstration.")
