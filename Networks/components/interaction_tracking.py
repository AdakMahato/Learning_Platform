"""Shared, honest "did the learner actually interact with this component"
tracking - the single mechanism every Computer Architecture engine's
`require_completion: true` gate relies on (used the same way any future
course's components could use it too, since there is nothing CA-specific
here).

The rule this module exists to enforce: **rendering a component is never,
by itself, evidence of interacting with it.** Only a genuine learner
action is - a button click that actually runs a computation, a widget
whose value has genuinely changed from its initial default, a submitted
prediction. Every component decides what ITS OWN genuine action is and
calls `mark_interacted()` at exactly that point - never unconditionally
near the top of a render function, and never merely because a widget
currently holds its starting value (an unmoved slider, an untouched
checkbox, and a freshly-initialized register are not interaction
evidence, no matter how many times the surrounding stage re-renders).
"""

from __future__ import annotations

from typing import Any

import streamlit as st


def mark_interacted(instance_id: str, namespace: str) -> None:
    """Record that `instance_id` has now been genuinely interacted with.
    Call this ONLY at a point in the code that only executes as a
    consequence of a real learner action (inside a button's clicked
    branch, after a widget's on_change fires, after a value is confirmed
    to differ from its own starting default) - never unconditionally."""
    st.session_state.setdefault(f"{namespace}_instances", {})[instance_id] = True


def is_interacted(instance_id: str, namespace: str) -> bool:
    """Whether `instance_id` has recorded genuine interaction evidence -
    the function `is_complete(instance_id)` in every gated component
    should be exactly this, reading the same namespace `mark_interacted`
    writes to."""
    return instance_id in st.session_state.get(f"{namespace}_instances", {})


def track_change(key: str, current_value: Any, default_value: Any) -> bool:
    """For a widget with no natural button/on_change gate of its own:
    True once `current_value` has EVER differed from `default_value` in
    this session for this key - sticky, so a learner who changes a value
    and later returns it to the default doesn't lose credit for the
    genuine interaction that already happened. Must be called every
    render (the sticky flag lives in session_state under its own key,
    not the widget's), and typically paired with an `on_change=` on the
    widget so the check happens immediately after a real change, but
    works even without one since it re-evaluates on every rerun."""
    flag_key = f"{key}__ever_changed"
    if current_value != default_value:
        st.session_state[flag_key] = True
    return bool(st.session_state.get(flag_key, False))


def make_touch_callback(key: str):
    """Returns a zero-arg callback suitable for a widget's `on_change=`,
    which records a sticky "this widget was genuinely changed by the
    learner" flag - Streamlit only invokes `on_change` as a consequence
    of the widget's value actually changing due to user interaction, so
    this is real evidence, not an initialization artifact."""
    flag_key = f"{key}__touched"

    def _cb() -> None:
        st.session_state[flag_key] = True

    return _cb


def was_touched(key: str) -> bool:
    """Whether `make_touch_callback(key)` has ever fired."""
    return bool(st.session_state.get(f"{key}__touched", False))
