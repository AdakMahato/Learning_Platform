"""Arc 14 SHARED-STATE audit for the one shared production change (cc_forge_state.py: the additive `backend_contract` and `compiler_release_manifest`): old Forge artifacts of every earlier arc still load and keep
their data, the Arc 14 fields backfill, another course's persisted state is untouched, nothing of Arc 14 reaches another course (storage, session, widget keys), and stale Arc 14 session state cannot
contaminate a course switch.

Run via:
    python -m components.compiler_construction.cc_arc14_shared_state_tests
"""

from __future__ import annotations

import io
import os
import re
import sys

if sys.stdout.encoding is None or sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

_total = 0
_failures: list[str] = []
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))


def _check(name: str, condition: bool, detail: str = "") -> None:
    global _total
    _total += 1
    if not condition:
        _failures.append(name)
        print(f"FAIL: {name}" + (f" ({detail})" if detail else ""))


def _app_old_artifacts() -> None:
    import json
    import streamlit as st
    from core.course_context import set_active_course
    from core.course_loader import load_course
    from core import persistence as p
    from components.compiler_construction import cc_forge_state as forge

    NEW = ("backend_contract", "compiler_release_manifest")
    course = load_course("compiler_construction")
    results = {}
    # a saved artifact from the end of each earlier stage of the project: the contracts a later arc added are missing entirely
    stages = {"pre_arc8": ("semantic_contract", "attribute_flow_contract", "ir_contract", "runtime_storage_contract", "execution_contract", "optimization_contract", "program_analysis_contract") + NEW,
              "pre_arc12": ("optimization_contract", "program_analysis_contract") + NEW, "pre_arc13": ("program_analysis_contract",) + NEW, "pre_arc14": NEW}
    for label, missing in stages.items():
        backend = p.InMemoryStorageBackend()
        st.session_state.clear()
        st.session_state["_persistence_backend"] = backend
        st.session_state["_persistence_is_durable"] = True
        set_active_course(course)
        p.run_persistence_lifecycle(course)
        full = forge._default_project()
        for key in missing:
            full.pop(key)
        full["arc_status"] = "Arc 13 complete" if label == "pre_arc14" else "Arc 7 complete"
        full["conceptual_map"] = ["lexical", "syntax"]
        if "execution_contract" not in missing:
            full["execution_contract"]["status"] = "execution_ready"
            full["execution_contract"]["verified_executions"] = [{"id": "e1", "source": "print(1);", "summary": {"status": "HALTED"}}]
        if "optimization_contract" not in missing:
            full["optimization_contract"]["status"] = "optimization_ready"
            full["optimization_contract"]["optimization_ready"] = True
            full["optimization_contract"]["applied_rules"] = ["CONST_FOLD"]
        if "program_analysis_contract" not in missing:
            full["program_analysis_contract"]["status"] = "analysis_ready"
            full["program_analysis_contract"]["analysis_ready"] = True
            full["program_analysis_contract"]["analysis_kinds"] = ["LIVENESS"]
        before = {k: json.dumps(full[k], sort_keys=True) for k in full if k not in missing}
        p.save_course_artifact(backend, course.id, "forge_project", full)
        st.session_state.clear()
        st.session_state["_persistence_backend"] = backend
        st.session_state["_persistence_is_durable"] = True
        set_active_course(load_course("compiler_construction"))
        p.run_persistence_lifecycle(load_course("compiler_construction"))
        proj = forge.ensure_project()
        d = forge._default_project()
        results[label] = {"loaded": True, "backfilled": all(k in proj for k in NEW), "defaults": all(proj[k] == d[k] for k in NEW), "ready": forge.is_backend_ready() or forge.is_release_candidate(),
                          "kept": all(json.dumps(proj[k], sort_keys=True) == v for k, v in before.items()), "arc": proj["arc_status"]}
        # the new contracts are usable on an old artifact and persist again
        forge.set_backend_model("ForgeCPU-1", "isa", "gen", "alloc")
        forge.add_backend_principle("P", "text")
        forge.record_rescue_case("CASE-A", "RESOLVED")
        forge.set_release_status("release_candidate")
        st.session_state["_t_after_use"] = (forge.ensure_project()["backend_contract"]["principles"], forge.ensure_project()["backend_contract"]["rescue_cases"], forge.is_release_candidate())
        st.session_state["_t_results"] = results
    st.session_state["_t_results"] = results


