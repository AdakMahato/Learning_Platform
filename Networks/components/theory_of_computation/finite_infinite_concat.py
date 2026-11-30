"""Finite vs. infinite languages, and concatenation (Arc 1 spec S30-33,
S48).

Modes via config["mode"]:
    "finite_infinite" - teaches the distinction with one finite and one
                        infinite example, then an interactive comparison.
    "concatenation"   - teaches wv, then lets the learner combine two
                        strings themselves and see that order matters
                        (also reused, unchanged, for the S48 final check).
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import toc_model as m, toc_tokens

_NAMESPACE = "toc_finite_concat"


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode")
    if mode == "finite_infinite":
        _render_finite_infinite(config)
    elif mode == "concatenation":
        _render_concatenation(config)
    else:
        st.error(f"Unknown finite_infinite_concat mode: '{mode}'")


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


# --- Finite / infinite ----------------------------------------------------


def _render_finite_infinite(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")

    st.markdown("#### ♾️ Finite or Infinite?")
    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**L₁ = {a, ab, abb}**")
        st.caption("Every member can be listed - there are exactly three, and no more.")
        st.markdown("This is a **finite language**.")
    with col2:
        st.markdown("**L₂ = {ε, a, aa, aaa, aaaa, ...}**")
        st.caption("The pattern continues without ever reaching a final member.")
        st.markdown("This is an **infinite language**.")

    st.markdown(
        "Important: **each individual string is finite** (even \"aaaa\" has a definite, finite length) - "
        "but a **language can still contain infinitely many** such finite strings."
    )

    st.markdown("**Comprehension check — can every member be listed in one finite list?**")
    for label, lang, answer in [("L₁ = {a, ab, abb}", "L1", "Yes"), ("L₂ = {ε, a, aa, aaa, ...}", "L2", "No")]:
        choice = st.radio(label, ["Yes", "No"], key=f"{instance_id}_{lang}", index=None)
        if choice is not None:
            if choice == answer:
                st.success("Correct.")
            else:
                st.warning(f"Not quite - the answer is {answer}.")

    answered = all(
        st.session_state.get(f"{instance_id}_{lang}") is not None for lang in ("L1", "L2")
    )
    if answered:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)

    if is_complete(instance_id):
        st.caption("✓ Distinguished finite from infinite languages.")


# --- Concatenation ----------------------------------------------------------


def _render_concatenation(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    alphabet = config.get("alphabet", ["a", "b"])

    st.markdown("#### 🔗 Concatenation")
    st.markdown("Let `w = ab` and `v = 101`. w and v are simply names for two strings.")
    toc_tokens.render_token_strip("ab")
    toc_tokens.render_token_strip("101")
    st.markdown("Putting one string immediately after another is called **concatenation**:")
    toc_tokens.render_token_strip("ab101")
    st.code("wv = ab101", language=None)
    st.caption(
        "Concatenation only cares about gluing the two symbol sequences together in order - "
        "it does not require w and v to share the same alphabet."
    )
    st.code(f"|wv| = |w| + |v| = {len('ab')} + {len('101')} = {len('ab101')}", language=None)

    st.markdown("**Try it yourself. Does order matter?**")
    options = m.sigma_star_by_length(alphabet, 2)
    flat = [w for n in sorted(options) for w in options[n] if w]
    key_a, key_b = f"{instance_id}_a", f"{instance_id}_b"
    str_a = st.selectbox("String A", flat, index=0, key=key_a)
    str_b = st.selectbox("String B", flat, index=min(1, len(flat) - 1), key=key_b)

    pred_key = f"{instance_id}_pred"
    prediction = st.text_input("Predict A + B (type the combined string)", key=pred_key)
    if st.button("Reveal A+B and B+A", key=f"{instance_id}_reveal"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        ab = m.concatenate(str_a, str_b)
        ba = m.concatenate(str_b, str_a)
        if prediction.strip() == ab:
            st.success(f"Correct — A + B = {ab}")
        else:
            st.info(f"A + B = {ab}")
        st.markdown(f"**A + B** = `{ab}`  ·  **B + A** = `{ba}`")
        if ab != ba:
            st.caption("A + B and B + A are different strings here - order matters in concatenation.")
        else:
            st.caption("In this particular case A + B and B + A happen to match - try a different pair.")

    if is_complete(instance_id):
        st.caption("✓ Explored concatenation and order.")
