"""Arc 10's feature-count/noise experiment (MLX-10.3) - a real,
deterministic demonstration that adding irrelevant features can hurt
generalization. The real feature columns come from config; the noise
columns are generated once via a FIXED numpy seed (so the same slider
position always reproduces the exact same real result, every render).

Config:
    instance_id: str
    task: "classification" | "regression" (default "classification")
    X_real: [[float, ...], ...]   - the genuinely useful feature(s)
    y: [...]
    test_size: float (default 0.35)
    split_random_state: int (default 42)
    noise_seed: int (default 11)
    max_noise: int (default 30)
"""

from __future__ import annotations

from typing import Any

import numpy as np
import plotly.graph_objects as go
import streamlit as st
from sklearn.linear_model import LinearRegression, LogisticRegression
from sklearn.model_selection import train_test_split


def _state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("ml_noise_feature_lab_instances", {})
    return all_instances.setdefault(instance_id, {"seen_k": set()})


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("ml_noise_feature_lab_instances", {}).get(instance_id, {})
    return len(state.get("seen_k", set())) >= 3


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    task = config.get("task", "classification")
    X_real = np.array(config["X_real"])
    y = np.array(config["y"])
    test_size = config.get("test_size", 0.35)
    split_seed = config.get("split_random_state", 42)
    noise_seed = config.get("noise_seed", 11)
    max_noise = config.get("max_noise", 30)
    state = _state(instance_id)

    n = len(y)
    idx = np.arange(n)
    stratify = y if task == "classification" else None
    idx_train, idx_val = train_test_split(idx, test_size=test_size, random_state=split_seed, stratify=stratify)
    noise_all = np.random.RandomState(noise_seed).normal(0, 1, (n, max_noise))

    k = st.slider("Number of random noise features added", 0, max_noise, 0, key=f"{instance_id}_k")
    state["seen_k"].add(k)

    X_train = np.column_stack([X_real[idx_train], noise_all[idx_train, :k]]) if k else X_real[idx_train]
    X_val = np.column_stack([X_real[idx_val], noise_all[idx_val, :k]]) if k else X_real[idx_val]

    if task == "classification":
        model = LogisticRegression(max_iter=2000, C=1e6)
    else:
        model = LinearRegression()
    model.fit(X_train, y[idx_train])
    train_score = model.score(X_train, y[idx_train])
    val_score = model.score(X_val, y[idx_val])

    c1, c2, c3 = st.columns(3)
    c1.metric("Real features", X_real.shape[1])
    c2.metric("Noise features added", k)
    c3.metric("Total features", X_real.shape[1] + k)

    label = "Accuracy" if task == "classification" else "R²"
    m1, m2 = st.columns(2)
    m1.metric(f"Train {label}", f"{train_score:.3f}")
    m2.metric(f"Validation {label}", f"{val_score:.3f}")

    curve_key = f"{instance_id}_curve"
    curve = st.session_state.setdefault(curve_key, {})
    curve[k] = (train_score, val_score)
    ks_sorted = sorted(curve)
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=ks_sorted, y=[curve[kk][0] for kk in ks_sorted], mode="lines+markers", name=f"Train {label}", line=dict(color="#4C9AFF")))
    fig.add_trace(go.Scatter(x=ks_sorted, y=[curve[kk][1] for kk in ks_sorted], mode="lines+markers", name=f"Validation {label}", line=dict(color="#E74C3C")))
    fig.update_layout(height=320, margin=dict(l=10, r=10, t=10, b=10), xaxis_title="Number of noise features added", yaxis_title=label)
    st.plotly_chart(fig, width="stretch")
    st.caption("Try several noise-feature counts - the curve fills in as you go, from real fits every time.")

    if is_complete(instance_id):
        st.success("You've watched training and validation performance respond to real added noise features.")
