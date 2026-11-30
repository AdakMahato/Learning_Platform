"""ML-047 "Center, Then Measure": the fully guided, hand-calculable
z-score standardization walkthrough, plus independent practice on two
more values.

    z = (x - μ) / σ

Two sections via config["section"]:
    "guided"    - x = 8, μ = 5, σ = 2, worked step by step.
    "practice"  - one or more (x, μ, σ) triples, computed independently.
                  Defaults to the original two-item set if config["items"]
                  is not supplied, so ML-047 (which predates this option)
                  renders identically either way.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel

_GUIDED_X, _GUIDED_MU, _GUIDED_SIGMA = 8, 5, 2
_GUIDED_Z = (_GUIDED_X - _GUIDED_MU) / _GUIDED_SIGMA  # 1.5

_DEFAULT_PRACTICE = [
    {"x": 3, "mu": 5, "sigma": 2},   # z = -1.0
    {"x": 9, "mu": 5, "sigma": 2},   # z = 2.0
]
for _p in _DEFAULT_PRACTICE:
    _p["z"] = (_p["x"] - _p["mu"]) / _p["sigma"]

_HINTS = [
    "First find the deviation: x − μ. This tells you how far the value is from the mean, and in which direction.",
    "Then divide by σ (the standard deviation) - this rescales the deviation into 'how many standard deviations' units.",
    "z = (x − μ) / σ. A positive z means above the mean; negative means below.",
]


def _state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("ml_standardization_lab_instances", {})
    return all_instances.setdefault(instance_id, {})


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("ml_standardization_lab_instances", {}).get(instance_id, {})
    section = state.get("_last_section")
    if section == "guided":
        return bool(state.get("checked")) and state.get("correct", False)
    if section == "practice":
        return bool(state.get("p_checked")) and state.get("p_all_correct", False)
    return False


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "guided")
    state = _state(instance_id)
    state["_last_section"] = section
    if section == "guided":
        _render_guided(instance_id, state)
    elif section == "practice":
        items = config.get("items") or _DEFAULT_PRACTICE
        _render_practice(instance_id, state, items)
    else:
        st.error(f"Unknown ml_standardization_lab section: '{section}'")


def _render_guided(instance_id: str, state: dict[str, Any]) -> None:
    st.markdown("#### 📐 Worked Example")
    st.markdown(f"x = **{_GUIDED_X}**, mean (μ) = **{_GUIDED_MU}**, standard deviation (σ) = **{_GUIDED_SIGMA}**.")
    st.markdown("`z = (x − μ) / σ`")

    st.markdown("**Step 1 — deviation from the mean**")
    dev_input = st.number_input(f"x − μ = {_GUIDED_X} − {_GUIDED_MU} =", value=0, step=1, key=f"{instance_id}_dev")

    st.markdown("**Step 2 — z-score**")
    z_input = st.number_input("z = deviation ÷ σ =", value=0.0, step=0.1, key=f"{instance_id}_z")

    if st.button("✅ Check my work", key=f"{instance_id}_check"):
        dev_ok = dev_input == (_GUIDED_X - _GUIDED_MU)
        z_ok = abs(z_input - _GUIDED_Z) < 0.01
        state["checked"] = True
        state["correct"] = dev_ok and z_ok
        state["detail"] = {"dev": dev_ok, "z": z_ok}
        st.rerun()

    if state.get("checked"):
        detail = state["detail"]
        st.markdown(("✅" if detail["dev"] else "❌") + f" Deviation = {_GUIDED_X} − {_GUIDED_MU} = **{_GUIDED_X - _GUIDED_MU}**")
        st.markdown(("✅" if detail["z"] else "❌") + f" z = {_GUIDED_X - _GUIDED_MU} ÷ {_GUIDED_SIGMA} = **{_GUIDED_Z}**")
        if state["correct"]:
            st.success(f"z = {_GUIDED_Z} means: this observation is **{_GUIDED_Z} standard deviations above the mean**.")
        else:
            guidance_panel.render_progressive_hints(_HINTS)


def _render_practice(instance_id: str, state: dict[str, Any], items: list[dict[str, float]]) -> None:
    items = [dict(p, z=p.get("z", (p["x"] - p["mu"]) / p["sigma"])) for p in items]

    st.markdown("#### 🧩 Independent Practice")
    st.markdown("Compute z for each of these:")

    inputs: dict[int, float] = {}
    cols = st.columns(len(items))
    for i, p in enumerate(items):
        with cols[i]:
            st.markdown(f"**x={p['x']}, μ={p['mu']}, σ={p['sigma']}**")
            inputs[i] = st.number_input("z", value=0.0, step=0.1, key=f"{instance_id}_p_{i}")

    if st.button("✅ Check everything", key=f"{instance_id}_p_check"):
        correctness = {i: abs(inputs[i] - items[i]["z"]) < 0.01 for i in range(len(items))}
        state["p_checked"] = True
        state["p_correct"] = correctness
        state["p_all_correct"] = all(correctness.values())
        st.rerun()

    if state.get("p_checked"):
        for i, p in enumerate(items):
            ok = state["p_correct"].get(i, False)
            sign = "above" if p["z"] >= 0 else "below"
            st.markdown(("✅" if ok else "❌") + f" x={p['x']}: z = ({p['x']} − {p['mu']}) ÷ {p['sigma']} = **{p['z']}** ({abs(p['z'])} SD {sign} the mean)")
        if state["p_all_correct"]:
            st.success("All correct - you standardized every value independently.")
        else:
            guidance_panel.render_progressive_hints(_HINTS)
