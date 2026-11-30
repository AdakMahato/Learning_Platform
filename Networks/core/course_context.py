"""Authoritative active-course context.

Establishes, for the duration of a browser session, which course is
currently active - so pages and components executed as separate
Streamlit scripts (app.py's docstring notes each page in pages/ is its
own script run) can retrieve the SAME course app.py already loaded,
instead of each independently hardcoding a course ID and reloading it
themselves.

This module stores only the active course's ID in st.session_state,
under one namespaced key - never a CourseConfig object - and resolves
it back to a CourseConfig through the existing, already-cached
core.course_loader.load_course() on every read. core.course_loader
remains the single source of truth for a course's actual content; this
module owns only "which course ID is active right now."

Contains no reference to any specific course - see CLAUDE.md's
course-agnostic core rule.
"""

from __future__ import annotations

import streamlit as st

from core.course_loader import CourseConfig, load_course

_ACTIVE_COURSE_ID_KEY = "_active_course_id"


class NoActiveCourseError(Exception):
    """Raised when get_active_course()/get_active_course_id() is called
    before any course has been established via set_active_course().
    """


def set_active_course(course: CourseConfig) -> None:
    """Establish `course` as the active course for this session.

    Stores only its ID - core.course_loader.load_course() remains the
    single source of truth for the course's actual content, and is
    already @st.cache_data-cached, so resolving the ID back to a
    CourseConfig on every read costs nothing beyond a cache lookup.
    """
    st.session_state[_ACTIVE_COURSE_ID_KEY] = course.id


def has_active_course() -> bool:
    """Whether a course has been established as active yet this
    session - a non-raising existence check, for callers (e.g. the
    Course Hub, app.py) that need to decide *whether* to call
    get_active_course() rather than simply calling it and handling
    NoActiveCourseError.
    """
    return _ACTIVE_COURSE_ID_KEY in st.session_state


def clear_active_course() -> None:
    """Un-establish the active course, returning this session to the
    "no course selected" state (see has_active_course()).

    Touches only the active-course-ID key - it deliberately does not
    reset persisted progress, in-session activity state, or anything
    else. Returning to the Course Hub and later re-selecting the same
    course must not lose that course's in-progress work.
    """
    st.session_state.pop(_ACTIVE_COURSE_ID_KEY, None)


def get_active_course_id() -> str:
    """Return the currently active course's ID.

    Raises NoActiveCourseError if no course has been established yet -
    this deliberately never falls back to a hardcoded course ID, since
    doing so would just reintroduce the hardcoding this module exists
    to remove.
    """
    course_id = st.session_state.get(_ACTIVE_COURSE_ID_KEY)
    if course_id is None:
        raise NoActiveCourseError(
            "No active course has been established yet - "
            "set_active_course() must be called (see app.py) before "
            "get_active_course() or get_active_course_id() can be used."
        )
    return course_id


def get_active_course() -> CourseConfig:
    """Return the currently active course, resolved through the
    existing cached load_course().

    Raises NoActiveCourseError if no course has been established yet
    (see get_active_course_id()); otherwise propagates any
    core.course_loader error (e.g. CourseNotFoundError,
    CourseConfigError) exactly as a direct load_course() call would.
    """
    return load_course(get_active_course_id())
