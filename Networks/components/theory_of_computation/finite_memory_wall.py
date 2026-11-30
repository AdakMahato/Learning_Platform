"""Arc 7, Mission 7.5 ("The Finite-Memory Wall") - dispatched by
`config["mode"]`. The most formal mission of the arc: turns the collision
idea into a machine-independent candidate impossibility argument, without
teaching the Pumping Lemma or Myhill-Nerode.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import case_file, toc_finite_memory_model as fm

_NAMESPACE = "finite_memory_wall"
_STATE_KEY = f"{_NAMESPACE}_local_state"

_LANG = fm.ALL_ARC7_LANGUAGES["equal_counts"]
_CASE = fm.CASE_EQUAL_COUNTS


def _state(instance_id: str) -> dict[str, Any]:
    return st.session_state.setdefault(_STATE_KEY, {}).setdefault(instance_id, {})


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode", "pigeonhole_and_why_not_enough")
    dispatch = {
        "pigeonhole_and_why_not_enough": _render_pigeonhole_and_why_not_enough,
        "select_collision_pair": _render_select_collision_pair,
        "construct_contradiction": _render_construct_contradiction,
        "particular_vs_every": _render_particular_vs_every,
        "parameterize_by_n": _render_parameterize_by_n,
        "proof_skeleton": _render_proof_skeleton,
        "remove_particular_machine": _render_remove_particular_machine,
        "classify_evidence_strength": _render_classify_evidence_strength,
        "evidence_vs_proof": _render_evidence_vs_proof,
        "candidate_impossibility_phrase": _render_candidate_impossibility_phrase,
        "formal_synthesis_bridge": _render_formal_synthesis_bridge,
    }
    renderer = dispatch.get(mode)
    if renderer is None:
        st.error(f"Unknown finite_memory_wall mode: '{mode}'")
        return
    case_file.ensure_case(_CASE, arc_label="Arc 7")
    renderer(config)


# --- 7.5.1 + 7.5.2: pigeonhole + why it's not enough ------------------------


def _render_pigeonhole_and_why_not_enough(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "pigeonhole75")
    st.markdown("#### 🕳️ The Pigeonhole Visualization")
    n = st.number_input("N (number of machine states):", min_value=2, max_value=10, value=4, key=f"{instance_id}_n")
    histories = fm.generate_prefix_family("zeros", int(n) + 1)
    st.markdown(f"**{len(histories)} histories** (N+1), only **{n} states** available:")
    st.code(", ".join(f"'{h}'" if h else "ε" for h in histories), language=None)
    st.error(f"By the pigeonhole principle, at least one collision among these {len(histories)} histories is FORCED.")
    st.markdown("**Does the collision itself prove this machine fails?**")
    choice = st.radio("Choose:", ["Yes, the collision alone is proof", "No, we still need a separating continuation"],
                       key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if "No" in choice:
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success("Correct - the collision is forced, but whether it MATTERS still needs a witness.")
        else:
            st.warning("Reconsider - a shared state alone does not yet show the machine gives a wrong answer.")

    if is_complete(instance_id):
        st.caption("✓ Established the collision is forced but not yet sufficient.")


# --- 7.5.3: select the collision pair + candidate suffixes -----------------


def _render_select_collision_pair(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "selectpair")
    st.markdown("#### 🎯 Select the Collision Pair")
    n = 4
    histories = fm.generate_prefix_family("zeros", n + 1)
    summary = fm.make_capped_difference_summary("1", "0", n - 1)
    groups = fm.find_collisions(histories, summary)
    collision_groups = [v for v in groups.values() if len(v) > 1]
    real_pair = tuple(collision_groups[0][:2]) if collision_groups else (histories[0], histories[1])
    col1, col2 = st.columns(2)
    with col1:
        h_a = st.selectbox("History A:", histories, key=f"{instance_id}_a")
    with col2:
        h_b = st.selectbox("History B:", histories, index=min(1, len(histories) - 1), key=f"{instance_id}_b")
    if st.button("Check this pair collides", key=f"{instance_id}_check"):
        if h_a != h_b and summary.fn(h_a) == summary.fn(h_b):
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.session_state[f"{instance_id}_pair"] = (h_a, h_b)
            st.success(f"Confirmed: `{h_a}` and `{h_b}` collide under this N={n}-state summary.")
            suffix_candidates = fm.generate_suffixes_by_length(_LANG.alphabet, 3)
            st.markdown(f"Candidate suffixes to test next: {suffix_candidates}")
        else:
            st.warning("This pair does not collide under the N-state summary - pick a different pair "
                       f"(hint: {real_pair}).")

    if is_complete(instance_id):
        st.caption("✓ Selected a genuine collision pair.")


# --- 7.5.4: construct the contradiction -------------------------------------


def _render_construct_contradiction(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "contradiction")
    st.markdown("#### ⛓️ Construct the Contradiction")
    h_a, h_b = "0000", "00000"
    sep = fm.find_separator(h_a, h_b, _LANG.predicate, _LANG.alphabet, 4)
    st.markdown(f"Collision: `{h_a}` and `{h_b}` share a state under a small finite summary.")
    st.markdown(f"Separator search result: found={sep.found}, witness=`{sep.separator}`.")
    st.markdown("**Assemble the contradiction:**")
    parts = {
        "same_state": "Same machine state after both histories",
        "forced_behavior": f"⇒ the machine must react identically to every suffix, including `{sep.separator}`",
        "language_requirement": f"But the language requires a DIFFERENT result on `{sep.separator}` for `{h_a}` vs `{h_b}`",
        "impossible": "⇒ impossible for this particular machine",
    }
    order = [st.selectbox(f"Component {i+1}:", list(parts.values()), key=f"{instance_id}_c{i}", index=None) for i in range(4)]
    if st.button("Check", key=f"{instance_id}_check"):
        if order == list(parts.values()):
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            case_file.record_arc7_separating_suffix(_CASE.id, h_a, h_b, sep.separator, sep.found)
            st.success("Correct contradiction chain assembled.")
        else:
            st.warning("Reconsider the causal order: state sharing forces identical reaction, which conflicts "
                       "with what the language actually needs.")

    if is_complete(instance_id):
        st.caption("✓ Constructed a real contradiction from a real collision.")


# --- 7.5.5: particular machine vs every finite machine ----------------------


def _render_particular_vs_every(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "particularvsevery")
    st.markdown("#### 🆚 This Machine vs Every Finite Machine")
    st.markdown("The contradiction above shows ONE particular machine fails. Does it show EVERY finite machine fails?")
    options = ["Yes, automatically", "No - that requires an argument that works for an ARBITRARY finite number of states"]
    choice = st.radio("Choose:", options, key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if "No" in choice:
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success("Correct - the next stages build exactly that arbitrary-N argument.")
        else:
            st.warning("Reconsider - a single failed construction says nothing yet about a DIFFERENT machine "
                       "with different states.")

    if is_complete(instance_id):
        st.caption("✓ Distinguished 'this machine fails' from 'every machine fails'.")


# --- 7.5.6: parameterize by N (structural interface) ------------------------


def _render_parameterize_by_n(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "parameterize")
    st.markdown("#### 🔢 Parameterize by N")
    st.markdown("For an ARBITRARY finite machine with N states, how many histories are enough to force a collision?")
    n = st.number_input("N:", min_value=1, max_value=1000, value=10, key=f"{instance_id}_n")
    guess = st.number_input("Enough histories:", min_value=1, max_value=2000, value=1, key=f"{instance_id}_guess")
    if st.button("Check", key=f"{instance_id}_check"):
        if int(guess) == int(n) + 1:
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            histories = fm.generate_prefix_family("zeros", int(n) + 1)
            st.success(f"Correct - N+1 = {n + 1} histories always force a collision among any N states, "
                       f"for example: {histories[:6]}{'...' if len(histories) > 6 else ''}")
            case_file.set_arc7_machine_independent_argument(
                _CASE.id, f"For any N, N+1 histories of the constructive family 0^k force a collision.")
        else:
            st.warning("Reconsider - the pigeonhole principle needs strictly more histories than available states.")

    if is_complete(instance_id):
        st.caption("✓ Expressed the history count as a function of N.")


# --- 7.5.7: full proof skeleton ----------------------------------------------


def _render_proof_skeleton(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "skeleton")
    st.markdown("#### 🩻 The Proof Skeleton")
    steps = [
        "Assume a finite machine with N states exists.",
        "Choose N+1 histories from the constructive family.",
        "Two of them collide into the same state (pigeonhole).",
        "Find a separating suffix for that pair.",
        "Contradiction: the machine cannot be correct.",
    ]
    picks = [st.selectbox(f"Step {i+1}:", steps, key=f"{instance_id}_s{i}", index=None) for i in range(5)]
    if st.button("Check", key=f"{instance_id}_check"):
        if picks == steps:
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success("Correct - this is the proof skeleton Arc 8 will formalize.")
        else:
            st.warning("Reconsider the order - each step depends on the one before it.")

    if is_complete(instance_id):
        st.caption("✓ Assembled the full proof skeleton.")


# --- 7.5.8: remove the particular machine -----------------------------------


def _render_remove_particular_machine(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "removemachine")
    st.markdown("#### 🧹 Remove the Particular Machine")
    st.markdown("**Does the argument above depend on the machine's specific state names, transition layout, "
                "or construction strategy?**")
    choice = st.radio("Choose:", ["Yes, a different machine could escape the argument", "No, the argument is machine-independent"],
                       key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if "No" in choice:
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success("Correct - the argument only used N (a count), never any particular machine's internal details.")
        else:
            st.warning("Reconsider - the pigeonhole step only ever used the NUMBER of states, N.")

    if is_complete(instance_id):
        st.caption("✓ Confirmed the argument is machine-independent.")


# --- 7.5.9: classify evidence strength --------------------------------------


def _render_classify_evidence_strength(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "classifyevidence")
    st.markdown("#### 🏷️ Classify the Evidence")
    items = {
        "one_failed": "One machine you built failed to work.",
        "many_failed": "Many different machines you tried all failed.",
        "arbitrary_n": "An argument shows the collision is forced for ANY finite N.",
    }
    correct = {"one_failed": "Supports only: this construction fails",
               "many_failed": "Supports only: this pattern of constructions fails",
               "arbitrary_n": "Supports: no finite machine can work"}
    answers = {}
    for k, text in items.items():
        answers[k] = st.radio(text, list(dict.fromkeys(correct.values())), key=f"{instance_id}_{k}", index=None)
    if st.button("Check", key=f"{instance_id}_check"):
        if all(answers[k] == correct[k] for k in items):
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success("All correct.")
        else:
            st.warning("Reconsider which claim each type of evidence actually supports.")

    if is_complete(instance_id):
        st.caption("✓ Classified evidence strength correctly.")


# --- 7.5.10: evidence vs proof ----------------------------------------------


def _render_evidence_vs_proof(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "evidencevsproof")
    st.markdown("#### ⚖️ Evidence vs Proof")
    statements = {
        "Testing millions of strings": "evidence",
        "Testing many DFA designs": "evidence",
        "Finding a recurring collision pattern": "evidence",
        "An argument covering an arbitrary finite N": "proof",
    }
    answers = {}
    for i, stmt in enumerate(statements):
        answers[stmt] = st.radio(stmt, ["evidence", "proof"], key=f"{instance_id}_stmt{i}", index=None)
    if st.button("Check", key=f"{instance_id}_check"):
        if all(answers[s] == statements[s] for s in statements):
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            case_file.set_arc7_evidence_vs_proof(
                _CASE.id, "millions of tests, many DFA designs, recurring collision pattern",
                "the pattern looks structural", "a rigorous argument for arbitrary N")
            st.success("Correct.")
        else:
            st.warning("Reconsider - only the arbitrary-N argument rises to proof.")

    if is_complete(instance_id):
        st.caption("✓ Distinguished evidence from proof.")


# --- 7.5.11: candidate impossibility phrase ---------------------------------


def _render_candidate_impossibility_phrase(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "phrase")
    st.markdown("#### 🏷️ Naming What We Have")
    st.markdown("We have a machine-independent argument built on a specific constructive family and a bound on "
                "tested suffixes. Is this a complete, rigorous, formal proof yet?")
    choice = st.radio("Choose the most honest label:",
                       ["A complete formal proof", "A candidate impossibility argument"],
                       key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if "candidate" in choice:
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success("Correct - 'candidate impossibility argument' is the honest label until the argument is "
                       "formalized with a rigorous technique (Arc 8).")
        else:
            st.warning("Reconsider - have we bounded every possible separator search rigorously, or observed a pattern?")

    if is_complete(instance_id):
        st.caption("✓ Used the honest phrase: candidate impossibility argument.")


# --- 7.5.12 (last real stage): formal synthesis -----------------------------


def _render_formal_synthesis_bridge(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "synthesis75")
    st.markdown("#### 🧭 Formal Synthesis")
    st.markdown(
        "> The finite-state model imposes a finite number of state summaries. If a language requires "
        "arbitrarily many histories that can be distinguished by future continuations, finite memory cannot "
        "preserve all of those distinctions."
    )
    st.markdown("**We now know WHY a proof is needed.** Mission 7.6 asks you to apply this whole reasoning "
                "chain to a language you haven't seen before.")
    if st.checkbox("I understand why a rigorous proof technique (coming in Arc 8) is now necessary.", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)

    if is_complete(instance_id):
        st.caption("✓ Reached the bridge to the capstone.")
