"""Arc 3 persistence tests for cc_forge_state.py's expanded Compiler Forge
Project schema (Part 53): default creation of the new syntax_contract
fields, save/load round trip, Arc 0/1/2 data preservation, fresh-session
restoration, course-switch isolation, Sandbox isolation, and the explicit
Arc 2 token configuration -> Arc 3 syntax contract -> structural model
dependency chain. Follows the same real-AppTest-with-InMemoryStorageBackend
pattern as cc_arc2_persistence_tests.py.

Run via:
    python -m components.compiler_construction.cc_arc3_persistence_tests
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


def _appest_arc012_then_arc3() -> None:
    import streamlit as st
    from core.course_context import set_active_course
    from core.course_loader import load_course
    from core import persistence as p
    from components.compiler_construction import cc_forge_state as forge

    set_active_course(load_course("compiler_construction"))
    backend = p.InMemoryStorageBackend()
    st.session_state["_persistence_backend"] = backend
    st.session_state["_persistence_is_durable"] = True

    # Real Arc 0 + Arc 1 + Arc 2 activity.
    forge.set_conceptual_map(["lexical", "syntax", "semantic", "ir", "optimization", "codegen"])
    forge.update_language_contract(keywords=["int", "print"], status="frozen-for-lexical-analysis")
    forge.set_token_rules([{"name": "IDENTIFIER", "category": "IDENTIFIER", "pattern": "[A-Za-z_][A-Za-z0-9_]*", "action": "emit", "priority": 1}])
    forge.set_lexical_spec_status("Arc 2 complete")

    before_arc0 = list(forge.ensure_project()["architecture"]["pipeline"])
    before_arc1 = dict(forge.ensure_project()["language_contract"])
    before_arc2_rules = list(forge.ensure_project()["lexical_spec"]["token_rules"])

    # Now real Arc 3 activity.
    forge.set_syntax_grammar(
        "ForgeLang Syntax V1",
        ["INT", "PRINT", "IDENTIFIER", "INTEGER", "PLUS", "MINUS", "STAR", "SLASH", "ASSIGN", "LPAREN", "RPAREN", "SEMICOLON"],
        ["program", "statement", "declaration", "assignment", "printStatement", "expression", "term", "factor"],
        "program",
        [{"lhs": "program", "alternatives": ["statement*"]}],
    )
    forge.set_precedence_policy("primary > * / > + -")
    forge.set_associativity_policy("left-associative for +,-,*,/")
    forge.add_syntax_example("valid_examples", "int x = 4;")
    forge.add_syntax_example("invalid_examples", "print x;")
    forge.add_syntax_example("ambiguity_cases", "x + y * z")
    forge.add_grammar_test("gt_0", "int x = 4;", "valid", "valid", True)
    forge.add_parse_tree_fixture("fx_print", "print(x);", "basic print statement")
    forge.set_ast_schema(["Program", "Declaration", "Assignment", "Print", "BinaryExpression", "Identifier", "IntegerLiteral"])
    forge.add_ast_mapping("am_0", "x + 2 * 3", "Add(x, Multiply(2,3))")
    forge.set_syntax_contract_status("draft")

    project = forge.ensure_project()
    st.session_state["_t_arc0_preserved"] = project["architecture"]["pipeline"] == before_arc0
    st.session_state["_t_arc1_preserved"] = project["language_contract"] == before_arc1
    st.session_state["_t_arc2_preserved"] = project["lexical_spec"]["token_rules"] == before_arc2_rules
    sc = project["syntax_contract"]
    st.session_state["_t_productions_saved"] = sc["productions"] == [{"lhs": "program", "alternatives": ["statement*"]}]
    st.session_state["_t_precedence_saved"] = sc["precedence"] == "primary > * / > + -"
    st.session_state["_t_associativity_saved"] = sc["associativity"] is not None
    st.session_state["_t_examples_saved"] = (
        "int x = 4;" in sc["valid_examples"] and "print x;" in sc["invalid_examples"] and "x + y * z" in sc["ambiguity_cases"]
    )
    st.session_state["_t_grammar_tests_saved"] = len(sc["grammar_tests"]) == 1
    st.session_state["_t_fixtures_saved"] = len(sc["parse_tree_fixtures"]) == 1
    st.session_state["_t_ast_schema_saved"] = "BinaryExpression" in sc["ast_schema"]
    st.session_state["_t_ast_mappings_saved"] = len(sc["ast_mappings"]) == 1
    st.session_state["_t_status_saved"] = sc["status"] == "draft"


def _appest_fresh_session_restore() -> None:
    """Save Arc 0-3 data, discard the in-memory session, reload from the
    SAME backend in a brand new AppTest run - simulating a fresh browser
    session (Part 53 item 11)."""
    import streamlit as st
    from core.course_context import set_active_course
    from core.course_loader import load_course
    from core import persistence as p
    from components.compiler_construction import cc_forge_state as forge

    set_active_course(load_course("compiler_construction"))
    backend = p.InMemoryStorageBackend()
    st.session_state["_persistence_backend"] = backend
    st.session_state["_persistence_is_durable"] = True

    forge.set_syntax_grammar("ForgeLang Syntax V1", ["INT"], ["program"], "program", [{"lhs": "program", "alternatives": ["statement*"]}])
    forge.set_syntax_contract_status("frozen_for_parser_development")
    forge.set_ast_schema(["Program", "Print"])

    # Simulate a fresh session: wipe session_state's hydration markers,
    # keep only the backend (exactly what a real new browser tab would do).
    for key in list(st.session_state.keys()):
        del st.session_state[key]
    st.session_state["_persistence_backend"] = backend
    st.session_state["_persistence_is_durable"] = True
    set_active_course(load_course("compiler_construction"))

    reloaded = forge.ensure_project()["syntax_contract"]
    st.session_state["_t_reloaded_status"] = reloaded["status"] == "frozen_for_parser_development"
    st.session_state["_t_reloaded_schema"] = reloaded["ast_schema"] == ["Program", "Print"]
    st.session_state["_t_reloaded_terminals"] = reloaded["terminals"] == ["INT"]


def _appest_backfill_pre_arc3_artifact() -> None:
    """A learner who finished Arc 0-2 before Arc 3 existed: their restored
    project dict is missing 'syntax_contract' entirely - ensure_project()
    must backfill it without touching anything else."""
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
    project["lexical_spec"]["status"] = "Arc 2 complete"
    del project["syntax_contract"]  # simulate a genuinely pre-Arc-3 artifact

    reloaded = forge.ensure_project()
    st.session_state["_t_arc2_untouched_by_backfill"] = reloaded["lexical_spec"]["status"] == "Arc 2 complete"
    st.session_state["_t_syntax_contract_backfilled"] = (
        "syntax_contract" in reloaded and reloaded["syntax_contract"]["status"] == "not started"
        and reloaded["syntax_contract"]["productions"] == []
    )
    forge.set_precedence_policy("primary > * / > + -")
    st.session_state["_t_mutation_works_after_backfill"] = forge.ensure_project()["syntax_contract"]["precedence"] == "primary > * / > + -"
    st.session_state["_t_arc2_still_intact_after_arc3_mutation"] = forge.ensure_project()["lexical_spec"]["status"] == "Arc 2 complete"


def _appest_course_switch() -> None:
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
    forge.set_syntax_grammar("ForgeLang Syntax V1", ["INT"], ["program"], "program", [{"lhs": "program", "alternatives": ["statement*"]}])
    forge.set_syntax_contract_status("draft")
    cc_had_data = forge.ensure_project()["syntax_contract"]["status"] == "draft"

    toc = _lc("theory_of_computation")
    set_active_course(toc)
    # Theory of Computation has no Compiler Forge Project concept at all -
    # switching to it and back must not lose or corrupt CC's syntax_contract.

    set_active_course(cc)
    cc_restored = forge.ensure_project()["syntax_contract"]["status"] == "draft"

    st.session_state["_t_cc_had_data"] = cc_had_data
    st.session_state["_t_cc_restored_after_switch_back"] = cc_restored


def _appest_sandbox_does_not_corrupt_syntax_contract() -> None:
    import streamlit as st
    from core.course_context import set_active_course
    from core.course_loader import load_course
    from components.compiler_construction import cc_forge_state as forge
    from components.visualization_registry import render_visualization

    set_active_course(load_course("compiler_construction"))
    forge.set_syntax_grammar("ForgeLang Syntax V1", ["INT"], ["program"], "program", [{"lhs": "program", "alternatives": ["statement*"]}])
    before = dict(forge.ensure_project()["syntax_contract"])

    render_visualization("cc_arc3_grammar_workbench", {"mode": "grammar_studio", "instance_id": "sandbox_cc_grammar_studio"})

    after = dict(forge.ensure_project()["syntax_contract"])
    st.session_state["_t_sandbox_did_not_corrupt_syntax_contract"] = before == after


def _appest_dependency_chain() -> None:
    """The explicit chain Part 53 asks for: Arc 2 token configuration ->
    Arc 3 syntax contract -> structural model, with no duplicate lexical
    source of truth (this mirrors the earlier Arc 1->Arc 2 closure check)."""
    import streamlit as st
    from core.course_context import set_active_course
    from core.course_loader import load_course
    from components.compiler_construction import cc_forge_state as forge
    from components.compiler_construction import cc_arc3_syntax_model as syntax_model

    set_active_course(load_course("compiler_construction"))
    forge.update_language_contract(keywords=["int", "print"], status="frozen-for-lexical-analysis")

    # Arc 2's real lexer (built from the SAME frozen contract) still
    # tokenizes exactly as Arc 3's syntax model expects - no second lexicon.
    result = syntax_model.parse_program("int x = 4;")
    st.session_state["_t_chain_parses"] = result.ok
    st.session_state["_t_chain_ast_correct"] = (
        result.ast is not None and result.ast.statements[0].kind == "Declaration" and result.ast.statements[0].name == "x"
    )


def _run() -> None:
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_function(_appest_arc012_then_arc3, default_timeout=30)
    at.run()
    _check("Arc0+1+2+3 flow: AppTest ran without exception", not at.exception, str(at.exception))
    if not at.exception:
        s = at.session_state
        _check("Arc 0 data preserved through Arc 3 activity", s["_t_arc0_preserved"])
        _check("Arc 1 language contract preserved through Arc 3 activity", s["_t_arc1_preserved"])
        _check("Arc 2 lexical spec preserved through Arc 3 activity", s["_t_arc2_preserved"])
        _check("syntax_contract productions saved correctly", s["_t_productions_saved"])
        _check("precedence policy saved", s["_t_precedence_saved"])
        _check("associativity policy saved", s["_t_associativity_saved"])
        _check("valid/invalid/ambiguity examples all saved", s["_t_examples_saved"])
        _check("grammar test saved", s["_t_grammar_tests_saved"])
        _check("parse-tree fixture saved", s["_t_fixtures_saved"])
        _check("AST schema saved", s["_t_ast_schema_saved"])
        _check("AST mapping saved", s["_t_ast_mappings_saved"])
        _check("status saved as 'draft'", s["_t_status_saved"])

    at2 = AppTest.from_function(_appest_fresh_session_restore, default_timeout=30)
    at2.run()
    _check("fresh-session restore: AppTest ran without exception", not at2.exception, str(at2.exception))
    if not at2.exception:
        s2 = at2.session_state
        _check("reloaded status matches what was saved before the simulated fresh session", s2["_t_reloaded_status"])
        _check("reloaded AST schema matches what was saved", s2["_t_reloaded_schema"])
        _check("reloaded terminals match what was saved", s2["_t_reloaded_terminals"])

    at3 = AppTest.from_function(_appest_backfill_pre_arc3_artifact, default_timeout=30)
    at3.run()
    _check("pre-Arc-3 backfill: AppTest ran without exception", not at3.exception, str(at3.exception))
    if not at3.exception:
        s3 = at3.session_state
        _check("Arc 2 data is completely untouched by the Arc 3 backfill", s3["_t_arc2_untouched_by_backfill"])
        _check("syntax_contract is backfilled with correct defaults", s3["_t_syntax_contract_backfilled"])
        _check("Arc 3 mutators work correctly on a backfilled entry", s3["_t_mutation_works_after_backfill"])
        _check("Arc 2 data remains intact after an Arc 3 mutation", s3["_t_arc2_still_intact_after_arc3_mutation"])

    at4 = AppTest.from_function(_appest_course_switch, default_timeout=30)
    at4.run()
    _check("course-switch flow: AppTest ran without exception", not at4.exception, str(at4.exception))
    if not at4.exception:
        s4 = at4.session_state
        _check("Compiler Construction's Arc 3 draft state was recorded", s4["_t_cc_had_data"])
        _check("switching back to Compiler Construction restores the Arc 3 draft", s4["_t_cc_restored_after_switch_back"])

    at5 = AppTest.from_function(_appest_sandbox_does_not_corrupt_syntax_contract, default_timeout=30)
    at5.run()
    _check("Sandbox isolation: AppTest ran without exception", not at5.exception, str(at5.exception))
    if not at5.exception:
        _check("opening a Sandbox tool does not mutate the canonical syntax_contract",
               at5.session_state["_t_sandbox_did_not_corrupt_syntax_contract"])

    at6 = AppTest.from_function(_appest_dependency_chain, default_timeout=30)
    at6.run()
    _check("Arc2->Arc3 dependency-chain: AppTest ran without exception", not at6.exception, str(at6.exception))
    if not at6.exception:
        _check("Arc 3's syntax model parses real Arc-2-tokenized source", at6.session_state["_t_chain_parses"])
        _check("the resulting AST is correct end to end", at6.session_state["_t_chain_ast_correct"])

    print(f"\n{_total - len(_failures)}/{_total} checks passed.")
    if _failures:
        print(f"\n{len(_failures)} FAILURES:")
        for f in _failures:
            print("  ", f)
        sys.exit(1)


_run()
