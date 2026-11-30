"""Arc 11's covariance/eigen lab (MLX-11.4) - the mathematical
centerpiece of the arc. Covariance, the covariance matrix, and
eigenvectors/eigenvalues are all computed for real (numpy), never
hand-typed into YAML as a "looks right" table.

Modes via config["mode"]:
    "covariance_pairs"   - three small (x, y) datasets with positive,
                           negative, and near-zero covariance; real
                           Cov(X,Y) shown next to each scatter, and a
                           real Pearson r for contrast (covariance is
                           scale-dependent; correlation is not).
    "covariance_matrix"  - one small dataset: shows the mean, the
                           centered values, and the resulting 2x2
                           covariance matrix, arithmetic included.
    "eigen_diagonal"     - the deliberately simple C = [[3,0],[0,1]]
                           case: real np.linalg.eigh output, so the
                           axis-aligned eigenvectors/eigenvalues are
                           visibly obvious.
    "eigen_overlay"      - a real correlated 2D dataset: real
                           covariance matrix (as a heatmap) plus its
                           real eigenvectors, scaled by their
                           eigenvalues, drawn directly on the data
                           cloud.
    "orthogonality"      - PC1 is fixed; the learner rotates a second
                           candidate direction and watches its real dot
                           product with PC1 approach zero only at the
                           perpendicular angle.

Config:
    instance_id: str
    mode: one of the above

    # "covariance_pairs"
    datasets: [{"label": str, "x": [...], "y": [...]}, ...]

    # "covariance_matrix"
    points: [[x, y], ...]
    feature_names: [str, str] (default ["X1", "X2"])

    # "eigen_diagonal"  (no extra config needed - fixed pedagogical matrix)

    # "eigen_overlay"
    points: [[x, y], ...]   (should be centered for a clean overlay)

    # "orthogonality"
    points: [[x, y], ...]
    angle_options: [int, ...] (default 0..170 step 10)
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np
import plotly.graph_objects as go
import streamlit as st


def _state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("ml_covariance_eigen_lab_instances", {})
    return all_instances.setdefault(instance_id, {"seen": set()})


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("ml_covariance_eigen_lab_instances", {}).get(instance_id, {})
    mode = state.get("_mode")
    if mode == "covariance_pairs":
        return len(state.get("seen", set())) >= state.get("_n", 999)
    if mode in ("covariance_matrix", "eigen_diagonal", "eigen_overlay"):
        return bool(state.get("viewed"))
    if mode == "orthogonality":
        return bool(state.get("found_perpendicular"))
    return False


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "covariance_pairs")
    state = _state(instance_id)
    state["_mode"] = mode
    if mode == "covariance_pairs":
        _render_covariance_pairs(instance_id, state, config)
    elif mode == "covariance_matrix":
        _render_covariance_matrix(instance_id, state, config)
    elif mode == "eigen_diagonal":
        _render_eigen_diagonal(instance_id, state, config)
    elif mode == "eigen_overlay":
        _render_eigen_overlay(instance_id, state, config)
    elif mode == "orthogonality":
        _render_orthogonality(instance_id, state, config)
    else:
        st.error(f"Unknown ml_covariance_eigen_lab mode: '{mode}'")


def _cov(x: np.ndarray, y: np.ndarray) -> float:
    n = len(x)
    return float(np.sum((x - x.mean()) * (y - y.mean())) / n)


def _pearson(x: np.ndarray, y: np.ndarray) -> float:
    denom = np.std(x) * np.std(y)
    return float(_cov(x, y) / denom) if denom else 0.0


def _render_covariance_pairs(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    datasets = config.get("datasets", [])
    state["_n"] = len(datasets)
    labels = [d["label"] for d in datasets]
    chosen = st.radio("Dataset:", labels, key=f"{instance_id}_pick")
    ds = datasets[labels.index(chosen)]
    state["seen"].add(chosen)

    x, y = np.array(ds["x"]), np.array(ds["y"])
    cov = _cov(x, y)
    r = _pearson(x, y)

    fig = go.Figure(go.Scatter(x=x, y=y, mode="markers", marker=dict(size=11, color="#4C9AFF")))
    fig.update_layout(height=320, margin=dict(l=10, r=10, t=10, b=10), xaxis_title=ds.get("x_label", "X"), yaxis_title=ds.get("y_label", "Y"))
    st.plotly_chart(fig, width="stretch")

    c1, c2 = st.columns(2)
    c1.metric("Cov(X, Y)", f"{cov:.2f}")
    c2.metric("Pearson r", f"{r:.2f}")
    st.caption("Covariance carries the units of X times Y and can be any size. Correlation rescales it to always fall between -1 and 1.")

    if is_complete(instance_id):
        st.success(f"You've inspected all {len(datasets)} covariance patterns and their standardized correlation.")


def _render_covariance_matrix(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    points = np.array(config.get("points", []))
    names = config.get("feature_names", ["X1", "X2"])
    mean = points.mean(axis=0)
    centered = points - mean
    cov = (centered.T @ centered) / len(points)

    st.markdown(f"**Data:** {points.tolist()}")
    st.markdown(f"**Mean:** μ = ({mean[0]:.2f}, {mean[1]:.2f})")
    st.markdown(f"**Centered values:** {np.round(centered, 2).tolist()}")

    st.markdown("**Covariance matrix** (C_ij = Cov(X_i, X_j)):")
    st.latex(
        r"C = \begin{bmatrix} %.3f & %.3f \\ %.3f & %.3f \end{bmatrix}"
        % (cov[0, 0], cov[0, 1], cov[1, 0], cov[1, 1])
    )
    c1, c2 = st.columns(2)
    c1.metric(f"Var({names[0]}) - diagonal", f"{cov[0,0]:.3f}")
    c2.metric(f"Cov({names[0]},{names[1]}) - off-diagonal", f"{cov[0,1]:.3f}")
    st.caption("The diagonal holds each feature's own variance; the off-diagonal holds the pairwise covariance (symmetric: Cov(X1,X2) = Cov(X2,X1)).")

    state["viewed"] = True
    if is_complete(instance_id):
        st.success("You've built a real covariance matrix from raw data, step by step.")


def _render_eigen_diagonal(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    C = np.array([[3.0, 0.0], [0.0, 1.0]])
    eigvals, eigvecs = np.linalg.eigh(C)
    order = np.argsort(eigvals)[::-1]
    eigvals, eigvecs = eigvals[order], eigvecs[:, order]

    st.latex(r"C = \begin{bmatrix} 3 & 0 \\ 0 & 1 \end{bmatrix}")
    st.markdown("Real `np.linalg.eigh(C)` output:")
    for i in range(2):
        st.markdown(f"- eigenvector {i+1} = ({eigvecs[0,i]:.0f}, {eigvecs[1,i]:.0f}),  eigenvalue λ{i+1} = {eigvals[i]:.0f}")

    fig = go.Figure()
    fig.add_trace(go.Scatter(x=[-eigvals[0], eigvals[0]], y=[0, 0], mode="lines", line=dict(color="#E74C3C", width=4), name=f"PC1 (λ={eigvals[0]:.0f})"))
    fig.add_trace(go.Scatter(x=[0, 0], y=[-eigvals[1], eigvals[1]], mode="lines", line=dict(color="#4C9AFF", width=4), name=f"PC2 (λ={eigvals[1]:.0f})"))
    fig.update_layout(height=340, margin=dict(l=10, r=10, t=10, b=10), yaxis=dict(scaleanchor="x"), title="Eigenvalue-scaled axes")
    st.plotly_chart(fig, width="stretch")
    st.caption("Because C is already diagonal, the x- and y-axes ARE the eigenvectors: no rotation needed. λ=3 along x means PC1 = x-axis; λ=1 along y means PC2 = y-axis.")

    state["viewed"] = True
    if is_complete(instance_id):
        st.success("You've verified the simplest possible eigen case by hand and against real numpy output.")


def _render_eigen_overlay(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    points = np.array(config.get("points", []))
    cov = np.cov(points.T)
    eigvals, eigvecs = np.linalg.eigh(cov)
    order = np.argsort(eigvals)[::-1]
    eigvals, eigvecs = eigvals[order], eigvecs[:, order]

    tab1, tab2 = st.tabs(["Data cloud + eigenvectors", "Covariance matrix heatmap"])
    with tab1:
        fig = go.Figure(go.Scatter(x=points[:, 0], y=points[:, 1], mode="markers", marker=dict(size=9, color="#4C9AFF"), name="data"))
        colors = ["#E74C3C", "#F39C12"]
        for i in range(2):
            vec = eigvecs[:, i] * math.sqrt(eigvals[i]) * 2
            fig.add_trace(go.Scatter(x=[-vec[0], vec[0]], y=[-vec[1], vec[1]], mode="lines", line=dict(color=colors[i], width=4), name=f"PC{i+1} (λ={eigvals[i]:.2f})"))
        fig.update_layout(height=420, margin=dict(l=10, r=10, t=10, b=10), yaxis=dict(scaleanchor="x"))
        st.plotly_chart(fig, width="stretch")
        st.caption("Each eigenvector points along one principal direction; its length here is scaled by sqrt(eigenvalue) so the longer arrow visibly carries more variance.")
    with tab2:
        fig2 = go.Figure(go.Heatmap(z=cov, x=["X1", "X2"], y=["X1", "X2"], colorscale="RdBu", zmid=0, text=np.round(cov, 3), texttemplate="%{text}"))
        fig2.update_layout(height=340, margin=dict(l=10, r=10, t=10, b=10))
        st.plotly_chart(fig2, width="stretch")

    c1, c2 = st.columns(2)
    c1.metric("λ1 (PC1)", f"{eigvals[0]:.3f}")
    c2.metric("λ2 (PC2)", f"{eigvals[1]:.3f}")
    st.caption("Note: flipping the sign of any eigenvector (w -> -w) describes the exact same axis - the sign itself carries no meaning.")

    state["viewed"] = True
    if is_complete(instance_id):
        st.success("You've seen real eigenvectors and eigenvalues overlaid on an actual correlated data cloud.")


def _render_orthogonality(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    points = np.array(config.get("points", []))
    angle_options = config.get("angle_options", list(range(0, 180, 10)))

    cov = np.cov(points.T)
    eigvals, eigvecs = np.linalg.eigh(cov)
    order = np.argsort(eigvals)[::-1]
    eigvals, eigvecs = eigvals[order], eigvecs[:, order]
    pc1 = eigvecs[:, 0]
    pc1_angle = math.degrees(math.atan2(pc1[1], pc1[0])) % 180

    angle = st.select_slider("Candidate second-direction angle (degrees)", options=angle_options, value=angle_options[0], key=f"{instance_id}_angle")
    theta = math.radians(angle)
    w2 = np.array([math.cos(theta), math.sin(theta)])
    dot = float(pc1 @ w2)

    fig = go.Figure(go.Scatter(x=points[:, 0], y=points[:, 1], mode="markers", marker=dict(size=8, color="#B0BEC5"), name="data"))
    extent = float(np.abs(points).max()) * 1.3 if len(points) else 3.0
    fig.add_trace(go.Scatter(x=[-extent * pc1[0], extent * pc1[0]], y=[-extent * pc1[1], extent * pc1[1]], mode="lines", line=dict(color="#E74C3C", width=4), name="PC1 (fixed)"))
    fig.add_trace(go.Scatter(x=[-extent * w2[0], extent * w2[0]], y=[-extent * w2[1], extent * w2[1]], mode="lines", line=dict(color="#4C9AFF", width=3, dash="dash"), name="your candidate"))
    fig.update_layout(height=400, margin=dict(l=10, r=10, t=10, b=10), yaxis=dict(scaleanchor="x"))
    st.plotly_chart(fig, width="stretch")

    st.metric("w1 · w2 (dot product)", f"{dot:.3f}")
    if abs(dot) < 0.05:
        state["found_perpendicular"] = True
        st.success(f"Dot product ~0: your candidate is (approximately) perpendicular to PC1, at ~{pc1_angle - 90:.0f}° or ~{pc1_angle + 90:.0f}°. This is PC2.")
    else:
        st.caption("Keep rotating - PC2 is the direction where this dot product hits (approximately) zero.")

    if is_complete(instance_id):
        st.success("You've found the orthogonal direction by watching the real dot product approach zero.")
