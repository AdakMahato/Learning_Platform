"""Arc 11's geometric-foundations lab (MLX-11.1/11.2/11.3) - the
component that makes PCA's core idea ("project onto a direction, then
measure the spread") a live, manipulable picture rather than an
abstract formula. Every number shown is computed live from config-
supplied fixed data, never fabricated.

Modes via config["mode"]:
    "cloud_2d"          - a plain 2D scatter, for "how easy is this to
                          read?" framing.
    "cloud_3d"          - a rotatable/zoomable 3D scatter (plotly
                          Scatter3d gives free rotate/zoom/pan).
    "direction_variance" - THE centerpiece: an angle slider rotates a
                          unit direction through a centered 2D cloud;
                          every point's perpendicular projection is
                          drawn live, the projected coordinates and
                          their variance are recomputed on every
                          rerun, and a "snap to best" button reveals
                          the real variance-maximizing angle (found by
                          a real PCA fit, not hardcoded).
    "candidate_compare" - three fixed candidate directions (A/B/C); the
                          learner picks one THEN reveals each one's
                          real projected variance.
    "projection_calc"   - a single numeric worked example: given x and
                          w, show ||w||, the unit direction, and
                          z = x . w_unit, step by step.
    "centering"         - raw cloud -> subtract the mean -> centered
                          cloud, mean vector marked on both.
    "point_projection"  - point selector + angle slider: pick one point
                          from a small fixed set and watch ITS
                          projection update live as the direction
                          rotates (drives home that projection is a
                          per-point, per-direction operation).

Config:
    instance_id: str
    mode: one of the above

    # "cloud_2d" / "cloud_3d" / "centering"
    points: [[x, y], ...]                  ("cloud_2d"/"centering")
    points_3d: [[x, y, z], ...]             ("cloud_3d")
    x_label / y_label / z_label: str

    # "direction_variance"
    points: [[x, y], ...]  (should already be centered - i.e. mean ~ (0,0))
    angle_options: [int, ...] (default 0..170 step 10)

    # "candidate_compare"
    points: [[x, y], ...]
    candidates: [{"label": "A", "angle": 45}, ...]

    # "projection_calc"
    x: [x1, x2]
    w: [w1, w2]   (need not be unit length)

    # "point_projection"
    points: [{"label": str, "x": [x1, x2]}, ...]
    angle_options: [int, ...] (default 0..170 step 10)
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np
import plotly.graph_objects as go
import streamlit as st
from sklearn.decomposition import PCA


def _state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("ml_pca_geometry_lab_instances", {})
    return all_instances.setdefault(instance_id, {"angles_seen": set()})


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("ml_pca_geometry_lab_instances", {}).get(instance_id, {})
    mode = state.get("_mode")
    if mode in ("cloud_2d", "cloud_3d", "centering"):
        return bool(state.get("viewed"))
    if mode == "direction_variance":
        return len(state.get("angles_seen", set())) >= 3 and bool(state.get("snapped"))
    if mode == "candidate_compare":
        return bool(state.get("revealed"))
    if mode == "projection_calc":
        return bool(state.get("checked")) and state.get("correct", False)
    if mode == "point_projection":
        return len(state.get("angles_seen", set())) >= 3
    return False


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "cloud_2d")
    state = _state(instance_id)
    state["_mode"] = mode
    if mode == "cloud_2d":
        _render_cloud_2d(instance_id, state, config)
    elif mode == "cloud_3d":
        _render_cloud_3d(instance_id, state, config)
    elif mode == "direction_variance":
        _render_direction_variance(instance_id, state, config)
    elif mode == "candidate_compare":
        _render_candidate_compare(instance_id, state, config)
    elif mode == "projection_calc":
        _render_projection_calc(instance_id, state, config)
    elif mode == "centering":
        _render_centering(instance_id, state, config)
    elif mode == "point_projection":
        _render_point_projection(instance_id, state, config)
    else:
        st.error(f"Unknown ml_pca_geometry_lab mode: '{mode}'")


def _render_cloud_2d(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    points = np.array(config.get("points", []))
    fig = go.Figure(go.Scatter(x=points[:, 0], y=points[:, 1], mode="markers", marker=dict(size=10, color="#4C9AFF")))
    fig.update_layout(height=380, margin=dict(l=10, r=10, t=10, b=10), xaxis_title=config.get("x_label", "x1"), yaxis_title=config.get("y_label", "x2"))
    st.plotly_chart(fig, width="stretch")
    state["viewed"] = True
    if is_complete(instance_id):
        st.success("You've inspected the 2D cloud.")


def _render_cloud_3d(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    points = np.array(config.get("points_3d", []))
    fig = go.Figure(go.Scatter3d(x=points[:, 0], y=points[:, 1], z=points[:, 2], mode="markers", marker=dict(size=5, color="#4C9AFF")))
    fig.update_layout(
        height=460, margin=dict(l=0, r=0, t=10, b=0),
        scene=dict(xaxis_title=config.get("x_label", "x1"), yaxis_title=config.get("y_label", "x2"), zaxis_title=config.get("z_label", "x3")),
    )
    st.plotly_chart(fig, width="stretch")
    st.caption("Drag to rotate, scroll to zoom - this view supports full 3D inspection, unlike a flat scatter.")
    state["viewed"] = True
    if is_complete(instance_id):
        st.success("You've explored the 3D cloud from multiple angles.")


def _variance_at(points: np.ndarray, angle_deg: float) -> tuple[float, np.ndarray, np.ndarray]:
    theta = math.radians(angle_deg)
    w = np.array([math.cos(theta), math.sin(theta)])
    z = points @ w
    return float(np.var(z)), w, z


def _direction_figure(points: np.ndarray, w: np.ndarray, z: np.ndarray, show_projection_lines: bool = True) -> go.Figure:
    extent = float(np.abs(points).max()) * 1.3 if len(points) else 3.0
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=[-extent * w[0], extent * w[0]], y=[-extent * w[1], extent * w[1]], mode="lines", line=dict(color="#E74C3C", width=3), name="direction w"))
    if show_projection_lines:
        proj_points = np.outer(z, w)
        for p, pr in zip(points, proj_points):
            fig.add_trace(go.Scatter(x=[p[0], pr[0]], y=[p[1], pr[1]], mode="lines", line=dict(color="#B0BEC5", width=1, dash="dot"), showlegend=False))
        fig.add_trace(go.Scatter(x=proj_points[:, 0], y=proj_points[:, 1], mode="markers", marker=dict(size=7, color="#F39C12", symbol="diamond"), name="projections"))
    fig.add_trace(go.Scatter(x=points[:, 0], y=points[:, 1], mode="markers", marker=dict(size=10, color="#4C9AFF"), name="data"))
    fig.update_layout(height=420, margin=dict(l=10, r=10, t=10, b=10), xaxis_title="x1", yaxis_title="x2", yaxis=dict(scaleanchor="x"))
    return fig


def _render_direction_variance(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    points = np.array(config.get("points", []))
    angle_options = config.get("angle_options", list(range(0, 180, 10)))

    angle = st.select_slider("Direction angle (degrees)", options=angle_options, value=angle_options[0], key=f"{instance_id}_angle")
    state["angles_seen"].add(angle)

    var, w, z = _variance_at(points, angle)
    st.plotly_chart(_direction_figure(points, w, z), width="stretch")

    c1, c2, c3 = st.columns(3)
    c1.metric("w (unit direction)", f"({w[0]:.2f}, {w[1]:.2f})")
    c2.metric("Projected values (first 4)", str([round(v, 2) for v in z[:4]]))
    c3.metric("Var(z)", f"{var:.3f}")

    # rank among all angles visited this session
    visited = sorted(state["angles_seen"])
    variances = {a: _variance_at(points, a)[0] for a in visited}
    best_visited = max(variances, key=variances.get)
    st.caption(f"Best direction found so far (of the angles you've tried): {best_visited}° -> Var(z) = {variances[best_visited]:.3f}")

    if st.button("Snap to the true best direction", key=f"{instance_id}_snap"):
        pca = PCA(n_components=1).fit(points)
        true_angle = math.degrees(math.atan2(pca.components_[0][1], pca.components_[0][0])) % 180
        true_var = float(pca.explained_variance_[0])
        state["snapped"] = True
        state["true_angle"] = true_angle
        state["true_var"] = true_var
        st.rerun()

    if state.get("snapped"):
        st.success(
            f"The true variance-maximizing direction (found by real PCA, not a lookup table) sits at "
            f"~{state['true_angle']:.1f}°, with Var(z) = {state['true_var']:.3f}. "
            f"That is the first principal component."
        )

    if is_complete(instance_id):
        st.success("You've rotated the direction, watched variance respond, and located the true best direction.")


def _render_candidate_compare(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    points = np.array(config.get("points", []))
    candidates = config.get("candidates", [])

    labels = [c["label"] for c in candidates]
    guess = st.radio("Which direction captures the most spread when the data is projected onto it?", labels, key=f"{instance_id}_guess")
    state["guess"] = guess

    if st.button("Reveal real variances", key=f"{instance_id}_reveal"):
        state["revealed"] = True
        st.rerun()

    if state.get("revealed"):
        results = []
        for c in candidates:
            var, w, z = _variance_at(points, c["angle"])
            results.append((c["label"], var))
            with st.container(border=True):
                st.markdown(f"**Direction {c['label']}** ({c['angle']}°)")
                st.plotly_chart(_direction_figure(points, w, z), width="stretch")
                st.metric("Var(z)", f"{var:.3f}")
        best_label = max(results, key=lambda r: r[1])[0]
        correct = guess == best_label
        if correct:
            st.success(f"Correct - Direction {best_label} has the highest projected variance.")
        else:
            st.warning(f"Your guess was {guess}, but Direction {best_label} actually has the highest projected variance ({dict(results)[best_label]:.3f}).")

    if is_complete(instance_id):
        st.success("You've compared candidate directions against their real computed variances.")


def _render_projection_calc(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    x = np.array(config.get("x", [0, 0]))
    w_raw = np.array(config.get("w", [1, 0]))
    norm = float(np.linalg.norm(w_raw))
    w_unit = w_raw / norm if norm else w_raw

    st.markdown(f"**x** = ({x[0]}, {x[1]}),  **w** = ({w_raw[0]}, {w_raw[1]})")
    st.markdown(f"`||w|| = sqrt({w_raw[0]}² + {w_raw[1]}²) = sqrt({w_raw[0]**2} + {w_raw[1]**2}) = {norm:.4f}`")
    st.markdown(f"`w_unit = w / ||w|| = ({w_unit[0]:.4f}, {w_unit[1]:.4f})`")
    st.markdown(f"`z = x · w_unit = {x[0]}×{w_unit[0]:.4f} + {x[1]}×{w_unit[1]:.4f}`")

    z_true = float(x @ w_unit)
    fig = _direction_figure(np.array([x]), w_unit, np.array([z_true]))
    st.plotly_chart(fig, width="stretch")

    answer = st.number_input("z (the projected coordinate):", value=0.0, step=0.001, format="%.3f", key=f"{instance_id}_ans")
    if st.button("Check", key=f"{instance_id}_check"):
        state["checked"] = True
        state["correct"] = abs(answer - z_true) < 0.01
        st.rerun()

    if state.get("checked"):
        if state["correct"]:
            st.success(f"Correct - z = {z_true:.4f}.")
        else:
            st.error(f"Not quite - z = {z_true:.4f}. Recheck the substitution above.")

    if is_complete(instance_id):
        st.success("You've calculated a real projection by hand and matched it to the computer's answer.")


def _render_centering(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    points = np.array(config.get("points", []))
    mean = points.mean(axis=0)
    centered = points - mean

    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**Original cloud**")
        fig1 = go.Figure(go.Scatter(x=points[:, 0], y=points[:, 1], mode="markers", marker=dict(size=9, color="#4C9AFF")))
        fig1.add_trace(go.Scatter(x=[mean[0]], y=[mean[1]], mode="markers", marker=dict(size=16, color="#E74C3C", symbol="x"), name="mean"))
        fig1.update_layout(height=340, margin=dict(l=10, r=10, t=10, b=10))
        st.plotly_chart(fig1, width="stretch")
    with col2:
        st.markdown("**Centered cloud (mean subtracted)**")
        fig2 = go.Figure(go.Scatter(x=centered[:, 0], y=centered[:, 1], mode="markers", marker=dict(size=9, color="#27AE60")))
        fig2.add_trace(go.Scatter(x=[0], y=[0], mode="markers", marker=dict(size=16, color="#E74C3C", symbol="x"), name="origin"))
        fig2.update_layout(height=340, margin=dict(l=10, r=10, t=10, b=10))
        st.plotly_chart(fig2, width="stretch")

    st.metric("Mean vector μ", f"({mean[0]:.2f}, {mean[1]:.2f})")
    st.caption("The shape of the cloud is identical - only its position relative to the origin changed. PCA works on this centered shape.")
    state["viewed"] = True
    if is_complete(instance_id):
        st.success("You've watched centering shift the cloud to the origin without changing its shape.")


def _render_point_projection(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    points_cfg = config.get("points", [])
    angle_options = config.get("angle_options", list(range(0, 180, 10)))
    labels = [p["label"] for p in points_cfg]

    chosen = st.selectbox("Point:", labels, key=f"{instance_id}_point")
    x = np.array(points_cfg[labels.index(chosen)]["x"])
    angle = st.select_slider("Direction angle (degrees)", options=angle_options, value=angle_options[0], key=f"{instance_id}_angle")
    state["angles_seen"].add(angle)

    theta = math.radians(angle)
    w = np.array([math.cos(theta), math.sin(theta)])
    z = float(x @ w)

    fig = _direction_figure(np.array([x]), w, np.array([z]))
    st.plotly_chart(fig, width="stretch")
    st.metric("z = x · w", f"{z:.3f}")

    if is_complete(instance_id):
        st.success("You've watched one point's projection update as the direction rotates.")
