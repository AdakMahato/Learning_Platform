"""Arc 8 persistence tests for cc_forge_state.py's `attribute_flow_contract`: defaults, backward-compatible
hydration of pre-Arc-8 artifacts, round trip through a fresh session, idempotent setters, canonical Incident
Log integration (keyed allocation continuing the single sequence), compactness (no graph / trace / queue
persisted), Sandbox isolation and course isolation.

Run via:
    python -m components.compiler_construction.cc_arc8_persistence_tests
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


def _app_roundtrip() -> None:
    import json
    import streamlit as st
    from core.course_context import set_active_course
    from core.course_loader import load_course
    from components.compiler_construction import cc_forge_state as forge
    from components.compiler_construction import cc_arc8_profile as prof
    from components.compiler_construction import cc_arc8_fixtures as F
    from components.compiler_construction import cc_arc8_rule_model as rm

    from core.course_context import set_active_course as _sac
    from core.course_loader import load_course as _lc
    from core import persistence as _p
    course = _lc("compiler_construction")
    _sac(course)
    backend = _p.InMemoryStorageBackend()
    st.session_state["_persistence_backend"] = backend
    st.session_state["_persistence_is_durable"] = True
    _p.run_persistence_lifecycle(course)
    af = forge.ensure_project()["attribute_flow_contract"]
    st.session_state["_t_default_status"] = af["status"]
    st.session_state["_t_default_keys"] = sorted(af)
    st.session_state["_t_default_ready"] = forge.is_information_flow_ready()

    # earlier-arc work that must survive untouched
    forge.set_conceptual_map(["lexical", "syntax"])
    forge.set_semantic_language_version("FL-1", "FL-0")
    forge.set_semantic_contract_status("semantic_ready")
    forge.record_incident("033", "Arc 6 dossier", "a", "b", "c", "d")
    forge.record_incident_keyed("cc7_old", "Arc 7 incident", "a", "b", "c", "d", details={"category": "SHADOWING"})

    flow = prof.analyze_flow(F.CAPSTONE)
    fp = rm.FORGELANG_RULES.fingerprint("1.0")
    forge.set_attribute_flow_language("FL-1")
    forge.set_attribute_catalog([["env_in", "inherited"], ["type", "synthesized"]])
    forge.add_verified_rule_set(fp, len(rm.FORGELANG_RULES.rules), "L-attributed, not S-attributed")
    forge.add_verified_rule_set(fp, len(rm.FORGELANG_RULES.rules), "L-attributed, not S-attributed")      # idempotent
    forge.set_attribute_flow_labels(supported_profile="L-attributed", evaluation_strategy="topological order (Kahn)")
    forge.add_verified_blueprint("bp1", F.CAPSTONE, prof.compact_summary(flow))
    forge.add_verified_blueprint("bp1", F.CAPSTONE, {"different": True})                                # idempotent by id
    forge.set_last_verified_program({"case_id": "capstone", "rules_fingerprint": fp, "crosscheck": "agrees"})
    forge.set_last_flow_summary({"instances": len(flow.graph.instances), "edges": len(flow.graph.edges), "cycles": 0, "complete": True})
    i1 = forge.record_incident_keyed("cc8_a", "First Arc 8 incident", "a", "b", "c", "d", details={"category": "MISSING_DEPENDENCY"})
    i1b = forge.record_incident_keyed("cc8_a", "DIFFERENT", "x", "x", "x", "x")
    i2 = forge.record_incident_keyed("cc8_b", "Second Arc 8 incident", "a", "b", "c", "d", details={"category": "ATTRIBUTE_DEPENDENCY_CYCLE"})
    forge.set_attribute_flow_status("information_flow_ready")

    st.session_state["_t_before"] = json.dumps(forge.ensure_project()["attribute_flow_contract"], sort_keys=True)
    st.session_state["_t_sem_before"] = json.dumps(forge.ensure_project()["semantic_contract"], sort_keys=True)
    st.session_state["_t_ids"] = [i1, i1b, i2]
    st.session_state["_t_log_before"] = json.dumps(forge.ensure_log(), sort_keys=True)
    st.session_state["_t_ready"] = forge.is_information_flow_ready()
    st.session_state["_t_compact"] = json.dumps(forge.ensure_project()["attribute_flow_contract"])
    st.session_state["_t_rule_sets"] = len(forge.ensure_project()["attribute_flow_contract"]["rule_sets"])
    st.session_state["_t_blueprints"] = len(forge.ensure_project()["attribute_flow_contract"]["verified_blueprints"])

    saved = {k: v for k, v in st.session_state.items() if k.startswith("_t_")}
    for key in list(st.session_state.keys()):
        del st.session_state[key]
    st.session_state.update(saved)
    st.session_state["_persistence_backend"] = backend
    st.session_state["_persistence_is_durable"] = True
    set_active_course(load_course("compiler_construction"))

    proj = forge.ensure_project()
    st.session_state["_t_after"] = json.dumps(proj["attribute_flow_contract"], sort_keys=True)
    st.session_state["_t_sem_after"] = json.dumps(proj["semantic_contract"], sort_keys=True)
    st.session_state["_t_log_after"] = json.dumps(forge.ensure_log(), sort_keys=True)
    st.session_state["_t_ready_after"] = forge.is_information_flow_ready()
    st.session_state["_t_id3"] = forge.record_incident_keyed("cc8_c", "Third", "a", "b", "c", "d")
    st.session_state["_t_id_a_after"] = forge.incident_id_for_key("cc8_a")
    # a re-run from the persisted source reproduces the summary (nothing heavy was stored)
    bp = proj["attribute_flow_contract"]["verified_blueprints"][0]
    again = prof.compact_summary(prof.analyze_flow(bp["source"]))
    st.session_state["_t_rederived"] = again == bp["summary"]


def _app_backfill() -> None:
    import streamlit as st
    from components.compiler_construction import cc_forge_state as forge
    from core import persistence as p

    from core.course_context import set_active_course as _sac
    from core.course_loader import load_course as _lc
    from core import persistence as _p
    course = _lc("compiler_construction")
    _sac(course)
    backend = _p.InMemoryStorageBackend()
    st.session_state["_persistence_backend"] = backend
    st.session_state["_persistence_is_durable"] = True
    _p.run_persistence_lifecycle(course)
    full = forge._default_project()
    full.pop("attribute_flow_contract")
    full["arc_status"] = "Arc 7 complete"
    full["semantic_contract"]["status"] = "semantic_ready"
    full["semantic_contract"]["language_version"] = "FL-1"
    p.save_course_artifact(backend, course.id, "forge_project", full)
    for key in list(st.session_state.keys()):
        if key.startswith("cc_") or key.startswith("_cc_"):
            del st.session_state[key]
    proj = forge.ensure_project()
    af = proj["attribute_flow_contract"]
    st.session_state["_t_bf_status"] = af["status"]
    st.session_state["_t_bf_keys"] = sorted(af)
    st.session_state["_t_bf_arc"] = proj["arc_status"]
    st.session_state["_t_bf_sem"] = (proj["semantic_contract"]["status"], proj["semantic_contract"]["language_version"])
    proj["attribute_flow_contract"] = {"language_version": "FL-1"}
    af2 = forge.ensure_project()["attribute_flow_contract"]
    st.session_state["_t_partial_keys"] = sorted(af2)
    st.session_state["_t_partial_kept"] = af2["language_version"]
    forge.record_incident("incident_001", "Legacy", "a", "b", "c", "d")
    forge.record_incident("026", "Old", "a", "b", "c", "d")
    st.session_state["_t_first_id"] = forge.record_incident_keyed("k1", "T", "a", "b", "c", "d")


def _app_isolation() -> None:
    import json
    import streamlit as st
    from core.course_context import set_active_course
    from core.course_loader import load_course
    from core import persistence as p
    from components.compiler_construction import cc_forge_state as forge
    from components.compiler_construction import cc_arc8_profile as prof
    from components.visualization_registry import render_visualization

    from core.course_context import set_active_course as _sac
    from core.course_loader import load_course as _lc
    from core import persistence as _p
    course = _lc("compiler_construction")
    _sac(course)
    backend = _p.InMemoryStorageBackend()
    st.session_state["_persistence_backend"] = backend
    st.session_state["_persistence_is_durable"] = True
    _p.run_persistence_lifecycle(course)
    cc = course
    forge.set_attribute_flow_status("information_flow_ready")
    forge.record_incident_keyed("iso8", "T", "a", "b", "c", "d")
    snapshot = json.dumps([forge.ensure_project(), forge.ensure_log()], sort_keys=True)
    for mode in ("attribute_grammar_workshop", "environment_flow_lab", "dependency_graph_studio", "attribute_evaluation_lab"):
        render_visualization("cc_arc8_sandbox", {"mode": mode, "instance_id": f"sandbox_{mode}"})
    for junk in ("", "int x = ;", "{{{{", "print(missing + 3);", "bool b = 3; if (b) { int b = true; }", "x" * 2000):
        prof.analyze_flow(junk)        # malformed / oversized learner input must never touch persistent state
    st.session_state["_t_sandbox_untouched"] = json.dumps([forge.ensure_project(), forge.ensure_log()], sort_keys=True) == snapshot

    toc = load_course("theory_of_computation")
    set_active_course(toc)
    p.run_persistence_lifecycle(toc)
    for key in ("cc_forge_project", "cc_incident_log", "_cc_forge_project_hydrated", "_cc_incident_log_hydrated", "_cc_forge_project_snapshot", "_cc_incident_log_snapshot"):
        st.session_state.pop(key, None)
    st.session_state["_t_toc_default"] = forge.ensure_project()["attribute_flow_contract"]["status"]
    st.session_state["_t_toc_log_empty"] = forge.ensure_log()["incidents"] == []
    set_active_course(cc)
    p.run_persistence_lifecycle(cc)
    for key in ("cc_forge_project", "cc_incident_log", "_cc_forge_project_hydrated", "_cc_incident_log_hydrated", "_cc_forge_project_snapshot", "_cc_incident_log_snapshot"):
        st.session_state.pop(key, None)
    st.session_state["_t_cc_restored"] = forge.ensure_project()["attribute_flow_contract"]["status"]
    st.session_state["_t_cc_log_restored"] = [i["id"] for i in forge.ensure_log()["incidents"]]


def _run() -> None:
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_function(_app_roundtrip, default_timeout=90)
    at.run()
    _check("round-trip app ran without exception", not at.exception, str(at.exception))
    if not at.exception:
        s = at.session_state
        _check("default: attribute_flow_contract exists with status 'not started' and is not ready", s["_t_default_status"] == "not started" and not s["_t_default_ready"])
        _check("default: the contract has exactly the ten documented keys",
               s["_t_default_keys"] == sorted(["version", "language_version", "attribute_catalog", "rule_sets", "supported_profile", "evaluation_strategy", "verified_blueprints",
                                               "last_verified_program", "last_flow_summary", "status"]))
        _check("setters are idempotent: one rule set and one blueprint despite repeated adds", s["_t_rule_sets"] == 1 and s["_t_blueprints"] == 1)
        _check("keyed incident ids: stable, distinct, idempotent, and within the canonical numeric sequence (>= 034)",
               s["_t_ids"][0] == s["_t_ids"][1] and s["_t_ids"][0] != s["_t_ids"][2] and all(i.isdigit() and int(i) >= 34 for i in s["_t_ids"]), str(s["_t_ids"]))
        _check("status is information_flow_ready after filing", s["_t_ready"] is True)
        _check("the stored contract is COMPACT: no trace, no graph, no queue, no selection", not __import__("re").search(r'N\d+\.\w+|"trace"|"queue"|"selection"', s["_t_compact"]) and len(s["_t_compact"]) < 6000, str(len(s["_t_compact"])))
        _check("fresh-session round trip: the attribute_flow_contract is restored exactly", s["_t_before"] == s["_t_after"])
        _check("fresh-session round trip: the Arc 7 semantic_contract is untouched", s["_t_sem_before"] == s["_t_sem_after"])
        _check("fresh-session round trip: the canonical Incident Log is restored exactly", s["_t_log_before"] == s["_t_log_after"])
        _check("fresh-session round trip: readiness survives", s["_t_ready_after"] is True)
        _check("after restore, a new Arc 8 incident continues the SAME sequence and old keys resolve", s["_t_id3"] not in s["_t_ids"] and int(s["_t_id3"]) == max(int(i) for i in s["_t_ids"]) + 1 and s["_t_id_a_after"] == s["_t_ids"][0])
        _check("the verified blueprint's compact summary is reproduced by re-running the engine on the stored source", s["_t_rederived"] is True)

    at = AppTest.from_function(_app_backfill, default_timeout=60)
    at.run()
    _check("pre-Arc-8 backfill app ran without exception", not at.exception, str(at.exception))
    if not at.exception:
        s = at.session_state
        _check("backfill: a pre-Arc-8 artifact gains the contract with default status", s["_t_bf_status"] == "not started" and len(s["_t_bf_keys"]) == 10)
        _check("backfill: Arc 7 data is untouched", s["_t_bf_arc"] == "Arc 7 complete" and s["_t_bf_sem"] == ("semantic_ready", "FL-1"))
        _check("backfill: a PARTIAL contract keeps its values and gains the missing keys", s["_t_partial_kept"] == "FL-1" and len(s["_t_partial_keys"]) == 10)
        _check("backfill: an old-style-id log still allocates keyed ids >= 034", s["_t_first_id"].isdigit() and int(s["_t_first_id"]) >= 34, str(s["_t_first_id"]))

    at = AppTest.from_function(_app_isolation, default_timeout=120)
    at.run()
    _check("isolation app ran without exception", not at.exception, str(at.exception))
    if not at.exception:
        s = at.session_state
        _check("all four Arc 8 Sandbox tools and malformed/oversized input never touch persistent state", s["_t_sandbox_untouched"] is True)
        _check("course isolation: another course sees the default contract and an empty Incident Log", s["_t_toc_default"] == "not started" and s["_t_toc_log_empty"] is True)
        _check("course switching A -> B -> A restores the Compiler Construction project and log", s["_t_cc_restored"] == "information_flow_ready" and s["_t_cc_log_restored"])

    print(f"\n{_total - len(_failures)}/{_total} checks passed.")
    if _failures:
        print(f"\n{len(_failures)} FAILURES:")
        for f in _failures:
            print("  ", f)
        sys.exit(1)


if __name__ == "__main__":
    _run()
