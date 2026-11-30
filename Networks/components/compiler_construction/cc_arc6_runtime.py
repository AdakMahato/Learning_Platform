"""Compiler Construction Arc 6's shared, instance-scoped recovery-outcome
cache - the same node-id/trace-stability mitigation pattern established by
Arc 3's tree explorer and Arc 5's `cc_arc5_runtime.py` (Part 88's explicit
"Arc 3 already exposed a real bug class... Arc 6 must explicitly guard
against it" requirement).

A `RecoveryOutcome` is built ONCE per (instance_id, source, strategy) key
and cached in session state - never rebuilt fresh on every Streamlit
rerun, so any widget option/label derived from it (incident index, trace
checkpoint) stays stable across reruns.
"""

from __future__ import annotations

import streamlit as st

from components.compiler_construction import cc_arc6_recovery_model as rm


def _key(instance_id: str, source: str, strategy: str) -> str:
    return f"{instance_id}::{source}::{strategy}"


def cached_recovery(instance_id: str, source: str, strategy: str) -> rm.RecoveryOutcome:
    cache = st.session_state.setdefault("cc_arc6_recovery_cache", {})
    key = _key(instance_id, source, strategy)
    if key not in cache:
        cache[key] = rm.run_recovery(strategy, source)
    return cache[key]


def cached_comparison(instance_id: str, source: str) -> dict[str, rm.RecoveryOutcome]:
    return {strategy: cached_recovery(instance_id, source, strategy) for strategy in rm.STRATEGIES}
