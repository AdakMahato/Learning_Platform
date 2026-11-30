"""ML-085 "Meet R²": a fully hand-calculable worked example.

    actual    = [3, 5, 7], mean = 5
    predicted = [4, 5, 6]

    SS_tot = sum((y - mean)²)     = 4 + 0 + 4 = 8
    SS_res = sum((y - ŷ)²)        = 1 + 0 + 1 = 2
    R²     = 1 - SS_res / SS_tot  = 1 - 2/8  = 0.75
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel

_ACTUAL = [3, 5, 7]
_PRED = [4, 5, 6]
_MEAN = sum(_ACTUAL) / len(_ACTUAL)  # 5.0
_DEV_FROM_MEAN = [a - _MEAN for a in _ACTUAL]  # [-2, 0, 2]
_SQ_TOT = [d * d for d in _DEV_FROM_MEAN]  # [4, 0, 4]
_SS_TOT = sum(_SQ_TOT)  # 8
_RESID = [a - p for a, p in zip(_ACTUAL, _PRED)]  # [-1, 0, 1]
_SQ_RES = [r * r for r in _RESID]  # [1, 0, 1]
_SS_RES = sum(_SQ_RES)  # 2
_R2 = 1 - _SS_RES / _SS_TOT  # 0.75

_HINTS = [
    "SS_tot compares each actual value to the overall MEAN - this is the baseline 'predict the average' variation.",
    "SS_res compares each actual value to the MODEL's prediction - this is what your model still leaves unexplained.",
    "R² = 1 - (SS_res / SS_tot). If the model's errors are much smaller than the baseline's, R² is close to 1.",
]


def _state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("ml_r2_lab_instances", {})
    return all_instances.setdefault(instance_id, {})


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("ml_r2_lab_instances", {}).get(instance_id, {})
    return bool(state.get("checked")) and state.get("all_correct", False)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    state = _state(instance_id)

    st.markdown("#### 📐 A Tiny Dataset")
    st.markdown(f"Actual: `{_ACTUAL}`  ·  Model's predicted: `{_PRED}`  ·  Mean of actual: **{_MEAN:.0f}**")

    st.markdown("**Step 1 — SS_tot: how spread out is the actual data around its own mean?**")
    cols = st.columns(3)
    dev_inputs, sq_tot_inputs = [], []
    for i, a in enumerate(_ACTUAL):
        with cols[i]:
            st.markdown(f"y={a}")
            dev_inputs.append(st.number_input("y − mean", value=0, step=1, key=f"{instance_id}_dev_{i}"))
            sq_tot_inputs.append(st.number_input("(y − mean)²", min_value=0, value=0, step=1, key=f"{instance_id}_sqtot_{i}"))
    ss_tot_input = st.number_input("SS_tot (sum of the above)", value=0, step=1, key=f"{instance_id}_sstot")

    st.markdown("**Step 2 — SS_res: how far off is the model's own prediction?**")
    cols2 = st.columns(3)
    resid_inputs, sq_res_inputs = [], []
    for i, (a, p) in enumerate(zip(_ACTUAL, _PRED)):
        with cols2[i]:
            st.markdown(f"y={a}, ŷ={p}")
            resid_inputs.append(st.number_input("y − ŷ", value=0, step=1, key=f"{instance_id}_res_{i}"))
            sq_res_inputs.append(st.number_input("(y − ŷ)²", min_value=0, value=0, step=1, key=f"{instance_id}_sqres_{i}"))
    ss_res_input = st.number_input("SS_res (sum of the above)", value=0, step=1, key=f"{instance_id}_ssres")

    st.markdown("**Step 3 — R²**")
    st.markdown("`R² = 1 − (SS_res / SS_tot)`")
    r2_input = st.number_input("R²", value=0.0, step=0.01, key=f"{instance_id}_r2")

    if st.button("✅ Check everything", key=f"{instance_id}_check"):
        dev_ok = dev_inputs == _DEV_FROM_MEAN
        sqtot_ok = sq_tot_inputs == _SQ_TOT
        sstot_ok = ss_tot_input == _SS_TOT
        res_ok = resid_inputs == _RESID
        sqres_ok = sq_res_inputs == _SQ_RES
        ssres_ok = ss_res_input == _SS_RES
        r2_ok = abs(r2_input - _R2) < 0.01
        state["checked"] = True
        state["all_correct"] = all([dev_ok, sqtot_ok, sstot_ok, res_ok, sqres_ok, ssres_ok, r2_ok])
        state["detail"] = {"dev": dev_ok, "sqtot": sqtot_ok, "sstot": sstot_ok, "res": res_ok, "sqres": sqres_ok, "ssres": ssres_ok, "r2": r2_ok}
        st.rerun()

    if state.get("checked"):
        d = state["detail"]
        st.markdown(("✅" if d["dev"] and d["sqtot"] and d["sstot"] else "❌") + f" SS_tot = {_SQ_TOT} → **{_SS_TOT}**")
        st.markdown(("✅" if d["res"] and d["sqres"] and d["ssres"] else "❌") + f" SS_res = {_SQ_RES} → **{_SS_RES}**")
        st.markdown(("✅" if d["r2"] else "❌") + f" R² = 1 − ({_SS_RES}/{_SS_TOT}) = **{_R2}**")
        if state["all_correct"]:
            st.success(f"R² = {_R2} — the model explains 75% of the variation the mean-only baseline couldn't. This is a RELATIVE measure against that baseline, not a percentage of predictions that are 'correct.'")
        else:
            guidance_panel.render_progressive_hints(_HINTS)
