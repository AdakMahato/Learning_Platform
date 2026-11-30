"""Arc 14 PERSISTENCE tests for cc_forge_state.py's `backend_contract` and `compiler_release_manifest`: a round trip through a fresh session, the canonical Incident Log (the keyed incident of a case is allocated once
and never duplicated), compactness, the platform's partial-progress policy (verified artifacts persist; machine sessions, drafts, hand-assembled listings and the capstone's per-case work are session-local),
freshness of a persisted verification re-derived from the stored program, readiness that needs a CURRENT verification, and course isolation.

Run via:
    python -m components.compiler_construction.cc_arc14_persistence_tests
"""

from __future__ import annotations

import io
import sys

if sys.stdout.encoding is None or sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

_total = 0
_failures: list[str] = []
BC_KEYS = sorted(["version", "target_version", "isa_version", "backend_version", "allocator_version", "policy", "verified_ir_fingerprint", "verified_storage_fingerprint", "verified_target_fingerprint",
                  "last_verified_translation", "verified_translations", "principles", "rescue_cases", "capstone_dossier", "backend_ready", "status"])
RM_KEYS = sorted(["version", "program", "fingerprints", "criteria", "incident_trail", "reproducible", "release_candidate", "status"])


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
    from core import persistence as p
    from components.compiler_construction import cc_arc14_cases as CS
    from components.compiler_construction import cc_arc14_codegen as CG
    from components.compiler_construction import cc_arc14_fixtures as FX
    from components.compiler_construction import cc_arc14_mission_kit as mk
    from components.compiler_construction import cc_arc14_ui as ui
    from components.compiler_construction import cc_forge_state as forge

    r: dict = {}
    backend = p.InMemoryStorageBackend()

    def boot():
        st.session_state.clear()
        st.session_state["_persistence_backend"] = backend
        st.session_state["_persistence_is_durable"] = True
        course = load_course("compiler_construction")
        set_active_course(course)
        p.run_persistence_lifecycle(course)

    boot()
    d = forge.ensure_project()
    r["default_keys"] = (sorted(d["backend_contract"]), sorted(d["compiler_release_manifest"]), d["backend_contract"]["status"], d["compiler_release_manifest"]["status"])
    prog = FX.program_of("a14_pressure7")
    r["stored"] = mk.record_translation("cc14_allocation", prog, CG.DEFAULT_POLICY, last=True)
    forge.add_backend_principle("PRESSURE_RULE", "text")
    forge.record_rescue_case("CASE-A", "RESOLVED", "Instruction selection", "fix", CS.faithful("CASE-A").gen.target_fp, "5 of 5")
    forge.set_release_manifest({"source": "s", "target": "t"}, [{"n": 1, "name": "x", "ok": True}], True)
    forge.add_incident_trail_entry("CASE-A", "t", "b", "r", "g")
    forge.set_backend_status("backend_ready")
    forge.set_release_status("release_candidate")
    key = "arc14_rescue_CASE-A"
    first = forge.record_incident_keyed(key, "Rescue A", initial_assumption="a", observed_evidence="e", diagnosis="d", learning_takeaway="l", details={"case": "CASE-A", "verified": True})
    again = forge.record_incident_keyed(key, "Rescue A", initial_assumption="a", observed_evidence="e", diagnosis="d", learning_takeaway="l", details={"case": "CASE-A", "verified": True})
    r["incident_ids"] = (first, again, forge.incident_id_for_key(key))
    other = forge.record_incident_keyed("arc14_rescue_CASE-B", "Rescue B", initial_assumption="a", observed_evidence="e", diagnosis="d", learning_takeaway="l", details={"case": "CASE-B", "verified": True})
    r["incident_other"] = (other, int(other) == int(first) + 1 if first is not None and other is not None else None)
    ui.state("CC-14.8_0")["draft"] = {"actions": [("step",)]}                    # session-local
    before = {k: json.dumps(forge.ensure_project()[k], sort_keys=True) for k in forge.ensure_project()}
    log_before = json.dumps(forge.ensure_log(), sort_keys=True)
    boot()                                                                         # a fresh session: everything comes back from storage
    after = {k: json.dumps(forge.ensure_project()[k], sort_keys=True) for k in forge.ensure_project()}
    r["same"] = before == after
    r["diff_keys"] = [k for k in before if before[k] != after.get(k)]
    bc = forge.ensure_project()["backend_contract"]
    r["ready_after"] = (forge.is_backend_ready(), forge.is_release_candidate(), ui.backend_ready(bc))
    r["log_same"] = json.dumps(forge.ensure_log(), sort_keys=True) == log_before
    r["incident_after"] = forge.incident_id_for_key(key) == first
    r["session_local"] = "cc_arc14_state" not in st.session_state or "CC-14.8_0" not in st.session_state.get("cc_arc14_state", {})
    r["fresh_after"] = ui.last_translation_freshness(bc)
    r["compact"] = len(json.dumps(forge.ensure_project()["backend_contract"])) < 6000 and "actions" not in json.dumps(forge.ensure_project()) and "events" not in json.dumps(forge.ensure_project())
    r["earlier_kept"] = all(before[k] == after[k] for k in ("semantic_contract", "ir_contract", "optimization_contract", "program_analysis_contract"))
    # a tampered recorded fingerprint: the persisted verification is no longer current and the backend is not ready
    forge.ensure_project()["backend_contract"]["verified_target_fingerprint"] = "tampered"
    r["tampered"] = (ui.last_translation_freshness(forge.ensure_project()["backend_contract"]), ui.backend_ready(forge.ensure_project()["backend_contract"]), forge.is_backend_ready())
    st.session_state["_t"] = r


