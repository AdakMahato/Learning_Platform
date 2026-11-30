"""Arc 13 state tests: one namespaced state root, two analysis workspaces never share state or widget keys, a solver session is a replayed ACTION LIST (so reruns preserve it and a reset clears it), the
program is never overwritten by an analysis or a hypothetical edit, completion is per instance, wrong attempts do not complete, bounded feedback escalates, an edit makes an old analysis STALE, the capstone
reads only ITS OWN mission's state and two capstone instances with different cases stay independent, and Sandbox use never touches mission progress, the Forge project or the Incident Log.

Run via:
    python -m components.compiler_construction.cc_arc13_state_tests
"""

from __future__ import annotations

from streamlit.testing.v1 import AppTest

from components.compiler_construction import cc_arc13_analysis as A
from components.compiler_construction import cc_arc13_defuse as DU
from components.compiler_construction import cc_arc13_faults as FL
from components.compiler_construction import cc_arc13_fixtures as F
from components.compiler_construction import cc_arc13_model as MD
from components.compiler_construction import cc_arc13_ui as ui
from components.compiler_construction.cc_arc7_test_kit import Checker

c = Checker("arc13 state")


def k(inst, name, suffix):
    return f"{inst}_a13_{name}_{suffix}"


def root(at):
    return at.session_state["cc_arc13_state"]


# ---------------------------------------------------------------------------------------------------- A. two Sandbox workbenches side by side
def _two_workbenches() -> None:
    import streamlit as st
    from components.compiler_construction import cc_arc13_sandbox as sb
    sb.render({"mode": "dataflow_workbench", "instance_id": "sandbox_A"})
    sb.render({"mode": "dataflow_workbench", "instance_id": "sandbox_B"})
    st.session_state["_t_missions"] = list(st.session_state.get("mission_states", {}).keys())
    st.session_state["_t_forge"] = "cc_forge_project" in st.session_state
    st.session_state["_t_log"] = "cc_incident_log" in st.session_state


at = AppTest.from_function(_two_workbenches, default_timeout=120)
at.run()
c.check("A1: two Sandbox workbenches render side by side without a duplicate-widget error", not at.exception, str([e.message for e in at.exception]))
keys = [w.key for kind in ("selectbox", "button", "radio", "checkbox", "text_area") for w in getattr(at, kind)]
c.check("A2: every widget key is unique and carries its instance namespace", len(keys) == len(set(keys)) and all("_a13_" in x for x in keys if x), str(len(keys)))
step_a = next(b for b in at.button if b.key.startswith("sandbox_A") and b.key.endswith("_step"))
step_a.click().run()
step_a = next(b for b in at.button if b.key.startswith("sandbox_A") and b.key.endswith("_step"))
step_a.click().run()
st_ = root(at)


def n_actions(inst):
    return sum(len(v["actions"]) for v in st_.get(inst, {}).values() if isinstance(v, dict) and "actions" in v)


c.check("A3: two steps in workbench A record two actions under A and none under B", n_actions("sandbox_A") == 2 and n_actions("sandbox_B") == 0, f"{n_actions('sandbox_A')}/{n_actions('sandbox_B')}")
c.check("A4: Sandbox use never creates mission progress, a Forge project or an Incident Log", at.session_state["_t_missions"] == [] and at.session_state["_t_forge"] is False and at.session_state["_t_log"] is False)
at.run()
st_ = root(at)
c.check("A5: a plain rerun preserves the session (it is replayed from the action list)", n_actions("sandbox_A") == 2)
run_b = next(b for b in at.button if b.key.startswith("sandbox_B") and b.key.endswith("_run"))
run_b.click().run()
st_ = root(at)
c.check("A6: running B to the fixed point records an action under B only; A keeps its two actions", n_actions("sandbox_B") == 1 and n_actions("sandbox_A") == 2)
reset_a = next(b for b in at.button if b.key.startswith("sandbox_A") and b.key.endswith("_reset"))
reset_a.click().run()
st_ = root(at)
acts = next(v["actions"] for v in st_["sandbox_A"].values() if isinstance(v, dict) and "actions" in v)
fresh = ui.fold_solver(F.program_of("a13_branch"), MD.RD, acts)
c.check("A7: Reset appends a reset action; the fold gives a fresh solver (nothing processed) while B is untouched", acts[-1] == ("reset",) and fresh.state.count == 0 and n_actions("sandbox_B") == 1)

