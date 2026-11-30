"""Arc 9 capstone, Mission 9.7 ("The Stack Machine Investigator") -
dispatched by config["mode"].

A fresh language, not reused verbatim from earlier Arc 9 missions:
L = { aⁿ bᵐ cⁿ : n, m ≥ 0 } (toc_pda_model.ALL_REFERENCE_PDAS["abc_capstone"]).
No machine is given up front - the learner reasons about memory need,
invariant, alphabet, and construction, then builds, tests, attacks, and
defends against the real engine.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import case_file, toc_model as m
from components.theory_of_computation import toc_pda_model as pm
from components.theory_of_computation import pda_graph
from components.theory_of_computation import pda_stack_view as sv

_NAMESPACE = "pda_investigator"
_STATE_KEY = f"{_NAMESPACE}_local_state"
_PDA = pm.ALL_REFERENCE_PDAS["abc_capstone"]
_MODE = pm.ACCEPT_EMPTY_STACK

CASE_ABC = m.LanguageCase(
    id="case9_abc", case_number="#022", title="Three Phases, One Ledger",
    alphabet=["a", "b", "c"],
    hidden_rule=m.Rule(m.RULE_CONTAINS_PATTERN, {"pattern": "a^n-b^m-c^n (placeholder, see pda_investigator.py docstring)"}),
    specimens=["", "b", "ac", "abc", "aabbcc", "aaccc", "aabc", "cba"],
)


def _state(instance_id: str) -> dict[str, Any]:
    return st.session_state.setdefault(_STATE_KEY, {}).setdefault(instance_id, {})


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode", "case_introduction")
    dispatch = {
        "case_introduction": _render_case_introduction,
        "memory_diagnosis_and_invariant": _render_memory_diagnosis_and_invariant,
        "stack_alphabet": _render_stack_alphabet,
        "push_phase": _render_push_phase,
        "pop_match_phase": _render_pop_match_phase,
        "optional_guess": _render_optional_guess,
        "accepted_execution": _render_accepted_execution,
        "attack_the_machine": _render_attack_the_machine,
        "final_defense": _render_final_defense,
    }
    renderer = dispatch.get(mode)
    if renderer is None:
        st.error(f"Unknown pda_investigator mode: '{mode}'")
        return
    case_file.ensure_case(CASE_ABC, arc_label="Arc 9")
    renderer(config)


# --- 9.7.1: case introduction --------------------------------------------------


def _render_case_introduction(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "intro")
    st.markdown("#### 📁 Case #022: Three Phases, One Ledger")
    st.markdown("**L = { aⁿ bᵐ cⁿ : n, m ≥ 0 }** - equal numbers of a's and c's, any number of b's in between.")
    st.markdown("**Belongs:** `` (empty), `b`, `ac`, `abc`, `aabbcc`, `aaccc`")
    st.markdown("**Does not belong:** `aabc` (2 a's, 1 c), `cba` (wrong order)")
    if st.button("I've reviewed the case", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)

    if is_complete(instance_id):
        st.caption("✓ Reviewed the fresh case.")


# --- 9.7.2+9.7.3 (merged): memory diagnosis and stack invariant -------------


def _render_memory_diagnosis_and_invariant(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "diagnosis")
    st.markdown("#### 🩺 Memory Diagnosis")
    q1 = st.radio("What should FINITE CONTROL remember?", ["Which phase we're in (a-reading, b-reading, or c-reading).",
                                                              "The exact count of a's."],
                   key=f"{instance_id}_q1", index=None)
    q2 = st.radio("What should the STACK remember?", ["One marker per unmatched a, awaiting its c.",
                                                          "The b's read so far."],
                   key=f"{instance_id}_q2", index=None)
    st.markdown("State the invariant: \"Each ___ on the stack means one unmatched ___.\"")
    blank1 = st.text_input("First blank:", key=f"{instance_id}_b1")
    blank2 = st.text_input("Second blank:", key=f"{instance_id}_b2")
    if st.button("Check", key=f"{instance_id}_check"):
        if (q1 and q1.startswith("Which phase") and q2 and q2.startswith("One marker")
                and blank1.strip().upper() in ("A", "STACK SYMBOL A") and "a" in blank2.strip().lower()):
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            case_file.set_arc9_stack_invariant(CASE_ABC.id, "c-reading phase", "A", "one unmatched a")
            case_file.set_arc9_finite_control_role(CASE_ABC.id, "tracks the current phase (a/b/c)")
            case_file.set_arc9_stack_role(CASE_ABC.id, "counts unmatched a's")
            st.success("Correct diagnosis and invariant.")
        else:
            st.warning("Reconsider - the stack symbol representing an unmatched 'a' should appear in both blanks' spirit.")

    if is_complete(instance_id):
        st.caption("✓ Diagnosed the memory need and stated the invariant.")


# --- 9.7.4: stack alphabet -----------------------------------------------------


def _render_stack_alphabet(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "alphabet")
    st.markdown("#### 🔤 Choose the Stack Alphabet")
    picks = st.multiselect("Which symbols does the stack actually need?", ["A", "B", "C", "Z0"], key=f"{instance_id}_picks")
    if st.button("Check", key=f"{instance_id}_check"):
        if set(picks) == {"A", "Z0"}:
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            case_file.set_arc9_stack_alphabet(CASE_ABC.id, ["A", "Z0"], "Z0")
            st.success("Correct - only A (for unmatched a's) and the bottom marker Z0 are needed; b's never touch the stack.")
        else:
            st.warning("Reconsider - what does the machine actually need to push, given the invariant?")

    if is_complete(instance_id):
        st.caption("✓ Chose a minimal, correct stack alphabet.")


# --- 9.7.5: push phase ----------------------------------------------------------


def _render_push_phase(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "pushphase")
    st.markdown("#### ⬆️ The a-Phase")
    top = st.selectbox("Required top when reading 'a' (two cases exist - pick one to build):", ["Z0", "A"], key=f"{instance_id}_top", index=None)
    push = st.selectbox("New top after reading 'a':", ["Z0", "A"], key=f"{instance_id}_push", index=None)
    if st.button("Check", key=f"{instance_id}_check"):
        if push == "A":
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            case_file.record_arc9_transition_rule(CASE_ABC.id, "q_a", "a", top or "Z0", "q_a", [top or "Z0", "A"])
            st.success("Correct - every 'a' pushes one A, regardless of what was already on top.")
        else:
            st.warning("Reconsider - reading 'a' should create a new unmatched-a obligation.")

    if is_complete(instance_id):
        st.caption("✓ Built the a-phase push transition.")


# --- 9.7.6: pop/match phase ------------------------------------------------------


def _render_pop_match_phase(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "popphase")
    st.markdown("#### ⬇️ The c-Phase")
    choice = st.radio("Reading 'c' with top 'A' should:", ["Push another A.", "Pop the A (discharge one unmatched a)."],
                       key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice.startswith("Pop the A"):
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            case_file.record_arc9_transition_rule(CASE_ABC.id, "q_c", "c", "A", "q_c", [])
            st.success("Correct.")
        else:
            st.warning("Reconsider - 'c' should discharge an obligation, not create one.")

    if is_complete(instance_id):
        st.caption("✓ Built the c-phase pop transition.")


# --- 9.7.7: optional guess (judge whether nondeterminism is needed) --------------


def _render_optional_guess(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "guess")
    st.markdown("#### 🤔 Does This Machine Need to Guess?")
    st.markdown("Reading a 'b' unambiguously signals the phase switch. Reading the first 'c' (with no b's read) "
                "also unambiguously signals it, directly from the a-phase.")
    choice = st.radio("Does this construction require any nondeterministic epsilon guess?",
                       ["Yes, the machine must guess when the b-phase ends.",
                        "No - every phase change is triggered by a real, unambiguous input symbol; "
                        "no guessing is needed here."],
                       key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice.startswith("No"):
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            case_file.set_arc9_nondeterminism_role(CASE_ABC.id, "not needed - every phase change is signaled by a real symbol")
            st.success("Correct - unlike Mission 9.5's palindrome, this language never needs a guess. "
                       "Nondeterminism should only be added when a language genuinely requires it.")
        else:
            st.warning("Reconsider - what actually triggers each phase change here?")

    if is_complete(instance_id):
        st.caption("✓ Correctly judged that no nondeterminism is needed here.")


# --- 9.7.8: accepted execution ----------------------------------------------------


def _render_accepted_execution(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "execution")
    st.markdown("#### ▶️ Full Execution Trace")
    st.plotly_chart(pda_graph.render_figure(_PDA, current_state=_PDA.start), use_container_width=True, key=f"{instance_id}_g")
    w = st.selectbox("Choose a string to execute:", ["aabbcc", "ac", "b", ""], key=f"{instance_id}_w", index=None)
    if w is not None:
        run = pm.run_deterministic(_PDA, w, _MODE, max_steps=30)
        for i, c in enumerate(run.configurations):
            st.markdown(f"C{i}: state=`{c.state}`, input=`{c.remaining_input or 'ε'}`, stack=`{''.join(c.stack.display_top_to_bottom())}`")
        st.markdown(f"Final status: **{run.status}**")
        if st.button("Confirm", key=f"{instance_id}_confirm"):
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            case_file.set_arc9_machine(CASE_ABC.id, "a^n b^m c^n matcher", len(_PDA.states), len(_PDA.transitions))

    if is_complete(instance_id):
        st.caption("✓ Traced a full accepted execution.")


# --- 9.7.9: attack the machine ----------------------------------------------------


_ATTACK_STRINGS = {
    "aaabbc": False,   # too many a's relative to c's
    "aabbccc": False,  # too many c's
    "abcabc": False,   # premature phase switch back to a
    "aabb": False,     # no c's, but a's were pushed
}


def _render_attack_the_machine(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "attack")
    st.markdown("#### ⚔️ Attack the Machine")
    st.markdown("Predict whether each adversarial string is accepted, then check against the real machine.")
    all_correct = True
    for w, expected in _ATTACK_STRINGS.items():
        pred = st.radio(f"`{w}`:", ["Accepted", "Rejected"], key=f"{instance_id}_{w}", index=None, horizontal=True)
        if pred is None:
            all_correct = False
        elif (pred == "Accepted") != expected:
            all_correct = False
    if st.button("Check all", key=f"{instance_id}_check"):
        if all_correct:
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            for w, expected in _ATTACK_STRINGS.items():
                actual = pm.run_deterministic(_PDA, w, _MODE, max_steps=30).status == "accepted"
                case_file.record_arc9_attack_string(CASE_ABC.id, w, expected, actual)
            st.success("All predictions correct - every attack string classified accurately.")
        else:
            st.warning("Some predictions are wrong or incomplete - trace each string against the invariant.")

    if is_complete(instance_id):
        st.caption("✓ Correctly predicted every adversarial string.")


# --- 9.7.10: final defense ----------------------------------------------------------


def _render_final_defense(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "defense")
    st.markdown("#### 🗂️ Final Defense")
    text = st.text_area(
        "Explain: finite control's role, the stack's role, the stack invariant, and why no nondeterminism "
        "was needed for this machine.", key=f"{instance_id}_defense", height=140,
    )
    if st.button("Submit final defense", key=f"{instance_id}_submit") and text.strip():
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        case_file.set_arc9_final_defense(CASE_ABC.id, text.strip())
        st.success("Final defense recorded. Arc 9 complete.")

    if is_complete(instance_id):
        st.caption("✓ Submitted the structured final defense.")
    case_file.render_summary(CASE_ABC.id)
