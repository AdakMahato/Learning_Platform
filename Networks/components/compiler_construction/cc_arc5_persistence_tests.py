"""Arc 5 persistence tests for cc_forge_state.py's expanded Compiler Forge
Project schema (Part 28/46): default creation of the new parser_spec
fields, save/load round trip, Arc 0-4 data preservation, fresh-session
restoration + real-engine re-verification, backfill of a pre-Arc-5
artifact, course-switch isolation, and Sandbox isolation.

Run via:
    python -m components.compiler_construction.cc_arc5_persistence_tests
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


def _appest_arc01234_then_arc5() -> None:
    import streamlit as st
    from core.course_context import set_active_course
    from core.course_loader import load_course
    from core import persistence as p
    from components.compiler_construction import cc_forge_state as forge

    set_active_course(load_course("compiler_construction"))
    backend = p.InMemoryStorageBackend()
    st.session_state["_persistence_backend"] = backend
    st.session_state["_persistence_is_durable"] = True

    # Real Arc 0-4 activity.
    forge.set_conceptual_map(["lexical", "syntax", "prediction", "parsing"])
    forge.update_language_contract(keywords=["int", "print"], status="frozen-for-lexical-analysis")
    forge.set_lexical_spec_status("Arc 2 complete")
    forge.set_syntax_grammar("ForgeLang Syntax V1", ["INT"], ["program"], "program",
                              [{"lhs": "program", "alternatives": ["statement*"]}])
    forge.set_syntax_contract_status("frozen_for_parser_development")
    forge.set_prediction_strategy("LL(1) predictive parsing (one-token lookahead)")
    forge.set_prediction_spec_status("frozen_for_parser_execution")

    before_arc0 = list(forge.ensure_project()["architecture"]["pipeline"])
    before_arc3 = dict(forge.ensure_project()["syntax_contract"])
    before_arc4 = dict(forge.ensure_project()["prediction_spec"])

    # Now real Arc 5 activity.
    forge.set_parser_mode("table-driven LL(1)")
    forge.set_parser_symbols("program", "EOF")
    forge.add_verified_example("cc5_test_1", "int x = 3;", True)
    forge.set_last_run_summary({"token_count": 5, "total_steps": 16, "expand_count": 7, "match_count": 5, "epsilon_count": 3, "status": "ACCEPTED"})
    forge.set_parser_ready_status("verified via capstone transfer run")
    forge.set_parser_contract_status("verified")

    ps = forge.ensure_project()["parser_spec"]
    st.session_state["_t_before_arc0"] = before_arc0
    st.session_state["_t_before_arc3"] = before_arc3
    st.session_state["_t_before_arc4"] = before_arc4
    st.session_state["_t_parser_mode"] = ps["parser_mode"]
    st.session_state["_t_start_symbol"] = ps["start_symbol"]
    st.session_state["_t_eof_symbol"] = ps["eof_symbol"]
    st.session_state["_t_verified_examples"] = list(ps["verified_examples"])
    st.session_state["_t_last_run_summary"] = dict(ps["last_run_summary"]) if ps["last_run_summary"] else None
    st.session_state["_t_parser_ready_status"] = ps["parser_ready_status"]
    st.session_state["_t_contract_status"] = ps["parser_contract_status"]

    # Confirm Arc 0/3/4 data untouched by Arc 5 mutations.
    st.session_state["_t_arc0_preserved"] = list(forge.ensure_project()["architecture"]["pipeline"]) == before_arc0
    st.session_state["_t_arc3_preserved"] = forge.ensure_project()["syntax_contract"] == before_arc3
    st.session_state["_t_arc4_preserved"] = forge.ensure_project()["prediction_spec"] == before_arc4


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

    forge.set_parser_mode("table-driven LL(1)")
    forge.set_parser_symbols("program", "EOF")
    forge.add_verified_example("cc5_reload_1", "print(2);", True)

    # Simulate a brand-new session against the SAME durable backend.
    for key in list(st.session_state.keys()):
        del st.session_state[key]
    st.session_state["_persistence_backend"] = backend
    st.session_state["_persistence_is_durable"] = True
    set_active_course(load_course("compiler_construction"))

    reloaded = forge.ensure_project()["parser_spec"]
    st.session_state["_t_reloaded_mode"] = reloaded["parser_mode"]
    st.session_state["_t_reloaded_example"] = any(e["source"] == "print(2);" for e in reloaded["verified_examples"])

    # A fresh session must be able to re-derive the SAME acceptance/trace
    # checkpoints for the persisted verified example, purely from Arc 4's
    # canonical grammar/table (never a stored trace) - Part 46's exact
    # "fresh session -> hydrated upstream artifacts -> run parser -> same
    # acceptance -> same checkpoints" requirement.
    from components.compiler_construction import cc_arc4_syntax_model as sx
    from components.compiler_construction import cc_arc3_syntax_model as sm3
    from components.compiler_construction import cc_arc5_parser_model as pmod

    src = reloaded["verified_examples"][0]["source"]
    tokens = sm3.tokenize_syntax(src)
    terms = sm3.terminals_of(tokens)
    trace = pmod.run_parser(sx.GRAMMAR, sx.TABLE, terms, tokens=tokens)
    st.session_state["_t_recomputed_accepted"] = trace.accepted
    st.session_state["_t_recomputed_step_count"] = len(trace.steps)


def _appest_pre_arc5_backfill() -> None:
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

    # Simulate a pre-Arc-5 artifact: has Arc 0-4 fields but no parser_spec at all.
    pre_arc5 = {
        "language": {"name": "ForgeLang", "version": "FL-0", "case_sensitivity": True},
        "architecture": {"pipeline": ["lexical"], "front_end": [], "middle_end": [], "back_end": []},
        "learning": {"discovered_concepts": [], "checkpoints": []},
        "project": {"compiler_decisions": []},
        "arc_status": "Arc 4 complete",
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
        # No "parser_spec" key at all - this is the pre-Arc-5 shape.
    }
    p.save_course_artifact(backend, "compiler_construction", "forge_project", pre_arc5)
    p.run_persistence_lifecycle(course)

    project = forge.ensure_project()
    st.session_state["_t_arc4_untouched_by_backfill"] = project["prediction_spec"]["status"] == "frozen_for_parser_execution"
    st.session_state["_t_parser_spec_backfilled"] = (
        "parser_spec" in project and project["parser_spec"]["verified_examples"] == []
        and project["parser_spec"]["parser_contract_status"] == "not started"
    )
    forge.add_verified_example("cc5_after_backfill", "int x = 3;", True)
    st.session_state["_t_mutation_works_after_backfill"] = any(
        e["id"] == "cc5_after_backfill" for e in forge.ensure_project()["parser_spec"]["verified_examples"]
    )
    st.session_state["_t_arc4_still_intact_after_arc5_mutation"] = (
        forge.ensure_project()["prediction_spec"]["status"] == "frozen_for_parser_execution"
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
    forge.set_parser_mode("table-driven LL(1)")
    cc_had_data = forge.ensure_project()["parser_spec"]["parser_mode"] == "table-driven LL(1)"

    toc = _lc("theory_of_computation")
    set_active_course(toc)
    p.run_persistence_lifecycle(toc)

    set_active_course(cc)
    p.run_persistence_lifecycle(cc)
    cc_restored = forge.ensure_project()["parser_spec"]["parser_mode"] == "table-driven LL(1)"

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

    before = dict(forge.ensure_project()["parser_spec"])
    for entry_id in ("cc_parser_control_room", "cc_stack_surgery_lab", "cc_prediction_to_action_studio", "cc_parser_faces_observatory"):
        entry_data = get_sandbox_entry(_lc("compiler_construction"), entry_id)
        config = {**entry_data.get("config", {}), "instance_id": f"sandbox_{entry_id}"}
        render_visualization(entry_data["component_id"], config)
    after = dict(forge.ensure_project()["parser_spec"])
    st.session_state["_t_sandbox_did_not_corrupt_parser_spec"] = before == after


def _run() -> None:
    from streamlit.testing.v1 import AppTest

    at1 = AppTest.from_function(_appest_arc01234_then_arc5, default_timeout=60)
    at1.run()
    _check("Arc 0-4-then-5 AppTest ran without exception", not at1.exception, str(at1.exception))
    if not at1.exception:
        s = at1.session_state
        _check("Arc 0 architecture pipeline preserved through Arc 5 mutation", s["_t_arc0_preserved"])
        _check("Arc 3 syntax_contract preserved through Arc 5 mutation", s["_t_arc3_preserved"])
        _check("Arc 4 prediction_spec preserved through Arc 5 mutation", s["_t_arc4_preserved"])
        _check("parser_mode persisted correctly", s["_t_parser_mode"] == "table-driven LL(1)")
        _check("start_symbol/eof_symbol persisted correctly", s["_t_start_symbol"] == "program" and s["_t_eof_symbol"] == "EOF")
        _check("verified_examples persisted with real id", any(e["id"] == "cc5_test_1" for e in s["_t_verified_examples"]))
        _check("last_run_summary persisted as a compact dict, not a full trace",
               s["_t_last_run_summary"] == {"token_count": 5, "total_steps": 16, "expand_count": 7, "match_count": 5, "epsilon_count": 3, "status": "ACCEPTED"})
        _check("parser_ready_status persisted correctly", s["_t_parser_ready_status"] == "verified via capstone transfer run")
        _check("parser_contract_status persisted correctly", s["_t_contract_status"] == "verified")

    at2 = AppTest.from_function(_appest_fresh_session_reload, default_timeout=60)
    at2.run()
    _check("Fresh-session reload AppTest ran without exception", not at2.exception, str(at2.exception))
    if not at2.exception:
        s = at2.session_state
        _check("A fresh session reloads the persisted parser_mode", s["_t_reloaded_mode"] == "table-driven LL(1)")
        _check("A fresh session reloads the persisted verified example", s["_t_reloaded_example"])
        _check("A fresh session's re-run of the real engine on the persisted example ACCEPTS", s["_t_recomputed_accepted"])
        _check("A fresh session's re-run produces a real, non-trivial step count", s["_t_recomputed_step_count"] > 5)

    at3 = AppTest.from_function(_appest_pre_arc5_backfill, default_timeout=60)
    at3.run()
    _check("Pre-Arc-5 backfill AppTest ran without exception", not at3.exception, str(at3.exception))
    if not at3.exception:
        s = at3.session_state
        _check("Backfilling parser_spec does not touch Arc 4's prediction_spec", s["_t_arc4_untouched_by_backfill"])
        _check("A pre-Arc-5 artifact is backfilled with empty parser_spec defaults", s["_t_parser_spec_backfilled"])
        _check("Mutations work correctly after backfill", s["_t_mutation_works_after_backfill"])
        _check("Arc 4 data remains intact after a post-backfill Arc 5 mutation", s["_t_arc4_still_intact_after_arc5_mutation"])

    at4 = AppTest.from_function(_appest_course_switch_isolation, default_timeout=60)
    at4.run()
    _check("Course-switch isolation AppTest ran without exception", not at4.exception, str(at4.exception))
    if not at4.exception:
        s = at4.session_state
        _check("Arc 5 parser_spec data was recorded before switching", s["_t_cc_had_data"])
        _check("Switching back to compiler_construction restores parser_spec data", s["_t_cc_restored_after_switch_back"])

    at5 = AppTest.from_function(_appest_sandbox_does_not_mutate_canonical, default_timeout=60)
    at5.run()
    _check("Sandbox-isolation AppTest ran without exception", not at5.exception, str(at5.exception))
    if not at5.exception:
        _check("Opening every Arc 5 Sandbox tool does not mutate canonical parser_spec",
               at5.session_state["_t_sandbox_did_not_corrupt_parser_spec"])

    print(f"\n{_total - len(_failures)}/{_total} checks passed.")
    if _failures:
        print(f"\n{len(_failures)} FAILURES:")
        for f in _failures:
            print("  ", f)
        sys.exit(1)


_run()
