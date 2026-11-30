"""ML-046 "Put Every Feature on the Same Starting Line": the fully
guided, hand-calculable min-max normalization walkthrough, plus
independent practice on three more values from the same dataset.

    x' = (x - min) / (max - min)

Two sections via config["section"]:
    "guided"    - x = 20, min = 10, max = 30, worked step by step.
    "practice"  - three more values from the same 10-30 dataset, the
                  learner computes each x' independently.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel

_MIN = 10
_MAX = 30
_GUIDED_X = 20
_GUIDED_RESULT = (_GUIDED_X - _MIN) / (_MAX - _MIN)  # 0.5

_PRACTICE_VALUES = [15, 25, 30]
_PRACTICE_RESULTS = [round((v - _MIN) / (_MAX - _MIN), 4) for v in _PRACTICE_VALUES]  # [0.25, 0.75, 1.0]

_HINTS = [
    "First find the numerator: x − min.",
    "Then find the denominator: max − min. This is the full width of the range.",
    "x' = numerator ÷ denominator. The result always lands between 0 and 1 for values inside [min, max].",
]


def _state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("ml_normalization_lab_instances", {})
    return all_instances.setdefault(instance_id, {})


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("ml_normalization_lab_instances", {}).get(instance_id, {})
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
        _render_practice(instance_id, state)
    else:
        st.error(f"Unknown ml_normalization_lab section: '{section}'")


def _render_guided(instance_id: str, state: dict[str, Any]) -> None:
    st.markdown("#### 📐 Worked Example")
    st.markdown(f"Dataset range: temperatures from **{_MIN}** to **{_MAX}**. Normalize **x = {_GUIDED_X}**.")
    st.markdown("`x' = (x − min) / (max − min)`")

    st.markdown("**Step 1 — numerator**")
    num_input = st.number_input(f"x − min = {_GUIDED_X} − {_MIN} =", value=0, step=1, key=f"{instance_id}_num")

    st.markdown("**Step 2 — denominator**")
    den_input = st.number_input(f"max − min = {_MAX} − {_MIN} =", value=0, step=1, key=f"{instance_id}_den")

    st.markdown("**Step 3 — x'**")
    x_input = st.number_input("x' = numerator ÷ denominator =", value=0.0, step=0.05, key=f"{instance_id}_result")

    if st.button("✅ Check my work", key=f"{instance_id}_check"):
        num_ok = num_input == (_GUIDED_X - _MIN)
        den_ok = den_input == (_MAX - _MIN)
        result_ok = abs(x_input - _GUIDED_RESULT) < 0.01
        state["checked"] = True
        state["correct"] = num_ok and den_ok and result_ok
        state["detail"] = {"num": num_ok, "den": den_ok, "result": result_ok}
        st.rerun()

    if state.get("checked"):
        detail = state["detail"]
        st.markdown(("✅" if detail["num"] else "❌") + f" Numerator = {_GUIDED_X} − {_MIN} = **{_GUIDED_X - _MIN}**")
        st.markdown(("✅" if detail["den"] else "❌") + f" Denominator = {_MAX} − {_MIN} = **{_MAX - _MIN}**")
        st.markdown(("✅" if detail["result"] else "❌") + f" x' = {_GUIDED_X - _MIN} ÷ {_MAX - _MIN} = **{_GUIDED_RESULT}**")
        if state["correct"]:
            st.success(f"x = {_GUIDED_X} normalizes to **{_GUIDED_RESULT}** - exactly halfway between {_MIN} and {_MAX}, so it lands exactly halfway between 0 and 1.")
        else:
            guidance_panel.render_progressive_hints(_HINTS)


def _render_practice(instance_id: str, state: dict[str, Any]) -> None:
    st.markdown("#### 🧩 Independent Practice")
    st.markdown(f"Same dataset (min = **{_MIN}**, max = **{_MAX}**). Normalize each value yourself.")

    inputs: dict[int, float] = {}
    cols = st.columns(len(_PRACTICE_VALUES))
    for i, v in enumerate(_PRACTICE_VALUES):
        with cols[i]:
            st.markdown(f"**x = {v}**")
            inputs[i] = st.number_input("x'", value=0.0, step=0.05, key=f"{instance_id}_p_{i}")

    if st.button("✅ Check everything", key=f"{instance_id}_p_check"):
        correctness = {i: abs(inputs[i] - _PRACTICE_RESULTS[i]) < 0.01 for i in range(len(_PRACTICE_VALUES))}
        state["p_checked"] = True
        state["p_correct"] = correctness
        state["p_all_correct"] = all(correctness.values())
        st.rerun()

    if state.get("p_checked"):
        for i, v in enumerate(_PRACTICE_VALUES):
            ok = state["p_correct"].get(i, False)
            st.markdown(("✅" if ok else "❌") + f" x = {v} → x' = ({v} − {_MIN}) ÷ ({_MAX} − {_MIN}) = **{_PRACTICE_RESULTS[i]}**")
        if state["p_all_correct"]:
            st.success("All correct - you normalized every value independently.")
        else:
            guidance_panel.render_progressive_hints(_HINTS)
