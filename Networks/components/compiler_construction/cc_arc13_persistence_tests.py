"""Arc 13 persistence tests for cc_forge_state.py's `program_analysis_contract`: defaults, backward-compatible hydration of pre-Arc-13 artifacts, round trip through a fresh session, idempotent setters,
canonical Incident Log integration (keyed allocation continuing the single sequence, never reused when a case is reopened), compactness (no worklist, step history, solver state, hypothetical edit or
widget state persisted), the platform's partial-progress policy (verified artifacts persist; unfinished solver sessions and drafts are session-local), freshness of a persisted verification re-derived from
the stored program, readiness that requires a CURRENT verification, and course isolation.

Run via:
    python -m components.compiler_construction.cc_arc13_persistence_tests
"""

from __future__ import annotations

import io
import sys

if sys.stdout.encoding is None or sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

_total = 0
_failures: list[str] = []
AC_KEYS = sorted(["version", "model_version", "analysis_version", "verified_program_fingerprint", "verified_cfg_fingerprint", "analysis_kinds", "latest_reaching_definitions", "latest_liveness",
                  "convergence_summary", "analysis_fingerprint", "last_verified_analysis", "verified_analyses", "principles", "capstone_dossier", "analysis_ready", "status"])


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
    from components.compiler_construction import cc_arc13_analysis as A
    from components.compiler_construction import cc_arc13_faults as FL
    from components.compiler_construction import cc_arc13_fixtures as F
    from components.compiler_construction import cc_arc13_mission_kit as mk
    from components.compiler_construction import cc_arc13_model as MD
    from components.compiler_construction import cc_arc13_ui as ui
    from components.compiler_construction import cc_forge_state as forge

    course = load_course("compiler_construction")
    set_active_course(course)
    backend = _p.InMemoryStorageBackend()
    st.session_state["_persistence_backend"] = backend
    st.session_state["_persistence_is_durable"] = True
    _p.run_persistence_lifecycle(course)
    ac = forge.ensure_project()["program_analysis_contract"]
    st.session_state["_t_default_status"] = ac["status"]
    st.session_state["_t_default_keys"] = sorted(ac)
    st.session_state["_t_default_ready"] = forge.is_analysis_ready()

    forge.set_conceptual_map(["lexical", "syntax"])
    forge.set_ir_status("ir_ready")
    forge.set_runtime_status("runtime_storage_ready")
    forge.set_execution_status("execution_ready")
    forge.set_optimization_status("optimization_ready")
    forge.record_incident("033", "Arc 6 dossier", "a", "b", "c", "d")
    forge.record_incident_keyed("cc12_old", "Arc 12 incident", "a", "b", "c", "d", details={"category": "OPTIMIZATION_CAPSTONE_REVIEW"})

    prog = F.program_of("ir_countdown")                                       # an IR-level (source-less) program: stored by its instruction text
    src_prog = F.program_of("a13_kill_const")                                 # a ForgeLang program: stored by its source
    rd, lv = A.solve(prog, MD.RD), A.solve(src_prog, MD.LV)
    forge.set_analysis_model(MD.MODEL_VERSION, MD.ANALYSIS_VERSION)
    forge.add_analysis_principle("P1", "first")
    forge.add_analysis_principle("P1", "second (ignored)")
    forge.add_analysis_principle("P2", "other")
    forge.record_analysis_kind(MD.RD)
    forge.record_analysis_kind(MD.RD)
    v_ir = mk.record_verified("v_ir", prog, rd, last=False)
    v_src = mk.record_verified("v_src", src_prog, lv, last=True, decision="approved")
    mk.record_verified("v_src", src_prog, lv, last=False)
    bad = FL.build(prog, MD.RD, FL.EARLY_STOP, nth=1).faulty
    v_bad = mk.record_verified("v_bad", prog, bad, last=True)                  # a result that does not validate is NEVER stored
    forge.set_analysis_capstone_dossier({"case_id": "correct_rd", "decision": "approved", "status": "verified"})
    i1 = forge.record_incident_keyed("cc13_a", "First Arc 13 incident", "a", "b", "c", "d", details={"category": "ANALYSIS_CAPSTONE_REVIEW"})
    i1b = forge.record_incident_keyed("cc13_a", "DIFFERENT (a reopened case)", "x", "x", "x", "x")
    i2 = forge.record_incident_keyed("cc13_b", "Second Arc 13 incident", "a", "b", "c", "d", details={"category": "WORKLIST_ERROR"})
    forge.set_analysis_status("analysis_ready")
    forge.set_arc_status("Arc 13 complete")
    st.session_state["_t_v"] = (v_ir.valid, v_src.valid, v_bad.valid)

    # an UNFINISHED solver session, a hypothetical edit and a draft: session-local by platform design
    st.session_state["cc_arc13_state"] = {"CC-13.6_5": {"walk": {"actions": [("step",), ("step",)], "solved": False}}, "sb": {"wb_x": {"actions": [("run",)], "edits": [(1, "S_1")]}}}
    st.session_state["CC-13.6_5_a13_walk_step"] = True
    proj = forge.ensure_project()
    for k in ("semantic_contract", "attribute_flow_contract", "ir_contract", "runtime_storage_contract", "execution_contract", "optimization_contract"):
        st.session_state[f"_t_{k}_before"] = json.dumps(proj[k], sort_keys=True)
    st.session_state["_t_before"] = json.dumps(proj["program_analysis_contract"], sort_keys=True)
    st.session_state["_t_ids"] = [i1, i1b, i2]
    st.session_state["_t_log_before"] = json.dumps(forge.ensure_log(), sort_keys=True)
    st.session_state["_t_ready"] = forge.is_analysis_ready()
    st.session_state["_t_compact"] = json.dumps(proj["program_analysis_contract"])
    st.session_state["_t_principles"] = len(proj["program_analysis_contract"]["principles"])
    st.session_state["_t_kinds"] = list(proj["program_analysis_contract"]["analysis_kinds"])
    st.session_state["_t_verified"] = [e["id"] for e in proj["program_analysis_contract"]["verified_analyses"]]
    st.session_state["_t_fp"] = (src_prog and rd.program_fp, lv.program_fp, lv.cfg_fp)

    saved = {k: v for k, v in st.session_state.items() if k.startswith("_t_")}
    for key in list(st.session_state.keys()):
        del st.session_state[key]
    st.session_state.update(saved)
    st.session_state["_persistence_backend"] = backend
    st.session_state["_persistence_is_durable"] = True
    set_active_course(load_course("compiler_construction"))
    _p.run_persistence_lifecycle(load_course("compiler_construction"))

    proj = forge.ensure_project()
    st.session_state["_t_after"] = json.dumps(proj["program_analysis_contract"], sort_keys=True)
    for k in ("semantic_contract", "attribute_flow_contract", "ir_contract", "runtime_storage_contract", "execution_contract", "optimization_contract"):
        st.session_state[f"_t_{k}_after"] = json.dumps(proj[k], sort_keys=True)
    st.session_state["_t_log_after"] = json.dumps(forge.ensure_log(), sort_keys=True)
    st.session_state["_t_ready_after"] = forge.is_analysis_ready()
    st.session_state["_t_arc_after"] = proj["arc_status"]
    st.session_state["_t_id3"] = forge.record_incident_keyed("cc13_c", "Third", "a", "b", "c", "d")
    st.session_state["_t_id_a_after"] = forge.incident_id_for_key("cc13_a")
    st.session_state["_t_state_root"] = "cc_arc13_state" in st.session_state
    st.session_state["_t_widget"] = "CC-13.6_5_a13_walk_step" in st.session_state
    ac = proj["program_analysis_contract"]
    st.session_state["_t_fresh"] = ui.last_analysis_freshness(ac)
    st.session_state["_t_ready_ui"] = ui.analysis_ready(ac)
    st.session_state["_t_panel_current"] = [ln for ln in ui.analysis_status_lines() if "Last verification" in ln][0]
    rebuilt = ui.program_of_record(next(e for e in ac["verified_analyses"] if e["id"] == "v_ir"))
    st.session_state["_t_rebuilt"] = rebuilt is not None and list(rebuilt.texts()) == list(prog.texts()) and A.freshness(next(e for e in ac["verified_analyses"] if e["id"] == "v_ir")["record"], rebuilt) == MD.CURRENT
    rebuilt_src = ui.program_of_record(next(e for e in ac["verified_analyses"] if e["id"] == "v_src"))
    st.session_state["_t_rebuilt_src"] = rebuilt_src is not None and list(rebuilt_src.texts()) == list(src_prog.texts())
    fp = ac["verified_program_fingerprint"]
    ac["verified_program_fingerprint"] = "000000000000"                     # the recorded verification no longer matches the program it names
    st.session_state["_t_panel_stale"] = [ln for ln in ui.analysis_status_lines() if "Last verification" in ln][0]
    st.session_state["_t_ready_stale"] = ui.analysis_ready(ac)
    ac["verified_program_fingerprint"] = fp
    rec = next(e for e in ac["verified_analyses"] if e["id"] == "v_src")
    rec["source"] = rec["source"].replace("print(x + 1);", "print(x + 2);")     # the stored program no longer reproduces the recorded analysis
    st.session_state["_t_fresh_tampered"] = ui.last_analysis_freshness(ac)
    st.session_state["_t_ready_tampered"] = ui.analysis_ready(ac)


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
    full.pop("program_analysis_contract")
    full["arc_status"] = "Arc 12 complete"
    full["optimization_contract"]["status"] = "optimization_ready"
    full["optimization_contract"]["optimization_ready"] = True
    full["optimization_contract"]["applied_rules"] = ["CONST_FOLD"]
    p.save_course_artifact(backend, course.id, "forge_project", full)
    for key in list(st.session_state.keys()):
        del st.session_state[key]
    st.session_state["_persistence_backend"] = backend
    st.session_state["_persistence_is_durable"] = True
    _sac(_lc("compiler_construction"))
    p.run_persistence_lifecycle(_lc("compiler_construction"))
    proj = forge.ensure_project()
    st.session_state["_t_has"] = "program_analysis_contract" in proj
    st.session_state["_t_status"] = proj["program_analysis_contract"]["status"]
    st.session_state["_t_ready"] = forge.is_analysis_ready()
    st.session_state["_t_old_arc"] = proj["arc_status"]
    st.session_state["_t_old_opt"] = (proj["optimization_contract"]["status"], proj["optimization_contract"]["applied_rules"])


