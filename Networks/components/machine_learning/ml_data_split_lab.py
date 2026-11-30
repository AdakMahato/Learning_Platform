"""ML-050 "The Split You Must Make": the learner allocates a fixed
pool of examples across train / validation / test using three sliders
that must sum to the total, then sees a proportional visual bar and
confirms their choice - no single split is enforced as "the" answer,
only that all three receive a meaningful (non-zero) share.

Config:
    instance_id: str
    total: int   (default 100)
"""

from __future__ import annotations

from typing import Any

import plotly.graph_objects as go
import streamlit as st

_MIN_SHARE_PCT = 5


def _state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("ml_data_split_lab_instances", {})
    return all_instances.setdefault(instance_id, {"train": 70, "val": 15, "test": 15, "confirmed": False})


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("ml_data_split_lab_instances", {}).get(instance_id, {})
    return bool(state.get("confirmed"))


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    total = config.get("total", 100)
    state = _state(instance_id)

    st.markdown(f"##### 🧮 You have **{total}** historical examples. How should we allocate them?")

    train_pct = st.slider("Training %", 0, 100, state["train"], key=f"{instance_id}_train")
    remaining_after_train = 100 - train_pct
    if remaining_after_train > 0:
        val_pct = st.slider("Validation %", 0, remaining_after_train, min(state["val"], remaining_after_train), key=f"{instance_id}_val")
    else:
        st.slider("Validation %", 0, 1, 0, key=f"{instance_id}_val", disabled=True)
        val_pct = 0
    test_pct = 100 - train_pct - val_pct

    state["train"], state["val"], state["test"] = train_pct, val_pct, test_pct

    fig = go.Figure()
    fig.add_trace(go.Bar(x=[train_pct], y=["Split"], orientation="h", name=f"Train {train_pct}%", marker_color="#4C9AFF"))
    fig.add_trace(go.Bar(x=[val_pct], y=["Split"], orientation="h", name=f"Validation {val_pct}%", marker_color="#F5A623"))
    fig.add_trace(go.Bar(x=[test_pct], y=["Split"], orientation="h", name=f"Test {test_pct}%", marker_color="#E74C3C"))
    fig.update_layout(barmode="stack", height=140, margin=dict(l=10, r=10, t=10, b=10), xaxis=dict(range=[0, 100], title="%"), showlegend=True)
    st.plotly_chart(fig, width="stretch", key=f"{instance_id}_split_chart")

    st.caption(
        f"Train: {round(total * train_pct / 100)} examples · Validation: {round(total * val_pct / 100)} examples · "
        f"Test: {round(total * test_pct / 100)} examples"
    )

    valid = train_pct >= _MIN_SHARE_PCT and val_pct >= _MIN_SHARE_PCT and test_pct >= _MIN_SHARE_PCT
    if not valid:
        st.warning(f"Give each split at least {_MIN_SHARE_PCT}% - a split with 0% can't play its role at all.")

    if st.button("✅ Confirm this split", key=f"{instance_id}_confirm", disabled=not valid):
        state["confirmed"] = True
        st.rerun()

    if state.get("confirmed"):
        st.success(f"Confirmed: {train_pct}% train / {val_pct}% validation / {test_pct}% test.")
        st.markdown(
            "- **Training** — used to learn the model's parameters.\n"
            "- **Validation** — used to compare and tune choices (e.g. which settings work best) without touching the test set.\n"
            "- **Test** — the final, untouched check on how the finished system performs on data it has never seen."
        )
        st.caption("There's no single universally correct split - 70/15/15, 80/10/10, and others are all reasonable depending on how much data you have.")
