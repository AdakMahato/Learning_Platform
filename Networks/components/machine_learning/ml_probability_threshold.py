"""Arc 5's central threshold engine. Two modes, reused across almost
every MLX-5.x experience that involves a decision threshold:

    "flip"  - ONE fixed probability + a threshold slider. Demonstrates,
              concretely, that moving the threshold changes the
              predicted class WITHOUT changing the probability itself
              (MLX-5.3). Includes an explicit "did the probability
              change?" check.

    "sweep" - a full list of (probability, actual label) pairs + a
              threshold slider. Computes the confusion matrix and every
              derived metric (accuracy/precision/recall/F1/FPR/TPR)
              live from the actual scores - never fabricated - and can
              optionally render a full ROC curve (built by sweeping
              every distinct probability as its own threshold) with the
              current operating point marked, plus AUC via the
              trapezoidal rule. Reused for the precision/recall
              threshold experiment (MLX-5.5), the imbalance/ROC
              experiment (MLX-5.6), and the capstone's own threshold
              selection and ROC/AUC phases (MLX-5.7) - always the same
              engine, only the config data and which panels are shown
              change.

Config:
    instance_id: str
    mode: "flip" | "sweep"

    # mode "flip"
    probability: float
    label: str (optional, e.g. "Customer A")

    # mode "sweep"
    probabilities: [float, ...]
    actuals: [0/1, ...]
    default_threshold: float (default 0.5)
    show_roc: bool (default False)
    show_metrics: list[str] subset of
        ["accuracy","precision","recall","f1","fpr","tpr"] - which
        metric cards to show (default all but fpr/tpr)
    min_tries: int (default 3) - distinct thresholds required for completion
"""

from __future__ import annotations

from typing import Any

import plotly.graph_objects as go
import streamlit as st


def _state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("ml_probability_threshold_instances", {})
    return all_instances.setdefault(instance_id, {"tries": set(), "checked_flip": False})


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("ml_probability_threshold_instances", {}).get(instance_id, {})
    if state.get("_mode") == "flip":
        return bool(state.get("checked_flip")) and len(state.get("tries", set())) >= 2
    return len(state.get("tries", set())) >= state.get("_min_tries", 3)


def _confusion(probabilities: list[float], actuals: list[int], threshold: float) -> dict[str, int]:
    tp = tn = fp = fn = 0
    for p, a in zip(probabilities, actuals):
        pred = 1 if p >= threshold else 0
        if pred == 1 and a == 1:
            tp += 1
        elif pred == 0 and a == 0:
            tn += 1
        elif pred == 1 and a == 0:
            fp += 1
        else:
            fn += 1
    return {"tp": tp, "tn": tn, "fp": fp, "fn": fn}


def _metrics(c: dict[str, int]) -> dict[str, float]:
    tp, tn, fp, fn = c["tp"], c["tn"], c["fp"], c["fn"]
    total = tp + tn + fp + fn
    accuracy = (tp + tn) / total if total else 0.0
    precision = tp / (tp + fp) if (tp + fp) else 0.0
    recall = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) else 0.0
    fpr = fp / (fp + tn) if (fp + tn) else 0.0
    return {"accuracy": accuracy, "precision": precision, "recall": recall, "f1": f1, "fpr": fpr, "tpr": recall}


def _roc_points(probabilities: list[float], actuals: list[int]) -> list[tuple[float, float]]:
    thresholds = sorted(set(probabilities)) + [max(probabilities) + 0.01, min(probabilities) - 0.01]
    points = []
    for t in thresholds:
        c = _confusion(probabilities, actuals, t)
        m = _metrics(c)
        points.append((m["fpr"], m["tpr"]))
    return sorted(set(points))


def _auc(points: list[tuple[float, float]]) -> float:
    pts = sorted(points)
    area = 0.0
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        area += (x1 - x0) * (y0 + y1) / 2
    return area


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "flip")
    state = _state(instance_id)
    state["_mode"] = mode
    if mode == "flip":
        _render_flip(instance_id, state, config)
    else:
        _render_sweep(instance_id, state, config)


def _render_flip(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    probability = config.get("probability", 0.72)
    label = config.get("label", "This example")

    st.metric(f"{label}'s probability", f"{probability:.2f}")
    threshold = st.slider("Decision threshold", 0.0, 1.0, 0.5, step=0.05, key=f"{instance_id}_thresh")
    state["tries"].add(round(threshold, 2))

    predicted = "Positive" if probability >= threshold else "Negative"
    st.markdown(f"At threshold **{threshold:.2f}**: predicted class = **{predicted}**")

    changed = st.radio(
        "As you moved the threshold, did the underlying probability itself change?",
        ["No - only the decision rule changed", "Yes - the probability changed too"],
        key=f"{instance_id}_check", index=None,
    )
    if st.button("Check", key=f"{instance_id}_check_btn", disabled=changed is None):
        if changed and changed.startswith("No"):
            state["checked_flip"] = True
            st.rerun()
    if state.get("checked_flip"):
        st.success(f"Correct - the probability stayed {probability:.2f} the whole time. Only the threshold decided which side of the line it fell on.")

    if is_complete(instance_id):
        st.success("You've confirmed: the threshold changes the decision, never the probability itself.")


def _render_sweep(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    probabilities: list[float] = config.get("probabilities", [])
    actuals: list[int] = config.get("actuals", [])
    default_threshold = config.get("default_threshold", 0.5)
    show_roc = config.get("show_roc", False)
    show_metrics = config.get("show_metrics", ["accuracy", "precision", "recall", "f1"])
    min_tries = config.get("min_tries", 3)
    state["_min_tries"] = min_tries

    threshold = st.slider("Decision threshold", 0.0, 1.0, float(default_threshold), step=0.05, key=f"{instance_id}_t")
    state["tries"].add(round(threshold, 2))

    c = _confusion(probabilities, actuals, threshold)
    m = _metrics(c)

    st.markdown("##### Confusion matrix at this threshold")
    st.dataframe(
        {"": ["Actual Positive", "Actual Negative"], "Predicted Positive": [c["tp"], c["fp"]], "Predicted Negative": [c["fn"], c["tn"]]},
        width="stretch", hide_index=True,
    )

    labels = {"accuracy": "Accuracy", "precision": "Precision", "recall": "Recall", "f1": "F1", "fpr": "FPR", "tpr": "TPR (Recall)"}
    cols = st.columns(len(show_metrics))
    for col, key in zip(cols, show_metrics):
        col.metric(labels[key], f"{m[key]:.3f}")

    if show_roc:
        points = _roc_points(probabilities, actuals)
        auc = _auc(points)
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=[p[0] for p in points], y=[p[1] for p in points], mode="lines+markers", line=dict(color="#4C9AFF"), name="ROC"))
        fig.add_trace(go.Scatter(x=[0, 1], y=[0, 1], mode="lines", line=dict(color="gray", dash="dot"), name="random guessing"))
        fig.add_trace(go.Scatter(x=[m["fpr"]], y=[m["tpr"]], mode="markers", marker=dict(size=16, color="#E74C3C"), name="current threshold"))
        fig.update_layout(height=340, margin=dict(l=10, r=10, t=10, b=10), xaxis_title="False Positive Rate", yaxis_title="True Positive Rate (Recall)", xaxis=dict(range=[0, 1]), yaxis=dict(range=[0, 1]))
        st.plotly_chart(fig, width="stretch")
        st.metric("AUC", f"{auc:.3f}")

    if is_complete(instance_id):
        st.success(f"You've tried {len(state['tries'])} different thresholds and watched the metrics trade off against each other.")
