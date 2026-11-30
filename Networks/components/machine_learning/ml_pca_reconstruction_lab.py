"""Arc 11's reconstruction lab (MLX-11.6) - what is actually lost (and
not lost) when fewer principal components are kept. Every
reconstruction, error, and loading value is computed live via a real
PCA fit/inverse_transform, never hardcoded.

Modes via config["mode"]:
    "full_reconstruct"  - PCA with ALL components; reconstruction
                          should match the original almost exactly
                          (verified live, not asserted).
    "one_component"     - a 2D cloud, k=1: for each point, show the
                          original, its projection/reconstruction, and
                          the error vector between them.
    "compression_slider" - a multi-feature dataset; a "components
                          retained" slider drives live reconstruction
                          error AND cumulative explained variance
                          together, so the tradeoff is directly
                          visible.
    "loadings"           - PC1/PC2 loadings (components_) as a bar
                          chart per original feature, with an explicit
                          sign-ambiguity note.
    "failure_case"       - a real supervised dataset where a
                          LOW-variance feature carries the actual
                          predictive signal: compares a model on
                          original features vs. an aggressively
                          PCA-reduced representation.

Config:
    instance_id: str
    mode: one of the above

    # "full_reconstruct" / "compression_slider" / "loadings"
    feature_names: [str, ...]
    X: [[...], ...]

    # "one_component"
    points: [[x, y], ...]  (centered)

    # "failure_case"
    feature_names: [str, ...]
    X_train / y_train / X_test / y_test: [[...], ...] / [...]
    k_reduced: int (default 1)
"""

from __future__ import annotations

from typing import Any

import numpy as np
import plotly.graph_objects as go
import streamlit as st
from sklearn.decomposition import PCA
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler


def _state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("ml_pca_reconstruction_lab_instances", {})
    return all_instances.setdefault(instance_id, {"k_seen": set()})


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("ml_pca_reconstruction_lab_instances", {}).get(instance_id, {})
    mode = state.get("_mode")
    if mode == "full_reconstruct":
        return bool(state.get("viewed"))
    if mode == "one_component":
        return bool(state.get("viewed"))
    if mode == "compression_slider":
        return len(state.get("k_seen", set())) >= 3
    if mode == "loadings":
        return bool(state.get("viewed"))
    if mode == "failure_case":
        return bool(state.get("compared"))
    return False


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "full_reconstruct")
    state = _state(instance_id)
    state["_mode"] = mode
    if mode == "full_reconstruct":
        _render_full_reconstruct(instance_id, state, config)
    elif mode == "one_component":
        _render_one_component(instance_id, state, config)
    elif mode == "compression_slider":
        _render_compression_slider(instance_id, state, config)
    elif mode == "loadings":
        _render_loadings(instance_id, state, config)
    elif mode == "failure_case":
        _render_failure_case(instance_id, state, config)
    else:
        st.error(f"Unknown ml_pca_reconstruction_lab mode: '{mode}'")


