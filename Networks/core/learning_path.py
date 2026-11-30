"""Generic learning-activity progress and sequencing.

Determines a student's status on each learning activity in a course, and
what to show for "Continue Learning" on the Home page. Only "mission"
activities exist today, but the LearningActivity/status model here is
intentionally generic - so a future "story", "lab", or "challenge"
activity type can be added to the learning path without another
navigation rewrite - rather than being hard-coded around missions
specifically.

This module owns no rendering and no new progress state of its own: it
only reads course/mission metadata via core.course_loader /
core.mission_loader, and progress via st.session_state["mission_states"]
(the same state core.mission_engine already owns and updates), returning
plain data for pages to display however they like.

    Home / Missions pages
          v
    core.learning_path (this module) - reads metadata + progress,
    returns plain data, decides nothing about rendering
          v
    core.course_loader / core.mission_loader - metadata
    st.session_state["mission_states"] - progress (owned by core.mission_engine)
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

import streamlit as st

from core.activity_state import get_activity_state
from core.course_loader import CourseConfig
from core.mission_loader import MissionConfig, MissionLoadError, load_mission

ActivityStatus = Literal["locked", "not_started", "in_progress", "completed"]

# Central switch for prerequisite-based locking across the whole course.
#
# Set to False: every activity is freely accessible regardless of its
# prerequisites - the current development-phase behavior. Prerequisite
# metadata (LearningActivity.prerequisites, read from each activity's own
# YAML) is still loaded and still available via _prerequisites_met() and
# get_prerequisite_titles() - nothing about that data model changes.
#
# Set to True: get_activity_status() again returns "locked" for any
# activity whose prerequisites aren't completed, and pages/missions.py's
# locked-card rendering (which is driven entirely by that status value,
# not a separate check) resumes automatically. No other code needs to
# change to flip this back.
ENFORCE_PREREQUISITES = False


@dataclass(frozen=True)
class LearningActivity:
    """A single item in a course's learning path.

    `type` is "mission" or "story" today; kept as a plain string (rather
    than an enum closed over just missions) specifically so a future
    "lab"/"challenge" activity can be introduced by adding a new branch
    where activities are built, not by changing this shape.

    `section` is a display-only grouping label (e.g. "Foundations",
    "Network Infrastructure") for organizing the Learn page - purely
    metadata, not used for ordering or access control. An activity with
    no `section` in its YAML gets an empty string, which callers should
    treat as "ungrouped" rather than erroring.

    `arc` is a second, higher-priority display-only grouping label (e.g.
    "Arc 2 — The Language of Data") for courses whose activities are
    themselves grouped into named arcs of several "experiences" each -
    see group_by_section()'s arc-over-section precedence below. Like
    `section`, it's read straight from the activity's own YAML
    (`arc:`) with no separate title registry anywhere: the string in the
    YAML *is* the displayed heading, so there is exactly one authoritative
    place that defines it. An activity with no `arc` gets an empty
    string, exactly like `section`.
    """

    id: str
    type: str
    title: str
    short_description: str
    difficulty: str
    estimated_time: int
    section: str = ""
    arc: str = ""
    concepts: list[str] = field(default_factory=list)
    prerequisites: list[str] = field(default_factory=list)


# Shared display labels for activity.type, used by both the Learn page's
# cards and the Home page's Continue Learning card so the two never drift
# out of sync with each other.
TYPE_LABELS: dict[str, str] = {
    "mission": "🎯 MISSION",
    "story": "📖 STORY",
    "puzzle": "🧩 PUZZLE",
    "investigation": "🕵️ INVESTIGATION",
    "lab": "🧪 LAB",
    "workshop": "🌐 WORKSHOP",
    "capstone": "🎓 CAPSTONE",
}


def get_type_label(activity_type: str) -> str:
    """Return the display label for an activity type, falling back to a
    reasonable default for any future type this dict doesn't know about
    yet (e.g. "lab", "challenge") rather than showing nothing.
    """
    return TYPE_LABELS.get(activity_type, activity_type.upper())


def _activity_from_mission(mission: MissionConfig) -> LearningActivity:
    return LearningActivity(
        id=mission.id,
        type=str(mission.raw.get("type", "mission")),
        title=mission.title,
        short_description=str(mission.raw.get("short_description", "")).strip(),
        difficulty=mission.difficulty,
        estimated_time=mission.estimated_time,
        section=str(mission.raw.get("section", "")).strip(),
        arc=str(mission.raw.get("arc", "")).strip(),
        concepts=list(mission.concepts),
        prerequisites=list(mission.raw.get("prerequisites") or []),
    )


def get_learning_path(course: CourseConfig) -> list[LearningActivity]:
    """Return every available learning activity in course order.

    Uses course.mission_order as the canonical sequence, silently
    skipping any entry that doesn't have a loadable mission file yet -
    course.yaml can list aspirational future missions (a story, a lab)
    without breaking navigation for the ones that already exist.
    """
    activities = []
    for activity_id in course.mission_order:
        try:
            mission = load_mission(course.id, activity_id)
        except MissionLoadError:
            continue
        activities.append(_activity_from_mission(mission))
    return activities


def _total_stages(course: CourseConfig, activity: LearningActivity) -> int | None:
    try:
        mission = load_mission(course.id, activity.id)
    except MissionLoadError:
        return None
    return len(mission.stages)


def _mission_state(activity: LearningActivity) -> dict | None:
    """Delegates to the generic Activity State layer (core.activity_state)
    - reads the exact same st.session_state["mission_states"] backing
    store and returns the exact same object/shape as before; this is a
    pure indirection, not a behavior change.
    """
    return get_activity_state(activity.id)


def _is_completed(course: CourseConfig, activity: LearningActivity) -> bool:
    """Whether the student has reached this activity's final (completion)
    stage. core.mission_engine's completion-stage handler adds that
    stage's index to completed_stages every time it renders, so reaching
    it once is enough - the student doesn't need to click any particular
    button on it.
    """
    state = _mission_state(activity)
    if not state:
        return False
    total = _total_stages(course, activity)
    if total is None:
        return False
    return (total - 1) in state.get("completed_stages", set())


def _prerequisites_met(activity: LearningActivity, course: CourseConfig, path_by_id: dict[str, LearningActivity]) -> bool:
    for prereq_id in activity.prerequisites:
        prereq = path_by_id.get(prereq_id)
        if prereq is None:
            # An unknown/not-yet-implemented prerequisite id shouldn't
            # permanently lock an activity - only block on prerequisites
            # that are actually part of the current learning path.
            continue
        if not _is_completed(course, prereq):
            return False
    return True


def get_activity_status(course: CourseConfig, activity: LearningActivity) -> ActivityStatus:
    """Return this activity's status for the current student.

    Prerequisite locking is gated on ENFORCE_PREREQUISITES: when it's
    False (current default), this never returns "locked", regardless of
    what an activity's own prerequisites list says - see
    ENFORCE_PREREQUISITES's docstring above for how to reverse this.
    """
    if ENFORCE_PREREQUISITES:
        path_by_id = {a.id: a for a in get_learning_path(course)}
        if not _prerequisites_met(activity, course, path_by_id):
            return "locked"
    if _is_completed(course, activity):
        return "completed"
    if _mission_state(activity) is None:
        return "not_started"
    return "in_progress"


def get_activity_stage_progress(course: CourseConfig, activity: LearningActivity) -> tuple[int, int] | None:
    """Return (current_stage_number, total_stages), both 1-indexed for
    display, if the activity has been started - otherwise None. Never
    fabricates a percentage; stage counts are the only progress detail
    the current architecture actually tracks.
    """
    state = _mission_state(activity)
    if state is None:
        return None
    total = _total_stages(course, activity)
    if total is None:
        return None
    current = min(state.get("stage_index", 0) + 1, total)
    return current, total


def get_prerequisite_titles(course: CourseConfig, activity: LearningActivity) -> list[str]:
    """Return the display titles of this activity's prerequisites, for
    showing "Requires: ..." on a locked card. Unknown prerequisite ids
    (not in the current learning path) are omitted, matching
    _prerequisites_met's treatment of them as non-blocking.
    """
    path_by_id = {a.id: a for a in get_learning_path(course)}
    return [path_by_id[pid].title for pid in activity.prerequisites if pid in path_by_id]


def get_continue_learning_target(course: CourseConfig) -> LearningActivity | None:
    """Return the activity 'Continue Learning' should point to.

    Preference order:
      1. An activity already in progress - never auto-advance away from
         unfinished work just because a later activity exists.
      2. The first available (unlocked) not-started activity, in course order.
      3. None, if every available activity is already completed (or the
         only remaining ones are locked) - the caller shows "all caught up".
    """
    path = get_learning_path(course)
    for activity in path:
        if get_activity_status(course, activity) == "in_progress":
            return activity
    for activity in path:
        if get_activity_status(course, activity) == "not_started":
            return activity
    return None


def get_next_activity(course: CourseConfig, current_activity_id: str) -> LearningActivity | None:
    """Return the activity immediately following `current_activity_id` in
    the course's learning path order, or None if it's the last available
    activity (or isn't found in the path at all).

    This is the single, generic mechanism behind every "next activity"
    completion button in the course: Mission-to-Mission,
    Mission-to-Story, Story-to-Mission, and Story-to-Story all resolve
    through this exact same course-order lookup - nothing here assumes
    what kind of activity comes before or after another. Callers should
    treat a None return as "no more available activities right now," not
    an error.
    """
    path = get_learning_path(course)
    for index, activity in enumerate(path):
        if activity.id == current_activity_id:
            if index + 1 < len(path):
                return path[index + 1]
            return None
    return None


def has_any_progress(course: CourseConfig) -> bool:
    """Whether the student has started anything at all in this course -
    used to distinguish "brand new student" framing from "everything's
    already completed" framing, since get_continue_learning_target()
    returns None in both cases.
    """
    return any(
        get_activity_status(course, activity) in ("in_progress", "completed")
        for activity in get_learning_path(course)
    )


# --- Section grouping (shared by Learn and Progress) ------------------
#
# SECTION_METADATA is purely additive display metadata (an icon and a
# short description) - the actual section GROUPING always comes from
# each activity's own `section` field (set in its mission YAML), never
# from this dict. An activity whose section isn't listed here still
# groups and displays correctly, just without an icon/description -
# this dict is never a source of truth for which sections exist.

SECTION_METADATA: dict[str, dict[str, str]] = {
    "Foundations": {"icon": "🌱", "description": "The basics: devices, Wi-Fi, and what happens when you open a website."},
    "Network Architecture": {"icon": "🏫", "description": "How campus networks and routers are actually built."},
    "Performance & Connectivity": {"icon": "⚡", "description": "Why connections lag, and why devices sometimes can't reach the Internet."},
    "Addressing & Internet Access": {"icon": "🌐", "description": "Sharing one Internet connection, and planning IP address space."},
    "Security": {"icon": "🛡️", "description": "Blocking unwanted traffic and investigating suspicious activity."},
    "Enterprise Switching": {"icon": "🏗️", "description": "Segmenting a switched network and keeping it loop-free."},
    "Network Services": {"icon": "🌐", "description": "How the Internet turns a name into an address."},
    "Advanced Networking": {"icon": "🌍", "description": "Beyond IPv4 - the next generation of IP addressing."},
    "Data Link Layer": {"icon": "🔗", "description": "How networks detect and correct errors, and share a medium without chaos."},
    "Transport Layer": {"icon": "🌐", "description": "How TCP turns an unreliable network into a reliable end-to-end byte stream."},
    "Seeing the Whole Network": {"icon": "🧭", "description": "The map connecting everything you've learned into one layered system."},
    "Capstone Project": {"icon": "🏛️", "description": "Design, validate, break, and defend a real campus network using everything you've learned."},
    "Systems Overview": {"icon": "🧭", "description": "How everything you've learned fits together into one layered system."},
}


def _journey_group_key(activity: LearningActivity) -> str:
    """The label an activity groups under on the Learn page: its `arc`
    when it has one (a course built from named arcs of "experiences",
    e.g. Machine Learning), otherwise its `section` (a course grouped by
    flat topic sections, e.g. Computer Networks), otherwise "" (ungrouped
    - rendered as "Other Activities" by the caller). Arc takes priority
    purely because it's the coarser-grained label when both are present;
    today no activity actually sets both.
    """
    return activity.arc or activity.section


def group_by_section(path: list[LearningActivity]) -> list[tuple[str, list[LearningActivity]]]:
    """Group every activity by its journey label (arc if set, else
    section - see _journey_group_key), across the whole path (not just
    consecutive runs) - course order is preserved both between groups (by
    each label's first appearance) and within a group (the activities
    keep their original course-path order). An activity with no arc and
    no section (empty string) still gets its own group rather than being
    silently dropped or merged into a neighboring one.

    This is the single grouping function both Learn and Progress use -
    neither page recomputes section/arc membership independently.
    """
    order: list[str] = []
    groups: dict[str, list[LearningActivity]] = {}
    for activity in path:
        key = _journey_group_key(activity)
        if key not in groups:
            groups[key] = []
            order.append(key)
        groups[key].append(activity)
    return [(label, groups[label]) for label in order]