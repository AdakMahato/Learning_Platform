"""The centralized persistence service: anonymous learner identity,
automatic browser-side progress saving, and JSON export/import.

ARCHITECTURE NOTE ON THE STORAGE BACKEND:
This project has no configured external database, and Streamlit Cloud's
local filesystem is not durable across redeploys - so per this task's
own instruction not to pretend local-filesystem storage is persistent,
the actual persistence mechanism is the browser's own localStorage
(via the streamlit-local-storage package), keyed by an anonymous
learner ID also stored in localStorage. This genuinely satisfies
"automatic anonymous browser persistence" without an account system or
external infra this environment doesn't have credentials for.

The real localStorage-backed component performs a blocking wait for a
JS round-trip from the browser frontend - it only works inside a
genuine running Streamlit app with a real browser attached, and cannot
be safely exercised under headless testing (AppTest has no browser).
Every function below therefore takes its storage backend as a
parameter (StorageBackend protocol) - production code constructs a real
LocalStorageBackend; tests use InMemoryStorageBackend. The UI never
touches localStorage details directly, only this module's functions.
"""

from __future__ import annotations

import json
import uuid
from typing import Any, Protocol

import streamlit as st

from core import progress_schema as ps
from core.stage_layout import layouts_for

LEARNER_ID_KEY = "cn_learner_id"

# --- Course-aware progress key resolution --------------------------------
#
# Computer Networks is the pre-existing regression course, and its
# progress key must never move - existing learners' browser-stored
# progress must stay discoverable under the exact key it has always
# used. This is the one deliberate legacy special case; every other
# course gets a deterministic, course-derived key with no registry and
# no per-course hardcoding beyond this single exception.
_LEGACY_CN_COURSE_ID = "computer_networks"
_LEGACY_CN_PROGRESS_KEY = "cn_progress_v1"


def _progress_key_for(course_id: str) -> str:
    """Return the localStorage key holding `course_id`'s progress."""
    if course_id == _LEGACY_CN_COURSE_ID:
        return _LEGACY_CN_PROGRESS_KEY
    return f"progress_v1_{course_id}"


def _export_filename_for(course_id: str) -> str:
    """Return today's dated backup filename for `course_id`.

    Deliberately needs no Computer Networks special case: course_id is
    already the literal string "computer_networks", so this produces
    exactly "computer_networks_progress_<date>.json" - byte-identical
    to the filename this module has always produced.
    """
    from datetime import date
    return f"{course_id}_progress_{date.today().isoformat()}.json"


class StorageBackend(Protocol):
    """The minimal interface every storage backend must provide - get/set
    a single string value by key. Nothing about localStorage, a
    database, or any other implementation detail leaks past this."""

    def get_item(self, key: str) -> str | None: ...

    def set_item(self, key: str, value: str) -> None: ...


class InMemoryStorageBackend:
    """A session-scoped fake backend - used by tests, and as the
    graceful-degradation fallback when the real browser backend can't be
    constructed. Genuinely does NOT survive a browser restart - callers
    must not claim durability this backend doesn't provide."""

    def __init__(self) -> None:
        self._data: dict[str, str] = {}

    def get_item(self, key: str) -> str | None:
        return self._data.get(key)

    def set_item(self, key: str, value: str) -> None:
        self._data[key] = value


class LocalStorageBackend:
    """The real backend, wrapping streamlit_local_storage.LocalStorage.
    Only construct this from within a genuine running Streamlit app with
    a real browser attached - see the module docstring."""

    def __init__(self) -> None:
        from streamlit_local_storage import LocalStorage
        self._store = LocalStorage()

    def get_item(self, key: str) -> str | None:
        return self._store.getItem(key)

    def set_item(self, key: str, value: str) -> None:
        self._store.setItem(itemKey=key, itemValue=value)


