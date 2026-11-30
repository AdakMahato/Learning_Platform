"""Arc 9's split/impurity exploration component - reused across MLX-9.1
(threshold splitting, before any tree math exists) and MLX-9.2 (Gini/
entropy intuition and candidate-split comparison). One component, three
modes, rather than three near-identical scatter/bar widgets.

Modes via config["mode"]:
    "threshold"        - a 1-D scatter of labeled points; the learner
                          drags a threshold and watches the left/right
                          group counts update live (MLX-9.1).
    "gini_explorer"     - a single slider (proportion of the positive
                          class) with live Gini AND entropy shown
                          together, so the two curves' similarity/
                          difference is visible directly (MLX-9.2).
    "candidate_compare" - two or three named candidate splits, each with
                          precomputed left/right counts; computes real
                          Gini, weighted impurity, and information gain
                          for every candidate under BOTH criteria, so
                          the learner can compare candidates and compare
                          criteria at the same time.

Config:
    instance_id: str
    mode: "threshold" | "gini_explorer" | "candidate_compare"

    # "threshold"
    points: [{"x": float, "label": str, "class": 0 | 1}, ...]
    x_label: str
    class_names: [str, str]  (default ["Class 0", "Class 1"])

    # "candidate_compare"
    parent: {"pos": int, "neg": int}
    candidates: [
        {"name": str, "left": {"pos": int, "neg": int}, "right": {"pos": int, "neg": int}},
        ...
    ]
"""

from __future__ import annotations

import math
from typing import Any

import plotly.graph_objects as go
import streamlit as st

_COLORS = ["#4C9AFF", "#E74C3C"]


def _gini(pos: int, neg: int) -> float:
    n = pos + neg
    if n == 0:
        return 0.0
    p1, p2 = pos / n, neg / n
    return 1 - (p1 ** 2 + p2 ** 2)


def _entropy(pos: int, neg: int) -> float:
    n = pos + neg
    if n == 0:
        return 0.0
    total = 0.0
    for c in (pos, neg):
        if c > 0:
            p = c / n
            total -= p * math.log2(p)
    return total


def _weighted(n_l: int, im_l: float, n_r: int, im_r: float) -> float:
    n = n_l + n_r
    return (n_l / n) * im_l + (n_r / n) * im_r if n else 0.0


def _state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("ml_split_lab_instances", {})
    return all_instances.setdefault(instance_id, {"seen_thresholds": set(), "seen_props": set(), "inspected": set()})


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("ml_split_lab_instances", {}).get(instance_id, {})
    mode = state.get("_mode")
    if mode == "threshold":
        return len(state.get("seen_thresholds", set())) >= 2
    if mode == "gini_explorer":
        return len(state.get("seen_props", set())) >= 3
    if mode == "candidate_compare":
        return len(state.get("inspected", set())) >= state.get("_n_candidates", 999)
    return False


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "threshold")
    state = _state(instance_id)
    state["_mode"] = mode
    if mode == "threshold":
        _render_threshold(instance_id, state, config)
    elif mode == "gini_explorer":
        _render_gini_explorer(instance_id, state, config)
    elif mode == "candidate_compare":
        _render_candidate_compare(instance_id, state, config)
    else:
        st.error(f"Unknown ml_split_lab mode: '{mode}'")


