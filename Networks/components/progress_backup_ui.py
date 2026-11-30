"""Shared Save/Load Progress UI - one implementation reused identically
by the compact controls on Home and the full backup section on the
Progress page, so there is exactly one restore flow (preview -> confirm
-> replace) rather than two independently-maintained copies.

Every button here calls straight into core.persistence /
core.progress_schema - this module contains no persistence logic of its
own, only rendering.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from core.learning_path import get_learning_path
from core.mission_loader import load_mission
from core.persistence import export_progress, parse_uploaded_progress
from core.progress_schema import build_progress_summary, deserialize_progress, sanitize_for_restore
from core.stage_layout import layouts_for

SAFETY_NOTICE_TEXT = (
    "💾 Progress is saved automatically to this browser. Before clearing browsing data, "
    "site information, cookies, or switching browsers/devices, save a local progress backup "
    "from the Progress page."
)


def render_safety_notice(compact: bool = True) -> None:
    """The one reusable safety-notice component, shown subtly across
    Learn/Concepts/Progress/Sandbox - never a large warning banner."""
    if compact:
        st.caption(SAFETY_NOTICE_TEXT)
    else:
        st.info(SAFETY_NOTICE_TEXT)


def _real_activity_data(course):
    path = get_learning_path(course)
    real_ids = {a.id for a in path}
    stage_counts = {a.id: len(load_mission(course.id, a.id).stages) for a in path}
    titles = {a.id: a.title for a in path}
    return real_ids, stage_counts, titles


def _stage_layouts(course):
    """Layout records for missions that gained stages after they shipped (empty for every course that has none) - see core.stage_layout."""
    path = get_learning_path(course)
    return layouts_for({a.id: load_mission(course.id, a.id).stages for a in path})


def render_save_button(course, key: str) -> None:
    """A single, real download button - no intermediate "Save" click
    needed, since Streamlit's own download_button already handles the
    save-then-download interaction in one control."""
    mission_states = st.session_state.get("mission_states", {})
    content, filename = export_progress(course.id, course.title, mission_states, _stage_layouts(course))
    st.download_button("📥 Save Progress", data=content, file_name=filename, mime="application/json", key=key)


def render_load_flow(course, key_prefix: str) -> None:
    """The full upload -> validate -> preview -> confirm -> restore flow.
    Never silently overwrites current progress - always shows a
    current-vs-backup comparison and requires an explicit confirmation
    click."""
    state_key = f"{key_prefix}_pending_restore"
    uploaded = st.file_uploader("Upload a progress backup (.json)", type=["json"], key=f"{key_prefix}_uploader")

    if uploaded is not None and state_key not in st.session_state:
        real_ids, stage_counts, titles = _real_activity_data(course)
        result = parse_uploaded_progress(uploaded.getvalue(), course.id, course.title, real_ids, stage_counts, _stage_layouts(course))
        if not result["ok"]:
            st.error(f"❌ {result['error']}")
            return
        st.session_state[state_key] = {"payload": result["payload"], "warnings": result["warnings"]}

    pending = st.session_state.get(state_key)
    if not pending:
        return

    real_ids, stage_counts, titles = _real_activity_data(course)
    sanitized = sanitize_for_restore(pending["payload"], real_ids, stage_counts)
    backup_summary = build_progress_summary(sanitized, titles)

    current_mission_states = st.session_state.get("mission_states", {})
    current_completed = sum(1 for aid, s in current_mission_states.items() if aid in titles and s.get("completed_stages"))

    st.markdown("#### Restore Progress?")
    for w in pending["warnings"]:
        st.warning(f"⚠️ {w}")

    col1, col2 = st.columns(2)
    with col1:
        st.markdown(f"**Backup created:** {backup_summary['exported_date']}")
        st.markdown(f"**Backup completed:** {backup_summary['completed_count']} / {backup_summary['total_known_activities']} activities")
    with col2:
        st.markdown(f"**Current completed:** {current_completed} / {len(titles)} activities")

    confirm_col, cancel_col = st.columns(2)
    with confirm_col:
        if st.button("Replace Current Progress", key=f"{key_prefix}_confirm_restore", type="primary"):
            restored_states = deserialize_progress(sanitized)
            st.session_state["mission_states"] = restored_states
            del st.session_state[state_key]
            st.success("✅ Progress restored.")
            st.rerun()
    with cancel_col:
        if st.button("Cancel", key=f"{key_prefix}_cancel_restore"):
            del st.session_state[state_key]
            st.rerun()


def render_compact_save_load(course, key_prefix: str) -> None:
    """The compact Home-page version: a Save download button plus a
    'Load Progress' expander (kept collapsed by default) containing the
    same real upload/preview/confirm flow used on the Progress page -
    not a second, simplified restore implementation."""
    col1, col2 = st.columns(2)
    with col1:
        render_save_button(course, key=f"{key_prefix}_save")
    with col2:
        with st.popover("📤 Load Progress"):
            render_load_flow(course, key_prefix=f"{key_prefix}_load")


def render_backup_section(course) -> None:
    """The full '💾 Progress Backup' section for the Progress page."""
    st.subheader("💾 Progress Backup")
    status = st.session_state.get("_persistence_status", {"message": "Automatic browser saving: status unknown"})
    st.markdown(status["message"])
    st.caption("Your progress is saved anonymously to this browser. No account is required.")

    col1, col2 = st.columns(2)
    with col1:
        render_save_button(course, key="progress_page_save")
    with col2:
        st.caption("Download a portable backup of your learning progress. You can restore it later on another browser or device.")

    st.markdown("**📤 Load Progress**")
    render_load_flow(course, key_prefix="progress_page_load")

    st.warning(
        "⚠️ Because your progress is saved anonymously to this browser, clearing cookies, site "
        "information, or browsing data may remove access to your automatically saved progress. "
        "Download a Progress Backup before doing so."
    )