def get_backend_safely(timeout_seconds: float = 3.0) -> tuple[StorageBackend, bool]:
    """Construct the real browser-backed storage, falling back to an
    in-memory (session-only) backend if construction fails OR takes too
    long.

    IMPORTANT: streamlit_local_storage.LocalStorage's own init performs
    an unbounded `while ... is None: time.sleep(0.1)` wait for a
    browser-JS round-trip, with no timeout of its own - if that
    round-trip genuinely never arrives (JS disabled, storage blocked by
    a privacy extension, an embedding context that blocks iframes), a
    plain try/except would never fire, because nothing ever raises - it
    would simply hang forever. A bare try/except is therefore not
    sufficient here, so construction is run in a background thread with
    an explicit join timeout: if the thread hasn't finished within
    timeout_seconds, this function gives up and degrades to the
    in-memory backend, leaving the (now-orphaned) thread to finish or
    not on its own rather than blocking the student's session.
    Returns (backend, is_durable).
    """
    import threading

    from streamlit.runtime.scriptrunner import add_script_run_ctx, get_script_run_ctx

    result: dict[str, Any] = {}

    def _attempt() -> None:
        try:
            result["backend"] = LocalStorageBackend()
        except Exception:
            result["backend"] = None

    thread = threading.Thread(target=_attempt, daemon=True)
    # CRITICAL: st.session_state and component rendering both require a
    # valid ScriptRunContext bound to the CURRENT thread - a plain
    # threading.Thread does not inherit one, which would make the real
    # LocalStorage component fail its round-trip even in a genuine,
    # live browser session (not just under headless testing). Without
    # this line, get_backend_safely() would silently and permanently
    # degrade to the in-memory fallback on every real deployment.
    ctx = get_script_run_ctx()
    if ctx is not None:
        add_script_run_ctx(thread, ctx)
    thread.start()
    thread.join(timeout=timeout_seconds)

    backend = result.get("backend")
    if backend is not None:
        return backend, True
    return InMemoryStorageBackend(), False


# --- Anonymous learner identity -----------------------------------------


def get_or_create_learner_id(backend: StorageBackend) -> str:
    """An opaque, random, non-identifying learner ID - never derived
    from any personal information, never shown in normal UI. Created
    once and reused on every subsequent visit where the backend
    persists it."""
    existing = backend.get_item(LEARNER_ID_KEY)
    if existing:
        return existing
    new_id = str(uuid.uuid4())
    backend.set_item(LEARNER_ID_KEY, new_id)
    return new_id


# --- Load / save (automatic persistence) ---------------------------------


def load_progress(
    backend: StorageBackend,
    course_id: str,
    application_name: str,
    real_activity_ids: set[str],
    real_stage_counts: dict[str, int],
    layouts: dict[str, dict[str, Any]] | None = None,
) -> dict[str, Any] | None:
    """Load and validate whatever progress is currently stored for
    `course_id`, hydrating it into a real mission_states-shaped dict -
    or None if nothing is stored yet, or what's stored is not safely
    restorable. Never raises - a corrupted or unreadable backend must
    not block the student from using the app as a brand-new anonymous
    learner.

    Reads from `_progress_key_for(course_id)` - for Computer Networks
    this is the exact same "cn_progress_v1" key used before this was
    parameterized.
    """
    raw = backend.get_item(_progress_key_for(course_id))
    if not raw:
        return None
    try:
        payload = json.loads(raw)
    except (json.JSONDecodeError, TypeError):
        return None
    result = ps.validate_progress(payload, course_id, application_name, real_activity_ids, real_stage_counts)
    if not result["valid"]:
        return None
    payload = ps.remap_payload(payload, layouts)      # missions that gained stages: carry prior work over by stage identity (no-op otherwise)
    sanitized = ps.sanitize_for_restore(payload, real_activity_ids, real_stage_counts)
    return ps.deserialize_progress(sanitized)


def save_progress(
    backend: StorageBackend,
    course_id: str,
    application_name: str,
    mission_states: dict[str, Any],
    layouts: dict[str, dict[str, Any]] | None = None,
) -> bool:
    """Persist the current mission_states for `course_id` - returns
    whether the save genuinely succeeded, so callers can show the
    non-blocking failure notice this task requires rather than assuming
    success silently.

    Writes to `_progress_key_for(course_id)` - for Computer Networks
    this is the exact same "cn_progress_v1" key used before this was
    parameterized.
    """
    try:
        payload = ps.serialize_progress(course_id, application_name, mission_states, layouts)
        backend.set_item(_progress_key_for(course_id), json.dumps(payload))
        return True
    except Exception:
        return False


