"""ML-051 / ML-052 / ML-053: a generic, config-driven preprocessing
pipeline ordering exercise. The learner fills a fixed number of slots
by picking operations, in order, from a shared pool (which may include
one or more tempting-but-unsafe "distractor" operations). Checking the
pipeline validates three independent things, each with its own
specific feedback rather than a single pass/fail:

    1. any distractor operation included at all -> its own warning
       (e.g. "standardizing before the split lets test information
       leak into training")
    2. any required operation left out entirely -> named as missing
    3. any declared ordering rule violated (e.g. "split" must come
       before "fit scaling on train") -> named as a sequencing problem

This is the one mechanism reused for all three "arrange the
preprocessing pipeline" activities in Arc 3 - never a parallel engine,
just different config.

Config:
    instance_id: str
    items: [{"id": str, "label": str, "icon": str}, ...]   - full pool,
        real steps and distractors mixed together
    slot_count: int                        - number of steps the final
        pipeline should contain (usually len(required_ids))
    required_ids: [str, ...]               - ids that must appear somewhere
    distractor_feedback: {id: str}         - ids that must NOT appear,
        each with its own explanation if chosen
    precedence: [[before_id, after_id, reason], ...]  - ordering rules
        that must hold when both ids are present in the built sequence
"""

from __future__ import annotations

from typing import Any

import streamlit as st

_PLACEHOLDER = "— choose an operation —"


def _state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("ml_pipeline_builder_instances", {})
    return all_instances.setdefault(instance_id, {"slots": {}, "success": False})


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("ml_pipeline_builder_instances", {}).get(instance_id, {})
    return bool(state.get("success"))


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    items: list[dict[str, str]] = config.get("items", [])
    slot_count: int = config.get("slot_count", len(items))
    required_ids: list[str] = config.get("required_ids", [])
    distractor_feedback: dict[str, str] = config.get("distractor_feedback", {})
    precedence: list[list[str]] = config.get("precedence", [])
    state = _state(instance_id)

    by_id = {item["id"]: item for item in items}

    st.markdown(f"##### 🧱 Build a {slot_count}-step pipeline")
    st.caption("Some of the operations below are genuinely unsafe or out of order - the pool has more choices than you need.")

    chosen: list[str] = []
    for slot in range(1, slot_count + 1):
        used_elsewhere = set(chosen)
        available = [_PLACEHOLDER] + [i["id"] for i in items if i["id"] not in used_elsewhere]
        current = state["slots"].get(slot, _PLACEHOLDER)
        if current not in available:
            current = _PLACEHOLDER
        pick = st.selectbox(
            f"Step {slot}", available,
            index=available.index(current),
            format_func=lambda i: _PLACEHOLDER if i == _PLACEHOLDER else f"{by_id[i].get('icon', '')} {by_id[i]['label']}",
            key=f"{instance_id}_slot_{slot}",
        )
        state["slots"][slot] = pick
        if pick != _PLACEHOLDER:
            chosen.append(pick)

    all_filled = len(chosen) == slot_count and len(set(chosen)) == slot_count

    if st.button("🔍 Check pipeline", key=f"{instance_id}_check", disabled=not all_filled):
        bad_included = [cid for cid in chosen if cid in distractor_feedback]
        missing = [rid for rid in required_ids if rid not in chosen]
        violations = []
        for rule in precedence:
            before_id, after_id = rule[0], rule[1]
            reason = rule[2] if len(rule) > 2 else None
            if before_id in chosen and after_id in chosen and chosen.index(before_id) > chosen.index(after_id):
                violations.append((before_id, after_id, reason))

        state["last_bad"] = bad_included
        state["last_missing"] = missing
        state["last_violations"] = violations
        state["success"] = not bad_included and not missing and not violations
        st.rerun()

    if "last_bad" in state:
        bad_included = state["last_bad"]
        missing = state["last_missing"]
        violations = state["last_violations"]

        if bad_included:
            for cid in bad_included:
                st.error(f"⚠️ **{by_id[cid]['label']}** — {distractor_feedback[cid]}")
        if missing:
            st.warning("Missing from your pipeline: " + ", ".join(by_id[m]["label"] for m in missing))
        if violations:
            for before_id, after_id, reason in violations:
                text = reason or f"'{by_id[before_id]['label']}' should happen before '{by_id[after_id]['label']}'."
                st.error(f"🔀 Ordering problem: {text}")

        if state["success"]:
            st.success("✅ This is a safe, correctly-ordered pipeline.")
            st.markdown(" → ".join(f"{by_id[cid].get('icon','')} {by_id[cid]['label']}" for cid in chosen))