def _app_other_course() -> None:
    import streamlit as st
    from core.course_context import set_active_course as _sac
    from core.course_loader import load_course as _lc
    from core import persistence as p
    from components.compiler_construction import cc_forge_state as forge
    cc = _lc("compiler_construction")
    _sac(cc)
    backend = p.InMemoryStorageBackend()
    st.session_state["_persistence_backend"] = backend
    st.session_state["_persistence_is_durable"] = True
    p.run_persistence_lifecycle(cc)
    forge.set_analysis_status("analysis_ready")
    st.session_state["_t_cc"] = forge.is_analysis_ready()
    for other in ("theory_of_computation", "machine_learning", "computer_networks", "computer_architecture"):
        oc = _lc(other)
        _sac(oc)
        p.run_persistence_lifecycle(oc)
        st.session_state[f"_t_o_{other}"] = p.load_course_artifact(backend, other, "forge_project") is None
        _sac(cc)
        p.run_persistence_lifecycle(cc)
    st.session_state["_t_back"] = forge.is_analysis_ready()


def main() -> None:
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_function(_app_roundtrip, default_timeout=180)
    at.run()
    _check("the persistence round trip ran without exception", not at.exception, str([e.message for e in at.exception]))
    if at.exception:
        return
    s = at.session_state
    _check("defaults: a new project has the full program-analysis contract, status 'not started', not ready", s["_t_default_keys"] == AC_KEYS and s["_t_default_status"] == "not started" and s["_t_default_ready"] is False, str(s["_t_default_keys"]))
    _check("a validated analysis is stored; a result that does NOT validate (an early-stopped analysis that claimed convergence) is never stored", s["_t_v"] == (True, True, False) and s["_t_verified"] == ["v_ir", "v_src"], str((s["_t_v"], s["_t_verified"])))
    _check("setters are idempotent by id (a principle, an analysis kind, a verified analysis)", s["_t_principles"] == 2 and s["_t_kinds"] == ["REACHING_DEFINITIONS", "LIVENESS"] and s["_t_verified"].count("v_src") == 1)
    _check("the contract round-trips through a fresh session exactly", s["_t_before"] == s["_t_after"])
    for k in ("semantic_contract", "attribute_flow_contract", "ir_contract", "runtime_storage_contract", "execution_contract", "optimization_contract"):
        _check(f"the earlier {k} is untouched by Arc 13 persistence", s[f"_t_{k}_before"] == s[f"_t_{k}_after"])
    _check("the canonical Incident Log survives; keyed allocation continues the single sequence (a repeated key - a reopened case - returns the SAME id and is never reused for a new one; a new key gets the next id)", s["_t_log_before"] == s["_t_log_after"]
           and s["_t_ids"][0] == s["_t_ids"][1] and s["_t_id_a_after"] == s["_t_ids"][0] and s["_t_id3"] not in s["_t_ids"] and len(set(s["_t_ids"])) == 2, str((s["_t_ids"], s["_t_id3"])))
    _check("ready survives the round trip and the arc status persists", s["_t_ready"] is True and s["_t_ready_after"] is True and s["_t_arc_after"] == "Arc 13 complete")
    _check("COMPACT: the persisted contract holds no worklist, step history, solver state, hypothetical edit or action list (only fingerprints, statuses, the program text and a compact record; a step COUNT is a number, a step history would be a list)",
           not any(w in s["_t_compact"] for w in ('"actions"', '"edits"', '"pending"', '"steps": [', '"history"', '"block_in"', "SolverState", "frozenset")))
    _check("PARTIAL PROGRESS: the unfinished solver session, the Sandbox session and the draft widget are session-local, not persisted", s["_t_state_root"] is False and s["_t_widget"] is False and '"walk"' not in s["_t_after"])
    _check("the stored source / instruction text re-derives the verified program in a fresh session (an IR-level program from its lines, a ForgeLang program from its source)", s["_t_rebuilt"] is True and s["_t_rebuilt_src"] is True)
    _check("FRESHNESS: the persisted verification re-derived from the stored program is CURRENT and the learner is ready", s["_t_fresh"] == "CURRENT" and s["_t_ready_ui"] is True and "CURRENT" in s["_t_panel_current"], s["_t_fresh"])
    _check("a recorded fingerprint that no longer matches the program it names makes the verification STALE in the panel and the learner NOT ready", "STALE" in s["_t_panel_stale"] and s["_t_ready_stale"] is False)
    _check("a stored program that no longer reproduces the recorded analysis is not CURRENT and the learner is NOT ready (readiness is never mission completion alone)", s["_t_fresh_tampered"] != "CURRENT" and s["_t_ready_tampered"] is False, s["_t_fresh_tampered"])

    at = AppTest.from_function(_app_backfill, default_timeout=120)
    at.run()
    _check("backfill ran without exception", not at.exception, str([e.message for e in at.exception]))
    if not at.exception:
        s = at.session_state
        _check("a pre-Arc-13 saved artifact loads with a default program-analysis contract and is not ready", s["_t_has"] and s["_t_status"] == "not started" and s["_t_ready"] is False)
        _check("its Arc 0-12 data is untouched (arc status, the optimization contract and its applied rule)", s["_t_old_arc"] == "Arc 12 complete" and s["_t_old_opt"] == ("optimization_ready", ["CONST_FOLD"]))

    at = AppTest.from_function(_app_other_course, default_timeout=120)
    at.run()
    _check("course switching ran without exception", not at.exception, str([e.message for e in at.exception]))
    if not at.exception:
        s = at.session_state
        _check("switching to ToC / ML / CN / CA and back: the contract is restored for compiler_construction and no other course has a Forge artifact in storage", s["_t_cc"] is True and s["_t_back"] is True and all(s[f"_t_o_{o}"] for o in ("theory_of_computation", "machine_learning", "computer_networks", "computer_architecture")))

    print(f"\n{_total - len(_failures)}/{_total} checks passed.")
    if _failures:
        print(f"\n{len(_failures)} FAILURES:")
        for f in _failures:
            print("  ", f)
        sys.exit(1)


main()
