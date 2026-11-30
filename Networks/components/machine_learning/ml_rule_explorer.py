"""Arc 7's rule-card browser - reused across MLX-7.3 onward wherever a
set of already-computed association rules needs to be displayed,
sorted/filtered, and inspected against the transactions that produced
them. All support/confidence/lift values are supplied pre-computed in
config (the point of this component is comparing and reading rules, not
re-deriving the arithmetic - that's what ml_metric_calculator and
ml_apriori_simulator are for).

Config:
    instance_id: str
    transactions: [{"id": str, "items": [str, ...]}, ...] (optional -
        enables "Inspect evidence" showing which transactions back a rule)
    rules: [
        {
            "id": str,
            "antecedent": [str, ...],
            "consequent": [str, ...],
            "support": float,
            "confidence": float,
            "lift": float,
        }, ...
    ]
    require_inspect_all: bool (default False) - if True, completion
        requires every rule to have been inspected at least once;
        otherwise completion requires at least one.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

_SORT_OPTIONS = ["Support", "Confidence", "Lift"]


def _state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("ml_rule_explorer_instances", {})
    return all_instances.setdefault(instance_id, {"inspected": set()})


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("ml_rule_explorer_instances", {}).get(instance_id, {})
    if state.get("_require_all"):
        return len(state.get("inspected", set())) >= state.get("_n_rules", 999)
    return len(state.get("inspected", set())) >= 1


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    rules: list[dict[str, Any]] = config.get("rules", [])
    transactions: list[dict[str, Any]] = config.get("transactions", [])
    require_all = config.get("require_inspect_all", False)
    state = _state(instance_id)
    state["_require_all"] = require_all
    state["_n_rules"] = len(rules)

    sort_by = st.radio("Sort by:", _SORT_OPTIONS, key=f"{instance_id}_sort", horizontal=True)
    sorted_rules = sorted(rules, key=lambda r: r[sort_by.lower()], reverse=True)

    for rule in sorted_rules:
        rid = rule["id"]
        antecedent = " + ".join(rule["antecedent"])
        consequent = " + ".join(rule["consequent"])
        with st.container(border=True):
            st.markdown(f"**{antecedent} → {consequent}**")
            c1, c2, c3 = st.columns(3)
            c1.metric("Support", f"{rule['support']:.0%}")
            c2.metric("Confidence", f"{rule['confidence']:.0%}")
            c3.metric("Lift", f"{rule['lift']:.2f}")

            if transactions:
                if st.button("Inspect evidence", key=f"{instance_id}_{rid}_inspect"):
                    state["inspected"].add(rid)
                    st.rerun()
                if rid in state["inspected"]:
                    needed = set(rule["antecedent"]) | set(rule["consequent"])
                    matching = [t for t in transactions if needed.issubset(set(t["items"]))]
                    antecedent_only = [t for t in transactions if set(rule["antecedent"]).issubset(set(t["items"]))]
                    st.caption(
                        f"{len(antecedent_only)} transactions contain {antecedent}; "
                        f"{len(matching)} of those also contain {consequent}: "
                        + ", ".join(t["id"] for t in matching)
                    )
            else:
                if rid not in state["inspected"]:
                    state["inspected"].add(rid)

    if is_complete(instance_id):
        st.success(f"You've reviewed {'every' if require_all else 'at least one'} rule above.")
