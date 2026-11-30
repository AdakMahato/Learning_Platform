"""Arc 13's audit/diagnosis lab, covering MLX-13.5 (The Hidden Trap) and
MLX-13.6 (When the Model Breaks). Every comparison is a real refit
against the real PulseMart data - branching is driven by what the
learner actually recorded earlier in the case, not a fixed script.

Modes via config["mode"]:
    "audit_alert"    - real leaky-vs-safe model comparison (branches its
                      framing on whether the learner's data policy kept
                      the suspicious field).
    "rollback_rerun" - real refit excluding the suspicious field,
                      showing the before/after the audit produced.
    "failure_report" - presents a real, unfamiliar failure: an
                      unrestricted decision tree's dramatic train/val
                      gap (never shown to the learner before this
                      stage).
    "intervention"   - learner predicts an intervention's effect, then
                      it is actually run; at least one real intervention
                      (dropping a near-noise feature) genuinely fails to
                      help, by construction of the data.

Config:
    instance_id: str
    mode: one of the above
    intervention_options: [str,...]  ("intervention" only)
"""

from __future__ import annotations

from typing import Any

import numpy as np
import streamlit as st
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.tree import DecisionTreeClassifier

from components.machine_learning._ml_arc13_data import (
    CATEGORICAL, NUMERIC_SAFE, SUSPICIOUS_FIELD, TARGET,
    generate_pulsemart, get_case, get_splits, log_experiment,
)


def _make_pre(num_cols):
    return ColumnTransformer([
        ("num", Pipeline([("impute", SimpleImputer(strategy="median")), ("scale", StandardScaler())]), num_cols),
        ("cat", Pipeline([("impute", SimpleImputer(strategy="most_frequent")), ("onehot", OneHotEncoder(handle_unknown="ignore"))]), list(CATEGORICAL)),
    ])


def _fit_split(num_cols):
    df = generate_pulsemart()
    X = df[num_cols + list(CATEGORICAL)]
    y = df[TARGET].values
    train_idx, val_idx, test_idx = get_splits()
    pre = _make_pre(num_cols).fit(X.iloc[train_idx])
    Xtr, Xval = pre.transform(X.iloc[train_idx]), pre.transform(X.iloc[val_idx])
    ytr, yval = y[train_idx], y[val_idx]
    return Xtr, ytr, Xval, yval


def _state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("ml_incident_diagnosis_lab_instances", {})
    return all_instances.setdefault(instance_id, {})


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("ml_incident_diagnosis_lab_instances", {}).get(instance_id, {})
    mode = state.get("_mode")
    if mode == "audit_alert":
        return bool(state.get("viewed"))
    if mode == "rollback_rerun":
        return bool(state.get("ran"))
    if mode == "failure_report":
        return bool(state.get("viewed"))
    if mode == "intervention":
        return len(state.get("tried", set())) >= 1
    return False


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "audit_alert")
    state = _state(instance_id)
    state["_mode"] = mode
    case = get_case()
    if mode == "audit_alert":
        _render_audit_alert(instance_id, state, case)
    elif mode == "rollback_rerun":
        _render_rollback(instance_id, state, case)
    elif mode == "failure_report":
        _render_failure_report(instance_id, state, case)
    elif mode == "intervention":
        _render_intervention(instance_id, state, config, case)
    else:
        st.error(f"Unknown ml_incident_diagnosis_lab mode: '{mode}'")


def _render_audit_alert(instance_id: str, state: dict[str, Any], case: dict) -> None:
    kept_leaky = "keep" in str(case["data_policy"].get(f"missing_{SUSPICIOUS_FIELD}", "")).lower() or case["data_policy"].get("suspicious_field") == "include"

    st.error("🚨 AUDIT ALERT: An internal reviewer flags this week's model results as suspiciously strong.")

    Xtr_s, ytr, Xval_s, yval = _fit_split(list(NUMERIC_SAFE))
    Xtr_l, _, Xval_l, _ = _fit_split(list(NUMERIC_SAFE) + [SUSPICIOUS_FIELD])
    m_safe = LogisticRegression(max_iter=2000).fit(Xtr_s, ytr)
    m_leaky = LogisticRegression(max_iter=2000).fit(Xtr_l, ytr)
    auc_safe = roc_auc_score(yval, m_safe.predict_proba(Xval_s)[:, 1])
    auc_leaky = roc_auc_score(yval, m_leaky.predict_proba(Xval_l)[:, 1])

    c1, c2 = st.columns(2)
    c1.metric("Validation AUC WITHOUT the suspicious field", f"{auc_safe:.3f}")
    c2.metric("Validation AUC WITH the suspicious field", f"{auc_leaky:.3f}")

    if kept_leaky:
        st.warning("Your data policy kept the suspicious field in. That real, measured jump is exactly the kind of gap a leakage audit exists to catch.")
    else:
        st.info("Your data policy already excluded the suspicious field - good. The gap above shows WHY that decision mattered, using a real comparison rather than a hypothetical one.")

    case["diagnosis"]["audit_gap"] = f"AUC without suspicious field={auc_safe:.3f}, with it={auc_leaky:.3f}"
    state["viewed"] = True
    if is_complete(instance_id):
        st.success("You've seen the real evidence behind the audit alert.")


