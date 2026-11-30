"""TOC-3.6: the capstone - an unfamiliar language, minimal scaffolding,
and a structured defense of the finished machine (Arc 3 spec S25-S31).

The construction itself deliberately reuses dfa_construction_workbench's
"build" mode directly (guidance="independent", no preset_states) rather
than duplicating that machinery - a mission YAML wires that stage up as
its own dfa_construction_workbench visualization with
target_ref="capstone". This module supplies the one genuinely new piece:
the structured defense that follows construction (spec S29), reading the
learner's own finished machine rather than re-deriving one.

Modes via config["mode"]:
    "defense" - seven structured questions about the learner's OWN
                finished capstone machine: state meanings, start state,
                a key transition, accepting states, epsilon behavior,
                meaning-preservation, and language-correspondence.

The capstone's target language ("an odd number of 1s, ending in 0") is
deliberately NOT one of Arc 1's four Case File cases (case_a/b/c/d_final
model different languages - see toc_dfa_model's module docstring on the
capstone/example-4 naming conflict) - it is a new, unfamiliar language
built solely for this construction exercise, so it is never written back
into the persistent Case File (see dfa_construction_workbench's own
_CASE_FILE_LINKED_REFS, which intentionally excludes "capstone").
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import toc_dfa_model as d

_NAMESPACE = "toc_dfa_capstone"

_TARGET_REF = "capstone"


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode", "defense")
    if mode == "defense":
        _render_defense(config)
    else:
        st.error(f"Unknown dfa_capstone mode: '{mode}'")


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def _defense_state(instance_id: str) -> dict[str, Any]:
    return st.session_state.setdefault(f"{_NAMESPACE}_defense_instances", {}).setdefault(
        instance_id, {"answers": {}}
    )


def _get_built_dfa(workbench_instance_id: str) -> d.DFA | None:
    store = st.session_state.get("toc_dfa_workbench_builder_instances", {})
    built = store.get(workbench_instance_id, {}).get("dfa")
    if built is None or not built.states or built.start is None:
        return None
    return built


def _render_defense(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    workbench_instance_id = config.get("workbench_instance_id", "capstone_build")
    dfa = _get_built_dfa(workbench_instance_id)
    state = _defense_state(instance_id)

    st.markdown("#### 🛡️ Defend Your Checker")
    st.markdown(
        "Target language: strings over {0,1} with an **odd number of 1s** that **end in 0**."
    )

    if dfa is None or not d.is_complete_and_deterministic(dfa):
        st.warning("Finish building a complete, deterministic machine before defending it.")
        return

    predicate = d.INDEPENDENT_PREDICATES[_TARGET_REF]
    probes = ["", "1", "0", "01", "10", "11", "001", "0101", "0001", "100", "1110", "0110"]
    mismatches = [w for w in probes if d.accepts(dfa, w) != predicate(w)]
    if mismatches:
        st.error(
            f"Before defending it: this machine still disagrees with the target language on "
            f"{mismatches}. Go back and repair it first."
        )
        return

    answers = state["answers"]

    st.markdown("**1. STATE MEANINGS** — In your own words, what does each state remember?")
    for s in dfa.states:
        answers[f"meaning_{s}"] = st.text_area(
            f"{s}:", value=answers.get(f"meaning_{s}", dfa.meanings.get(s, "")),
            key=f"{instance_id}_meaning_{s}", height=60,
        )

    st.markdown("**2. START STATE** — Why is this the correct machine configuration before any input is read?")
    answers["start_reason"] = st.text_area(
        f"Your start state is {dfa.start}. Why is that correct for the empty string?",
        value=answers.get("start_reason", ""), key=f"{instance_id}_start_reason", height=60,
    )

    st.markdown("**3. A KEY TRANSITION** — Pick one transition and justify it.")
    col1, col2 = st.columns(2)
    with col1:
        pick_state = st.selectbox("State:", dfa.states, key=f"{instance_id}_pick_state")
    with col2:
        pick_symbol = st.selectbox("Symbol:", dfa.alphabet, key=f"{instance_id}_pick_symbol")
    dest = dfa.transitions.get((pick_state, pick_symbol))
    st.caption(f"Your machine: {pick_state} + {pick_symbol} → {dest}")
    answers["transition_reason"] = st.text_area(
        "Why does reading that symbol from that state lead there?",
        value=answers.get("transition_reason", ""), key=f"{instance_id}_transition_reason", height=60,
    )

    st.markdown("**4. ACCEPTING STATES** — Why do exactly these states belong to F, and no others?")
    st.caption(f"F = {{{', '.join(sorted(dfa.accept))}}}")
    answers["accept_reason"] = st.text_area(
        "Your justification:", value=answers.get("accept_reason", ""),
        key=f"{instance_id}_accept_reason", height=60,
    )

    st.markdown("**5. EPSILON BEHAVIOR** — Should the empty string be accepted? Does your machine agree?")
    empty_expected = predicate("")
    empty_actual = d.accepts(dfa, "")
    st.caption(
        f"Target says: {'ACCEPT' if empty_expected else 'REJECT'} · Your machine says: "
        f"{'ACCEPT' if empty_actual else 'REJECT'}"
    )
    answers["epsilon_reason"] = st.text_area(
        "Why is that the correct behavior on ε?", value=answers.get("epsilon_reason", ""),
        key=f"{instance_id}_epsilon_reason", height=60,
    )

    st.markdown("**6. MEANING-PRESERVATION** — If you renamed every state, would this machine still be correct?")
    choice = st.radio(
        "Your answer:",
        ["Yes - correctness depends on the transition structure, not the names",
         "No - the names themselves are part of what makes it correct"],
        key=f"{instance_id}_meaning_preservation", index=None,
    )
    answers["meaning_preservation"] = choice

    st.markdown("**7. LANGUAGE CORRESPONDENCE** — In plain language, what does this machine actually check?")
    answers["language_correspondence"] = st.text_area(
        "Describe the language your machine recognizes, in your own words:",
        value=answers.get("language_correspondence", ""), key=f"{instance_id}_language_correspondence", height=60,
    )

    required_text_fields = [
        "start_reason", "transition_reason", "accept_reason", "epsilon_reason", "language_correspondence",
    ]
    all_meanings_filled = all(answers.get(f"meaning_{s}", "").strip() for s in dfa.states)
    all_text_filled = all(answers.get(k, "").strip() for k in required_text_fields)
    meaning_preservation_answered = answers.get("meaning_preservation") is not None

    if st.button("Submit defense", key=f"{instance_id}_submit"):
        if all_meanings_filled and all_text_filled and meaning_preservation_answered:
            if answers["meaning_preservation"].startswith("Yes"):
                interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
                state["submitted"] = True
            else:
                st.warning(
                    "Reconsider question 6: your machine's correctness comes from its transition "
                    "structure and which states are accepting - the names you chose are for your own "
                    "understanding, not part of the formal machine."
                )
        else:
            st.warning("Answer every question above before submitting your defense.")

    if state.get("submitted"):
        st.success(
            "Defense accepted. You built and justified a complete, deterministic checker for an "
            "unfamiliar language, using only what you were taught in this arc."
        )

    if is_complete(instance_id):
        st.caption("✓ Defended the finished capstone machine.")
