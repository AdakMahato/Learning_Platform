"""MLX-6.7 capstone: real scikit-learn KMeans on fixed, developer-
controlled data with a fixed random_state (same safe pattern as
ml_regression_fit_lab / ml_logistic_fit_lab - never arbitrary user
code).

Config:
    instance_id: str
    points: [[f1, f2, ...], ...]
    feature_names: [str, ...]
    k: int
"""

from __future__ import annotations

from typing import Any

import streamlit as st
from sklearn.cluster import KMeans


def _state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("ml_kmeans_fit_lab_instances", {})
    return all_instances.setdefault(instance_id, {})


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("ml_kmeans_fit_lab_instances", {}).get(instance_id, {})
    return bool(state.get("viewed"))


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    points = config.get("points", [])
    feature_names = config.get("feature_names", [])
    k = config.get("k", 3)
    state = _state(instance_id)

    st.markdown(
        "```python\n"
        "from sklearn.cluster import KMeans\n\n"
        f"model = KMeans(n_clusters={k}, random_state=42, n_init=10)\n"
        "labels = model.fit_predict(X)\n"
        "```"
    )
    st.caption("`n_clusters` is K. `fit_predict()` does exactly what your manual simulator did - assign, update, repeat - then returns each row's final cluster label. `random_state` just makes the demo reproducible.")

    model = KMeans(n_clusters=k, random_state=42, n_init=10)
    labels = model.fit_predict(points)

    rows = [dict(zip(feature_names, p), cluster=f"Cluster {l}") for p, l in zip(points, labels)]
    st.dataframe(rows, width="stretch", hide_index=True)

    if st.button("I've inspected the cluster labels", key=f"{instance_id}_viewed"):
        state["viewed"] = True
        st.rerun()

    state["labels"] = list(labels)
    if is_complete(instance_id):
        st.success(f"{k} clusters assigned to {len(points)} customers - real KMeans, same idea you already simulated by hand.")
