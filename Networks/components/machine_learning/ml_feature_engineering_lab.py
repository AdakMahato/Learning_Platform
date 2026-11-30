"""Arc 10's feature-engineering component (MLX-10.1/10.2) - every mode
computes something REAL from the config-supplied fixed data (a real
model fit, a real log transform, a real groupby-style aggregation)
rather than illustrating a claim with fabricated numbers.

Modes via config["mode"]:
    "representation_compare" - fits the SAME model on a raw feature set
                                vs. an engineered one, reporting real
                                validation scores for both - explicitly
                                does not assume the engineered version
                                wins.
    "transform"               - raw vs. log-transformed histogram of a
                                real skewed column.
    "interaction"             - shows whether an explicit interaction
                                column changes a real model's validation
                                score, since a plain linear/logistic
                                model never forms one on its own.
    "aggregation"             - real transaction-level rows collapsed
                                into one real customer-level summary row.

Config:
    instance_id: str
    mode: "representation_compare" | "transform" | "interaction" | "aggregation"
    task: "regression" | "classification" (default "classification")

    # "representation_compare" / "interaction"
    X_train_raw / X_train_eng: [[float,...],...]
    y_train: [...]
    X_val_raw / X_val_eng: [[float,...],...]
    y_val: [...]
    raw_feature_names / eng_feature_names: [str,...]

    # "transform"
    values: [float, ...]

    # "aggregation"
    transactions: [{"customer_id": str, ...cols}, ...]
    group_by: str (default "customer_id")
    agg_spec: {"column": str, "op": "count"|"mean"|"sum"}, ...] as a list
"""

from __future__ import annotations

import math
from typing import Any

import plotly.graph_objects as go
import streamlit as st
from sklearn.linear_model import LinearRegression, LogisticRegression


def _fit_score(task: str, X, y) -> Any:
    model = LinearRegression() if task == "regression" else LogisticRegression(max_iter=1000)
    model.fit(X, y)
    return model


def _state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("ml_feature_engineering_lab_instances", {})
    return all_instances.setdefault(instance_id, {"seen_views": set()})


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("ml_feature_engineering_lab_instances", {}).get(instance_id, {})
    mode = state.get("_mode")
    if mode == "transform":
        return len(state.get("seen_views", set())) >= 2
    if mode in ("representation_compare", "interaction"):
        return bool(state.get("compared"))
    if mode == "aggregation":
        return bool(state.get("aggregated"))
    return False


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "representation_compare")
    state = _state(instance_id)
    state["_mode"] = mode
    if mode in ("representation_compare", "interaction"):
        _render_compare(instance_id, state, config)
    elif mode == "transform":
        _render_transform(instance_id, state, config)
    elif mode == "aggregation":
        _render_aggregation(instance_id, state, config)
    else:
        st.error(f"Unknown ml_feature_engineering_lab mode: '{mode}'")


def _render_compare(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    task = config.get("task", "classification")
    raw_names = config.get("raw_feature_names", [])
    eng_names = config.get("eng_feature_names", [])

    if st.button("Fit both versions and compare", key=f"{instance_id}_run"):
        raw_model = _fit_score(task, config["X_train_raw"], config["y_train"])
        eng_model = _fit_score(task, config["X_train_eng"], config["y_train"])
        state["raw_train"] = raw_model.score(config["X_train_raw"], config["y_train"])
        state["raw_val"] = raw_model.score(config["X_val_raw"], config["y_val"])
        state["eng_train"] = eng_model.score(config["X_train_eng"], config["y_train"])
        state["eng_val"] = eng_model.score(config["X_val_eng"], config["y_val"])
        state["compared"] = True
        st.rerun()

    if state.get("compared"):
        label = "Accuracy" if task == "classification" else "R²"
        c1, c2 = st.columns(2)
        with c1:
            st.markdown(f"**Raw features:** {', '.join(raw_names)}")
            st.metric(f"Train {label}", f"{state['raw_train']:.3f}")
            st.metric(f"Validation {label}", f"{state['raw_val']:.3f}")
        with c2:
            st.markdown(f"**Engineered features:** {', '.join(eng_names)}")
            st.metric(f"Train {label}", f"{state['eng_train']:.3f}")
            st.metric(f"Validation {label}", f"{state['eng_val']:.3f}")

        diff = state["eng_val"] - state["raw_val"]
        if diff > 0.01:
            st.success(f"The engineered representation improved validation {label} by {diff:.3f}.")
        elif diff < -0.01:
            st.warning(f"The engineered representation actually made validation {label} WORSE by {abs(diff):.3f} - not every engineered feature helps.")
        else:
            st.info(f"Validation {label} barely changed ({diff:+.3f}) - this engineered feature didn't meaningfully help OR hurt here.")

    if is_complete(instance_id):
        st.success("You've compared both representations using real validation scores.")


def _render_transform(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    values: list[float] = config.get("values", [])
    view = st.radio("View:", ["Raw", "Log-transformed"], key=f"{instance_id}_view", horizontal=True)
    state["seen_views"].add(view)

    shown = values if view == "Raw" else [math.log(v) if v > 0 else 0.0 for v in values]
    fig = go.Figure(go.Histogram(x=shown, marker_color="#4C9AFF"))
    fig.update_layout(height=300, margin=dict(l=10, r=10, t=10, b=10), xaxis_title=view)
    st.plotly_chart(fig, width="stretch")
    st.caption(
        "A log transform compresses large values and spreads out small ones - it can make a heavily "
        "skewed column easier for a linear-style model to use well, but it's not automatically the right "
        "move for every skewed feature (values of 0 or negative numbers, for instance, break it outright)."
    )

    if is_complete(instance_id):
        st.success("You've compared the raw and log-transformed views of the same column.")


def _render_aggregation(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    transactions: list[dict[str, Any]] = config.get("transactions", [])
    group_by = config.get("group_by", "customer_id")

    st.markdown("##### Transaction-level rows")
    st.dataframe(transactions, width="stretch", hide_index=True)

    if st.button("Aggregate to customer level", key=f"{instance_id}_agg"):
        groups: dict[str, list[dict[str, Any]]] = {}
        for row in transactions:
            groups.setdefault(row[group_by], []).append(row)
        summary = []
        for cust, rows in groups.items():
            n_orders = len(rows)
            mean_value = sum(r["order_value"] for r in rows) / n_orders
            total_calls = sum(r.get("support_calls", 0) for r in rows)
            summary.append({
                group_by: cust, "number_of_orders": n_orders,
                "mean_order_value": round(mean_value, 2),
                "support_calls": total_calls,
                "support_calls_per_order": round(total_calls / n_orders, 3),
            })
        state["summary"] = summary
        state["aggregated"] = True
        st.rerun()

    if state.get("aggregated"):
        st.markdown("##### Customer-level features")
        st.dataframe(state["summary"], width="stretch", hide_index=True)
        st.caption(
            "support_calls_per_order = total support_calls / number_of_orders for that customer - a rate, "
            "not a raw count, so a heavy customer with many orders isn't unfairly flagged just for having more chances to call."
        )

    if is_complete(instance_id):
        st.success("You've aggregated real transaction-level rows into real customer-level features.")
