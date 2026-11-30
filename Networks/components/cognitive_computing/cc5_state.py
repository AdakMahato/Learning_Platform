"""Streamlit-side state for Cognitive Computing Arc 5: the labbook store (hydrate once / save only on change), per-instance gate bookkeeping, exploration tracking and the import
staging area. A thin parametrisation of the shared `cclab_state`; every session key lives under the `cc5_` prefix. Exploration marks, attempts and slider history are session-only."""

from __future__ import annotations

from components.cognitive_computing import cc5_journal as J
from components.cognitive_computing.cclab_state import make_state

# the capstone settings gates: re-validating one forgets the session passes of the gates whose key depends on it
CONFIG_DEPENDENTS = {"m8_model": ("m8_rate", "m8_run", "m8_checkpoint", "m8_compare", "m8_limit"), "m8_rate": ("m8_run", "m8_checkpoint", "m8_compare", "m8_limit"),
                     "m8_run": ("m8_checkpoint", "m8_compare", "m8_limit")}
_S = make_state(J, "cc5", CONFIG_DEPENDENTS)

names = _S.names
get_journal, is_durable, persistence_note, replace_journal, commit_gate = _S.get_journal, _S.is_durable, _S.persistence_note, _S.replace_journal, _S.commit_gate
register_instance, attempts, note_attempt, is_gate_instance_complete = _S.register_instance, _S.attempts, _S.note_attempt, _S.is_gate_instance_complete
observe, observed, mark_done, is_explored = _S.observe, _S.observed, _S.mark_done, _S.is_explored
stage_import, pending_import, confirm_import, cancel_import = _S.stage_import, _S.pending_import, _S.confirm_import, _S.cancel_import
_hydrate, _save, _forget_config_passes = _S._hydrate, _S._save, _S._forget_config_passes
