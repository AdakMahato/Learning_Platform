"""Arc 2 persistence tests for cc_forge_state.py's expanded Compiler
Forge Project schema (Part 28): default creation of the new lexical_spec
fields, save/load round trip, and - the explicit non-negotiable - Arc 0
and Arc 1 data preservation when Arc 2 data is added. Follows the same
real-AppTest-with-InMemoryStorageBackend pattern as
cc_arc1_persistence_tests.py.

Run via:
    python -m components.compiler_construction.cc_arc2_persistence_tests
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


def _appest_arc0_arc1_then_arc2() -> None:
    """A learner who already completed Arc 0 and Arc 1 (real data
    present for both) now does Arc 2 work - confirm both survive
    untouched and Arc 2 fields are added correctly, then confirm a
    fresh-session reload preserves everything together."""
    import streamlit as st
    from core.course_context import set_active_course
    from core.course_loader import load_course
    from core import persistence as p
    from components.compiler_construction import cc_forge_state as forge
    from components.compiler_construction import cc_arc2_lexer_model as lx

    set_active_course(load_course("compiler_construction"))
    backend = p.InMemoryStorageBackend()
    st.session_state["_persistence_backend"] = backend
    st.session_state["_persistence_is_durable"] = True

    # Real Arc 0 activity.
    forge.set_conceptual_map(["lexical", "syntax", "semantic", "ir", "optimization", "codegen"])
    forge.record_checkpoint("arc0_foundation", "Arc 0 checkpoint")
    forge.record_incident("incident_001", "The Black-Box Compiler", "a1", "e1", "d1", "t1")
    forge.set_arc_status("Arc 0 complete")

    # Real Arc 1 activity.
    forge.update_language_contract(keywords=["int", "print"], identifier_rule="letter/_ start, then letter/digit/_")
    forge.add_example("valid", "int x = 4;")
    forge.freeze_language_contract()
    forge.record_incident("incident_002", "The Underspecified Language", "a2", "e2", "d2", "t2")
    forge.record_incident("incident_003", "The Keyword Trap", "a3", "e3", "d3", "t3")

    # Real Arc 2 activity.
    rules = lx.build_forgelang_rules()
    rules_data = [{"name": r.name, "category": r.category, "pattern": r.pattern,
                    "action": r.action, "priority": r.priority} for r in rules]
    forge.set_token_rules(rules_data)
    forge.set_arbitration_policy("longest match, ties broken by rule priority")
    forge.set_error_policy("no lexical rule matches at least one character at the current position")
    forge.set_source_tracking_policy("absolute index + 1-based line/column; token end is exclusive")
    forge.add_lexer_test("t1", "print2", ["IDENTIFIER"], "keyword-shaped identifier")
    forge.add_lexer_test("t2", "//x", [], "comment fully skipped")
    forge.set_lexical_spec_status("Arc 2 complete")
    forge.record_incident("incident_004", "The Blind Scanner", "a4", "e4", "d4", "t4")

    project = forge.ensure_project()
    arc0_preserved = project["architecture"]["pipeline"] == ["lexical", "syntax", "semantic", "ir", "optimization", "codegen"]
    arc1_contract_preserved = project["language_contract"]["keywords"] == ["int", "print"]
    arc1_frozen_preserved = project["language_contract"]["status"] == "frozen-for-lexical-analysis"
    arc2_rules_saved = len(project["lexical_spec"]["token_rules"]) == len(rules_data)
    arc2_rule_names_correct = {r["name"] for r in project["lexical_spec"]["token_rules"]} == {r.name for r in rules}
    arc2_policy_saved = project["lexical_spec"]["arbitration_policy"] is not None
    arc2_tests_saved = len(project["lexical_spec"]["test_suite"]) == 2
    arc2_status_saved = project["lexical_spec"]["status"] == "Arc 2 complete"

    log = forge.ensure_log()
    all_four_incidents = {"incident_001", "incident_002", "incident_003", "incident_004"} == {i["id"] for i in log["incidents"]}

    # Simulate a brand-new session reading from the SAME backend (only
    # keys set AFTER this clear survive into at.session_state).
    st.session_state.clear()
    st.session_state["_persistence_backend"] = backend
    st.session_state["_persistence_is_durable"] = True
    set_active_course(load_course("compiler_construction"))

    reloaded = forge.ensure_project()
    reloaded_log = forge.ensure_log()

    st.session_state["_t_arc0_preserved"] = arc0_preserved
    st.session_state["_t_arc1_contract_preserved"] = arc1_contract_preserved
    st.session_state["_t_arc1_frozen_preserved"] = arc1_frozen_preserved
    st.session_state["_t_arc2_rules_saved"] = arc2_rules_saved
    st.session_state["_t_arc2_rule_names_correct"] = arc2_rule_names_correct
    st.session_state["_t_arc2_policy_saved"] = arc2_policy_saved
    st.session_state["_t_arc2_tests_saved"] = arc2_tests_saved
    st.session_state["_t_arc2_status_saved"] = arc2_status_saved
    st.session_state["_t_all_four_incidents"] = all_four_incidents
    st.session_state["_t_reloaded_arc0_pipeline"] = reloaded["architecture"]["pipeline"] == ["lexical", "syntax", "semantic", "ir", "optimization", "codegen"]
    st.session_state["_t_reloaded_arc1_contract"] = reloaded["language_contract"]["keywords"] == ["int", "print"]
    st.session_state["_t_reloaded_arc2_rules"] = len(reloaded["lexical_spec"]["token_rules"]) == len(rules_data)
    st.session_state["_t_reloaded_arc2_tests"] = len(reloaded["lexical_spec"]["test_suite"]) == 2
    st.session_state["_t_reloaded_all_incidents"] = {"incident_001", "incident_002", "incident_003", "incident_004"} == {i["id"] for i in reloaded_log["incidents"]}

    # Derived-model reconstruction: rebuild compiled rules from the
    # persisted canonical data and confirm they still tokenize correctly
    # (Part 28: "A fresh session must restore the project and
    # reconstruct derived model state correctly").
    rebuilt_rules = tuple(
        lx.LexRule(r["name"], r["category"], r["pattern"], r["action"], r["priority"])
        for r in reloaded["lexical_spec"]["token_rules"]
    )
    rebuilt_compiled = lx.compile_rules(rebuilt_rules)
    rebuilt_result = lx.tokenize("print2", rebuilt_compiled)
    st.session_state["_t_rebuilt_model_works"] = (
        len(rebuilt_result.tokens) == 1 and rebuilt_result.tokens[0].category == "IDENTIFIER"
    )


def _appest_backfill_pre_arc2_artifact() -> None:
    """A learner's durably-saved artifact predates Arc 2 entirely (an
    Arc-0/Arc-1-only save) - ensure_project must backfill lexical_spec
    without touching or losing any existing data."""
    import streamlit as st
    from core.course_context import set_active_course
    from core.course_loader import load_course
    from core import persistence as p
    from components.compiler_construction import cc_forge_state as forge

    set_active_course(load_course("compiler_construction"))
    backend = p.InMemoryStorageBackend()
    pre_arc2_data = {
        "language": {"name": "ForgeLang", "version": "FL-0", "case_sensitivity": True},
        "architecture": {"pipeline": ["lexical"], "front_end": [], "middle_end": [], "back_end": []},
        "learning": {"discovered_concepts": [], "checkpoints": []},
        "project": {"compiler_decisions": []},
        "arc_status": "Arc 1 complete",
        "language_contract": {"keywords": ["int", "print"], "identifier_rule": "x", "literal_rules": ["x"],
                               "operators": ["+"], "delimiters": ["("], "comment_rule": "//",
                               "whitespace_rule": "space", "status": "frozen-for-lexical-analysis"},
        "examples": {"valid": ["int x = 4;"], "invalid": [], "boundary": []},
        "design_decisions": [],
        "specification_tests": [],
        # deliberately no lexical_spec key at all
    }
    p.save_course_artifact(backend, "compiler_construction", "forge_project", pre_arc2_data)
    st.session_state["_persistence_backend"] = backend
    st.session_state["_persistence_is_durable"] = True

    project = forge.ensure_project()
    st.session_state["_t_arc1_data_untouched"] = (
        project["language_contract"]["keywords"] == ["int", "print"]
        and project["language_contract"]["status"] == "frozen-for-lexical-analysis"
        and project["examples"]["valid"] == ["int x = 4;"]
    )
    st.session_state["_t_lexical_spec_backfilled"] = (
        "lexical_spec" in project
        and project["lexical_spec"]["token_rules"] == []
        and project["lexical_spec"]["status"] == "not started"
    )

    forge.set_token_rules([{"name": "X", "category": "X", "pattern": "x", "action": "emit", "priority": 0}])
    after = forge.ensure_project()
    st.session_state["_t_arc2_mutation_works_after_backfill"] = len(after["lexical_spec"]["token_rules"]) == 1
    st.session_state["_t_arc1_intact_after_arc2_mutation"] = after["language_contract"]["keywords"] == ["int", "print"]


def _appest_sandbox_does_not_corrupt_mission_state() -> None:
    """Part 38: Sandbox interaction must not falsely mark mission
    progress complete, and must not corrupt the shared Forge Project in
    a way that differs from deliberate mission-driven updates - both
    read/write the SAME project (by design, it's one learner artifact),
    but opening a Sandbox tool must not itself create bogus data."""
    import streamlit as st
    from core.course_context import set_active_course
    from core.course_loader import load_course
    from core import persistence as p
    from components.compiler_construction import cc_forge_state as forge
    from components.visualization_registry import render_visualization

    set_active_course(load_course("compiler_construction"))
    backend = p.InMemoryStorageBackend()
    st.session_state["_persistence_backend"] = backend
    st.session_state["_persistence_is_durable"] = True

    forge.set_token_rules([{"name": "X", "category": "X", "pattern": "x", "action": "emit", "priority": 0}])
    before = forge.ensure_project()["lexical_spec"]["token_rules"]

    # Open a Sandbox tool (its own isolated instance_id) - must not
    # touch the mission-driven token_rules list at all.
    render_visualization("cc_arc2_regex_builder", {"mode": "pattern_builder", "instance_id": "sandbox_cc_regex_pattern_workshop"})

    after = forge.ensure_project()["lexical_spec"]["token_rules"]
    st.session_state["_t_sandbox_did_not_corrupt_token_rules"] = before == after


def _appest_arc1_contract_drives_arc2_lexer() -> None:
    """Closure check: Arc 2's working lexer must be DERIVED from Arc 1's
    persisted language_contract, never a second hard-coded ForgeLang
    specification. Proves the full chain: contract -> rule set -> lexer
    behavior, with a contract whose keywords differ from ForgeLang's
    documented defaults (int/print), so a hard-coded fallback would be
    caught immediately."""
    import streamlit as st
    from core.course_context import set_active_course
    from core.course_loader import load_course
    from core import persistence as p
    from components.compiler_construction import cc_forge_state as forge
    from components.compiler_construction import cc_arc2_lexer_model as lx
    from components.compiler_construction import cc_arc2_lexer_build as build

    set_active_course(load_course("compiler_construction"))
    backend = p.InMemoryStorageBackend()
    st.session_state["_persistence_backend"] = backend
    st.session_state["_persistence_is_durable"] = True

    # 1. A fresh (never-touched-by-Arc-1) project: document exactly what
    #    "empty" means - not-yet-started, defaulting harmlessly to
    #    ForgeLang's own real keywords, never a silently-invented set.
    fresh_contract = forge.ensure_project()["language_contract"]
    st.session_state["_t_fresh_contract_status"] = fresh_contract["status"]
    fresh_rules = build._current_rules()
    st.session_state["_t_fresh_falls_back_to_int_print"] = (
        {r.name for r in fresh_rules if r.category == "KEYWORD"} == {"KEYWORD_INT", "KEYWORD_PRINT"}
    )

    # 2. Simulate a completed Arc 1 with DIFFERENT keywords than the
    #    ForgeLang default, exactly as CC-1.x would leave it frozen.
    forge.update_language_contract(keywords=["let", "loop"], status="frozen-for-lexical-analysis")

    # 3. Arc 2's own rule-derivation function (used by every Mission 2.7
    #    stage and the Sandbox Lexer Bench) must reflect this immediately.
    rules = build._current_rules()
    keyword_rule_names = {r.name for r in rules if r.category == "KEYWORD"}
    st.session_state["_t_rules_reflect_new_contract"] = keyword_rule_names == {"KEYWORD_LET", "KEYWORD_LOOP"}
    st.session_state["_t_old_defaults_gone"] = "KEYWORD_INT" not in keyword_rule_names and "KEYWORD_PRINT" not in keyword_rule_names

    # 4. And real lexer BEHAVIOR must follow: 'let' now lexes as the new
    #    keyword (not as IDENTIFIER, not as the old 'int'/'print' keywords).
    compiled = lx.compile_rules(rules)
    result = lx.tokenize("let x", compiled)
    st.session_state["_t_behavior_follows_contract"] = (
        len(result.tokens) == 2
        and result.tokens[0].category == "KEYWORD" and result.tokens[0].lexeme == "let"
        and result.tokens[1].category == "IDENTIFIER" and result.tokens[1].lexeme == "x"
    )
    # 'int' must now be an ordinary identifier, not a keyword - proving
    # there is no second, independently-hard-coded rule list underneath.
    result_int = lx.tokenize("int", compiled)
    st.session_state["_t_no_shadow_hardcoded_spec"] = (
        len(result_int.tokens) == 1 and result_int.tokens[0].category == "IDENTIFIER"
    )


def _run() -> None:
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_function(_appest_arc0_arc1_then_arc2, default_timeout=30)
    at.run()
    _check("Arc0+Arc1+Arc2 flow: AppTest ran without exception", not at.exception, str(at.exception))
    if not at.exception:
        s = at.session_state
        _check("Arc 0 pipeline preserved through Arc 1 and Arc 2 activity", s["_t_arc0_preserved"])
        _check("Arc 1 language contract preserved through Arc 2 activity", s["_t_arc1_contract_preserved"])
        _check("Arc 1 frozen status preserved through Arc 2 activity", s["_t_arc1_frozen_preserved"])
        _check("Arc 2 token rules saved with the correct count", s["_t_arc2_rules_saved"])
        _check("Arc 2 token rule names match the real rule set", s["_t_arc2_rule_names_correct"])
        _check("Arc 2 arbitration policy saved", s["_t_arc2_policy_saved"])
        _check("Arc 2 lexer test suite saved with 2 entries", s["_t_arc2_tests_saved"])
        _check("Arc 2 status saved as 'Arc 2 complete'", s["_t_arc2_status_saved"])
        _check("all four incidents present (001-003 preserved, 004 added)", s["_t_all_four_incidents"])
        _check("reloaded (fresh-session) Arc 0 pipeline matches what was saved", s["_t_reloaded_arc0_pipeline"])
        _check("reloaded Arc 1 contract matches what was saved", s["_t_reloaded_arc1_contract"])
        _check("reloaded Arc 2 token rules match what was saved", s["_t_reloaded_arc2_rules"])
        _check("reloaded Arc 2 test suite matches what was saved", s["_t_reloaded_arc2_tests"])
        _check("reloaded incident log includes all four incidents", s["_t_reloaded_all_incidents"])
        _check("derived lexer model correctly rebuilds from persisted canonical rules and tokenizes 'print2' as IDENTIFIER",
               s["_t_rebuilt_model_works"])

    at2 = AppTest.from_function(_appest_backfill_pre_arc2_artifact, default_timeout=30)
    at2.run()
    _check("pre-Arc-2 backfill: AppTest ran without exception", not at2.exception, str(at2.exception))
    if not at2.exception:
        s2 = at2.session_state
        _check("Arc 1 data is completely untouched by the Arc 2 backfill", s2["_t_arc1_data_untouched"])
        _check("lexical_spec is backfilled with correct defaults", s2["_t_lexical_spec_backfilled"])
        _check("Arc 2 mutators work correctly on a backfilled entry", s2["_t_arc2_mutation_works_after_backfill"])
        _check("Arc 1 data remains intact after an Arc 2 mutation", s2["_t_arc1_intact_after_arc2_mutation"])

    at3 = AppTest.from_function(_appest_sandbox_does_not_corrupt_mission_state, default_timeout=30)
    at3.run()
    _check("Sandbox isolation: AppTest ran without exception", not at3.exception, str(at3.exception))
    if not at3.exception:
        _check("opening a Sandbox tool does not corrupt the mission-driven token_rules list",
               at3.session_state["_t_sandbox_did_not_corrupt_token_rules"])

    at4 = AppTest.from_function(_appest_arc1_contract_drives_arc2_lexer, default_timeout=30)
    at4.run()
    _check("Arc1-contract-drives-Arc2-lexer: AppTest ran without exception", not at4.exception, str(at4.exception))
    if not at4.exception:
        s4 = at4.session_state
        _check("a never-touched-by-Arc-1 contract has status 'not started' ('empty' means this, not fixture rigging)",
               s4["_t_fresh_contract_status"] == "not started", s4["_t_fresh_contract_status"])
        _check("with no Arc 1 keywords yet, Arc 2 falls back to ForgeLang's own real int/print keywords (documented, not invented)",
               s4["_t_fresh_falls_back_to_int_print"])
        _check("after Arc 1 freezes different keywords, Arc 2's rule set immediately reflects them",
               s4["_t_rules_reflect_new_contract"])
        _check("the old int/print keyword rules are gone once the contract changes (no leftover shadow spec)",
               s4["_t_old_defaults_gone"])
        _check("real lexer behavior follows the contract: 'let x' tokenizes as KEYWORD('let'), IDENTIFIER('x')",
               s4["_t_behavior_follows_contract"])
        _check("'int' is no longer a keyword once the contract says otherwise - proves no independent hard-coded spec underneath",
               s4["_t_no_shadow_hardcoded_spec"])

    print(f"\n{_total - len(_failures)}/{_total} checks passed.")
    if _failures:
        print(f"\n{len(_failures)} FAILURES:")
        for f in _failures:
            print("  ", f)
        sys.exit(1)


_run()
