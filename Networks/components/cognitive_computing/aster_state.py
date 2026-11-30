"""Streamlit-side state for Cognitive Computing Arc 0: the Blueprint store (hydrate once / save on change through the platform's generic
course-artifact API), per-instance gate attempts and completion, and the learner's working pipeline.

The Blueprint is NOT mission-progress state and is never placed in mission-state keys. Live state is plain st.session_state under
course-scoped keys; durability follows core.persistence (browser-local when the backend is durable, session-only otherwise).
"""

from __future__ import annotations

import json
from typing import Any

import streamlit as st

from components.cognitive_computing import aster_architecture as arch
from components.cognitive_computing import aster_blueprint as bp
from components.cognitive_computing import aster_gates as gates

_STORE = "cc_aster_blueprint"
_HYDRATED = "_cc_aster_blueprint_hydrated"
_SNAPSHOT = "_cc_aster_blueprint_snapshot"
_DURABLE = "_cc_aster_blueprint_durable"
_ATTEMPTS = "cc_aster_attempts"
_INSTANCE_GATE = "cc_aster_instance_gate"
_PASSED = "cc_aster_instance_passed"
_PIPELINE = "cc_aster_pipeline_draft"
_FAULTS = "cc_aster_faults"
_LAST_IMPORT = "cc_aster_pending_import"


# --- Blueprint store ----------------------------------------------------------------------------------------------------------------

def _hydrate() -> None:
    if st.session_state.get(_HYDRATED, False):
        return
    st.session_state[_HYDRATED] = True
    st.session_state[_DURABLE] = False
    try:
        from core import persistence as p
        backend, is_durable = p.get_session_backend()
        st.session_state[_DURABLE] = bool(is_durable)
        stored = p.load_course_artifact(backend, bp.COURSE_ID, bp.ARTIFACT_KEY)
        if stored is not None:
            art, _warnings = bp.normalize(stored)
            st.session_state[_STORE] = art
            st.session_state[_SNAPSHOT] = json.dumps(art, sort_keys=True)
    except Exception:
        # A corrupted or unreadable stored artifact must never block the learner; a fresh Blueprint is used and the stored copy
        # is left untouched until the learner makes a change.
        pass


def get_blueprint() -> dict[str, Any]:
    _hydrate()
    if _STORE not in st.session_state:
        st.session_state[_STORE] = bp.default_blueprint()
    return st.session_state[_STORE]


def _save() -> None:
    art = st.session_state.get(_STORE)
    if art is None:
        return
    snapshot = json.dumps(art, sort_keys=True)
    if snapshot == st.session_state.get(_SNAPSHOT):
        return                                      # no-op save: nothing changed
    st.session_state[_SNAPSHOT] = snapshot
    try:
        from core import persistence as p
        backend, is_durable = p.get_session_backend()
        st.session_state[_DURABLE] = bool(is_durable)
        if is_durable:
            p.save_course_artifact(backend, bp.COURSE_ID, bp.ARTIFACT_KEY, art)
    except Exception:
        pass


def is_durable() -> bool:
    _hydrate()
    return bool(st.session_state.get(_DURABLE, False))


def persistence_note() -> str:
    return ("Saved in this browser (local storage). Use Export to keep a copy: the ordinary progress backup does not include your Blueprint."
            if is_durable() else
            "Held for this session only - this environment has no durable browser storage. Use Export to keep a copy: the ordinary progress backup does not include your Blueprint.")


def replace_blueprint(art: dict[str, Any]) -> None:
    st.session_state[_STORE] = art
    _save()


def commit_gate(instance_id: str, gate_id: str, answers: dict[str, Any]) -> dict[str, Any]:
    """Validate and record a gate. Marks the instance complete only when the gate validates."""
    art = get_blueprint()
    new, result = bp.record_gate(art, gate_id, answers)
    note_attempt(instance_id)
    if result["passed"]:
        st.session_state[_STORE] = new
        st.session_state.setdefault(_PASSED, {})[instance_id] = gate_id
        _save()
    return result


def mutate(fn) -> None:
    """Apply a pure Blueprint update (art -> art) and save only if it changed the Blueprint."""
    st.session_state[_STORE] = fn(get_blueprint())
    _save()


# --- per-instance gate bookkeeping ------------------------------------------------------------------------------------------------------

def register_instance(instance_id: str, gate_id: str) -> None:
    st.session_state.setdefault(_INSTANCE_GATE, {})[instance_id] = gate_id


def attempts(instance_id: str) -> int:
    return int(st.session_state.get(_ATTEMPTS, {}).get(instance_id, 0))


def note_attempt(instance_id: str) -> int:
    d = st.session_state.setdefault(_ATTEMPTS, {})
    d[instance_id] = int(d.get(instance_id, 0)) + 1
    return d[instance_id]


def mark_passed(instance_id: str, gate_id: str) -> None:
    st.session_state.setdefault(_PASSED, {})[instance_id] = gate_id


def is_instance_complete(instance_id: str) -> bool:
    """True only when this instance's gate validated this session, OR the Blueprint holds gate evidence that re-validates now
    (so a resumed session is not blocked on a stage the learner already genuinely passed)."""
    if instance_id in st.session_state.get(_PASSED, {}):
        return True
    gate_id = st.session_state.get(_INSTANCE_GATE, {}).get(instance_id)
    if gate_id is None:
        return False
    return gates.gate_passed(get_blueprint(), gate_id)


def reset_instance(instance_id: str) -> None:
    st.session_state.get(_PASSED, {}).pop(instance_id, None)
    st.session_state.get(_ATTEMPTS, {}).pop(instance_id, None)


# --- the learner's working pipeline (Mission 6) ---------------------------------------------------------------------------------------------

def get_pipeline() -> list[str]:
    if _PIPELINE not in st.session_state:
        saved = get_blueprint()["architecture"]
        st.session_state[_PIPELINE] = list(arch.state_from_artifact(saved)["stages"]) if saved.get("nodes") else []
    return st.session_state[_PIPELINE]


def set_pipeline(stages: list[str]) -> None:
    st.session_state[_PIPELINE] = list(stages)


def get_faults() -> list[str]:
    return st.session_state.setdefault(_FAULTS, [])


def set_faults(faults: list[str]) -> None:
    st.session_state[_FAULTS] = list(faults)


# --- import preview (two-step: preview, then confirm) ----------------------------------------------------------------------------------------

def stage_import(raw: bytes) -> dict[str, Any]:
    result = bp.parse_import(raw)
    st.session_state[_LAST_IMPORT] = result if result["ok"] else None
    return result


def pending_import() -> dict[str, Any] | None:
    return st.session_state.get(_LAST_IMPORT)


def confirm_import() -> bool:
    pending = pending_import()
    if not pending or not pending.get("ok"):
        return False
    replace_blueprint(pending["artifact"])
    st.session_state[_LAST_IMPORT] = None
    for k in (_PIPELINE, _PASSED, _FAULTS):
        st.session_state.pop(k, None)
    return True


def cancel_import() -> None:
    st.session_state[_LAST_IMPORT] = None
