"""MLX-5.5: visually communicates the DENOMINATOR of precision vs.
recall - the exact distinction learners most often blur. Renders a grid
of example cards, one per prediction, colored/grouped by which set
they belong to:

    "precision" mode - highlights the set of ALL PREDICTED POSITIVES
                        (TP + FP is the denominator), splitting it into
                        TP (green) and FP (red) so the learner can see
                        precision's denominator directly.
    "recall" mode     - highlights the set of ALL ACTUAL POSITIVES
                        (TP + FN is the denominator), splitting it into
                        TP (green, found) and FN (gray, missed).

Config:
    instance_id: str
    mode: "precision" | "recall"
    tp: int
    fp: int  (precision mode)
    fn: int  (recall mode)
    tn: int  (shown dimmed, for context only - not part of either set)
"""

from __future__ import annotations

from typing import Any

import streamlit as st


def _state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("ml_precision_recall_visual_instances", {})
    return all_instances.setdefault(instance_id, {"viewed": False})


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("ml_precision_recall_visual_instances", {}).get(instance_id, {})
    return bool(state.get("viewed"))


def _render_grid(cells: list[tuple[str, str]]) -> None:
    cols = st.columns(10)
    for i, (label, color) in enumerate(cells):
        with cols[i % 10]:
            st.markdown(
                f'<div style="background:{color}; border-radius:4px; padding:6px 0; margin:2px 0; '
                f'text-align:center; font-size:0.75rem; color:white;">{label}</div>',
                unsafe_allow_html=True,
            )


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "precision")
    tp = config.get("tp", 0)
    fp = config.get("fp", 0)
    fn = config.get("fn", 0)
    tn = config.get("tn", 0)
    state = _state(instance_id)
    state["viewed"] = True

    if mode == "precision":
        st.markdown("##### Everything the model predicted POSITIVE")
        cells = [("TP", "#2ECC71")] * tp + [("FP", "#E74C3C")] * fp
        _render_grid(cells)
        st.caption(f"Dimmed / not part of this set: {tn} true negatives, {fn} false negatives (the model never called these positive).")
        total = tp + fp
        st.markdown(f"**Denominator (all predicted positive):** {tp} + {fp} = **{total}**")
        st.markdown(f"**Precision** = TP / (TP + FP) = {tp} / {total} = **{tp/total:.2f}**" if total else "Precision is undefined here (no positive predictions).")
    else:
        st.markdown("##### Everything that was ACTUALLY positive")
        cells = [("TP", "#2ECC71")] * tp + [("FN", "#95A5A6")] * fn
        _render_grid(cells)
        st.caption(f"Dimmed / not part of this set: {tn} true negatives, {fp} false positives (these weren't actually positive at all).")
        total = tp + fn
        st.markdown(f"**Denominator (all actual positive):** {tp} + {fn} = **{total}**")
        st.markdown(f"**Recall** = TP / (TP + FN) = {tp} / {total} = **{tp/total:.2f}**" if total else "Recall is undefined here (no actual positives).")

    if is_complete(instance_id):
        st.success("Notice the denominator is different in each case - that's the whole difference between precision and recall.")
