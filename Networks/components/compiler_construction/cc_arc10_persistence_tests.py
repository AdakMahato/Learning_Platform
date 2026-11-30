"""Arc 10 persistence tests for cc_forge_state.py's `runtime_storage_contract`: defaults, backward-compatible hydration of pre-Arc-10 artifacts, round trip through a
fresh session, idempotent setters, canonical Incident Log integration (keyed allocation continuing the single sequence), compactness (no trace / drafts persisted),
Sandbox isolation and course isolation.

Run via:
    python -m components.compiler_construction.cc_arc10_persistence_tests
"""

from __future__ import annotations

import io
import sys

if sys.stdout.encoding is None or sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

_total = 0
_failures: list[str] = []
RC_KEYS = sorted(["version", "runtime_model_version", "storage_regions", "canonical_frame_policy", "symbol_location_policy", "temporary_location_policy", "scope_lifetime_policy",
                  "shadowing_policy", "frame_model", "verified_storage_maps", "principles", "capstone_dossier", "status"])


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
    from core import persistence as _p
    from components.compiler_construction import cc_forge_state as forge
    from components.compiler_construction import cc_arc10_profile as prof
    from components.compiler_construction import cc_arc10_fixtures as F

    course = load_course("compiler_construction")
    set_active_course(course)
    backend = _p.InMemoryStorageBackend()
    st.session_state["_persistence_backend"] = backend
    st.session_state["_persistence_is_durable"] = True
    _p.run_persistence_lifecycle(course)
    rc = forge.ensure_project()["runtime_storage_contract"]
    st.session_state["_t_default_status"] = rc["status"]
    st.session_state["_t_default_keys"] = sorted(rc)
    st.session_state["_t_default_ready"] = forge.is_runtime_storage_ready()

    forge.set_conceptual_map(["lexical", "syntax"])
    forge.set_semantic_contract_status("semantic_ready")
    forge.set_attribute_flow_status("information_flow_ready")
    forge.set_ir_status("ir_ready")
    forge.record_incident("033", "Arc 6 dossier", "a", "b", "c", "d")
    forge.record_incident_keyed("cc7_old", "Arc 7 incident", "a", "b", "c", "d", details={"category": "SHADOWING"})
    forge.record_incident_keyed("cc9_old", "Arc 9 incident", "a", "b", "c", "d", details={"category": "CFG_ERROR"})

    rt = prof.build_runtime(F.source_of("rt_capstone"))
    forge.set_runtime_model("ForgeRuntime V1 (program frame F0)", ["STACK"])
    forge.set_runtime_policies(canonical_frame_policy="one frame F0", symbol_location_policy="declaration order", temporary_location_policy="tN -> tempN", scope_lifetime_policy="scope entry/exit",
                               shadowing_policy="distinct objects", bogus_policy="ignored")
    forge.set_frame_model({"frames": 1, "slots": 7})
    forge.add_runtime_principle("P1", "first")
    forge.add_runtime_principle("P1", "second (ignored)")
    forge.add_runtime_principle("P2", "other")
    forge.add_verified_storage_map("m1", rt.input.source, prof.compact_summary(rt))
    forge.add_verified_storage_map("m1", rt.input.source, {"different": True})
    forge.set_runtime_capstone_dossier({"case_id": "rt_capstone", "repair_verified": True, "fingerprint": rt.fingerprint})
    i1 = forge.record_incident_keyed("cc10_a", "First Arc 10 incident", "a", "b", "c", "d", details={"category": "SLOT_COLLISION"})
    i1b = forge.record_incident_keyed("cc10_a", "DIFFERENT", "x", "x", "x", "x")
    i2 = forge.record_incident_keyed("cc10_b", "Second Arc 10 incident", "a", "b", "c", "d", details={"category": "LIFETIME_ERROR"})
    forge.set_runtime_status("runtime_storage_ready")
    forge.set_arc_status("Arc 10 complete")

    proj = forge.ensure_project()
    st.session_state["_t_before"] = json.dumps(proj["runtime_storage_contract"], sort_keys=True)
    st.session_state["_t_sem_before"] = json.dumps(proj["semantic_contract"], sort_keys=True)
    st.session_state["_t_af_before"] = json.dumps(proj["attribute_flow_contract"], sort_keys=True)
    st.session_state["_t_ir_before"] = json.dumps(proj["ir_contract"], sort_keys=True)
    st.session_state["_t_ids"] = [i1, i1b, i2]
    st.session_state["_t_log_before"] = json.dumps(forge.ensure_log(), sort_keys=True)
    st.session_state["_t_ready"] = forge.is_runtime_storage_ready()
    st.session_state["_t_compact"] = json.dumps(proj["runtime_storage_contract"])
    st.session_state["_t_principles"] = len(proj["runtime_storage_contract"]["principles"])
    st.session_state["_t_maps"] = len(proj["runtime_storage_contract"]["verified_storage_maps"])
    st.session_state["_t_bogus"] = "bogus_policy" in proj["runtime_storage_contract"]

    saved = {k: v for k, v in st.session_state.items() if k.startswith("_t_")}
    for key in list(st.session_state.keys()):
        del st.session_state[key]
    st.session_state.update(saved)
    st.session_state["_persistence_backend"] = backend
    st.session_state["_persistence_is_durable"] = True
    set_active_course(load_course("compiler_construction"))

    proj = forge.ensure_project()
    st.session_state["_t_after"] = json.dumps(proj["runtime_storage_contract"], sort_keys=True)
    st.session_state["_t_sem_after"] = json.dumps(proj["semantic_contract"], sort_keys=True)
    st.session_state["_t_af_after"] = json.dumps(proj["attribute_flow_contract"], sort_keys=True)
    st.session_state["_t_ir_after"] = json.dumps(proj["ir_contract"], sort_keys=True)
    st.session_state["_t_log_after"] = json.dumps(forge.ensure_log(), sort_keys=True)
    st.session_state["_t_ready_after"] = forge.is_runtime_storage_ready()
    st.session_state["_t_arc_after"] = proj["arc_status"]
    st.session_state["_t_id3"] = forge.record_incident_keyed("cc10_c", "Third", "a", "b", "c", "d")
    st.session_state["_t_id_a_after"] = forge.incident_id_for_key("cc10_a")
    ex = proj["runtime_storage_contract"]["verified_storage_maps"][0]
    again = prof.compact_summary(prof.build_runtime(ex["source"]))
    st.session_state["_t_rederived"] = again == ex["summary"]


