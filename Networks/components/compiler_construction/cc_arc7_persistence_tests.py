"""Arc 7 persistence tests for cc_forge_state.py's `semantic_contract`:
defaults, backward-compatible hydration of pre-Arc-7 artifacts, round trip
through a fresh session, stale-review detection, canonical Incident Log
integration (keyed allocation, no second narrative store), compactness
(no traces/selection persisted), course isolation, and Sandbox isolation.

Run via:
    python -m components.compiler_construction.cc_arc7_persistence_tests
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


def _appest_defaults_and_roundtrip() -> None:
    import json
    import streamlit as st
    from core.course_context import set_active_course
    from core.course_loader import load_course
    from core import persistence as p
    from components.compiler_construction import cc_forge_state as forge
    from components.compiler_construction import cc_arc7_semantic_model as sm
    from components.compiler_construction import cc_arc7_fixtures as F

    course = load_course("compiler_construction")
    set_active_course(course)
    backend = p.InMemoryStorageBackend()
    st.session_state["_persistence_backend"] = backend
    st.session_state["_persistence_is_durable"] = True
    p.run_persistence_lifecycle(course)

    fresh = forge.ensure_project()["semantic_contract"]
    st.session_state["_t_default_status"] = fresh["status"]
    st.session_state["_t_default_keys"] = sorted(fresh)
    st.session_state["_t_default_examples"] = list(fresh["verified_examples"])

    # earlier-arc work first (Arc 0-6 data that must survive)
    forge.set_conceptual_map(["lexical", "syntax"])
    forge.set_parser_mode("table-driven LL(1)")
    forge.set_recovery_mode("panic-mode with FOLLOW-derived synchronization")
    forge.add_verified_incident("cc6_x", "print(2;", "PANIC", "ANALYSIS_COMPLETED_WITH_ERRORS", False, log_incident_id="033")
    forge.record_incident("026", "Earlier arc incident", "a", "b", "c", "d")
    forge.record_incident("033", "Arc 6 dossier", "a", "b", "c", "d")
    before_arc0 = list(forge.ensure_project()["architecture"]["pipeline"])

    sp = sm.analyze_program(F.source_of("capstone_review"))
    summary = sm.summarize(sp)
    forge.set_semantic_language_version("FL-1", "FL-0")
    forge.set_semantic_rules(type_rules="14 binary + 1 unary rules", scope_rules="lexical", name_visibility_rules="source order", diagnostic_rules="primary/dependent")
    forge.add_semantic_verified_example("capstone_review", sp.source, sp.semantic_status, len(sp.diagnostics))
    forge.add_semantic_verified_example("capstone_review", sp.source, sp.semantic_status, len(sp.diagnostics))  # idempotent
    forge.set_last_semantic_audit(summary)
    review = {"case_id": "capstone_review", "source_fingerprint": "abc123", "rules_fingerprint": sm.rules_fingerprint(), **{k: summary[k] for k in ("scope_count", "symbol_count", "diagnostic_count")},
              "semantic_status": sp.semantic_status, "learner_verified": True}
    forge.record_semantic_review(review)
    forge.set_semantic_contract_status("semantic_ready")
    id1 = forge.record_incident_keyed("cc7_a", "First Arc 7 incident", "a", "b", "c", "d", details={"category": "SEMANTIC_CASCADE"})
    id1_again = forge.record_incident_keyed("cc7_a", "DIFFERENT TITLE", "x", "x", "x", "x")
    id2 = forge.record_incident_keyed("cc7_b", "Second Arc 7 incident", "a", "b", "c", "d")

    st.session_state["_t_before"] = json.dumps(forge.ensure_project()["semantic_contract"], sort_keys=True)
    st.session_state["_t_ids"] = [id1, id1_again, id2]
    st.session_state["_t_log_before"] = json.dumps(forge.ensure_log(), sort_keys=True)
    st.session_state["_t_arc0_before"] = before_arc0
    st.session_state["_t_is_ready"] = forge.is_semantic_ready()
    st.session_state["_t_current_same"] = forge.semantic_review_is_current("abc123", sm.rules_fingerprint())
    st.session_state["_t_stale_source"] = forge.semantic_review_is_current("zzz", sm.rules_fingerprint())
    st.session_state["_t_stale_rules"] = forge.semantic_review_is_current("abc123", "FL-1/rules-9.9/1")
    st.session_state["_t_artifact_keys"] = sorted(k for k in backend._data)
    st.session_state["_t_compact"] = json.dumps(forge.ensure_project()["semantic_contract"])

    # wipe the whole session, keep only the backend: a brand-new browser session
    saved = {k: v for k, v in st.session_state.items() if k.startswith("_t_")}
    for key in list(st.session_state.keys()):
        del st.session_state[key]
    st.session_state.update(saved)
    st.session_state["_persistence_backend"] = backend
    st.session_state["_persistence_is_durable"] = True
    set_active_course(load_course("compiler_construction"))

    proj = forge.ensure_project()
    st.session_state["_t_after"] = json.dumps(proj["semantic_contract"], sort_keys=True)
    st.session_state["_t_log_after"] = json.dumps(forge.ensure_log(), sort_keys=True)
    st.session_state["_t_arc0_after"] = list(proj["architecture"]["pipeline"])
    st.session_state["_t_arc5_after"] = proj["parser_spec"]["parser_mode"]
    st.session_state["_t_arc6_after"] = proj["diagnostic_spec"]["recovery_mode"]
    st.session_state["_t_ledger_after"] = [(r["id"], r.get("log_incident_id")) for r in proj["diagnostic_spec"]["verified_incidents"]]
    st.session_state["_t_ready_after"] = forge.is_semantic_ready()
    st.session_state["_t_id3"] = forge.record_incident_keyed("cc7_c", "Third", "a", "b", "c", "d")
    st.session_state["_t_id_a_after"] = forge.incident_id_for_key("cc7_a")


def _appest_backfill_pre_arc7() -> None:
    import json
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
    # a project exactly as Arc 6 left it: everything except semantic_contract
    full = forge._default_project()
    full.pop("semantic_contract")
    full["arc_status"] = "Arc 6 complete"
    full["diagnostic_spec"]["recovery_mode"] = "panic-mode with FOLLOW-derived synchronization"
    full["diagnostic_spec"]["verified_incidents"] = [{"id": "cc6_old", "source": "print(2;", "strategy": "PANIC", "final_status": "X", "native_accepted": False}]
    p.save_course_artifact(backend, course.id, "forge_project", full)
    # and a PARTIAL semantic_contract (an interrupted future/older shape)
    for key in list(st.session_state.keys()):
        if key.startswith("cc_") or key.startswith("_cc_"):
            del st.session_state[key]
    proj = forge.ensure_project()
    sc = proj["semantic_contract"]
    st.session_state["_t_bf_status"] = sc["status"]
    st.session_state["_t_bf_keys"] = sorted(sc)
    st.session_state["_t_bf_arc"] = proj["arc_status"]
    st.session_state["_t_bf_arc6"] = proj["diagnostic_spec"]["recovery_mode"]
    st.session_state["_t_bf_ledger"] = [r["id"] for r in proj["diagnostic_spec"]["verified_incidents"]]
    # partial shape
    proj["semantic_contract"] = {"language_version": "FL-1"}
    proj2 = forge.ensure_project()
    st.session_state["_t_partial_keys"] = sorted(proj2["semantic_contract"])
    st.session_state["_t_partial_kept"] = proj2["semantic_contract"]["language_version"]
    # a log with only old-style ids still allocates >= 034
    forge.record_incident("incident_001", "Legacy", "a", "b", "c", "d")
    forge.record_incident("026", "Old", "a", "b", "c", "d")
    st.session_state["_t_first_arc7_id"] = forge.record_incident_keyed("k1", "T", "a", "b", "c", "d")
    st.session_state["_t_no_details_old_loads"] = all("details" not in i for i in forge.ensure_log()["incidents"] if i["id"] in ("incident_001", "026"))


def _appest_isolation_and_sandbox() -> None:
    import json
    import streamlit as st
    from core.course_context import set_active_course
    from core.course_loader import load_course
    from core import persistence as p
    from components.compiler_construction import cc_forge_state as forge
    from components.compiler_construction import cc_arc7_semantic_model as sm
    from components.visualization_registry import render_visualization

    cc = load_course("compiler_construction")
    set_active_course(cc)
    backend = p.InMemoryStorageBackend()
    st.session_state["_persistence_backend"] = backend
    st.session_state["_persistence_is_durable"] = True
    p.run_persistence_lifecycle(cc)
    forge.set_semantic_language_version("FL-1", "FL-0")
    forge.set_semantic_contract_status("semantic_ready")
    forge.record_incident_keyed("iso1", "T", "a", "b", "c", "d")
    snapshot = json.dumps([forge.ensure_project(), forge.ensure_log()], sort_keys=True)

    for mode in ("symbol_table_workshop", "scope_explorer", "type_rule_lab", "semantic_analyzer_lab"):
        render_visualization("cc_arc7_sandbox", {"mode": mode, "instance_id": f"sandbox_{mode}"})
    for junk in ("", "int x = ;", "{{{{", "print(missing + 3);", "bool b = 3; if (b) { int b = true; }"):
        sm.analyze_program(junk)   # malformed learner input must never touch persistent state
    st.session_state["_t_sandbox_untouched"] = json.dumps([forge.ensure_project(), forge.ensure_log()], sort_keys=True) == snapshot

    toc = load_course("theory_of_computation")
    set_active_course(toc)
    p.run_persistence_lifecycle(toc)
    for key in ("cc_forge_project", "cc_incident_log", "_cc_forge_project_hydrated", "_cc_incident_log_hydrated", "_cc_forge_project_snapshot", "_cc_incident_log_snapshot"):
        st.session_state.pop(key, None)
    other = forge.ensure_project()
    st.session_state["_t_toc_default"] = other["semantic_contract"]["status"]
    st.session_state["_t_toc_log_empty"] = forge.ensure_log()["incidents"] == []
    set_active_course(cc)
    p.run_persistence_lifecycle(cc)
    for key in ("cc_forge_project", "cc_incident_log", "_cc_forge_project_hydrated", "_cc_incident_log_hydrated", "_cc_forge_project_snapshot", "_cc_incident_log_snapshot"):
        st.session_state.pop(key, None)
    st.session_state["_t_cc_restored"] = forge.ensure_project()["semantic_contract"]["status"]
    st.session_state["_t_cc_log_restored"] = [i["id"] for i in forge.ensure_log()["incidents"]]


def _run() -> None:
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_function(_appest_defaults_and_roundtrip, default_timeout=60)
    at.run()
    _check("round-trip AppTest ran without exception", not at.exception, str(at.exception))
    if not at.exception:
        s = at.session_state
        _check("P1: a fresh Forge Project has a semantic_contract with 'not started' status and no verified examples",
               s["_t_default_status"] == "not started" and list(s["_t_default_examples"]) == [])
        _check("P2: the semantic_contract has exactly the documented fields",
               list(s["_t_default_keys"]) == sorted(["semantic_version", "language_version", "extends", "type_rules", "scope_rules", "name_visibility_rules",
                                                     "diagnostic_rules", "status", "verified_examples", "last_semantic_audit", "last_review"]))
        _check("P3: the semantic contract round-trips through a brand-new session unchanged", s["_t_before"] == s["_t_after"])
        _check("P4: the verified example is stored once (idempotent by id)", s["_t_after"].count('"id": "capstone_review"') == 1)
        _check("P5: Arc 0-6 data survives beside the Arc 7 additions",
               list(s["_t_arc0_after"]) == list(s["_t_arc0_before"]) and s["_t_arc5_after"] == "table-driven LL(1)"
               and s["_t_arc6_after"] == "panic-mode with FOLLOW-derived synchronization" and ("cc6_x", "033") in [tuple(x) for x in s["_t_ledger_after"]])
        _check("P6: semantic_ready survives rehydration", s["_t_is_ready"] and s["_t_ready_after"])
        _check("P7: a stored review is current only for the same source AND rule fingerprints (stale otherwise)",
               s["_t_current_same"] and not s["_t_stale_source"] and not s["_t_stale_rules"])
        _check("P8: keyed incident ids continue the numeric sequence after 033 and are idempotent by key",
               list(s["_t_ids"]) == ["034", "034", "035"], str(list(s["_t_ids"])))
        _check("P9: the canonical Incident Log is identical after rehydration and keeps earlier-arc incidents",
               s["_t_log_before"] == s["_t_log_after"] and '"id": "026"' in s["_t_log_after"] and '"id": "033"' in s["_t_log_after"])
        _check("P10: the next key allocates 036 in the fresh session and old keys still resolve", s["_t_id3"] == "036" and s["_t_id_a_after"] == "034")
        _check("P11: exactly two artifacts are persisted for the course (forge_project + incident_log) - no Semantic-only or Arc-7-only store",
               len([k for k in s["_t_artifact_keys"] if k.startswith("artifact_v1_")]) == 2
               and any(k.endswith("forge_project") for k in s["_t_artifact_keys"]) and any(k.endswith("incident_log") for k in s["_t_artifact_keys"]),
               str(list(s["_t_artifact_keys"])))
        compact = s["_t_compact"]
        _check("P12: nothing transient or bulky is persisted (no trace events, node ids, selections, widget or task state)",
               not any(w in compact for w in ('"trace"', '"node_index"', "selected", "committed", '"versions"', "LOOKUP_", "ENTER_SCOPE")) and len(compact) < 2500, str(len(compact)))

    at = AppTest.from_function(_appest_backfill_pre_arc7, default_timeout=60)
    at.run()
    _check("backfill AppTest ran without exception", not at.exception, str(at.exception))
    if not at.exception:
        s = at.session_state
        _check("P13: a pre-Arc-7 artifact (no semantic_contract) hydrates cleanly with defaults",
               s["_t_bf_status"] == "not started" and "last_review" in list(s["_t_bf_keys"]))
        _check("P14: every pre-Arc-7 field is preserved through that backfill",
               s["_t_bf_arc"] == "Arc 6 complete" and s["_t_bf_arc6"] == "panic-mode with FOLLOW-derived synchronization" and list(s["_t_bf_ledger"]) == ["cc6_old"])
        _check("P15: a PARTIAL semantic_contract is completed field by field without losing what exists",
               s["_t_partial_kept"] == "FL-1" and "verified_examples" in list(s["_t_partial_keys"]) and "status" in list(s["_t_partial_keys"]))
        _check("P16: a log holding only legacy/earlier ids allocates the first Arc 7 id as 034 (never colliding with 001-033)", s["_t_first_arc7_id"] == "034")
        _check("P17: old incident records without `details` still load", s["_t_no_details_old_loads"])

    at = AppTest.from_function(_appest_isolation_and_sandbox, default_timeout=90)
    at.run()
    _check("isolation AppTest ran without exception", not at.exception, str(at.exception))
    if not at.exception:
        s = at.session_state
        _check("P18: opening every Arc 7 Sandbox tool and analyzing malformed input never mutates persisted state", s["_t_sandbox_untouched"])
        _check("P19: theory_of_computation sees a default (empty) forge and no Arc 7 incident history", s["_t_toc_default"] == "not started" and s["_t_toc_log_empty"])
        _check("P20: switching back restores compiler_construction's semantic contract and log",
               s["_t_cc_restored"] == "semantic_ready" and list(s["_t_cc_log_restored"]) == ["034"])

    print(f"\n{_total - len(_failures)}/{_total} checks passed.")
    if _failures:
        print(f"\n{len(_failures)} FAILURES:")
        for f in _failures:
            print("  ", f)
        sys.exit(1)


_run()
