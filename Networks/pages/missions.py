"""Learn page.

A structured course dashboard - course header, Continue Learning,
a compact progress summary, and collapsible course sections of activity
cards - driven entirely by core.learning_path. Status (not started/in
progress/completed) and stage progress are read from real course/mission
metadata and session progress, never hard-coded. Prerequisite-based
locking is currently disabled course-wide (see
core.learning_path.ENFORCE_PREREQUISITES); every available activity is
directly accessible regardless of its prerequisites metadata, which is
still preserved for possible future re-enablement.

    Learn Home (header, Continue Learning, progress, collapsible sections)
          v
    student clicks Start / Continue / Review on a card
          v
    Mission Loader -> Mission Engine renders that activity
          v
    "Back to Learn" returns to the catalog

This page owns no simulation or teaching logic - every activity (mission,
story, puzzle, investigation, lab, or workshop alike, with no distinction
in how they're rendered) goes through core.activity_engine.render_activity(),
which dispatches by activity type to the appropriate Experience Engine -
today, every one of those types resolves to the same core.mission_engine
that Continue Learning on the Home page also uses. The Continue
Learning card itself is rendered via components.layout.render_continue_learning
- the exact same function the Home page calls - so the two can never drift
out of sync with each other.

SECTION_METADATA below is purely additive display metadata (an icon and a
short description per section label). It has no effect on course order,
activity IDs, or progress logic - removing an entry only means that
section's card falls back to a plain header with no icon/description,
never breaks rendering. Adding a new activity with a section name not yet
in this dict works the same way: it renders correctly today and only gets
richer once someone adds an entry for that label.
"""

from __future__ import annotations

import streamlit as st

from components.layout import render_continue_learning, render_progress_summary
from core.course_context import get_active_course, get_active_course_id
from core.learning_path import (
    SECTION_METADATA,
    LearningActivity,
    get_activity_stage_progress,
    get_activity_status,
    get_continue_learning_target,
    get_learning_path,
    get_prerequisite_titles,
    get_type_label,
    group_by_section,
)
from core.activity_engine import render_activity
from core.mission_loader import MissionConfigError, MissionNotFoundError, load_mission

_STATUS_LABELS: dict[str, str] = {
    "locked": "🔒 Locked",
    "not_started": "⚪ Not Started",
    "in_progress": "🔵 In Progress",
    "completed": "✅ Completed",
}
_STATUS_BUTTON_LABELS: dict[str, str] = {
    "not_started": "Start →",
    "in_progress": "Continue →",
    "completed": "Review →",
}

# Purely additive display metadata for known section labels - see module
# docstring. A section label not listed here still renders correctly,
# just without an icon/description.
st.session_state.setdefault("viewing_mission_id", None)
st.session_state.setdefault("missions_expanded_sections", {})

# Generic hand-off point for "open this mission" (see
# core.mission_engine._render_completion_stage and components.layout's
# Continue Learning card): whatever caller wants a specific mission opened
# only knows its ID, not how this page is structured, so it leaves that ID
# here rather than navigating directly.
requested_mission_id = st.session_state.pop("requested_mission_id", None)
if requested_mission_id:
    st.session_state["viewing_mission_id"] = requested_mission_id


# --- Data helpers -----------------------------------------------------


def _section_completion(course, activities: list[LearningActivity]) -> tuple[int, int]:
    completed = sum(1 for a in activities if get_activity_status(course, a) == "completed")
    return completed, len(activities)


def _section_contains(activities: list[LearningActivity], activity_id: str | None) -> bool:
    return activity_id is not None and any(a.id == activity_id for a in activities)


# --- Rendering: overview, journey, sections, cards ----------------------