def _app_backfill() -> None:
    import streamlit as st
    from core.course_context import set_active_course as _sac
    from core.course_loader import load_course as _lc
    from core import persistence as p
    from components.compiler_construction import cc_forge_state as forge

    course = _lc("compiler_construction")
    _sac(course)
    backend = p.InMemoryStorageBackend()
    st.session_state["_persistence_backend"] = backend
    st.session_state["_persistence_is_durable"] = True
    p.run_persistence_lifecycle(course)
    full = forge._default_project()
    full.pop("runtime_storage_contract")
    full["arc_status"] = "Arc 9 complete"
    full["ir_contract"]["status"] = "ir_ready"
    full["semantic_contract"]["status"] = "semantic_ready"
    p.save_course_artifact(backend, course.id, "forge_project", full)
    for key in list(st.session_state.keys()):
        if key.startswith("cc_") or key.startswith("_cc_"):
            del st.session_state[key]
    proj = forge.ensure_project()
    rc = proj["runtime_storage_contract"]
    st.session_state["_t_bf_status"] = rc["status"]
    st.session_state["_t_bf_keys"] = sorted(rc)
    st.session_state["_t_bf_arc"] = proj["arc_status"]
    st.session_state["_t_bf_ir"] = proj["ir_contract"]["status"]
    st.session_state["_t_bf_ready"] = forge.is_runtime_storage_ready()
    proj["runtime_storage_contract"] = {"runtime_model_version": "RM-1"}
    rc2 = forge.ensure_project()["runtime_storage_contract"]
    st.session_state["_t_partial_keys"] = sorted(rc2)
    st.session_state["_t_partial_kept"] = rc2["runtime_model_version"]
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
    from components.compiler_construction import cc_arc10_profile as prof
    from components.visualization_registry import render_visualization

    course = load_course("compiler_construction")
    set_active_course(course)
    backend = p.InMemoryStorageBackend()
    st.session_state["_persistence_backend"] = backend
    st.session_state["_persistence_is_durable"] = True
    p.run_persistence_lifecycle(course)
    cc = course
    forge.set_runtime_status("runtime_storage_ready")
    forge.record_incident_keyed("iso10", "T", "a", "b", "c", "d")
    snapshot = json.dumps([forge.ensure_project(), forge.ensure_log()], sort_keys=True)
    for mode in ("storage_mapping_bench", "scope_lifetime_lab", "frame_layout_studio", "memory_model_workshop"):
        render_visualization("cc_arc10_sandbox", {"mode": mode, "instance_id": f"sandbox_{mode}"})
    for junk in ("", "int x = ;", "{{{{", "print(missing + 3);", "bool b = 3; if (b) { int b = true; }", "x" * 2000, "print(1 / 0);"):
        prof.build_runtime(junk)
    st.session_state["_t_sandbox_untouched"] = json.dumps([forge.ensure_project(), forge.ensure_log()], sort_keys=True) == snapshot

    toc = load_course("theory_of_computation")
    set_active_course(toc)
    p.run_persistence_lifecycle(toc)
    for key in ("cc_forge_project", "cc_incident_log", "_cc_forge_project_hydrated", "_cc_incident_log_hydrated", "_cc_forge_project_snapshot", "_cc_incident_log_snapshot"):
        st.session_state.pop(key, None)
    st.session_state["_t_toc_default"] = forge.ensure_project()["runtime_storage_contract"]["status"]
    st.session_state["_t_toc_log_empty"] = forge.ensure_log()["incidents"] == []
    set_active_course(cc)
    p.run_persistence_lifecycle(cc)
    for key in ("cc_forge_project", "cc_incident_log", "_cc_forge_project_hydrated", "_cc_incident_log_hydrated", "_cc_forge_project_snapshot", "_cc_incident_log_snapshot"):
        st.session_state.pop(key, None)
    st.session_state["_t_cc_restored"] = forge.ensure_project()["runtime_storage_contract"]["status"]
    st.session_state["_t_cc_log_restored"] = [i["id"] for i in forge.ensure_log()["incidents"]]


