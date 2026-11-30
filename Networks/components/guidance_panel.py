"""Reusable contextual guidance panel.

A small, consistent set of styled message blocks for guiding a student
through an interactive activity: what to do, why, what happened, and what
to try next. Used by components.computer_networks.guided_network_task and any future guided
activity that wants the same visual vocabulary - not tied to networking
content in any way, so it's reusable well beyond this course.

Pure presentation, no state of its own.
"""

from __future__ import annotations

import streamlit as st


def render_instruction(text: str, why: str | None = None) -> None:
    """🧭 What to do right now, and optionally why it matters."""
    with st.container(border=True):
        st.markdown(f"🧭 **Your next step**\n\n{text}")
        if why:
            st.caption(f"**Why?** {why}")


def render_task_intro(instruction: str, why: str | None = None, look_for: str | None = None) -> None:
    """🧭 Task + 💡 why + 🔎 what to look for, combined into one intro block.

    The "before" half of the platform's standard guided-activity pattern:
    tell the student what to do, why it matters, and what to watch for
    before they act - paired with render_success (or render_think_again)
    for the "after" half once they have.
    """
    with st.container(border=True):
        st.markdown(f"🧭 **Your task**\n\n{instruction}")
        if why:
            st.caption(f"**💡 Why?** {why}")
        if look_for:
            st.caption(f"**🔎 Look for:** {look_for}")


def render_explanation(text: str) -> None:
    """💡 A short explanation of a concept, independent of success/failure."""
    st.info(f"💡 {text}")


def render_success(text: str, next_step: str | None = None) -> None:
    """✅ Positive feedback after a correct action, optionally with what's next."""
    with st.container(border=True):
        st.markdown(f"✅ **Nice!**\n\n{text}")
        if next_step:
            st.markdown(f"➡️ **Next:** {next_step}")


def render_think_again(text: str) -> None:
    """⚠️ Gentle redirection after an action that isn't quite right yet."""
    st.warning(f"⚠️ {text}")


def render_observation(text: str) -> None:
    """🔎 Something the student should notice, distinct from an explanation."""
    st.info(f"🔎 {text}")


def render_next_step(text: str) -> None:
    """➡️ A standalone pointer to what to try next."""
    st.caption(f"➡️ **Next:** {text}")


def render_progressive_hints(hints: list[str]) -> None:
    """💡 A stack of increasingly explicit hints (light → near-solution),
    each in its own independently-openable, collapsed-by-default
    expander - a struggling learner can open every hint in sequence; a
    learner who doesn't need them never has to see any. Needs no state
    of its own: Streamlit's own expander open/closed state already
    provides "reveal only what I ask for."
    """
    if not hints:
        return
    for i, hint in enumerate(hints, start=1):
        with st.expander(f"💡 Hint {i}"):
            st.markdown(hint)