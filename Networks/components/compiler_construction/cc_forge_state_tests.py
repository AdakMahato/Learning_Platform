"""Tests for cc_forge_state.py's persistence logic (Part 32 item H):
default creation, mutation, idempotency, and a full save/load round trip
- following case_file_persistence_tests.py's own established pattern of
forcing a durable core.persistence.InMemoryStorageBackend inside a real
AppTest session (bypassing the real LocalStorage component, which cannot
run headless).

Run via:
    python -m components.compiler_construction.cc_forge_state_tests
"""

from __future__ import annotations

import io
import sys

if sys.stdout.encoding is None or sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

_total = 0
_failures: list[str] = []


def _check(name: str, condition: bool, detail: str = "") -> None:
    global _total
    _total += 1
    if not condition:
        _failures.append(name)
        print(f"FAIL: {name}" + (f" ({detail})" if detail else ""))


def _appest_mutate_and_check() -> None:
    """Runs inside AppTest via from_function: exercises the real
    ensure_project/ensure_log mutators and confirms durable writes
    actually happened. Only sets session_state keys checked by the
    caller AFTER this run - see _appest_reload_fresh_session for the
    separate "returning learner" pass (mirroring case_file_persistence_
    tests.py's own two-function split, since a mid-function
    st.session_state.clear() wipes any key set before it)."""
    import streamlit as st
    from core.course_context import set_active_course
    from core.course_loader import load_course
    from core import persistence as p
    from components.compiler_construction import cc_forge_state as forge

    set_active_course(load_course("compiler_construction"))
    backend = p.InMemoryStorageBackend()
    st.session_state["_persistence_backend"] = backend
    st.session_state["_persistence_is_durable"] = True

    project = forge.ensure_project()
    default_language = dict(project["language"])
    default_pipeline_empty = project["architecture"]["pipeline"] == []
    ensure_is_idempotent_object = forge.ensure_project() is project

    forge.set_conceptual_map(["lexical", "syntax", "semantic", "ir", "optimization", "codegen"])
    forge.record_checkpoint("cp1", "first checkpoint")
    forge.record_checkpoint("cp1", "duplicate call should not double-add")
    forge.record_checkpoint("cp2", "second checkpoint")
    forge.record_discovered_concept("compiler")
    forge.record_discovered_concept("compiler")
    forge.record_compiler_decision("dec1", "chose shared IR")

    after_mutation = forge.ensure_project()
    pipeline_after = list(after_mutation["architecture"]["pipeline"])
    checkpoint_count = len(after_mutation["learning"]["checkpoints"])
    concept_count = after_mutation["learning"]["discovered_concepts"].count("compiler")
    decision_recorded = any(d["id"] == "dec1" for d in after_mutation["project"]["compiler_decisions"])

    forge.record_incident("incident_001", "The Black-Box Compiler", "assumption", "evidence", "diagnosis", "takeaway")
    forge.record_incident("incident_001", "dup", "x", "x", "x", "x")
    has_incident = forge.has_incident("incident_001")
    incident_count = sum(1 for i in forge.ensure_log()["incidents"] if i["id"] == "incident_001")
    has_unknown_incident = forge.has_incident("nope")

    raw = backend.get_item(p._artifact_key_for("compiler_construction", "forge_project"))
    something_was_saved = raw is not None

    # Simulate a brand-new session reading from the SAME backend, all
    # within this one script run (only keys set AFTER this clear survive
    # into at.session_state once .run() returns).
    st.session_state.clear()
    st.session_state["_persistence_backend"] = backend
    st.session_state["_persistence_is_durable"] = True
    set_active_course(load_course("compiler_construction"))

    reloaded_project = forge.ensure_project()
    st.session_state["_t_default_language"] = default_language
    st.session_state["_t_default_pipeline_empty"] = default_pipeline_empty
    st.session_state["_t_ensure_is_idempotent_object"] = ensure_is_idempotent_object
    st.session_state["_t_pipeline_after"] = pipeline_after
    st.session_state["_t_checkpoint_count"] = checkpoint_count
    st.session_state["_t_concept_count"] = concept_count
    st.session_state["_t_decision_recorded"] = decision_recorded
    st.session_state["_t_has_incident"] = has_incident
    st.session_state["_t_incident_count"] = incident_count
    st.session_state["_t_has_unknown_incident"] = has_unknown_incident
    st.session_state["_t_something_was_saved"] = something_was_saved
    st.session_state["_t_reloaded_pipeline"] = list(reloaded_project["architecture"]["pipeline"])
    st.session_state["_t_reloaded_checkpoint_count"] = len(reloaded_project["learning"]["checkpoints"])
    st.session_state["_t_reloaded_has_concept"] = "compiler" in reloaded_project["learning"]["discovered_concepts"]
    st.session_state["_t_reloaded_has_incident"] = forge.has_incident("incident_001")


