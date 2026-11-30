"""Language, language-as-a-set, subset (L subset-of Sigma*), and membership
(Arc 1 spec S24-29).

Uses `toc_model.TEACHING_RULE` / `TEACHING_ALPHABET` - a fixed, fully
transparent example - rather than any active investigation case's hidden
rule, so teaching these notations never leaks an ongoing case's answer
(see toc_model's own note on this).

DEVIATION FLAGGED FOR REVIEW: the Arc 1 spec's own S27 worked example
("w = 1011", "L = binary strings with an even number of 1s") is textually
identical to Case A's hidden rule (S9). Using it verbatim here would
reveal Case A's answer during the membership lesson, before Attack Your
Rule (S36) ever runs - a direct violation of the spec's own S83 "No
Answer Leakage" rule and of the evidence-vs-proof integrity the whole arc
is built around. This module keeps the worked example's spirit (a fully
worked, concrete counting-reasoning demonstration) but substitutes the
open TEACHING_RULE for the specific rule text, and is called out in the
final implementation report as the one deliberate deviation from literal
spec wording, per this task's own "explain the conflict, propose the
least-invasive fix, report the tradeoff" instruction.

Modes via config["mode"]:
    "language_intro"          - language as a set; description vs. the
                                language itself.
    "subset"                  - subset definition and the L subset-of
                                Sigma* visual.
    "membership"              - w in L / w not-in L, worked example, and
                                the Membership Inspector (predict-before-
                                reveal).
    "membership_vs_subset"    - stabilization-pass addition: a direct,
                                side-by-side contrast between "w in L"
                                (an ELEMENT question) and "S subset-of L"
                                (a SET question), built around a
                                deliberate near-confusion case where one
                                element of S belongs to L but S as a
                                whole still is not a subset of L.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import toc_model as m, toc_tokens

_NAMESPACE = "toc_language"


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode")
    dispatch = {
        "language_intro": _render_language_intro,
        "subset": _render_subset,
        "membership": _render_membership,
        "membership_vs_subset": _render_membership_vs_subset,
    }
    fn = dispatch.get(mode)
    if fn is None:
        st.error(f"Unknown language_and_membership mode: '{mode}'")
        return
    fn(config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def _sample_of(rule: m.Rule, alphabet: list[str], max_length: int, limit: int) -> list[str]:
    levels = m.sigma_star_by_length(alphabet, max_length)
    sample = []
    for n in sorted(levels):
        for w in levels[n]:
            if m.evaluate_rule(w, rule):
                sample.append(w)
            if len(sample) >= limit:
                return sample
    return sample


# --- Language intro ----------------------------------------------------


def _render_language_intro(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    rule, alphabet = m.TEACHING_RULE, m.TEACHING_ALPHABET

    st.markdown("#### 🗂️ Language")
    st.markdown(
        "We have been selecting certain strings from all the possible strings. "
        "That selected collection is what we call a **language**."
    )
    st.markdown("A **language** is a set of strings over an alphabet. We use **L** to name a language.")

    description = m.describe_rule(rule)
    sample = _sample_of(rule, alphabet, max_length=4, limit=6)

    st.markdown("**DESCRIPTION** (a rule in words):")
    st.code(description, language=None)
    st.markdown("**LANGUAGE** (the actual set of strings satisfying that description):")
    st.code(f"L = {{{', '.join(sample)}, ...}}", language=None)
    st.caption(
        "This is only a sample of the language. The language contains every string "
        "satisfying the definition, not merely the examples shown."
    )

    choice = st.radio(
        "True or false: the list above shows every string in L.",
        ["True", "False"], key=f"{instance_id}_tf", index=None,
    )
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if choice == "False":
            st.success("Correct — L contains every string starting with '1', which is far more than the sample shown.")
        else:
            st.warning("Not quite. The sample is only a small window; L contains every string satisfying the rule.")

    if is_complete(instance_id):
        st.caption("✓ Distinguished a language's description from the language itself.")


# --- Subset -------------------------------------------------------------


def _render_subset(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    rule, alphabet = m.TEACHING_RULE, m.TEACHING_ALPHABET

    st.markdown("#### 🔗 L ⊆ Σ*")
    st.markdown(
        "A set **A** is a **subset** of a set **B** if every element of A is also an element of B."
    )
    st.markdown(
        "Every string in a language must be one of the possible strings formed from its alphabet - "
        "so a language is always a subset of Σ*."
    )
    st.code("L ⊆ Σ*", language=None)
    st.markdown("- **L** — the language\n- **Σ\\*** — all finite strings over the alphabet\n- **⊆** — \"is a subset of\"")

    levels = m.sigma_star_by_length(alphabet, 3)
    all_strings = [w for n in sorted(levels) for w in levels[n]]
    in_l = [w for w in all_strings if m.evaluate_rule(w, rule)]
    not_in_l = [w for w in all_strings if not m.evaluate_rule(w, rule)]

    with st.container(border=True):
        st.caption(f"Σ* (a sample) — all finite strings over Σ = {{{', '.join(alphabet)}}}")
        with st.container(border=True):
            st.caption(f"L — {m.describe_rule(rule)}")
            st.code(", ".join(w if w else "ε" for w in in_l), language=None)
        st.markdown("**Outside L, but still in Σ\\*:**")
        st.code(", ".join(w if w else "ε" for w in not_in_l), language=None)

    choice = st.radio("Which is true?", ["L ⊆ Σ*", "Σ* ⊆ L"], key=f"{instance_id}_pick", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if choice == "L ⊆ Σ*":
            st.success("Correct — every string in L is also in Σ*, but Σ* has many strings not in L.")
        else:
            st.warning("Not quite. L is the smaller, selected collection; Σ* is everything.")

    if is_complete(instance_id):
        st.caption("✓ Connected L to Σ* as a subset.")


# --- Membership -----------------------------------------------------------


def _render_membership(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    rule, alphabet = m.TEACHING_RULE, m.TEACHING_ALPHABET

    st.markdown("#### 🎯 Membership")
    st.markdown(
        "**Membership** asks whether one particular string belongs to a language."
    )
    st.code("w ∈ L        w ∉ L", language=None)
    st.markdown(
        "- **w** — the particular string\n"
        "- **L** — the language\n"
        "- **∈** — means \"belongs to\" / \"is a member of\"\n"
        "- **∉** — means \"does not belong to\""
    )

    st.markdown("**Worked example:**")
    w = "1011"
    st.markdown(f"Let `w = {w}` and let L = {m.describe_rule(rule)}.")
    toc_tokens.render_token_strip(w)
    st.markdown(m.explain_membership(w, rule))
    verdict = "w ∈ L" if m.evaluate_rule(w, rule) else "w ∉ L"
    st.code(verdict, language=None)

    st.markdown(
        "A string that belongs to a language is sometimes called a **positive example** "
        "(w ∈ L). A string that does not belong is a **negative example** (w ∉ L). "
        "\"Belongs\" / \"does not belong\" is the language we will keep using most."
    )

    st.markdown("**Membership Inspector — predict before you see the answer:**")
    candidates = ["0", "1", "10", "01", "110", "011"]
    key = f"{instance_id}_inspect_w"
    chosen = st.selectbox("Pick a string to inspect", candidates, key=key)
    toc_tokens.render_token_strip(chosen)
    pred_key = f"{instance_id}_pred_{chosen}"
    prediction = st.radio("Your prediction", ["IN LANGUAGE", "NOT IN LANGUAGE"], key=pred_key, index=None)
    if st.button("Reveal", key=f"{instance_id}_reveal_{chosen}") and prediction is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        actual = "IN LANGUAGE" if m.evaluate_rule(chosen, rule) else "NOT IN LANGUAGE"
        if prediction == actual:
            st.success(f"Correct — {actual}.")
        else:
            st.warning(f"Actually {actual}.")
        st.caption(m.explain_membership(chosen, rule))

    if is_complete(instance_id):
        st.caption("✓ Used the Membership Inspector.")


# --- Membership vs. subset: element question vs. set question -------------


def _render_membership_vs_subset(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    rule, alphabet = m.TEACHING_RULE, m.TEACHING_ALPHABET

    st.markdown("#### 🧩 Element Question or Set Question?")
    st.markdown(
        "You have now used two different symbols that can look similar at a glance: "
        "**∈** and **⊆**. They ask fundamentally different KINDS of question."
    )
    col_elem, col_set = st.columns(2)
    with col_elem:
        st.markdown("**w ∈ L**")
        st.caption("w is a single STRING. This asks: does this ONE string belong to L?")
    with col_set:
        st.markdown("**S ⊆ L**")
        st.caption("S is a whole SET of strings. This asks: does EVERY string in S belong to L?")

    st.markdown(f"Let L = {m.describe_rule(rule)}.")

    state = st.session_state.setdefault(f"{instance_id}_mvs_state", {"elem_checked": False, "set_checked": False})

    st.markdown("---")
    st.markdown("**Part 1 — an element question**")
    w = "10"
    toc_tokens.render_token_strip(w)
    elem_choice = st.radio(f"Is `{w}` ∈ L?", ["Yes", "No"], key=f"{instance_id}_elem_pick", index=None)
    if st.button("Check", key=f"{instance_id}_elem_check") and elem_choice is not None:
        state["elem_checked"] = True
        w_in_l = m.evaluate_rule(w, rule)
        correct = "Yes" if w_in_l else "No"
        if elem_choice == correct:
            st.success(f"Correct — `{w}` ∈ L, because {m.explain_membership(w, rule)}")
        else:
            st.warning(f"Actually {correct} — {m.explain_membership(w, rule)}")

    st.markdown("**Part 2 — a set question (with a trap)**")
    s_strings = ["10", "01"]
    st.markdown(f"Now let S = {{{', '.join(s_strings)}}} — notice `{s_strings[0]}` is the very "
                f"string you just checked, and it IS in L.")
    toc_tokens.render_token_strip(", ".join(s_strings))
    set_choice = st.radio(f"Is S ⊆ L?", ["Yes", "No"], key=f"{instance_id}_set_pick", index=None)
    if st.button("Check", key=f"{instance_id}_set_check") and set_choice is not None:
        state["set_checked"] = True
        membership = {w2: m.evaluate_rule(w2, rule) for w2 in s_strings}
        is_subset = all(membership.values())
        correct = "Yes" if is_subset else "No"
        if set_choice == correct:
            st.success(f"Correct — S ⊆ L is **{correct}**.")
        else:
            st.warning(f"Actually **{correct}**.")
        for w2, belongs in membership.items():
            verdict = "∈ L" if belongs else "∉ L"
            st.markdown(f"- `{w2}` {verdict}")
        if not is_subset:
            offenders = [w2 for w2, belongs in membership.items() if not belongs]
            st.error(
                f"S ⊆ L needs **every** element of S to belong to L. `{s_strings[0]}` belonging to L "
                f"is not enough on its own — `{', '.join(offenders)}` breaks the subset relationship "
                f"all by itself. One exception is all it takes."
            )
        else:
            st.info("Every element of S belongs to L, so the whole set is contained in L.")

    if state["elem_checked"] and state["set_checked"]:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.markdown("---")
        st.success(
            "**The distinction:** `w ∈ L` compares an element to a set. `S ⊆ L` compares a set to "
            "a set, and demands the relationship hold for every single element — one string that "
            "does not belong is enough to make the whole subset claim false, even when other "
            "strings in S clearly do belong."
        )

    if is_complete(instance_id):
        st.caption("✓ Distinguished an element question (∈) from a set question (⊆).")