def _run() -> None:
    import re
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_function(_app_roundtrip, default_timeout=90)
    at.run()
    _check("round-trip app ran without exception", not at.exception, str(at.exception))
    if not at.exception:
        s = at.session_state
        _check("default: runtime_storage_contract exists with status 'not started' and is not ready", s["_t_default_status"] == "not started" and not s["_t_default_ready"])
        _check("default: the contract has exactly the thirteen documented keys", s["_t_default_keys"] == RC_KEYS, str(s["_t_default_keys"]))
        _check("setters are idempotent: two principles and one verified map despite repeated adds", s["_t_principles"] == 2 and s["_t_maps"] == 1)
        _check("set_runtime_policies ignores unknown keys", s["_t_bogus"] is False)
        _check("keyed incident ids: stable, distinct, idempotent, within the canonical numeric sequence (>= 034)",
               s["_t_ids"][0] == s["_t_ids"][1] and s["_t_ids"][0] != s["_t_ids"][2] and all(i.isdigit() and int(i) >= 34 for i in s["_t_ids"]), str(s["_t_ids"]))
        _check("status is runtime_storage_ready after filing", s["_t_ready"] is True)
        _check("the stored contract is COMPACT: no trace, no events, no drafts, no full map", not re.search(r'"trace"|"events"|"draft|"objects": \[|ENTER_SCOPE', s["_t_compact"]) and len(s["_t_compact"]) < 2500, str(len(s["_t_compact"])))
        _check("fresh-session round trip: the runtime_storage_contract is restored exactly", s["_t_before"] == s["_t_after"])
        _check("fresh-session round trip: Arc 7 semantic / Arc 8 attribute-flow / Arc 9 ir contracts are untouched",
               s["_t_sem_before"] == s["_t_sem_after"] and s["_t_af_before"] == s["_t_af_after"] and s["_t_ir_before"] == s["_t_ir_after"])
        _check("fresh-session round trip: the canonical Incident Log is restored exactly", s["_t_log_before"] == s["_t_log_after"])
        _check("fresh-session round trip: readiness and the arc status survive", s["_t_ready_after"] is True and s["_t_arc_after"] == "Arc 10 complete")
        _check("after restore, a new Arc 10 incident continues the SAME sequence and old keys resolve",
               s["_t_id3"] not in s["_t_ids"] and int(s["_t_id3"]) == max(int(i) for i in s["_t_ids"]) + 1 and s["_t_id_a_after"] == s["_t_ids"][0])
        _check("the verified map's compact summary is reproduced by re-running the engine on the stored source", s["_t_rederived"] is True)

    at = AppTest.from_function(_app_backfill, default_timeout=60)
    at.run()
    _check("pre-Arc-10 backfill app ran without exception", not at.exception, str(at.exception))
    if not at.exception:
        s = at.session_state
        _check("backfill: a pre-Arc-10 artifact gains the contract with default status", s["_t_bf_status"] == "not started" and s["_t_bf_keys"] == RC_KEYS and not s["_t_bf_ready"])
        _check("backfill: Arc 9 data is untouched", s["_t_bf_arc"] == "Arc 9 complete" and s["_t_bf_ir"] == "ir_ready")
        _check("backfill: a PARTIAL contract keeps its values and gains the missing keys", s["_t_partial_kept"] == "RM-1" and s["_t_partial_keys"] == RC_KEYS, str(s["_t_partial_keys"]))
        _check("backfill: an old-style-id log still allocates keyed ids >= 034", s["_t_first_id"].isdigit() and int(s["_t_first_id"]) >= 34, str(s["_t_first_id"]))

    at = AppTest.from_function(_app_isolation, default_timeout=120)
    at.run()
    _check("isolation app ran without exception", not at.exception, str(at.exception))
    if not at.exception:
        s = at.session_state
        _check("all four Arc 10 Sandbox tools and malformed/oversized input never touch persistent state", s["_t_sandbox_untouched"] is True)
        _check("course isolation: another course sees the default contract and an empty Incident Log", s["_t_toc_default"] == "not started" and s["_t_toc_log_empty"] is True)
        _check("course switching A -> B -> A restores the Compiler Construction project and log", s["_t_cc_restored"] == "runtime_storage_ready" and s["_t_cc_log_restored"])

    print(f"\n{_total - len(_failures)}/{_total} checks passed.")
    if _failures:
        print(f"\n{len(_failures)} FAILURES:")
        for f in _failures:
            print("  ", f)
        sys.exit(1)


if __name__ == "__main__":
    _run()
