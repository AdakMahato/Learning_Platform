"""Arc 12's training-mechanics lab (MLX-12.7) - batch/epoch, init/
reproducibility, overfitting curves, a dropout concept visual, and the
first real MLPClassifier code. Real numbers only: the overfitting
curve is a precomputed real training run (see the arc's verification
script), never fabricated to look dramatic.

Modes via config["mode"]:
    "batch_epoch"   - a tiny fixed dataset; shows which observations
                      participate in an update at batch_size=1, 4, and
                      full-batch, and how many updates make up one
                      epoch in each case.
    "init_repro"    - identical vs. varied initial weights (symmetry
                      problem), and same-seed vs different-seed reruns.
    "overfitting_curve" - real epoch/train-loss/val-loss/val-accuracy
                      arrays from an actual MLPClassifier training run,
                      plotted together.
    "dropout_concept" - a static hidden layer with some units toggled
                      off; explains train-time vs inference-time
                      difference conceptually (sklearn's MLP does not
                      implement dropout - this is explicitly conceptual).
    "mlp_code"      - real MLPClassifier.fit on config-supplied data;
                      shows the code, then loss_curve_/validation
                      metrics from the actual fitted model.

Config:
    instance_id: str
    mode: one of the above
    n_examples: int                          ("batch_epoch")
    epochs / train_loss / val_loss / val_acc: [float,...] ("overfitting_curve")
    X_train/y_train/X_val/y_val: [[...]]/[...] ("mlp_code")
"""

from __future__ import annotations

from typing import Any

import numpy as np
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st
from sklearn.neural_network import MLPClassifier


def _state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("ml_training_loop_lab_instances", {})
    return all_instances.setdefault(instance_id, {"seen": set()})


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("ml_training_loop_lab_instances", {}).get(instance_id, {})
    mode = state.get("_mode")
    if mode == "batch_epoch":
        return len(state.get("seen", set())) >= 3
    if mode == "init_repro":
        return len(state.get("seen", set())) >= 2
    if mode == "overfitting_curve":
        return bool(state.get("viewed"))
    if mode == "dropout_concept":
        return bool(state.get("toggled"))
    if mode == "mlp_code":
        return bool(state.get("trained"))
    return False


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "batch_epoch")
    state = _state(instance_id)
    state["_mode"] = mode
    if mode == "batch_epoch":
        _render_batch_epoch(instance_id, state, config)
    elif mode == "init_repro":
        _render_init_repro(instance_id, state, config)
    elif mode == "overfitting_curve":
        _render_overfitting_curve(instance_id, state, config)
    elif mode == "dropout_concept":
        _render_dropout_concept(instance_id, state, config)
    elif mode == "mlp_code":
        _render_mlp_code(instance_id, state, config)
    else:
        st.error(f"Unknown ml_training_loop_lab mode: '{mode}'")


