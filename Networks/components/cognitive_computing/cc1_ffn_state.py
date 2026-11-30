"""Streamlit-side state for Cognitive Computing Arc 1: the model-card store (hydrate once / save only on change, through the platform's
generic course-artifact API), per-instance gate bookkeeping, exploration tracking, and the import staging area.

The card is NOT mission-progress state. Live state is plain st.session_state under `cc1_*` keys; durability follows core.persistence
(browser-local when the backend is durable, session-only otherwise). Nothing here is module-global learner state.
"""

from __future__ import annotations

import json
from typing import Any

import streamlit as st

from components.cognitive_computing import cc1_ffn_card as card_mod
from components.cognitive_computing import cc1_ffn_gates as gates

_STORE, _HYDRATED, _SNAPSHOT, _DURABLE = "cc1_card", "_cc1_card_hydrated", "_cc1_card_snapshot", "_cc1_card_durable"
_ATTEMPTS, _INSTANCE_GATE, _PASSED = "cc1_attempts", "cc1_instance_gate", "cc1_instance_passed"
_OBS, _DONE, _PENDING = "cc1_observed", "cc1_explored", "cc1_pending_import"


# --- card store ---------------------------------------------------------------------------------------------------------------------------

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
            card, _warnings = card_mod.normalize(stored)
            st.session_state[_STORE] = card
            st.session_state[_SNAPSHOT] = json.dumps(card, sort_keys=True)
    except Exception:
        pass          # a corrupted/unreadable stored card never blocks the learner; a fresh card is used and the stored copy is left alone


def get_card() -> dict[str, Any]:
    _hydrate()
    if _STORE not in st.session_state:
        st.session_state[_STORE] = card_mod.default_card()
    return st.session_state[_STORE]


def _save() -> None:
    card = st.session_state.get(_STORE)
    if card is None:
        return
    snapshot = json.dumps(card, sort_keys=True)
    if snapshot == st.session_state.get(_SNAPSHOT):
        return                                          # no-op save
    st.session_state[_SNAPSHOT] = snapshot
    try:
        from core import persistence as p
        backend, is_durable = p.get_session_backend()
        st.session_state[_DURABLE] = bool(is_durable)
        if is_durable:
            p.save_course_artifact(backend, card_mod.COURSE_ID, card_mod.ARTIFACT_KEY, card)
    except Exception:
        pass


def is_durable() -> bool:
    _hydrate()
    return bool(st.session_state.get(_DURABLE, False))


def persistence_note() -> str:
    return ("Saved in this browser (local storage). Use Export to keep a copy: the ordinary progress backup does not include this model card."
            if is_durable() else
            "Held for this session only - this environment has no durable browser storage. Use Export to keep a copy: the ordinary progress backup does not include this model card.")


def replace_card(card: dict[str, Any]) -> None:
    st.session_state[_STORE] = card
    _save()


def commit_gate(instance_id: str, gate_id: str, answers: dict[str, Any]) -> dict[str, Any]:
    card = get_card()
    new, result = card_mod.record_gate(card, gate_id, answers)
    note_attempt(instance_id)
    if result["passed"]:
        st.session_state[_STORE] = new
        st.session_state.setdefault(_PASSED, {})[instance_id] = gate_id
        _save()
    return result


def record_experiment(parameter: str, value: float, inputs: list[str], prediction: str | None) -> str | None:
    new, err = card_mod.record_experiment(get_card(), parameter, value, inputs, prediction)
    if err is None:
        st.session_state[_STORE] = new
        _save()
        # an earlier pass of the experiment gate no longer describes the new experiment
        for iid, gid in list(st.session_state.get(_PASSED, {}).items()):
            if gid == "m6_record":
                st.session_state[_PASSED].pop(iid, None)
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
    """True when this instance's gate validated this session, or the card's stored evidence re-validates now (resume)."""
    gid = st.session_state.get(_INSTANCE_GATE, {}).get(instance_id)
    if instance_id in st.session_state.get(_PASSED, {}):
        return True
    return gid is not None and card_mod.gate_passed(get_card(), gid)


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
    replace_card(pending["artifact"])
    st.session_state[_PENDING] = None
    st.session_state.pop(_PASSED, None)
    return True


def cancel_import() -> None:
    st.session_state[_PENDING] = None