def _render_activity_card(course, activity: LearningActivity, *, highlight_current: bool) -> None:
    status = get_activity_status(course, activity)
    with st.container(border=True):
        if highlight_current:
            st.caption("⭐ CONTINUE HERE")
        st.markdown(f"`{get_type_label(activity.type)}`")
        st.markdown(f"**{activity.title}**")
        # A fixed-height wrapper keeps cards visually aligned even though
        # descriptions genuinely range from ~40 to ~190 characters across
        # activities - the full text still renders and wraps, nothing is
        # truncated or hidden, only the reserved space is made consistent.
        st.markdown(
            f'<div style="min-height:3.6em; color: var(--text-color-secondary, gray); '
            f'font-size:0.85rem; line-height:1.2em;">{activity.short_description}</div>',
            unsafe_allow_html=True,
        )
        st.caption(f"{activity.difficulty.title()} · ~{activity.estimated_time} min")
        st.markdown(_STATUS_LABELS[status])

        if status == "in_progress":
            stage_progress = get_activity_stage_progress(course, activity)
            if stage_progress:
                current, total = stage_progress
                st.progress(current / total, text=f"Stage {current} of {total}")

        if status == "locked":
            # Unreachable while core.learning_path.ENFORCE_PREREQUISITES is
            # False (the current course-wide setting) - kept so locking
            # resumes automatically, with no changes needed here, if that
            # flag is ever flipped back on.
            prereq_titles = get_prerequisite_titles(course, activity)
            if prereq_titles:
                st.caption("Requires: " + ", ".join(prereq_titles))
            return

        button_label = _STATUS_BUTTON_LABELS[status]
        from core.concept_registry import resolve_activity_concepts
        valid_concepts = resolve_activity_concepts(get_active_course(), activity.concepts)
        if valid_concepts:
            action_col, concepts_col = st.columns([3, 2])
            with action_col:
                if st.button(button_label, key=f"missions_open_{activity.id}", use_container_width=True):
                    st.session_state["viewing_mission_id"] = activity.id
                    st.rerun()
            with concepts_col:
                _render_concepts_popover(valid_concepts, key_prefix=activity.id)
        else:
            # No activity.concepts string resolves to a real Concepts-page
            # entry yet - omit the Concepts control entirely rather than
            # showing an empty/broken-feeling popover (see Concept Link
            # Integrity: only expose a Concept when it has a real
            # destination).
            if st.button(button_label, key=f"missions_open_{activity.id}", use_container_width=True):
                st.session_state["viewing_mission_id"] = activity.id
                st.rerun()


def _render_concepts_popover(valid_concepts: list[dict], key_prefix: str) -> None:
    """A secondary, tap/click-accessible control (st.popover - not a
    hover-only tooltip, so it works the same on touch devices) showing the
    concepts an activity covers. `valid_concepts` is already filtered
    down to entries with a real Concepts-page destination (see
    core.concept_registry.resolve_activity_concepts) - every row here is
    a real, working link, never a dead end or plain unlinkable text.

    The trigger label is deliberately just "📚" - the column it sits in is
    narrow enough that "📚 Concepts" (plus the popover's own dropdown
    chevron) wraps onto two lines instead of fitting on one.
    """
    with st.popover("📚", use_container_width=True, help="Concepts covered"):
        st.markdown("**📚 Concepts Covered**")
        shown, rest = valid_concepts[:8], valid_concepts[8:]
        for i, concept in enumerate(shown):
            _render_concept_reference(concept, key=f"popover_{key_prefix}_{i}")
        if rest:
            with st.expander(f"+ {len(rest)} more"):
                for i, concept in enumerate(rest):
                    _render_concept_reference(concept, key=f"popover_{key_prefix}_rest_{i}")


def _render_concept_reference(concept: dict, key: str) -> None:
    """Render one resolved concept as a real, working link into the
    Concepts page.

    Deliberately ONE widget (a single full-width button whose own label
    carries both the concept name and the book icon) rather than a
    label in one column paired with a separate icon-button in a
    neighboring column. Two adjacent Streamlit columns don't share a
    height or a baseline - a bare markdown bullet and a button widget
    have different natural heights and vertical margins, so pairing them
    row-by-row drifts further out of alignment as more rows stack,
    which is exactly the "detached icon" symptom this replaces. A single
    button can't misalign against itself, so this is stable regardless
    of label length or how many concepts are listed.
    """
    if st.button(f"{concept['name']}  📖", key=key, help=f"Look up '{concept['name']}' in Concepts", use_container_width=True):
        from components.layout import go_to_concept
        go_to_concept(concept["id"])


def _render_activity_grid(course, activities: list[LearningActivity], current_id: str | None) -> None:
    columns_per_row = 3
    for row_start in range(0, len(activities), columns_per_row):
        row_activities = activities[row_start:row_start + columns_per_row]
        columns = st.columns(columns_per_row)
        for column, activity in zip(columns, row_activities):
            with column:
                _render_activity_card(course, activity, highlight_current=activity.id == current_id)