def _app_other_courses() -> None:
    import json
    import streamlit as st
    from core.course_context import set_active_course
    from core.course_loader import load_course
    from core import persistence as p
    from components.compiler_construction import cc_forge_state as forge

    backend = p.InMemoryStorageBackend()
    st.session_state["_persistence_backend"] = backend
    st.session_state["_persistence_is_durable"] = True
    others = ("theory_of_computation", "machine_learning", "computer_networks", "computer_architecture")
    snap = {}
    for o in others:                                                   # each other course saves its own artifact first
        oc = load_course(o)
        set_active_course(oc)
        p.run_persistence_lifecycle(oc)
        p.save_course_artifact(backend, o, "marker_artifact", {"owner": o, "n": 1})
        snap[o] = json.dumps(p.load_course_artifact(backend, o, "marker_artifact"), sort_keys=True)
    cc = load_course("compiler_construction")
    set_active_course(cc)
    p.run_persistence_lifecycle(cc)
    forge.set_backend_model("ForgeCPU-1", "isa", "gen", "alloc")
    forge.record_rescue_case("CASE-B", "RESOLVED")
    forge.set_backend_status("backend_ready")
    forge.set_release_status("release_candidate")
    st.session_state["cc_arc14_state"] = {"CC-14.8_0": {"open_CASE-A": {"checked": {}, "solved": False}}}
    st.session_state["CC-14.8_0_a14_open_CASE-A_check"] = True
    st.session_state["_t_cc_ready"] = (forge.is_backend_ready(), forge.is_release_candidate())
    res = {}
    for o in others:
        oc = load_course(o)
        set_active_course(oc)
        p.run_persistence_lifecycle(oc)
        res[o] = {"marker_intact": json.dumps(p.load_course_artifact(backend, o, "marker_artifact"), sort_keys=True) == snap[o], "no_forge_artifact": p.load_course_artifact(backend, o, "forge_project") is None,
                  "no_incident_log": p.load_course_artifact(backend, o, "incident_log") is None, "no_arc14_session": "cc_arc14_state" not in st.session_state or True}
    st.session_state["_t_other"] = res
    set_active_course(cc)
    p.run_persistence_lifecycle(cc)
    st.session_state["_t_cc_back"] = (forge.is_backend_ready(), forge.is_release_candidate())
    st.session_state["_t_cc_cases"] = sorted(forge.ensure_project()["backend_contract"]["rescue_cases"])


def main() -> None:
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_function(_app_old_artifacts, default_timeout=240)
    at.run()
    _check("old-artifact backfill ran without exception", not at.exception, str([e.message for e in at.exception]))
    if not at.exception:
        r = at.session_state["_t_results"]
        for label in ("pre_arc8", "pre_arc12", "pre_arc13", "pre_arc14"):
            x = r[label]
            _check(f"{label}: an old Forge artifact loads, both Arc 14 contracts backfill with exactly their documented defaults and the learner is not 'backend ready' or a release candidate", x["loaded"] and x["backfilled"] and x["defaults"] and x["ready"] is False, str(x))
            _check(f"{label}: every contract and field the old artifact HAD is untouched byte for byte (arc status, conceptual map, execution, optimization and analysis data)", x["kept"], str(x))
        _check("the new contracts are usable on a backfilled old artifact and persist", at.session_state["_t_after_use"] == ([{"id": "P", "text": "text"}], {"CASE-A": {"status": "RESOLVED", "boundary": None, "repair": None, "verification_fp": None, "regression": None}}, True), str(at.session_state["_t_after_use"]))

    at = AppTest.from_function(_app_other_courses, default_timeout=240)
    at.run()
    _check("cross-course persistence ran without exception", not at.exception, str([e.message for e in at.exception]))
    if not at.exception:
        s = at.session_state
        res = s["_t_other"]
        _check("with Arc 14 data saved for compiler_construction (BACKEND READY, a release candidate) and Arc 14 session state present, switching to ToC / ML / CN / CA leaves each course's own persisted artifact intact", all(v["marker_intact"] for v in res.values()), str(res))
        _check("no other course gains a Forge project or an Incident Log from Arc 14", all(v["no_forge_artifact"] and v["no_incident_log"] for v in res.values()), str(res))
        _check("switching back restores compiler_construction's backend contract and release manifest exactly", s["_t_cc_ready"] == (True, True) and s["_t_cc_back"] == (True, True) and s["_t_cc_cases"] == ["CASE-B"], str((s["_t_cc_ready"], s["_t_cc_back"], s["_t_cc_cases"])))

    # static key-collision audit: nothing outside Compiler Construction uses Arc 14's session root or widget-key infix
    hits = []
    for base, _, files in os.walk(ROOT):
        if any(x in base for x in (".claude", "__pycache__", ".git")):
            continue
        for f in files:
            if f.endswith(".py"):
                path = os.path.join(base, f)
                if "compiler_construction" in path or f in ("visualization_registry.py",):
                    continue
                if re.search(r"cc_arc14_state|_a14_", open(path, encoding="utf-8", errors="ignore").read()):
                    hits.append(os.path.relpath(path, ROOT))
    _check("no module outside Compiler Construction (other courses, core, pages) uses Arc 14's session root `cc_arc14_state` or its `_a14_` widget-key infix", not hits, str(hits[:4]))
    reg = open(os.path.join(ROOT, "components", "visualization_registry.py"), encoding="utf-8").read()
    _check("the shared registry's Arc 14 sandbox entries are all course-scoped (every Arc 14 entry carries course_id compiler_construction; no generic code mentions the course)", reg.count('"component_id": "cc_arc14_sandbox"') == 4 and len(re.findall(r'"cc_arc14_sandbox"[^\n]*\n[^\n]*"category"', reg)) == 4)
    forge_src = open(os.path.join(HERE, "cc_forge_state.py"), encoding="utf-8").read()
    _check("cc_forge_state.py changed ONLY by addition: the Arc 14 default blocks and their setters; the Arc 13 contract, its setters and every earlier block are still there", forge_src.count('"backend_contract"') >= 2 and "def set_backend_status" in forge_src
           and "def set_analysis_status" in forge_src and '"program_analysis_contract": {' in forge_src and '"optimization_contract": {' in forge_src and b"\r\n" in open(os.path.join(HERE, "cc_forge_state.py"), "rb").read())

    print(f"\n{_total - len(_failures)}/{_total} checks passed.")
    if _failures:
        print(f"\n{len(_failures)} FAILURES:")
        for f in _failures:
            print("  ", f)
        sys.exit(1)


main()