def _render_batch_epoch(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    n = config.get("n_examples", 8)
    examples = [f"ex{i+1}" for i in range(n)]
    batch_size = st.select_slider("Batch size", options=[1, 4, n], value=1, key=f"{instance_id}_bs")
    state["seen"].add(batch_size)

    n_updates = -(-n // batch_size)
    st.markdown(f"With batch_size = {batch_size}: **{n_updates} update(s)** make up one epoch over these {n} examples.")
    cols = st.columns(n_updates)
    for i in range(n_updates):
        batch = examples[i*batch_size:(i+1)*batch_size]
        with cols[i]:
            st.markdown(f"**update {i+1}**")
            st.caption(", ".join(batch))

    if is_complete(instance_id):
        st.success("You've compared batch_size=1, 4, and full-batch, and how each defines an epoch's updates.")


def _render_init_repro(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    mode_pick = st.radio("Compare:", ["Identical initial weights", "Varied initial weights", "Same seed twice", "Different seeds"], key=f"{instance_id}_pick")
    state["seen"].add(mode_pick)

    if mode_pick == "Identical initial weights":
        st.table([{"neuron": "h1", "w1": 0.5, "w2": 0.5}, {"neuron": "h2", "w1": 0.5, "w2": 0.5}])
        st.caption("If every hidden neuron starts identical, they receive identical gradients and stay identical forever - the SYMMETRY PROBLEM. The network effectively behaves like it has one hidden neuron, not several.")
    elif mode_pick == "Varied initial weights":
        rng = np.random.RandomState(1)
        vals = rng.normal(0, 0.5, (2, 2)).round(3)
        st.table([{"neuron": "h1", "w1": vals[0,0], "w2": vals[0,1]}, {"neuron": "h2", "w1": vals[1,0], "w2": vals[1,1]}])
        st.caption("Different starting weights break the symmetry, so each neuron can learn something different.")
    elif mode_pick == "Same seed twice":
        rng1 = np.random.RandomState(42).normal(0, 1, 3).round(3)
        rng2 = np.random.RandomState(42).normal(0, 1, 3).round(3)
        st.table([{"run": "run A (seed=42)", "weights": str(rng1.tolist())}, {"run": "run B (seed=42)", "weights": str(rng2.tolist())}])
        st.caption("Identical seed → identical initialization → (all else equal) a reproducible run.")
    else:
        rng1 = np.random.RandomState(1).normal(0, 1, 3).round(3)
        rng2 = np.random.RandomState(2).normal(0, 1, 3).round(3)
        st.table([{"run": "run A (seed=1)", "weights": str(rng1.tolist())}, {"run": "run B (seed=2)", "weights": str(rng2.tolist())}])
        st.caption("Different seeds → different initialization → runs can genuinely differ, exactly like Arc 6's random_state.")

    if is_complete(instance_id):
        st.success("You've compared identical vs. varied initialization, and same-seed vs. different-seed reproducibility.")


def _render_overfitting_curve(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    epochs = config.get("epochs", [])
    train_loss = config.get("train_loss", [])
    val_loss = config.get("val_loss", [])
    val_acc = config.get("val_acc", [])

    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_trace(go.Scatter(x=epochs, y=train_loss, name="train loss", line=dict(color="#4C9AFF")), secondary_y=False)
    fig.add_trace(go.Scatter(x=epochs, y=val_loss, name="validation loss", line=dict(color="#E74C3C")), secondary_y=False)
    fig.add_trace(go.Scatter(x=epochs, y=val_acc, name="validation accuracy", line=dict(color="#27AE60", dash="dot")), secondary_y=True)
    fig.update_layout(height=380, margin=dict(l=10, r=10, t=10, b=10), xaxis_title="epoch")
    fig.update_yaxes(title_text="loss", secondary_y=False)
    fig.update_yaxes(title_text="validation accuracy", secondary_y=True, range=[0, 1])
    st.plotly_chart(fig, width="stretch")

    min_val_idx = val_loss.index(min(val_loss))
    st.caption(
        f"Training loss keeps falling toward 0, but validation loss bottoms out around epoch {epochs[min_val_idx]} "
        f"(≈{val_loss[min_val_idx]:.3f}) and then RISES - even while validation accuracy stays roughly flat. "
        "Loss can reveal overfitting before accuracy visibly changes."
    )
    state["viewed"] = True
    if is_complete(instance_id):
        st.success("You've read a real training/validation curve and located where overfitting begins.")


def _render_dropout_concept(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    mode_pick = st.radio("Mode:", ["Training (dropout active)", "Inference (dropout off)"], key=f"{instance_id}_pick")
    state["toggled"] = True

    rng = np.random.RandomState(hash(mode_pick) % 1000)
    n_units = 8
    if mode_pick.startswith("Training"):
        active = rng.random(n_units) > 0.4
    else:
        active = np.ones(n_units, dtype=bool)

    fig = go.Figure(go.Scatter(
        x=list(range(n_units)), y=[0]*n_units, mode="markers",
        marker=dict(size=28, color=["#4C9AFF" if a else "#CFD8DC" for a in active]),
    ))
    fig.update_layout(height=160, margin=dict(l=10, r=10, t=10, b=10), xaxis=dict(visible=False), yaxis=dict(visible=False))
    st.plotly_chart(fig, width="stretch")

    if mode_pick.startswith("Training"):
        st.caption(f"{int(active.sum())} of {n_units} units active this step - a different random subset is dropped on each training step, so the network can't rely on any single pathway.")
    else:
        st.caption("At inference time, ALL units are used (typically with their outputs rescaled) - dropout is a TRAINING-only regularization technique, not part of the final prediction path.")

    st.caption("Note: scikit-learn's MLPClassifier does not implement dropout - this is a conceptual illustration, not a live model.")

    if is_complete(instance_id):
        st.success("You've compared dropout's training-time and inference-time behavior conceptually.")


def _render_mlp_code(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    st.code(
        "from sklearn.neural_network import MLPClassifier\n\n"
        "model = MLPClassifier(\n"
        "    hidden_layer_sizes=(8, 8),\n"
        "    activation=\"relu\",\n"
        "    solver=\"adam\",\n"
        "    learning_rate_init=0.001,\n"
        "    max_iter=500,\n"
        "    random_state=42,\n"
        ")\n"
        "model.fit(X_train, y_train)",
        language="python",
    )

    if st.button("Fit the real model", key=f"{instance_id}_run"):
        X_train, y_train = np.array(config["X_train"]), np.array(config["y_train"])
        X_val, y_val = np.array(config["X_val"]), np.array(config["y_val"])
        model = MLPClassifier(hidden_layer_sizes=(8, 8), activation="relu", solver="adam",
                               learning_rate_init=0.01, max_iter=500, random_state=42)
        model.fit(X_train, y_train)
        state["train_acc"] = model.score(X_train, y_train)
        state["val_acc"] = model.score(X_val, y_val)
        state["n_iter"] = model.n_iter_
        state["final_loss"] = model.loss_
        state["trained"] = True
        st.rerun()

    if state.get("trained"):
        c1, c2, c3 = st.columns(3)
        c1.metric("Train accuracy", f"{state['train_acc']:.3f}")
        c2.metric("Validation accuracy", f"{state['val_acc']:.3f}")
        c3.metric("Iterations run", state["n_iter"])
        st.caption(f"Final training loss: {state['final_loss']:.4f}. Adam adaptively scaled the step size under the hood - it is still gradient descent at its core, using the exact gradients you computed by hand in MLX-12.6.")

    if is_complete(instance_id):
        st.success("You've trained a real MLPClassifier and read its real training/validation results.")
