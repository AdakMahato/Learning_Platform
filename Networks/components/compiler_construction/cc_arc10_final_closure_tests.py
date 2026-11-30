"""Arc 10 final micro-closure tests.

1. PERSISTENCE CONTRACT. The platform persists (a) mission progress (stage_index / responses / completed_stages) and (b) learner-owned course artifacts (the Compiler
   Forge Project and Incident Log). Per-component task bookkeeping (drafts, widget state, per-stage attempt records: `cc_arc10_state`, `*_instances`) is DELIBERATELY
   session-local (core/progress_schema.py: "temporary UI state, not learning state"). These tests prove that Arc 10 follows that contract: verified Forge state
   restores, mission progress restores, an unfinished draft is NOT fabricated in a fresh session, and transient UI state never contaminates the Forge artifact.
2. STATIC SCOPE MODEL vs EXECUTED SCOPE TRACE. An unexecuted branch exists in the static model but is never entered in the trace; its bindings stay structurally correct;
   executing it produces the expected events; the two views never contradict each other. Learner-facing stage text labels the two views.

Run via:
    python -m components.compiler_construction.cc_arc10_final_closure_tests
"""

from __future__ import annotations

import io
import json
import sys

if sys.stdout.encoding is None or sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

from streamlit.testing.v1 import AppTest

from components.compiler_construction import cc_arc10_profile as RP
from components.compiler_construction.cc_arc10_reference_model_tests import RefStorage, ref_scope_events
from components.compiler_construction.cc_arc7_test_kit import Checker

c = Checker("arc10 final closure")


# ---------------------------------------------------------------------------------------------------- 1. persistence contract
def _persist_app() -> None:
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

    # a learner in the middle of CC-10.3: three stages completed, working on stage 4 with an unfinished (unchecked) draft and a failed attempt on record
    st.session_state["mission_states"] = {"CC-10.3": {"stage_index": 3, "responses": {}, "completed_stages": {0, 1, 2}}}
    st.session_state["cc_arc10_state"] = {"CC-10.3_3": {"sym": {"verdict": {"solved": False, "codes": ("SLOT_COLLISION",), "valid": False}, "solved": False, "fails": 2, "last_failed": (("S_1", "F0", "slot0"),), "placed": None}}}
    st.session_state["CC-10.3_3_a10_sym_frame_S_1"] = "F0"            # an unchecked widget draft
    # verified learner artifacts
    forge.set_runtime_model("ForgeRuntime V1", ["STACK"])
    forge.add_runtime_principle("P1", "one object per cell")
    forge.record_incident_keyed("cc10_slot_collision", "Two Symbols in One Slot", "a", "b", "c", "d", details={"category": "SLOT_COLLISION"})
    p.run_persistence_lifecycle(course)                                  # a normal rerun saves
    st.session_state["_t_forge_before"] = json.dumps(forge.ensure_project()["runtime_storage_contract"], sort_keys=True)
    st.session_state["_t_log_before"] = json.dumps(forge.ensure_log(), sort_keys=True)
    st.session_state["_t_contract_text"] = json.dumps(forge.ensure_project())          # nothing transient may appear in it

    kept = {k: v for k, v in st.session_state.items() if k.startswith("_t_")}
    for key in list(st.session_state.keys()):
        del st.session_state[key]                                        # a brand-new browser session
    st.session_state.update(kept)
    st.session_state["_persistence_backend"] = backend
    st.session_state["_persistence_is_durable"] = True
    set_active_course(load_course("compiler_construction"))
    p.run_persistence_lifecycle(load_course("compiler_construction"))
    ms = st.session_state.get("mission_states", {})
    st.session_state["_t_ms"] = {k: {"stage_index": v["stage_index"], "completed": sorted(v["completed_stages"])} for k, v in ms.items()}
    st.session_state["_t_has_state_root"] = "cc_arc10_state" in st.session_state
    st.session_state["_t_has_widget_draft"] = "CC-10.3_3_a10_sym_frame_S_1" in st.session_state
    st.session_state["_t_forge_after"] = json.dumps(forge.ensure_project()["runtime_storage_contract"], sort_keys=True)
    st.session_state["_t_log_after"] = json.dumps(forge.ensure_log(), sort_keys=True)


