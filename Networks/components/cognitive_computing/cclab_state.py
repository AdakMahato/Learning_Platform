"""Shared Streamlit-side state for Cognitive Computing Arcs 5-8: the labbook store (hydrate once / save only on change, through the platform's generic course-artifact API),
per-instance gate bookkeeping, session-only exploration tracking and the import staging area.

The labbook is NOT mission-progress state. Live state is plain st.session_state under `<prefix>_*` keys; durability follows core.persistence (browser-local when the backend is
durable, session-only otherwise). Nothing here is module-global learner state. `make_state` returns the arc's state API; it is parameterised by the arc's journal API."""

from __future__ import annotations

import json
from types import SimpleNamespace
from typing import Any

import streamlit as st


def make_state(journal: SimpleNamespace, prefix: str, config_dependents: dict[str, tuple[str, ...]] | None = None) -> SimpleNamespace:
    """`prefix` namespaces every session key (e.g. 'cc5'). `config_dependents` maps a configuration gate to the gates whose evidence is only valid for that configuration:
    when a changed configuration is validated, their session-level passes are forgotten (a stored pass is re-validated against the new configuration anyway)."""
    config_dependents = config_dependents or {}
    STORE, HYDRATED, SNAPSHOT, DURABLE = f"{prefix}_labbook_store", f"_{prefix}_labbook_hydrated", f"_{prefix}_labbook_snapshot", f"_{prefix}_labbook_durable"
    ATTEMPTS, INSTANCE_GATE, PASSED = f"{prefix}_attempts", f"{prefix}_instance_gate", f"{prefix}_instance_passed"
    OBS, DONE, PENDING = f"{prefix}_observed", f"{prefix}_explored", f"{prefix}_pending_import"
    names = SimpleNamespace(_STORE=STORE, _HYDRATED=HYDRATED, _SNAPSHOT=SNAPSHOT, _DURABLE=DURABLE, _ATTEMPTS=ATTEMPTS, _INSTANCE_GATE=INSTANCE_GATE, _PASSED=PASSED, _OBS=OBS, _DONE=DONE, _PENDING=PENDING)

    def _hydrate() -> None:
        if st.session_state.get(HYDRATED, False):
            return
        st.session_state[HYDRATED] = True
        st.session_state[DURABLE] = False
        try:
            from core import persistence as p
            backend, is_durable = p.get_session_backend()
            st.session_state[DURABLE] = bool(is_durable)
            stored = p.load_course_artifact(backend, journal.COURSE_ID, journal.ARTIFACT_KEY)
            if stored is not None:
                jr, _warnings = journal.normalize(stored)
                st.session_state[STORE] = jr
                st.session_state[SNAPSHOT] = json.dumps(jr, sort_keys=True)
        except Exception:
            pass          # a corrupted/unreadable stored labbook never blocks the learner; a fresh one is used and the stored copy is left alone

    def get_journal() -> dict[str, Any]:
        _hydrate()
        if STORE not in st.session_state:
            st.session_state[STORE] = journal.default_journal()
        return st.session_state[STORE]

    def _save() -> None:
        jr = st.session_state.get(STORE)
        if jr is None:
            return
        snapshot = json.dumps(jr, sort_keys=True)
        if snapshot == st.session_state.get(SNAPSHOT):
            return                                          # no-op save
        st.session_state[SNAPSHOT] = snapshot
        try:
            from core import persistence as p
            backend, is_durable = p.get_session_backend()
            st.session_state[DURABLE] = bool(is_durable)
            if is_durable:
                p.save_course_artifact(backend, journal.COURSE_ID, journal.ARTIFACT_KEY, jr)
        except Exception:
            pass

    def is_durable() -> bool:
        _hydrate()
        return bool(st.session_state.get(DURABLE, False))

    def persistence_note() -> str:
        tail = "Use Export to keep a copy: the ordinary progress backup does not include this labbook."
        return ("Saved in this browser (local storage). " + tail) if is_durable() else ("Held for this session only - this environment has no durable browser storage. " + tail)

    def replace_journal(jr: dict[str, Any]) -> None:
        st.session_state[STORE] = jr
        _save()

    def note_attempt(instance_id: str) -> int:
        d = st.session_state.setdefault(ATTEMPTS, {})
        d[instance_id] = int(d.get(instance_id, 0)) + 1
        return d[instance_id]

    def attempts(instance_id: str) -> int:
        return int(st.session_state.get(ATTEMPTS, {}).get(instance_id, 0))

    def _forget_config_passes(config_gate: str) -> None:
        """Evidence validated against a previous configuration no longer describes the new one."""
        dependents = config_dependents.get(config_gate, ())
        for iid, gid in list(st.session_state.get(PASSED, {}).items()):
            if gid in dependents:
                st.session_state[PASSED].pop(iid, None)

    def commit_gate(instance_id: str, gate_id: str, answers: dict[str, Any]) -> dict[str, Any]:
        jr = get_journal()
        new, result = journal.record_gate(jr, gate_id, answers)
        note_attempt(instance_id)
        if result["passed"]:
            changed = gate_id in config_dependents and journal.gate_answers(new, gate_id) != journal.gate_answers(jr, gate_id)
            st.session_state[STORE] = new
            st.session_state.setdefault(PASSED, {})[instance_id] = gate_id
            if changed:
                _forget_config_passes(gate_id)
            _save()
        return result

    def register_instance(instance_id: str, gate_id: str) -> None:
        st.session_state.setdefault(INSTANCE_GATE, {})[instance_id] = gate_id

    def is_gate_instance_complete(instance_id: str) -> bool:
        """True when this instance's gate validated this session, or the stored evidence re-validates now (resume)."""
        gid = st.session_state.get(INSTANCE_GATE, {}).get(instance_id)
        if instance_id in st.session_state.get(PASSED, {}):
            return True
        return gid is not None and journal.gate_passed(get_journal(), gid)

    # --- exploration tracking (session only; never persisted) ---------------------------------------------------------------------------------------------
    def observe(instance_id: str, name: str, value: Any) -> int:
        """Record that a control took `value`; returns how many distinct values this instance has seen for `name`."""
        seen = st.session_state.setdefault(OBS, {}).setdefault(instance_id, {}).setdefault(name, [])
        key = repr(value)
        if key not in seen:
            seen.append(key)
        return len(seen)

    def observed(instance_id: str, name: str) -> int:
        return len(st.session_state.get(OBS, {}).get(instance_id, {}).get(name, []))

    def mark_done(instance_id: str) -> None:
        st.session_state.setdefault(DONE, {})[instance_id] = True

    def is_explored(instance_id: str) -> bool:
        return bool(st.session_state.get(DONE, {}).get(instance_id))

    # --- import staging (preview, then confirm) -----------------------------------------------------------------------------------------------------------
    def stage_import(raw: bytes) -> dict[str, Any]:
        result = journal.parse_import(raw)
        st.session_state[PENDING] = result if result["ok"] else None
        return result

    def pending_import() -> dict[str, Any] | None:
        return st.session_state.get(PENDING)

    def confirm_import() -> bool:
        pending = pending_import()
        if not pending or not pending.get("ok"):
            return False
        replace_journal(pending["artifact"])
        st.session_state[PENDING] = None
        st.session_state.pop(PASSED, None)
        return True

    def cancel_import() -> None:
        st.session_state[PENDING] = None

    return SimpleNamespace(names=names, get_journal=get_journal, is_durable=is_durable, persistence_note=persistence_note, replace_journal=replace_journal, commit_gate=commit_gate,
                           register_instance=register_instance, attempts=attempts, note_attempt=note_attempt, is_gate_instance_complete=is_gate_instance_complete, observe=observe,
                           observed=observed, mark_done=mark_done, is_explored=is_explored, stage_import=stage_import, pending_import=pending_import, confirm_import=confirm_import,
                           cancel_import=cancel_import, _hydrate=_hydrate, _save=_save, _forget_config_passes=_forget_config_passes)
