"""The Rule Lens: hypothesis building (Arc 1 spec S11-12) and the "Attack
Your Rule" signature experience (spec S36-38, S70-71).

Two modes via config["mode"]:
    "build"  - structured hypothesis builder. Produces a Rule via a fixed,
               closed menu of dimensions (never free text, never eval/exec)
               and appends it to the Case File's hypothesis history.
    "attack" - the learner's current hypothesis is tested against a
               deliberately curated set of strategic candidates (plus an
               authoritative bounded search, so "no contradiction found"
               is never a claim resting only on a hand-picked list). A
               genuine mismatch is surfaced as a counterexample; survival
               is reported as evidence, never as proof.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import case_file, toc_model as m, toc_tokens

_NAMESPACE = "toc_hypothesis"
_VERDICT_OPTIONS = ["— not yet decided —", "BELONGS", "DOES NOT BELONG"]


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode", "build")
    if mode == "build":
        _render_build(config)
    elif mode == "attack":
        _render_attack(config)
    else:
        st.error(f"Unknown hypothesis_lens mode: '{mode}'")


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


# --- Build mode -------------------------------------------------------


def _build_state(instance_id: str) -> dict[str, Any]:
    return st.session_state.setdefault(f"{_NAMESPACE}_build_instances", {}).setdefault(instance_id, {})


def _render_build(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    case = m.ALL_CASES[config["case_id"]]
    case_file.ensure_case(case)  # defensive: Case File is session-only and may be empty even if mission progress was restored
    state = _build_state(instance_id)

    st.markdown("#### 🔎 Build a Hypothesis")
    st.caption(
        "A hypothesis is a rule you think explains the examples. "
        "We will test it rather than assume it is correct."
    )
    st.markdown("**What do you think separates the two groups?**")

    menu = m.dimension_menu(case.alphabet)
    labels = [d["label"] for d in menu]
    dim_index = st.selectbox("Choose a dimension to build your rule from", range(len(menu)),
                              format_func=lambda i: labels[i], key=f"{instance_id}_dim")
    dim = menu[dim_index]

    kwargs: dict[str, Any] = {}
    if dim.get("needs_symbol"):
        kwargs["symbol"] = st.selectbox("Which symbol?", case.alphabet, key=f"{instance_id}_symbol")
    if dim.get("needs_comparator"):
        comparator_labels = {"even": "an even number of", "odd": "an odd number of",
                              "exact": "exactly N", "at_least": "at least N", "at_most": "at most N"}
        kwargs["comparator"] = st.selectbox(
            "How should the count compare?", list(comparator_labels),
            format_func=lambda k: comparator_labels[k], key=f"{instance_id}_comparator",
        )
    if dim.get("needs_n") and kwargs.get("comparator") in ("exact", "at_least", "at_most"):
        kwargs["n"] = st.number_input("N =", min_value=0, max_value=6, value=1, step=1, key=f"{instance_id}_n")
    if dim.get("needs_parity"):
        kwargs["parity"] = st.selectbox("Even or odd length?", ["even", "odd"], key=f"{instance_id}_parity")
    if dim.get("needs_prefix"):
        kwargs["prefix"] = st.selectbox("Starts with which symbol?", case.alphabet, key=f"{instance_id}_prefix")
    if dim.get("needs_suffix"):
        kwargs["suffix"] = st.selectbox("Ends with which symbol?", case.alphabet, key=f"{instance_id}_suffix")
    if dim.get("needs_pattern"):
        patterns = case.alphabet + [a + b for a in case.alphabet for b in case.alphabet]
        kwargs["pattern"] = st.selectbox("Contains which pattern?", patterns, key=f"{instance_id}_pattern")

    rule = m.build_rule_from_selection(dim["key"], **kwargs)
    summary = m.describe_rule(rule)

    st.info(f"**Your hypothesis:** the language contains {summary}.\n\n`HYPOTHESIS — NOT YET ESTABLISHED`")

    if st.button("Add this hypothesis to the Case File", key=f"{instance_id}_add"):
        case_file.add_hypothesis(case.id, rule, note="Not yet tested.")
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.success("Hypothesis recorded.")
        st.rerun()

    if is_complete(instance_id):
        st.caption("✓ At least one hypothesis has been recorded for this case.")


# --- Attack mode --------------------------------------------------------


def _attack_state(instance_id: str) -> dict[str, Any]:
    return st.session_state.setdefault(f"{_NAMESPACE}_attack_instances", {}).setdefault(
        instance_id, {"predictions": {}, "revealed": False, "candidates": None}
    )


def _render_attack(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    case = m.ALL_CASES[config["case_id"]]
    case_file.ensure_case(case)  # defensive: Case File is session-only and may be empty even if mission progress was restored
    state = _attack_state(instance_id)

    st.markdown("#### ⚔️ Attack Your Rule")
    st.caption(
        "To attack a rule means to deliberately look for cases that could reveal that our rule "
        "is too broad or too narrow. This is mathematical investigation, not a game."
    )
    st.caption(
        "A counterexample is one specific case that shows a general claim is false. "
        "If a rule claims something about every string, one string that breaks the rule "
        "is enough to disprove that rule as stated."
    )

    hypothesis = case_file.get_current_hypothesis_rule(case.id)
    if hypothesis is None:
        st.warning("Build a hypothesis before testing it.")
        return

    current = case_file.get_case(case.id)["current_hypothesis"]
    st.markdown(f"**Current hypothesis:** the language contains {current['summary']}.")

    if state["candidates"] is None:
        curated = m.generate_attack_candidates(hypothesis, case.alphabet)
        deeper = m.find_counterexample(hypothesis, case.hidden_rule, case.alphabet, max_length=6)
        candidates = list(dict.fromkeys(curated + ([deeper] if deeper is not None and deeper not in curated else [])))
        state["candidates"] = candidates
    candidates: list[str] = state["candidates"]

    st.markdown("**Predict each test case using your hypothesis:**")
    for w in candidates:
        with st.container(border=True):
            toc_tokens.render_token_strip(w)
            key = f"{instance_id}_predict_{w}"
            current_pred = state["predictions"].get(w, _VERDICT_OPTIONS[0])
            pred = st.selectbox("Your prediction", _VERDICT_OPTIONS,
                                 index=_VERDICT_OPTIONS.index(current_pred),
                                 key=key, disabled=state["revealed"])
            state["predictions"][w] = pred

    all_predicted = all(v != _VERDICT_OPTIONS[0] for v in state["predictions"].values()) and len(state["predictions"]) == len(candidates)

    if not state["revealed"]:
        if st.button("Run the attack", disabled=not all_predicted, key=f"{instance_id}_run"):
            state["revealed"] = True
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.rerun()
        if not all_predicted:
            st.caption("Predict every test case before running the attack.")
        return

    contradiction_found = False
    for w in candidates:
        hyp_says = m.evaluate_rule(w, hypothesis)
        actual_belongs = m.evaluate_rule(w, case.hidden_rule)
        actual_label = "BELONGS" if actual_belongs else "DOES NOT BELONG"
        hyp_label = "BELONGS" if hyp_says else "DOES NOT BELONG"
        mismatch = hyp_label != actual_label
        case_file.record_tested_string(case.id, w, m.membership_verdict(w, case.hidden_rule))
        case_file.record_example(case.id, w, is_positive=actual_belongs)
        if mismatch:
            contradiction_found = True
            st.markdown(f"`{w}` → actually **{actual_label}**, but your hypothesis says {hyp_label}.")
            st.caption(f"**Counterexample found.** This case shows your hypothesis is too "
                       f"{'narrow' if actual_belongs else 'broad'} as stated.")
        else:
            st.markdown(f"`{w}` → **{actual_label}** — matches your hypothesis.")

    st.divider()
    if contradiction_found:
        case_file.update_current_hypothesis_status(
            case.id, case_file.STATUS_COUNTEREXAMPLE_FOUND,
            note="A counterexample was found during Attack Your Rule.",
        )
        st.error("A counterexample was found. Repair your hypothesis and test again.")
        _render_repair(instance_id, case, state)
    else:
        case_file.update_current_hypothesis_status(
            case.id, case_file.STATUS_SUPPORTED,
            note="No contradiction found in these tests.",
        )
        st.success("No contradiction found in these tests.")
        st.caption(
            "Your rule survived these tests. That gives evidence that the rule may be right. "
            "But checking finitely many strings does not by itself prove that the rule works "
            "for every possible string."
        )


def _render_repair(instance_id: str, case: m.LanguageCase, state: dict[str, Any]) -> None:
    """A compact rule-repair form shown only after a counterexample is
    found - closes the "repair hypothesis -> retest" loop (spec S36)
    within this same stage, rather than leaving the learner stuck once a
    hypothesis is broken."""
    st.markdown("**Repair your hypothesis:**")
    menu = m.dimension_menu(case.alphabet)
    labels = [d["label"] for d in menu]
    dim_index = st.selectbox("Choose a dimension", range(len(menu)), format_func=lambda i: labels[i],
                              key=f"{instance_id}_repair_dim")
    dim = menu[dim_index]

    kwargs: dict[str, Any] = {}
    if dim.get("needs_symbol"):
        kwargs["symbol"] = st.selectbox("Which symbol?", case.alphabet, key=f"{instance_id}_repair_symbol")
    if dim.get("needs_comparator"):
        comparator_labels = {"even": "an even number of", "odd": "an odd number of",
                              "exact": "exactly N", "at_least": "at least N", "at_most": "at most N"}
        kwargs["comparator"] = st.selectbox("How should the count compare?", list(comparator_labels),
                                             format_func=lambda k: comparator_labels[k],
                                             key=f"{instance_id}_repair_comparator")
    if dim.get("needs_n") and kwargs.get("comparator") in ("exact", "at_least", "at_most"):
        kwargs["n"] = st.number_input("N =", min_value=0, max_value=6, value=1, step=1, key=f"{instance_id}_repair_n")
    if dim.get("needs_parity"):
        kwargs["parity"] = st.selectbox("Even or odd length?", ["even", "odd"], key=f"{instance_id}_repair_parity")
    if dim.get("needs_prefix"):
        kwargs["prefix"] = st.selectbox("Starts with which symbol?", case.alphabet, key=f"{instance_id}_repair_prefix")
    if dim.get("needs_suffix"):
        kwargs["suffix"] = st.selectbox("Ends with which symbol?", case.alphabet, key=f"{instance_id}_repair_suffix")
    if dim.get("needs_pattern"):
        patterns = case.alphabet + [a + b for a in case.alphabet for b in case.alphabet]
        kwargs["pattern"] = st.selectbox("Contains which pattern?", patterns, key=f"{instance_id}_repair_pattern")

    repaired_rule = m.build_rule_from_selection(dim["key"], **kwargs)
    st.caption(f"Repaired hypothesis: the language contains {m.describe_rule(repaired_rule)}.")

    if st.button("Repair and retest", key=f"{instance_id}_repair_submit"):
        case_file.add_hypothesis(case.id, repaired_rule, note="Repaired after a counterexample.")
        state["revealed"] = False
        state["candidates"] = None
        state["predictions"] = {}
        st.rerun()
