"""Arc 9, Mission 9.6 ("How Does a PDA Accept?") - dispatched by
config["mode"].

The Acceptance Mode Comparator + formal PDA tuple inspector. Both
acceptance conventions run on REAL machines
(toc_pda_model.ALL_REFERENCE_PDAS["zero_n_one_n_empty_stack"] and
"zero_n_one_n_final_state") - never merely described in prose.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import case_file
from components.theory_of_computation import toc_pda_model as pm
from components.theory_of_computation import toc_stack_model as sm
from components.theory_of_computation import pda_stack_view as sv
from components.theory_of_computation import pda_graph
from components.theory_of_computation import toc_finite_memory_model as fm

_NAMESPACE = "pda_acceptance"
_STATE_KEY = f"{_NAMESPACE}_local_state"
_CASE = fm.CASE_ZERO_N_ONE_N
_PDA_EMPTY = pm.ALL_REFERENCE_PDAS["zero_n_one_n_empty_stack"]
_PDA_FINAL = pm.ALL_REFERENCE_PDAS["zero_n_one_n_final_state"]


def _state(instance_id: str) -> dict[str, Any]:
    return st.session_state.setdefault(_STATE_KEY, {}).setdefault(instance_id, {})


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode", "two_acceptance_conventions")
    dispatch = {
        "two_acceptance_conventions": _render_two_acceptance_conventions,
        "three_independent_conditions": _render_three_independent_conditions,
        "classify_examples": _render_classify_examples,
        "final_state_execution": _render_final_state_execution,
        "empty_stack_execution": _render_empty_stack_execution,
        "acceptance_debugger": _render_acceptance_debugger,
        "npda_acceptance": _render_npda_acceptance,
        "formal_pda_definition": _render_formal_pda_definition,
        "formal_semantics_check": _render_formal_semantics_check,
    }
    renderer = dispatch.get(mode)
    if renderer is None:
        st.error(f"Unknown pda_acceptance mode: '{mode}'")
        return
    case_file.ensure_case(_CASE, arc_label="Arc 9")
    renderer(config)


# --- 9.6.1+9.6.2 (merged): two acceptance conventions ------------------------


def _render_two_acceptance_conventions(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "twoconventions")
    st.markdown("#### 🏁 Two Ways to Accept")
    st.markdown("**FINAL-STATE acceptance:** input exhausted AND current state is an accepting state. "
                "The stack need not be empty.")
    st.markdown("**EMPTY-STACK acceptance:** input exhausted AND the stack has no working symbols left "
                "(just the bottom marker). The current state does not matter.")
    q1 = st.selectbox("Under FINAL-STATE acceptance, must the stack be empty?", ["Yes, always.", "No, not necessarily."],
                       key=f"{instance_id}_q1", index=None)
    q2 = st.selectbox("Under EMPTY-STACK acceptance, must the current state be an accept state?",
                       ["Yes, always.", "No - state does not matter for this convention."],
                       key=f"{instance_id}_q2", index=None)
    if st.button("Check", key=f"{instance_id}_check") and q1 and q2:
        if q1.startswith("No") and q2.startswith("No"):
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success("Correct - the two conventions are genuinely independent of each other.")
        else:
            st.warning("Reconsider both - re-read each convention's own definition above.")

    if is_complete(instance_id):
        st.caption("✓ Distinguished the two acceptance conventions.")


# --- 9.6.3: three independent conditions -------------------------------------


def _render_three_independent_conditions(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "threeconditions")
    st.markdown("#### 🔀 Three Independent Conditions")
    st.markdown("Input exhausted / stack empty / accepting state - never interchangeable.")
    statements = ["Input exhausted implies stack empty.", "Stack empty implies an accepting state.",
                  "An accepting state implies input exhausted."]
    picks = []
    for i, q in enumerate(statements):
        pick = st.radio(q, ["True", "False"], key=f"{instance_id}_stmt{i}", index=None, horizontal=True)
        picks.append(pick)
    if st.button("Check all", key=f"{instance_id}_check"):
        if picks == ["False", "False", "False"]:
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success("Correct - none of these implications hold in general.")
        else:
            st.warning("Reconsider - all three statements are false in general.")

    if is_complete(instance_id):
        st.caption("✓ Confirmed the three conditions are independent.")


# --- 9.6.4: classify examples -------------------------------------------------


def _render_classify_examples(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "classify")
    st.markdown("#### 🗂️ Classify Each Case")
    cases = [
        ("Input exhausted, stack nonempty, state accepting", sm.Stack(("Z0", "A")), "qf", {"qf"}),
        ("Input exhausted, stack empty, state NOT accepting", sm.Stack(("Z0",)), "qn", {"qf"}),
        ("Input exhausted, stack empty, state accepting", sm.Stack(("Z0",)), "qf", {"qf"}),
        ("Input exhausted, stack nonempty, state NOT accepting", sm.Stack(("Z0", "A")), "qn", {"qf"}),
    ]
    answers = []
    for i, (label, stack, state, accept) in enumerate(cases):
        st.markdown(f"**{label}**")
        pick = st.multiselect("Accepted under:", ["FINAL_STATE", "EMPTY_STACK"], key=f"{instance_id}_case{i}")
        answers.append((stack, state, accept, pick))
    if st.button("Check", key=f"{instance_id}_check"):
        pda_stub = pm.PDA(states=["qf", "qn"], input_alphabet=[], stack_alphabet=["Z0", "A"],
                           bottom_marker="Z0", start="qf", accept={"qf"}, transitions=[], meanings={})
        all_correct = True
        for stack, state, accept, pick in answers:
            cfg = pm.Configuration(state, "", stack)
            expected = []
            if pm.is_accepting_configuration(pda_stub, cfg, pm.ACCEPT_FINAL_STATE):
                expected.append("FINAL_STATE")
            if pm.is_accepting_configuration(pda_stub, cfg, pm.ACCEPT_EMPTY_STACK):
                expected.append("EMPTY_STACK")
            if set(pick) != set(expected):
                all_correct = False
        if all_correct:
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success("All four cases classified correctly.")
        else:
            st.warning("Some classifications are off - check each condition independently.")

    if is_complete(instance_id):
        st.caption("✓ Correctly classified all four combinations.")


# --- 9.6.5: final-state execution ---------------------------------------------


def _render_final_state_execution(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "finalexec")
    st.markdown("#### ▶️ Run Under FINAL-STATE Acceptance")
    st.plotly_chart(pda_graph.render_figure(_PDA_FINAL), use_container_width=True, key=f"{instance_id}_g")
    w = st.selectbox("Test a string:", ["", "0011", "000111", "0111"], key=f"{instance_id}_w", index=None)
    if w is not None:
        res = pm.check_acceptance_bounded(_PDA_FINAL, w, pm.ACCEPT_FINAL_STATE, max_nodes=200, max_depth=30)
        st.markdown(f"Accepted (final-state, real 0^n1^n check: {fm.zero_n_one_n(w)}): **{res.found_accepting_path}**")
        if st.button("Confirm", key=f"{instance_id}_confirm"):
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)

    if is_complete(instance_id):
        st.caption("✓ Ran a real machine under final-state acceptance.")


# --- 9.6.6: empty-stack execution ----------------------------------------------


def _render_empty_stack_execution(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "emptyexec")
    st.markdown("#### ▶️ Run Under EMPTY-STACK Acceptance")
    st.plotly_chart(pda_graph.render_figure(_PDA_EMPTY), use_container_width=True, key=f"{instance_id}_g")
    w = st.selectbox("Test a string:", ["", "0011", "000111", "0111"], key=f"{instance_id}_w", index=None)
    if w is not None:
        run = pm.run_deterministic(_PDA_EMPTY, w, pm.ACCEPT_EMPTY_STACK, max_steps=30)
        st.markdown(f"Accepted (empty-stack, real 0^n1^n check: {fm.zero_n_one_n(w)}): **{run.status == 'accepted'}**")
        if st.button("Confirm", key=f"{instance_id}_confirm"):
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            case_file.set_arc9_acceptance_mode(_CASE.id, "EMPTY_STACK")

    if is_complete(instance_id):
        st.caption("✓ Ran a real machine under empty-stack acceptance.")


# --- 9.6.7: acceptance debugger -----------------------------------------------


def _render_acceptance_debugger(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "acceptdebug")
    st.markdown("#### 🐞 What's the Actual Verdict?")
    cfg = pm.Configuration("q_pop", "", sm.Stack(("Z0",)))
    st.markdown(f"Final configuration: state=`{cfg.state}`, input=`(empty)`, stack=`Z0`")
    q1 = st.radio("Accepted under EMPTY_STACK?", ["Yes", "No"], key=f"{instance_id}_q1", index=None)
    q2 = st.radio("Accepted under FINAL_STATE (accept = {q_push})?", ["Yes", "No"], key=f"{instance_id}_q2", index=None)
    if st.button("Check", key=f"{instance_id}_check") and q1 and q2:
        if q1 == "Yes" and q2 == "No":
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success("Correct - EMPTY_STACK cares only about the stack; FINAL_STATE cares only about the state, and q_pop is not in {q_push}.")
        else:
            st.warning("Reconsider each convention independently.")

    if is_complete(instance_id):
        st.caption("✓ Correctly diagnosed an acceptance-mode edge case.")


# --- 9.6.8: NPDA acceptance ----------------------------------------------------


def _render_npda_acceptance(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "npdaacceptance")
    st.markdown("#### 🌳 NPDA Acceptance: One Branch Is Enough")
    res = pm.check_acceptance_bounded(_PDA_FINAL, "01", pm.ACCEPT_FINAL_STATE, max_nodes=200, max_depth=20)
    tree_result = pm.build_computation_tree(_PDA_FINAL, "01", pm.ACCEPT_FINAL_STATE, max_nodes=200, max_depth=20)
    verdicts = pm.tree_leaf_verdicts(_PDA_FINAL, tree_result.root, pm.ACCEPT_FINAL_STATE)
    st.markdown(f"Leaf verdicts for `01`: {[v.verdict for v in verdicts]}")
    choice = st.radio("Given at least one 'accept' leaf, is the NPDA's overall verdict acceptance?",
                       ["Yes - existential acceptance means one successful branch is enough.",
                        "No - every branch would need to accept."],
                       key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice.startswith("Yes"):
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success(f"Correct - and indeed check_acceptance_bounded reports found_accepting_path={res.found_accepting_path}.")
        else:
            st.warning("Reconsider - re-read Mission 9.5's existential acceptance definition.")

    if is_complete(instance_id):
        st.caption("✓ Confirmed NPDA existential acceptance with real leaf verdicts.")


# --- 9.6.9: formal PDA definition ----------------------------------------------


def _render_formal_pda_definition(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "formaldef")
    st.markdown("#### 📐 The Formal 7-Tuple")
    pda = _PDA_EMPTY
    tuple_parts = {
        "Q (states)": ", ".join(pda.states),
        "Σ (input alphabet)": ", ".join(pda.input_alphabet),
        "Γ (stack alphabet)": ", ".join(pda.stack_alphabet),
        "q0 (start state)": pda.start,
        "Z0 (bottom marker)": pda.bottom_marker,
        "F (accept states)": ", ".join(pda.accept) or "(none - this machine uses EMPTY_STACK acceptance)",
    }
    pick = st.selectbox("Which component would you like to inspect?", list(tuple_parts.keys()), key=f"{instance_id}_pick", index=None)
    if pick:
        st.code(f"{pick} = {tuple_parts[pick]}", language=None)
    if st.button("I've inspected the formal tuple", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        case_file.set_arc9_pda_definition(_CASE.id, pda.states, pda.input_alphabet, pda.stack_alphabet,
                                            pda.start, list(pda.accept), pda.bottom_marker)

    if is_complete(instance_id):
        st.caption("✓ Inspected every component of the formal PDA tuple.")


# --- 9.6.10: formal semantics check --------------------------------------------


def _render_formal_semantics_check(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "formalcheck")
    st.markdown("#### 🔍 Map a Transition to δ(q, a, X)")
    t = pm.PDATransition("q_push", "0", "Z0", "q_push", ("Z0", "A"))
    st.code(pda_graph.transition_label(t), language=None)
    q = st.text_input("q (current state):", key=f"{instance_id}_q")
    a = st.text_input("a (input symbol or ε):", key=f"{instance_id}_a")
    x = st.text_input("X (required top):", key=f"{instance_id}_x")
    gamma = st.text_input("γ (stack replacement, top to bottom, comma-separated):", key=f"{instance_id}_gamma")
    if st.button("Check", key=f"{instance_id}_check"):
        gamma_parts = [g.strip() for g in gamma.split(",") if g.strip()]
        if (q.strip() == "q_push" and a.strip() == "0" and x.strip() == "Z0"
                and gamma_parts == list(reversed(t.replacement))):
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success("Correct.")
        else:
            st.warning(f"Reconsider - the transition is {pda_graph.transition_label(t)}; "
                       f"γ top-to-bottom should be {list(reversed(t.replacement))}.")

    if is_complete(instance_id):
        st.caption("✓ Mapped a real transition to the formal δ(q,a,X) notation.")
    case_file.render_summary(_CASE.id)
