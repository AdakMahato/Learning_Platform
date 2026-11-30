"""The Course Hub: the platform's course-selection front door.

Shown by app.py whenever no course is active yet for this session (see
core.course_context.has_active_course()) and no developer override
(the ACTIVE_COURSE_ID environment variable) is set. Presents every
course core.course_loader.discover_courses() finds under courses/ as a
card, lets the learner pick one, and establishes it as the active
course via core.course_context.set_active_course() - nothing else.

This module owns no course content, no activity rendering, no
persistence calls, and no course-specific logic: every course it lists
is generic CourseConfig data, and progress shown on a card is read
through the exact same core.learning_path functions the rest of the
platform already uses - never invented just to fill a card.
"""

from __future__ import annotations

import streamlit as st

from core.course_context import set_active_course
from core.course_loader import CourseConfig, discover_courses
from core.learning_path import get_activity_status, get_learning_path, has_any_progress

_CARDS_PER_ROW = 2
_DESCRIPTION_MAX_CHARS = 110


def _short_description(description: str) -> str:
    """Collapse a course's (possibly multi-sentence, multi-paragraph)
    course.yaml description down to one short display line, without
    touching the underlying YAML - the full description still renders
    in full on that course's own Home page.
    """
    first_sentence = " ".join(description.split()).split(". ")[0].rstrip(".")
    if len(first_sentence) > _DESCRIPTION_MAX_CHARS:
        return first_sentence[:_DESCRIPTION_MAX_CHARS].rsplit(" ", 1)[0] + "…"
    return first_sentence + "."


def _progress_caption(course: CourseConfig) -> str:
    """A short, honest progress line for a course card - reuses the
    exact same course.learning_path lookups components.layout's own
    progress summary uses, never a fabricated percentage or record."""
    path = get_learning_path(course)
    if not path:
        return "No learning activities yet"
    completed = sum(1 for activity in path if get_activity_status(course, activity) == "completed")
    if completed == 0:
        return "Not started"
    if completed == len(path):
        return "Completed"
    return f"{completed} of {len(path)} completed"


def _cta_label(course: CourseConfig) -> str:
    """Pick a CTA label from the learner's actual generic progress state
    for this course - never a course-specific hardcoded string."""
    path = get_learning_path(course)
    if not path:
        return "Enter Course →"
    if not has_any_progress(course):
        return "Start Learning →"
    completed = sum(1 for activity in path if get_activity_status(course, activity) == "completed")
    if completed == len(path):
        return "Review Course →"
    return "Continue →"


def _render_course_card(course: CourseConfig) -> None:
    path = get_learning_path(course)
    with st.container(border=True):
        st.markdown(
            f"<div style='font-size:2.75rem; line-height:1; margin-bottom:0.25rem;'>{course.icon}</div>",
            unsafe_allow_html=True,
        )
        st.markdown(f"#### {course.title}")
        st.markdown(
            f"<div style='min-height:2.6em; color:var(--text-color-secondary, inherit); opacity:0.85;'>"
            f"{_short_description(course.description)}</div>",
            unsafe_allow_html=True,
        )
        if path:
            st.caption(f"{len(path)} activities  ·  {_progress_caption(course)}")
        else:
            st.caption(_progress_caption(course))
        st.write("")
        if st.button(_cta_label(course), key=f"hub_enter_{course.id}", use_container_width=True):
            set_active_course(course)
            st.rerun()


def render_course_hub() -> None:
    """Render the Course Hub: a centered title, subtitle, and one
    compact card per discovered course. Entirely generic - adding a
    third course under courses/ makes it appear here automatically,
    wrapping into additional rows of the same card layout, with no
    change to this function.
    """
    left, center, right = st.columns([1, 3, 1])
    with center:
        st.markdown(
            "<div style='text-align:center; font-size:2.75rem; line-height:1;'>🎓</div>",
            unsafe_allow_html=True,
        )
        st.markdown("<h2 style='text-align:center; margin-top:0.25rem;'>Course Hub</h2>", unsafe_allow_html=True)
        st.markdown(
            "<p style='text-align:center; opacity:0.75; margin-top:-0.5rem;'>"
            "Choose a learning journey and start building real skills.</p>",
            unsafe_allow_html=True,
        )
        st.write("")

        courses = discover_courses()
        if not courses:
            st.info("No courses are available yet.")
            return

        for row_start in range(0, len(courses), _CARDS_PER_ROW):
            row_courses = courses[row_start:row_start + _CARDS_PER_ROW]
            columns = st.columns(_CARDS_PER_ROW)
            for column, course in zip(columns, row_courses):
                with column:
                    _render_course_card(course)
