"""ML-014 "The Generalization Test": the guided, hand-calculable
residual → absolute error → MAE walkthrough.

Two sections, selected via config["section"]:

    "residuals"        - row 1 is worked for the learner explicitly;
                          rows 2-4 are entered by the learner and
                          checked, one arithmetic operation at a time.
    "errors_and_mae"    - absolute error per row (|residual|), then the
                          sum → count → divide chain that produces MAE,
                          entered and checked the same way.

Every intermediate number the learner is asked to produce is checked
exactly (integers/exact fractions only - no rounding ambiguity), and
the correct value is always revealed after checking, whether right or
wrong, so a stuck learner is never blocked without a way forward.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel

_ACTUAL = [30, 42, 35, 50]
_PREDICTED = [29, 44, 34, 53]
_RESIDUALS = [a - p for a, p in zip(_ACTUAL, _PREDICTED)]  # [1, -2, 1, -3]
_ABS_ERRORS = [abs(r) for r in _RESIDUALS]  # [1, 2, 1, 3]
_MAE = sum(_ABS_ERRORS) / len(_ABS_ERRORS)  # 1.75

_RESIDUAL_HINTS = [
    "residual = actual − predicted. What are the actual and predicted values for this row?",
    "Subtract the predicted value FROM the actual value - watch whether the result should be positive or negative.",
    f"For row 1: actual = {_ACTUAL[0]}, predicted = {_PREDICTED[0]}, so residual = {_ACTUAL[0]} − {_PREDICTED[0]} = {_RESIDUALS[0]}. Apply the same subtraction to the other rows.",
]
_MAE_HINTS = [
    "MAE = (sum of absolute errors) ÷ (number of observations). Add up the 4 absolute errors first.",
    f"The 4 absolute errors are {_ABS_ERRORS} - what do they add up to?",
    f"Sum = {sum(_ABS_ERRORS)}. There are {len(_ABS_ERRORS)} observations. {sum(_ABS_ERRORS)} ÷ {len(_ABS_ERRORS)} = {_MAE}.",
]


def _state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("ml_error_calculator_instances", {})
    return all_instances.setdefault(instance_id, {"residuals_checked": False, "residuals_correct": {}, "errors_checked": False, "errors_correct": {}, "mae_checked": False, "mae_correct": False})


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("ml_error_calculator_instances", {}).get(instance_id, {})
    section = state.get("_last_section")
    if section == "residuals":
        return bool(state.get("residuals_checked")) and all(state.get("residuals_correct", {}).values())
    if section == "errors_and_mae":
        return bool(state.get("mae_checked")) and state.get("mae_correct", False) and all(state.get("errors_correct", {}).values())
    return False


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "residuals")
    state = _state(instance_id)
    state["_last_section"] = section
    if section == "residuals":
        _render_residuals(instance_id, state)
    elif section == "errors_and_mae":
        _render_errors_and_mae(instance_id, state)
    else:
        st.error(f"Unknown ml_error_calculator section: '{section}'")


def _render_residuals(instance_id: str, state: dict[str, Any]) -> None:
    st.markdown("#### 📦 Step 1 & 2: Actual, Predicted, and Residual")
    st.markdown(
        "**Actual value** = what really happened. **Predicted value** = what the model estimated. "
        "The **residual** tells us how far off the model was, and in which direction:"
    )
    st.markdown("`residual = actual − predicted`")

    st.markdown("**Worked example — Row 1:**")
    st.code(f"residual = actual − predicted\n        = {_ACTUAL[0]} − {_PREDICTED[0]}\n        = {_RESIDUALS[0]}", language=None)

    st.markdown("**Now you try rows 2–4:**")
    inputs: dict[int, float] = {}
    for i in range(1, 4):
        col1, col2, col3 = st.columns([1, 1, 1])
        col1.markdown(f"Actual = **{_ACTUAL[i]}**")
        col2.markdown(f"Predicted = **{_PREDICTED[i]}**")
        with col3:
            inputs[i] = st.number_input(f"Residual, row {i + 1}", value=0, step=1, key=f"{instance_id}_res_{i}")

    if st.button("✅ Check my residuals", key=f"{instance_id}_check_res"):
        state["residuals_checked"] = True
        state["residuals_correct"] = {i: (inputs[i] == _RESIDUALS[i]) for i in inputs}
        st.rerun()

    if state["residuals_checked"]:
        for i in range(1, 4):
            ok = state["residuals_correct"].get(i, False)
            icon = "✅" if ok else "❌"
            st.markdown(f"{icon} Row {i + 1}: correct residual = **{_RESIDUALS[i]}**" + ("" if ok else f" (you entered {inputs[i]:.0f})"))
        if all(state["residuals_correct"].values()):
            st.success("All four residuals correct.")
        else:
            guidance_panel.render_progressive_hints(_RESIDUAL_HINTS)


def _render_errors_and_mae(instance_id: str, state: dict[str, Any]) -> None:
    st.markdown("#### 📏 Step 3: Absolute Error")
    st.markdown(
        "A residual of `-2` and a residual of `+2` are **equally wrong** - both are 2 units off, just in "
        "different directions. The **absolute error** removes the direction and keeps only the size:"
    )
    st.markdown("`absolute error = |residual|`")
    st.code(f"|-2| = 2", language=None)

    st.markdown("**Residuals from Step 2 (all four rows):**")
    st.markdown(" · ".join(f"row {i+1}: `{r}`" for i, r in enumerate(_RESIDUALS)))

    st.markdown("**Enter the absolute error for each row:**")
    inputs: dict[int, float] = {}
    cols = st.columns(4)
    for i in range(4):
        with cols[i]:
            inputs[i] = st.number_input(f"|residual| row {i+1}", min_value=0, value=0, step=1, key=f"{instance_id}_abs_{i}")

    if st.button("✅ Check absolute errors", key=f"{instance_id}_check_abs"):
        state["errors_checked"] = True
        state["errors_correct"] = {i: (inputs[i] == _ABS_ERRORS[i]) for i in inputs}
        st.rerun()

    if state["errors_checked"]:
        for i in range(4):
            ok = state["errors_correct"].get(i, False)
            st.markdown(("✅" if ok else "❌") + f" Row {i+1}: correct absolute error = **{_ABS_ERRORS[i]}**")

    if not (state["errors_checked"] and all(state["errors_correct"].values())):
        return

    st.divider()
    st.markdown("#### 🧮 Step 4: Mean Absolute Error (MAE)")
    st.markdown("`MAE = (sum of absolute errors) ÷ (number of observations)`")
    st.caption("sum of absolute errors → add them all up. number of observations → how many rows.")

    col1, col2 = st.columns(2)
    with col1:
        mae_sum = st.number_input("Sum of the 4 absolute errors", min_value=0, value=0, step=1, key=f"{instance_id}_mae_sum")
    with col2:
        mae_value = st.number_input("MAE (sum ÷ 4)", min_value=0.0, value=0.0, step=0.05, key=f"{instance_id}_mae_val")

    if st.button("✅ Check MAE", key=f"{instance_id}_check_mae"):
        state["mae_checked"] = True
        state["mae_correct"] = (mae_sum == sum(_ABS_ERRORS)) and abs(mae_value - _MAE) < 0.01
        st.rerun()

    if state["mae_checked"]:
        if state["mae_correct"]:
            st.success(f"✅ Correct — sum = {sum(_ABS_ERRORS)}, MAE = {sum(_ABS_ERRORS)} ÷ {len(_ABS_ERRORS)} = {_MAE}")
            guidance_panel.render_explanation(
                f"On average, the model's predictions were off by about {_MAE} units - that's the "
                f"plain-language meaning of MAE. A smaller MAE means predictions that, on average, "
                f"land closer to what actually happened."
            )
        else:
            st.error(f"Not quite — correct sum = {sum(_ABS_ERRORS)}, correct MAE = {_MAE}")
            guidance_panel.render_progressive_hints(_MAE_HINTS)