def _render_section(course, section_label: str, activities: list[LearningActivity], current_id: str | None) -> None:
    meta = SECTION_METADATA.get(section_label, {})
    icon = meta.get("icon", "")
    description = meta.get("description", "")
    completed, total = _section_completion(course, activities)
    is_complete = completed == total
    contains_current = _section_contains(activities, current_id)

    default_expanded = st.session_state["missions_expanded_sections"].get(section_label)
    if default_expanded is None:
        # First render: only the section holding the current activity
        # starts expanded, minimizing initial scrolling - every other
        # section (finished or not yet started) starts collapsed, still
        # one click away.
        default_expanded = contains_current

    header = f"{icon} {section_label}".strip() if section_label else "Other Activities"
    status_suffix = "✅" if is_complete else ""
    with st.expander(f"{header}  —  {completed} / {total} complete {status_suffix}", expanded=default_expanded):
        if description:
            st.caption(description)
        st.progress(completed / total if total else 0)
        _render_activity_grid(course, activities, current_id)


def _render_course_overview(course, path: list[LearningActivity]) -> None:
    """The compact left-column 'Where am I?' summary: dynamic activity/type
    counts, a reused progress bar (the exact same components.layout
    function Home calls, so the two numbers can never drift apart), and
    the reused Continue Learning card - no second progress or navigation
    system, just the existing generic mechanisms rendered narrower.
    """
    st.subheader("Course Overview")
    total = len(path)
    types_used = len({a.type for a in path})
    col1, col2 = st.columns(2)
    col1.metric("Learning Experiences", total)
    col2.metric("Learning Methods", types_used)

    st.divider()
    render_progress_summary(course)
    from components.progress_backup_ui import render_safety_notice
    render_safety_notice(compact=True)

    st.divider()
    render_continue_learning(course)


def _render_course_journey(course, path: list[LearningActivity]) -> None:
    st.subheader("🗂️ Course Journey")
    current = get_continue_learning_target(course)
    current_id = current.id if current else None

    col1, col2, _ = st.columns([1, 1, 2])
    if col1.button("Expand all", key="missions_expand_all"):
        for section_label, _ in group_by_section(path):
            st.session_state["missions_expanded_sections"][section_label] = True
        st.rerun()
    if col2.button("Collapse all", key="missions_collapse_all"):
        for section_label, _ in group_by_section(path):
            st.session_state["missions_expanded_sections"][section_label] = False
        st.rerun()

    for section_label, section_activities in group_by_section(path):
        _render_section(course, section_label, section_activities, current_id)


def _render_catalog() -> None:
    try:
        course = get_active_course()
    except Exception as exc:  # noqa: BLE001 - surface any course-load failure clearly
        st.error(f"Couldn't load the course: {exc}")
        return

    path = get_learning_path(course)
    if not path:
        st.title(f"📚 {course.title}")
        st.info("No learning activities are available yet for this course.")
        return

    st.title(f"📚 {course.title}")
    st.caption(course.description)
    st.divider()

    # A ~1:3 column split keeps the course journey - what the student can
    # actually learn - as the dominant visual area, while the overview
    # column stays reachable without scrolling past it. Streamlit stacks
    # st.columns vertically on narrow viewports on its own, so this same
    # call also produces the required mobile "overview, then journey"
    # stacked layout with no separate mobile-specific code path.
    overview_col, journey_col = st.columns([1, 3], gap="large")
    with overview_col:
        _render_course_overview(course, path)
    with journey_col:
        _render_course_journey(course, path)


def _render_active_mission() -> None:
    if st.button("← Back to Learn"):
        st.session_state["viewing_mission_id"] = None
        st.rerun()

    course_id = get_active_course_id()
    try:
        course = get_active_course()
    except Exception as exc:  # noqa: BLE001 - surface any course-load failure clearly
        st.error(f"Couldn't load the course: {exc}")
        course = None

    try:
        mission = load_mission(course_id, st.session_state["viewing_mission_id"])
    except (MissionNotFoundError, MissionConfigError) as exc:
        st.error(f"Couldn't load this activity: {exc}")
        st.caption("Go back to Learn and try a different one.")
    else:
        render_activity(mission, course)


if st.session_state["viewing_mission_id"] is None:
    _render_catalog()
else:
    _render_active_mission()