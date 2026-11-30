"""Formal consolidation, the reference table, the final membership check,
and the Arc 2 conceptual bridge (Arc 1 spec S41-42, S45, S96).

The rest of the "integrated final investigation" (spec S43) deliberately
reuses specimen_tray + hypothesis_lens against toc_model.CASE_D_FINAL,
and epsilon_and_sets / finite_infinite_concat again for the S44/S46-48
final checks - those components are already fully generic over which
case/alphabet they're pointed at, so no new code is needed for them (see
the Arc 1 mission YAML for how they're sequenced). This module only holds
what genuinely has no existing home: the formal recap, the reference
table, the one specific worked membership example spec S45 asks for, and
the closing bridge.

Modes via config["mode"]:
    "consolidation"     - formal recap in taught order, plus revealing the
                          active case's real rule against the learner's
                          own surviving hypothesis (spec S41).
    "reference_table"   - the compact notation reference (spec S42).
    "membership_check"  - the S45 worked final membership example.
    "bridge"            - the Arc 2 conceptual hand-off (spec S96).
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import case_file, toc_model as m, toc_tokens

_NAMESPACE = "toc_final"


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode")
    dispatch = {
        "consolidation": _render_consolidation,
        "reference_table": _render_reference_table,
        "membership_check": _render_membership_check,
        "bridge": _render_bridge,
    }
    fn = dispatch.get(mode)
    if fn is None:
        st.error(f"Unknown final_investigation mode: '{mode}'")
        return
    fn(config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


# --- Formal consolidation ----------------------------------------------


def _render_consolidation(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    case = m.ALL_CASES[config["case_id"]]
    case_file.ensure_case(case)  # defensive: Case File is session-only and may be empty even if mission progress was restored

    st.markdown("### 📐 Put the Investigation Into Formal Language")
    st.caption(
        "A \"formal language\" here means a precisely defined mathematical language, not ordinary human speech."
    )

    st.markdown(
        "- **Alphabet** — a finite, non-empty set of symbols — **Σ**\n"
        "- **String** — a finite, ordered sequence of symbols from Σ\n"
        "- **Length** — **|w|**\n"
        "- **Empty string** — **ε**, with **|ε| = 0**\n"
        "- **All finite strings over Σ** — **Σ\\***\n"
        "- **Language** — a set of strings over an alphabet — **L**\n"
        "- **Membership** — **w ∈ L**\n"
        "- **Non-membership** — **w ∉ L**\n"
        "- **Language containment** — **L ⊆ Σ\\***\n"
        "- **Concatenation** — **wv**"
    )

    entry = case_file.get_case(case.id)
    actual_description = m.describe_rule(case.hidden_rule)
    case_file.set_language_description(case.id, actual_description)

    st.divider()
    st.markdown(f"**The actual rule behind Case {case.case_number} was:**")
    st.info(actual_description)

    current = entry.get("current_hypothesis") if entry else None
    if current is not None:
        matches = current["rule"] == case.hidden_rule
        if matches:
            st.success(f"Your surviving hypothesis — \"{current['summary']}\" — matches exactly.")
        else:
            st.warning(
                f"Your surviving hypothesis was \"{current['summary']}\", which is different "
                f"from the actual rule. This is a normal outcome of investigation with finite "
                f"evidence, not a mistake to feel bad about."
            )
    else:
        st.caption("No hypothesis was recorded for this case.")

    if st.button("Mark investigation formalized", key=f"{instance_id}_done"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)

    if is_complete(instance_id):
        st.caption("✓ Investigation formalized.")


# --- Reference table --------------------------------------------------------


def _render_reference_table(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("### 📋 Formal Reference")
    st.caption("A reference, not the primary way this course teaches - everything below has already been taught.")
    rows = [
        ("Σ", "alphabet"),
        ("w", "a named string"),
        ("|w|", "length of w"),
        ("ε", "empty string"),
        ("Σ*", "all finite strings over Σ"),
        ("L", "language"),
        ("w ∈ L", "w belongs to L"),
        ("w ∉ L", "w does not belong to L"),
        ("L ⊆ Σ*", "L contains only strings from Σ*"),
        ("wv", "concatenation of w and v"),
    ]
    for symbol, meaning in rows:
        st.markdown(f"`{symbol}` — {meaning}")
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)


# --- Final membership check (spec S45) --------------------------------------


def _render_membership_check(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    rule = m.Rule(m.RULE_EVEN_COUNT, {"symbol": "1"})
    w = "110101"

    st.markdown("### 🎯 Final Membership Check")
    st.markdown("Σ = {0, 1}. L = binary strings containing an even number of 1s.")
    toc_tokens.render_token_strip(w)

    prediction = st.radio("Is w ∈ L or w ∉ L?", ["w ∈ L", "w ∉ L"], key=f"{instance_id}_pred", index=None)
    if st.button("Reveal reasoning", key=f"{instance_id}_reveal") and prediction is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        actual = "w ∈ L" if m.evaluate_rule(w, rule) else "w ∉ L"
        st.success("Correct." if prediction == actual else f"Actually {actual}.")
        st.caption(m.explain_membership(w, rule))
        st.code(actual, language=None)

    if is_complete(instance_id):
        st.caption("✓ Completed the final membership check.")


# --- Arc 2 bridge ------------------------------------------------------------


def _render_bridge(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    full = "10110"

    st.markdown("### 🌉 What Comes Next")
    st.markdown("We can now describe a language. We can ask whether a particular string belongs to it.")
    st.markdown("**But what if the string arrives one symbol at a time?**")

    step = st.slider("Symbols that have arrived so far:", 1, len(full), 1, key=f"{instance_id}_step")
    prefix = full[:step]
    toc_tokens.render_token_strip(prefix)
    st.caption(f"Arrived so far: {prefix}  ·  still to come: {full[step:] or '(nothing - this is the whole string)'}")

    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)

    st.markdown("**What would we need to remember while reading, symbol by symbol, to eventually answer membership?**")
    st.caption("Carry that question into the next investigation: Arc 2 — Remembering Just Enough.")

    if is_complete(instance_id):
        st.caption("✓ Ready for Arc 2.")