def _render_threshold(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    points: list[dict[str, Any]] = config.get("points", [])
    x_label = config.get("x_label", "x")
    class_names = config.get("class_names", ["Class 0", "Class 1"])
    xs = [p["x"] for p in points]
    lo, hi = min(xs), max(xs)

    threshold = st.slider(f"Split threshold ({x_label} >)", float(lo), float(hi), float((lo + hi) / 2), 1.0, key=f"{instance_id}_thresh")
    state["seen_thresholds"].add(round(threshold, 1))

    left = [p for p in points if p["x"] <= threshold]
    right = [p for p in points if p["x"] > threshold]

    fig = go.Figure()
    for cls in (0, 1):
        cls_points = [p for p in points if p["class"] == cls]
        fig.add_trace(go.Scatter(
            x=[p["x"] for p in cls_points], y=[0] * len(cls_points), mode="markers+text",
            text=[p.get("label", "") for p in cls_points], textposition="top center",
            marker=dict(size=14, color=_COLORS[cls]), name=class_names[cls],
        ))
    fig.add_vline(x=threshold, line_dash="dash", line_color="black")
    fig.update_layout(height=220, margin=dict(l=10, r=10, t=10, b=10), yaxis=dict(visible=False), xaxis_title=x_label)
    st.plotly_chart(fig, width="stretch")

    c1, c2 = st.columns(2)
    with c1:
        st.metric(f"Left ({x_label} ≤ {threshold:.0f})", len(left))
        st.caption(f"{sum(1 for p in left if p['class']==0)} {class_names[0]} · {sum(1 for p in left if p['class']==1)} {class_names[1]}")
    with c2:
        st.metric(f"Right ({x_label} > {threshold:.0f})", len(right))
        st.caption(f"{sum(1 for p in right if p['class']==0)} {class_names[0]} · {sum(1 for p in right if p['class']==1)} {class_names[1]}")

    if is_complete(instance_id):
        st.success("You've tried multiple thresholds and watched the groups change.")


def _render_gini_explorer(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    prop = st.slider("Proportion of the positive class in this node", 0.0, 1.0, 0.5, 0.05, key=f"{instance_id}_prop")
    state["seen_props"].add(round(prop, 2))

    gini = 1 - (prop ** 2 + (1 - prop) ** 2)
    ent = 0.0
    for p in (prop, 1 - prop):
        if p > 0:
            ent -= p * math.log2(p)

    fig = go.Figure(go.Bar(x=[f"Class 0 ({(1-prop):.0%})", f"Class 1 ({prop:.0%})"], y=[1 - prop, prop], marker_color=_COLORS))
    fig.update_layout(height=260, margin=dict(l=10, r=10, t=10, b=10), yaxis_range=[0, 1])
    st.plotly_chart(fig, width="stretch")

    c1, c2 = st.columns(2)
    c1.metric("Gini", f"{gini:.3f}")
    c2.metric("Entropy", f"{ent:.3f}")
    if prop in (0.0, 1.0):
        st.caption("A pure node: both Gini and entropy hit exactly 0 - nothing left to be uncertain about.")
    elif abs(prop - 0.5) < 1e-9:
        st.caption("The most mixed possible node: Gini = 0.5 (its maximum), entropy = 1.0 (its maximum).")

    if is_complete(instance_id):
        st.success("You've explored how both impurity criteria respond to a node's class balance.")


def _render_candidate_compare(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    parent: dict[str, int] = config.get("parent", {"pos": 0, "neg": 0})
    candidates: list[dict[str, Any]] = config.get("candidates", [])
    state["_n_candidates"] = len(candidates)

    parent_gini = _gini(parent["pos"], parent["neg"])
    parent_entropy = _entropy(parent["pos"], parent["neg"])
    st.markdown(f"**Parent node:** {parent['pos']} positive, {parent['neg']} negative → Gini = {parent_gini:.3f}, Entropy = {parent_entropy:.3f}")

    rows = []
    for c in candidates:
        left, right = c["left"], c["right"]
        gl, gr = _gini(left["pos"], left["neg"]), _gini(right["pos"], right["neg"])
        el, er = _entropy(left["pos"], left["neg"]), _entropy(right["pos"], right["neg"])
        n_l, n_r = left["pos"] + left["neg"], right["pos"] + right["neg"]
        w_gini = _weighted(n_l, gl, n_r, gr)
        w_ent = _weighted(n_l, el, n_r, er)
        rows.append({
            "name": c["name"], "n_l": n_l, "n_r": n_r,
            "gini_l": gl, "gini_r": gr, "w_gini": w_gini, "gain_gini": parent_gini - w_gini,
            "ent_l": el, "ent_r": er, "w_ent": w_ent, "gain_ent": parent_entropy - w_ent,
        })

    for i, (c, r) in enumerate(zip(candidates, rows)):
        with st.container(border=True):
            st.markdown(f"**{r['name']}** — Left: {c['left']['pos']}pos/{c['left']['neg']}neg (n={r['n_l']}) · Right: {c['right']['pos']}pos/{c['right']['neg']}neg (n={r['n_r']})")
            cc1, cc2 = st.columns(2)
            with cc1:
                st.caption("Gini criterion")
                st.markdown(f"Gᴸ={r['gini_l']:.3f}, Gᴿ={r['gini_r']:.3f} → weighted={r['w_gini']:.3f} → **gain={r['gain_gini']:.3f}**")
            with cc2:
                st.caption("Entropy criterion")
                st.markdown(f"Hᴸ={r['ent_l']:.3f}, Hᴿ={r['ent_r']:.3f} → weighted={r['w_ent']:.3f} → **gain={r['gain_ent']:.3f}**")
            already = i in state["inspected"]
            if st.button(f"Mark '{r['name']}' inspected", key=f"{instance_id}_inspect_{i}", disabled=already):
                state["inspected"].add(i)
                st.rerun()
            if already:
                st.success("Inspected.")

    if len(state["inspected"]) >= len(candidates) and candidates:
        best_gini = max(rows, key=lambda r: r["gain_gini"])
        best_ent = max(rows, key=lambda r: r["gain_ent"])
        st.divider()
        st.markdown(f"**Best by Gini gain:** {best_gini['name']} (gain={best_gini['gain_gini']:.3f}) · **Best by entropy gain:** {best_ent['name']} (gain={best_ent['gain_ent']:.3f})")
        if best_gini["name"] != best_ent["name"]:
            st.warning("The two criteria disagree on the best candidate here - a real, if uncommon, case where Gini and entropy aren't mathematically identical.")
        else:
            st.info("Both criteria agree on the best candidate here - common, but not something to assume as a universal rule.")

    if is_complete(instance_id):
        st.success(f"You've computed both criteria for all {len(candidates)} candidates.")
