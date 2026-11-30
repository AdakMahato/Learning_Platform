"""Generic Activity State access layer.

Provides a small, course-agnostic API for reading and creating an
activity's progress state, so a Learning Experience Engine (see
core.activity_engine) never needs to know the literal session_state key
or dict shape the platform currently stores progress under.

BACKING STORE (this phase): st.session_state["mission_states"], keyed by
activity ID - the exact same structure core.mission_engine,
core.learning_path, core.persistence, and core.progress_schema already
read and write. This module is a pure adapter over that existing
structure: it introduces no second copy of learner progress and no new
persisted shape. core.progress_schema's serialize/deserialize and
core.persistence's save/load continue to operate on precisely the same
dict this module reads and writes.

Renaming the backing store, changing its shape, or introducing a
second/typed representation is out of scope for this phase - see
CLAUDE.md's Computer Networks regression rule.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

# The one existing backing-store key. Kept as a single named constant
# (rather than a literal repeated at each call site) so every reader in
# this module - and only this module - names it.
_BACKING_STORE_KEY = "mission_states"


def _backing_store() -> dict[str, Any]:
    """Return the one shared dict every activity's state lives in,
    creating it (empty) on first access - matches the exact same
    `st.session_state.setdefault("mission_states", {})` behavior
    core.mission_engine already relied on.
    """
    return st.session_state.setdefault(_BACKING_STORE_KEY, {})


def activity_has_state(activity_id: str) -> bool:
    """Whether this activity has any recorded state yet.

    Never creates state as a side effect - safe for a caller that only
    wants to check existence (e.g. to decide whether an activity is
    "not started") without accidentally starting it.
    """
    return activity_id in _backing_store()


def get_activity_state(activity_id: str) -> dict[str, Any] | None:
    """Return this activity's current state, or None if it hasn't been
    started yet. Never creates state as a side effect.

    When present, the returned dict is the exact same object stored in
    the backing store, not a copy - mutating it in place (as
    core.mission_engine already does today) is reflected immediately.
    """
    return _backing_store().get(activity_id)


def ensure_activity_state(activity_id: str, default_state: dict[str, Any]) -> dict[str, Any]:
    """Return this activity's current state, creating it from
    `default_state` if it doesn't exist yet.

    `default_state` is used only the first time an activity is opened.
    Each Experience Engine owns its own default shape - Computer
    Networks missions use {"stage_index", "responses",
    "completed_stages"} (see core.mission_engine) - this function
    imposes no shape of its own and does not validate one.
    """
    return _backing_store().setdefault(activity_id, default_state)