def has_meaningfully_changed(previous_snapshot: str | None, mission_states: dict[str, Any]) -> tuple[bool, str]:
    """Change detection for the "don't save on every rerender" requirement.
    Returns (changed, new_snapshot) - callers store new_snapshot (e.g. in
    session_state) and only call save_progress() when changed is True."""
    snapshot = json.dumps(
        {aid: {"stage_index": s.get("stage_index", 0), "completed_stages": sorted(s.get("completed_stages", set()))} for aid, s in mission_states.items()},
        sort_keys=True,
    )
    return (snapshot != previous_snapshot, snapshot)


# --- Export / import (manual JSON backup) --------------------------------


def export_progress(
    course_id: str,
    application_name: str,
    mission_states: dict[str, Any],
    layouts: dict[str, dict[str, Any]] | None = None,
) -> tuple[str, str]:
    """Build the downloadable JSON backup content and a dated filename
    for `course_id`. For Computer Networks this produces the exact same
    "computer_networks_progress_<date>.json" filename used before this
    was parameterized.
    """
    payload = ps.serialize_progress(course_id, application_name, mission_states, layouts)
    content = json.dumps(payload, indent=2, ensure_ascii=False)
    filename = _export_filename_for(course_id)
    return content, filename


MAX_IMPORT_FILE_SIZE_BYTES = 2 * 1024 * 1024  # 2 MB - progress files are normally a few KB


