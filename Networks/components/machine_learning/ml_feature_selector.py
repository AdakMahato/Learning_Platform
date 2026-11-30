"""ML-057 "What Should We Remove?" / ML-058 "Too Many Features?": a
generic, config-driven feature-review exercise. For every listed
feature, the learner chooses KEEP / REMOVE / INVESTIGATE and (for
ML-058's larger scenario) sees a live before/after feature count as
decisions are made - the same mechanism at both a handful of features
and a couple hundred, so this one component covers both activities
(and is reused again for ML-065's independent capstone).

Config:
    instance_id: str
    features: [{"name": str, "description": str}, ...]
    show_counts: bool (default False) - display a live "columns before /
        after" summary, useful once the feature list gets large
    require_reasoning: bool (default False) - if True, completion also
        requires a non-empty reasoning note for every REMOVE/INVESTIGATE
        decision (not for KEEP, which needs no special justification)
"""

from __future__ import annotations

from typing import Any

import streamlit as st

_ACTIONS = ["Not decided yet", "Keep", "Remove", "Investigate"]


def _state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("ml_feature_selector_instances", {})
    return all_instances.setdefault(instance_id, {"decisions": {}, "reasons": {}})


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("ml_feature_selector_instances", {}).get(instance_id, {})
    decisions = state.get("decisions", {})
    total = state.get("_total", 0)
    if not decisions or len(decisions) < total:
        return False
    if any(v == "Not decided yet" for v in decisions.values()):
        return False
    if state.get("_require_reasoning"):
        for name, action in decisions.items():
            if action in ("Remove", "Investigate") and not state.get("reasons", {}).get(name, "").strip():
                return False
    return True


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    features: list[dict[str, str]] = config.get("features", [])
    show_counts = config.get("show_counts", False)
    require_reasoning = config.get("require_reasoning", False)
    state = _state(instance_id)
    state["_total"] = len(features)
    state["_require_reasoning"] = require_reasoning

    st.markdown(f"##### 🗂️ Review each of the {len(features)} feature(s)")

    for feat in features:
        name = feat["name"]
        with st.container(border=True):
            st.markdown(f"**`{name}`** — {feat.get('description', '')}")
            current = state["decisions"].get(name, "Not decided yet")
            action = st.selectbox(
                f"Decision for '{name}'", _ACTIONS, index=_ACTIONS.index(current),
                key=f"{instance_id}_action_{name}",
            )
            state["decisions"][name] = action
            if require_reasoning and action in ("Remove", "Investigate"):
                reason = st.text_input(
                    "Why?", value=state["reasons"].get(name, ""), key=f"{instance_id}_reason_{name}",
                )
                state["reasons"][name] = reason

    if show_counts:
        kept = sum(1 for v in state["decisions"].values() if v == "Keep")
        removed = sum(1 for v in state["decisions"].values() if v == "Remove")
        investigate = sum(1 for v in state["decisions"].values() if v == "Investigate")
        st.divider()
        cols = st.columns(4)
        cols[0].metric("Columns before", len(features))
        cols[1].metric("Kept", kept)
        cols[2].metric("Removed", removed)
        cols[3].metric("To investigate", investigate)
        if removed == len(features):
            st.warning("Removing every single feature would leave nothing for a model to learn from - reduction should keep whatever is genuinely useful.")

    if is_complete(instance_id):
        st.success("You've made and justified a decision for every feature.")