# ---------------------------------------------------------------------------------------------------- B. the solver session is pure and never overwrites the program
p = F.program_of("ir_countdown")
before = (p.texts(), DU.program_fp(p))
acts = [("step",), ("step",), ("step",)]
s1, s2 = ui.fold_solver(p, MD.RD, list(acts)), ui.fold_solver(p, MD.RD, list(acts))
c.check("B1: folding the same actions twice gives the identical session (state, steps)", s1.state == s2.state and s1.steps == s2.steps and s1.state.count == 3)
c.check("B2: the program is unchanged by any number of solver steps and runs", (p.texts(), DU.program_fp(p)) == before and ui.fold_solver(p, MD.RD, [("run",)]).done and (p.texts(), DU.program_fp(p)) == before)
s3 = ui.fold_solver(p, MD.RD, acts + [("reset",)])
c.check("B3: reset restores the initial state exactly (nothing processed, the full worklist, empty facts)", s3.state == ui.fold_solver(p, MD.RD, []).state and s3.state.count == 0)
s4 = ui.fold_solver(p, MD.RD, [("run",), ("step",)])
c.check("B4: further steps after the worklist is empty change nothing (a finished analysis is final)", s4.state == ui.fold_solver(p, MD.RD, [("run",)]).state)
c.check("B5: solving never leaks into the next solve: the same inputs give the same result digest every time, in any order", A.solve(p, MD.RD).digest() == A.solve(p, MD.RD).digest() and [A.solve(F.program_of(x), MD.LV).digest() for x in ("a13_nested", "a13_branch")]
        == [A.solve(F.program_of(x), MD.LV).digest() for x in ("a13_nested", "a13_branch")])

# ---------------------------------------------------------------------------------------------------- C. a hypothetical edit works on a PRIVATE copy and makes the old analysis STALE
base = F.program_of("a13_dead_store")
old = A.solve(base, MD.LV, boundary="EMPTY")
rec = A.record_of(old)
bt = (base.texts(), base.scope_of_instr, DU.program_fp(base))
edited = ui.fold_use_edits(base, [(2, DU.extract(base).vars[0].vid)])
c.check("C1: a hypothetical edit leaves the original program and its cached analysis untouched (same instructions, scopes, fingerprint)", (base.texts(), base.scope_of_instr, DU.program_fp(base)) == bt and A.solve_cached(base, MD.LV, MD.VARS_SYMBOLS, "EMPTY").digest() == old.digest())
c.check("C2: the edited program has another fingerprint, and the OLD analysis is STALE for it (never shown as current)", DU.program_fp(edited) != bt[2] and A.freshness(rec, edited, MD.LV, MD.VARS_SYMBOLS) == MD.STALE and A.freshness(rec, base, MD.LV, MD.VARS_SYMBOLS) == MD.CURRENT)
c.check("C3: undoing the edit (an empty edit list) gives back a program equal to the original, whose analysis is CURRENT again", ui.fold_use_edits(base, []).texts() == base.texts() and A.freshness(rec, ui.fold_use_edits(base, []), MD.LV, MD.VARS_SYMBOLS) == MD.CURRENT)

# ---------------------------------------------------------------------------------------------------- D. completion is per instance; wrong attempts do not complete; bounded feedback
def _stage_pair() -> None:
    import streamlit as st
    from components.compiler_construction import cc_arc13_m2_who_could_have_written as m2
    from components.compiler_construction import cc_arc13_m3_what_still_needed as m3
    m2.render({"mode": "meet_definition_ids", "instance_id": "A_0"})
    m2.render({"mode": "meet_definition_ids", "instance_id": "B_0"})
    m3.render({"mode": "future_matters", "instance_id": "A_0"})                    # the same instance id, a different component, mode and task name
    st.session_state["_done"] = {"A_m2": m2.is_complete("A_0"), "B_m2": m2.is_complete("B_0"), "A_m3": m3.is_complete("A_0")}


at = AppTest.from_function(_stage_pair, default_timeout=120)
at.run()
c.check("D1: two stages of one mission plus a stage of another reusing an instance id render without a duplicate-key error", not at.exception, str([e.message for e in at.exception]))
keys = [w.key for kind in ("selectbox", "multiselect", "button") for w in getattr(at, kind)]
c.check("D2: every widget key is unique across the three stages", len(keys) == len(set(keys)))
p2 = F.program_of("a13_arms")
d2 = DU.extract(p2)
xs = [x.did for x in d2.defs if d2.var(x.var).name == "x"]
lab = lambda did: d2.def_label(did)  # noqa: E731
at.selectbox(key=k("A_0", "ids", "item1")).select(d2.defs[-1].did)
at.selectbox(key=k("A_0", "ids", "item2")).select(str(len(xs)))
at.multiselect(key=k("A_0", "ids", "item3")).set_value([lab(x) for x in xs])
at.selectbox(key=k("A_0", "ids", "item4")).select("no")
at.button(key=k("A_0", "ids", "check")).click().run()
c.check("D3: solving stage A completes A only (B and the same-id stage of ANOTHER component stay incomplete)", at.session_state["_done"] == {"A_m2": True, "B_m2": False, "A_m3": False}, str(at.session_state["_done"]))
at.run()
c.check("D4: a plain rerun preserves A's completion", at.session_state["_done"]["A_m2"] is True)
for kk in (1, 2, 4):
    w = at.selectbox(key=k("B_0", "ids", f"item{kk}"))
    good = {1: d2.defs[-1].did, 2: str(len(xs)), 4: "no"}[kk]
    w.select(next(o for o in w.options if o != good))
