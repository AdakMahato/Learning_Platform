"""Arc 7's rule-stability comparison (MLX-7.6, MLX-7.7): shows one
rule's support/confidence/lift recomputed across two or more data
partitions (time periods, samples, stores), so the learner can judge
for themselves whether the "same" rule is actually stable - rather than
being told the answer. Generalized to N periods (not fixed at exactly
two) so the same component serves both a simple before/after comparison
and the capstone's richer partitioning.

Config:
    instance_id: str
    rule_label: str  (e.g. "Bread → Milk")
    periods: [{"label": str, "support": float, "confidence": float, "lift": float}, ...]
"""

from __future__ import annotations

from typing import Any

import plotly.graph_objects as go
import streamlit as st

_VERDICTS = ["Stable - I'd trust this rule", "Unstable - I would NOT deploy this yet", "Not enough evidence either way"]


def _state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("ml_rule_stability_view_instances", {})
    return all_instances.setdefault(instance_id, {})


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("ml_rule_stability_view_instances", {}).get(instance_id, {})
    return bool(state.get("submitted")) and bool(state.get("reason", "").strip())


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    rule_label = config.get("rule_label", "Rule")
    periods: list[dict[str, Any]] = config.get("periods", [])
    state = _state(instance_id)

    st.markdown(f"**{rule_label}**, measured across {len(periods)} data partitions:")

    labels = [p["label"] for p in periods]
    fig = go.Figure()
    for metric, color in (("support", "#4C9AFF"), ("confidence", "#2ECC71"), ("lift", "#F5A623")):
        fig.add_trace(go.Bar(name=metric.capitalize(), x=labels, y=[p[metric] for p in periods], marker_color=color))
    fig.update_layout(barmode="group", height=340, margin=dict(l=10, r=10, t=10, b=10), yaxis_title="Value")
    st.plotly_chart(fig, width="stretch")

    cols = st.columns(len(periods))
    for col, p in zip(cols, periods):
        with col:
            st.markdown(f"**{p['label']}**")
            st.caption(f"support {p['support']:.2f} · confidence {p['confidence']:.0%} · lift {p['lift']:.2f}")

    st.divider()
    verdict = st.radio("Your assessment:", _VERDICTS, key=f"{instance_id}_verdict")
    reason = st.text_area("Why?", key=f"{instance_id}_reason", height=80)
    if st.button("Submit assessment", key=f"{instance_id}_submit") and reason.strip():
        state["submitted"] = True
        state["verdict"] = verdict
        state["reason"] = reason.strip()
        st.rerun()

    if state.get("submitted"):
        st.success(f"Recorded: \"{state['verdict']}\" — {state['reason']}")
