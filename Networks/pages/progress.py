"""The Progress page - the course's mastery/completion dashboard.

Genuinely distinct from Learn ("what should I learn next, browsing the
curriculum") - Progress answers "how far have I come, and what's left,"
using ONLY the existing progress/activity/concept data. It computes
nothing a page couldn't already derive from core.learning_path and
core.concept_registry - there is no second progress system here.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components.layout import go_to_mission, render_continue_learning
from core.concept_registry import get_categories, get_concepts
from core.course_context import get_active_course
from core.learning_path import (
    SECTION_METADATA,
    get_activity_stage_progress,
    get_activity_status,
    get_learning_path,
    get_type_label,
    group_by_section,
)
from core.mission_loader import MissionConfigError, MissionNotFoundError, load_mission

CAPSTONE_ACTIVITY_ID = "network_engineering_capstone"


# --- Data helpers (all derived, nothing hard-coded) ----------------------


def _overall_counts(course, path) -> dict[str, int]:
    statuses = [get_activity_status(course, a) for a in path]
    return {
        "total": len(path),
        "completed": statuses.count("completed"),
        "in_progress": statuses.count("in_progress"),
        "not_started": statuses.count("not_started") + statuses.count("locked"),
    }


def _section_progress(course, path) -> list[dict[str, Any]]:
    result = []
    for section_label, activities in group_by_section(path):
        statuses = [get_activity_status(course, a) for a in activities]
        completed = statuses.count("completed")
        total = len(activities)
        meta = SECTION_METADATA.get(section_label, {})
        result.append({
            "label": section_label, "icon": meta.get("icon", "📁"),
            "completed": completed, "total": total,
            "percent": round(100 * completed / total) if total else 0,
        })
    return result


def _activity_type_breakdown(course, path) -> list[dict[str, Any]]:
    by_type: dict[str, list] = {}
    for activity in path:
        by_type.setdefault(activity.type, []).append(activity)
    result = []
    for activity_type, activities in by_type.items():
        completed = sum(1 for a in activities if get_activity_status(course, a) == "completed")
        result.append({"type": activity_type, "label": get_type_label(activity_type), "completed": completed, "total": len(activities)})
    return result


def _concept_status(course, path, concept: dict[str, Any]) -> str:
    """Learned / In Progress / Not Started, derived purely from the
    real completion status of the concept's own linked activities - a
    concept is never "Learned" just because one activity was opened."""
    activity_ids = concept.get("activities", [])
    if not activity_ids:
        return "unknown"
    by_id = {a.id: a for a in path}
    statuses = [get_activity_status(course, by_id[aid]) for aid in activity_ids if aid in by_id]
    if not statuses:
        return "unknown"
    if all(s == "completed" for s in statuses):
        return "learned"
    if any(s in ("completed", "in_progress") for s in statuses):
        return "in_progress"
    return "not_started"


def _knowledge_areas(course, path) -> list[dict[str, Any]]:
    """Category-level (not individual-concept) mastery - "Addressing",
    "Routing", etc. - each marked complete only when every concept in
    that category is genuinely Learned."""
    result = []
    for category in get_categories(course):
        concepts_in_category = [c for c in get_concepts(course) if c["category"] == category["id"]]
        if not concepts_in_category:
            continue
        statuses = [_concept_status(course, path, c) for c in concepts_in_category]
        real_statuses = [s for s in statuses if s != "unknown"]
        if not real_statuses:
            continue
        if all(s == "learned" for s in real_statuses):
            badge = "✅"
        elif any(s in ("learned", "in_progress") for s in real_statuses):
            badge = "🟡"
        else:
            badge = "⚪"
        result.append({"label": category["label"], "icon": category["icon"], "badge": badge})
    return result


def _suggested_revisit(course, path) -> list[dict[str, Any]]:
    """At most 3 deterministic suggestions: in-progress activities first
    (most actionable), then the lowest-completion section with any
    progress at all - never a machine-learning-style recommendation,
    just simple rules over existing state."""
    suggestions = []
    in_progress = [a for a in path if get_activity_status(course, a) == "in_progress"]
    for activity in in_progress[:2]:
        suggestions.append({"title": activity.title, "reason": "In progress", "activity_id": activity.id})

    if len(suggestions) < 3:
        sections = _section_progress(course, path)
        started_sections = [s for s in sections if 0 < s["completed"] < s["total"]]
        started_sections.sort(key=lambda s: s["percent"])
        for section in started_sections:
            if len(suggestions) >= 3:
                break
            label = section["label"]
            already_suggested_titles = {s["title"] for s in suggestions}
            candidates = [a for a in path if a.section == label and get_activity_status(course, a) != "completed" and a.title not in already_suggested_titles]
            if candidates:
                suggestions.append({"title": candidates[0].title, "reason": f"{section['label']} - {section['percent']}% complete", "activity_id": candidates[0].id})
    return suggestions[:3]


def _capstone_phase(course) -> str | None:
    """The Capstone's current milestone name, derived from real session
    state (stage_index) mapped through the mission's own journey/milestone
    metadata - never a second, hard-coded phase list."""
    try:
        mission = load_mission(course.id, CAPSTONE_ACTIVITY_ID)
    except (MissionNotFoundError, MissionConfigError):
        return None
    state = st.session_state.get("mission_states", {}).get(CAPSTONE_ACTIVITY_ID)
    if not state:
        return None
    stage_index = state.get("stage_index", 0)
    if not (0 <= stage_index < len(mission.stages)):
        return None
    journey = mission.stages[stage_index].get("journey")
    if not journey:
        return None
    milestones = journey.get("milestones", [])
    current_index = journey.get("current_index", 0)
    if 0 <= current_index < len(milestones):
        return milestones[current_index]
    return None


def _completion_milestones(sections: list[dict[str, Any]]) -> list[str]:
    """A milestone per fully-completed section - genuinely derived from
    section completion, never an arbitrary hard-coded list."""
    return [f"{s['icon']} {s['label']} Complete" for s in sections if s["total"] > 0 and s["completed"] == s["total"]]


# --- Rendering --------------------------------------------------------


def _render_header(course, counts: dict[str, int]) -> None:
    st.title("📊 Your Progress")
    st.caption(course.description)
    total, completed = counts["total"], counts["completed"]
    percent = completed / total if total else 0
    st.progress(percent, text=f"{completed} / {total} learning experiences complete ({round(percent * 100)}%)")


def _render_top_metrics(counts: dict[str, int], type_count: int) -> None:
    col1, col2, col3, col4, col5 = st.columns(5)
    col1.metric("Learning Experiences", counts["total"])
    col2.metric("Completed", counts["completed"])
    col3.metric("In Progress", counts["in_progress"])
    col4.metric("Not Started", counts["not_started"])
    col5.metric("Learning Methods", type_count)


def _render_section_progress(sections: list[dict[str, Any]]) -> None:
    st.subheader("🗂️ Course Journey Progress")
    for section in sections:
        status_note = " · ✅ Complete" if section["total"] > 0 and section["completed"] == section["total"] else ""
        st.markdown(f"**{section['icon']} {section['label']}**{status_note}")
        st.progress(section["percent"] / 100, text=f"{section['completed']} / {section['total']} complete")


def _render_activity_type_breakdown(breakdown: list[dict[str, Any]]) -> None:
    st.subheader("🧩 Learning Method Breakdown")
    cols = st.columns(len(breakdown)) if breakdown else []
    for col, item in zip(cols, breakdown):
        with col:
            st.metric(item["label"], f"{item['completed']} / {item['total']}")


def _render_knowledge_areas(areas: list[dict[str, Any]]) -> None:
    st.subheader("🧠 Knowledge Areas")
    if not areas:
        st.caption("Knowledge-area tracking will appear here as concept metadata becomes available.")
        return
    cols = st.columns(2)
    for i, area in enumerate(areas):
        with cols[i % 2]:
            st.markdown(f"{area['icon']} {area['label']}  {area['badge']}")


def _render_concept_status_sample(course, path) -> None:
    st.subheader("📚 Concept Status")
    st.caption("A quick look at where you stand on some of this course's core concepts - see the full list on the Concepts page.")
    sample_ids = ["tcp_basics", "subnetting", "stp", "dns", "nat", "qos", "vlans", "tls_pki"]
    rows = []
    for cid in sample_ids:
        concept = next((c for c in get_concepts(course) if c["id"] == cid), None)
        if concept is None:
            continue
        status = _concept_status(course, path, concept)
        badge = {"learned": "✅ Learned", "in_progress": "🟡 In Progress", "not_started": "⚪ Not Started", "unknown": "⚪ Not Started"}[status]
        rows.append((concept["name"], badge))
    col1, col2 = st.columns(2)
    for i, (name, badge) in enumerate(rows):
        with (col1 if i % 2 == 0 else col2):
            st.markdown(f"**{name}** — {badge}")


def _render_suggested_revisit(suggestions: list[dict[str, Any]]) -> None:
    st.subheader("🔄 Suggested Revisit")
    if not suggestions:
        st.caption("Nothing urgent to revisit right now - nice work.")
        return
    for suggestion in suggestions:
        col1, col2 = st.columns([3, 1])
        with col1:
            st.markdown(f"**🔄 {suggestion['title']}**")
            st.caption(suggestion["reason"])
        with col2:
            if st.button("Go →", key=f"revisit_{suggestion['activity_id']}"):
                go_to_mission(suggestion["activity_id"])


def _render_capstone_status(course, path) -> None:
    """Renders nothing if this course has no network_engineering_capstone
    activity - callers must check for that first (see _render_progress)
    so the CN-specific section header itself never appears for a course
    that doesn't have this capstone."""
    capstone = next((a for a in path if a.id == CAPSTONE_ACTIVITY_ID), None)
    if capstone is None:
        return
    st.subheader("🏛️ Final Network Engineering Capstone")
    status = get_activity_status(course, capstone)
    if status == "completed":
        st.success("✅ Completed")
    elif status == "in_progress":
        st.warning("🟡 In Progress")
        phase = _capstone_phase(course)
        if phase:
            st.caption(f"Current phase: **{phase}**")
        stage_progress = get_activity_stage_progress(course, capstone)
        if stage_progress:
            current, total = stage_progress
            st.progress(current / total, text=f"Stage {current} of {total}")
    else:
        st.info("⚪ Not Started")
    if st.button("Go to Capstone →", key="capstone_go"):
        go_to_mission(CAPSTONE_ACTIVITY_ID)


