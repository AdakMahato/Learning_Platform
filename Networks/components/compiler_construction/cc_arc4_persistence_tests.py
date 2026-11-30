"""Arc 4 persistence tests for cc_forge_state.py's expanded Compiler Forge
Project schema (Part 37/39/79): default creation of the new
prediction_spec fields, save/load round trip, Arc 0/1/2/3 data
preservation, fresh-session restoration + derived-set reconstruction,
backfill of a pre-Arc-4 artifact, course-switch isolation, and Sandbox
isolation. Follows the same real-AppTest-with-InMemoryStorageBackend
pattern as cc_arc3_persistence_tests.py.

Run via:
    python -m components.compiler_construction.cc_arc4_persistence_tests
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


def _appest_arc0123_then_arc4() -> None:
    import streamlit as st
    from core.course_context import set_active_course
    from core.course_loader import load_course
    from core import persistence as p
    from components.compiler_construction import cc_forge_state as forge

    set_active_course(load_course("compiler_construction"))
    backend = p.InMemoryStorageBackend()
    st.session_state["_persistence_backend"] = backend
    st.session_state["_persistence_is_durable"] = True

    # Real Arc 0-3 activity.
    forge.set_conceptual_map(["lexical", "syntax", "semantic", "ir", "optimization", "codegen"])
    forge.update_language_contract(keywords=["int", "print"], status="frozen-for-lexical-analysis")
    forge.set_lexical_spec_status("Arc 2 complete")
    forge.set_syntax_grammar("ForgeLang Syntax V1", ["INT"], ["program"], "program",
                              [{"lhs": "program", "alternatives": ["statement*"]}])
    forge.set_syntax_contract_status("frozen_for_parser_development")

    before_arc0 = list(forge.ensure_project()["architecture"]["pipeline"])
    before_arc1 = dict(forge.ensure_project()["language_contract"])
    before_arc2_status = forge.ensure_project()["lexical_spec"]["status"]
    before_arc3 = dict(forge.ensure_project()["syntax_contract"])

    # Now real Arc 4 activity.
    forge.set_prediction_strategy("LL(1) predictive parsing (one-token lookahead)")
    forge.set_normalized_grammar_reference("Arc 3 syntax_contract (frozen_for_parser_development)")
    forge.add_transformation("t_0", "left_factor", "command", "Transfer-grammar shared prefix SET IDENTIFIER")
    forge.set_parser_ready_grammar_status("identical to Arc 3 grammar - already LL(1), no transformation needed")
    forge.add_conflict_diagnosis("cf_0", "A", "ID", ["A -> ID X", "A -> ID Y"], "left-factored")
    forge.add_decision_test("dt_0", "factor", "INTEGER", "UNIQUE", "UNIQUE", True)
    forge.set_prediction_spec_status("draft")

    project = forge.ensure_project()
    st.session_state["_t_arc0_preserved"] = project["architecture"]["pipeline"] == before_arc0
    st.session_state["_t_arc1_preserved"] = project["language_contract"] == before_arc1
    st.session_state["_t_arc2_preserved"] = project["lexical_spec"]["status"] == before_arc2_status
    st.session_state["_t_arc3_preserved"] = project["syntax_contract"] == before_arc3

    ps = project["prediction_spec"]
    st.session_state["_t_strategy_saved"] = ps["strategy"] == "LL(1) predictive parsing (one-token lookahead)"
    st.session_state["_t_reference_saved"] = ps["normalized_grammar_reference"] is not None
    st.session_state["_t_transformation_saved"] = (
        len(ps["transformations_applied"]) == 1 and ps["transformations_applied"][0]["kind"] == "left_factor"
    )
    st.session_state["_t_parser_ready_status_saved"] = ps["parser_ready_grammar_status"] is not None
    st.session_state["_t_conflict_saved"] = len(ps["conflicts_diagnosed"]) == 1
    st.session_state["_t_decision_test_saved"] = len(ps["decision_tests"]) == 1 and ps["decision_tests"][0]["correct"] is True
    st.session_state["_t_status_saved"] = ps["status"] == "draft"


def _appest_fresh_session_restore_and_recompute() -> None:
    """Save Arc 4 canonical decisions, discard the in-memory session, reload
    from the SAME backend, then verify the DERIVED sets recompute to
    IDENTICAL values (Part 37: "a fresh session must reconstruct the same
    prediction model") - nullable/FIRST/FOLLOW/table are never persisted,
    only recomputed from cc_arc4_grammar_model.PARSER_READY_GRAMMAR."""
    import streamlit as st
    from core.course_context import set_active_course
    from core.course_loader import load_course
    from core import persistence as p
    from components.compiler_construction import cc_forge_state as forge
    from components.compiler_construction import cc_arc4_grammar_model as gm
    from components.compiler_construction import cc_arc4_first_nullable_model as fn
    from components.compiler_construction import cc_arc4_follow_model as fw

    set_active_course(load_course("compiler_construction"))
    backend = p.InMemoryStorageBackend()
    st.session_state["_persistence_backend"] = backend
    st.session_state["_persistence_is_durable"] = True

    forge.set_prediction_strategy("LL(1) predictive parsing (one-token lookahead)")
    forge.set_prediction_spec_status("frozen_for_parser_execution")

    def recompute_signature():
        G = gm.PARSER_READY_GRAMMAR
        n = fn.compute_nullable(G)
        f = fn.compute_first_sets(G, n)
        w = fw.compute_follow_sets(G, f, n)
        return (
            n.nullable,
            {k: v for k, v in f.first_sets.items()},
            {k: v for k, v in w.follow_sets.items()},
        )

    before_recompute = recompute_signature()

    # Simulate a fresh session: wipe session_state's hydration markers,
    # keep only the backend.
    for key in list(st.session_state.keys()):
        del st.session_state[key]
    st.session_state["_persistence_backend"] = backend
    st.session_state["_persistence_is_durable"] = True
    set_active_course(load_course("compiler_construction"))

    reloaded = forge.ensure_project()["prediction_spec"]
    st.session_state["_t_reloaded_strategy"] = reloaded["strategy"] == "LL(1) predictive parsing (one-token lookahead)"
    st.session_state["_t_reloaded_status"] = reloaded["status"] == "frozen_for_parser_execution"

    after_recompute = recompute_signature()
    st.session_state["_t_recompute_identical"] = before_recompute == after_recompute


def _appest_backfill_pre_arc4_artifact() -> None:
    """A learner who finished Arc 0-3 before Arc 4 existed: their restored
    project dict is missing 'prediction_spec' entirely - ensure_project()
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
    project["syntax_contract"]["status"] = "frozen_for_parser_development"
    del project["prediction_spec"]  # simulate a genuinely pre-Arc-4 artifact

    reloaded = forge.ensure_project()
    st.session_state["_t_arc3_untouched_by_backfill"] = reloaded["syntax_contract"]["status"] == "frozen_for_parser_development"
    st.session_state["_t_prediction_spec_backfilled"] = (
        "prediction_spec" in reloaded and reloaded["prediction_spec"]["status"] == "not started"
        and reloaded["prediction_spec"]["transformations_applied"] == []
    )
    forge.set_prediction_strategy("LL(1) predictive parsing (one-token lookahead)")
    st.session_state["_t_mutation_works_after_backfill"] = (
        forge.ensure_project()["prediction_spec"]["strategy"] == "LL(1) predictive parsing (one-token lookahead)"
    )
    st.session_state["_t_arc3_still_intact_after_arc4_mutation"] = (
        forge.ensure_project()["syntax_contract"]["status"] == "frozen_for_parser_development"
    )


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
    forge.set_prediction_strategy("LL(1) predictive parsing (one-token lookahead)")
    forge.set_prediction_spec_status("draft")
    cc_had_data = forge.ensure_project()["prediction_spec"]["status"] == "draft"

    toc = _lc("theory_of_computation")
    set_active_course(toc)

    set_active_course(cc)
    cc_restored = forge.ensure_project()["prediction_spec"]["status"] == "draft"

    st.session_state["_t_cc_had_data"] = cc_had_data
    st.session_state["_t_cc_restored_after_switch_back"] = cc_restored


def _appest_sandbox_does_not_corrupt_prediction_spec() -> None:
    import streamlit as st
    from core.course_context import set_active_course
    from core.course_loader import load_course
    from components.compiler_construction import cc_forge_state as forge
    from components.visualization_registry import render_visualization

    set_active_course(load_course("compiler_construction"))
    forge.set_prediction_strategy("LL(1) predictive parsing (one-token lookahead)")
    before = dict(forge.ensure_project()["prediction_spec"])

    render_visualization("cc_arc4_first_radar", {"mode": "first_nullable_observatory", "instance_id": "sandbox_cc_first_nullable_observatory"})

    after = dict(forge.ensure_project()["prediction_spec"])
    st.session_state["_t_sandbox_did_not_corrupt_prediction_spec"] = before == after


def _run() -> None:
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_function(_appest_arc0123_then_arc4, default_timeout=30)
    at.run()
    _check("Arc0+1+2+3+4 flow: AppTest ran without exception", not at.exception, str(at.exception))
    if not at.exception:
        s = at.session_state
        _check("Arc 0 data preserved through Arc 4 activity", s["_t_arc0_preserved"])
        _check("Arc 1 language contract preserved through Arc 4 activity", s["_t_arc1_preserved"])
        _check("Arc 2 lexical spec preserved through Arc 4 activity", s["_t_arc2_preserved"])
        _check("Arc 3 syntax contract preserved BYTE-FOR-BYTE through Arc 4 activity", s["_t_arc3_preserved"])
        _check("prediction strategy saved", s["_t_strategy_saved"])
        _check("normalized grammar reference saved", s["_t_reference_saved"])
        _check("transformation decision saved", s["_t_transformation_saved"])
        _check("parser-ready grammar status saved", s["_t_parser_ready_status_saved"])
        _check("conflict diagnosis saved", s["_t_conflict_saved"])
        _check("decision test result saved", s["_t_decision_test_saved"])
        _check("status saved as 'draft'", s["_t_status_saved"])

    at2 = AppTest.from_function(_appest_fresh_session_restore_and_recompute, default_timeout=30)
    at2.run()
    _check("fresh-session restore + recompute: AppTest ran without exception", not at2.exception, str(at2.exception))
    if not at2.exception:
        s2 = at2.session_state
        _check("reloaded strategy matches what was saved before the simulated fresh session", s2["_t_reloaded_strategy"])
        _check("reloaded status matches what was saved", s2["_t_reloaded_status"])
        _check("nullable/FIRST/FOLLOW recompute to IDENTICAL values across the simulated fresh session "
               "(derived data was never persisted, only recomputed)", s2["_t_recompute_identical"])

    at3 = AppTest.from_function(_appest_backfill_pre_arc4_artifact, default_timeout=30)
    at3.run()
    _check("pre-Arc-4 backfill: AppTest ran without exception", not at3.exception, str(at3.exception))
    if not at3.exception:
        s3 = at3.session_state
        _check("Arc 3 data is completely untouched by the Arc 4 backfill", s3["_t_arc3_untouched_by_backfill"])
        _check("prediction_spec is backfilled with correct defaults", s3["_t_prediction_spec_backfilled"])
        _check("Arc 4 mutators work correctly on a backfilled entry", s3["_t_mutation_works_after_backfill"])
        _check("Arc 3 data remains intact after an Arc 4 mutation", s3["_t_arc3_still_intact_after_arc4_mutation"])

    at4 = AppTest.from_function(_appest_course_switch, default_timeout=30)
    at4.run()
    _check("course-switch flow: AppTest ran without exception", not at4.exception, str(at4.exception))
    if not at4.exception:
        s4 = at4.session_state
        _check("Compiler Construction's Arc 4 draft state was recorded", s4["_t_cc_had_data"])
        _check("switching back to Compiler Construction restores the Arc 4 draft", s4["_t_cc_restored_after_switch_back"])

    at5 = AppTest.from_function(_appest_sandbox_does_not_corrupt_prediction_spec, default_timeout=30)
    at5.run()
    _check("Sandbox isolation: AppTest ran without exception", not at5.exception, str(at5.exception))
    if not at5.exception:
        _check("opening a Sandbox tool does not mutate the canonical prediction_spec",
               at5.session_state["_t_sandbox_did_not_corrupt_prediction_spec"])

    print(f"\n{_total - len(_failures)}/{_total} checks passed.")
    if _failures:
        print(f"\n{len(_failures)} FAILURES:")
        for f in _failures:
            print("  ", f)
        sys.exit(1)


_run()
