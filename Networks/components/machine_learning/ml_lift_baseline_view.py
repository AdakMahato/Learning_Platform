"""Arc 7's lift-intuition visual (MLX-7.4): shows "Y among X transactions"
first by itself (so a high confidence number can look impressive in
isolation), then - after the learner clicks to reveal it - "Y overall",
so the two bars can be compared directly and lift read off as their
ratio. One small, focused component rather than folding this into the
general-purpose ml_rule_explorer, since the whole pedagogical point here
is the reveal sequencing (confidence first, baseline second).

Config:
    instance_id: str
    antecedent_label: str   (e.g. "Bread buyers")
    consequent_label: str   (e.g. "Milk")
    conditional: float      (confidence(X→Y), 0-1)
    baseline: float         (support(Y) overall, 0-1)
"""

from __future__ import annotations

from typing import Any

import plotly.graph_objects as go
import streamlit as st


def _state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("ml_lift_baseline_view_instances", {})
    return all_instances.setdefault(instance_id, {"revealed": False})


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("ml_lift_baseline_view_instances", {}).get(instance_id, {})
    return bool(state.get("revealed"))


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    antecedent = config.get("antecedent_label", "X")
    consequent = config.get("consequent_label", "Y")
    conditional = config.get("conditional", 0.0)
    baseline = config.get("baseline", 0.0)
    state = _state(instance_id)

    st.metric(f"{consequent} among {antecedent}", f"{conditional:.0%}")

    if not state["revealed"]:
        if st.button(f"Reveal: how common is {consequent} OVERALL?", key=f"{instance_id}_reveal"):
            state["revealed"] = True
            st.rerun()
        return

    fig = go.Figure(go.Bar(
        x=[f"{consequent} overall", f"{consequent} among {antecedent}"],
        y=[baseline, conditional],
        marker_color=["#95A5A6", "#4C9AFF"],
        text=[f"{baseline:.0%}", f"{conditional:.0%}"],
        textposition="outside",
    ))
    fig.update_layout(height=320, margin=dict(l=10, r=10, t=10, b=10), yaxis_title="Proportion of transactions", yaxis_range=[0, 1])
    st.plotly_chart(fig, width="stretch")

    lift = conditional / baseline if baseline else float("inf")
    st.metric(f"Lift({antecedent} → {consequent})", f"{lift:.2f}")
    if abs(lift - 1) < 0.05:
        st.caption(f"Lift ≈ 1: {consequent} shows up among {antecedent} about as often as it does everywhere else - not much of a signal.")
    elif lift > 1:
        st.caption(f"Lift > 1: {consequent} is {lift:.1f}× more common among {antecedent} than its overall baseline - a positive association under this measure, not proof of causation.")
    else:
        st.caption(f"Lift < 1: {consequent} is actually LESS common among {antecedent} than its overall baseline.")
