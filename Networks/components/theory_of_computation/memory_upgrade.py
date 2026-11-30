"""Arc 9, Mission 9.1 ("The Memory Upgrade") - dispatched by
config["mode"].

The direct bridge from Arc 8: 0^n1^n is not regular (proved via the
Pumping Lemma there); this mission asks what kind of memory WOULD fix
that, without naming "stack" until the very end. Reuses
toc_finite_memory_model.zero_n_one_n as the running example throughout -
never re-derived here.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import case_file
from components.theory_of_computation import toc_finite_memory_model as fm
from components.theory_of_computation import toc_stack_model as sm
from components.theory_of_computation import pda_stack_view as sv
from components.theory_of_computation import toc_model as m

_NAMESPACE = "memory_upgrade"
_STATE_KEY = f"{_NAMESPACE}_local_state"
_CASE = fm.CASE_ZERO_N_ONE_N


def _state(instance_id: str) -> dict[str, Any]:
    return st.session_state.setdefault(_STATE_KEY, {}).setdefault(instance_id, {})


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode", "recall_0n1n")
    dispatch = {
        "recall_0n1n": _render_recall_0n1n,
        "more_states_fails": _render_more_states_fails,
        "growing_memory": _render_growing_memory,
        "compare_memory_and_scope": _render_compare_memory_and_scope,
        "stack_concept_intro": _render_stack_concept_intro,
        "push_pop_experiment": _render_push_pop_experiment,
        "compare_finite_vs_stack": _render_compare_finite_vs_stack,
        "propose_obligations": _render_propose_obligations,
        "introduce_pda_name": _render_introduce_pda_name,
    }
    renderer = dispatch.get(mode)
    if renderer is None:
        st.error(f"Unknown memory_upgrade mode: '{mode}'")
        return
    case_file.ensure_case(_CASE, arc_label="Arc 9")
    renderer(config)


# --- 9.1.1: recall 0^n1^n ----------------------------------------------------


def _render_recall_0n1n(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "recall")
    st.markdown("#### 🔁 What Finite State Couldn't Preserve")
    st.markdown("Arc 8 proved **0^n1^n = {0ⁿ1ⁿ : n ≥ 0}** is not regular - no DFA can recognize it.")
    st.markdown(f"Example: `000111` is in the language; `00111` is not (3 zeros, only 2 ones).")
    choice = st.radio(
        "What information, exactly, did every attempted finite-state machine fail to preserve?",
        ["The total length of the string seen so far.",
         "The arbitrary, unbounded number of 0s seen so far that still await a matching 1.",
         "Whether the string started with 0 or 1."],
        key=f"{instance_id}_choice", index=None,
    )
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice.startswith("The arbitrary, unbounded number of 0s"):
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            case_file.record_arc9_memory_need(_CASE.id, "the arbitrary, unbounded number of unmatched 0s")
            st.success("Correct - this count can grow without any fixed bound, which is exactly what a finite state set cannot track.")
        else:
            st.warning("Reconsider - a DFA has finitely many states, so it needs to distinguish arbitrarily many possible counts.")

    if is_complete(instance_id):
        st.caption("✓ Identified the unbounded-count problem.")


# --- 9.1.2: more states fails ------------------------------------------------


def _render_more_states_fails(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "morestates")
    st.markdown("#### ➕ Adding More States")
    st.markdown("Suppose we add 1,000 states, each counting one more 0. Does this fix the problem?")
    choice = st.radio(
        "What happens with a machine with N states, no matter how large N is?",
        ["It works, because N is a very large number.",
         "It still fails - a string with more than N zeros still needs to be distinguished from one with "
         "exactly N zeros, and a FIXED finite N can never be large enough for an UNBOUNDED count."],
        key=f"{instance_id}_choice", index=None,
    )
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice.startswith("It still fails"):
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success("Correct - this is exactly the Arc 8 proof again: no fixed N works, because the language requires arbitrarily many distinctions.")
        else:
            st.warning("Reconsider - N is always some SPECIFIC finite number; the language needs unboundedly many.")

    if is_complete(instance_id):
        st.caption("✓ Confirmed that more states alone cannot fix this.")


# --- 9.1.3: growing memory (unnamed) -----------------------------------------


def _render_growing_memory(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "growing")
    st.markdown("#### 📈 A Memory That Can Grow")
    st.markdown(
        "What if, instead of a FIXED number of states, the machine had access to a memory structure "
        "whose SIZE could grow as the input grows - large enough to hold as many 'unmatched 0' markers "
        "as the input actually contains, whatever that number turns out to be?"
    )
    n = st.slider("Suppose the input has this many unmatched 0s so far:", 1, 50, 5, key=f"{instance_id}_n")
    guess = st.radio(f"Could a FIXED, predetermined memory structure (chosen before seeing any input) always "
                      f"hold exactly {n} markers, for every possible n a learner might pick above?",
                      ["Yes - one fixed structure can be built large enough for any n.",
                       "No - no single FIXED size works for every possible n; the structure must genuinely grow."],
                      key=f"{instance_id}_guess", index=None)
    if st.button("Check", key=f"{instance_id}_check") and guess is not None:
        if guess.startswith("No"):
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success("Correct - move the slider to any value and the same argument applies: a fixed size, "
                       "chosen in advance, can never cover every possible n. The memory must grow with the input.")
        else:
            st.warning("Reconsider - try dragging the slider to its maximum, then imagine a string with even more 0s.")
    if is_complete(instance_id):
        st.caption("✓ Confirmed the need for growable, not merely large, memory.")


# --- 9.1.4+9.1.5 (merged): compare memory models, and why not go further ----


def _render_compare_memory_and_scope(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "comparemodels")
    st.markdown("#### ⚖️ Comparing Memory Models")
    st.markdown("Several ways to add memory to a machine:")
    options = {
        "More finite states": "Still finite - doesn't solve an unbounded-count problem.",
        "A fixed register set (e.g. 5 counters)": "Still finite in total capacity - same problem, just relabeled.",
        "Fully unrestricted random-access memory": "Would work, but jumps far ahead - this is essentially a general-purpose computer's memory.",
        "A queue (first-in, first-out)": "Grows with input, but its access order doesn't naturally match 'undo the most recent unmatched thing'.",
        "A stack (last-in, first-out)": "Grows with input AND its access order directly matches the obligations we need to track.",
    }
    picks = [st.selectbox(f"{name}:", list(options.values()), key=f"{instance_id}_{i}", index=None)
             for i, name in enumerate(options)]
    if st.button("Check", key=f"{instance_id}_check"):
        if picks == list(options.values()):
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success("Correct. We want unbounded SIZE with a SIMPLE, disciplined access rule - not unrestricted access. "
                       "Full random-access memory would solve this too, but it jumps straight to a far more powerful "
                       "computational model than this specific problem needs.")
        else:
            st.warning("Some matches are off - reconsider what each memory structure actually offers.")

    if is_complete(instance_id):
        st.caption("✓ Compared memory models and understood why we stop short of unrestricted memory here.")


# --- 9.1.6: stack concept intro ----------------------------------------------


def _render_stack_concept_intro(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "stackintro")
    st.markdown("#### 🥞 Last In, First Out")
    st.markdown("A **stack** only ever lets you touch the item most recently added - the TOP.")
    demo = sm.new_stack("Z0").push("first").push("second").push("third")
    sv.render_stack(demo, label="Example stack")
    choice = st.radio("If you remove one item right now, which one comes off?",
                       ["first", "second", "third"], key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice == "third":
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success("Correct - 'third' was pushed last, so it comes off first (Last In, First Out).")
        else:
            st.warning("Reconsider - a stack only ever exposes the most recently added item.")

    if is_complete(instance_id):
        st.caption("✓ Understood LIFO order.")


# --- 9.1.7: push/pop experiment -----------------------------------------------


def _render_push_pop_experiment(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "pushpop")
    st.markdown("#### 🧪 Push and Pop, For Real")
    st.session_state.setdefault(f"{instance_id}_stack", sm.new_stack("Z0"))
    stack: sm.Stack = st.session_state[f"{instance_id}_stack"]
    sv.render_stack(stack)
    col1, col2, col3 = st.columns(3)
    with col1:
        sym = st.text_input("Symbol to push:", key=f"{instance_id}_sym", max_chars=1, value="A")
    with col2:
        if st.button("Push", key=f"{instance_id}_push") and sym:
            st.session_state[f"{instance_id}_stack"] = stack.push(sym)
            st.rerun()
    with col3:
        if st.button("Pop", key=f"{instance_id}_pop"):
            if len(stack) > 1:
                st.session_state[f"{instance_id}_stack"] = stack.pop()
                st.rerun()
            else:
                st.warning("Only the bottom marker is left - nothing to pop.")
    if st.button("I've pushed and popped at least once", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.success("Recorded.")

    if is_complete(instance_id):
        st.caption("✓ Performed real push/pop operations.")


# --- 9.1.8: compare finite-state memory vs stack memory ----------------------


def _render_compare_finite_vs_stack(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "comparefinal")
    st.markdown("#### 🔬 Finite-State Memory vs Stack Memory")
    choice = st.radio(
        "Which statement correctly compares the two?",
        ["A finite-state machine has a FIXED finite number of memory situations (states); "
         "a stack-equipped machine still has a finite CONTROL, but the stack itself can hold "
         "arbitrarily many symbols.",
         "Both are equally limited to a fixed finite amount of total memory.",
         "A stack gives the machine unlimited random-access memory."],
        key=f"{instance_id}_choice", index=None,
    )
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice.startswith("A finite-state machine has a FIXED"):
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success("Correct.")
        else:
            st.warning("Reconsider - the stack's SIZE is unbounded, but ACCESS to it stays restricted to the top.")

    if is_complete(instance_id):
        st.caption("✓ Correctly compared the two memory models.")


# --- 9.1.9: propose obligations ------------------------------------------------


def _render_propose_obligations(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "propose")
    st.markdown("#### 💡 Your Proposal")
    st.markdown("For 0^n1^n, what could the stack store?")
    text = st.text_area("Complete: \"The stack could store...\"", key=f"{instance_id}_text",
                         placeholder="...one marker for each 0 that hasn't been matched by a 1 yet.", height=80)
    if st.button("Save proposal", key=f"{instance_id}_save") and text.strip():
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.success("Saved - Mission 9.4 will build exactly this.")

    if is_complete(instance_id):
        st.caption("✓ Proposed a stack-based memory scheme.")


# --- 9.1.10: introduce PDA name -----------------------------------------------


def _render_introduce_pda_name(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "introducepda")
    st.markdown("#### 🎓 Finite Control + Stack = Pushdown Automaton")
    st.markdown(
        "A machine with a finite control (like a DFA/NFA's states) PLUS a stack is called a "
        "**Pushdown Automaton (PDA)**. The finite control and the stack do genuinely DIFFERENT jobs: "
        "finite control tracks a small, bounded situation (a *phase* or *mode*); the stack tracks an "
        "unbounded record of pending obligations."
    )
    if st.button("I understand the two roles", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        case_file.set_arc9_finite_control_role(_CASE.id, "tracks a small, bounded phase or mode")
        case_file.set_arc9_stack_role(_CASE.id, "tracks an unbounded record of pending obligations")
        st.success("Recorded. Next: meeting the stack's own operations in detail.")

    if is_complete(instance_id):
        st.caption("✓ Introduced the Pushdown Automaton.")
    case_file.render_summary(_CASE.id)
