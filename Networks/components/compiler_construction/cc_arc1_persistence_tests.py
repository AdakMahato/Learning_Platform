"""Arc 1 persistence tests for cc_forge_state.py's expanded Compiler
Forge Project schema (Part 41): default creation of the new Arc 1 fields,
save/load round trip, freeze behavior, incident insertion, and - the
explicit non-negotiable - Arc 0 data preservation when Arc 1 data is
added. Follows the same real-AppTest-with-InMemoryStorageBackend pattern
as cc_forge_state_tests.py.

Run via:
    python -m components.compiler_construction.cc_arc1_persistence_tests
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


def _appest_arc0_then_arc1() -> None:
    """A learner who already completed Arc 0 (real Arc 0 data present)
    now does Arc 1 work - confirm Arc 0 data survives untouched and Arc 1
    fields are added correctly, then confirm a fresh-session reload
    preserves everything together."""
    import streamlit as st
    from core.course_context import set_active_course
    from core.course_loader import load_course
    from core import persistence as p
    from components.compiler_construction import cc_forge_state as forge

    set_active_course(load_course("compiler_construction"))
    backend = p.InMemoryStorageBackend()
    st.session_state["_persistence_backend"] = backend
    st.session_state["_persistence_is_durable"] = True

    # Real Arc 0 activity first.
    forge.set_conceptual_map(["lexical", "syntax", "semantic", "ir", "optimization", "codegen"])
    forge.record_checkpoint("arc0_foundation", "Arc 0 checkpoint")
    forge.record_incident("incident_001", "The Black-Box Compiler", "a1", "e1", "d1", "t1")
    forge.set_arc_status("Arc 0 complete")

    # Now real Arc 1 activity.
    forge.update_language_contract(keywords=["int", "print"], identifier_rule="letter/_ start, then letter/digit/_")
    forge.add_example("valid", "int x = 4;")
    forge.add_example("invalid", "2x")
    forge.record_design_decision("case_sensitive", "ForgeLang V0 is case-sensitive.")
    forge.add_specification_test("t1", "print2", "IDENTIFIER", "IDENTIFIER", True)
    forge.set_case_sensitivity(True)
    forge.record_incident("incident_002", "The Underspecified Language", "a2", "e2", "d2", "t2")
    forge.record_incident("incident_003", "The Keyword Trap", "a3", "e3", "d3", "t3")

    project = forge.ensure_project()
    arc0_pipeline_preserved = project["architecture"]["pipeline"] == ["lexical", "syntax", "semantic", "ir", "optimization", "codegen"]
    arc0_checkpoint_preserved = any(c["id"] == "arc0_foundation" for c in project["learning"]["checkpoints"])
    arc1_contract_saved = project["language_contract"]["keywords"] == ["int", "print"]
    arc1_examples_saved = (
        any(e["text"] == "int x = 4;" for e in project["examples"]["valid"])
        and any(e["text"] == "2x" for e in project["examples"]["invalid"])
    )
    arc1_decision_saved = any(d["id"] == "case_sensitive" for d in project["design_decisions"])
    arc1_spec_test_saved = any(t["id"] == "t1" for t in project["specification_tests"])
    case_sensitivity_saved = project["language"]["case_sensitivity"] is True

    log = forge.ensure_log()
    all_three_incidents_present = {"incident_001", "incident_002", "incident_003"} == {i["id"] for i in log["incidents"]}

    # Freeze behavior.
    not_frozen_yet = not forge.is_language_contract_frozen()
    forge.freeze_language_contract()
    frozen_after_freeze_call = forge.is_language_contract_frozen()

    # Simulate a brand-new session reading the SAME backend (only keys set
    # AFTER this clear survive into at.session_state once .run() returns).
    st.session_state.clear()
    st.session_state["_persistence_backend"] = backend
    st.session_state["_persistence_is_durable"] = True
    set_active_course(load_course("compiler_construction"))

    reloaded = forge.ensure_project()
    reloaded_log = forge.ensure_log()
    st.session_state["_t_arc0_pipeline_preserved"] = arc0_pipeline_preserved
    st.session_state["_t_arc0_checkpoint_preserved"] = arc0_checkpoint_preserved
    st.session_state["_t_arc1_contract_saved"] = arc1_contract_saved
    st.session_state["_t_arc1_examples_saved"] = arc1_examples_saved
    st.session_state["_t_arc1_decision_saved"] = arc1_decision_saved
    st.session_state["_t_arc1_spec_test_saved"] = arc1_spec_test_saved
    st.session_state["_t_case_sensitivity_saved"] = case_sensitivity_saved
    st.session_state["_t_all_three_incidents_present"] = all_three_incidents_present
    st.session_state["_t_not_frozen_yet"] = not_frozen_yet
    st.session_state["_t_frozen_after_freeze_call"] = frozen_after_freeze_call
    st.session_state["_t_reloaded_arc0_pipeline"] = reloaded["architecture"]["pipeline"] == ["lexical", "syntax", "semantic", "ir", "optimization", "codegen"]
    st.session_state["_t_reloaded_arc1_contract"] = reloaded["language_contract"]["keywords"] == ["int", "print"]
    st.session_state["_t_reloaded_frozen_status"] = reloaded["language_contract"]["status"] == "frozen-for-lexical-analysis"
    st.session_state["_t_reloaded_all_incidents"] = {"incident_001", "incident_002", "incident_003"} == {i["id"] for i in reloaded_log["incidents"]}


def _appest_backfill_arc0_only_artifact() -> None:
    """A learner's durably-saved artifact predates Arc 1 entirely (an
    Arc-0-only save) - ensure_project must backfill every Arc 1 field
    without touching or losing the existing Arc 0 data."""
    import streamlit as st
    from core.course_context import set_active_course
    from core.course_loader import load_course
    from core import persistence as p
    from components.compiler_construction import cc_forge_state as forge

    set_active_course(load_course("compiler_construction"))
    backend = p.InMemoryStorageBackend()
    arc0_only_data = {
        "language": {"name": "ForgeLang", "version": "FL-0"},  # no case_sensitivity key at all
        "architecture": {"pipeline": ["lexical"], "front_end": [], "middle_end": [], "back_end": []},
        "learning": {"discovered_concepts": ["compiler"], "checkpoints": [{"id": "arc0_foundation", "note": "x"}]},
        "project": {"compiler_decisions": []},
        "arc_status": "Arc 0 complete",
        # deliberately no language_contract/examples/design_decisions/specification_tests at all
    }
    p.save_course_artifact(backend, "compiler_construction", "forge_project", arc0_only_data)
    st.session_state["_persistence_backend"] = backend
    st.session_state["_persistence_is_durable"] = True

    project = forge.ensure_project()
    st.session_state["_t_arc0_data_untouched"] = (
        project["architecture"]["pipeline"] == ["lexical"]
        and project["learning"]["discovered_concepts"] == ["compiler"]
        and any(c["id"] == "arc0_foundation" for c in project["learning"]["checkpoints"])
    )
    st.session_state["_t_arc1_fields_backfilled"] = all(
        k in project for k in ("language_contract", "examples", "design_decisions", "specification_tests")
    )
    st.session_state["_t_case_sensitivity_backfilled_to_none"] = project["language"]["case_sensitivity"] is None

    # Confirm Arc 1 mutators work correctly on a backfilled entry.
    forge.update_language_contract(keywords=["int", "print"])
    after = forge.ensure_project()
    st.session_state["_t_arc1_mutation_works_after_backfill"] = after["language_contract"]["keywords"] == ["int", "print"]
    st.session_state["_t_arc0_data_still_intact_after_mutation"] = after["architecture"]["pipeline"] == ["lexical"]


def _run() -> None:
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_function(_appest_arc0_then_arc1, default_timeout=30)
    at.run()
    _check("Arc0+Arc1 flow: AppTest ran without exception", not at.exception, str(at.exception))
    if not at.exception:
        s = at.session_state
        _check("Arc 0 pipeline data preserved after Arc 1 activity", s["_t_arc0_pipeline_preserved"])
        _check("Arc 0 checkpoint preserved after Arc 1 activity", s["_t_arc0_checkpoint_preserved"])
        _check("Arc 1 language contract saved", s["_t_arc1_contract_saved"])
        _check("Arc 1 valid/invalid examples saved", s["_t_arc1_examples_saved"])
        _check("Arc 1 design decision saved", s["_t_arc1_decision_saved"])
        _check("Arc 1 specification test saved", s["_t_arc1_spec_test_saved"])
        _check("case_sensitivity saved as True", s["_t_case_sensitivity_saved"])
        _check("all three incidents present (001 preserved, 002+003 added)", s["_t_all_three_incidents_present"])
        _check("contract is NOT frozen before freeze_language_contract()", s["_t_not_frozen_yet"])
        _check("contract IS frozen after freeze_language_contract()", s["_t_frozen_after_freeze_call"])
        _check("reloaded (fresh-session) Arc 0 pipeline matches what was saved", s["_t_reloaded_arc0_pipeline"])
        _check("reloaded Arc 1 contract matches what was saved", s["_t_reloaded_arc1_contract"])
        _check("reloaded frozen status persists across a fresh session", s["_t_reloaded_frozen_status"])
        _check("reloaded incident log includes all three incidents", s["_t_reloaded_all_incidents"])

    at2 = AppTest.from_function(_appest_backfill_arc0_only_artifact, default_timeout=30)
    at2.run()
    _check("Arc0-only backfill: AppTest ran without exception", not at2.exception, str(at2.exception))
    if not at2.exception:
        s2 = at2.session_state
        _check("Arc 0 data is completely untouched by the Arc 1 backfill", s2["_t_arc0_data_untouched"])
        _check("all 4 Arc 1 top-level fields are backfilled", s2["_t_arc1_fields_backfilled"])
        _check("case_sensitivity backfills to None (not yet declared)", s2["_t_case_sensitivity_backfilled_to_none"])
        _check("Arc 1 mutators work correctly on a backfilled entry", s2["_t_arc1_mutation_works_after_backfill"])
        _check("Arc 0 data remains intact after an Arc 1 mutation", s2["_t_arc0_data_still_intact_after_mutation"])

    print(f"\n{_total - len(_failures)}/{_total} checks passed.")
    if _failures:
        print(f"\n{len(_failures)} FAILURES:")
        for f in _failures:
            print("  ", f)
        sys.exit(1)


_run()