def _render_full_reconstruct(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    X = np.array(config["X"])
    feature_names = config.get("feature_names", [f"X{i+1}" for i in range(X.shape[1])])
    pca = PCA(n_components=X.shape[1]).fit(X)
    Z = pca.transform(X)
    X_hat = pca.inverse_transform(Z)
    max_err = float(np.max(np.abs(X - X_hat)))

    st.code("pca = PCA(n_components=X.shape[1])\nZ = pca.fit_transform(X)\nX_hat = pca.inverse_transform(Z)", language="python")
    st.markdown(f"**Original row 0:** {np.round(X[0], 4).tolist()}")
    st.markdown(f"**Reconstructed row 0:** {np.round(X_hat[0], 4).tolist()}")
    st.metric("Max |original - reconstructed| across the whole dataset", f"{max_err:.2e}")
    st.caption("With every component retained, reconstruction matches the original up to floating-point precision - no information was discarded.")

    state["viewed"] = True
    if is_complete(instance_id):
        st.success("You've verified real full-component reconstruction is (numerically) lossless.")


def _render_one_component(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    points = np.array(config["points"])
    pca = PCA(n_components=1).fit(points)
    Z = pca.transform(points)
    X_hat = pca.inverse_transform(Z)
    errors = np.sum((points - X_hat) ** 2, axis=1)

    fig = go.Figure()
    fig.add_trace(go.Scatter(x=points[:, 0], y=points[:, 1], mode="markers", marker=dict(size=9, color="#4C9AFF"), name="original"))
    fig.add_trace(go.Scatter(x=X_hat[:, 0], y=X_hat[:, 1], mode="markers", marker=dict(size=8, color="#F39C12", symbol="diamond"), name="reconstructed (on PC1 line)"))
    for p, ph in zip(points, X_hat):
        fig.add_trace(go.Scatter(x=[p[0], ph[0]], y=[p[1], ph[1]], mode="lines", line=dict(color="#E74C3C", width=1), showlegend=False))
    fig.update_layout(height=420, margin=dict(l=10, r=10, t=10, b=10), yaxis=dict(scaleanchor="x"), title="Red segments = reconstruction error vectors")
    st.plotly_chart(fig, width="stretch")

    c1, c2 = st.columns(2)
    c1.metric("Mean squared reconstruction error", f"{errors.mean():.4f}")
    c2.metric("Largest single-point error", f"{errors.max():.4f}")
    st.caption("E = ||x - x_hat||² for each point - this measures distance from the ORIGINAL point, not a prediction target. It is not the same thing as a model's prediction error.")

    state["viewed"] = True
    if is_complete(instance_id):
        st.success("You've watched real 2D -> 1D reconstruction and its per-point error.")


def _render_compression_slider(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    X = np.array(config["X"])
    n_features = X.shape[1]
    pca_full = PCA(n_components=n_features).fit(X)

    k = st.slider("Components retained", 1, n_features, 1, key=f"{instance_id}_k")
    state["k_seen"].add(k)

    pca_k = PCA(n_components=k).fit(X)
    Z = pca_k.transform(X)
    X_hat = pca_k.inverse_transform(Z)
    err = float(np.mean(np.sum((X - X_hat) ** 2, axis=1)))
    cum_evr = float(np.sum(pca_full.explained_variance_ratio_[:k]))

    c1, c2, c3 = st.columns(3)
    c1.metric("Components", f"{k} / {n_features}")
    c2.metric("Mean reconstruction error", f"{err:.4f}")
    c3.metric("Cumulative explained variance", f"{cum_evr:.3f}")

    # show error-vs-k for all k up to current, so the monotonic trend is visible
    ks = list(range(1, n_features + 1))
    errs = []
    for kk in ks:
        pk = PCA(n_components=kk).fit(X)
        zk = pk.transform(X)
        xh = pk.inverse_transform(zk)
        errs.append(float(np.mean(np.sum((X - xh) ** 2, axis=1))))
    fig = go.Figure(go.Scatter(x=ks, y=errs, mode="lines+markers", line=dict(color="#E74C3C")))
    fig.add_vline(x=k, line_dash="dash", line_color="#4C9AFF")
    fig.update_layout(height=300, margin=dict(l=10, r=10, t=10, b=10), xaxis_title="Components retained", yaxis_title="Mean reconstruction error")
    st.plotly_chart(fig, width="stretch")
    st.caption("More components retained -> less compression, but reconstruction error never increases (real numbers, not asserted).")

    if is_complete(instance_id):
        st.success("You've explored the real compression / reconstruction-error tradeoff across component counts.")


def _render_loadings(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    X = np.array(config["X"])
    feature_names = config.get("feature_names", [f"X{i+1}" for i in range(X.shape[1])])
    pca = PCA(n_components=2).fit(X)

    col1, col2 = st.columns(2)
    with col1:
        fig1 = go.Figure(go.Bar(x=feature_names, y=pca.components_[0], marker_color="#4C9AFF"))
        fig1.update_layout(height=300, margin=dict(l=10, r=10, t=10, b=10), title="PC1 loadings")
        st.plotly_chart(fig1, width="stretch")
    with col2:
        fig2 = go.Figure(go.Bar(x=feature_names, y=pca.components_[1], marker_color="#F39C12"))
        fig2.update_layout(height=300, margin=dict(l=10, r=10, t=10, b=10), title="PC2 loadings")
        st.plotly_chart(fig2, width="stretch")

    st.caption(
        "A loading is how strongly an ORIGINAL variable contributes to this component - not a causal effect, and "
        "not a judgment of whether that feature is 'good' or 'bad'. Flipping every sign in a component (w -> -w) "
        "describes the exact same axis, so the sign of a loading alone is not meaningful."
    )
    state["viewed"] = True
    if is_complete(instance_id):
        st.success("You've inspected real component loadings and their correct interpretation.")


def _render_failure_case(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    X_train, y_train = np.array(config["X_train"]), np.array(config["y_train"])
    X_test, y_test = np.array(config["X_test"]), np.array(config["y_test"])
    k_reduced = config.get("k_reduced", 1)

    if st.button("Run the real comparison", key=f"{instance_id}_run"):
        sc = StandardScaler().fit(X_train)
        Xtr_s, Xte_s = sc.transform(X_train), sc.transform(X_test)

        m_orig = LogisticRegression(max_iter=2000).fit(Xtr_s, y_train)
        acc_orig = m_orig.score(Xte_s, y_test)

        pca = PCA(n_components=k_reduced).fit(Xtr_s)
        Ztr, Zte = pca.transform(Xtr_s), pca.transform(Xte_s)
        m_pca = LogisticRegression(max_iter=2000).fit(Ztr, y_train)
        acc_pca = m_pca.score(Zte, y_test)

        state["acc_orig"] = acc_orig
        state["acc_pca"] = acc_pca
        state["evr"] = float(pca.explained_variance_ratio_.sum())
        state["compared"] = True
        st.rerun()

    if state.get("compared"):
        c1, c2 = st.columns(2)
        c1.metric("Original features - test accuracy", f"{state['acc_orig']:.3f}")
        c2.metric(f"PCA (k={k_reduced}) - test accuracy", f"{state['acc_pca']:.3f}")
        st.metric(f"Variance kept by these {k_reduced} component(s)", f"{state['evr']*100:.1f}%")
        if state["acc_pca"] < state["acc_orig"]:
            st.warning(
                "PCA kept most of the dataset's VARIANCE but dropped a low-variance feature that actually carried "
                "the predictive signal - a direct, real demonstration that high variance does not automatically "
                "mean high predictive usefulness."
            )

    if is_complete(instance_id):
        st.success("You've run a real failure case where PCA's variance criterion discarded predictive signal.")
