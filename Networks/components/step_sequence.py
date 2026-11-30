"""Generic, course-agnostic numbered step-by-step process visualization.

A vertical, responsive sequence of numbered steps, each with a short
title and a one-line description - the shared alternative to
pipeline_diagram.py's horizontal/vertical arrow-chain for whenever an
activity's point is "here is a sequence of steps in a process" rather
than "here is how data/signal physically flows between components."
Genuinely shared platform infrastructure: nothing here is course-
specific, every word shown comes from config.

Rendered as stacked bordered containers (one per step) with a single
markdown line per step (numbered icon + title together, so there is no
separate column that could drift out of vertical alignment - the same
lesson as the Learn-page Concept row fix), a short description
underneath, and a small, deliberately unobtrusive connector between
steps - never a large dominant arrow. Because nothing is laid out in
side-by-side columns, this is responsive by construction: it stacks
identically on wide, medium, and narrow screens with no horizontal
scrolling possible.

Steps can optionally be split into labeled GROUPS (e.g. "TRAINING" vs
"INFERENCE") with a divider and group heading between them; numbering
continues across groups so the whole sequence still reads as one
process split into phases, not two unrelated diagrams.

Config:
    steps: [{"title": str, "description": str, "icon": str | None}, ...]
        for the common single-group case, OR
    groups: [{"label": str | None, "steps": [...]}, ...]
        for a sequence that's conceptually split into labeled phases -
        `steps` and `groups` are mutually exclusive; `groups` wins if
        both are given.
    numbered: bool (default True) - show circled step numbers
"""

from __future__ import annotations

from typing import Any

import streamlit as st

_CIRCLED_DIGITS = [chr(0x2460 + i) for i in range(20)]  # ①..⑳


def _step_marker(position: int, numbered: bool) -> str:
    if not numbered:
        return ""
    if position < len(_CIRCLED_DIGITS):
        return _CIRCLED_DIGITS[position] + " "
    return f"{position + 1}. "


def _render_step(step: dict[str, Any], position: int, numbered: bool) -> None:
    marker = _step_marker(position, numbered)
    icon = step.get("icon", "")
    title = step.get("title", step.get("label", ""))
    with st.container(border=True):
        st.markdown(f"**{marker}{icon + ' ' if icon else ''}{title}**")
        description = step.get("description", step.get("caption", ""))
        if description:
            st.caption(description)


def _render_connector() -> None:
    st.markdown(
        "<div style='text-align:center; color:var(--text-color-secondary, gray); "
        "opacity:0.6; font-size:1rem; margin:-0.25rem 0;'>↓</div>",
        unsafe_allow_html=True,
    )


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    numbered = config.get("numbered", True)
    groups = config.get("groups")
    if not groups:
        steps = config.get("steps", [])
        if not steps:
            st.caption("No steps configured.")
            return
        groups = [{"label": None, "steps": steps}]

    position = 0
    for group_index, group in enumerate(groups):
        if group_index > 0:
            st.divider()
        label = group.get("label")
        if label:
            st.markdown(
                f"<div style='text-align:center; font-weight:600; letter-spacing:0.05em; "
                f"opacity:0.75; margin-bottom:0.5rem;'>{label}</div>",
                unsafe_allow_html=True,
            )
        group_steps = group.get("steps", [])
        for i, step in enumerate(group_steps):
            _render_step(step, position, numbered)
            position += 1
            if i < len(group_steps) - 1:
                _render_connector()
