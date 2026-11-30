"""Entry point for the Interactive University Learning Platform.

This file only configures the page and wires up navigation. All rendering
logic lives in components/ and pages/.
"""

import os

import streamlit as st

from components.course_hub import render_course_hub
from core.course_context import get_active_course, has_active_course, set_active_course
from core.course_loader import load_course
from core.navigation import build_navigation
from core.persistence import run_persistence_lifecycle

# Developer/CI override: set ACTIVE_COURSE_ID to always resolve to that
# exact course and skip the Course Hub entirely - no per-course branching,
# just a direct load through the same generic load_course() every normal
# selection uses. Re-applied on every rerun (harmless - set_active_course()
# on the course already active is a no-op), so it stays in effect for the
# whole session. An invalid override is NOT caught here: load_course()'s
# own CourseNotFoundError/CourseConfigError propagates, naming the
# requested course ID, rather than silently falling back to Computer
# Networks.
_override_course_id = os.environ.get("ACTIVE_COURSE_ID")
if _override_course_id:
    set_active_course(load_course(_override_course_id))

if has_active_course():
    # Normal in-course flow: either the developer override above just
    # fired, or the learner already picked a course via the Course Hub
    # (see components/course_hub.py) earlier this session.
    course = get_active_course()

    st.set_page_config(
        page_title=f"{course.title} | Interactive Learning Platform",
        page_icon=course.icon,
        layout="wide",
    )

    # Runs on every page navigation (this function executes on every rerun
    # of this multi-page app) - hydrates persisted progress once per
    # course per browser session on first load, and auto-saves whenever
    # mission_states has genuinely changed since the last check. See
    # core/persistence.py for the full lifecycle, including how it keeps
    # each course's activity state isolated when the active course
    # changes mid-session.
    st.session_state["_persistence_status"] = run_persistence_lifecycle(course)

    pg = build_navigation(course)
    pg.run()
else:
    # No course selected yet this session, and no developer override -
    # this is the normal landing experience for a learner: show the
    # Course Hub and stop. Picking a course there calls
    # set_active_course() and reruns, at which point the branch above is
    # taken instead.
    st.set_page_config(
        page_title="Course Hub | Interactive Learning Platform",
        page_icon="🎓",
        layout="wide",
    )
    # Routed through st.Page/st.navigation (with the nav chrome hidden)
    # rather than a bare render_course_hub() call, specifically so
    # Streamlit's own legacy auto-multipage behavior (which otherwise
    # lists every pages/*.py file in the sidebar whenever st.navigation()
    # hasn't run yet this rerun) never kicks in here - without this, the
    # learner would see the in-course sidebar (Learn/Concepts/Progress/
    # Sandbox) before ever picking a course.
    hub_page = st.Page(render_course_hub, title="Course Hub", icon="🎓", url_path="hub", default=True)
    st.navigation([hub_page], position="hidden").run()