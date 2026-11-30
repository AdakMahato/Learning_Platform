"""Shared "predict first" interaction pattern for numerical learning moments.

    Given
      v
    what are we solving? (+ optional hint ladder)
      v
    student enters their own answer(s)
      v
    Check
      v
    correct / incorrect (with a specific reason, not just "wrong")
      v
    formula -> substitution -> derivation -> result -> interpretation
      v
    (caller renders its own dynamic explorer/simulator after this returns True)

This is the same "commit before reveal" discipline `subnet_boundaries.py`
and `handwork_practice.py` already use for subnetting/VLSM - extracted here
so tcp_sequence_ack.py, tcp_congestion_control.py, network_performance.py,
qos_fundamentals.py, qos_shaping_policing.py, hamming_code.py and
key_exchange_explorer.py can all reuse one implementation instead of
duplicating the submit/check/derivation UI seven times.

Like subnet_calculator.py, this module is a helper other components import -
not a component itself, so it has no render(config)/is_complete() pair and
is never registered in visualization_registry.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel

# Common unit/scale mistakes worth naming explicitly rather than leaving the
# student to guess why a "close but wrong" answer missed. Each is
# (factor, explanation) - checked in order, first reasonably-close match wins.
_UNIT_RATIO_HINTS: list[tuple[float, str]] = [
    (1000.0, "off by a factor of 1000 - a common slip between seconds and milliseconds, or bits and kilobits"),
    (0.001, "off by a factor of 1000 - a common slip between seconds and milliseconds, or bits and kilobits"),
    (1_000_000.0, "off by a factor of 1,000,000 - a common slip between bits and megabits"),
    (0.000001, "off by a factor of 1,000,000 - a common slip between bits and megabits"),
    (8.0, "off by a factor of 8 - a common slip between bytes and bits"),
    (0.125, "off by a factor of 8 - a common slip between bytes and bits"),
    (60.0, "off by a factor of 60 - a common slip between seconds and minutes"),
    (1 / 60, "off by a factor of 60 - a common slip between seconds and minutes"),
]


def _diagnose_numeric_miss(given: float, correct: float) -> str | None:
    """Return a specific reason for a wrong numeric answer when it looks like
    a recognizable unit/scale slip, else None (falls back to the derivation
    alone making the mistake visible)."""
    if correct == 0:
        return None
    ratio = given / correct
    for factor, message in _UNIT_RATIO_HINTS:
        if factor != 0 and abs(ratio - factor) / factor < 0.03:
            return message
    return None


def render_predict_first(
    *,
    key: str,
    given: list[tuple[str, str]],
    ask: str,
    fields: list[dict[str, Any]],
    hints: list[str] | None = None,
    formula: str = "",
    derivation: list[str] | None = None,
    result_line: str = "",
    interpretation: str = "",
    why: str | None = None,
) -> bool:
    """Render one gated predict-first numeric practice block.

    `fields` items: {"label": str, "field_key": str, "correct": float|str,
    "kind": "numeric"|"text" (default "numeric"), "unit": str = "",
    "tolerance": float = 0.01}

    Returns True once the student has submitted an answer (checked, with the
    full derivation now visible) - callers use this to decide whether to
    reveal their existing dynamic slider/simulator below this block.
    """
    st.markdown("**Given:**")
    for label, value in given:
        st.markdown(f"- {label}: `{value}`")

    guidance_panel.render_instruction(ask, why=why)
    if hints:
        guidance_panel.render_progressive_hints(hints)

    field_keys = []
    for field in fields:
        field_key = f"{key}__{field['field_key']}"
        field_keys.append(field_key)
        unit_suffix = f" ({field['unit']})" if field.get("unit") else ""
        st.text_input(f"✏️ {field['label']}{unit_suffix}", key=field_key)

    submitted_flag = f"{key}__submitted"
    blank_flag = f"{key}__blank_fields"
    if st.button("Check", key=f"{key}__check"):
        blank_fields = [f["label"] for f, fk in zip(fields, field_keys) if not st.session_state.get(fk, "").strip()]
        if blank_fields:
            st.session_state[blank_flag] = blank_fields
            st.session_state[submitted_flag] = False
        else:
            st.session_state[blank_flag] = None
            st.session_state[submitted_flag] = True

    blank_fields = st.session_state.get(blank_flag)
    if blank_fields and not st.session_state.get(submitted_flag):
        st.info(f"Enter an answer for: {', '.join(blank_fields)} - that's the point of predicting before checking.")

    if not st.session_state.get(submitted_flag):
        return False

    all_correct = True
    for field, field_key in zip(fields, field_keys):
        given_raw = st.session_state.get(field_key, "").strip()
        correct = field["correct"]
        kind = field.get("kind", "numeric")
        label = field["label"]

        if kind == "text":
            normalize = lambda s: "".join(str(s).split()).lower()
            is_correct = normalize(given_raw) == normalize(correct)
            if is_correct:
                st.success(f"**{label}**: ✅ {given_raw}")
            else:
                all_correct = False
                st.error(f"**{label}**: ❌ your answer was `{given_raw or '(blank)'}` - correct answer is `{correct}`")
            continue

        tolerance = field.get("tolerance", 0.01)
        try:
            given_val = float(given_raw)
        except ValueError:
            all_correct = False
            st.error(f"**{label}**: ❌ `{given_raw or '(blank)'}` isn't a number - correct answer is `{correct}`")
            continue

        if abs(given_val - float(correct)) <= tolerance:
            st.success(f"**{label}**: ✅ {given_raw}")
        else:
            all_correct = False
            reason = _diagnose_numeric_miss(given_val, float(correct))
            if reason:
                st.error(f"**{label}**: ❌ your answer was `{given_raw}`, correct answer is `{correct}` - this looks {reason}.")
            else:
                st.error(f"**{label}**: ❌ your answer was `{given_raw}`, correct answer is `{correct}`. Let's see why:")

    with st.expander("📐 Formula, substitution, and full derivation", expanded=not all_correct):
        if formula:
            st.code(formula, language=None)
        if derivation:
            st.code("\n".join(derivation), language=None)
        if result_line:
            st.markdown(f"**Result:** {result_line}")
        if interpretation:
            guidance_panel.render_explanation(interpretation)

    return True
