"""Reusable UI building blocks for the platform shell.

These functions contain presentation logic only. Page files should stay thin
and delegate rendering to functions defined here so that other courses can
reuse the same shell later.
"""

import streamlit as st

from core.course_loader import CourseConfig
from core.learning_path import get_continue_learning_target, get_activity_stage_progress, get_learning_path, get_activity_status, get_type_label, has_any_progress


# The page any "start/continue/review a mission" action ultimately lands
# on. Kept as one constant so every caller stays in sync with
# pages/missions.py's own hand-off handling (the same "requested_mission_id"
# session_state key core.mission_engine's completion stage already uses).
MISSIONS_PAGE_PATH = "pages/missions.py"


def render_header(title: str, subtitle: str) -> None:
    """Render the course title and subtitle at the top of a page."""
    st.title(title)
    st.caption(subtitle)


SANDBOX_PAGE_PATH = "pages/sandbox.py"
CONCEPTS_PAGE_PATH = "pages/concepts.py"


def go_to_mission(mission_id: str) -> None:
    """Hand off to the Missions page and open a specific mission there -
    from ANY page, not just Home. Reuses the exact same session_state key
    core.mission_engine's completion-stage handler already writes to
    request a mission switch (see core/mission_engine.py and
    pages/missions.py) - every caller (Home, Concepts, ...) is one more
    user of that same generic hand-off, never a second navigation
    mechanism of its own.
    """
    st.session_state["requested_mission_id"] = mission_id
    st.switch_page(MISSIONS_PAGE_PATH)


def go_to_sandbox_tool(entry_id: str) -> None:
    """Hand off to the Sandbox page and open a specific tool there.

    Reuses the exact same session_state key pages/sandbox.py's own
    "Open ->" buttons already write - this is the same generic hand-off
    every Sandbox card already triggers, not a second mechanism.
    """
    st.session_state["sandbox_viewing_entry_id"] = entry_id
    st.switch_page(SANDBOX_PAGE_PATH)


def go_to_course_hub() -> None:
    """Return to the Course Hub - clears the active course (see
    core.course_context) and reruns; app.py then shows the Hub again,
    since no course is active. Touches only which course is active,
    never any course's saved progress or in-session activity state
    (see core.persistence's course-switch handling) - re-entering the
    same course afterward resumes exactly where it was left.
    """
    from core.course_context import clear_active_course
    clear_active_course()
    st.rerun()


def go_to_concept(concept_id: str) -> None:
    """Hand off to the Concepts page and open a specific concept's detail
    view there - the same generic hand-off pages/concepts.py's own
    browse/search results already trigger, reused here so Learn's
    Concepts-Covered popover (and any future caller) never needs a
    second navigation mechanism of its own.
    """
    st.session_state["concepts_viewing_id"] = concept_id
    st.switch_page(CONCEPTS_PAGE_PATH)


def render_continue_learning(course: CourseConfig) -> None:
    """Render a working 'Continue Learning' card, driven entirely by
    core.learning_path - never a hard-coded mission or a fabricated
    progress percentage.
    """
    path = get_learning_path(course)
    if not path:
        st.subheader("▶ Continue Learning")
        st.info("No learning activities are available yet for this course.")
        return

    target = get_continue_learning_target(course)

    if target is None:
        if has_any_progress(course):
            st.subheader("🎉 You're all caught up!")
            with st.container(border=True):
                st.markdown("You've completed all currently available learning activities.")
                if st.button("Review Learning Path", key="home_review_learning_path"):
                    st.switch_page(MISSIONS_PAGE_PATH)
            return
        # An empty path with no progress shouldn't be reachable (handled
        # above), but fall through safely rather than showing nothing.
        st.subheader("▶ Continue Learning")
        st.info("No learning activities are available yet for this course.")
        return

    status = get_activity_status(course, target)
    is_new = status == "not_started" and not has_any_progress(course)

    st.subheader("🚀 Start Learning" if is_new else "▶ Continue Learning")
    with st.container(border=True):
        st.caption(get_type_label(target.type))
        st.markdown(f"**{target.title}**")
        if target.short_description:
            st.caption(target.short_description)

        stage_progress = get_activity_stage_progress(course, target)
        if stage_progress:
            current, total = stage_progress
            st.progress(current / total, text=f"Stage {current} of {total}")
        elif status == "in_progress":
            st.caption("In Progress")

        if is_new:
            st.markdown("Your first step into this course.")
            button_label = "Start →"
        elif status == "in_progress":
            st.markdown("Continue from where you left off.")
            button_label = "Continue →"
        else:
            st.markdown("Continue to the next activity.")
            button_label = "Continue →"

        if st.button(button_label, key="home_continue_learning"):
            go_to_mission(target.id)


