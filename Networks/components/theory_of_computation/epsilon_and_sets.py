"""Empty string, the epsilon / empty-set / singleton distinction, minimal
set vocabulary, and the Sigma-star explorer (Arc 1 spec S19-23, reused for
the S46 final Sigma-star check via config["with_quiz"]).

Modes via config["mode"]:
    "empty_string" - discovers that a string with zero symbols is still a
                     string, then names it epsilon.
    "triad"        - the critical epsilon / empty-set / {epsilon} teaching
                     moment (spec S20), three structurally different
                     objects, never distinguished by color alone.
    "set_intro"    - the minimum set vocabulary Arc 1 needs.
    "sigma_star"   - the bounded, level-by-level Sigma-star explorer.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import toc_model as m, toc_tokens

_NAMESPACE = "toc_epsilon"


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode")
    dispatch = {
        "empty_string": _render_empty_string,
        "triad": _render_triad,
        "set_intro": _render_set_intro,
        "sigma_star": _render_sigma_star,
    }
    fn = dispatch.get(mode)
    if fn is None:
        st.error(f"Unknown epsilon_and_sets mode: '{mode}'")
        return
    fn(config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


# --- Empty string -----------------------------------------------------------


def _render_empty_string(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")

    st.markdown("#### 0️⃣ Can a String Have Zero Symbols?")
    st.markdown("**Can we make a string containing zero symbols?**")
    toc_tokens.render_token_strip(m.EPSILON)

    guess = st.radio("Is this still a string?", ["Yes", "No"], key=f"{instance_id}_guess", index=None)
    if st.button("Check", key=f"{instance_id}_check") and guess is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.success(
            "Yes. This is still a string. We call it the **empty string**, "
            "written **ε** (epsilon)."
        )
        st.code(f"|ε| = {len(m.EPSILON)}", language=None)
        st.markdown("The empty string contains zero symbols.")

    if is_complete(instance_id):
        st.caption("✓ Discovered the empty string.")


# --- The triad: epsilon / empty set / {epsilon} -----------------------------


def _render_triad(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")

    st.markdown("#### 🔺 Three Objects That Look Similar and Are Not the Same")

    col_a, col_b, col_c = st.columns(3)
    with col_a:
        st.markdown("**Object A**")
        st.code("ε", language=None)
        st.caption("One string. That string has zero symbols.")
    with col_b:
        st.markdown("**Object B**")
        with st.container(border=True):
            st.caption("( empty — contains nothing )")
        st.code("∅", language=None)
        st.caption(
            "This represents an **empty set**: a collection containing nothing. "
            "A language is a set of strings, so ∅ can represent a language containing no strings."
        )
    with col_c:
        st.markdown("**Object C**")
        with st.container(border=True):
            st.code("ε", language=None)
        st.code("{ε}", language=None)
        st.caption(
            "This is a set containing exactly one string, and that string is the empty string."
        )

    st.markdown("**Established facts:**")
    st.markdown(
        "- `|ε| = 0`\n"
        "- ε is a string\n"
        "- ∅ contains zero elements\n"
        "- {ε} contains one element\n"
        "- {ε} is **not** empty — it has one member, ε\n"
        "- ε ≠ ∅ — one is a string, the other is a set with no members"
    )

    st.markdown("**Comprehension check:**")
    questions = [
        ("Which one is a string, not a set?", ["ε", "∅", "{ε}"], "ε"),
        ("Which one has zero elements?", ["ε", "∅", "{ε}"], "∅"),
        ("Which one is a set containing exactly one string?", ["ε", "∅", "{ε}"], "{ε}"),
    ]
    answered = 0
    for i, (q, opts, correct) in enumerate(questions):
        choice = st.radio(q, opts, key=f"{instance_id}_q{i}", index=None)
        if choice is not None:
            answered += 1
            if choice == correct:
                st.success(f"Correct — {correct} is the answer.")
            else:
                st.warning(f"Not quite. The answer is {correct}.")

    if answered == len(questions):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)

    if is_complete(instance_id):
        st.caption("✓ Distinguished ε, ∅, and {ε}.")


# --- Minimal set vocabulary --------------------------------------------------


def _render_set_intro(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")

    st.markdown("#### 🧺 Sets")
    st.markdown("A **set** is a collection of objects.")
    st.code("{0,1}\n{a,b}\n{ε}\n∅", language=None)

    choice = st.radio("Which of these sets has exactly two elements?",
                       ["{0,1}", "{ε}", "∅"], key=f"{instance_id}_pick", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if choice == "{0,1}":
            st.success("Correct — {0,1} lists two elements: 0 and 1.")
        else:
            st.warning("Not quite. {0,1} is the one with exactly two elements.")

    if is_complete(instance_id):
        st.caption("✓ Checked.")


# --- Sigma-star explorer ------------------------------------------------


def _render_sigma_star(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    alphabet = config.get("alphabet", ["a", "b"])
    max_visible = config.get("max_length", 3)
    with_quiz = config.get("with_quiz", False)

    st.markdown("#### ⭐ All the Strings There Could Be")
    st.markdown(
        f"Using the alphabet Σ = {{{', '.join(alphabet)}}}, here are all the strings "
        f"of each length, starting from length 0:"
    )

    shown = st.slider("Show strings up to length:", 0, max_visible, min(2, max_visible), key=f"{instance_id}_len")
    levels = m.sigma_star_by_length(alphabet, max_visible)
    for n in range(shown + 1):
        strings = levels[n]
        label = "ε" if n == 0 else ", ".join(strings)
        st.markdown(f"**length {n}** ({m.count_strings_of_length(len(alphabet), n)} string{'s' if n != 1 else ''}): `{label}`")

    st.caption(
        f"With {len(alphabet)} symbols, there are {len(alphabet)}ⁿ strings of length n "
        f"(k = number of symbols in the alphabet, n = the chosen length)."
    )
    st.markdown(
        "This collection continues forever, because there is no maximum string length. "
        "We call the set of **all** finite strings over Σ — including ε — **Σ\\*** (\"Sigma star\")."
    )
    st.caption("Σ* is far larger than what is displayed above - only a small window is ever shown.")

    interacted = interaction_tracking.track_change(f"{instance_id}_len_track", shown, min(2, max_visible))

    if with_quiz:
        st.markdown("**Final Σ\\* check:**")
        checks = [
            ("Is ε included in Σ*?", ["Yes", "No"], "Yes"),
            ("Does every string shown use only symbols from Σ?", ["Yes", "No"], "Yes"),
            ("Is Σ* larger than the strings shown above?", ["Yes", "No"], "Yes"),
        ]
        answered = 0
        for i, (q, opts, correct) in enumerate(checks):
            choice = st.radio(q, opts, key=f"{instance_id}_quiz{i}", index=None)
            if choice is not None:
                answered += 1
                if choice == correct:
                    st.success("Correct.")
                else:
                    st.warning(f"Not quite — the answer is {correct}.")
        if answered == len(checks):
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    elif interacted:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)

    if is_complete(instance_id):
        st.caption("✓ Explored Σ*.")