at = AppTest.from_function(_persist_app, default_timeout=90)
at.run()
c.check("1.1: the persistence round-trip app ran without exception", not at.exception, str(at.exception))
if not at.exception:
    s = at.session_state
    c.check("1.2: verified mission progress restores in a fresh session (stage index and completed stages)", s["_t_ms"].get("CC-10.3") == {"stage_index": 3, "completed": [0, 1, 2]}, str(s["_t_ms"]))
    c.check("1.3: the verified runtime_storage_contract and the Incident Log restore exactly", s["_t_forge_before"] == s["_t_forge_after"] and s["_t_log_before"] == s["_t_log_after"])
    c.check("1.4: an unfinished task draft is NOT fabricated in the fresh session (no cc_arc10_state, no widget draft)", s["_t_has_state_root"] is False and s["_t_has_widget_draft"] is False)
    forge_text = s["_t_contract_text"]
    c.check("1.5: transient UI state never contaminates the Forge artifact (no draft, verdict, attempt counter, widget key or unsolved task record)",
            not any(tok in forge_text for tok in ("a10_", "last_failed", '"fails"', "SLOT_COLLISION\"], \"valid\"", "cc_arc10_state", '"verdict"', "placed")), forge_text[:160])


def _fresh_stage_app() -> None:
    import streamlit as st
    from components.compiler_construction import cc_arc10_m3_map as m3
    m3.render({"mode": "allocate_symbols", "instance_id": "CC-10.3_3"})
    st.session_state["_t_solved"] = m3.is_complete("CC-10.3_3")


fs = AppTest.from_function(_fresh_stage_app, default_timeout=60)
fs.run()
c.check("1.6: re-entering the stage in a fresh session starts it clean: the task is unsolved, the placement widgets are empty, and no earlier verdict is shown",
        not fs.exception and fs.session_state["_t_solved"] is False and all(sb.value is None for sb in fs.selectbox) and not any("[map:" in x.value for x in fs.caption))

# no learner-facing wording promises cross-session drafts
import glob
import os
import re
here = os.path.dirname(os.path.abspath(__file__))
promise = re.compile(r"\b(your draft (is|was|will be) (saved|kept|restored)|progress (is|will be) (saved|kept) (between|across) sessions|resume (your )?draft|come back (later )?and (your|it))\b", re.I)
texts = [open(p, encoding="utf-8").read() for p in glob.glob(os.path.join(here, "cc_arc10_m*.py")) + [os.path.join(here, "cc_arc10_ui.py"), os.path.join(here, "cc_arc10_mission_kit.py"), os.path.join(here, "cc_arc10_sandbox.py")]]
c.check("1.7: no learner-facing Arc 10 wording promises that unfinished drafts persist across sessions (the only 'Saved' message is about the Forge contract)", not any(promise.search(t) for t in texts))
c.check("1.8: the Sandbox says nothing is graded or saved", "nothing is graded or saved" in open(os.path.join(here, "cc_arc10_sandbox.py"), encoding="utf-8").read())

# ---------------------------------------------------------------------------------------------------- 2. static scope model vs executed scope trace
NOT_TAKEN = "int x = 5;\nif (x > 9) {\n    int y = 1;\n    print(y);\n}\nprint(x);"
TAKEN = "int x = 20;\nif (x > 9) {\n    int y = 1;\n    print(y);\n}\nprint(x);"
rt_n, rt_t = RP.build_runtime(NOT_TAKEN), RP.build_runtime(TAKEN)
ref_n, ref_t = RefStorage(NOT_TAKEN), RefStorage(TAKEN)


def static_scopes(rt):
    return [(sc.id, sc.parent, tuple(sc.symbols)) for sc in rt.input.scopes]


def entered(rt):
    return [e.scope for e in rt.events if e.kind == "ENTER_SCOPE"]


