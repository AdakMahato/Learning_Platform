"""TOC-4.6 capstone: an unfamiliar language, zero scaffolding, and a
structured defense of the finished NFA (Arc 4 spec S22-S25, S76-S77).

The construction and audit stages reuse nfa_construction_workbench's
"build" (guidance="independent") and "audit" modes directly - exactly the
same reuse Arc 3's dfa_capstone.py established. This module supplies the
one genuinely new piece: the structured defense, adapted for NFA-specific
justification (why nondeterminism, why one path is enough, why a failed
branch doesn't invalidate a successful one, and whether/where
ε-transitions were used) - plus saving the finished, validated
construction to the Case File (spec S77: only after structural/behavioral
validity, never a partial/invalid machine).
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import case_file as cf, toc_model as m, toc_nfa_model as n

_NAMESPACE = "toc_nfa_capstone"
_TARGET_REF = "capstone"

# A dedicated, persistent Case File entry for the capstone language - the
# same pattern Arc 2's memory_capstone.py established for its own
# unfamiliar final case (ENDS01_CASE). "contains 101 OR ends in 00" is a
# genuine compound (OR) condition that toc_model's closed Rule vocabulary
# cannot express, so `hidden_rule` below is a documented PLACEHOLDER only
# - Arc 4 never evaluates it; every membership verdict here comes from
# toc_nfa_model.INDEPENDENT_PREDICATES["capstone"] instead.
CAPSTONE_NFA_CASE = m.LanguageCase(
    id="case_101_or_end00", case_number="#007", title="Contains 101, or Ends in 00",
    alphabet=["0", "1"],
    hidden_rule=m.Rule(m.RULE_CONTAINS_PATTERN, {"pattern": "101"}),
    specimens=["101", "00", "1010", "1101", "111", "0", "1", "1100", "10100"],
)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode", "defense")
    if mode == "defense":
        _render_defense(config)
    else:
        st.error(f"Unknown nfa_capstone mode: '{mode}'")


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def _defense_state(instance_id: str) -> dict[str, Any]:
    return st.session_state.setdefault(f"{_NAMESPACE}_defense_instances", {}).setdefault(instance_id, {"answers": {}})


def _get_built_nfa(workbench_instance_id: str) -> n.NFA | None:
    store = st.session_state.get("toc_nfa_workbench_builder_instances", {})
    built = store.get(workbench_instance_id, {}).get("nfa")
    if built is None or not built.states or built.start is None:
        return None
    return built


def _render_defense(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    workbench_instance_id = config.get("workbench_instance_id", "capstone_build")
    nfa = _get_built_nfa(workbench_instance_id)
    state = _defense_state(instance_id)

    st.markdown("#### 🛡️ Defend Your NFA")
    st.markdown("Target language: binary strings that **contain 101**, or that **end in 00**.")

    if nfa is None or not n.is_valid_structure(nfa):
        st.warning("Finish building a structurally valid machine before defending it.")
        return

    predicate = n.INDEPENDENT_PREDICATES[_TARGET_REF]
    probes = ["", "0", "1", "00", "101", "1010", "1101", "111", "1100", "10100", "0101", "110"]
    mismatches = [w for w in probes if n.accepts(nfa, w) != predicate(w)]
    if mismatches:
        st.error(f"Before defending it: this machine still disagrees with the target language on {mismatches}. Go back and repair it first.")
        return

    answers = state["answers"]

    st.markdown("**1. STATE MEANINGS** — In your own words, what does each state represent?")
    for s in nfa.states:
        answers[f"meaning_{s}"] = st.text_area(f"{s}:", value=answers.get(f"meaning_{s}", nfa.meanings.get(s, "")),
                                                key=f"{instance_id}_meaning_{s}", height=60)

    st.markdown("**2. WHY NONDETERMINISM?** — Where does your machine genuinely need to keep more than one possibility alive?")
    answers["why_nondeterminism"] = st.text_area(
        "Your explanation:", value=answers.get("why_nondeterminism", ""), key=f"{instance_id}_why_nd", height=60,
    )

    st.markdown("**3. ONE PATH IS ENOUGH** — Why does your machine only need ONE complete successful path, not all of them?")
    answers["one_path_enough"] = st.text_area(
        "Your explanation:", value=answers.get("one_path_enough", ""), key=f"{instance_id}_one_path", height=60,
    )

    st.markdown("**4. A FAILED BRANCH** — Pick a branch that can die partway through. Why doesn't its failure invalidate a different, successful branch?")
    answers["failed_branch"] = st.text_area(
        "Your explanation:", value=answers.get("failed_branch", ""), key=f"{instance_id}_failed_branch", height=60,
    )

    has_epsilon = nfa.has_epsilon_transitions()
    st.markdown("**5. ε-TRANSITIONS** — Did you use any? Why or why not?")
    st.caption(f"Your machine {'uses' if has_epsilon else 'does not use'} ε-transitions.")
    answers["epsilon_usage"] = st.text_area(
        "Your explanation:", value=answers.get("epsilon_usage", ""), key=f"{instance_id}_epsilon_usage", height=60,
    )

    st.markdown("**6. NOT RANDOM** — If you renamed every state, would this machine still be correct?")
    choice = st.radio(
        "Your answer:",
        ["Yes - correctness depends on the transition structure and which states are accepting, not the names",
         "No - the names themselves are part of what makes it correct"],
        key=f"{instance_id}_meaning_preservation", index=None,
    )
    answers["meaning_preservation"] = choice

    st.markdown("**7. LANGUAGE CORRESPONDENCE** — In plain language, what does this machine actually check?")
    answers["language_correspondence"] = st.text_area(
        "Describe the language your machine recognizes, in your own words:",
        value=answers.get("language_correspondence", ""), key=f"{instance_id}_language_correspondence", height=60,
    )

    required_fields = ["why_nondeterminism", "one_path_enough", "failed_branch", "epsilon_usage", "language_correspondence"]
    all_meanings_filled = all(answers.get(f"meaning_{s}", "").strip() for s in nfa.states)
    all_text_filled = all(answers.get(k, "").strip() for k in required_fields)
    meaning_preservation_answered = answers.get("meaning_preservation") is not None

    if st.button("Submit defense", key=f"{instance_id}_submit"):
        if all_meanings_filled and all_text_filled and meaning_preservation_answered:
            if answers["meaning_preservation"].startswith("Yes"):
                interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
                state["submitted"] = True
                _save_to_case_file(nfa, probes, predicate)
            else:
                st.warning(
                    "Reconsider question 6: your machine's correctness comes from its transition structure "
                    "and which states are accepting - the names you chose are for your own understanding, "
                    "not part of the formal machine."
                )
        else:
            st.warning("Answer every question above before submitting your defense.")

    if state.get("submitted"):
        st.success(
            "Defense accepted. You built and justified a complete NFA for an unfamiliar language, using "
            "nondeterminism and (if you chose to) ε-transitions, entirely on your own."
        )

    if is_complete(instance_id):
        st.caption("✓ Defended the finished capstone NFA.")


def _save_to_case_file(nfa: n.NFA, test_strings: list[str], predicate) -> None:
    """Only ever called after the mismatch-free check above - never saves
    a partial or invalid machine as "final" (spec S77)."""
    case_id = CAPSTONE_NFA_CASE.id
    cf.ensure_case(CAPSTONE_NFA_CASE, arc_label="Arc 4")
    cf.set_nfa_construction(case_id, nfa.states, nfa.meanings, nfa.transitions, nfa.epsilon_transitions, nfa.start, nfa.accept)
    for w in test_strings:
        actual = n.accepts(nfa, w)
        verdict = "ACCEPT" if actual else "REJECT"
        cf.record_nfa_test(case_id, w, verdict, actual == predicate(w))