def _render_milestones(milestones: list[str]) -> None:
    if not milestones:
        return
    st.subheader("🏁 Completion Milestones")
    for m in milestones:
        st.markdown(f"- {m}")


def _render_journey_summary(counts: dict[str, int]) -> None:
    st.subheader("🎉 Your Journey")
    col1, col2, col3 = st.columns(3)
    col1.metric("Completed", counts["completed"])
    col2.metric("In Progress", counts["in_progress"])
    col3.metric("Remaining", counts["not_started"])
    total = counts["total"]
    percent = round(100 * counts["completed"] / total) if total else 0
    if counts["completed"] == total and total > 0:
        st.success("🎉 Course Complete - every learning experience finished.")
    else:
        st.markdown(f"**You're {percent}% through the learning journey.**")


def _render_progress(course) -> None:
    path = get_learning_path(course)
    if not path:
        st.title("📊 Your Progress")
        st.info("No learning activities are available yet for this course.")
        return

    counts = _overall_counts(course, path)
    _render_header(course, counts)
    st.divider()

    _render_top_metrics(counts, type_count=len({a.type for a in path}))
    st.divider()

    render_continue_learning(course)
    st.divider()

    left_col, right_col = st.columns([3, 2], gap="large")
    sections = _section_progress(course, path)
    with left_col:
        _render_section_progress(sections)
    with right_col:
        _render_suggested_revisit(_suggested_revisit(course, path))

    st.divider()
    _render_activity_type_breakdown(_activity_type_breakdown(course, path))
    st.divider()

    know_col, concept_col = st.columns([1, 1], gap="large")
    with know_col:
        _render_knowledge_areas(_knowledge_areas(course, path))
    with concept_col:
        _render_concept_status_sample(course, path)

    if any(a.id == CAPSTONE_ACTIVITY_ID for a in path):
        st.divider()
        _render_capstone_status(course, path)

    milestones = _completion_milestones(sections)
    if milestones:
        st.divider()
        _render_milestones(milestones)

    st.divider()
    _render_journey_summary(counts)

    from components.progress_backup_ui import render_backup_section
    st.divider()
    render_backup_section(course)


_render_progress(get_active_course())