"""ML-031 "One Dataset, Many Views": bar chart, histogram, and scatter
plot over the same real dataset, each explicitly framed as answering
one specific question - never shown as decoration.

Reused in ML-034 with a different dataset (config-driven columns), so
the learner picks the right chart type for a genuinely new question,
not just re-reads the DashDrop answer.
"""

from __future__ import annotations

from typing import Any

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from components.machine_learning._ml_arc2_data import deliveries_df, student_df

_QUESTIONS = {
    "bar": "How common is each category?",
    "histogram": "How is this numeric variable distributed?",
    "scatter": "Do these two variables appear associated?",
}


def _state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("ml_chart_explorer_instances", {})
    return all_instances.setdefault(instance_id, {"seen": set(), "answered": {}})


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("ml_chart_explorer_instances", {}).get(instance_id, {})
    return len(state.get("answered", {})) >= 3


def _get_df(config: dict[str, Any]) -> pd.DataFrame:
    if config.get("dataset") == "student":
        return student_df()
    if config.get("dataset") == "custom" and "rows" in config:
        return pd.DataFrame(config["rows"])
    return deliveries_df()


def _bar_series(df: pd.DataFrame, category_col: str) -> pd.Series:
    """Value counts for the bar chart - if `category_col` isn't a real
    categorical column in this DataFrame (e.g. a purely numeric dataset
    with no natural category), bucket it into three labeled bands
    instead, so the bar chart still answers "how common is each
    category?" without assuming every dataset has a ready-made one.
    """
    if category_col in df.columns and not pd.api.types.is_numeric_dtype(df[category_col]):
        return df[category_col].value_counts()
    banded = pd.cut(df[category_col], bins=3, labels=["Low", "Medium", "High"])
    return banded.value_counts().sort_index()


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    df = _get_df(config)
    category_col = config.get("category_col", "weather")
    numeric_col = config.get("numeric_col", "delivery_time")
    x_col = config.get("scatter_x", "distance_km")
    y_col = config.get("scatter_y", "delivery_time")
    state = _state(instance_id)

    chart_type = st.radio("Choose a view:", ["bar", "histogram", "scatter"], format_func=lambda k: k.title(), key=f"{instance_id}_type", horizontal=True)
    state["seen"].add(chart_type)
    st.info(f"❓ **Question this chart answers:** {_QUESTIONS[chart_type]}")

    if chart_type == "bar":
        counts = _bar_series(df, category_col)
        fig = go.Figure(go.Bar(x=[str(i) for i in counts.index], y=counts.values, marker=dict(color="#4C9AFF")))
        fig.update_layout(xaxis_title=category_col, yaxis_title="Count", height=300, margin=dict(l=10, r=10, t=10, b=10))
        st.plotly_chart(fig, width="stretch")
    elif chart_type == "histogram":
        fig = go.Figure(go.Histogram(x=df[numeric_col], marker=dict(color="#2ECC71"), nbinsx=8))
        fig.update_layout(xaxis_title=numeric_col, yaxis_title="Count", height=300, margin=dict(l=10, r=10, t=10, b=10))
        st.plotly_chart(fig, width="stretch")
    else:
        fig = go.Figure(go.Scatter(x=df[x_col], y=df[y_col], mode="markers", marker=dict(color="#9B59B6", size=9)))
        fig.update_layout(xaxis_title=x_col, yaxis_title=y_col, height=300, margin=dict(l=10, r=10, t=10, b=10))
        st.plotly_chart(fig, width="stretch")
        st.caption(
            "This plot lets us investigate whether the variables appear associated - it does not, "
            "on its own, prove that one causes the other."
        )

    answer = st.text_input(f"What question does this {chart_type} help answer, in your own words?", key=f"{instance_id}_{chart_type}_answer")
    if st.button(f"Save my answer for {chart_type}", key=f"{instance_id}_{chart_type}_save") and answer.strip():
        state["answered"][chart_type] = answer.strip()
        st.rerun()

    if state["answered"]:
        st.caption(f"Answered {len(state['answered'])} of 3 chart types.")
    if is_complete(instance_id):
        st.success("You've explored all three chart types.")
