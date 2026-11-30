"""Application navigation setup.

Defines the top-level pages of the platform and builds the Streamlit
navigation object. Course-specific behavior does not belong here; this
module only wires up the generic shell.
"""

import functools

import streamlit as st

from components.layout import render_home
from core.course_loader import CourseConfig


def build_navigation(course: CourseConfig) -> st.navigation:
    """Construct and return the Streamlit navigation for the app.

    Args:
        course: The currently loaded course, passed through to the Home page.
    """
    home_page = st.Page(
        functools.partial(render_home, course),
        title="Home",
        icon="🏠",
        url_path="home",
        default=True,
    )
    missions_page = st.Page("pages/missions.py", title="Learn", icon="📚")
    concepts_page = st.Page("pages/concepts.py", title="Concepts", icon="📚")
    progress_page = st.Page("pages/progress.py", title="Progress", icon="📊")
    sandbox_page = st.Page("pages/sandbox.py", title="Sandbox", icon="🧪")

    pages = [
        home_page,
        missions_page,
        concepts_page,
        progress_page,
        sandbox_page,
    ]

    return st.navigation(pages)