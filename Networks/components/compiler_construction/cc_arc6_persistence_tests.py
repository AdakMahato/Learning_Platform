"""Arc 6 persistence tests for cc_forge_state.py's expanded Compiler Forge
Project schema (Part 84/85/86): default creation of the new
diagnostic_spec fields, save/load round trip, Arc 0-5 data preservation,
fresh-session restoration + real-engine re-verification, backfill of a
pre-Arc-6 artifact, course-switch isolation, and Sandbox isolation.

Run via:
    python -m components.compiler_construction.cc_arc6_persistence_tests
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


def _appest_arc012345_then_arc6() -> None:
    import streamlit as st
    from core.course_context import set_active_course
    from core.course_loader import load_course
    from core import persistence as p
    from components.compiler_construction import cc_forge_state as forge

    set_active_course(load_course("compiler_construction"))
    backend = p.InMemoryStorageBackend()
    st.session_state["_persistence_backend"] = backend
    st.session_state["_persistence_is_durable"] = True

    # Real Arc 0-5 activity.
    forge.set_conceptual_map(["lexical", "syntax", "prediction", "parsing", "diagnostics"])
    forge.set_syntax_contract_status("frozen_for_parser_development")
    forge.set_prediction_spec_status("frozen_for_parser_execution")
    forge.set_parser_mode("table-driven LL(1)")
    forge.set_parser_contract_status("verified")

    before_arc0 = list(forge.ensure_project()["architecture"]["pipeline"])
    before_arc4 = dict(forge.ensure_project()["prediction_spec"])
    before_arc5 = dict(forge.ensure_project()["parser_spec"])

    # Now real Arc 6 activity.
    forge.set_recovery_mode("panic-mode with FOLLOW-derived synchronization")
    forge.set_synchronization_policy("FOLLOW(A) union EOF")
    forge.set_phrase_repair_policy("insert/delete/replace, real-parser validated")
    forge.set_diagnostic_grammar_version("4 rules: missing_rparen, extra_rparen, missing_semicolon_eof, overreaching_lparen")
    forge.add_verified_incident("cc6_test_1", "print(2;", "PANIC", "ANALYSIS_COMPLETED_WITH_ERRORS", False)
    forge.set_last_incident_summary({"incident_count": 1, "discarded_count": 1, "virtual_count": 0, "final_status": "ANALYSIS_COMPLETED_WITH_ERRORS"})
    forge.set_diagnostic_contract_status("verified")

    ds = forge.ensure_project()["diagnostic_spec"]
    st.session_state["_t_before_arc0"] = before_arc0
    st.session_state["_t_before_arc4"] = before_arc4
    st.session_state["_t_before_arc5"] = before_arc5
    st.session_state["_t_recovery_mode"] = ds["recovery_mode"]
    st.session_state["_t_sync_policy"] = ds["synchronization_policy"]
    st.session_state["_t_verified_incidents"] = list(ds["verified_incidents"])
    st.session_state["_t_last_summary"] = dict(ds["last_incident_summary"]) if ds["last_incident_summary"] else None
    st.session_state["_t_contract_status"] = ds["diagnostic_contract_status"]

    st.session_state["_t_arc0_preserved"] = list(forge.ensure_project()["architecture"]["pipeline"]) == before_arc0
    st.session_state["_t_arc4_preserved"] = forge.ensure_project()["prediction_spec"] == before_arc4
    st.session_state["_t_arc5_preserved"] = forge.ensure_project()["parser_spec"] == before_arc5


def _appest_fresh_session_reload() -> None:
    import streamlit as st
    from core.course_context import set_active_course
    from core.course_loader import load_course
    from core import persistence as p
    from components.compiler_construction import cc_forge_state as forge

    course = load_course("compiler_construction")
    set_active_course(course)
    backend = p.InMemoryStorageBackend()
    st.session_state["_persistence_backend"] = backend
    st.session_state["_persistence_is_durable"] = True
    p.run_persistence_lifecycle(course)

    forge.set_recovery_mode("panic-mode with FOLLOW-derived synchronization")
    forge.add_verified_incident("cc6_reload_1", "print(2;", "PANIC", "ANALYSIS_COMPLETED_WITH_ERRORS", False)

    for key in list(st.session_state.keys()):
        del st.session_state[key]
    st.session_state["_persistence_backend"] = backend
    st.session_state["_persistence_is_durable"] = True
    set_active_course(load_course("compiler_construction"))

    reloaded = forge.ensure_project()["diagnostic_spec"]
    st.session_state["_t_reloaded_mode"] = reloaded["recovery_mode"]
    st.session_state["_t_reloaded_incident"] = any(i["source"] == "print(2;" for i in reloaded["verified_incidents"])

    # A fresh session must re-derive the SAME recovery outcome purely from
    # Arc 4/5's canonical grammar/table/engine (never a stored trace).
    from components.compiler_construction import cc_arc6_recovery_model as rm

    src = reloaded["verified_incidents"][0]["source"]
    outcome = rm.run_recovery("PANIC", src)
    st.session_state["_t_recomputed_status"] = outcome.final_status
    st.session_state["_t_recomputed_native_accepted"] = outcome.native_accepted


def _appest_pre_arc6_backfill() -> None:
    import streamlit as st
    from core.course_context import set_active_course
    from core.course_loader import load_course
    from core import persistence as p
    from components.compiler_construction import cc_forge_state as forge

    course = load_course("compiler_construction")
    set_active_course(course)
    backend = p.InMemoryStorageBackend()
    st.session_state["_persistence_backend"] = backend
    st.session_state["_persistence_is_durable"] = True

    # Simulate a pre-Arc-6 artifact: has Arc 0-5 fields but no diagnostic_spec at all.
    pre_arc6 = {
        "language": {"name": "ForgeLang", "version": "FL-0", "case_sensitivity": True},
        "architecture": {"pipeline": ["lexical"], "front_end": [], "middle_end": [], "back_end": []},
        "learning": {"discovered_concepts": [], "checkpoints": []},
        "project": {"compiler_decisions": []},
        "arc_status": "Arc 5 complete",
        "language_contract": {"keywords": ["int"], "identifier_rule": None, "literal_rules": [], "operators": [],
                               "delimiters": [], "comment_rule": None, "whitespace_rule": None, "status": "frozen-for-lexical-analysis"},
        "examples": {"valid": [], "invalid": [], "boundary": []},
        "design_decisions": [], "specification_tests": [],
        "lexical_spec": {"token_rules": [], "arbitration_policy": None, "error_policy": None,
                          "source_tracking": None, "test_suite": [], "status": "Arc 2 complete"},
        "syntax_contract": {"version": "V1", "terminals": [], "nonterminals": [], "start_symbol": "program",
                             "productions": [], "precedence": None, "associativity": None, "valid_examples": [],
                             "invalid_examples": [], "ambiguity_cases": [], "grammar_tests": [],
                             "parse_tree_fixtures": [], "ast_schema": [], "ast_mappings": [],
                             "status": "frozen_for_parser_development"},
        "prediction_spec": {"strategy": "LL(1) predictive parsing (one-token lookahead)", "normalized_grammar_reference": "Arc 3",
                             "transformations_applied": [], "parser_ready_grammar_status": "already LL(1)",
                             "conflicts_diagnosed": [], "decision_tests": [], "status": "frozen_for_parser_execution"},
        "parser_spec": {"parser_version": "1.0", "parser_mode": "table-driven LL(1)",
                        "grammar_source": "Arc 4 parser-ready grammar", "start_symbol": "program", "eof_symbol": "EOF",
                        "parser_ready_status": "verified", "verified_examples": [], "last_verified_program": None,
                        "last_run_summary": None, "parser_contract_status": "verified"},
        # No "diagnostic_spec" key at all - this is the pre-Arc-6 shape.
    }
    p.save_course_artifact(backend, "compiler_construction", "forge_project", pre_arc6)
    p.run_persistence_lifecycle(course)

    project = forge.ensure_project()
    st.session_state["_t_arc5_untouched_by_backfill"] = project["parser_spec"]["parser_contract_status"] == "verified"
    st.session_state["_t_diagnostic_spec_backfilled"] = (
        "diagnostic_spec" in project and project["diagnostic_spec"]["verified_incidents"] == []
        and project["diagnostic_spec"]["diagnostic_contract_status"] == "not started"
    )
    forge.add_verified_incident("cc6_after_backfill", "int x = 3", "PANIC", "ANALYSIS_COMPLETED_WITH_ERRORS", False)
    st.session_state["_t_mutation_works_after_backfill"] = any(
        i["id"] == "cc6_after_backfill" for i in forge.ensure_project()["diagnostic_spec"]["verified_incidents"]
    )
    st.session_state["_t_arc5_still_intact_after_arc6_mutation"] = (
        forge.ensure_project()["parser_spec"]["parser_contract_status"] == "verified"
    )


def _appest_course_switch_isolation() -> None:
    import streamlit as st
    from core.course_context import set_active_course
    from core.course_loader import load_course as _lc
    from core import persistence as p
    from components.compiler_construction import cc_forge_state as forge

    backend = p.InMemoryStorageBackend()
    st.session_state["_persistence_backend"] = backend
    st.session_state["_persistence_is_durable"] = True

    cc = _lc("compiler_construction")
    set_active_course(cc)
    p.run_persistence_lifecycle(cc)
    forge.set_recovery_mode("panic-mode with FOLLOW-derived synchronization")
    cc_had_data = forge.ensure_project()["diagnostic_spec"]["recovery_mode"] == "panic-mode with FOLLOW-derived synchronization"

    toc = _lc("theory_of_computation")
    set_active_course(toc)
    p.run_persistence_lifecycle(toc)

    set_active_course(cc)
    p.run_persistence_lifecycle(cc)
    cc_restored = forge.ensure_project()["diagnostic_spec"]["recovery_mode"] == "panic-mode with FOLLOW-derived synchronization"

    st.session_state["_t_cc_had_data"] = cc_had_data
    st.session_state["_t_cc_restored_after_switch_back"] = cc_restored


def _appest_sandbox_does_not_mutate_canonical() -> None:
    import streamlit as st
    from core.course_context import set_active_course
    from core.course_loader import load_course as _lc
    from core import persistence as p
    from components.compiler_construction import cc_forge_state as forge
    from components.visualization_registry import get_sandbox_entry, render_visualization

    set_active_course(_lc("compiler_construction"))
    backend = p.InMemoryStorageBackend()
    st.session_state["_persistence_backend"] = backend
    st.session_state["_persistence_is_durable"] = True

    before = dict(forge.ensure_project()["diagnostic_spec"])
    for entry_id in ("cc_parser_incident_room", "cc_synchronization_workshop", "cc_local_repair_bench", "cc_recovery_strategy_lab"):
        entry_data = get_sandbox_entry(_lc("compiler_construction"), entry_id)
        config = {**entry_data.get("config", {}), "instance_id": f"sandbox_{entry_id}"}
        render_visualization(entry_data["component_id"], config)
    after = dict(forge.ensure_project()["diagnostic_spec"])
    st.session_state["_t_sandbox_did_not_corrupt_diagnostic_spec"] = before == after


def _appest_incident_log_canonical() -> None:
    import streamlit as st
    from core.course_context import set_active_course
    from core.course_loader import load_course
    from core import persistence as p
    from components.compiler_construction import cc_forge_state as forge

    course = load_course("compiler_construction")
    set_active_course(course)
    backend = p.InMemoryStorageBackend()
    st.session_state["_persistence_backend"] = backend
    st.session_state["_persistence_is_durable"] = True
    p.run_persistence_lifecycle(course)

    # An earlier-arc incident WITHOUT the new optional `details` field.
    forge.record_incident("026", "Earlier arc incident", "a", "b", "c", "d")
    forge.record_incident("029", "Arc 6 sync incident", "a", "b", "c", "d")
    forge.record_incident("033", "Parser Incident Command Dossier", "a", "b", "c", "d", details={"strategy": "PANIC", "status": "ANALYSIS_COMPLETED_WITH_ERRORS"})
    # Re-recording is idempotent (no duplicate Arc-6-only history).
    forge.record_incident("033", "duplicate attempt", "x", "x", "x", "x")
    forge.add_verified_incident("cc6_x", "print(2;", "PANIC", "ANALYSIS_COMPLETED_WITH_ERRORS", False, log_incident_id="033")
    forge.add_verified_incident("cc6_old", "print(2;", "PANIC", "ANALYSIS_COMPLETED_WITH_ERRORS", False)

    ids_before = [i["id"] for i in forge.ensure_log()["incidents"]]
    titles_before = [i["title"] for i in forge.ensure_log()["incidents"]]

    for key in list(st.session_state.keys()):
        del st.session_state[key]
    st.session_state["_persistence_backend"] = backend
    st.session_state["_persistence_is_durable"] = True
    set_active_course(load_course("compiler_construction"))

    log = forge.ensure_log()
    st.session_state["_t_ids_before"] = ids_before
    st.session_state["_t_titles_before"] = titles_before
    st.session_state["_t_ids_after"] = [i["id"] for i in log["incidents"]]
    st.session_state["_t_titles_after"] = [i["title"] for i in log["incidents"]]
    st.session_state["_t_has_details_033"] = "details" in next(i for i in log["incidents"] if i["id"] == "033")
    st.session_state["_t_no_details_026"] = "details" not in next(i for i in log["incidents"] if i["id"] == "026")
    rows = forge.ensure_project()["diagnostic_spec"]["verified_incidents"]
    log_ids = {i["id"] for i in log["incidents"]}
    st.session_state["_t_ledger_links_ok"] = all(r.get("log_incident_id") in log_ids for r in rows if "log_incident_id" in r) and any("log_incident_id" in r for r in rows)
    st.session_state["_t_ledger_has_old_row"] = any(r["id"] == "cc6_old" and "log_incident_id" not in r for r in rows)
    # Ledger rows carry no narrative fields - it is not a second incident history.
    st.session_state["_t_ledger_no_narrative"] = all("diagnosis" not in r and "learning_takeaway" not in r for r in rows)



def _run() -> None:
    from streamlit.testing.v1 import AppTest

    at1 = AppTest.from_function(_appest_arc012345_then_arc6, default_timeout=60)
    at1.run()
    _check("Arc 0-5-then-6 AppTest ran without exception", not at1.exception, str(at1.exception))
    if not at1.exception:
        s = at1.session_state
        _check("Arc 0 architecture pipeline preserved through Arc 6 mutation", s["_t_arc0_preserved"])
        _check("Arc 4 prediction_spec preserved through Arc 6 mutation", s["_t_arc4_preserved"])
        _check("Arc 5 parser_spec preserved through Arc 6 mutation", s["_t_arc5_preserved"])
        _check("recovery_mode persisted correctly", s["_t_recovery_mode"] == "panic-mode with FOLLOW-derived synchronization")
        _check("synchronization_policy persisted correctly", s["_t_sync_policy"] == "FOLLOW(A) union EOF")
        _check("verified_incidents persisted with real id", any(i["id"] == "cc6_test_1" for i in s["_t_verified_incidents"]))
        _check("last_incident_summary persisted as a compact dict, not a full trace",
               s["_t_last_summary"] == {"incident_count": 1, "discarded_count": 1, "virtual_count": 0, "final_status": "ANALYSIS_COMPLETED_WITH_ERRORS"})
        _check("diagnostic_contract_status persisted correctly", s["_t_contract_status"] == "verified")

    at2 = AppTest.from_function(_appest_fresh_session_reload, default_timeout=60)
    at2.run()
    _check("Fresh-session reload AppTest ran without exception", not at2.exception, str(at2.exception))
    if not at2.exception:
        s = at2.session_state
        _check("A fresh session reloads the persisted recovery_mode", s["_t_reloaded_mode"] == "panic-mode with FOLLOW-derived synchronization")
        _check("A fresh session reloads the persisted verified incident", s["_t_reloaded_incident"])
        _check("A fresh session's re-run of the real engine on the persisted incident recovers", s["_t_recomputed_status"] != "BLOCKED")
        _check("A fresh session's re-run correctly reports native_accepted=False for this malformed incident", s["_t_recomputed_native_accepted"] is False)

    at3 = AppTest.from_function(_appest_pre_arc6_backfill, default_timeout=60)
    at3.run()
    _check("Pre-Arc-6 backfill AppTest ran without exception", not at3.exception, str(at3.exception))
    if not at3.exception:
        s = at3.session_state
        _check("Backfilling diagnostic_spec does not touch Arc 5's parser_spec", s["_t_arc5_untouched_by_backfill"])
        _check("A pre-Arc-6 artifact is backfilled with empty diagnostic_spec defaults", s["_t_diagnostic_spec_backfilled"])
        _check("Mutations work correctly after backfill", s["_t_mutation_works_after_backfill"])
        _check("Arc 5 data remains intact after a post-backfill Arc 6 mutation", s["_t_arc5_still_intact_after_arc6_mutation"])

    at4 = AppTest.from_function(_appest_course_switch_isolation, default_timeout=60)
    at4.run()
    _check("Course-switch isolation AppTest ran without exception", not at4.exception, str(at4.exception))
    if not at4.exception:
        s = at4.session_state
        _check("Arc 6 diagnostic_spec data was recorded before switching", s["_t_cc_had_data"])
        _check("Switching back to compiler_construction restores diagnostic_spec data", s["_t_cc_restored_after_switch_back"])

    at5 = AppTest.from_function(_appest_sandbox_does_not_mutate_canonical, default_timeout=60)
    at5.run()
    _check("Sandbox-isolation AppTest ran without exception", not at5.exception, str(at5.exception))
    if not at5.exception:
        _check("Opening every Arc 6 Sandbox tool does not mutate canonical diagnostic_spec",
               at5.session_state["_t_sandbox_did_not_corrupt_diagnostic_spec"])

    at6 = AppTest.from_function(_appest_incident_log_canonical, default_timeout=60)
    at6.run()
    _check("Incident-log canonicality AppTest ran without exception", not at6.exception, str(at6.exception))
    if not at6.exception:
        s6 = at6.session_state
        _check("Canonical log holds earlier-arc 026 plus Arc 6 029 and 033 in order, with no duplicates",
               list(s6["_t_ids_before"]) == ["026", "029", "033"], str(list(s6["_t_ids_before"])))
        _check("Fresh-session hydration preserves the identical log history", list(s6["_t_ids_after"]) == list(s6["_t_ids_before"]) and list(s6["_t_titles_after"]) == list(s6["_t_titles_before"]))
        _check("Re-recording an existing id does not overwrite or duplicate it", "duplicate attempt" not in list(s6["_t_titles_after"]))
        _check("Optional details persist; older entries without details still load", s6["_t_has_details_033"] and s6["_t_no_details_026"])
        _check("Ledger rows link to EXISTING canonical log ids", s6["_t_ledger_links_ok"])
        _check("Old ledger rows without log_incident_id still load", s6["_t_ledger_has_old_row"])
        _check("Ledger stores no incident narrative (not a second incident history)", s6["_t_ledger_no_narrative"])


    print(f"\n{_total - len(_failures)}/{_total} checks passed.")
    if _failures:
        print(f"\n{len(_failures)} FAILURES:")
        for f in _failures:
            print("  ", f)
        sys.exit(1)


_run()
