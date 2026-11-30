"""A small, generic labeled-pipeline diagram: a sequence of boxes joined by
arrows, each with an icon, a label, and an optional one-line caption.

Purely illustrative - no interaction, no state, no notion of completion
(so it's always reported complete by the visualization registry, exactly
like any other purely-informational visualization). Used wherever an
activity wants to show a fixed conceptual flow (e.g. "examples -> model
-> prediction") without hand-writing the same st.columns/arrow layout
each time. Generic enough for any course: everything shown comes from
config, nothing here is Machine-Learning-specific.

Config:
    steps: [{"icon": str, "label": str, "caption": str | None}, ...]
    orientation: "horizontal" (default) or "vertical"
    highlight: index of one step to visually emphasize, or None
"""

from __future__ import annotations

from typing import Any

import streamlit as st


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    steps: list[dict[str, Any]] = config.get("steps", [])
    if not steps:
        st.caption("No pipeline steps configured.")
        return

    orientation = config.get("orientation", "horizontal")
    highlight = config.get("highlight")

    if orientation == "vertical":
        _render_vertical(steps, highlight)
    else:
        _render_horizontal(steps, highlight)


def _render_box(step: dict[str, Any], is_highlighted: bool) -> None:
    with st.container(border=True):
        icon = step.get("icon", "")
        label = step.get("label", "")
        st.markdown(f"<div style='text-align:center; font-size:1.6rem;'>{icon}</div>", unsafe_allow_html=True)
        weight = "**" if is_highlighted else ""
        st.markdown(f"<div style='text-align:center;'>{weight}{label}{weight}</div>", unsafe_allow_html=True)
        if step.get("caption"):
            st.caption(step["caption"])


def _render_horizontal(steps: list[dict[str, Any]], highlight: int | None) -> None:
    n = len(steps)
    columns = st.columns(n * 2 - 1) if n > 1 else st.columns(1)
    for i, step in enumerate(steps):
        with columns[i * 2]:
            _render_box(step, i == highlight)
        if i * 2 + 1 < len(columns):
            with columns[i * 2 + 1]:
                st.markdown("<div style='text-align:center; font-size:1.8rem; padding-top:1.2rem;'>→</div>", unsafe_allow_html=True)


def _render_vertical(steps: list[dict[str, Any]], highlight: int | None) -> None:
    for i, step in enumerate(steps):
        _render_box(step, i == highlight)
        if i < len(steps) - 1:
            st.markdown("<div style='text-align:center; font-size:1.8rem;'>↓</div>", unsafe_allow_html=True)
