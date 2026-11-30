"""Arc 11's PCA-meets-ML lab (MLX-11.4 code intro, MLX-11.7 capstone
phases) - real sklearn PCA/Pipeline/GridSearchCV execution against
config-supplied fixed data. This is deliberately the file that carries
Arc 11's "computer implementation as a natural consequence of the
math" moment and the capstone's leakage-safe workflow.

Modes via config["mode"]:
    "fit_inspect"      - real PCA(n_components=...).fit_transform(X);
                         inspect components_, explained_variance_,
                         explained_variance_ratio_ with plain-language
                         explanations attached to each.
    "leakage_compare"  - side-by-side: (bad) fit scaler+PCA on ALL data
                         before splitting vs (good) fit only on the
                         training split, transform val/test - shown as
                         real code + a real, visible difference in
                         what got averaged into the learned transform.
    "pipeline_search"  - a real Pipeline(scale, pca, model) wrapped in
                         GridSearchCV over pca__n_components; the test
                         set stays locked (a separate "Reveal test
                         score" button) until the search is done.
    "downstream_compare" - original-feature model vs PCA-representation
                         model, both real fits, validation scores side
                         by side.
    "components_vs_performance" - for a range of k, plot BOTH
                         cumulative explained variance and real
                         downstream validation performance against
                         k on the same x-axis, so their divergence is
                         visible.

Config:
    instance_id: str
    mode: one of the above

    # "fit_inspect"
    feature_names: [str, ...]
    X: [[...], ...]
    n_components: int

    # "leakage_compare" / "pipeline_search" / "downstream_compare" / "components_vs_performance"
    X_train / y_train / X_val / y_val: [[...], ...] / [...]
    X_test / y_test: [[...], ...] / [...]   (optional, kept locked until revealed)
    param_grid: {"pca__n_components": [...]}   ("pipeline_search")
    k_options: [int, ...]                      ("components_vs_performance")
"""

from __future__ import annotations

from typing import Any

import numpy as np
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st
from sklearn.decomposition import PCA
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GridSearchCV
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler


def _state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("ml_pca_pipeline_lab_instances", {})
    return all_instances.setdefault(instance_id, {})


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("ml_pca_pipeline_lab_instances", {}).get(instance_id, {})
    mode = state.get("_mode")
    if mode == "fit_inspect":
        return bool(state.get("viewed"))
    if mode == "leakage_compare":
        return bool(state.get("compared"))
    if mode == "pipeline_search":
        return bool(state.get("searched"))
    if mode == "downstream_compare":
        return bool(state.get("compared"))
    if mode == "components_vs_performance":
        return bool(state.get("viewed"))
    return False


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "fit_inspect")
    state = _state(instance_id)
    state["_mode"] = mode
    if mode == "fit_inspect":
        _render_fit_inspect(instance_id, state, config)
    elif mode == "leakage_compare":
        _render_leakage_compare(instance_id, state, config)
    elif mode == "pipeline_search":
        _render_pipeline_search(instance_id, state, config)
    elif mode == "downstream_compare":
        _render_downstream_compare(instance_id, state, config)
    elif mode == "components_vs_performance":
        _render_components_vs_performance(instance_id, state, config)
    else:
        st.error(f"Unknown ml_pca_pipeline_lab mode: '{mode}'")


