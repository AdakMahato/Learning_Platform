"""ML-048 "Normalization or Standardization?": two sections.

"compare"   - the same small real dataset shown three ways (raw,
              min-max normalized, standardized) via a toggle, computed
              live with plain pandas/statistics - no eval - so the
              learner can see the actual numeric effect of each choice.
"scenarios" - four short situations; the learner decides which
              transformation (if either) best fits, with no single
              transformation ever framed as universally superior.

Config:
    instance_id: str
    section: "compare" | "scenarios"
    rows / columns: the small dataset (compare section)
    scenarios: [{"id": str, "text": str, "answer": str}, ...]  (scenarios section)
        answer is one of "normalization", "standardization", "neither"
"""

from __future__ import annotations

import statistics
from typing import Any

import pandas as pd
import streamlit as st

_VIEWS = ["Raw", "Min-Max Normalized", "Standardized"]
_SCENARIO_OPTIONS = ["normalization", "standardization", "neither"]
_SCENARIO_LABELS = {"normalization": "Normalization (fixed range)", "standardization": "Standardization (mean/SD)", "neither": "Neither / needs investigation"}


def _state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("ml_scale_compare_instances", {})
    return all_instances.setdefault(instance_id, {"seen_views": set(), "scenario_correct": set()})


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("ml_scale_compare_instances", {}).get(instance_id, {})
    section = state.get("_last_section")
    if section == "compare":
        return len(state.get("seen_views", set())) >= len(_VIEWS)
    if section == "scenarios":
        return len(state.get("scenario_correct", set())) >= state.get("_scenario_total", 999)
    return False


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "compare")
    state = _state(instance_id)
    state["_last_section"] = section
    if section == "compare":
        _render_compare(instance_id, state, config)
    elif section == "scenarios":
        _render_scenarios(instance_id, state, config)
    else:
        st.error(f"Unknown ml_scale_compare section: '{section}'")


def _render_compare(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    rows = config.get("rows", [])
    columns = config.get("columns", [])
    df = pd.DataFrame(rows, columns=columns)

    view = st.radio("View:", _VIEWS, key=f"{instance_id}_view", horizontal=True)
    state["seen_views"].add(view)

    if view == "Raw":
        st.dataframe(df, width="stretch", hide_index=True)
        st.caption("Original values, on whatever scale they were recorded in.")
    elif view == "Min-Max Normalized":
        norm_df = df.copy()
        for col in columns:
            lo, hi = df[col].min(), df[col].max()
            norm_df[col] = (df[col] - lo) / (hi - lo) if hi != lo else 0.0
        st.dataframe(norm_df.round(3), width="stretch", hide_index=True)
        st.caption("Every column rescaled to fit inside [0, 1].")
    else:
        std_df = df.copy()
        for col in columns:
            mu, sigma = statistics.mean(df[col]), statistics.pstdev(df[col])
            std_df[col] = (df[col] - mu) / sigma if sigma != 0 else 0.0
        st.dataframe(std_df.round(3), width="stretch", hide_index=True)
        st.caption("Every column re-centered around 0, measured in standard deviations from its own mean.")

    if is_complete(instance_id):
        st.success("You've compared all three views of the same data.")


def _render_scenarios(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    scenarios = config.get("scenarios", [])
    state["_scenario_total"] = len(scenarios)

    st.markdown("##### 🤔 Which transformation fits each situation?")
    for scenario in scenarios:
        with st.container(border=True):
            st.markdown(scenario["text"])
            key = f"{instance_id}_{scenario['id']}"
            already_correct = scenario["id"] in state["scenario_correct"]
            choice = st.radio(
                "Best fit:", _SCENARIO_OPTIONS, format_func=lambda o: _SCENARIO_LABELS[o],
                key=f"{key}_choice", horizontal=True,
            )
            if st.button("Check", key=f"{key}_check", disabled=already_correct):
                if choice == scenario["answer"]:
                    state["scenario_correct"].add(scenario["id"])
                    st.rerun()
                else:
                    st.error("Not quite - think about what's actually being controlled: a fixed range, or the mean/spread?")
            if already_correct:
                st.success(f"Correct — {_SCENARIO_LABELS[scenario['answer']]}.")

    if is_complete(instance_id):
        st.success("You've correctly reasoned through every scenario. Remember: the right choice depends on the data and the method downstream, never a fixed rule.")
