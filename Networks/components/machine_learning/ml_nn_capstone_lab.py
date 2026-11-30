"""Arc 12's FreshCheck capstone lab (MLX-12.8) - every fit below is a
real sklearn model trained on the config-supplied fixed FreshCheck
data (imputed/scaled via a real leakage-safe Pipeline fit on training
data only). No fabricated scores anywhere.

Modes via config["mode"]:
    "architecture"   - learner picks hidden_layer_sizes/activation from
                       a limited option set; renders a diagram and the
                       real parameter-count arithmetic.
    "forward_debug"  - fits the real chosen MLP, then manually replays
                       its forward pass (using its own coefs_/
                       intercepts_) for one real test row, checked
                       against predict_proba.
    "train"          - real MLPClassifier(early_stopping=True) fit;
                       shows its real loss_curve_/validation_scores_.
    "hyperparam"     - controlled real-fit comparison across a
                       pedagogically-limited set of activation / alpha
                       / learning_rate_init / max_iter values.
    "confusion"      - real confusion matrix + precision/recall/F1 from
                       actual predictions on a held-out set.
    "probability_inspect" - most/least-confident-correct, confident-
                       incorrect, and an uncertain real example.
    "model_compare"  - real LogisticRegression/DecisionTree/
                       RandomForest/MLP comparison; test stays locked
                       behind a separate reveal.
    "failure"        - a deliberately bad-learning-rate real training
                       run; learner diagnoses what went wrong.

Config:
    instance_id: str
    mode: one of the above
    feature_names: [str,...]
    class_names: [str,...]  (default ["unripe","ripe","overripe"])
    X_train/y_train, X_val/y_val, X_test/y_test: real fixed arrays
        (missing values may appear as null/None in X_train/X_val/X_test)
    hidden_layer_sizes: [int,...] (default [8,8])
    activation: str (default "relu")
"""

from __future__ import annotations

from typing import Any

import numpy as np
import plotly.graph_objects as go
import streamlit as st
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import confusion_matrix, f1_score, precision_score, recall_score
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeClassifier


def _to_arr(rows):
    return np.array([[np.nan if v is None else v for v in row] for row in rows], dtype=float)


def _make_pre():
    return Pipeline([("impute", SimpleImputer(strategy="median")), ("scale", StandardScaler())])


def _state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("ml_nn_capstone_lab_instances", {})
    return all_instances.setdefault(instance_id, {})


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("ml_nn_capstone_lab_instances", {}).get(instance_id, {})
    mode = state.get("_mode")
    if mode == "architecture":
        return bool(state.get("chosen"))
    if mode == "forward_debug":
        return bool(state.get("debugged"))
    if mode == "train":
        return bool(state.get("trained"))
    if mode == "hyperparam":
        return bool(state.get("ran"))
    if mode == "confusion":
        return bool(state.get("viewed"))
    if mode == "probability_inspect":
        return bool(state.get("viewed"))
    if mode == "model_compare":
        return bool(state.get("test_revealed"))
    if mode == "failure":
        return bool(state.get("diagnosed"))
    return False


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "architecture")
    state = _state(instance_id)
    state["_mode"] = mode
    if mode == "architecture":
        _render_architecture(instance_id, state, config)
    elif mode == "forward_debug":
        _render_forward_debug(instance_id, state, config)
    elif mode == "train":
        _render_train(instance_id, state, config)
    elif mode == "hyperparam":
        _render_hyperparam(instance_id, state, config)
    elif mode == "confusion":
        _render_confusion(instance_id, state, config)
    elif mode == "probability_inspect":
        _render_probability_inspect(instance_id, state, config)
    elif mode == "model_compare":
        _render_model_compare(instance_id, state, config)
    elif mode == "failure":
        _render_failure(instance_id, state, config)
    else:
        st.error(f"Unknown ml_nn_capstone_lab mode: '{mode}'")


