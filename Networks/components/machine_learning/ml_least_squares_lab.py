"""ML-074 "The Least-Squares Idea": two candidate lines, given only as
their residuals on the same three points. The learner squares each
residual, sums them, and compares - discovering the least-squares
criterion by using it, rather than being told it.

    Line A residuals = 1, -2, 3   → sum of squares = 14
    Line B residuals = 2, -1, 1   → sum of squares = 6   (better fit)
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel

_LINE_A = [1, -2, 3]
_LINE_B = [2, -1, 1]
_SQ_A = [r * r for r in _LINE_A]  # [1, 4, 9]
_SQ_B = [r * r for r in _LINE_B]  # [4, 1, 1]
_SUM_A = sum(_SQ_A)  # 14
_SUM_B = sum(_SQ_B)  # 6

_HINTS = [
    "Square each residual first - this removes the sign, just like it did for variance back in Arc 2.",
    "Add up the three squared residuals for each line separately.",
    "The line with the SMALLER sum of squared residuals fits the data more tightly.",
]


def _state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("ml_least_squares_lab_instances", {})
    return all_instances.setdefault(instance_id, {})


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("ml_least_squares_lab_instances", {}).get(instance_id, {})
    return bool(state.get("checked")) and state.get("all_correct", False)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    state = _state(instance_id)

    st.markdown("#### 📏 Two Candidate Lines, Same Three Points")
    col1, col2 = st.columns(2)
    with col1:
        st.markdown(f"**Line A residuals:** `{_LINE_A}`")
        sq_a_inputs = [st.number_input(f"({r})²", value=0, step=1, key=f"{instance_id}_sqa_{i}") for i, r in enumerate(_LINE_A)]
        sum_a_input = st.number_input("Sum of squared residuals, Line A", value=0, step=1, key=f"{instance_id}_suma")
    with col2:
        st.markdown(f"**Line B residuals:** `{_LINE_B}`")
        sq_b_inputs = [st.number_input(f"({r})²", value=0, step=1, key=f"{instance_id}_sqb_{i}") for i, r in enumerate(_LINE_B)]
        sum_b_input = st.number_input("Sum of squared residuals, Line B", value=0, step=1, key=f"{instance_id}_sumb")

    winner = st.radio("Which line fits better under this criterion?", ["Line A", "Line B", "They fit equally well"], key=f"{instance_id}_winner")

    if st.button("✅ Check everything", key=f"{instance_id}_check"):
        sq_a_ok = list(sq_a_inputs) == _SQ_A
        sq_b_ok = list(sq_b_inputs) == _SQ_B
        sum_a_ok = sum_a_input == _SUM_A
        sum_b_ok = sum_b_input == _SUM_B
        winner_ok = winner == "Line B"
        state["checked"] = True
        state["all_correct"] = sq_a_ok and sq_b_ok and sum_a_ok and sum_b_ok and winner_ok
        state["detail"] = {"sq_a": sq_a_ok, "sq_b": sq_b_ok, "sum_a": sum_a_ok, "sum_b": sum_b_ok, "winner": winner_ok}
        st.rerun()

    if state.get("checked"):
        d = state["detail"]
        st.markdown(("✅" if d["sq_a"] else "❌") + f" Line A squared: {_SQ_A}")
        st.markdown(("✅" if d["sq_b"] else "❌") + f" Line B squared: {_SQ_B}")
        st.markdown(("✅" if d["sum_a"] else "❌") + f" Line A sum = {_SUM_A}")
        st.markdown(("✅" if d["sum_b"] else "❌") + f" Line B sum = {_SUM_B}")
        st.markdown(("✅" if d["winner"] else "❌") + " Line B fits better - smaller sum of squared residuals")
        if state["all_correct"]:
            st.success("Exactly - this comparison IS least squares: choosing whichever line minimizes the total squared residual error.")
        else:
            guidance_panel.render_progressive_hints(_HINTS)
