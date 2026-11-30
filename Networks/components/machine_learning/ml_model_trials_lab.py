"""Arc 13's Model Lab (MLX-13.4) - real experiments against the real
PulseMart train/val/test split (components.machine_learning._ml_arc13_data), logged to
the shared case's experiment log. The test set is never touched here
except in "final_test" mode, which itself refuses to run until the
learner explicitly confirms every prior decision is locked.

Modes via config["mode"]:
    "baseline"          - real majority-class baseline on the real target.
    "candidates"         - real fit of LogisticRegression / DecisionTree /
                          RandomForest / MLPClassifier on SAFE features;
                          shows train vs. validation only (never test).
    "tune"               - real hyperparameter sweep for one chosen
                          family (tree max_depth, forest n_estimators,
                          or MLP alpha), validation-only.
    "representation_test" - real PCA(k) + LogisticRegression vs. the
                          plain-feature baseline, validation-only.
    "cluster_check"      - real KMeans side-investigation: does the
                          discovered structure separate the outcome at
                          all? (Descriptive, not a substitute for the
                          supervised model.)
    "interpret"          - real coefficients / feature_importances_ /
                          confusion matrix for a chosen fitted family.
    "final_test"          - reveals the real, one-time locked test score
                          for the learner's chosen finalist - gated
                          behind an explicit "everything is locked"
                          confirmation.

Every run in "candidates"/"tune"/"representation_test"/"cluster_check"
appends one real entry to the shared experiment log.

Config:
    instance_id: str
    mode: one of the above
    use_leaky_field: bool (default False) - include the suspicious field
        (only meaningful if the learner's data policy kept it in)
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from sklearn.cluster import KMeans
from sklearn.compose import ColumnTransformer
from sklearn.decomposition import PCA
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import confusion_matrix, f1_score, roc_auc_score
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.tree import DecisionTreeClassifier

from components.machine_learning._ml_arc13_data import (
    CATEGORICAL, NUMERIC_SAFE, SUSPICIOUS_FIELD, TARGET,
    generate_pulsemart, get_case, get_splits, log_experiment,
)

_FAMILIES = {
    "Logistic Regression": lambda: LogisticRegression(max_iter=2000),
    "Decision Tree": lambda: DecisionTreeClassifier(max_depth=5, random_state=42),
    "Random Forest": lambda: RandomForestClassifier(n_estimators=200, max_depth=8, random_state=42),
    "Neural Network (MLP)": lambda: MLPClassifier(hidden_layer_sizes=(16, 8), max_iter=500, random_state=42, alpha=0.01),
}


def _build_xy(use_leaky: bool):
    df = generate_pulsemart()
    num_cols = list(NUMERIC_SAFE) + ([SUSPICIOUS_FIELD] if use_leaky else [])
    X = df[num_cols + list(CATEGORICAL)]
    y = df[TARGET].values
    return X, y, num_cols


def _make_pre(num_cols):
    return ColumnTransformer([
        ("num", Pipeline([("impute", SimpleImputer(strategy="median")), ("scale", StandardScaler())]), num_cols),
        ("cat", Pipeline([("impute", SimpleImputer(strategy="most_frequent")), ("onehot", OneHotEncoder(handle_unknown="ignore"))]), list(CATEGORICAL)),
    ])


def _fit_transform_split(use_leaky: bool = False):
    X, y, num_cols = _build_xy(use_leaky)
    train_idx, val_idx, test_idx = get_splits()
    pre = _make_pre(num_cols).fit(X.iloc[train_idx])
    Xtr = pre.transform(X.iloc[train_idx])
    Xval = pre.transform(X.iloc[val_idx])
    Xte = pre.transform(X.iloc[test_idx])
    ytr, yval, yte = y[train_idx], y[val_idx], y[test_idx]
    return pre, Xtr, ytr, Xval, yval, Xte, yte


def _state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("ml_model_trials_lab_instances", {})
    return all_instances.setdefault(instance_id, {})


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("ml_model_trials_lab_instances", {}).get(instance_id, {})
    mode = state.get("_mode")
    if mode == "baseline":
        return bool(state.get("viewed"))
    if mode == "candidates":
        return bool(state.get("ran"))
    if mode == "tune":
        return bool(state.get("ran"))
    if mode == "representation_test":
        return bool(state.get("ran"))
    if mode == "cluster_check":
        return bool(state.get("ran"))
    if mode == "interpret":
        return bool(state.get("viewed"))
    if mode == "final_test":
        return bool(state.get("revealed"))
    return False


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "baseline")
    state = _state(instance_id)
    state["_mode"] = mode
    case = get_case()
    use_leaky = config.get("use_leaky_field", False)
    if mode == "baseline":
        _render_baseline(instance_id, state)
    elif mode == "candidates":
        _render_candidates(instance_id, state, case, use_leaky)
    elif mode == "tune":
        _render_tune(instance_id, state, case)
    elif mode == "representation_test":
        _render_representation_test(instance_id, state, case)
    elif mode == "cluster_check":
        _render_cluster_check(instance_id, state, case)
    elif mode == "interpret":
        _render_interpret(instance_id, state)
    elif mode == "final_test":
        _render_final_test(instance_id, state, case)
    else:
        st.error(f"Unknown ml_model_trials_lab mode: '{mode}'")


def _render_baseline(instance_id: str, state: dict[str, Any]) -> None:
    df = generate_pulsemart()
    _, _, _ = get_splits()
    y = df[TARGET].values
    majority_rate = 1 - y.mean()
    st.markdown(f"Majority class (predict 'will not cancel' every time): **{majority_rate*100:.1f}% accuracy**.")
    st.caption("Any real model needs to beat this baseline meaningfully - and accuracy alone can be misleading under this kind of class imbalance (recall Arc 5).")
    state["viewed"] = True
    if is_complete(instance_id):
        st.success("You've established a real baseline to beat.")


def _render_candidates(instance_id: str, state: dict[str, Any], case: dict, use_leaky: bool) -> None:
    st.caption("Uses the SAFE feature set locked in the Data Room (or the leaky set, if that's what your data policy kept in).")
    if st.button("Run all four candidates", key=f"{instance_id}_run"):
        pre, Xtr, ytr, Xval, yval, Xte, yte = _fit_transform_split(use_leaky)
        results = []
        for name, make in _FAMILIES.items():
            model = make()
            model.fit(Xtr, ytr)
            train_auc = roc_auc_score(ytr, model.predict_proba(Xtr)[:, 1])
            val_auc = roc_auc_score(yval, model.predict_proba(Xval)[:, 1])
            val_f1 = f1_score(yval, model.predict(Xval))
            results.append({"model": name, "train AUC": round(train_auc, 3), "validation AUC": round(val_auc, 3), "validation F1": round(val_f1, 3)})
            log_experiment(case, hypothesis=f"{name} can predict cancellation from {'leaky' if use_leaky else 'safe'} features",
                            method=name, metric="ROC AUC / F1", validation="train/val split",
                            result=f"train AUC={train_auc:.3f}, val AUC={val_auc:.3f}", decision="under review")
        state["results"] = results
        state["ran"] = True
        st.rerun()

    if state.get("ran"):
        st.table(state["results"])
        best = max(state["results"], key=lambda r: r["validation AUC"])
        st.caption(f"Best on validation here: {best['model']} (AUC={best['validation AUC']}). Test remains locked.")

    if is_complete(instance_id):
        st.success("You've run a real, fair 4-model comparison on validation data only.")


def _render_tune(instance_id: str, state: dict[str, Any], case: dict) -> None:
    family = st.selectbox("Family to tune:", ["Decision Tree", "Random Forest", "Neural Network (MLP)"], key=f"{instance_id}_fam")
    pre, Xtr, ytr, Xval, yval, _, _ = _fit_transform_split(False)

    if family == "Decision Tree":
        options = [2, 3, 4, 5, 8, 12, None]
        labels = [str(o) if o else "None (unlimited)" for o in options]
    elif family == "Random Forest":
        options = [10, 50, 100, 200, 400]
        labels = [str(o) for o in options]
    else:
        options = [0.0001, 0.001, 0.01, 0.1, 1.0]
        labels = [str(o) for o in options]

    pick_label = st.select_slider("Value:", options=labels, key=f"{instance_id}_val")
    pick = options[labels.index(pick_label)]

    if st.button("Run this configuration", key=f"{instance_id}_run"):
        if family == "Decision Tree":
            model = DecisionTreeClassifier(max_depth=pick, random_state=42)
        elif family == "Random Forest":
            model = RandomForestClassifier(n_estimators=pick, max_depth=8, random_state=42)
        else:
            model = MLPClassifier(hidden_layer_sizes=(16, 8), max_iter=500, random_state=42, alpha=pick)
        model.fit(Xtr, ytr)
        train_auc = roc_auc_score(ytr, model.predict_proba(Xtr)[:, 1])
        val_auc = roc_auc_score(yval, model.predict_proba(Xval)[:, 1])
        state["train_auc"], state["val_auc"] = train_auc, val_auc
        log_experiment(case, hypothesis=f"{family} with parameter={pick_label} improves validation AUC",
                        method=f"{family} ({pick_label})", metric="ROC AUC", validation="train/val split",
                        result=f"train AUC={train_auc:.3f}, val AUC={val_auc:.3f}", decision="under review")
        state["ran"] = True
        st.rerun()

    if state.get("ran"):
        c1, c2 = st.columns(2)
        c1.metric("Train AUC", f"{state['train_auc']:.3f}")
        c2.metric("Validation AUC", f"{state['val_auc']:.3f}")
        if state["train_auc"] - state["val_auc"] > 0.2:
            st.warning("Large train/validation gap here - a real overfitting signature.")

    if is_complete(instance_id):
        st.success("You've run a real, validation-only hyperparameter experiment.")


def _render_representation_test(instance_id: str, state: dict[str, Any], case: dict) -> None:
    k = st.slider("PCA components", 2, 9, 5, key=f"{instance_id}_k")
    if st.button("Run PCA + Logistic Regression vs. plain features", key=f"{instance_id}_run"):
        pre, Xtr, ytr, Xval, yval, _, _ = _fit_transform_split(False)
        Xtr_d = Xtr.toarray() if hasattr(Xtr, "toarray") else Xtr
        Xval_d = Xval.toarray() if hasattr(Xval, "toarray") else Xval

        m_plain = LogisticRegression(max_iter=2000).fit(Xtr_d, ytr)
        auc_plain = roc_auc_score(yval, m_plain.predict_proba(Xval_d)[:, 1])

        pca = PCA(n_components=k).fit(Xtr_d)
        Ztr, Zval = pca.transform(Xtr_d), pca.transform(Xval_d)
        m_pca = LogisticRegression(max_iter=2000).fit(Ztr, ytr)
        auc_pca = roc_auc_score(yval, m_pca.predict_proba(Zval)[:, 1])

        state["auc_plain"], state["auc_pca"] = auc_plain, auc_pca
        state["cum_evr"] = float(np.sum(pca.explained_variance_ratio_))
        log_experiment(case, hypothesis=f"PCA({k}) representation improves or matches plain-feature validation AUC",
                        method=f"PCA({k}) + LogisticRegression", metric="ROC AUC", validation="train/val split",
                        result=f"plain AUC={auc_plain:.3f}, PCA AUC={auc_pca:.3f}",
                        decision="keep PCA" if auc_pca >= auc_plain else "reject PCA representation")
        state["ran"] = True
        st.rerun()

    if state.get("ran"):
        c1, c2, c3 = st.columns(3)
        c1.metric("Plain features - val AUC", f"{state['auc_plain']:.3f}")
        c2.metric(f"PCA({k}) - val AUC", f"{state['auc_pca']:.3f}")
        c3.metric(f"PCA({k}) cumulative EVR", f"{state['cum_evr']:.3f}")
        if state["auc_pca"] < state["auc_plain"]:
            st.caption("Retaining most of the variance did not translate into better prediction here - a real reminder that explained variance and predictive usefulness are different goals (Arc 11).")

    if is_complete(instance_id):
        st.success("You've run a real PCA-representation experiment against plain features.")


def _render_cluster_check(instance_id: str, state: dict[str, Any], case: dict) -> None:
    k = st.slider("Number of clusters (k)", 2, 6, 3, key=f"{instance_id}_k")
    if st.button("Run KMeans side investigation", key=f"{instance_id}_run"):
        pre, Xtr, ytr, _, _, _, _ = _fit_transform_split(False)
        Xtr_d = Xtr.toarray() if hasattr(Xtr, "toarray") else Xtr
        km = KMeans(n_clusters=k, random_state=42, n_init=10).fit(Xtr_d)
        df_res = pd.DataFrame({"cluster": km.labels_, "cancel": ytr})
        summary = df_res.groupby("cluster")["cancel"].agg(["mean", "count"]).reset_index()
        state["summary"] = summary.to_dict("records")
        spread = summary["mean"].max() - summary["mean"].min()
        log_experiment(case, hypothesis=f"KMeans(k={k}) clusters separate customers by cancellation rate",
                        method=f"KMeans(k={k})", metric="cancellation rate spread across clusters", validation="descriptive (training data)",
                        result=f"cluster cancellation rates range over {spread:.3f}",
                        decision="clusters show some separation, but this is descriptive, not a predictive model" if spread > 0.05 else "clusters do not meaningfully separate the outcome")
        state["ran"] = True
        st.rerun()

    if state.get("ran"):
        st.table([{"cluster": int(r["cluster"]), "cancellation rate": round(r["mean"], 3), "size": int(r["count"])} for r in state["summary"]])
        st.caption("Clustering never sees the target - any separation shown here is a descriptive side-finding, not evidence that clustering should REPLACE a supervised model for this question.")

    if is_complete(instance_id):
        st.success("You've run a real unsupervised side-investigation and interpreted it correctly.")


def _render_interpret(instance_id: str, state: dict[str, Any]) -> None:
    family = st.selectbox("Model to interpret:", ["Logistic Regression", "Decision Tree", "Random Forest"], key=f"{instance_id}_fam")
    pre, Xtr, ytr, Xval, yval, _, _ = _fit_transform_split(False)
    feature_names = pre.get_feature_names_out()
    model = _FAMILIES[family]()
    model.fit(Xtr, ytr)
    pred = model.predict(Xval)

    if family == "Logistic Regression":
        coefs = model.coef_[0]
        order = np.argsort(np.abs(coefs))[::-1][:8]
        fig = go.Figure(go.Bar(x=[feature_names[i] for i in order], y=[coefs[i] for i in order], marker_color="#4C9AFF"))
        fig.update_layout(height=320, margin=dict(l=10, r=10, t=10, b=10), yaxis_title="coefficient")
        st.plotly_chart(fig, width="stretch")
        st.caption("Larger |coefficient| = stronger association with cancellation in this model, holding other inputs fixed - not proof of a causal effect.")
    else:
        imp = model.feature_importances_
        order = np.argsort(imp)[::-1][:8]
        fig = go.Figure(go.Bar(x=[feature_names[i] for i in order], y=[imp[i] for i in order], marker_color="#27AE60"))
        fig.update_layout(height=320, margin=dict(l=10, r=10, t=10, b=10), yaxis_title="importance")
        st.plotly_chart(fig, width="stretch")
        st.caption("Importance reflects how much this feature reduced impurity across splits - not a causal claim.")

    cm = confusion_matrix(yval, pred)
    st.markdown("**Validation confusion matrix:**")
    st.table([{"": "actual 0", "pred 0": cm[0, 0], "pred 1": cm[0, 1]}, {"": "actual 1", "pred 0": cm[1, 0], "pred 1": cm[1, 1]}])

    state["viewed"] = True
    if is_complete(instance_id):
        st.success("You've interpreted a real fitted model's coefficients/importances and confusion matrix.")


def _render_final_test(instance_id: str, state: dict[str, Any], case: dict) -> None:
    st.warning("This reveals the LOCKED test result. Only do this once every decision (framing, data policy, model family, hyperparameters) is final.")
    family = st.selectbox("Finalist model:", list(_FAMILIES.keys()), key=f"{instance_id}_fam")
    confirm = st.checkbox("I confirm every decision above is locked and I am ready for the one-time test reveal.", key=f"{instance_id}_confirm")

    if st.button("Reveal locked test result", key=f"{instance_id}_run", disabled=not confirm or state.get("revealed", False)):
        pre, Xtr, ytr, Xval, yval, Xte, yte = _fit_transform_split(False)
        model = _FAMILIES[family]()
        model.fit(Xtr, ytr)
        test_auc = roc_auc_score(yte, model.predict_proba(Xte)[:, 1])
        test_f1 = f1_score(yte, model.predict(Xte))
        state["test_auc"], state["test_f1"], state["family"] = test_auc, test_f1, family
        case["models"]["final_test_auc"] = f"{family}: test AUC={test_auc:.3f}, test F1={test_f1:.3f}"
        state["revealed"] = True
        st.rerun()

    if state.get("revealed"):
        c1, c2 = st.columns(2)
        c1.metric(f"{state['family']} - TEST AUC", f"{state['test_auc']:.3f}")
        c2.metric(f"{state['family']} - TEST F1", f"{state['test_f1']:.3f}")
        st.caption("This number is now spent - it should inform your final recommendation, not trigger another round of tuning.")

    if is_complete(instance_id):
        st.success("You've revealed the real, one-time locked test result.")
