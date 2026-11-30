"""Arc 13's method-selection board (MLX-13.3) - a recall-and-judge tool,
not a re-teaching tool. Every method's purpose/assumptions/output/
strengths/limitations is a one-line reminder of what Arcs 4-12 already
taught; the actual work is the plausibility judgment.

Modes via config["mode"]:
    "candidate_map" - ten expandable method summaries (recall only).
    "plausibility"  - learner labels each method strong/possible/poor/
                      inappropriate for the primary question recorded
                      in the Case File, with no marked correct answer.

Config:
    instance_id: str
    mode: "candidate_map" | "plausibility"
"""

from __future__ import annotations

from typing import Any

import streamlit as st

_METHODS = {
    "Linear Regression": {
        "purpose": "Predict a numeric target from a weighted combination of features.",
        "structure": "Assumes a roughly linear relationship between features and target.",
        "output": "A continuous number.",
        "strengths": "Simple, interpretable coefficients, fast, strong baseline.",
        "limitations": "Struggles with strongly nonlinear relationships.",
    },
    "Logistic Regression": {
        "purpose": "Predict class membership as a probability from a weighted score.",
        "structure": "Assumes a roughly linear decision boundary in feature space (after any transforms).",
        "output": "A probability, then a class via threshold.",
        "strengths": "Interpretable, well-calibrated-ish probabilities, strong baseline for classification.",
        "limitations": "Struggles with complex nonlinear boundaries unless features are engineered.",
    },
    "Decision Tree": {
        "purpose": "Predict via a sequence of learned feature thresholds.",
        "structure": "Recursively partitions the feature space by impurity/error reduction.",
        "output": "A class or number, plus a traceable decision path.",
        "strengths": "Captures nonlinear patterns and interactions automatically; interpretable path.",
        "limitations": "Prone to overfitting if grown deep; unstable to small data changes.",
    },
    "Random Forest": {
        "purpose": "Predict via many diverse decision trees averaged/voted together.",
        "structure": "Bootstrap-sampled trees with random feature subsets at each split.",
        "output": "A class/probability or number, averaged across trees.",
        "strengths": "Usually more stable and accurate than a single tree; feature importance available.",
        "limitations": "Less directly interpretable than one tree; heavier to compute.",
    },
    "K-Means": {
        "purpose": "Discover groups of similar observations with no target at all.",
        "structure": "Assumes roughly compact, similarly-scaled, convex-shaped clusters.",
        "output": "A cluster label per observation - no prediction of any outcome.",
        "strengths": "Simple, fast, useful for segmentation and exploration.",
        "limitations": "Requires choosing k; distorted by outliers/scale; can't predict a labeled outcome.",
    },
    "DBSCAN": {
        "purpose": "Discover dense regions and flag sparse points as noise - no target.",
        "structure": "Assumes clusters are regions of higher density separated by lower-density gaps.",
        "output": "Cluster labels plus an explicit 'noise' label.",
        "strengths": "Doesn't require choosing k; robust to irregularly-shaped clusters and outliers.",
        "limitations": "Sensitive to its density parameters; struggles with varying-density clusters.",
    },
    "Hierarchical Clustering": {
        "purpose": "Build a nested tree of groupings at every possible number of clusters.",
        "structure": "Iteratively merges (or splits) the most similar groups.",
        "output": "A dendrogram; cut at any height for a chosen number of groups.",
        "strengths": "No need to fix k upfront; shows structure at multiple granularities.",
        "limitations": "Can be computationally heavy at scale; merge choices are hard to undo.",
    },
    "Apriori (Association Rules)": {
        "purpose": "Find items/events that frequently co-occur within transactions.",
        "structure": "Requires transactional, basket-like data - a set of items per record.",
        "output": "Rules like X→Y with support/confidence/lift.",
        "strengths": "Directly interpretable co-occurrence patterns.",
        "limitations": "Needs real transactional structure; easily confused with causation; common items dominate.",
    },
    "PCA": {
        "purpose": "Construct a smaller set of variance-maximizing directions from correlated numeric features.",
        "structure": "Assumes linear combinations of (typically standardized) numeric features capture useful structure.",
        "output": "A lower-dimensional numeric representation, or a 2D plot for visualization.",
        "strengths": "Reduces redundancy/dimensionality; can aid visualization.",
        "limitations": "Unsupervised - does not know which variance matters for any particular target; not feature selection.",
    },
    "Neural Network (MLP)": {
        "purpose": "Learn a nonlinear function via layered weighted sums and activations.",
        "structure": "No strong assumption about the relationship's shape - learned from data.",
        "output": "A class/probability or number, via a forward pass.",
        "strengths": "Can represent complex nonlinear relationships without hand-designed features.",
        "limitations": "Needs enough data to justify its complexity; least directly interpretable; more hyperparameters to get right.",
    },
}

_PLAUSIBILITY_OPTIONS = ["Not yet judged", "Strong candidate", "Possible candidate", "Poor candidate", "Inappropriate"]


def _state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("ml_toolkit_board_lab_instances", {})
    return all_instances.setdefault(instance_id, {"seen": set(), "labels": {}})


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("ml_toolkit_board_lab_instances", {}).get(instance_id, {})
    mode = state.get("_mode")
    if mode == "candidate_map":
        return len(state.get("seen", set())) >= len(_METHODS)
    if mode == "plausibility":
        labels = state.get("labels", {})
        return len(labels) >= len(_METHODS) and all(v != "Not yet judged" for v in labels.values())
    return False


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "candidate_map")
    state = _state(instance_id)
    state["_mode"] = mode
    if mode == "candidate_map":
        _render_candidate_map(instance_id, state)
    elif mode == "plausibility":
        _render_plausibility(instance_id, state)
    else:
        st.error(f"Unknown ml_toolkit_board_lab mode: '{mode}'")


def _render_candidate_map(instance_id: str, state: dict[str, Any]) -> None:
    for name, info in _METHODS.items():
        with st.expander(name):
            st.markdown(f"**Purpose:** {info['purpose']}")
            st.markdown(f"**Structure/assumptions:** {info['structure']}")
            st.markdown(f"**Output:** {info['output']}")
            st.markdown(f"**Strengths:** {info['strengths']}")
            st.markdown(f"**Limitations:** {info['limitations']}")
            state["seen"].add(name)

    if is_complete(instance_id):
        st.success("You've reviewed every available method's purpose, assumptions, and limitations.")


def _render_plausibility(instance_id: str, state: dict[str, Any]) -> None:
    for name in _METHODS:
        current = state["labels"].get(name, "Not yet judged")
        idx = _PLAUSIBILITY_OPTIONS.index(current)
        state["labels"][name] = st.selectbox(name, _PLAUSIBILITY_OPTIONS, index=idx, key=f"{instance_id}_{name}")

    if is_complete(instance_id):
        st.success("You've judged every method's plausibility for this specific problem.")