def _render_fit_inspect(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    X = np.array(config["X"])
    feature_names = config.get("feature_names", [f"X{i+1}" for i in range(X.shape[1])])
    n_components = config.get("n_components", 2)

    st.code(
        "from sklearn.decomposition import PCA\n\n"
        f"pca = PCA(n_components={n_components})\n"
        "X_pca = pca.fit_transform(X)",
        language="python",
    )

    pca = PCA(n_components=n_components).fit(X)
    X_pca = pca.transform(X)

    st.markdown(f"**X_pca.shape:** {X_pca.shape} (started from {X.shape[1]} original columns)")
    st.markdown(f"**X_pca[0]:** {np.round(X_pca[0], 4).tolist()}")

    with st.expander("pca.components_ - the directions themselves"):
        for i, comp in enumerate(pca.components_):
            st.markdown(f"PC{i+1}: " + ", ".join(f"{n}={v:.3f}" for n, v in zip(feature_names, comp)))
        st.caption("Each row is a unit-length direction in the ORIGINAL feature space - a linear combination of the original (standardized/centered) features.")

    with st.expander("pca.explained_variance_ - raw variance captured"):
        st.markdown(", ".join(f"PC{i+1}={v:.3f}" for i, v in enumerate(pca.explained_variance_)))
        st.caption("These are the eigenvalues of the covariance matrix - larger means that direction captures more spread.")

    with st.expander("pca.explained_variance_ratio_ - as a fraction of total"):
        st.markdown(", ".join(f"PC{i+1}={v:.3f}" for i, v in enumerate(pca.explained_variance_ratio_)))
        st.caption(f"Sums to {pca.explained_variance_ratio_.sum():.3f} across the {n_components} retained component(s).")

    state["viewed"] = True
    if is_complete(instance_id):
        st.success("You've inspected real PCA output - not as unexplained arrays, but as concrete quantities you already understand.")


def _render_leakage_compare(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    X_train, X_val = np.array(config["X_train"]), np.array(config["X_val"])
    X_all = np.vstack([X_train, X_val])

    st.markdown("**Bad: fit scaler + PCA on everything, THEN split**")
    st.code(
        "scaler = StandardScaler().fit(X_all)      # sees validation rows too\n"
        "pca = PCA(n_components=2).fit(scaler.transform(X_all))\n"
        "# ... split happens only now",
        language="python",
    )
    st.markdown("**Good: split FIRST, fit only on training**")
    st.code(
        "X_train, X_val = train_test_split(X, ...)\n"
        "scaler = StandardScaler().fit(X_train)     # training rows only\n"
        "pca = PCA(n_components=2).fit(scaler.transform(X_train))\n"
        "X_val_pca = pca.transform(scaler.transform(X_val))  # val only ever TRANSFORMED",
        language="python",
    )

    if st.button("Show the real difference in what gets learned", key=f"{instance_id}_run"):
        mean_bad = StandardScaler().fit(X_all).mean_
        mean_good = StandardScaler().fit(X_train).mean_
        state["mean_bad"] = np.round(mean_bad, 3).tolist()
        state["mean_good"] = np.round(mean_good, 3).tolist()
        state["compared"] = True
        st.rerun()

    if state.get("compared"):
        c1, c2 = st.columns(2)
        c1.metric("Scaler mean_ (leaky - fit on all data)", str(state["mean_bad"]))
        c2.metric("Scaler mean_ (safe - fit on train only)", str(state["mean_good"]))
        st.caption(
            "The 'leaky' mean_ is quietly influenced by validation rows - a small effect here, but the same "
            "principle scales to real leakage in production: any statistic the pipeline learns (mean, std, "
            "principal directions) must come from training data only."
        )

    if is_complete(instance_id):
        st.success("You've compared leaky vs. leakage-safe PCA preprocessing using real fitted statistics.")


def _render_pipeline_search(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    X_train, y_train = np.array(config["X_train"]), np.array(config["y_train"])
    param_grid = config.get("param_grid", {"pca__n_components": [2, 4, 6]})
    cv = config.get("cv", 4)

    st.code(
        "from sklearn.pipeline import Pipeline\n"
        "from sklearn.preprocessing import StandardScaler\n"
        "from sklearn.decomposition import PCA\n"
        "from sklearn.linear_model import LogisticRegression\n\n"
        "pipeline = Pipeline(steps=[\n"
        "    (\"scale\", StandardScaler()),\n"
        "    (\"pca\", PCA()),\n"
        "    (\"model\", LogisticRegression(max_iter=1000)),\n"
        "])\n\n"
        f"param_grid = {param_grid}\n"
        f"search = GridSearchCV(pipeline, param_grid, cv={cv})\n"
        "search.fit(X_train, y_train)   # test set never appears here",
        language="python",
    )
    st.caption("`pca__n_components` means: the parameter `n_components` belongs to the step named `\"pca\"` - the same naming convention Arc 10 used for `model__C`.")

    if st.button("Run the real pipeline search", key=f"{instance_id}_run"):
        pipe = Pipeline([("scale", StandardScaler()), ("pca", PCA()), ("model", LogisticRegression(max_iter=2000))])
        search = GridSearchCV(pipe, param_grid, cv=cv, scoring="accuracy")
        search.fit(X_train, y_train)
        state["best_params_"] = search.best_params_
        state["best_score_"] = search.best_score_
        state["_search_pipe"] = None
        state["best_k"] = search.best_params_["pca__n_components"]
        state["searched"] = True
        st.rerun()

    if state.get("searched"):
        c1, c2 = st.columns(2)
        c1.metric("best_params_", str(state["best_params_"]))
        c2.metric("best_score_ (CV)", f"{state['best_score_']:.3f}")
        st.caption("PCA's component count is now a hyperparameter, chosen by cross-validation exactly like Arc 10's max_depth or alpha - never by peeking at test.")

        if "X_test" in config:
            if not state.get("test_revealed"):
                if st.button("Reveal locked test score (only after the search is finalized)", key=f"{instance_id}_reveal"):
                    pipe = Pipeline([("scale", StandardScaler()), ("pca", PCA(n_components=state["best_k"])), ("model", LogisticRegression(max_iter=2000))])
                    pipe.fit(X_train, y_train)
                    state["test_score"] = pipe.score(np.array(config["X_test"]), np.array(config["y_test"]))
                    state["test_revealed"] = True
                    st.rerun()
            else:
                st.metric("Final test accuracy (revealed once)", f"{state['test_score']:.3f}")

    if is_complete(instance_id):
        st.success("You've searched PCA's component count as a real hyperparameter, inside a leakage-safe pipeline.")


def _render_downstream_compare(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    X_train, y_train = np.array(config["X_train"]), np.array(config["y_train"])
    X_val, y_val = np.array(config["X_val"]), np.array(config["y_val"])
    n_components = config.get("n_components", 2)

    if st.button("Fit both real models", key=f"{instance_id}_run"):
        sc = StandardScaler().fit(X_train)
        Xtr_s, Xval_s = sc.transform(X_train), sc.transform(X_val)

        m_orig = LogisticRegression(max_iter=2000).fit(Xtr_s, y_train)
        acc_orig = m_orig.score(Xval_s, y_val)

        pca = PCA(n_components=n_components).fit(Xtr_s)
        Ztr, Zval = pca.transform(Xtr_s), pca.transform(Xval_s)
        m_pca = LogisticRegression(max_iter=2000).fit(Ztr, y_train)
        acc_pca = m_pca.score(Zval, y_val)

        state["acc_orig"] = acc_orig
        state["acc_pca"] = acc_pca
        state["compared"] = True
        st.rerun()

    if state.get("compared"):
        c1, c2 = st.columns(2)
        c1.metric(f"Original features ({X_train.shape[1]}D) - validation", f"{state['acc_orig']:.3f}")
        c2.metric(f"PCA representation ({n_components}D) - validation", f"{state['acc_pca']:.3f}")
        diff = state["acc_pca"] - state["acc_orig"]
        if diff > 0.005:
            st.info(f"PCA's {n_components}D representation validated {diff:+.3f} vs. the original features here.")
        elif diff < -0.005:
            st.warning(f"PCA's {n_components}D representation validated {diff:+.3f} vs. the original features - dimensionality reduction did NOT help this time.")
        else:
            st.caption("Essentially no difference - PCA neither helped nor hurt this particular comparison.")

    if is_complete(instance_id):
        st.success("You've compared original-feature and PCA-representation models using real validation scores.")


def _render_components_vs_performance(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    X_train, y_train = np.array(config["X_train"]), np.array(config["y_train"])
    X_val, y_val = np.array(config["X_val"]), np.array(config["y_val"])
    k_options = config.get("k_options", list(range(1, X_train.shape[1] + 1)))

    sc = StandardScaler().fit(X_train)
    Xtr_s, Xval_s = sc.transform(X_train), sc.transform(X_val)
    pca_full = PCA(n_components=X_train.shape[1]).fit(Xtr_s)

    cum_evrs, accs = [], []
    for k in k_options:
        pca_k = PCA(n_components=k).fit(Xtr_s)
        Ztr, Zval = pca_k.transform(Xtr_s), pca_k.transform(Xval_s)
        m = LogisticRegression(max_iter=2000).fit(Ztr, y_train)
        accs.append(m.score(Zval, y_val))
        cum_evrs.append(float(np.sum(pca_full.explained_variance_ratio_[:k])))

    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_trace(go.Scatter(x=k_options, y=cum_evrs, name="Cumulative explained variance", mode="lines+markers", line=dict(color="#4C9AFF")), secondary_y=False)
    fig.add_trace(go.Scatter(x=k_options, y=accs, name="Validation accuracy (downstream model)", mode="lines+markers", line=dict(color="#E74C3C")), secondary_y=True)
    fig.update_layout(height=380, margin=dict(l=10, r=10, t=10, b=10), xaxis_title="Components retained (k)")
    fig.update_yaxes(title_text="Cumulative explained variance", secondary_y=False, range=[0, 1.05])
    fig.update_yaxes(title_text="Validation accuracy", secondary_y=True)
    st.plotly_chart(fig, width="stretch")
    st.caption(
        "Explained variance climbs smoothly and predictably with k. Validation accuracy does not have to follow "
        "the same shape - maximizing variance and maximizing predictive performance are different optimization "
        "goals, and this chart is real evidence of that, not an assertion."
    )

    state["viewed"] = True
    if is_complete(instance_id):
        st.success("You've compared explained variance and real downstream performance across component counts.")
