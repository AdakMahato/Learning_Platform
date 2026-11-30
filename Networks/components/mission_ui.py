"""Reusable UI chrome for rendering missions.

Contains only generic mission presentation - headers, progress, feedback,
navigation, and completion display. No stage-type dispatch, state
management, or networking logic belongs here; that lives in
core/mission_engine.py.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from core.learning_path import get_type_label


def render_mission_header(
    title: str,
    difficulty: str,
    estimated_time: int,
    *,
    arc: str | None = None,
    mission_statement: str | None = None,
    experience_number: str | None = None,
    experience_index: int | None = None,
    experience_count: int | None = None,
) -> None:
    """Render the mission title and a short metadata line.

    The `arc`/`mission_statement`/`experience_*` kwargs are all optional and
    additive: a mission with none of this metadata (every existing
    Computer Networks mission, and any future course that doesn't opt in)
    renders exactly as before. When present (see ML's "experience"
    missions, e.g. MLX-2.2), they add an Arc label, a one-line mission
    statement, and an "Experience N of M" progress-dot strip above the
    existing title/difficulty line - so the learner sees which
    investigation they're in and how far through the arc it is, without
    ever seeing an internal activity ID.
    """
    if arc:
        st.caption(arc.upper())
    st.title(title)
    if mission_statement:
        st.markdown(f"*“{mission_statement}”*")
    if experience_index and experience_count:
        st.caption(f"Experience {experience_index} of {experience_count}")
        dots = "".join(
            "◉" if i + 1 == experience_index else ("●" if i + 1 < experience_index else "○")
            for i in range(experience_count)
        )
        st.markdown(
            f'<div style="letter-spacing:0.3em; font-size:1.1rem; margin-bottom:0.3em;">{dots}</div>',
            unsafe_allow_html=True,
        )
    st.caption(f"Difficulty: {difficulty.title()} • ~{estimated_time} min")


def render_stage_progress(current_index: int, total_stages: int) -> None:
    """Render a progress bar and 'Stage X of Y' label."""
    fraction = (current_index + 1) / total_stages if total_stages else 0.0
    st.progress(fraction, text=f"Stage {current_index + 1} of {total_stages}")


def render_feedback(message: str, is_correct: bool | None = None) -> None:
    """Render feedback after a student submits an answer.

    is_correct is None for open-ended feedback (e.g. reflection questions),
    True/False for graded feedback (e.g. multiple-choice).
    """
    if is_correct is True:
        st.success(message)
    elif is_correct is False:
        st.error(message)
    else:
        st.info(message)


def render_navigation(
    can_go_previous: bool,
    can_go_next: bool,
    is_last_stage: bool,
    key_prefix: str,
) -> tuple[bool, bool]:
    """Render Previous/Next controls and return which one (if any) was clicked.

    Next is disabled until can_go_next is True, and hidden entirely on the
    final stage (completion has its own screen, not a "Next").
    """
    left, _, right = st.columns([1, 2, 1])

    previous_clicked = False
    with left:
        if can_go_previous:
            previous_clicked = st.button("← Previous", key=f"{key_prefix}_previous")

    next_clicked = False
    with right:
        if not is_last_stage:
            next_clicked = st.button(
                "Next →", key=f"{key_prefix}_next", disabled=not can_go_next
            )

    if not can_go_next and not is_last_stage:
        st.caption("Complete this stage to continue.")

    return previous_clicked, next_clicked


def render_completion(
    title: str,
    summary: str | None,
    concepts_covered: list[str],
    next_step: dict[str, Any] | None,
    legacy_next_action: str | None = None,
    legacy_next_mission_id: str | None = None,
    next_step_key: str = "completion_next_step",
) -> tuple[str | None, bool]:
    """Render the mission/story completion screen.

    next_step describes what comes after this activity, resolved
    generically from course order (see core.learning_path.get_next_activity) -
    this function only renders whatever it's given, it never decides what
    "next" means:
      - {"kind": "next_activity", "id", "type", "title",
         "short_description", "concepts"}: shows a "NEXT" preview of that
        activity (type badge, title, why it matters, what it covers) with
        a real "Continue to <title> →" button.
      - {"kind": "end_of_path"}: shows a congratulatory "you've reached
        the end of the currently available learning path" message with a
        "Back to Learn" button, instead of a dead or missing button.
      - None: no course context was available to this render (e.g. a
        standalone test mission opened outside the course catalog) - falls
        back to the legacy static next_action/next_mission_id text/button
        for backward compatibility, unchanged from before.

    Returns (activity_id_to_open, back_to_learn_clicked) - at most one of
    these is ever non-empty/True in a given run. The caller
    (core.mission_engine) decides how to act on either signal; this
    function never touches session_state or navigates directly.
    """
    st.balloons()
    st.header(f"🏁 {title}")
    if summary:
        st.markdown(summary)
    if concepts_covered:
        st.subheader("Concepts covered")
        for concept in concepts_covered:
            st.markdown(f"- {concept}")

    if next_step is None:
        return _render_legacy_next(legacy_next_action, legacy_next_mission_id, next_step_key), False

    st.divider()
    if next_step["kind"] == "end_of_path":
        st.subheader("🎉 You've reached the end of the currently available learning path.")
        back_clicked = st.button("← Back to Learn", key=next_step_key, type="primary")
        return None, back_clicked

    return _render_next_activity_preview(next_step, next_step_key), False


def _render_legacy_next(
    next_action: str | None, next_mission_id: str | None, key: str,
) -> str | None:
    if next_mission_id:
        label = next_action.strip() if next_action else "Start the next mission →"
        if st.button(label, key=key, type="primary"):
            return next_mission_id
        return None
    if next_action:
        st.info(next_action)
    return None


def _render_next_activity_preview(next_step: dict[str, Any], key: str) -> str | None:
    st.subheader("NEXT")
    st.markdown(f"`{get_type_label(next_step['type'])}`")
    st.markdown(f"### {next_step['title']}")
    if next_step.get("short_description"):
        st.markdown(next_step["short_description"])
    if next_step.get("concepts"):
        st.markdown("In the next learning experience, you'll investigate:")
        for concept in next_step["concepts"]:
            st.markdown(f"- {concept}")
    button_label = f"Continue to {next_step['title']} →"
    if st.button(button_label, key=key, type="primary"):
        return next_step["id"]
    return None