c.check("2.1: the STATIC scope model is the same for both programs (same structure; only the branch taken differs) and lists the branch scope", static_scopes(rt_n) == static_scopes(rt_t) and len(static_scopes(rt_n)) == 2, str(static_scopes(rt_n)))
c.check("2.2: the static model equals the independent reference's scope tree", {sid for sid, _, _ in static_scopes(rt_n)} == set(ref_n.scopes) and len(ref_n.scopes) == 2)
c.check("2.3: with the branch NOT taken, the branch scope is never entered in the executed trace (only the program scope is)", entered(rt_n) == ["SC0"], str(entered(rt_n)))
c.check("2.4: its bindings remain structurally correct: `y` is declared in SC1 and has a storage object in the frame even though it is never allocated at run time", rt_n.input.symbol("S_8").scope_id == "SC1" and rt_n.canonical_map.by_owner("S_8") is not None and rt_n.canonical_map.by_owner("S_8").scope_id == "SC1")
iv = rt_n.canonical_lifetimes.of("S_8")
c.check("2.5: that unexecuted binding has no lifetime (never allocated, activated or deactivated) and the validator accepts it (no false INACTIVE / UNINITIALIZED access)", (iv.enter, iv.activate, iv.exit) == (None, None, None) and rt_n.report.valid, str(iv))
c.check("2.6: with the branch TAKEN the executed trace enters and exits the branch scope, in that order, nested inside the program scope",
        entered(rt_t) == ["SC0", "SC1"] and [e.kind for e in rt_t.events if e.scope == "SC1" and e.kind in ("ENTER_SCOPE", "EXIT_SCOPE")] == ["ENTER_SCOPE", "EXIT_SCOPE"])
ev_t = [(e.step, e.kind, e.scope) for e in rt_t.events if e.kind in ("ENTER_SCOPE", "EXIT_SCOPE")]
c.check("2.7: the executed events equal the independent reference's scope events for both runs",
        sorted(ev_t) == sorted(ref_scope_events(ref_t)) and sorted((e.step, e.kind, e.scope) for e in rt_n.events if e.kind in ("ENTER_SCOPE", "EXIT_SCOPE")) == sorted(ref_scope_events(ref_n)))
ivt = rt_t.canonical_lifetimes.of("S_8")
c.check("2.8: the taken run gives `y` a real lifetime inside the branch scope's events (allocated at entry, deactivated at exit)", ivt.enter is not None and ivt.activate is not None and ivt.exit is not None and ivt.enter < ivt.activate < ivt.exit)
c.check("2.9: the two views never contradict: every scope ever entered exists in the static model, and unentered scopes are exactly the static scopes minus the entered ones",
        set(entered(rt_n)) <= {sid for sid, _, _ in static_scopes(rt_n)} and set(entered(rt_t)) == {sid for sid, _, _ in static_scopes(rt_t)} and {sid for sid, _, _ in static_scopes(rt_n)} - set(entered(rt_n)) == {"SC1"})
c.check("2.10: the capstone program itself contains such a branch (its static scope count exceeds the scopes its run enters)", len(RP.build_runtime(__import__("components.compiler_construction.cc_arc10_fixtures", fromlist=["x"]).source_of("rt_capstone")).input.scopes) > len(entered(RP.build_runtime(__import__("components.compiler_construction.cc_arc10_fixtures", fromlist=["x"]).source_of("rt_capstone")))))

# learner-facing terminology
m4 = open(os.path.join(here, "cc_arc10_m4_scope.py"), encoding="utf-8").read()
m8 = open(os.path.join(here, "cc_arc10_m8_capstone.py"), encoding="utf-8").read()
c.check("2.11: the scope-finding stage is labelled STATIC SCOPE MODEL and points to the executed trace as a different question", "STATIC SCOPE MODEL" in m4 and "executed scope trace" in m4)
c.check("2.12: the capstone scope-timeline stage is labelled EXECUTED SCOPE TRACE and explains that unentered branch scopes exist statically but have no events", "EXECUTED SCOPE TRACE" in m8 and "exists statically but is never entered" in m8)
c.finish()
