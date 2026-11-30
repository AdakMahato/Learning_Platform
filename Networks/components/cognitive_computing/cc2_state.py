"""Streamlit-side state for Cognitive Computing Arc 2: the journal store (hydrate once / save only on change, through the platform's
generic course-artifact API), per-instance gate bookkeeping, exploration tracking, and the import staging area.

The journal is NOT mission-progress state. Live state is plain st.session_state under `cc2_*` keys; durability follows core.persistence
(browser-local when the backend is durable, session-only otherwise). Nothing here is module-global learner state.
"""

from __future__ import annotations

import json
from typing import Any

import streamlit as st

from components.cognitive_computing import cc2_journal as card_mod
from components.cognitive_computing import cc2_gates as gates

_STORE, _HYDRATED, _SNAPSHOT, _DURABLE = "cc2_journal_store", "_cc2_journal_hydrated", "_cc2_journal_snapshot", "_cc2_journal_durable"
_ATTEMPTS, _INSTANCE_GATE, _PASSED = "cc2_attempts", "cc2_instance_gate", "cc2_instance_passed"
_OBS, _DONE, _PENDING = "cc2_observed", "cc2_explored", "cc2_pending_import"


# --- journal store ---------------------------------------------------------------------------------------------------------------------------

def _hydrate() -> None:
    if st.session_state.get(_HYDRATED, False):
        return
    st.session_state[_HYDRATED] = True
    st.session_state[_DURABLE] = False
    try:
        from core import persistence as p
        backend, is_durable = p.get_session_backend()
        st.session_state[_DURABLE] = bool(is_durable)
        stored = p.load_course_artifact(backend, card_mod.COURSE_ID, card_mod.ARTIFACT_KEY)
        if stored is not None:
            journal, _warnings = card_mod.normalize(stored)
            st.session_state[_STORE] = journal
            st.session_state[_SNAPSHOT] = json.dumps(journal, sort_keys=True)
    except Exception:
        pass          # a corrupted/unreadable stored journal never blocks the learner; a fresh journal is used and the stored copy is left alone


def get_journal() -> dict[str, Any]:
    _hydrate()
    if _STORE not in st.session_state:
        st.session_state[_STORE] = card_mod.default_journal()
    return st.session_state[_STORE]


def _save() -> None:
    journal = st.session_state.get(_STORE)
    if journal is None:
        return
    snapshot = json.dumps(journal, sort_keys=True)
    if snapshot == st.session_state.get(_SNAPSHOT):
        return                                          # no-op save
    st.session_state[_SNAPSHOT] = snapshot
    try:
        from core import persistence as p
        backend, is_durable = p.get_session_backend()
        st.session_state[_DURABLE] = bool(is_durable)
        if is_durable:
            p.save_course_artifact(backend, card_mod.COURSE_ID, card_mod.ARTIFACT_KEY, journal)
    except Exception:
        pass


def is_durable() -> bool:
    _hydrate()
    return bool(st.session_state.get(_DURABLE, False))


def persistence_note() -> str:
    return ("Saved in this browser (local storage). Use Export to keep a copy: the ordinary progress backup does not include this journal."
            if is_durable() else
            "Held for this session only - this environment has no durable browser storage. Use Export to keep a copy: the ordinary progress backup does not include this journal.")


def replace_journal(journal: dict[str, Any]) -> None:
    st.session_state[_STORE] = journal
    _save()


def commit_gate(instance_id: str, gate_id: str, answers: dict[str, Any]) -> dict[str, Any]:
    journal = get_journal()
    new, result = card_mod.record_gate(journal, gate_id, answers)
    note_attempt(instance_id)
    if result["passed"]:
        st.session_state[_STORE] = new
        st.session_state.setdefault(_PASSED, {})[instance_id] = gate_id
        _save()
    return result


_CONFIG_DEPENDENT = ("m8_run", "m8_compare", "m8_limit", "m8_dossier", "m8_defend")


def _forget_config_passes() -> None:
    """Evidence validated against a previous configuration no longer describes the new one."""
    for iid, gid in list(st.session_state.get(_PASSED, {}).items()):
        if gid in _CONFIG_DEPENDENT:
            st.session_state[_PASSED].pop(iid, None)


def record_hopfield(memory_set: str, schedule_id: str) -> str | None:
    new, err = card_mod.record_hopfield(get_journal(), memory_set, schedule_id)
    if err is None and new != get_journal():
        st.session_state[_STORE] = new
        _forget_config_passes()
        _save()
    return err


def record_boltzmann(temperature: float, seed: int, sample_count: int) -> str | None:
    new, err = card_mod.record_boltzmann(get_journal(), temperature, seed, sample_count)
    if err is None and new != get_journal():
        st.session_state[_STORE] = new
        _forget_config_passes()
        _save()
    return err


# --- per-instance gate bookkeeping --------------------------------------------------------------------------------------------------------------

def register_instance(instance_id: str, gate_id: str) -> None:
    st.session_state.setdefault(_INSTANCE_GATE, {})[instance_id] = gate_id


def attempts(instance_id: str) -> int:
    return int(st.session_state.get(_ATTEMPTS, {}).get(instance_id, 0))


def note_attempt(instance_id: str) -> int:
    d = st.session_state.setdefault(_ATTEMPTS, {})
    d[instance_id] = int(d.get(instance_id, 0)) + 1
    return d[instance_id]


def is_gate_instance_complete(instance_id: str) -> bool:
    """True when this instance's gate validated this session, or the journal's stored evidence re-validates now (resume)."""
    gid = st.session_state.get(_INSTANCE_GATE, {}).get(instance_id)
    if instance_id in st.session_state.get(_PASSED, {}):
        return True
    return gid is not None and card_mod.gate_passed(get_journal(), gid)


# --- exploration tracking (sessions only; never persisted) ----------------------------------------------------------------------------------------

def observe(instance_id: str, name: str, value: Any) -> int:
    """Record that a control took `value`; returns how many distinct values this instance has seen for `name`."""
    seen = st.session_state.setdefault(_OBS, {}).setdefault(instance_id, {}).setdefault(name, [])
    key = repr(value)
    if key not in seen:
        seen.append(key)
    return len(seen)


def observed(instance_id: str, name: str) -> int:
    return len(st.session_state.get(_OBS, {}).get(instance_id, {}).get(name, []))


def mark_done(instance_id: str) -> None:
    st.session_state.setdefault(_DONE, {})[instance_id] = True


def is_explored(instance_id: str) -> bool:
    return bool(st.session_state.get(_DONE, {}).get(instance_id))


# --- import staging (preview, then confirm) ----------------------------------------------------------------------------------------------------------------

def stage_import(raw: bytes) -> dict[str, Any]:
    result = card_mod.parse_import(raw)
    st.session_state[_PENDING] = result if result["ok"] else None
    return result


def pending_import() -> dict[str, Any] | None:
    return st.session_state.get(_PENDING)


def confirm_import() -> bool:
    pending = pending_import()
    if not pending or not pending.get("ok"):
        return False
    replace_journal(pending["artifact"])
    st.session_state[_PENDING] = None
    st.session_state.pop(_PASSED, None)
    return True


def cancel_import() -> None:
    st.session_state[_PENDING] = None