def _app_other_course() -> None:
    import streamlit as st
    from core.course_context import set_active_course
    from core.course_loader import load_course
    from core import persistence as p
    from components.compiler_construction import cc_forge_state as forge

    backend = p.InMemoryStorageBackend()
    st.session_state["_persistence_backend"] = backend
    st.session_state["_persistence_is_durable"] = True
    cc = load_course("compiler_construction")
    set_active_course(cc)
    p.run_persistence_lifecycle(cc)
    forge.set_backend_model("ForgeCPU-1", "isa", "gen", "alloc")
    forge.set_backend_status("backend_ready")
    res = {}
    for o in ("theory_of_computation", "machine_learning", "computer_networks", "computer_architecture"):
        oc = load_course(o)
        set_active_course(oc)
        p.run_persistence_lifecycle(oc)
        res[o] = p.load_course_artifact(backend, o, "forge_project") is None
        set_active_course(cc)
        p.run_persistence_lifecycle(cc)
    st.session_state["_t"] = (res, forge.ensure_project()["backend_contract"]["target_version"], forge.is_backend_ready())


def main() -> None:
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_function(_app_roundtrip, default_timeout=240)
    at.run()
    _check("the persistence round trip ran without exception", not at.exception, str([e.message for e in at.exception]))
    if not at.exception:
        r = at.session_state["_t"]
        _check("defaults: a new project has the full backend contract and release manifest, status 'not started'", r["default_keys"] == (BC_KEYS, RM_KEYS, "not started", "not started"), str(r["default_keys"])[:200])
        _check("a verified translation is stored for an equivalent build", r["stored"] is True)
        _check("both contracts, the Incident Log and every earlier contract round-trip through a fresh session exactly", r["same"] and r["log_same"] and not r["diff_keys"], str((r["same"], r["log_same"], r["diff_keys"])))
        _check("the keyed incident of a case is allocated ONCE (a repeated filing returns the same id, never a duplicate) and the next case continues the single sequence", r["incident_ids"][0] == r["incident_ids"][1] == r["incident_ids"][2] and r["incident_other"][1] is True and r["incident_after"], str(r["incident_ids"]) + str(r["incident_other"]))
        _check("readiness survives the round trip: backend ready, release candidate, and the recomputed check agrees", r["ready_after"] == (True, True, True), str(r["ready_after"]))
        _check("COMPACT: the persisted contract holds no trace, machine state, action list or listing", r["compact"])
        _check("PARTIAL PROGRESS: the unfinished machine session and drafts (session state under cc_arc14_state) are session-local, not persisted", r["session_local"])
        _check("FRESHNESS: the persisted verification, re-derived by rebuilding the stored program in a fresh session, is CURRENT", r["fresh_after"] == "CURRENT", r["fresh_after"])
        _check("a recorded fingerprint that no longer matches the rebuilt program makes the verification STALE and the backend NOT ready, though the stored flag still says ready", r["tampered"] == ("STALE", False, True), str(r["tampered"]))
        _check("the earlier Arc 7-13 contracts are untouched by Arc 14 persistence", r["earlier_kept"])
    at = AppTest.from_function(_app_other_course, default_timeout=240)
    at.run()
    _check("course switching ran without exception", not at.exception, str([e.message for e in at.exception]))
    if not at.exception:
        res, target, ready = at.session_state["_t"]
        _check("switching to ToC / ML / CN / CA and back: the backend contract is restored for compiler_construction and no other course has a Forge artifact in storage", all(res.values()) and target == "ForgeCPU-1" and ready is True, str((res, target, ready)))
    print(f"\n{_total - len(_failures)}/{_total} checks passed.")
    if _failures:
        print(f"\n{len(_failures)} FAILURES:")
        for f in _failures:
            print("  ", f)
        sys.exit(1)


main()
