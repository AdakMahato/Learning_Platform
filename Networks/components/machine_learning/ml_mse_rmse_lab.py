"""ML-076 / ML-077 "Mean Squared Error" / "RMSE: Back to the Original
Units": one guided MSE walkthrough, a guided RMSE continuation using
that same MSE result, and an independent practice round covering both.

    MSE  = (1/n) * sum((y - ŷ)²)
    RMSE = sqrt(MSE)

Sections via config["section"]:
    "mse_guided"   - actual=[10,20,30], predicted=[12,18,27] -> MSE ≈ 5.67
    "rmse_guided"  - continues from MSE ≈ 5.67 -> RMSE ≈ 2.38
    "practice"     - a new triple; learner computes both MSE and RMSE
"""

from __future__ import annotations

import math
from typing import Any

import streamlit as st

from components import guidance_panel

_G_ACTUAL = [10, 20, 30]
_G_PRED = [12, 18, 27]
_G_RESID = [a - p for a, p in zip(_G_ACTUAL, _G_PRED)]  # [-2, 2, 3]
_G_SQ = [r * r for r in _G_RESID]  # [4, 4, 9]
_G_SUM = sum(_G_SQ)  # 17
_G_MSE = _G_SUM / len(_G_ACTUAL)  # 5.6667
_G_RMSE = math.sqrt(_G_MSE)  # 2.3805

_P_ACTUAL = [5, 8, 12]
_P_PRED = [6, 7, 15]
_P_RESID = [a - p for a, p in zip(_P_ACTUAL, _P_PRED)]  # [-1, 1, -3]
_P_SQ = [r * r for r in _P_RESID]  # [1, 1, 9]
_P_SUM = sum(_P_SQ)  # 11
_P_MSE = _P_SUM / len(_P_ACTUAL)  # 3.6667
_P_RMSE = math.sqrt(_P_MSE)  # 1.9149

_HINTS_MSE = [
    "First find each residual: actual − predicted.",
    "Square each residual, then add them up.",
    "MSE = (sum of squared residuals) ÷ (number of observations).",
]
_HINTS_RMSE = ["RMSE is just the square root of MSE - nothing more."]


def _state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("ml_mse_rmse_lab_instances", {})
    return all_instances.setdefault(instance_id, {})


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("ml_mse_rmse_lab_instances", {}).get(instance_id, {})
    section = state.get("_last_section")
    if section == "mse_guided":
        return bool(state.get("mse_checked")) and state.get("mse_correct", False)
    if section == "rmse_guided":
        return bool(state.get("rmse_checked")) and state.get("rmse_correct", False)
    if section == "practice":
        return bool(state.get("p_checked")) and state.get("p_correct", False)
    return False


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "mse_guided")
    state = _state(instance_id)
    state["_last_section"] = section
    if section == "mse_guided":
        _render_mse_guided(instance_id, state)
    elif section == "rmse_guided":
        _render_rmse_guided(instance_id, state)
    elif section == "practice":
        _render_practice(instance_id, state)
    else:
        st.error(f"Unknown ml_mse_rmse_lab section: '{section}'")