def parse_uploaded_progress(
    raw_bytes: bytes,
    course_id: str,
    application_name: str,
    real_activity_ids: set[str],
    real_stage_counts: dict[str, int],
    layouts: dict[str, dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Parse and validate an uploaded backup file as pure data - never
    executes anything from the file, never uses unsafe deserialization.
    Returns {"ok": bool, "error": str | None, "warnings": [...],
    "payload": dict | None} - the caller decides what to do next
    (show preview, confirm, restore).

    Validated against `course_id`/`application_name`: a backup from a
    different course is rejected exactly as an invalid backup would be
    - e.g. a Computer Networks backup uploaded while Machine Learning is
    active (or vice versa) fails validation here, before ever touching
    session state.
    """
    if len(raw_bytes) > MAX_IMPORT_FILE_SIZE_BYTES:
        return {"ok": False, "error": "This file is too large to be a valid progress backup.", "warnings": [], "payload": None}
    try:
        text = raw_bytes.decode("utf-8")
    except UnicodeDecodeError:
        return {"ok": False, "error": "This is not a valid progress file.", "warnings": [], "payload": None}
    try:
        payload = json.loads(text)
    except json.JSONDecodeError:
        return {"ok": False, "error": "This is not a valid progress file.", "warnings": [], "payload": None}

    result = ps.validate_progress(payload, course_id, application_name, real_activity_ids, real_stage_counts)
    if not result["valid"]:
        return {"ok": False, "error": result["errors"][0] if result["errors"] else "The backup contains invalid learning-progress data.", "warnings": result["warnings"], "payload": None}
    return {"ok": True, "error": None, "warnings": result["warnings"], "payload": ps.remap_payload(payload, layouts)}


# --- Generic course-artifact persistence (learner-owned data OTHER than
# mission stage-progress, e.g. Theory of Computation's Computational Case
# File) -----------------------------------------------------------------
#
# This is deliberately a SECOND, PARALLEL, small primitive - not an
# extension of serialize_progress/validate_progress/deserialize_progress
# above, which are intentionally scoped to exactly one shape
# ({activity_id: {stage_index, completed_stages, responses}}, see
# core.progress_schema's own docstring). A learner-owned artifact like a
# persistent investigation record has a different, course-defined shape
# that would require its own versioning and validation to fold into that
# schema - real architectural expansion, not a safe extension. Reusing
# the SAME StorageBackend Protocol (and the same timeout-safe
# construction below) while keying artifacts separately from progress
# avoids a second persistence universe: any future course's own
# learner-owned data can use this same pair of functions, keyed by its
# own artifact_key, without touching mission-progress persistence at all.
ARTIFACT_SCHEMA_VERSION = 1


def _artifact_key_for(course_id: str, artifact_key: str) -> str:
    return f"artifact_v1_{course_id}_{artifact_key}"


def load_course_artifact(backend: StorageBackend, course_id: str, artifact_key: str) -> dict[str, Any] | None:
    """Load a previously-saved course artifact, or None if nothing valid
    is stored yet. Never raises - a corrupted or missing artifact must
    not block the student, exactly like load_progress() above."""
    raw = backend.get_item(_artifact_key_for(course_id, artifact_key))
    if not raw:
        return None
    try:
        payload = json.loads(raw)
    except (json.JSONDecodeError, TypeError):
        return None
    if not isinstance(payload, dict):
        return None
    if payload.get("schema_version") != ARTIFACT_SCHEMA_VERSION:
        return None
    if payload.get("course_id") != course_id or payload.get("artifact_key") != artifact_key:
        return None
    data = payload.get("data")
    return data if isinstance(data, dict) else None


def save_course_artifact(backend: StorageBackend, course_id: str, artifact_key: str, data: dict[str, Any]) -> bool:
    """Persist `data` (must be JSON-safe) under `artifact_key`, scoped to
    `course_id`. Returns whether the save genuinely succeeded, exactly
    like save_progress() above."""
    try:
        payload = {
            "schema_version": ARTIFACT_SCHEMA_VERSION,
            "course_id": course_id,
            "artifact_key": artifact_key,
            "data": data,
        }
        backend.set_item(_artifact_key_for(course_id, artifact_key), json.dumps(payload))
        return True
    except Exception:
        return False


def get_session_backend() -> tuple[StorageBackend, bool]:
    """Public accessor for this session's storage backend - the same one
    run_persistence_lifecycle() already constructs (at most once per
    session; this reuses it rather than building a second backend if
    that lifecycle has already run this rerun). Lets course-owned code
    (e.g. a persistent learner artifact) read/write its own durable,
    course-scoped data through the exact same backend the mission-
    progress lifecycle uses, without a second construction path."""
    return _get_or_build_session_backend()


def persistence_health(is_durable: bool) -> dict[str, Any]:
    """A simple, honest status for the UI - never claims durability the
    backend doesn't actually provide."""
    if is_durable:
        return {"status": "active", "message": "Automatic browser saving: ✅ Active"}
    return {"status": "unavailable", "message": "⚠️ Automatic progress saving is temporarily unavailable this session."}


# --- Session lifecycle orchestration (called once per rerun from app.py) --

_BACKEND_SESSION_KEY = "_persistence_backend"
_DURABLE_SESSION_KEY = "_persistence_is_durable"
_HYDRATED_SESSION_KEY = "_persistence_hydrated_this_session"
_SNAPSHOT_SESSION_KEY = "_persistence_last_snapshot"

# --- Course-switch isolation for in-session activity state ---------------
#
# st.session_state["mission_states"] (owned by core.activity_state) is a
# single flat dict with no course dimension of its own - it was designed
# for exactly one course being active for a session's entire lifetime.
# Now that the Course Hub lets a learner switch the active course mid-
# session, that flat dict would otherwise accumulate every course's
# activities together, and get serialized wholesale into whichever
# course happens to be active at save time - silently mixing Computer
# Networks and Machine Learning progress. _ACTIVE_COURSE_FOR_STATE_KEY /
# _COURSE_STATE_CACHE_KEY below are this module's own bookkeeping (never
# touched by core.course_context.clear_active_course(), so returning to
# the Hub and back does not disturb them) that detects a course switch
# and swaps st.session_state["mission_states"] to/from a per-course
# slot, so core.activity_state, core.mission_engine, core.learning_path,
# and every page keep reading/writing that exact same flat key -
# completely unaware a switch ever happened - while each course's data
# never mixes with another's.
_ACTIVE_COURSE_FOR_STATE_KEY = "_persistence_active_course_id"
_COURSE_STATE_CACHE_KEY = "_persistence_course_states"


def _get_or_build_session_backend() -> tuple[StorageBackend, bool]:
    """Construct the backend at most once per browser session - the
    thread-guarded construction in get_backend_safely() has real
    (bounded) overhead, so every subsequent rerun reuses what this
    session already has rather than repeating it."""
    if _BACKEND_SESSION_KEY in st.session_state:
        return st.session_state[_BACKEND_SESSION_KEY], st.session_state[_DURABLE_SESSION_KEY]
    backend, is_durable = get_backend_safely()
    st.session_state[_BACKEND_SESSION_KEY] = backend
    st.session_state[_DURABLE_SESSION_KEY] = is_durable
    return backend, is_durable


def run_persistence_lifecycle(course) -> dict[str, Any]:
    """The one persistence entry point every page's render pass goes
    through (called once from app.py, which itself runs on every page
    navigation in this multi-page app):

    1. Get or build this session's storage backend (once).
    2. On the first call this session, if session_state has no progress
       yet, hydrate it from whatever's already persisted.
    3. On every call, detect meaningful changes and auto-save - never on
       every bare rerender, only when mission_states actually changed.

    Returns the current persistence_health() status for pages that want
    to display it.

    Uses `course.id`/`course.title` (rather than a hardcoded constant)
    for the progress key, the payload's course_id/application fields,
    and validation - so this same lifecycle works unchanged for any
    future second course, while Computer Networks keeps its exact
    existing key and payload values (see _progress_key_for).

    Also detects a course switch (the active course differing from the
    last call this session - see _ACTIVE_COURSE_FOR_STATE_KEY above)
    and swaps the in-session mission_states dict to that course's own
    slot before doing anything else, so a switch never mixes two
    courses' activity state together and never overwrites a course's
    saved progress with another course's data.
    """
    from core.learning_path import get_learning_path
    from core.mission_loader import load_mission

    backend, is_durable = _get_or_build_session_backend()

    previous_course_id = st.session_state.get(_ACTIVE_COURSE_FOR_STATE_KEY)
    if previous_course_id != course.id:
        course_states = st.session_state.setdefault(_COURSE_STATE_CACHE_KEY, {})
        if previous_course_id is not None:
            # Park the outgoing course's in-memory activity state - not
            # discarded, just not visible while a different course is
            # active - so switching back to it later restores exactly
            # where it was left, without touching its saved progress.
            course_states[previous_course_id] = st.session_state.get("mission_states", {})
        # Swap in the incoming course's own slot (empty on its first
        # visit this session). Force a fresh hydration attempt for it,
        # since the flat mission_states key the rest of the platform
        # reads is now this course's own, possibly-empty state - never
        # the outgoing course's.
        st.session_state["mission_states"] = course_states.get(course.id, {})
        st.session_state[_ACTIVE_COURSE_FOR_STATE_KEY] = course.id
        st.session_state[_HYDRATED_SESSION_KEY] = False
        st.session_state[_SNAPSHOT_SESSION_KEY] = None

    path = get_learning_path(course)
    real_ids = {a.id for a in path}
    stage_lists = {a.id: load_mission(course.id, a.id).stages for a in path}
    real_stage_counts = {mid: len(stages) for mid, stages in stage_lists.items()}
    layouts = layouts_for(stage_lists)      # only missions that gained stages after they shipped (core.stage_layout); empty for every other course

    if not st.session_state.get(_HYDRATED_SESSION_KEY, False):
        st.session_state[_HYDRATED_SESSION_KEY] = True
        existing = st.session_state.get("mission_states")
        if not existing:
            restored = load_progress(backend, course.id, course.title, real_ids, real_stage_counts, layouts)
            if restored:
                st.session_state["mission_states"] = restored

    mission_states = st.session_state.get("mission_states", {})
    changed, new_snapshot = has_meaningfully_changed(st.session_state.get(_SNAPSHOT_SESSION_KEY), mission_states)
    if changed:
        st.session_state[_SNAPSHOT_SESSION_KEY] = new_snapshot
        if is_durable:
            save_progress(backend, course.id, course.title, mission_states, layouts)

    return persistence_health(is_durable)