def _appest_partial_restore_backfill() -> None:
    """A returning learner's durably-saved artifact predates a field this
    version of cc_forge_state expects - ensure_project must backfill
    missing top-level keys in place, never crash."""
    import streamlit as st
    from core.course_context import set_active_course
    from core.course_loader import load_course
    from core import persistence as p
    from components.compiler_construction import cc_forge_state as forge

    set_active_course(load_course("compiler_construction"))
    backend = p.InMemoryStorageBackend()
    p.save_course_artifact(
        backend, "compiler_construction", "forge_project",
        {"language": {"name": "ForgeLang", "version": "FL-0"}},
    )
    st.session_state["_persistence_backend"] = backend
    st.session_state["_persistence_is_durable"] = True

    project = forge.ensure_project()
    st.session_state["_t_backfilled_keys_present"] = all(
        k in project for k in ("language", "architecture", "learning", "project", "arc_status")
    )


def _run() -> None:
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_function(_appest_mutate_and_check, default_timeout=30)
    at.run()
    _check("full flow: AppTest ran without exception", not at.exception, str(at.exception))
    if not at.exception:
        s = at.session_state
        _check("default project language is ForgeLang/FL-0",
               s["_t_default_language"]["name"] == "ForgeLang" and s["_t_default_language"]["version"] == "FL-0")
        _check("default project pipeline starts empty", s["_t_default_pipeline_empty"])
        _check("ensure_project never resets an existing project (same object)", s["_t_ensure_is_idempotent_object"])
        _check("set_conceptual_map stores the given order",
               s["_t_pipeline_after"] == ["lexical", "syntax", "semantic", "ir", "optimization", "codegen"])
        _check("record_checkpoint is idempotent by id (2 distinct checkpoints, not 3)", s["_t_checkpoint_count"] == 2)
        _check("record_discovered_concept is idempotent", s["_t_concept_count"] == 1)
        _check("record_compiler_decision stores the decision", s["_t_decision_recorded"])
        _check("has_incident is True after recording", s["_t_has_incident"])
        _check("has_incident is False for an unrecorded id", not s["_t_has_unknown_incident"])
        _check("record_incident is idempotent by id", s["_t_incident_count"] == 1)
        _check("something was actually written to the durable backend", s["_t_something_was_saved"])
        _check("reloaded (fresh-session) pipeline order matches what was saved",
               s["_t_reloaded_pipeline"] == ["lexical", "syntax", "semantic", "ir", "optimization", "codegen"])
        _check("reloaded checkpoints count matches what was saved", s["_t_reloaded_checkpoint_count"] == 2)
        _check("reloaded discovered concepts include what was saved", s["_t_reloaded_has_concept"])
        _check("reloaded incident log includes what was saved", s["_t_reloaded_has_incident"])

    at2 = AppTest.from_function(_appest_partial_restore_backfill, default_timeout=30)
    at2.run()
    _check("partial restore: AppTest ran without exception", not at2.exception, str(at2.exception))
    if not at2.exception:
        _check("a partially-shaped restored artifact is backfilled with all required top-level keys",
               at2.session_state["_t_backfilled_keys_present"])

    print(f"\n{_total - len(_failures)}/{_total} checks passed.")
    if _failures:
        print(f"\n{len(_failures)} FAILURES:")
        for f in _failures:
            print("  ", f)
        sys.exit(1)


_run()
