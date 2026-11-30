"""Arc 11's explained-variance lab (MLX-11.5) - real PCA fits driving a
scree plot, a component-count slider, and a raw-vs-standardized
comparison. Nothing here is a pre-baked percentage table.

Modes via config["mode"]:
    "scree"                  - real PCA on a fixed multi-feature
                               dataset; a per-component explained-
                               variance bar chart plus the cumulative
                               explained-variance line, together.
    "component_slider"       - a "components retained" slider updates,
                               live, from a real PCA fit: dimensions
                               kept, explained variance, cumulative
                               explained variance, and a compression
                               ratio (never phrased as "% information
                               removed").
    "standardization_compare" - the same dataset, PCA'd with and
                               without StandardScaler first, side by
                               side, so scale-domination becomes
                               visually obvious.

Config:
    instance_id: str
    mode: one of the above
    feature_names: [str, ...]
    X: [[...], ...]   (real fixed data, unscaled)
"""

from __future__ import annotations

from typing import Any

import numpy as np
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st
from sklearn.decomposition import PCA
from sklearn.preprocessing import StandardScaler


def _state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("ml_pca_variance_lab_instances", {})
    return all_instances.setdefault(instance_id, {"k_seen": set()})


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("ml_pca_variance_lab_instances", {}).get(instance_id, {})
    mode = state.get("_mode")
    if mode == "scree":
        return bool(state.get("viewed"))
    if mode == "component_slider":
        return len(state.get("k_seen", set())) >= 3
    if mode == "standardization_compare":
        return bool(state.get("viewed"))
    return False


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "scree")
    state = _state(instance_id)
    state["_mode"] = mode
    if mode == "scree":
        _render_scree(instance_id, state, config)
    elif mode == "component_slider":
        _render_component_slider(instance_id, state, config)
    elif mode == "standardization_compare":
        _render_standardization_compare(instance_id, state, config)
    else:
        st.error(f"Unknown ml_pca_variance_lab mode: '{mode}'")


def _render_scree(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    X = np.array(config["X"])
    pca = PCA(n_components=X.shape[1]).fit(X)
    ratios = pca.explained_variance_ratio_
    cum = np.cumsum(ratios)
    comps = list(range(1, len(ratios) + 1))

    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_trace(go.Bar(x=comps, y=ratios, name="Explained variance ratio", marker_color="#4C9AFF"), secondary_y=False)
    fig.add_trace(go.Scatter(x=comps, y=cum, name="Cumulative explained variance", mode="lines+markers", line=dict(color="#E74C3C")), secondary_y=True)
    fig.update_layout(height=380, margin=dict(l=10, r=10, t=10, b=10), xaxis_title="Component number")
    fig.update_yaxes(title_text="Explained variance ratio", secondary_y=False, range=[0, 1])
    fig.update_yaxes(title_text="Cumulative explained variance", secondary_y=True, range=[0, 1.05])
    st.plotly_chart(fig, width="stretch")

    st.markdown("**Real values:** " + ", ".join(f"PC{i+1}={r:.3f}" for i, r in enumerate(ratios)))
    st.markdown("**Cumulative:** " + ", ".join(f"{c:.3f}" for c in cum))

    state["viewed"] = True
    if is_complete(instance_id):
        st.success("You've read a real scree plot and its cumulative explained-variance curve.")


def _render_component_slider(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    X = np.array(config["X"])
    n_features = X.shape[1]
    pca = PCA(n_components=n_features).fit(X)

    k = st.slider("Number of components retained", 1, n_features, 1, key=f"{instance_id}_k")
    state["k_seen"].add(k)

    ratios = pca.explained_variance_ratio_
    cum_k = float(np.sum(ratios[:k]))
    compression = f"{n_features} -> {k}"

    c1, c2, c3 = st.columns(3)
    c1.metric("Dimensions", compression)
    c2.metric("Explained variance (this k)", f"{cum_k:.3f}")
    c3.metric("Compression ratio", f"{k/n_features:.2f}× of original width")

    fig = go.Figure(go.Bar(x=[f"PC{i+1}" for i in range(n_features)], y=ratios, marker_color=["#4C9AFF" if i < k else "#CFD8DC" for i in range(n_features)]))
    fig.update_layout(height=300, margin=dict(l=10, r=10, t=10, b=10), yaxis_title="Explained variance ratio")
    st.plotly_chart(fig, width="stretch")
    st.caption(f"Retaining {k} of {n_features} components keeps {cum_k*100:.1f}% of the variance captured by this dataset's directions - not necessarily {cum_k*100:.1f}% of everything that matters for a target.")

    if is_complete(instance_id):
        st.success("You've explored how retained components trade off against explained variance.")


def _render_standardization_compare(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    X = np.array(config["X"])
    feature_names = config.get("feature_names", [f"X{i+1}" for i in range(X.shape[1])])

    pca_raw = PCA(n_components=X.shape[1]).fit(X)
    X_std = StandardScaler().fit_transform(X)
    pca_std = PCA(n_components=X.shape[1]).fit(X_std)

    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**Without standardization**")
        fig1 = go.Figure(go.Bar(x=[f"PC{i+1}" for i in range(len(pca_raw.explained_variance_ratio_))], y=pca_raw.explained_variance_ratio_, marker_color="#E74C3C"))
        fig1.update_layout(height=300, margin=dict(l=10, r=10, t=10, b=10), yaxis_title="Explained variance ratio", yaxis_range=[0, 1])
        st.plotly_chart(fig1, width="stretch")
        st.markdown(f"PC1 explains **{pca_raw.explained_variance_ratio_[0]*100:.1f}%**")
    with col2:
        st.markdown("**With StandardScaler first**")
        fig2 = go.Figure(go.Bar(x=[f"PC{i+1}" for i in range(len(pca_std.explained_variance_ratio_))], y=pca_std.explained_variance_ratio_, marker_color="#27AE60"))
        fig2.update_layout(height=300, margin=dict(l=10, r=10, t=10, b=10), yaxis_title="Explained variance ratio", yaxis_range=[0, 1])
        st.plotly_chart(fig2, width="stretch")
        st.markdown(f"PC1 explains **{pca_std.explained_variance_ratio_[0]*100:.1f}%**")

    raw_std_vals = X.std(axis=0)
    st.markdown("**Raw feature scales:** " + ", ".join(f"{n}: std={s:.1f}" for n, s in zip(feature_names, raw_std_vals)))
    st.caption(
        "Without standardization, PCA's variance criterion is dominated by whichever feature happens to have the "
        "largest numeric scale - not necessarily the most informative one. Standardizing first puts every feature "
        "on a comparable footing before variance is measured."
    )

    state["viewed"] = True
    if is_complete(instance_id):
        st.success("You've compared real PCA results with and without standardization on the same data.")
