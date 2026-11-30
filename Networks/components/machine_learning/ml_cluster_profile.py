"""Arc 6: side-by-side per-cluster feature averages, plus optional
naming - MLX-6.6's interpretation experience and the MLX-6.7 capstone's
profiling/naming phases.

Config:
    instance_id: str
    feature_names: [str, ...]
    clusters: {cluster_label: {feature_name: mean_value, ...}, ...}
    allow_naming: bool (default False) - text input per cluster for a
        human-readable name, required non-empty for completion when True.
"""

from __future__ import annotations

from typing import Any

import plotly.graph_objects as go
import streamlit as st

_COLORS = ["#4C9AFF", "#E74C3C", "#2ECC71", "#F5A623", "#9B59B6"]


def _state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("ml_cluster_profile_instances", {})
    return all_instances.setdefault(instance_id, {"names": {}, "viewed": False})


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("ml_cluster_profile_instances", {}).get(instance_id, {})
    if state.get("_allow_naming"):
        return all(state["names"].get(c, "").strip() for c in state.get("_clusters", []))
    return bool(state.get("viewed"))


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    feature_names: list[str] = config.get("feature_names", [])
    clusters: dict[str, dict[str, float]] = config.get("clusters", {})
    allow_naming = config.get("allow_naming", False)
    state = _state(instance_id)
    state["_allow_naming"] = allow_naming
    state["_clusters"] = list(clusters.keys())
    state["viewed"] = True

    st.markdown("##### Average feature values per cluster")
    fig = go.Figure()
    for i, (cname, feats) in enumerate(clusters.items()):
        fig.add_trace(go.Bar(name=cname, x=feature_names, y=[feats.get(f, 0) for f in feature_names], marker_color=_COLORS[i % len(_COLORS)]))
    fig.update_layout(barmode="group", height=340, margin=dict(l=10, r=10, t=10, b=10))
    st.plotly_chart(fig, width="stretch")

    st.dataframe(
        {"cluster": list(clusters.keys()), **{f: [clusters[c].get(f, 0) for c in clusters] for f in feature_names}},
        width="stretch", hide_index=True,
    )
    st.caption("Cluster labels (0, 1, 2, ...) are arbitrary IDs assigned by the algorithm - a rerun could number them differently. Only the feature patterns inside each one carry meaning.")

    if allow_naming:
        st.markdown("##### Propose a name for each cluster, based on its profile")
        for cname in clusters:
            name = st.text_input(f"Name for {cname}:", value=state["names"].get(cname, ""), key=f"{instance_id}_{cname}_name")
            state["names"][cname] = name

    if is_complete(instance_id):
        st.success("You've read every cluster's profile" + (" and proposed a name for each." if allow_naming else "."))
