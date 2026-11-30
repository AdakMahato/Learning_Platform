"""Arc 12 persistence tests for cc_forge_state.py's `optimization_contract`: defaults, backward-compatible hydration of pre-Arc-12 artifacts, round trip through a fresh session, idempotent
setters, canonical Incident Log integration (keyed allocation continuing the single sequence), compactness (no trace, machine state, workbench action list or program listing beyond the
candidate's instruction text persisted), the platform's partial-progress policy (verified artifacts persist; unfinished workbench sessions and drafts are session-local), freshness of a persisted
verification re-derived from the stored source, readiness that requires a CURRENT verification, and course isolation.

Run via:
    python -m components.compiler_construction.cc_arc12_persistence_tests
"""

from __future__ import annotations

import io
import sys

if sys.stdout.encoding is None or sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

_total = 0
_failures: list[str] = []
OC_KEYS = sorted(["version", "model_version", "optimizer_version", "verified_source_fingerprint", "verified_ir_fingerprint", "baseline_execution_fingerprint", "candidate_fingerprint", "applied_rules",
                  "rejected_candidates", "baseline_cost", "candidate_cost", "behavior_result", "equivalence_result", "last_verified_optimization", "verified_optimizations", "principles", "capstone_dossier",
                  "optimization_ready", "status"])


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
    from components.compiler_construction import cc_arc12_fixtures as F
    from components.compiler_construction import cc_arc12_mission_kit as mk
    from components.compiler_construction import cc_arc12_model as MD
    from components.compiler_construction import cc_arc12_optimizer as O
    from components.compiler_construction import cc_arc12_ui as ui

    course = load_course("compiler_construction")
    set_active_course(course)
    backend = _p.InMemoryStorageBackend()
    st.session_state["_persistence_backend"] = backend
    st.session_state["_persistence_is_durable"] = True
    _p.run_persistence_lifecycle(course)
    oc = forge.ensure_project()["optimization_contract"]
    st.session_state["_t_default_status"] = oc["status"]
    st.session_state["_t_default_keys"] = sorted(oc)
    st.session_state["_t_default_ready"] = forge.is_optimization_ready()

    forge.set_conceptual_map(["lexical", "syntax"])
    forge.set_ir_status("ir_ready")
    forge.set_runtime_status("runtime_storage_ready")
    forge.set_execution_status("execution_ready")
    forge.record_incident("033", "Arc 6 dossier", "a", "b", "c", "d")
    forge.record_incident_keyed("cc11_old", "Arc 11 incident", "a", "b", "c", "d", details={"category": "OUTPUT_MISMATCH"})

    base = F.program_of("branch_const")
    final = O.optimize(base).final
    forge.set_optimization_model(MD.MODEL_VERSION, MD.OPTIMIZER_VERSION)
    forge.add_optimization_principle("P1", "first")
    forge.add_optimization_principle("P1", "second (ignored)")
    forge.add_optimization_principle("P2", "other")
    forge.record_applied_rule(MD.CONST_FOLD)
    forge.record_applied_rule(MD.CONST_FOLD)
    forge.record_rejected_candidate("r1", MD.CONST_PROP, "BEHAVIOR MISMATCH")
    forge.record_rejected_candidate("r1", "x", "ignored")
    res = mk.record_verified("v1", base, final, last=True, rule=MD.BRANCH_SIMPLIFY)
    mk.record_verified("v1", base, final, last=False)
    forge.set_optimization_capstone_dossier({"case_id": "fold_safe", "decision": "approved", "status": "verified"})
    i1 = forge.record_incident_keyed("cc12_a", "First Arc 12 incident", "a", "b", "c", "d", details={"category": "OPTIMIZATION_CAPSTONE_REVIEW"})
    i1b = forge.record_incident_keyed("cc12_a", "DIFFERENT", "x", "x", "x", "x")
    i2 = forge.record_incident_keyed("cc12_b", "Second Arc 12 incident", "a", "b", "c", "d", details={"category": "UNSAFE_PROPAGATION"})
    forge.set_optimization_status("optimization_ready")
    forge.set_arc_status("Arc 12 complete")

    # an UNFINISHED workbench session and a draft: session-local by platform design
    st.session_state["cc_arc12_state"] = {"CC-12.2_4": {"wb": {"actions": [("apply", "CONST_FOLD", 2, -1)], "solved": False}}}
    st.session_state["CC-12.2_4_a12_wb_pick_1"] = "instruction 2: BIN t2, t0, +, t1 - Constant folding"
    proj = forge.ensure_project()
    for k in ("semantic_contract", "attribute_flow_contract", "ir_contract", "runtime_storage_contract", "execution_contract"):
        st.session_state[f"_t_{k}_before"] = json.dumps(proj[k], sort_keys=True)
    st.session_state["_t_before"] = json.dumps(proj["optimization_contract"], sort_keys=True)
    st.session_state["_t_ids"] = [i1, i1b, i2]
    st.session_state["_t_log_before"] = json.dumps(forge.ensure_log(), sort_keys=True)
    st.session_state["_t_ready"] = forge.is_optimization_ready()
    st.session_state["_t_compact"] = json.dumps(proj["optimization_contract"])
    st.session_state["_t_principles"] = len(proj["optimization_contract"]["principles"])
    st.session_state["_t_rules"] = list(proj["optimization_contract"]["applied_rules"])
    st.session_state["_t_rejected"] = len(proj["optimization_contract"]["rejected_candidates"])
    st.session_state["_t_verified"] = len(proj["optimization_contract"]["verified_optimizations"])
    st.session_state["_t_final_texts"] = list(final.texts())

    saved = {k: v for k, v in st.session_state.items() if k.startswith("_t_")}
    for key in list(st.session_state.keys()):
        del st.session_state[key]
    st.session_state.update(saved)
    st.session_state["_persistence_backend"] = backend
    st.session_state["_persistence_is_durable"] = True
    set_active_course(load_course("compiler_construction"))
    _p.run_persistence_lifecycle(load_course("compiler_construction"))

    proj = forge.ensure_project()
    st.session_state["_t_after"] = json.dumps(proj["optimization_contract"], sort_keys=True)
    for k in ("semantic_contract", "attribute_flow_contract", "ir_contract", "runtime_storage_contract", "execution_contract"):
        st.session_state[f"_t_{k}_after"] = json.dumps(proj[k], sort_keys=True)
    st.session_state["_t_log_after"] = json.dumps(forge.ensure_log(), sort_keys=True)
    st.session_state["_t_ready_after"] = forge.is_optimization_ready()
    st.session_state["_t_arc_after"] = proj["arc_status"]
    st.session_state["_t_id3"] = forge.record_incident_keyed("cc12_c", "Third", "a", "b", "c", "d")
    st.session_state["_t_id_a_after"] = forge.incident_id_for_key("cc12_a")
    st.session_state["_t_state_root"] = "cc_arc12_state" in st.session_state
    st.session_state["_t_widget"] = "CC-12.2_4_a12_wb_pick_1" in st.session_state
    oc = proj["optimization_contract"]
    st.session_state["_t_fresh"] = ui.last_optimization_freshness(oc)
    st.session_state["_t_ready_ui"] = ui.optimization_ready(oc)
    rec = oc["verified_optimizations"][0]
    pair = ui.candidate_of_record(rec)
    st.session_state["_t_rebuilt"] = pair is not None and list(pair[1].texts()) == st.session_state["_t_final_texts"]
    st.session_state["_t_panel_current"] = [ln for ln in ui.optimization_status_lines() if "Last verification" in ln][0]
    oc["candidate_fingerprint"] = "000000000000"                   # the recorded verification no longer matches the program it names
    st.session_state["_t_panel_stale"] = [ln for ln in ui.optimization_status_lines() if "Last verification" in ln][0]
    st.session_state["_t_ready_stale"] = ui.optimization_ready(oc)
    oc["candidate_fingerprint"] = res.candidate_ir
    rec["candidate"]["lines"] = list(rec["candidate"]["lines"]) + ["PRINT t99"]            # the stored candidate text no longer reproduces the recorded behavior
    st.session_state["_t_fresh_tampered"] = ui.last_optimization_freshness(oc)
    st.session_state["_t_ready_tampered"] = ui.optimization_ready(oc)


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
    full.pop("optimization_contract")
    full["arc_status"] = "Arc 11 complete"
    full["execution_contract"]["status"] = "execution_ready"
    full["execution_contract"]["verified_executions"] = [{"id": "e1", "source": "print(1);", "summary": {"status": "HALTED"}}]
    p.save_course_artifact(backend, course.id, "forge_project", full)
    for key in list(st.session_state.keys()):
        del st.session_state[key]
    st.session_state["_persistence_backend"] = backend
    st.session_state["_persistence_is_durable"] = True
    _sac(_lc("compiler_construction"))
    p.run_persistence_lifecycle(_lc("compiler_construction"))
    proj = forge.ensure_project()
    st.session_state["_t_has"] = "optimization_contract" in proj
    st.session_state["_t_status"] = proj["optimization_contract"]["status"]
    st.session_state["_t_ready"] = forge.is_optimization_ready()
    st.session_state["_t_old_arc"] = proj["arc_status"]
    st.session_state["_t_old_exec"] = proj["execution_contract"]["status"]
    st.session_state["_t_old_execs"] = len(proj["execution_contract"]["verified_executions"])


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
    forge.set_optimization_status("optimization_ready")
    st.session_state["_t_cc"] = forge.is_optimization_ready()
    for other in ("theory_of_computation", "machine_learning", "computer_networks", "computer_architecture"):
        oc = _lc(other)
        _sac(oc)
        p.run_persistence_lifecycle(oc)
        st.session_state[f"_t_o_{other}"] = p.load_course_artifact(backend, other, "forge_project") is None
        _sac(cc)
        p.run_persistence_lifecycle(cc)
    st.session_state["_t_back"] = forge.is_optimization_ready()


