"""Language construction: the learner defines a language instead of just
identifying one (Arc 1 spec S34-35, reused for the S40 "define one
yourself" ownership moment via config["ownership_framing"]).

Unlike the Rule Lens's "build" mode (hypothesis_lens.py), there is no
secret to protect here - the learner is the author of the rule, so its
consequences are shown immediately and honestly, using the same
deterministic, rule-aware candidate generator as Attack Your Rule
(toc_model.generate_attack_candidates), never random strings.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import toc_model as m, toc_tokens

_NAMESPACE = "toc_construction"

_ALPHABET_OPTIONS: dict[str, list[str]] = {"{a, b}": ["a", "b"], "{0, 1}": ["0", "1"]}


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    ownership = config.get("ownership_framing", False)

    st.markdown("#### 🏗️ Define a Language" if ownership else "#### 🏗️ Language Construction")
    if ownership:
        st.caption("Now it's your turn - define one yourself. Choose an alphabet and a rule.")
    else:
        st.caption("So far you have identified languages. Now build one.")

    alphabet_label = st.selectbox("Choose an alphabet", list(_ALPHABET_OPTIONS), key=f"{instance_id}_alphabet")
    alphabet = _ALPHABET_OPTIONS[alphabet_label]

    menu = m.dimension_menu(alphabet)
    labels = [d["label"] for d in menu]
    dim_index = st.selectbox("Choose a rule dimension", range(len(menu)), format_func=lambda i: labels[i], key=f"{instance_id}_dim")
    dim = menu[dim_index]

    kwargs: dict[str, Any] = {}
    if dim.get("needs_symbol"):
        kwargs["symbol"] = st.selectbox("Which symbol?", alphabet, key=f"{instance_id}_symbol")
    if dim.get("needs_comparator"):
        comparator_labels = {"even": "an even number of", "odd": "an odd number of",
                              "exact": "exactly N", "at_least": "at least N", "at_most": "at most N"}
        kwargs["comparator"] = st.selectbox("How should the count compare?", list(comparator_labels),
                                             format_func=lambda k: comparator_labels[k], key=f"{instance_id}_comparator")
    if dim.get("needs_n") and kwargs.get("comparator") in ("exact", "at_least", "at_most"):
        kwargs["n"] = st.number_input("N =", min_value=0, max_value=6, value=1, step=1, key=f"{instance_id}_n")
    if dim.get("needs_parity"):
        kwargs["parity"] = st.selectbox("Even or odd length?", ["even", "odd"], key=f"{instance_id}_parity")
    if dim.get("needs_prefix"):
        kwargs["prefix"] = st.selectbox("Starts with which symbol?", alphabet, key=f"{instance_id}_prefix")
    if dim.get("needs_suffix"):
        kwargs["suffix"] = st.selectbox("Ends with which symbol?", alphabet, key=f"{instance_id}_suffix")
    if dim.get("needs_pattern"):
        patterns = alphabet + [a + b for a in alphabet for b in alphabet]
        kwargs["pattern"] = st.selectbox("Contains which pattern?", patterns, key=f"{instance_id}_pattern")

    rule = m.build_rule_from_selection(dim["key"], **kwargs)
    description = m.describe_rule(rule)
    st.info(f"**Your language:** the set of {description}.")

    if st.button("Generate test strings for my language", key=f"{instance_id}_generate"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.session_state[f"{instance_id}_generated"] = m.generate_attack_candidates(rule, alphabet)

    generated = st.session_state.get(f"{instance_id}_generated")
    if generated:
        st.markdown("**How your language treats these strings:**")
        for w in generated:
            toc_tokens.render_token_strip(w)
            verdict = m.membership_verdict(w, rule)
            st.markdown(f"→ **{verdict}** — {m.explain_membership(w, rule)}")

    if is_complete(instance_id):
        st.caption("✓ Constructed a language and inspected its behavior.")


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)
