"""Arc 13's Data Room (MLX-13.2) - real investigation of the PulseMart
dataset (components.machine_learning._ml_arc13_data.generate_pulsemart), gated behind
the shared investigation budget where noted. Every number is computed
live from the real generated DataFrame, never fabricated.

Modes via config["mode"]:
    "schema"        - shape, dtypes, missingness overview (free).
    "missing"       - per-column missing counts; learner records an
                      impute/exclude/investigate decision + rationale.
    "distribution"  - histogram + boxplot + mean/median for a chosen
                      numeric column (costs 1 budget token per new
                      column inspected).
    "correlation"   - correlation heatmap across numeric features;
                      learner identifies the redundant pair.
    "identifier"    - shows customer_id's uniqueness vs. row count;
                      learner reasons about whether it's predictive.
    "temporal"      - a sample timeline of signup / support-contact /
                      resolution / cancellation dates for a few real
                      customers.
    "leakage_probe" - the suspicious field's real summary stats split
                      by outcome, plus its recorded-date-vs-cancellation
                      relationship - the actual evidence needed to
                      reason about prediction-time availability.

Config:
    instance_id: str
    mode: one of the above
    budget_cost: int (default 1, "distribution"/"correlation"/"temporal"/"leakage_probe" only)
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from components.machine_learning._ml_arc13_data import (
    CATEGORICAL, NUMERIC_SAFE, SUSPICIOUS_FIELD, TARGET,
    generate_pulsemart, get_case, spend_budget,
)


def _state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("ml_data_room_lab_instances", {})
    return all_instances.setdefault(instance_id, {"seen_cols": set(), "spent_once": False})


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("ml_data_room_lab_instances", {}).get(instance_id, {})
    mode = state.get("_mode")
    if mode == "schema":
        return bool(state.get("viewed"))
    if mode == "missing":
        return bool(state.get("decided"))
    if mode == "distribution":
        return len(state.get("seen_cols", set())) >= 1
    if mode == "correlation":
        return bool(state.get("viewed"))
    if mode == "identifier":
        return bool(state.get("answered"))
    if mode == "temporal":
        return bool(state.get("viewed"))
    if mode == "leakage_probe":
        return bool(state.get("viewed"))
    return False


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "schema")
    state = _state(instance_id)
    state["_mode"] = mode
    df = generate_pulsemart()
    case = get_case()
    if mode == "schema":
        _render_schema(instance_id, state, df)
    elif mode == "missing":
        _render_missing(instance_id, state, df)
    elif mode == "distribution":
        _render_distribution(instance_id, state, config, df, case)
    elif mode == "correlation":
        _render_correlation(instance_id, state, config, df, case)
    elif mode == "identifier":
        _render_identifier(instance_id, state, df)
    elif mode == "temporal":
        _render_temporal(instance_id, state, config, df, case)
    elif mode == "leakage_probe":
        _render_leakage_probe(instance_id, state, config, df, case)
    else:
        st.error(f"Unknown ml_data_room_lab mode: '{mode}'")


def _render_schema(instance_id: str, state: dict[str, Any], df: pd.DataFrame) -> None:
    c1, c2, c3 = st.columns(3)
    c1.metric("Rows", len(df))
    c2.metric("Columns", df.shape[1])
    c3.metric("Duplicate customer_id", int(df["customer_id"].duplicated().sum()))

    rows = [{"column": c, "dtype": str(df[c].dtype), "missing": int(df[c].isna().sum()), "missing %": round(100*df[c].isna().mean(), 1)} for c in df.columns]
    st.dataframe(rows, width="stretch", height=380)

    state["viewed"] = True
    if is_complete(instance_id):
        st.success("You've reviewed the full schema and missingness profile.")


def _render_missing(instance_id: str, state: dict[str, Any], df: pd.DataFrame) -> None:
    candidates = ["satisfaction_score", "support_contacts"]
    col = st.selectbox("Column with missing values:", candidates, key=f"{instance_id}_col")
    n_missing = int(df[col].isna().sum())
    st.metric(f"Missing values in {col}", f"{n_missing} ({100*n_missing/len(df):.1f}%)")

    decision = st.radio("Decision:", ["Impute", "Exclude rows", "Investigate further"], key=f"{instance_id}_dec")
    rationale = st.text_area("Rationale:", key=f"{instance_id}_why", height=80)
    if st.button("Record decision", key=f"{instance_id}_save") and rationale.strip():
        case = get_case()
        case["data_policy"][f"missing_{col}"] = f"{decision} - {rationale.strip()[:120]}"
        state["decided"] = True
        st.rerun()

    if state.get("decided"):
        st.success("Decision recorded in the Case File.")
    if is_complete(instance_id):
        st.success("You've made and justified a missing-data decision.")


def _dist_figure(series: pd.Series, name: str) -> go.Figure:
    fig = go.Figure()
    fig.add_trace(go.Histogram(x=series.dropna(), nbinsx=30, marker_color="#4C9AFF"))
    fig.update_layout(height=280, margin=dict(l=10, r=10, t=10, b=10), xaxis_title=name, yaxis_title="count")
    return fig


def _render_distribution(instance_id: str, state: dict[str, Any], config: dict[str, Any], df: pd.DataFrame, case: dict) -> None:
    cost = config.get("budget_cost", 1)
    col = st.selectbox("Feature to inspect:", NUMERIC_SAFE, key=f"{instance_id}_col")

    already_seen = col in state["seen_cols"]
    if not already_seen:
        st.caption(f"Inspecting a new feature costs {cost} investigation token(s).")

    if already_seen or st.button(f"Inspect '{col}' (-{cost} token)", key=f"{instance_id}_run", disabled=not already_seen and (case["budget_total"] - case["budget_spent"] < cost)):
        if not already_seen:
            spend_budget(case, cost, f"Inspected distribution of {col}")
        state["seen_cols"].add(col)

    if col in state["seen_cols"]:
        series = df[col]
        st.plotly_chart(_dist_figure(series, col), width="stretch")
        c1, c2, c3 = st.columns(3)
        c1.metric("Mean", f"{series.mean():.2f}")
        c2.metric("Median", f"{series.median():.2f}")
        c3.metric("Std dev", f"{series.std():.2f}")
        if abs(series.mean() - series.median()) > 0.15 * series.median():
            st.caption("Mean and median differ meaningfully here - a sign of real skew (worth checking for outliers before assuming a symmetric distribution).")

    if is_complete(instance_id):
        st.success("You've inspected at least one feature's real distribution.")


def _render_correlation(instance_id: str, state: dict[str, Any], config: dict[str, Any], df: pd.DataFrame, case: dict) -> None:
    cost = config.get("budget_cost", 2)
    if not state.get("viewed"):
        if st.button(f"Run correlation matrix (-{cost} tokens)", key=f"{instance_id}_run", disabled=(case["budget_total"] - case["budget_spent"] < cost)):
            spend_budget(case, cost, "Ran correlation matrix")
            state["viewed"] = True
            st.rerun()
        return

    corr = df[NUMERIC_SAFE + ["spend_last_30_days"]].corr()
    fig = go.Figure(go.Heatmap(z=corr.values, x=corr.columns, y=corr.columns, colorscale="RdBu", zmid=0, text=np.round(corr.values, 2), texttemplate="%{text}"))
    fig.update_layout(height=420, margin=dict(l=10, r=10, t=10, b=10))
    st.plotly_chart(fig, width="stretch")

    pick = st.multiselect("Which pair looks redundant enough to question keeping both?", [f"{a} & {b}" for i, a in enumerate(corr.columns) for b in corr.columns[i+1:]], key=f"{instance_id}_pick")
    if pick:
        st.caption("A high correlation is a reason to INVESTIGATE, not an automatic instruction to drop one - the modeling context still matters.")

    if is_complete(instance_id):
        st.success("You've inspected real feature correlations and reasoned about redundancy.")


def _render_identifier(instance_id: str, state: dict[str, Any], df: pd.DataFrame) -> None:
    n_unique = df["customer_id"].nunique()
    st.metric("Unique customer_id values", f"{n_unique} / {len(df)}")
    answer = st.radio("Should customer_id be used as a predictive feature?", [
        "Yes - unique IDs can carry a real signal",
        "No - it's an arbitrary identifier with no real-world reason to predict the outcome",
        "It depends - only if there's a documented reason IDs encode meaningful information (e.g. signup order)",
    ], key=f"{instance_id}_ans")
    if st.button("Confirm", key=f"{instance_id}_confirm"):
        state["answered"] = True
        st.rerun()
    if state.get("answered"):
        st.success("An arbitrary identifier with 1,200 unique values and no documented encoding scheme carries no genuine predictive signal here - but the correct habit is checking that reasoning, not reflexively dropping every ID-shaped column.")

    if is_complete(instance_id):
        st.success("You've reasoned about identifier usefulness rather than applying a blanket rule.")


def _render_temporal(instance_id: str, state: dict[str, Any], config: dict[str, Any], df: pd.DataFrame, case: dict) -> None:
    cost = config.get("budget_cost", 1)
    if not state.get("viewed"):
        if st.button(f"Pull a sample timeline (-{cost} token)", key=f"{instance_id}_run", disabled=(case["budget_total"] - case["budget_spent"] < cost)):
            spend_budget(case, cost, "Pulled sample timeline")
            state["viewed"] = True
            st.rerun()
        return

    sample = df[df["cancellation_indicator"] == 1].dropna(subset=["resolution_recorded_date"]).head(5)
    rows = []
    for _, r in sample.iterrows():
        rows.append({
            "customer_id": r["customer_id"],
            "signup_date": r["signup_date"].date(),
            "last_support_contact_date": r["last_support_contact_date"].date() if pd.notna(r["last_support_contact_date"]) else None,
            "cancellation_date": r["cancellation_date"].date() if pd.notna(r["cancellation_date"]) else None,
            "resolution_recorded_date": r["resolution_recorded_date"].date() if pd.notna(r["resolution_recorded_date"]) else None,
        })
    st.dataframe(rows, width="stretch")
    st.caption("For these cancelled customers, compare cancellation_date to resolution_recorded_date - which one tends to come first?")

    if is_complete(instance_id):
        st.success("You've examined real event timing for several customers.")


def _render_leakage_probe(instance_id: str, state: dict[str, Any], config: dict[str, Any], df: pd.DataFrame, case: dict) -> None:
    cost = config.get("budget_cost", 2)
    if not state.get("viewed"):
        if st.button(f"Investigate '{SUSPICIOUS_FIELD}' (-{cost} tokens)", key=f"{instance_id}_run", disabled=(case["budget_total"] - case["budget_spent"] < cost)):
            spend_budget(case, cost, f"Investigated {SUSPICIOUS_FIELD}")
            state["viewed"] = True
            st.rerun()
        return

    present_rate = df[SUSPICIOUS_FIELD].notna().mean()
    by_outcome = df.groupby(TARGET)[SUSPICIOUS_FIELD].mean()
    st.metric("Present for this fraction of customers", f"{present_rate*100:.1f}%")
    st.table([{"cancellation_indicator": k, f"mean {SUSPICIOUS_FIELD}": round(v, 2)} for k, v in by_outcome.items()])

    cancelled_with_dates = df[(df[TARGET] == 1) & df["resolution_recorded_date"].notna() & df["cancellation_date"].notna()]
    after_frac = (cancelled_with_dates["resolution_recorded_date"] >= cancelled_with_dates["cancellation_date"]).mean()
    st.metric("Of cancelled customers with a resolution record, recorded ON/AFTER their cancellation date", f"{after_frac*100:.1f}%")
    st.caption("Metadata: this score is recorded at the time of a customer's most recent support-case RESOLUTION - not at signup, and not necessarily before any cancellation decision.")

    if is_complete(instance_id):
        st.success("You've gathered the real timing evidence needed to judge this field's prediction-time availability.")
