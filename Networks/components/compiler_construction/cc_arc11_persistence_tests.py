"""Arc 11 persistence tests for cc_forge_state.py's `execution_contract`: defaults, backward-compatible hydration of pre-Arc-11 artifacts, round trip through a fresh session,
idempotent setters, canonical Incident Log integration (keyed allocation continuing the single sequence), compactness (no trace / events / machine states / action logs persisted),
the platform's partial-progress policy (verified artifacts persist; unfinished machine sessions and drafts are session-local), Sandbox isolation, freshness of a persisted verification
and course isolation.

Run via:
    python -m components.compiler_construction.cc_arc11_persistence_tests
"""

from __future__ import annotations

import io
import sys

if sys.stdout.encoding is None or sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

_total = 0
_failures: list[str] = []
EC_KEYS = sorted(["version", "model_version", "execution_semantics_version", "machine_policy", "verified_program_fingerprint", "verified_ir_fingerprint", "storage_map_fingerprint", "last_verified_execution",
                  "last_execution_output", "last_execution_status", "last_execution_trace_summary", "verified_executions", "principles", "capstone_dossier", "status"])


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
    from components.compiler_construction import cc_arc11_fixtures as F
    from components.compiler_construction import cc_arc11_profile as P
    from components.compiler_construction import cc_arc11_program as PR

    course = load_course("compiler_construction")
    set_active_course(course)
    backend = _p.InMemoryStorageBackend()
    st.session_state["_persistence_backend"] = backend
    st.session_state["_persistence_is_durable"] = True
    _p.run_persistence_lifecycle(course)
    ec = forge.ensure_project()["execution_contract"]
    st.session_state["_t_default_status"] = ec["status"]
    st.session_state["_t_default_keys"] = sorted(ec)
    st.session_state["_t_default_ready"] = forge.is_execution_ready()

    forge.set_conceptual_map(["lexical", "syntax"])
    forge.set_semantic_contract_status("semantic_ready")
    forge.set_attribute_flow_status("information_flow_ready")
    forge.set_ir_status("ir_ready")
    forge.set_runtime_status("runtime_storage_ready")
    forge.record_incident("033", "Arc 6 dossier", "a", "b", "c", "d")
    forge.record_incident_keyed("cc9_old", "Arc 9 incident", "a", "b", "c", "d", details={"category": "CFG_ERROR"})
    forge.record_incident_keyed("cc10_old", "Arc 10 incident", "a", "b", "c", "d", details={"category": "SLOT_COLLISION"})

    program = F.program_of("ex_capstone")
    an = P.analyze_program(program)
    forge.set_execution_model("ForgeMachine V1", "ForgeIR V1 execution semantics 1.0", "max_steps 1000")
    forge.add_execution_principle("P1", "first")
    forge.add_execution_principle("P1", "second (ignored)")
    forge.add_execution_principle("P2", "other")
    forge.add_verified_execution("v1", program.source, P.compact_summary(an))
    forge.add_verified_execution("v1", program.source, {"different": True})
    forge.set_last_execution("v1", "HALTED", list(an.run.output), PR.fingerprints(program), {"steps": an.run.final.step_count, "path": an.paths.fingerprint})
    forge.set_execution_capstone_dossier({"case_id": "control_flow", "failure": "OUTPUT_MISMATCH", "status": "verified"})
    i1 = forge.record_incident_keyed("cc11_a", "First Arc 11 incident", "a", "b", "c", "d", details={"category": "OUTPUT_MISMATCH"})
    i1b = forge.record_incident_keyed("cc11_a", "DIFFERENT", "x", "x", "x", "x")
    i2 = forge.record_incident_keyed("cc11_b", "Second Arc 11 incident", "a", "b", "c", "d", details={"category": "CAPSTONE_EXECUTION_REVIEW"})
    forge.set_execution_status("execution_ready")
    forge.set_arc_status("Arc 11 complete")

    # an UNFINISHED machine session and a draft: session-local by platform design
    st.session_state["cc_arc11_state"] = {"CC-11.3_0": {"m": {"actions": [("step",), ("step",)], "breakpoints": [3], "solved": False}}}
    st.session_state["CC-11.3_0_a11_m_bps"] = ["pc 3: WRITE S_1, t0"]
    proj = forge.ensure_project()
    st.session_state["_t_before"] = json.dumps(proj["execution_contract"], sort_keys=True)
    for k in ("semantic_contract", "attribute_flow_contract", "ir_contract", "runtime_storage_contract"):
        st.session_state[f"_t_{k}_before"] = json.dumps(proj[k], sort_keys=True)
    st.session_state["_t_ids"] = [i1, i1b, i2]
    st.session_state["_t_log_before"] = json.dumps(forge.ensure_log(), sort_keys=True)
    st.session_state["_t_ready"] = forge.is_execution_ready()
    st.session_state["_t_compact"] = json.dumps(proj["execution_contract"])
    st.session_state["_t_principles"] = len(proj["execution_contract"]["principles"])
    st.session_state["_t_execs"] = len(proj["execution_contract"]["verified_executions"])
    st.session_state["_t_all_text"] = json.dumps(proj)

    saved = {k: v for k, v in st.session_state.items() if k.startswith("_t_")}
    for key in list(st.session_state.keys()):
        del st.session_state[key]
    st.session_state.update(saved)
    st.session_state["_persistence_backend"] = backend
    st.session_state["_persistence_is_durable"] = True
    set_active_course(load_course("compiler_construction"))
    _p.run_persistence_lifecycle(load_course("compiler_construction"))

    proj = forge.ensure_project()
    st.session_state["_t_after"] = json.dumps(proj["execution_contract"], sort_keys=True)
    for k in ("semantic_contract", "attribute_flow_contract", "ir_contract", "runtime_storage_contract"):
        st.session_state[f"_t_{k}_after"] = json.dumps(proj[k], sort_keys=True)
    st.session_state["_t_log_after"] = json.dumps(forge.ensure_log(), sort_keys=True)
    st.session_state["_t_ready_after"] = forge.is_execution_ready()
    st.session_state["_t_arc_after"] = proj["arc_status"]
    st.session_state["_t_id3"] = forge.record_incident_keyed("cc11_c", "Third", "a", "b", "c", "d")
    st.session_state["_t_id_a_after"] = forge.incident_id_for_key("cc11_a")
    st.session_state["_t_state_root"] = "cc_arc11_state" in st.session_state
    st.session_state["_t_widget"] = "CC-11.3_0_a11_m_bps" in st.session_state
    ex = proj["execution_contract"]["verified_executions"][0]
    an2 = P.analyze(ex["source"])
    st.session_state["_t_rederived"] = P.compact_summary(an2) == ex["summary"]
    # freshness of the persisted verification against the program re-derived from the stored source
    rec = {**PR.fingerprints(an2.program), "policy": 1000, "trace": an2.trace_fingerprint}
    st.session_state["_t_fresh"] = P.freshness(an2, rec)
    stored = proj["execution_contract"]
    st.session_state["_t_fp_match"] = (stored["verified_ir_fingerprint"] == PR.fingerprints(an2.program)["ir"] and stored["storage_map_fingerprint"] == PR.fingerprints(an2.program)["storage"]
                                       and stored["verified_program_fingerprint"] == PR.fingerprints(an2.program)["source"])
    other = P.analyze(F.source_of("alloc"))
    st.session_state["_t_stale"] = P.freshness(other, rec)
    from components.compiler_construction import cc_arc11_ui as U
    st.session_state["_t_panel_current"] = [ln for ln in U.forge_status_lines() if "Last execution" in ln][0]
    proj["execution_contract"]["verified_ir_fingerprint"] = "000000000000"       # the recorded verification no longer matches the program it names
    st.session_state["_t_panel_stale"] = [ln for ln in U.forge_status_lines() if "Last execution" in ln][0]
    proj["execution_contract"]["verified_ir_fingerprint"] = PR.fingerprints(an2.program)["ir"]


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
    full.pop("execution_contract")
    full["arc_status"] = "Arc 10 complete"
    full["runtime_storage_contract"]["status"] = "runtime_storage_ready"
    full["ir_contract"]["status"] = "ir_ready"
    p.save_course_artifact(backend, course.id, "forge_project", full)
    for key in list(st.session_state.keys()):
        if key.startswith("cc_") or key.startswith("_cc_"):
            del st.session_state[key]
    proj = forge.ensure_project()
    ec = proj["execution_contract"]
    st.session_state["_t_bf_status"] = ec["status"]
    st.session_state["_t_bf_keys"] = sorted(ec)
    st.session_state["_t_bf_arc"] = proj["arc_status"]
    st.session_state["_t_bf_rt"] = proj["runtime_storage_contract"]["status"]
    st.session_state["_t_bf_ir"] = proj["ir_contract"]["status"]
    st.session_state["_t_bf_ready"] = forge.is_execution_ready()
    proj["execution_contract"] = {"model_version": "FM-1"}
    ec2 = forge.ensure_project()["execution_contract"]
    st.session_state["_t_partial_keys"] = sorted(ec2)
    st.session_state["_t_partial_kept"] = ec2["model_version"]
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
    from components.compiler_construction import cc_arc11_program as PR
    from components.visualization_registry import render_visualization

    course = load_course("compiler_construction")
    set_active_course(course)
    backend = p.InMemoryStorageBackend()
    st.session_state["_persistence_backend"] = backend
    st.session_state["_persistence_is_durable"] = True
    p.run_persistence_lifecycle(course)
    cc = course
    forge.set_execution_status("execution_ready")
    forge.record_incident_keyed("iso11", "T", "a", "b", "c", "d")
    snapshot = json.dumps([forge.ensure_project(), forge.ensure_log()], sort_keys=True)
    for mode in ("forge_control_room", "step_machine_lab", "branch_path_explorer", "runtime_fault_lab"):
        render_visualization("cc_arc11_sandbox", {"mode": mode, "instance_id": f"sandbox_{mode}"})
    for junk in ("", "int x = ;", "{{{{", "print(missing + 3);", "bool b = 3; if (b) { int b = true; }", "x" * 2000, "print(1 / 0);"):
        PR.prepare(junk)
    st.session_state["_t_sandbox_untouched"] = json.dumps([forge.ensure_project(), forge.ensure_log()], sort_keys=True) == snapshot

    toc = load_course("theory_of_computation")
    set_active_course(toc)
    p.run_persistence_lifecycle(toc)
    for key in ("cc_forge_project", "cc_incident_log", "_cc_forge_project_hydrated", "_cc_incident_log_hydrated", "_cc_forge_project_snapshot", "_cc_incident_log_snapshot"):
        st.session_state.pop(key, None)
    st.session_state["_t_toc_default"] = forge.ensure_project()["execution_contract"]["status"]
    st.session_state["_t_toc_log_empty"] = forge.ensure_log()["incidents"] == []
    set_active_course(cc)
    p.run_persistence_lifecycle(cc)
    for key in ("cc_forge_project", "cc_incident_log", "_cc_forge_project_hydrated", "_cc_incident_log_hydrated", "_cc_forge_project_snapshot", "_cc_incident_log_snapshot"):
        st.session_state.pop(key, None)
    st.session_state["_t_cc_restored"] = forge.ensure_project()["execution_contract"]["status"]
    st.session_state["_t_cc_log_restored"] = [i["id"] for i in forge.ensure_log()["incidents"]]


