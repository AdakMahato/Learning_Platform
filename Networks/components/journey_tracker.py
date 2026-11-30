"""Reusable journey progress tracker.

A small, generic "here's the whole sequence, here's where you are"
indicator - a persistent timeline for a mission that follows one
investigation through several named milestones. Not tied to networking or
to any specific mission: the milestone list and current position are
entirely config-driven.

Pure presentation, no state of its own - the current position is supplied
by the caller (typically derived from the mission's own stage index), not
tracked independently here, so it can never drift out of sync with the
mission engine's actual progress.
"""

from __future__ import annotations

import streamlit as st


def render(title: str, milestones: list[str], current_index: int) -> None:
    """Render a persistent journey timeline.

    title: heading shown above the timeline (e.g. "🌍 Website Request Journey").
    milestones: ordered list of milestone labels (e.g. ["URL", "DNS", "TCP", ...]).
    current_index: index into milestones the student has currently reached.
        Milestones at or before this index are marked complete/current;
        later ones are marked not yet reached. Clamped to a valid range.
    """
    if not milestones:
        return
    current_index = max(0, min(current_index, len(milestones) - 1))

    st.markdown(f"###### {title}")
    lines = []
    for i, milestone in enumerate(milestones):
        if i < current_index:
            marker = "✅"
        elif i == current_index:
            marker = "●"
        else:
            marker = "○"
        lines.append(f"{marker} {milestone}")
    st.markdown("  \n".join(lines))