def main() -> None:
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_function(_app_roundtrip, default_timeout=180)
    at.run()
    _check("the persistence round trip ran without exception", not at.exception, str(at.exception))
    if at.exception:
        return
    s = at.session_state
    _check("defaults: a new project has the full optimization contract, status 'not started', not ready", s["_t_default_keys"] == OC_KEYS and s["_t_default_status"] == "not started" and s["_t_default_ready"] is False, str(s["_t_default_keys"]))
    _check("setters are idempotent by id (a principle, a rule, a rejected candidate, a verified optimization)", s["_t_principles"] == 2 and s["_t_rules"].count("CONST_FOLD") == 1 and s["_t_rejected"] == 1 and s["_t_verified"] == 1)
    _check("the contract round-trips through a fresh session exactly", s["_t_before"] == s["_t_after"])
    for k in ("semantic_contract", "attribute_flow_contract", "ir_contract", "runtime_storage_contract", "execution_contract"):
        _check(f"the earlier {k} is untouched by Arc 12 persistence", s[f"_t_{k}_before"] == s[f"_t_{k}_after"])
    _check("the canonical Incident Log survives and keyed allocation continues the single sequence (a repeated key returns the same id, a new key the next id)", s["_t_log_before"] == s["_t_log_after"]
           and s["_t_ids"][0] == s["_t_ids"][1] and s["_t_id_a_after"] == s["_t_ids"][0] and s["_t_id3"] not in s["_t_ids"], str((s["_t_ids"], s["_t_id3"])))
    _check("ready survives the round trip and the arc status persists", s["_t_ready"] is True and s["_t_ready_after"] is True and s["_t_arc_after"] == "Arc 12 complete")
    _check("COMPACT: the persisted contract holds no trace, machine state, action list or events (only fingerprints, costs, statuses and the candidate's instruction text)",
           not any(w in s["_t_compact"] for w in ('"events"', '"states"', '"actions"', '"trace"', '"steps":', '"temps"', "MachineState")))
    _check("PARTIAL PROGRESS: the unfinished workbench session and its draft widget are session-local, not persisted", s["_t_state_root"] is False and s["_t_widget"] is False and '"wb"' not in s["_t_after"])
    _check("the stored candidate text and source re-derive the verified program in a fresh session", s["_t_rebuilt"] is True)
    _check("FRESHNESS: the persisted verification re-derived from the stored source is CURRENT and the learner is ready", s["_t_fresh"] == "CURRENT" and s["_t_ready_ui"] is True and "CURRENT" in s["_t_panel_current"])
    _check("a recorded fingerprint that no longer matches the program it names makes the verification STALE in the panel and the learner NOT ready", "STALE" in s["_t_panel_stale"] and s["_t_ready_stale"] is False)
    _check("a stored candidate text that no longer reproduces the recorded behavior is not CURRENT and the learner is NOT ready (readiness is never mission completion alone)", s["_t_fresh_tampered"] != "CURRENT" and s["_t_ready_tampered"] is False, s["_t_fresh_tampered"])

    at = AppTest.from_function(_app_backfill, default_timeout=120)
    at.run()
    _check("backfill ran without exception", not at.exception, str(at.exception))
    if not at.exception:
        s = at.session_state
        _check("a pre-Arc-12 saved artifact loads with a default optimization contract and is not ready", s["_t_has"] and s["_t_status"] == "not started" and s["_t_ready"] is False)
        _check("its Arc 0-11 data is untouched (arc status, execution contract and its verified execution)", s["_t_old_arc"] == "Arc 11 complete" and s["_t_old_exec"] == "execution_ready" and s["_t_old_execs"] == 1)

    at = AppTest.from_function(_app_other_course, default_timeout=120)
    at.run()
    _check("course switching ran without exception", not at.exception, str(at.exception))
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