def _run() -> None:
    import re
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_function(_app_roundtrip, default_timeout=90)
    at.run()
    _check("round-trip app ran without exception", not at.exception, str(at.exception))
    if not at.exception:
        s = at.session_state
        _check("default: execution_contract exists with status 'not started' and is not ready", s["_t_default_status"] == "not started" and not s["_t_default_ready"])
        _check("default: the contract has exactly the fifteen documented keys", s["_t_default_keys"] == EC_KEYS, str(s["_t_default_keys"]))
        _check("setters are idempotent: two principles and one verified execution despite repeated adds", s["_t_principles"] == 2 and s["_t_execs"] == 1)
        _check("keyed incident ids: stable, distinct, idempotent, within the canonical numeric sequence (>= 034)",
               s["_t_ids"][0] == s["_t_ids"][1] and s["_t_ids"][0] != s["_t_ids"][2] and all(i.isdigit() and int(i) >= 34 for i in s["_t_ids"]), str(s["_t_ids"]))
        _check("status is execution_ready after filing", s["_t_ready"] is True)
        _check("the stored contract is COMPACT: no trace, no events, no machine state, no action log, no widget key", not re.search(r'"events"|"actions"|"states"|a11_|"fault": \{|"storage": \[\[|TraceEvent|MachineState', s["_t_compact"]) and len(s["_t_compact"]) < 3000, str(len(s["_t_compact"])))
        _check("unfinished per-stage work (the machine session, breakpoints, widget state) never reaches the Forge artifact", "cc_arc11_state" not in s["_t_all_text"] and "a11_" not in s["_t_all_text"] and "CC-11.3_0" not in s["_t_all_text"])
        _check("fresh-session round trip: the execution_contract is restored exactly", s["_t_before"] == s["_t_after"])
        _check("fresh-session round trip: the Arc 7 / 8 / 9 / 10 contracts are untouched",
               all(s[f"_t_{k}_before"] == s[f"_t_{k}_after"] for k in ("semantic_contract", "attribute_flow_contract", "ir_contract", "runtime_storage_contract")))
        _check("fresh-session round trip: the canonical Incident Log is restored exactly", s["_t_log_before"] == s["_t_log_after"])
        _check("fresh-session round trip: readiness and the arc status survive", s["_t_ready_after"] is True and s["_t_arc_after"] == "Arc 11 complete")
        _check("after restore, a new Arc 11 incident continues the SAME sequence and old keys resolve", s["_t_id3"] not in s["_t_ids"] and int(s["_t_id3"]) == max(int(i) for i in s["_t_ids"]) + 1 and s["_t_id_a_after"] == s["_t_ids"][0])
        _check("a fresh session fabricates NO unfinished machine session or widget draft", s["_t_state_root"] is False and s["_t_widget"] is False)
        _check("the verified execution's compact summary is reproduced by re-running the machine on the stored source", s["_t_rederived"] is True)
        _check("the persisted fingerprints equal the fingerprints re-derived from the stored source, and a matching recording is CURRENT", s["_t_fp_match"] is True and s["_t_fresh"] == "CURRENT")
        _check("a recording made for one program is STALE for another (stale executions never look current)", s["_t_stale"] == "STALE")
        _check("the Forge status panel labels the recorded last execution CURRENT while its fingerprints match, and STALE once they do not (a stale recording never poses as current)",
               "(CURRENT)" in s["_t_panel_current"] and "(STALE)" in s["_t_panel_stale"], f"{s['_t_panel_current']} / {s['_t_panel_stale']}")

    at = AppTest.from_function(_app_backfill, default_timeout=60)
    at.run()
    _check("pre-Arc-11 backfill app ran without exception", not at.exception, str(at.exception))
    if not at.exception:
        s = at.session_state
        _check("backfill: a pre-Arc-11 artifact gains the contract with default status", s["_t_bf_status"] == "not started" and s["_t_bf_keys"] == EC_KEYS and not s["_t_bf_ready"])
        _check("backfill: Arc 9 and Arc 10 data is untouched", s["_t_bf_arc"] == "Arc 10 complete" and s["_t_bf_rt"] == "runtime_storage_ready" and s["_t_bf_ir"] == "ir_ready")
        _check("backfill: a PARTIAL contract keeps its values and gains the missing keys", s["_t_partial_kept"] == "FM-1" and s["_t_partial_keys"] == EC_KEYS, str(s["_t_partial_keys"]))
        _check("backfill: an old-style-id log still allocates keyed ids >= 034", s["_t_first_id"].isdigit() and int(s["_t_first_id"]) >= 34, str(s["_t_first_id"]))

    at = AppTest.from_function(_app_isolation, default_timeout=120)
    at.run()
    _check("isolation app ran without exception", not at.exception, str(at.exception))
    if not at.exception:
        s = at.session_state
        _check("all four Arc 11 Sandbox tools and malformed / oversized input never touch persistent state", s["_t_sandbox_untouched"] is True)
        _check("course isolation: another course sees the default contract and an empty Incident Log", s["_t_toc_default"] == "not started" and s["_t_toc_log_empty"] is True)
        _check("course switching A -> B -> A restores the Compiler Construction project and log", s["_t_cc_restored"] == "execution_ready" and s["_t_cc_log_restored"])

    print(f"\n{_total - len(_failures)}/{_total} checks passed.")
    if _failures:
        print(f"\n{len(_failures)} FAILURES:")
        for f in _failures:
            print("  ", f)
        sys.exit(1)


if __name__ == "__main__":
    _run()
