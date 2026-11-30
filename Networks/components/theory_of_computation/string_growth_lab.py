"""Arc 10, Mission 10.1 ("From Patterns to Rules") - dispatched by
config["mode"].

Discovery before formalization (spec): the learner grows the pattern
{ε, 01, 0011, 000111, ...} by hand FIRST, only afterward sees it written
as a rule (S -> 0S1 | ε), and only afterward is told this is called a
"context-free grammar." Reuses toc_finite_memory_model.CASE_ZERO_N_ONE_N
as the running example - the SAME language Arc 7/Arc 9 already
investigated, continued here with a new representation, not duplicated.
Every "grow the string" interaction below is a REAL derivation performed
through toc_cfg_engine, never a hardcoded string.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import case_file
from components.theory_of_computation import toc_cfg_engine as e
from components.theory_of_computation import toc_cfg_model as m
from components.theory_of_computation import toc_finite_memory_model as fm

_NAMESPACE = "string_growth_lab"
_STATE_KEY = f"{_NAMESPACE}_local_state"
_CASE = fm.CASE_ZERO_N_ONE_N
_G = m.GRAMMAR_ANBN
_S_GROW = next(p for p in _G.productions_for("S") if p.rhs == ("0", "S", "1"))
_S_STOP = next(p for p in _G.productions_for("S") if p.is_epsilon())


def _state(instance_id: str) -> dict[str, Any]:
    return st.session_state.setdefault(_STATE_KEY, {}).setdefault(instance_id, {"choices": []})


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def _mark(instance_id: str) -> None:
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode", "observe_pattern")
    dispatch = {
        "observe_pattern": _render_observe_pattern,
        "predict_next": _render_predict_next,
        "identify_recursive_step": _render_identify_recursive_step,
        "match_rule_pieces": _render_match_rule_pieces,
        "build_by_growth": _render_build_by_growth,
        "build_and_stop": _render_build_and_stop,
        "not_a_reading_machine": _render_not_a_reading_machine,
        "misconception_check": _render_misconception_check,
    }
    renderer = dispatch.get(mode)
    if renderer is None:
        st.error(f"Unknown string_growth_lab mode: '{mode}'")
        return
    case_file.ensure_case(_CASE, arc_label="Arc 10")
    renderer(config)


def _render_observe_pattern(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "observe")
    st.markdown("#### 🔎 A Family of Strings")
    st.markdown("The Case File's **Blocks That Must Match** investigation (0ⁿ1ⁿ) keeps coming up. Look at four members "
                "of this language, in order of size:")
    samples = ["ε (the empty string)", "0 1", "0 0 1 1", "0 0 0 1 1 1"]
    for s in samples:
        st.code(s, language=None)
    ack = st.checkbox("I've looked closely at how each string relates to the one before it.", key=f"{instance_id}_ack")
    if ack:
        _mark(instance_id)
        st.success("Good - keep that relationship in mind for the next stage.")
    if is_complete(instance_id):
        st.caption("✓ Observed the growing family of strings.")


def _render_predict_next(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "predict")
    st.markdown("#### 🔮 What Comes Next?")
    st.markdown("Given `000111` (3 zeros, 3 ones), which string continues this exact family?")
    choice = st.radio(
        "Your prediction:",
        ["00001111 (4 zeros, then 4 ones)", "0001111 (3 zeros, then 4 ones)", "0000111 (4 zeros, then 3 ones)"],
        key=f"{instance_id}_choice", index=None,
    )
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice.startswith("00001111"):
            _mark(instance_id)
            st.success("Correct - each new member wraps the previous one with one more 0 in front and one more 1 behind.")
        else:
            st.warning("Look again at what changed between `01` and `0011`, and between `0011` and `000111` - "
                       "the SAME thing must happen again here.")
    if is_complete(instance_id):
        st.caption("✓ Predicted the next member of the family.")


def _render_identify_recursive_step(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "recursive")
    st.markdown("#### 🪆 The Rule Refers to Itself")
    st.markdown("Every member of this family (after the empty string) is built the SAME way: "
                "**wrap a SMALLER member of the same family** with one 0 in front and one 1 behind.")
    st.markdown("`000111` = `0` + `0011` + `1` -- and `0011` is itself a smaller member of this exact family.")
    choice = st.radio(
        "What does this tell us about the rule that builds these strings?",
        ["The rule is unrelated to the smaller strings - each length needs its own separate rule.",
         "The rule builds a larger member out of a SMALLER member of the SAME family - it refers to itself.",
         "The rule only works for even-length strings."],
        key=f"{instance_id}_choice", index=None,
    )
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if "refers to itself" in choice:
            _mark(instance_id)
            st.success("Correct - this self-reference is exactly what makes the rule RECURSIVE.")
        else:
            st.warning("Reconsider: `000111` was built directly from `0011`, a smaller member of this same family.")
    if is_complete(instance_id):
        st.caption("✓ Identified the recursive step.")


def _render_match_rule_pieces(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "match")
    st.markdown("#### 🧩 Writing the Rule Down")
    st.markdown("Here is that same idea, written as a rule: `S → 0 S 1`  and  `S → ε`")
    st.markdown("`S` stands for **any member of this family** (including smaller ones referred to inside the rule).")
    col1, col2 = st.columns(2)
    p1 = col1.selectbox("`S → 0 S 1` means:", ["", "Wrap a smaller S with a 0 in front and a 1 behind.",
                                                "Stop - produce nothing more.", "Replace S with just 0."],
                         key=f"{instance_id}_p1", index=0)
    p2 = col2.selectbox("`S → ε` means:", ["", "Wrap a smaller S with a 0 in front and a 1 behind.",
                                            "Stop - produce nothing more.", "Replace S with just 0."],
                         key=f"{instance_id}_p2", index=0)
    if st.button("Check", key=f"{instance_id}_check") and p1 and p2:
        if p1.startswith("Wrap") and p2.startswith("Stop"):
            _mark(instance_id)
            st.success("Correct - `0 S 1` grows the string; `ε` is how the recursion ends.")
        else:
            st.warning("One rule grows the string by wrapping a smaller S; the other rule ends the recursion. Match them accordingly.")
    if is_complete(instance_id):
        st.caption("✓ Matched the informal idea to the written rule.")


def _render_build_by_growth(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "build")
    st.markdown("#### 🏗️ String Growth Lab")
    st.markdown("Build a member of this family yourself: repeatedly choose to GROW (`S → 0 S 1`) or STOP (`S → ε`).")
    state = _state(instance_id)
    trace = e.derive_leftmost(_G, state["choices"])
    form = trace.final_form()
    st.markdown(f"**Current sentential form:** `{m.display_string(form)}`" if form != ("S",) else "**Current sentential form:** `S`")
    still_open = e.leftmost_index(_G, form) is not None
    if still_open:
        col1, col2 = st.columns(2)
        if col1.button("Grow (0 S 1)", key=f"{instance_id}_grow"):
            state["choices"].append(_S_GROW)
            st.rerun()
        if col2.button("Stop (ε)", key=f"{instance_id}_stop"):
            state["choices"].append(_S_STOP)
            st.rerun()
    else:
        final = m.display_string(form)
        st.success(f"Finished - you built `{final}`, a genuine member of this family.")
        case_file.record_arc10_generated_example(_CASE.id, final)
        if st.button("Mark this stage complete", key=f"{instance_id}_done"):
            _mark(instance_id)
    if st.button("Restart", key=f"{instance_id}_restart"):
        state["choices"] = []
        st.rerun()
    if is_complete(instance_id):
        st.caption("✓ Built a string yourself, one real rule-application at a time.")


def _render_build_and_stop(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "buildstop")
    st.markdown("#### 🎯 Build Exactly This Many")
    target_n = config.get("target_n", 3)
    st.markdown(f"This time, build the member with exactly **{target_n}** zeros and **{target_n}** ones, then stop.")
    state = _state(instance_id)
    trace = e.derive_leftmost(_G, state["choices"])
    form = trace.final_form()
    st.markdown(f"**Current form:** `{m.display_string(form) if form != ('S',) else 'S'}`")
    still_open = e.leftmost_index(_G, form) is not None
    grow_count = sum(1 for c in state["choices"] if c == _S_GROW)
    if still_open:
        col1, col2 = st.columns(2)
        if col1.button("Grow (0 S 1)", key=f"{instance_id}_grow"):
            state["choices"].append(_S_GROW)
            st.rerun()
        if col2.button("Stop (ε)", key=f"{instance_id}_stop"):
            state["choices"].append(_S_STOP)
            st.rerun()
    else:
        final = m.display_string(form)
        if grow_count == target_n:
            st.success(f"Exactly right - `{final}` has {target_n} zeros and {target_n} ones.")
            _mark(instance_id)
        else:
            st.warning(f"`{final}` doesn't have exactly {target_n} of each yet - restart and try again.")
    if st.button("Restart", key=f"{instance_id}_restart"):
        state["choices"] = []
        st.rerun()
    if is_complete(instance_id):
        st.caption("✓ Built a specific, targeted member of the family by choosing when to stop.")


def _render_not_a_reading_machine(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "notreading")
    st.markdown("#### 🚫 This Rule Does Not Read Anything")
    st.markdown("Contrast: a DFA/NFA (Arc 2-4) starts with an input string ALREADY WRITTEN, and reads it "
                "symbol by symbol, left to right, deciding accept/reject.")
    st.markdown("The rule `S → 0 S 1 | ε` starts with NOTHING but the symbol `S`, and BUILDS a string outward. "
                "There is no input conveyor here at all.")
    choice = st.radio(
        "Does the rule S → 0S1 | ε ever read an input string, the way a DFA does?",
        ["Yes - it reads the string left to right, just like a DFA.",
         "No - it starts from S and GENERATES a string; there is nothing to read."],
        key=f"{instance_id}_choice", index=None,
    )
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice.startswith("No"):
            _mark(instance_id)
            st.success("Correct - a grammar is a rule system for BUILDING strings, not a machine for reading them.")
        else:
            st.warning("Look again - the rule never inspects an existing string; it starts from S and grows outward.")
    if is_complete(instance_id):
        st.caption("✓ Distinguished 'a rule that builds' from 'a machine that reads'.")


def _render_misconception_check(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "misconception")
    st.markdown("#### ⚠️ One More Check")
    st.markdown("In a completed derivation of `0011`, does the symbol `S` appear anywhere in the FINAL string?")
    choice = st.radio(
        "Your answer:",
        ["Yes, S is part of the final string.", "No - S is a placeholder for unfinished structure; "
         "once the derivation is complete, no S remains."],
        key=f"{instance_id}_choice", index=None,
    )
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice.startswith("No"):
            _mark(instance_id)
            st.success("Correct - a nonterminal like S represents unfinished structure, never a symbol in the finished string.")
        else:
            st.warning("Trace through the derivation again: the completed string `0011` contains only 0s and 1s.")
    if is_complete(instance_id):
        st.caption("✓ Confirmed nonterminals never survive into a completed string.")