def _render_mse_guided(instance_id: str, state: dict[str, Any]) -> None:
    st.markdown("#### 📐 Worked Example: MSE")
    st.markdown(f"Actual: `{_G_ACTUAL}`  ·  Predicted: `{_G_PRED}`")
    st.markdown("`MSE = (1/n) Σ(y − ŷ)²`")

    cols = st.columns(3)
    resid_inputs, sq_inputs = [], []
    for i in range(3):
        with cols[i]:
            st.markdown(f"y={_G_ACTUAL[i]}, ŷ={_G_PRED[i]}")
            resid_inputs.append(st.number_input("residual = y − ŷ", value=0, step=1, key=f"{instance_id}_r_{i}"))
            sq_inputs.append(st.number_input("residual²", min_value=0, value=0, step=1, key=f"{instance_id}_sq_{i}"))

    mse_input = st.number_input("MSE = (sum of squares) ÷ n", value=0.0, step=0.01, key=f"{instance_id}_mse")

    if st.button("✅ Check", key=f"{instance_id}_check_mse"):
        resid_ok = list(resid_inputs) == _G_RESID
        sq_ok = list(sq_inputs) == _G_SQ
        mse_ok = abs(mse_input - _G_MSE) < 0.01
        state["mse_checked"] = True
        state["mse_correct"] = resid_ok and sq_ok and mse_ok
        state["mse_detail"] = {"resid": resid_ok, "sq": sq_ok, "mse": mse_ok}
        st.rerun()

    if state.get("mse_checked"):
        d = state["mse_detail"]
        st.markdown(("✅" if d["resid"] else "❌") + f" Residuals = {_G_RESID}")
        st.markdown(("✅" if d["sq"] else "❌") + f" Squared = {_G_SQ}  (sum = {_G_SUM})")
        st.markdown(("✅" if d["mse"] else "❌") + f" MSE = {_G_SUM} ÷ 3 = **{_G_MSE:.3f}**")
        if state["mse_correct"]:
            st.warning("Careful: this is **5.67 squared units**, not \"the model is off by 5.67.\" We'll fix the units next.")
        else:
            guidance_panel.render_progressive_hints(_HINTS_MSE)


def _render_rmse_guided(instance_id: str, state: dict[str, Any]) -> None:
    st.markdown("#### 📐 From MSE to RMSE")
    st.markdown(f"From the last activity: **MSE ≈ {_G_MSE:.3f}**")
    st.markdown("`RMSE = √MSE`")

    rmse_input = st.number_input("RMSE", value=0.0, step=0.01, key=f"{instance_id}_rmse")
    if st.button("✅ Check", key=f"{instance_id}_check_rmse"):
        state["rmse_checked"] = True
        state["rmse_correct"] = abs(rmse_input - _G_RMSE) < 0.01
        st.rerun()

    if state.get("rmse_checked"):
        if state["rmse_correct"]:
            st.success(f"RMSE = √{_G_MSE:.3f} ≈ **{_G_RMSE:.2f}** — back in the original target units.")
            st.caption("This does NOT mean every prediction is off by exactly 2.38 - it's a single summary number, not a per-prediction guarantee.")
        else:
            st.error(f"Not quite - RMSE = √{_G_MSE:.3f} ≈ {_G_RMSE:.2f}")
            guidance_panel.render_progressive_hints(_HINTS_RMSE)


def _render_practice(instance_id: str, state: dict[str, Any]) -> None:
    st.markdown("#### 🧩 Independent Practice: MSE and RMSE Together")
    st.markdown(f"Actual: `{_P_ACTUAL}`  ·  Predicted: `{_P_PRED}`")

    mse_input = st.number_input("MSE", value=0.0, step=0.01, key=f"{instance_id}_p_mse")
    rmse_input = st.number_input("RMSE", value=0.0, step=0.01, key=f"{instance_id}_p_rmse")

    if st.button("✅ Check", key=f"{instance_id}_p_check"):
        mse_ok = abs(mse_input - _P_MSE) < 0.01
        rmse_ok = abs(rmse_input - _P_RMSE) < 0.01
        state["p_checked"] = True
        state["p_correct"] = mse_ok and rmse_ok
        state["p_detail"] = {"mse": mse_ok, "rmse": rmse_ok}
        st.rerun()

    if state.get("p_checked"):
        d = state["p_detail"]
        st.markdown(("✅" if d["mse"] else "❌") + f" MSE = {_P_SUM} ÷ 3 = **{_P_MSE:.3f}**")
        st.markdown(("✅" if d["rmse"] else "❌") + f" RMSE = √{_P_MSE:.3f} ≈ **{_P_RMSE:.2f}**")
        if state["p_correct"]:
            st.success("Correct on both - you computed a full MSE/RMSE pair independently.")
        else:
            guidance_panel.render_progressive_hints(_HINTS_MSE + _HINTS_RMSE)