at.multiselect(key=k("B_0", "ids", "item3")).set_value([lab(xs[0])])
at.button(key=k("B_0", "ids", "check")).click().run()
c.check("D5: a wrong attempt does not complete the stage and does not solve the task", at.session_state["_done"]["B_m2"] is False and root(at)["B_0"]["ids"]["solved"] is False)


def _count_app() -> None:
    from components.compiler_construction import cc_arc13_m2_who_could_have_written as m2
    m2.render({"mode": "meet_definition_ids", "instance_id": "G_0"})


at3 = AppTest.from_function(_count_app, default_timeout=60)
at3.run()
good = {1: d2.defs[-1].did, 2: str(len(xs)), 4: "no"}
texts = []
for mask in (1, 2, 4, 8, 16):
    for kk in (1, 2, 4):
        w = at3.selectbox(key=k("G_0", "ids", f"item{kk}"))
        w.select(next(o for o in w.options if o != good[kk]) if (mask >> (kk - 1)) & 1 or mask >= 8 and mask >> (kk % 3) & 1 else good[kk])
    at3.multiselect(key=k("G_0", "ids", "item3")).set_value([lab(xs[0])] if mask % 2 else [lab(xs[1])])
    at3.button(key=k("G_0", "ids", "check")).click().run()
    texts.append(" ".join(x.value for x in at3.caption))
c.check("D6: the task stays unsolved throughout a series of distinct wrong drafts", root(at3)["G_0"]["ids"]["solved"] is False)
c.check("D7: feedback is bounded and graduated: per-item marks for the first drafts, then 'Not yet correct' only (the number of failed drafts is counted)", root(at3)["G_0"]["ids"]["fails"] >= 4 and "[items:retry]" not in texts[0] and "[items:retry]" in texts[-1])

# ---------------------------------------------------------------------------------------------------- E. the capstone reads only ITS OWN mission's state
def _capstone_moved() -> None:
    import streamlit as st
    from components.compiler_construction import cc_arc13_m8_capstone as m8
    st.session_state["cc_arc13_state"] = {"CC-13.7_0": {"case": {"case_id": "correct_rd"}}}
    m8.render({"mode": "locate_difference", "instance_id": "CC-13.8_5"})


t = AppTest.from_function(_capstone_moved, default_timeout=60)
t.run()
c.check("E1: an opened case under ANOTHER mission's id leaves the capstone locked (it asks for the case file)", not t.exception and any("Open a case file" in i.value for i in t.info), str([i.value for i in t.info]))
c.check("E2: no investigation table is shown while the case is missing", not t.dataframe)


def _capstone_cold() -> None:
    from components.compiler_construction import cc_arc13_m8_capstone as m8
    m8.render({"mode": "repair_or_reject", "instance_id": "CC-13.8_8"})


t2 = AppTest.from_function(_capstone_cold, default_timeout=60)
t2.run()
c.check("E3: a later capstone stage on a cold session shows no repair controls and leaks nothing of the answer", not t2.exception and not [s for s in t2.selectbox if "_act" in (s.key or "") or "_pick_" in (s.key or "")] and not t2.dataframe)


def _two_capstones() -> None:
    import streamlit as st
    from components.compiler_construction import cc_arc13_m8_capstone as m8
    st.session_state["cc_arc13_state"] = {"CAP_A_0": {"case": {"case_id": "correct_rd"}}, "CAP_B_0": {"case": {"case_id": "early_stop"}}}
    m8.render({"mode": "inspect_cfg", "instance_id": "CAP_A_1"})
    m8.render({"mode": "inspect_cfg", "instance_id": "CAP_B_1"})
    st.session_state["_t_cases"] = (st.session_state["cc_arc13_state"]["CAP_A_0"]["case"]["case_id"], st.session_state["cc_arc13_state"]["CAP_B_0"]["case"]["case_id"])


t3 = AppTest.from_function(_two_capstones, default_timeout=60)
t3.run()
c.check("E4: two capstone stages with different cases render side by side without a collision (each reads only its own mission prefix: the unrelated ids stay locked and never mix cases)", not t3.exception and t3.session_state["_t_cases"] == ("correct_rd", "early_stop"))
a_, b_ = FL.build_case("correct_rd"), FL.build_case("early_stop")
c.check("E5: building the cases in either order gives the same submitted analyses (no contamination between cases)", [FL.build_case(x).submitted.digest() for x in FL.CASE_IDS] == [FL.build_case(x).submitted.digest() for x in reversed(FL.CASE_IDS)][::-1]
        and a_.submitted.digest() != b_.submitted.digest())
c.check("E6: opening a case never changes a program: each case's program has the same instructions and fingerprint after every case build", all(FL.build_case(x).program == FL.build_case(x).program and DU.program_fp(FL.build_case(x).program) == DU.program_fp(F.program_of(FL.case_of(x).program_id)) for x in FL.CASE_IDS))
c.finish()