def _render_architecture(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    n_features = len(config.get("feature_names", []))
    n_classes = len(config.get("class_names", ["unripe", "ripe", "overripe"]))

    layer_choices = {"(4,)": (4,), "(8,)": (8,), "(8,8)": (8, 8), "(16,8)": (16, 8)}
    choice = st.selectbox("Hidden layer sizes:", list(layer_choices.keys()), index=2, key=f"{instance_id}_layers")
    activation = st.radio("Hidden activation:", ["relu", "tanh"], horizontal=True, key=f"{instance_id}_act")
    sizes = layer_choices[choice]
    state["chosen"] = {"sizes": sizes, "activation": activation}

    layers = [n_features] + list(sizes) + [n_classes]
    fig = go.Figure()
    for li, width in enumerate(layers):
        ys = np.linspace(-1, 1, width) if width > 1 else [0]
        fig.add_trace(go.Scatter(x=[li]*width, y=ys, mode="markers", marker=dict(size=14, color="#4C9AFF"), showlegend=False))
    fig.update_layout(height=320, margin=dict(l=10, r=10, t=10, b=10), xaxis=dict(visible=False), yaxis=dict(visible=False))
    st.plotly_chart(fig, width="stretch")

    total = 0
    prev = n_features
    rows = []
    for width in list(sizes) + [n_classes]:
        w, b = prev*width, width
        rows.append({"layer": f"{prev} → {width}", "weights": w, "biases": b, "total": w+b})
        total += w+b
        prev = width
    st.table(rows)
    st.metric("Total parameters", total)
    st.caption("weights = n_in × n_out; biases = n_out; total = weights + biases, summed across every layer.")

    if is_complete(instance_id):
        st.success(f"Architecture chosen: hidden_layer_sizes={sizes}, activation={activation}, {total} total parameters.")


def _fit_mlp(config, sizes=(8, 8), activation="relu", **kwargs):
    X_train, y_train = _to_arr(config["X_train"]), np.array(config["y_train"])
    pre = _make_pre().fit(X_train)
    Xtr_s = pre.transform(X_train)
    model = MLPClassifier(hidden_layer_sizes=sizes, activation=activation, solver="adam",
                           learning_rate_init=kwargs.get("learning_rate_init", 0.01),
                           alpha=kwargs.get("alpha", 0.0001),
                           max_iter=kwargs.get("max_iter", 500), random_state=42)
    model.fit(Xtr_s, y_train)
    return model, pre


def _render_forward_debug(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    X_test = _to_arr(config["X_test"])
    class_names = config.get("class_names", ["unripe", "ripe", "overripe"])
    idx = st.slider("Test observation index", 0, len(X_test)-1, 0, key=f"{instance_id}_idx")

    if st.button("Fit model and debug this example", key=f"{instance_id}_run"):
        model, pre = _fit_mlp(config)
        x_s = pre.transform(X_test[idx:idx+1])[0]
        steps = []
        a = x_s
        for i, (W, b) in enumerate(zip(model.coefs_, model.intercepts_)):
            z = a @ W + b
            if i < len(model.coefs_) - 1:
                a = np.maximum(0, z)
                steps.append((f"layer {i+1}", z.copy(), a.copy()))
            else:
                ez = np.exp(z - np.max(z))
                a = ez / ez.sum()
                steps.append(("output", z.copy(), a.copy()))
        state["steps"] = steps
        state["proba_check"] = model.predict_proba(x_s.reshape(1, -1))[0]
        state["debugged"] = True
        st.rerun()

    if state.get("debugged"):
        for name, z, a in state["steps"][:-1]:
            st.markdown(f"**{name}:** z (first 4) = {np.round(z[:4],3).tolist()} → ReLU → a (first 4) = {np.round(a[:4],3).tolist()}")
        _, logits, probs = state["steps"][-1]
        st.markdown(f"**output logits:** {np.round(logits,3).tolist()}")
        st.table([{"class": n, "softmax probability": round(p, 4)} for n, p in zip(class_names, probs)])
        st.caption(f"Matches model.predict_proba() for this row: {np.round(state['proba_check'],4).tolist()} - this manual replay uses the model's real learned weights, not a separate calculation.")

    if is_complete(instance_id):
        st.success("You've manually replayed a real trained network's forward pass for one observation.")


def _render_train(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    if st.button("Train the real network (early stopping)", key=f"{instance_id}_run"):
        X_train, y_train = _to_arr(config["X_train"]), np.array(config["y_train"])
        pre = _make_pre().fit(X_train)
        Xtr_s = pre.transform(X_train)
        model = MLPClassifier(hidden_layer_sizes=(8, 8), activation="relu", solver="adam",
                               learning_rate_init=0.01, max_iter=500, random_state=42,
                               early_stopping=True, validation_fraction=0.2, n_iter_no_change=10)
        model.fit(Xtr_s, y_train)
        state["n_iter"] = model.n_iter_
        state["best_val"] = model.best_validation_score_
        state["curve"] = model.validation_scores_
        state["trained"] = True
        st.rerun()

    if state.get("trained"):
        fig = go.Figure(go.Scatter(y=state["curve"], mode="lines+markers", line=dict(color="#4C9AFF")))
        fig.update_layout(height=300, margin=dict(l=10, r=10, t=10, b=10), xaxis_title="epoch", yaxis_title="internal validation score")
        st.plotly_chart(fig, width="stretch")
        c1, c2 = st.columns(2)
        c1.metric("Epochs run (early-stopped)", state["n_iter"])
        c2.metric("Best internal validation score", f"{state['best_val']:.3f}")

    if is_complete(instance_id):
        st.success("You've trained a real network with early stopping and read its real validation curve.")


def _render_hyperparam(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    axis = config.get("axis", "activation")
    X_val, y_val = _to_arr(config["X_val"]), np.array(config["y_val"])

    if axis == "activation":
        options = ["relu", "tanh"]
    elif axis == "alpha":
        options = [0.0001, 0.01, 1.0]
    else:
        options = [0.0001, 0.01, 1.0]

    if st.button("Run the real comparison", key=f"{instance_id}_run"):
        results = []
        for opt in options:
            kwargs = {}
            if axis == "activation":
                kwargs["activation"] = opt
            elif axis == "alpha":
                kwargs["alpha"] = opt
            else:
                kwargs["learning_rate_init"] = opt
            model, pre = _fit_mlp(config, **kwargs)
            X_train = _to_arr(config["X_train"])
            train_acc = model.score(pre.transform(X_train), config["y_train"])
            val_acc = model.score(pre.transform(X_val), y_val)
            results.append({axis: opt, "train accuracy": round(train_acc, 3), "validation accuracy": round(val_acc, 3), "n_iter_": model.n_iter_})
        state["results"] = results
        state["ran"] = True
        st.rerun()

    if state.get("ran"):
        st.table(state["results"])
        best = max(state["results"], key=lambda r: r["validation accuracy"])
        st.caption(f"Best on validation here: {axis}={best[axis]} - not necessarily a universal winner, just the best evidence FOR THIS dataset and split.")

    if is_complete(instance_id):
        st.success(f"You've run a real controlled {axis} comparison.")


def _render_confusion(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    class_names = config.get("class_names", ["unripe", "ripe", "overripe"])
    if st.button("Fit and evaluate on the held-out set", key=f"{instance_id}_run"):
        model, pre = _fit_mlp(config, alpha=config.get("alpha", 0.01))
        X_eval, y_eval = _to_arr(config["X_val"]), np.array(config["y_val"])
        pred = model.predict(pre.transform(X_eval))
        state["cm"] = confusion_matrix(y_eval, pred, labels=list(range(len(class_names))))
        state["precision"] = precision_score(y_eval, pred, average=None, labels=list(range(len(class_names))), zero_division=0)
        state["recall"] = recall_score(y_eval, pred, average=None, labels=list(range(len(class_names))), zero_division=0)
        state["f1"] = f1_score(y_eval, pred, average=None, labels=list(range(len(class_names))), zero_division=0)
        state["viewed"] = True
        st.rerun()

    if state.get("viewed"):
        cm = state["cm"]
        fig = go.Figure(go.Heatmap(z=cm, x=[f"pred {c}" for c in class_names], y=[f"actual {c}" for c in class_names], colorscale="Blues", text=cm, texttemplate="%{text}"))
        fig.update_layout(height=340, margin=dict(l=10, r=10, t=10, b=10))
        st.plotly_chart(fig, width="stretch")
        st.table([{"class": c, "precision": round(p, 3), "recall": round(r, 3), "F1": round(f, 3)} for c, p, r, f in zip(class_names, state["precision"], state["recall"], state["f1"])])

    if is_complete(instance_id):
        st.success("You've computed a real confusion matrix and per-class precision/recall/F1.")


def _render_probability_inspect(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    class_names = config.get("class_names", ["unripe", "ripe", "overripe"])
    if st.button("Fit and inspect real predicted probabilities", key=f"{instance_id}_run"):
        model, pre = _fit_mlp(config, alpha=config.get("alpha", 0.01))
        X_eval, y_eval = _to_arr(config["X_val"]), np.array(config["y_val"])
        Xs = pre.transform(X_eval)
        proba = model.predict_proba(Xs)
        pred = model.predict(Xs)
        correct = pred == y_eval
        conf = proba[np.arange(len(y_eval)), pred]
        state["rows"] = []
        if correct.any():
            i_max = np.where(correct)[0][np.argmax(conf[correct])]
            i_min = np.where(correct)[0][np.argmin(conf[correct])]
            state["rows"].append({"case": "most confident CORRECT", "idx": int(i_max), "predicted": class_names[pred[i_max]], "actual": class_names[y_eval[i_max]], "confidence": round(conf[i_max], 4)})
            state["rows"].append({"case": "least confident CORRECT", "idx": int(i_min), "predicted": class_names[pred[i_min]], "actual": class_names[y_eval[i_min]], "confidence": round(conf[i_min], 4)})
        if (~correct).any():
            i_wrong = np.where(~correct)[0][np.argmax(conf[~correct])]
            state["rows"].append({"case": "confident INCORRECT", "idx": int(i_wrong), "predicted": class_names[pred[i_wrong]], "actual": class_names[y_eval[i_wrong]], "confidence": round(conf[i_wrong], 4)})
        i_uncertain = np.argmin(np.max(proba, axis=1))
        state["rows"].append({"case": "most uncertain", "idx": int(i_uncertain), "predicted": class_names[pred[i_uncertain]], "actual": class_names[y_eval[i_uncertain]], "confidence": round(conf[i_uncertain], 4)})
        state["viewed"] = True
        st.rerun()

    if state.get("viewed"):
        st.table(state["rows"])
        st.caption("A predicted class label alone hides this information - the probability vector shows how confident (or not) the model actually was.")

    if is_complete(instance_id):
        st.success("You've inspected real probability outputs beyond the hard class label.")


def _render_model_compare(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    X_train, y_train = _to_arr(config["X_train"]), np.array(config["y_train"])
    X_val, y_val = _to_arr(config["X_val"]), np.array(config["y_val"])

    if st.button("Fit all four real models", key=f"{instance_id}_run"):
        pre = _make_pre().fit(X_train)
        Xtr_s, Xval_s = pre.transform(X_train), pre.transform(X_val)
        models = {
            "Logistic Regression": LogisticRegression(max_iter=2000),
            "Decision Tree": DecisionTreeClassifier(max_depth=4, random_state=42),
            "Random Forest": RandomForestClassifier(n_estimators=100, max_depth=6, random_state=42),
            "Neural Network (MLP)": MLPClassifier(hidden_layer_sizes=(8, 8), activation="relu", solver="adam", learning_rate_init=0.01, max_iter=500, random_state=42, alpha=0.01),
        }
        results = {}
        fitted = {}
        for name, m in models.items():
            m.fit(Xtr_s, y_train)
            results[name] = {"train": round(m.score(Xtr_s, y_train), 3), "validation": round(m.score(Xval_s, y_val), 3)}
            fitted[name] = m
        state["results"] = results
        state["_pre"] = pre
        state["_fitted_names"] = list(fitted.keys())
        st.session_state[f"{instance_id}_models_cache"] = fitted
        state["ran"] = True
        st.rerun()

    if state.get("ran"):
        st.table([{"model": n, **v} for n, v in state["results"].items()])
        best = max(state["results"].items(), key=lambda kv: kv[1]["validation"])
        st.caption(f"Best on VALIDATION: {best[0]} ({best[1]['validation']}). Test remains locked until you're ready.")

        if "X_test" in config:
            if not state.get("test_revealed"):
                if st.button("Reveal locked test results for all four models", key=f"{instance_id}_reveal"):
                    fitted = st.session_state.get(f"{instance_id}_models_cache", {})
                    X_test, y_test = _to_arr(config["X_test"]), np.array(config["y_test"])
                    Xte_s = state["_pre"].transform(X_test)
                    test_results = {name: round(m.score(Xte_s, y_test), 3) for name, m in fitted.items()}
                    state["test_results"] = test_results
                    state["test_revealed"] = True
                    st.rerun()
            else:
                st.table([{"model": n, "test accuracy": v} for n, v in state["test_results"].items()])
                winner = max(state["test_results"].items(), key=lambda kv: kv[1])
                st.info(f"Best on the LOCKED test set: {winner[0]} ({winner[1]}). Model suitability depends on the data and problem, not on which model is 'deepest'.")

    if is_complete(instance_id):
        st.success("You've compared four real model families with a protected test set.")


def _render_failure(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    st.markdown("A colleague trained FreshCheck's network with `learning_rate_init=2.0`. Diagnose what happened.")
    if st.button("Run this real (bad) training configuration", key=f"{instance_id}_run"):
        model, pre = _fit_mlp(config, learning_rate_init=2.0, max_iter=300)
        X_train = _to_arr(config["X_train"])
        X_val, y_val = _to_arr(config["X_val"]), np.array(config["y_val"])
        state["train_acc"] = model.score(pre.transform(X_train), config["y_train"])
        state["val_acc"] = model.score(pre.transform(X_val), y_val)
        state["loss_curve"] = model.loss_curve_
        state["diagnosed"] = False
        state["ran"] = True
        st.rerun()

    if state.get("ran"):
        fig = go.Figure(go.Scatter(y=state["loss_curve"], mode="lines"))
        fig.update_layout(height=280, margin=dict(l=10, r=10, t=10, b=10), xaxis_title="iteration", yaxis_title="training loss")
        st.plotly_chart(fig, width="stretch")
        c1, c2 = st.columns(2)
        c1.metric("Train accuracy", f"{state['train_acc']:.3f}")
        c2.metric("Validation accuracy", f"{state['val_acc']:.3f}")

        diagnosis = st.radio("Diagnosis:", ["Learning rate too small", "Learning rate too large (unstable/overshooting)", "Model is underfitting", "Data leakage"], key=f"{instance_id}_diag")
        if st.button("Check diagnosis", key=f"{instance_id}_check"):
            state["diagnosed"] = diagnosis == "Learning rate too large (unstable/overshooting)"
            st.rerun()
        if state.get("diagnosed"):
            st.success("Correct - the erratic/high loss curve is the signature of an overshooting learning rate, exactly like MLX-12.7's learning-rate experiment.")
        elif "diagnosed" in state and not state["diagnosed"]:
            st.error("Look at the loss curve's shape again - is it steadily decreasing, or jumping around at a high value?")

    if is_complete(instance_id):
        st.success("You've diagnosed a real training failure from its actual loss curve.")
