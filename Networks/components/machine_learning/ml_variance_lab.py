"""ML-027 "How Spread Out Is It?": the fully guided, hand-calculable
population-variance walkthrough, plus an independent mini-practice
round on a second tiny dataset.

Two sections via config["section"]:

    "guided"    - dataset [4, 6, 8, 10], mean given (7); the learner
                  fills in each deviation, each squared deviation, and
                  the final variance, checked one step at a time.
    "practice"  - dataset [2, 4, 6]; the learner now computes the mean
                  themselves too, then the same steps, with the same
                  progressive hints available if they get stuck.

Every intermediate number is checked exactly (small integers only) and
the correct value is always revealed after checking.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel

_GUIDED_VALUES = [4, 6, 8, 10]
_GUIDED_MEAN = 7
_GUIDED_DEVIATIONS = [v - _GUIDED_MEAN for v in _GUIDED_VALUES]  # [-3, -1, 1, 3]
_GUIDED_SQUARED = [d * d for d in _GUIDED_DEVIATIONS]  # [9, 1, 1, 9]
_GUIDED_VARIANCE = sum(_GUIDED_SQUARED) / len(_GUIDED_VALUES)  # 5.0

_PRACTICE_VALUES = [2, 4, 6]
_PRACTICE_MEAN = sum(_PRACTICE_VALUES) / len(_PRACTICE_VALUES)  # 4.0
_PRACTICE_DEVIATIONS = [v - _PRACTICE_MEAN for v in _PRACTICE_VALUES]  # [-2, 0, 2]
_PRACTICE_SQUARED = [d * d for d in _PRACTICE_DEVIATIONS]  # [4, 0, 4]
_PRACTICE_VARIANCE = sum(_PRACTICE_SQUARED) / len(_PRACTICE_VALUES)  # 2.667

_HINTS = [
    "Find the mean first: sum of values ÷ number of values.",
    "For each value: deviation = value − mean. Then square each deviation - squaring removes the sign, so positive and negative deviations don't cancel out.",
    "Variance = (sum of squared deviations) ÷ (number of observations). Add up the squared deviations, then divide by how many values there are.",
]


def _state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("ml_variance_lab_instances", {})
    return all_instances.setdefault(instance_id, {})


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("ml_variance_lab_instances", {}).get(instance_id, {})
    section = state.get("_last_section")
    if section == "guided":
        return bool(state.get("checked")) and state.get("all_correct", False)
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
        st.error(f"Unknown ml_variance_lab section: '{section}'")


def _render_guided(instance_id: str, state: dict[str, Any]) -> None:
    st.markdown("#### 📐 Step 2: Deviations From the Mean")
    st.markdown(f"Dataset: `{_GUIDED_VALUES}` — mean = **{_GUIDED_MEAN}**")
    st.markdown("`deviation = value − mean`")

    dev_inputs: dict[int, float] = {}
    cols = st.columns(4)
    for i, v in enumerate(_GUIDED_VALUES):
        with cols[i]:
            st.markdown(f"Value = **{v}**")
            dev_inputs[i] = st.number_input(f"Deviation, {v}", value=0, step=1, key=f"{instance_id}_dev_{i}")

    if st.button("✅ Check deviations", key=f"{instance_id}_check_dev"):
        state["dev_checked"] = True
        state["dev_correct"] = {i: (dev_inputs[i] == _GUIDED_DEVIATIONS[i]) for i in dev_inputs}
        st.rerun()

    if state.get("dev_checked"):
        for i, v in enumerate(_GUIDED_VALUES):
            ok = state["dev_correct"].get(i, False)
            st.markdown(("✅" if ok else "❌") + f" {v} − {_GUIDED_MEAN} = **{_GUIDED_DEVIATIONS[i]}**")

    if not (state.get("dev_checked") and all(state.get("dev_correct", {}).values())):
        if state.get("dev_checked"):
            guidance_panel.render_progressive_hints(_HINTS[:1])
        return

    st.divider()
    st.markdown("#### ➕ Step 3: Why Not Just Average the Deviations?")
    total = sum(_GUIDED_DEVIATIONS)
    st.code(f"{' + '.join(str(d) for d in _GUIDED_DEVIATIONS)} = {total}", language=None)
    st.warning(f"The deviations add up to **{total}**. Did the data have zero spread? No - positive and negative deviations simply **cancel out**. That's the reason for the next step.")

    st.divider()
    st.markdown("#### ✖️ Step 4: Squared Deviations")
    st.caption("Squaring removes the sign, so a deviation of −3 and +3 both count as spread, not cancel each other.")
    sq_inputs: dict[int, float] = {}
    cols2 = st.columns(4)
    for i, d in enumerate(_GUIDED_DEVIATIONS):
        with cols2[i]:
            st.markdown(f"({d})²")
            sq_inputs[i] = st.number_input(f"Squared, row {i}", min_value=0, value=0, step=1, key=f"{instance_id}_sq_{i}")

    if st.button("✅ Check squared deviations", key=f"{instance_id}_check_sq"):
        state["sq_checked"] = True
        state["sq_correct"] = {i: (sq_inputs[i] == _GUIDED_SQUARED[i]) for i in sq_inputs}
        st.rerun()

    if state.get("sq_checked"):
        for i, d in enumerate(_GUIDED_DEVIATIONS):
            ok = state["sq_correct"].get(i, False)
            st.markdown(("✅" if ok else "❌") + f" ({d})² = **{_GUIDED_SQUARED[i]}**")

    if not (state.get("sq_checked") and all(state.get("sq_correct", {}).values())):
        if state.get("sq_checked"):
            guidance_panel.render_progressive_hints(_HINTS[1:2])
        return

    st.divider()
    st.markdown("#### 🧮 Step 5: Variance")
    st.markdown("`variance = (sum of squared deviations) ÷ (number of observations)`")
    var_input = st.number_input("Variance", min_value=0.0, value=0.0, step=0.5, key=f"{instance_id}_var")
    if st.button("✅ Check variance", key=f"{instance_id}_check_var"):
        state["checked"] = True
        state["all_correct"] = abs(var_input - _GUIDED_VARIANCE) < 0.01
        st.rerun()

    if state.get("checked"):
        if state["all_correct"]:
            st.success(f"✅ Correct — variance = ({'+'.join(str(s) for s in _GUIDED_SQUARED)}) ÷ {len(_GUIDED_VALUES)} = {sum(_GUIDED_SQUARED)} ÷ {len(_GUIDED_VALUES)} = **{_GUIDED_VARIANCE}**")
        else:
            st.error(f"Not quite — correct variance = {_GUIDED_VARIANCE}")
            guidance_panel.render_progressive_hints(_HINTS[2:])


def _render_practice(instance_id: str, state: dict[str, Any]) -> None:
    st.markdown("#### 🧩 Independent Practice")
    st.markdown(f"New dataset: `{_PRACTICE_VALUES}` — this time, work through every step yourself.")

    mean_input = st.number_input("Step 1: what is the mean?", value=0.0, step=0.5, key=f"{instance_id}_p_mean")
    dev_inputs: dict[int, float] = {}
    sq_inputs: dict[int, float] = {}
    cols = st.columns(3)
    for i, v in enumerate(_PRACTICE_VALUES):
        with cols[i]:
            st.markdown(f"**Value = {v}**")
            dev_inputs[i] = st.number_input(f"Deviation", value=0.0, step=0.5, key=f"{instance_id}_p_dev_{i}")
            sq_inputs[i] = st.number_input(f"Squared deviation", min_value=0.0, value=0.0, step=0.5, key=f"{instance_id}_p_sq_{i}")
    var_input = st.number_input("Step 5: variance", min_value=0.0, value=0.0, step=0.1, key=f"{instance_id}_p_var")

    if st.button("✅ Check everything", key=f"{instance_id}_p_check"):
        state["p_checked"] = True
        mean_ok = abs(mean_input - _PRACTICE_MEAN) < 0.01
        dev_ok = all(abs(dev_inputs[i] - _PRACTICE_DEVIATIONS[i]) < 0.01 for i in range(3))
        sq_ok = all(abs(sq_inputs[i] - _PRACTICE_SQUARED[i]) < 0.01 for i in range(3))
        var_ok = abs(var_input - _PRACTICE_VARIANCE) < 0.01
        state["p_all_correct"] = mean_ok and dev_ok and sq_ok and var_ok
        state["p_detail"] = {"mean": mean_ok, "dev": dev_ok, "sq": sq_ok, "var": var_ok}
        st.rerun()

    if state.get("p_checked"):
        detail = state["p_detail"]
        st.markdown(("✅" if detail["mean"] else "❌") + f" Mean = **{_PRACTICE_MEAN:.2f}**")
        st.markdown(("✅" if detail["dev"] else "❌") + f" Deviations = **{_PRACTICE_DEVIATIONS}**")
        st.markdown(("✅" if detail["sq"] else "❌") + f" Squared deviations = **{_PRACTICE_SQUARED}**")
        st.markdown(("✅" if detail["var"] else "❌") + f" Variance = **{_PRACTICE_VARIANCE:.3f}**")
        if state["p_all_correct"]:
            st.success("All correct - you completed a full variance calculation independently.")
        else:
            guidance_panel.render_progressive_hints(_HINTS)