def render_progress_summary(course: CourseConfig) -> None:
    """Render an honest overall progress summary - a real completed/total
    count, never a fabricated percentage.

    The noun ("activities", "experiences", ...) is read from the course's
    own `activity_noun` metadata (defaulting to "activities") rather than
    hard-coded here or branched on course id - a course whose top-level
    learning units are called something else just sets that one field.
    """
    st.subheader("Your Progress")
    path = get_learning_path(course)
    if not path:
        st.caption("No learning activities are available yet for this course.")
        return
    completed = sum(1 for activity in path if get_activity_status(course, activity) == "completed")
    total = len(path)
    noun = str(course.raw.get("activity_noun", "activities")).strip() or "activities"
    st.progress(completed / total if total else 0, text=f"{completed} of {total} {noun} completed")


def render_how_it_works(course: CourseConfig) -> None:
    """A compact, collapsible "How This Course Works" orientation for a
    first-time learner - the same structure and explanations for every
    course (Learn/Concepts/Sandbox are genuinely generic platform
    concepts), with only the unit noun ("experiences", "activities", ...)
    and a couple of course-flavored example lines pulled from that
    course's own metadata, never hard-coded per course id.

    Starts expanded for a learner with no progress yet (exactly who this
    is for) and collapsed for a returning learner, so it orients without
    permanently taking up Home page space.
    """
    unit_noun = str(course.raw.get("activity_noun", "activities")).strip() or "activities"
    walkthrough_meta = course.raw.get("walkthrough", {}) or {}
    unit_group = str(walkthrough_meta.get("unit_group", "arcs")).strip() or "arcs"
    example_line = walkthrough_meta.get("example_line")

    with st.expander("📋 How This Course Works", expanded=not has_any_progress(course)):
        st.markdown(
            f"**Learn**, **Concepts**, and **Sandbox** (left sidebar) are three different "
            f"ways to engage with {course.title} - use the one that fits what you're trying "
            f"to do right now."
        )

        learn_tab, concepts_tab, sandbox_tab = st.tabs(["📚 Learn", "🧭 Concepts", "🧪 Sandbox"])

        with learn_tab:
            st.markdown(
                f"The **guided learning experience**. {course.title} is organized into "
                f"{unit_group}, each broken into a sequence of {unit_noun} you move through "
                f"in order - one stage at a time, with a **Next** button that unlocks once "
                f"you've actually done something on the current stage (answered a question, "
                f"tried a control, made a choice)."
            )
            if example_line:
                st.caption(example_line)
            st.markdown(
                "- A progress bar on each card shows **Stage _x_ of _y_** while you're partway "
                "through it.\n"
                "- Once you finish one, the platform automatically knows what's next - the "
                "**Continue Learning** card below always picks up exactly where you left off.\n"
                "- Some activities show a small **📚** button - open it to see the Concepts this "
                "activity touches, and jump straight to any of them without losing your place."
            )
            st.page_link(MISSIONS_PAGE_PATH, label="Go to Learn", icon="📚")

        with concepts_tab:
            st.markdown(
                "A **structured reference**, independent of the guided sequence - use it to "
                "look something up, refresh your memory, or explore ahead of where Learn has "
                "taken you. Browse by topic, skill, or question, search directly, compare "
                "concepts side by side, or explore the knowledge map of how they connect."
            )
            st.markdown(
                "Every concept links back to where it's taught in Learn and, where one exists, "
                "to a related Sandbox tool - so you're never stuck reading about something with "
                "no way to go try it."
            )
            st.page_link(CONCEPTS_PAGE_PATH, label="Go to Concepts", icon="🧭")

        with sandbox_tab:
            st.markdown(
                "A **free experimentation space** - the same interactive tools used inside "
                "Learn, but with no required sequence and no right answer to reach. Open any "
                "tool and manipulate it however you like; nothing here affects your course "
                "progress."
            )
            st.page_link(SANDBOX_PAGE_PATH, label="Go to Sandbox", icon="🧪")

        st.divider()
        st.markdown(
            "**New here?** Use **Start Learning** below to begin at the first "
            f"{unit_noun[:-1] if unit_noun.endswith('s') else unit_noun}. **Coming back?** "
            "**Continue Learning** picks up right where you stopped - your progress is saved "
            "automatically in this browser."
        )


def render_home(course: CourseConfig) -> None:
    """Render the concise Home dashboard: header, an orientation
    walkthrough, Continue Learning, and a compact progress summary.
    Deliberately omits a nav-card "Explore" section - the left sidebar is
    already the app's primary navigation, so a second set of page-link
    cards here would just duplicate it.
    """
    if st.button("← Course Hub", key="home_course_hub"):
        go_to_course_hub()
    render_header(course.title, course.description)
    render_how_it_works(course)
    st.divider()
    render_continue_learning(course)
    st.divider()
    render_progress_summary(course)

    from components.progress_backup_ui import render_compact_save_load, render_safety_notice
    render_compact_save_load(course, key_prefix="home")
    render_safety_notice(compact=True)


def render_placeholder(title: str, message: str) -> None:
    """Render a simple placeholder for sections not implemented yet."""
    st.title(title)
    st.info(message)