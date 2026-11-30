"""Arc 8, Mission 8.6 ("Answer It, Don't Guess It") - dispatched by
config["mode"].

The Decision Graph Lab: every decision procedure here (toc_decision_model)
is a real terminating algorithm over a DFA's own graph - never brute-force
string enumeration standing in for an answer. Guardrail 6 (a reachable
cycle that cannot reach acceptance must NOT imply an infinite language) is
a dedicated, first-class stage here, not an afterthought.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import case_file, dfa_graph
from components.theory_of_computation import toc_dfa_model as dm
from components.theory_of_computation import toc_decision_model as dec
from components.theory_of_computation import toc_model as m

_NAMESPACE = "decision_lab"
_STATE_KEY = f"{_NAMESPACE}_local_state"

_CASE = m.CASE_C
_CASE_DFA = dm.ALL_REFERENCE_DFAS["case_c"]
_AT_MOST_TWO_A = dm.ALL_REFERENCE_DFAS["at_most_two_a"]

_GUARDRAIL_DFA = dm.DFA(
    states=["S0", "S1", "ACC", "TRAP"], alphabet=["a", "b"],
    transitions={
        ("S0", "a"): "S1", ("S0", "b"): "TRAP",
        ("S1", "a"): "TRAP", ("S1", "b"): "ACC",
        ("ACC", "a"): "TRAP", ("ACC", "b"): "TRAP",
        ("TRAP", "a"): "TRAP", ("TRAP", "b"): "TRAP",
    },
    start="S0", accept={"ACC"},
    meanings={"S0": "start", "S1": "saw one 'a'", "ACC": "accepted 'ab'", "TRAP": "dead end - can never accept"},
)


def _state(instance_id: str) -> dict[str, Any]:
    return st.session_state.setdefault(_STATE_KEY, {}).setdefault(instance_id, {})


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode", "intro_decision_problems")
    dispatch = {
        "intro_decision_problems": _render_intro_decision_problems,
        "membership_run": _render_membership_run,
        "emptiness_lab": _render_emptiness_lab,
        "universality_lab": _render_universality_lab,
        "finiteness_guardrail_lab": _render_finiteness_guardrail_lab,
        "finiteness_real_infinite": _render_finiteness_real_infinite,
        "equivalence_lab": _render_equivalence_lab,
        "inclusion_lab": _render_inclusion_lab,
        "decision_pipeline_builder": _render_decision_pipeline_builder,
    }
    renderer = dispatch.get(mode)
    if renderer is None:
        st.error(f"Unknown decision_lab mode: '{mode}'")
        return
    case_file.ensure_case(_CASE, arc_label="Arc 8")
    renderer(config)


# --- 8.6.1: intro -------------------------------------------------------------


_PROBLEM_DESCRIPTIONS = {
    "MEMBERSHIP": "Is this specific string in the language?",
    "EMPTINESS": "Does the language contain ANY string at all?",
    "UNIVERSALITY": "Does the language contain EVERY string over the alphabet?",
    "FINITENESS": "Does the language contain only finitely many strings?",
    "EQUIVALENCE": "Do two machines accept exactly the same language?",
    "INCLUSION": "Is every string of A also in B?",
}


def _render_intro_decision_problems(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "introdecision")
    st.markdown("#### 🧭 Six Decision Problems")
    st.markdown("Every one of these is answered by a REAL terminating algorithm over the machine's graph - never by testing strings forever.")
    problems = list(_PROBLEM_DESCRIPTIONS.keys())
    descs = list(_PROBLEM_DESCRIPTIONS.values())
    picks = [st.selectbox(f"{p}:", descs, key=f"{instance_id}_{p}", index=None) for p in problems]
    if st.button("Check", key=f"{instance_id}_check"):
        if picks == descs:
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success("All matched correctly.")
        else:
            st.warning("Some matches are off - reconsider.")

    if is_complete(instance_id):
        st.caption("✓ Matched every decision problem to its meaning.")


# --- 8.6.2: membership ---------------------------------------------------------


def _render_membership_run(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "membership")
    st.markdown("#### ▶️ Membership")
    st.plotly_chart(dfa_graph.render_figure(_CASE_DFA), use_container_width=True, key=f"{instance_id}_g")
    w = st.selectbox("Test a string against 'exactly two a's':", ["", "a", "aa", "aab", "aaa", "baab"],
                      key=f"{instance_id}_w", index=None)
    if w is not None:
        result = dec.check_membership(_CASE_DFA, w)
        st.markdown(f"`{w}` — accepted: **{result}**")
        if st.button("Confirm", key=f"{instance_id}_confirm"):
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)

    if is_complete(instance_id):
        st.caption("✓ Ran the membership algorithm.")


# --- 8.6.3: emptiness -----------------------------------------------------------


def _render_emptiness_lab(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "emptiness")
    st.markdown("#### 🕳️ Emptiness")
    empty_dfa = dm.DFA(states=["s0"], alphabet=["a"], transitions={("s0", "a"): "s0"}, start="s0", accept=set())
    r_empty = dec.check_emptiness(empty_dfa)
    r_nonempty = dec.check_emptiness(_CASE_DFA)
    st.markdown(f"A machine with no accepting states: is_empty = **{r_empty.is_empty}**, witness = {r_empty.witness!r}")
    st.markdown(f"'exactly two a's': is_empty = **{r_nonempty.is_empty}**, shortest witness = `{r_nonempty.witness}`")
    choice = st.radio("How is emptiness actually decided - by testing strings, or by graph reachability?",
                       ["By testing every possible string, one at a time, forever.",
                        "By searching the machine's own transition graph for a path from the start state "
                        "to ANY accepting state - a finite, terminating search."],
                       key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice.startswith("By searching"):
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success("Correct - and this search also naturally produces the SHORTEST accepted string as a witness.")
        else:
            st.warning("Reconsider - string enumeration never terminates over an infinite alphabet of strings.")

    if is_complete(instance_id):
        st.caption("✓ Understood and ran the emptiness algorithm.")


# --- 8.6.4: universality ---------------------------------------------------------


def _render_universality_lab(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "universality")
    st.markdown("#### 🌐 Universality")
    r = dec.check_universality(_CASE_DFA)
    st.markdown(f"'exactly two a's' universal: **{r.is_universal}**, witness NOT in language: `{r.witness}`")
    if r.witness is not None:
        st.caption(f"Independently verified rejected by the original machine: {r.witness_verified_independently}")
    choice = st.radio("How is universality decided?",
                       ["Directly - there's a separate algorithm just for universality.",
                        "By reduction: complement the machine, then check if the COMPLEMENT is empty."],
                       key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice.startswith("By reduction"):
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success("Correct - L is universal iff complement(L) is empty.")
        else:
            st.warning("Reconsider - universality reuses complement + emptiness, rather than being a separate algorithm.")

    if is_complete(instance_id):
        st.caption("✓ Ran and understood the universality algorithm.")


# --- 8.6.5: finiteness guardrail --------------------------------------------------


def _render_finiteness_guardrail_lab(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "guardrail")
    st.markdown("#### ⚠️ Does a Cycle Always Mean Infinite?")
    st.plotly_chart(dfa_graph.render_figure(_GUARDRAIL_DFA), use_container_width=True, key=f"{instance_id}_g")
    st.markdown("TRAP has a self-loop - a real cycle, reachable from the start.")
    choice = st.radio("Does this machine accept infinitely many strings?",
                       ["Yes - any reachable cycle means infinitely many strings are accepted.",
                        "No - TRAP's cycle can never reach ACC, so it contributes nothing to the language; "
                        "only a cycle that lies on some path to acceptance matters."],
                       key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        result = dec.check_finiteness(_GUARDRAIL_DFA)
        if choice.startswith("No") and result.is_finite:
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            _, accepted = dec.bounded_sample_check(_GUARDRAIL_DFA, 5)
            st.success(f"Correct - the real algorithm restricts cycle detection to reachable-AND-productive states, "
                       f"and confirms is_finite=True. The actual language is exactly {accepted}.")
        else:
            st.warning("Reconsider - trace whether TRAP can ever reach ACC.")

    if is_complete(instance_id):
        st.caption("✓ Correctly resisted the 'any cycle means infinite' misconception.")


# --- 8.6.6: finiteness, a real infinite case --------------------------------------


def _render_finiteness_real_infinite(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "realinfinite")
    st.markdown("#### ♾️ A Genuinely Infinite Language")
    even_ones = dm.ALL_REFERENCE_DFAS["case_a"]
    st.plotly_chart(dfa_graph.render_figure(even_ones), use_container_width=True, key=f"{instance_id}_g")
    r = dec.check_finiteness(even_ones)
    st.markdown(f"is_finite: **{r.is_finite}**, cycle evidence: {r.cycle_witness_states}")
    st.markdown(f"(Reachable states: {r.reachable_count}, productive states: {r.productive_count}, "
                f"reachable-and-productive: {r.reachable_and_productive_count})")
    if st.button("Confirm this is genuinely infinite", key=f"{instance_id}_confirm"):
        if not r.is_finite:
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success("Confirmed - the cycle here DOES lie on a path to acceptance, unlike the TRAP example.")
        else:
            st.error("Unexpected - please report this.")

    if is_complete(instance_id):
        st.caption("✓ Verified a real infinite-language case, contrasted against the guardrail example.")


# --- 8.6.7: equivalence -----------------------------------------------------------


def _render_equivalence_lab(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "equivalence")
    st.markdown("#### ⚖️ Equivalence")
    r = dec.check_equivalence(_CASE_DFA, _AT_MOST_TWO_A)
    st.markdown(f"'exactly two a's' ≡ 'at most two a's'? **{r.equivalent}**")
    if r.witness is not None:
        st.markdown(f"Witness: `{r.witness}` — independently re-executed on BOTH original machines: "
                    f"{r.witness_verified_independently}")
    choice = st.radio("Why must the witness be independently re-executed on the ORIGINAL machines, not just trusted "
                       "from the symmetric-difference construction?",
                       ["Because trusting only the constructed machine's own path could hide a bug in the construction itself - "
                        "a truly independent check re-derives the answer a completely different way.",
                        "It doesn't matter - the construction is always correct by definition."],
                       key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice.startswith("Because trusting only"):
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success("Correct - this is the same independent-oracle discipline used throughout this course.")
        else:
            st.warning("Reconsider - never trust a single code path as its own proof of correctness.")

    if is_complete(instance_id):
        st.caption("✓ Ran equivalence checking with independent witness verification.")


# --- 8.6.8: inclusion -------------------------------------------------------------


def _render_inclusion_lab(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "inclusion")
    st.markdown("#### ⊆ Inclusion")
    r1 = dec.check_inclusion(_CASE_DFA, _AT_MOST_TWO_A)
    r2 = dec.check_inclusion(_AT_MOST_TWO_A, _CASE_DFA)
    st.markdown(f"'exactly two a's' ⊆ 'at most two a's'? **{r1.is_subset}**")
    st.markdown(f"'at most two a's' ⊆ 'exactly two a's'? **{r2.is_subset}** "
                f"(witness: `{r2.witness}`, verified: {r2.witness_verified_independently})")
    choice = st.radio("Why is inclusion decided via A − B, rather than A ∩ B?",
                       ["A ⊆ B holds exactly when there is NO string in A that fails to be in B - "
                        "i.e., A − B must be empty.",
                        "A ⊆ B holds exactly when A ∩ B is nonempty."],
                       key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice.startswith("A ⊆ B holds exactly when there is NO string"):
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success("Correct.")
        else:
            st.warning("Reconsider what A − B being empty actually means.")

    if is_complete(instance_id):
        st.caption("✓ Ran inclusion checking with independent witness verification.")


# --- 8.6.9: decision pipeline builder + Case File record --------------------------


def _render_decision_pipeline_builder(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "pipeline")
    st.markdown("#### 🧱 Build a Decision Pipeline")
    problem = st.selectbox("Choose a decision problem:", dec.DECISION_PROBLEMS, key=f"{instance_id}_problem", index=None)
    if problem is not None:
        canonical = dec.DECISION_PIPELINES[problem]
        picks = [st.selectbox(f"Step {i + 1}:", canonical, key=f"{instance_id}_{problem}_{i}", index=None)
                 for i in range(len(canonical))]
        if st.button("Check pipeline", key=f"{instance_id}_check"):
            if dec.validate_pipeline_order(problem, tuple(picks)):
                interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
                if problem == "EQUIVALENCE":
                    r = dec.check_equivalence(_CASE_DFA, _AT_MOST_TWO_A)
                    case_file.set_arc8_decision(_CASE.id, problem, list(canonical),
                                                 {"equivalent": r.equivalent}, r.witness)
                else:
                    case_file.set_arc8_decision(_CASE.id, problem, list(canonical), {}, None)
                st.success("Correct pipeline order - recorded to the Case File.")
            else:
                for msg in dec.diagnose_pipeline_order(problem, tuple(picks)):
                    st.caption(msg)
                st.warning("Reconsider the order.")

    if is_complete(instance_id):
        st.caption("✓ Built a correct decision pipeline and recorded it to the Case File.")
    case_file.render_summary(_CASE.id)