def _render_rollback(instance_id: str, state: dict[str, Any], case: dict) -> None:
    if st.button("Re-run WITHOUT the suspicious field (rollback)", key=f"{instance_id}_run"):
        Xtr, ytr, Xval, yval = _fit_split(list(NUMERIC_SAFE))
        model = LogisticRegression(max_iter=2000).fit(Xtr, ytr)
        auc = roc_auc_score(yval, model.predict_proba(Xval)[:, 1])
        state["auc_after"] = auc
        log_experiment(case, hypothesis="Removing the suspicious field produces a more trustworthy (if lower) estimate",
                        method="Logistic Regression (safe features)", metric="ROC AUC", validation="train/val split",
                        result=f"val AUC={auc:.3f}", decision="keep as the honest working model")
        state["ran"] = True
        st.rerun()

    if state.get("ran"):
        st.metric("Validation AUC after rollback", f"{state['auc_after']:.3f}")
        st.caption("Lower than the leaky number, but this is now a defensible, prediction-time-honest estimate.")

    if is_complete(instance_id):
        st.success("You've recorded a real rollback experiment, original decision preserved alongside it.")


def _render_failure_report(instance_id: str, state: dict[str, Any], case: dict) -> None:
    Xtr, ytr, Xval, yval = _fit_split(list(NUMERIC_SAFE))
    deep_tree = DecisionTreeClassifier(max_depth=None, random_state=42).fit(Xtr, ytr)
    train_auc = roc_auc_score(ytr, deep_tree.predict_proba(Xtr)[:, 1])
    val_auc = roc_auc_score(yval, deep_tree.predict_proba(Xval)[:, 1])

    st.markdown("**Incoming report:** \"The new tree model looked perfect in training, but it's making strange predictions on new customers.\"")
    c1, c2 = st.columns(2)
    c1.metric("Training AUC", f"{train_auc:.3f}")
    c2.metric("Validation AUC", f"{val_auc:.3f}")
    st.caption(f"Tree depth: unlimited (grown to full depth). Real numbers - not a hypothetical.")

    case["diagnosis"]["failure_symptom"] = f"unrestricted tree: train AUC={train_auc:.3f}, val AUC={val_auc:.3f}"
    state["viewed"] = True
    if is_complete(instance_id):
        st.success("You've reviewed the real failure symptoms.")


_INTERVENTIONS = {
    "Limit tree depth to 5": lambda Xtr, ytr: DecisionTreeClassifier(max_depth=5, random_state=42).fit(Xtr, ytr),
    "Limit tree depth to 3": lambda Xtr, ytr: DecisionTreeClassifier(max_depth=3, random_state=42).fit(Xtr, ytr),
    "Switch to Random Forest (200 trees, depth 8)": lambda Xtr, ytr: RandomForestClassifier(n_estimators=200, max_depth=8, random_state=42).fit(Xtr, ytr),
    "Require at least 3 samples per leaf (still unlimited depth)": lambda Xtr, ytr: DecisionTreeClassifier(max_depth=None, min_samples_leaf=3, random_state=42).fit(Xtr, ytr),
}


def _render_intervention(instance_id: str, state: dict[str, Any], config: dict[str, Any], case: dict) -> None:
    state.setdefault("tried", set())
    options = list(_INTERVENTIONS.keys())
    choice = st.selectbox("Proposed intervention:", options, key=f"{instance_id}_choice")
    expectation = st.text_area("What do you expect this change to do, and why?", key=f"{instance_id}_expect", height=80)

    if st.button("Run this intervention", key=f"{instance_id}_run", disabled=not expectation.strip()):
        num_cols = list(NUMERIC_SAFE)
        Xtr, ytr, Xval, yval = _fit_split(num_cols)
        model = _INTERVENTIONS[choice](Xtr, ytr)
        val_auc = roc_auc_score(yval, model.predict_proba(Xval)[:, 1])

        baseline_Xtr, baseline_ytr, baseline_Xval, baseline_yval = _fit_split(list(NUMERIC_SAFE))
        baseline_model = DecisionTreeClassifier(max_depth=None, random_state=42).fit(baseline_Xtr, baseline_ytr)
        baseline_auc = roc_auc_score(baseline_yval, baseline_model.predict_proba(baseline_Xval)[:, 1])

        improved = val_auc > baseline_auc + 0.01
        decision_hint = "genuine improvement over the broken baseline" if improved else "no meaningful improvement - reject or investigate further"
        log_experiment(case, hypothesis=expectation.strip()[:150], method=choice, metric="ROC AUC",
                        validation="train/val split", result=f"before={baseline_auc:.3f}, after={val_auc:.3f}",
                        decision=decision_hint)
        state["before"], state["after"], state["improved"] = baseline_auc, val_auc, improved
        state["tried"].add(choice)
        st.rerun()

    if "after" in state:
        c1, c2 = st.columns(2)
        c1.metric("Before (broken baseline)", f"{state['before']:.3f}")
        c2.metric("After this intervention", f"{state['after']:.3f}")
        if state["improved"]:
            st.success("A real improvement - worth keeping.")
        else:
            st.warning("No meaningful improvement - this is real, useful evidence that this particular fix wasn't the actual cause.")
        decision = st.radio("Decision:", ["Keep this change", "Reject this change", "Investigate further"], key=f"{instance_id}_decide")

    if is_complete(instance_id):
        st.success("You've predicted, run, and evaluated at least one real intervention.")
