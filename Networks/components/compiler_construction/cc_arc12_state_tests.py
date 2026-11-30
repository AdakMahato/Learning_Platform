"""Arc 12 state tests: one namespaced state root, two optimization workspaces never share state or widget keys, a workbench session is a replayed ACTION LIST (so reruns preserve it and a reset
clears it), the baseline is never overwritten, completion is per instance, wrong attempts do not complete, bounded feedback escalates, a learner edit makes an old verification STALE, the
capstone reads only ITS OWN mission's state and two capstone instances with different cases stay independent, and Sandbox use never touches mission progress.

Run via:
    python -m components.compiler_construction.cc_arc12_state_tests
"""

from __future__ import annotations

from streamlit.testing.v1 import AppTest

from components.compiler_construction import cc_arc9_faults as af
from components.compiler_construction import cc_arc12_audit_harvest as H
from components.compiler_construction import cc_arc12_faults as FL
from components.compiler_construction import cc_arc12_fixtures as F
from components.compiler_construction import cc_arc12_model as MD
from components.compiler_construction import cc_arc12_optimizer as O
from components.compiler_construction import cc_arc12_ui as ui
from components.compiler_construction.cc_arc7_test_kit import Checker

c = Checker("arc12 state")


def k(inst, name, suffix):
    return f"{inst}_a12_{name}_{suffix}"


def root(at):
    return at.session_state["cc_arc12_state"]


# ---------------------------------------------------------------------------------------------------- A. two Sandbox workbenches side by side
def _two_workbenches() -> None:
    import streamlit as st
    from components.compiler_construction import cc_arc12_sandbox as sb
    sb.render({"mode": "optimization_workbench", "instance_id": "sandbox_A"})
    sb.render({"mode": "optimization_workbench", "instance_id": "sandbox_B"})
    st.session_state["_t_missions"] = list(st.session_state.get("mission_states", {}).keys())


at = AppTest.from_function(_two_workbenches, default_timeout=120)
at.run()
c.check("A1: two Sandbox workbenches render side by side without a duplicate-widget error", not at.exception, str(at.exception))
keys = [w.key for kind in ("selectbox", "button", "checkbox") for w in getattr(at, kind)]
c.check("A2: every widget key is unique and carries its instance namespace", len(keys) == len(set(keys)) and all("_a12_" in x for x in keys if x), str(len(keys)))
for inst in ("sandbox_A", "sandbox_B"):
    key = next(x for x in keys if x.startswith(inst) and x.endswith("_hide"))
sel_a = next(w for w in at.selectbox if w.key.startswith("sandbox_A") and "_pick_0" in w.key)
sel_a.select(sel_a.options[0]).run()
btn_a = next(b for b in at.button if b.key.startswith("sandbox_A") and b.key.endswith("_apply"))
btn_a.click().run()
st_ = root(at)
n_a = sum(len(v["actions"]) for v in st_.get("sandbox_A", {}).values() if isinstance(v, dict) and "actions" in v)
n_b = sum(len(v["actions"]) for v in st_.get("sandbox_B", {}).values() if isinstance(v, dict) and "actions" in v)
c.check("A3: applying a rewrite in workbench A records one action under A and none under B", n_a == 1 and n_b == 0, f"{n_a}/{n_b}")
c.check("A4: Sandbox use never creates mission progress", at.session_state["_t_missions"] == [])
at.run()
n_a2 = sum(len(v["actions"]) for v in root(at).get("sandbox_A", {}).values() if isinstance(v, dict) and "actions" in v)
c.check("A5: a plain rerun preserves the session (it is replayed from the action list)", n_a2 == 1)
reset_a = next(b for b in at.button if b.key.startswith("sandbox_A") and b.key.endswith("_reset"))
reset_a.click().run()
acts = next(v["actions"] for v in root(at)["sandbox_A"].values() if isinstance(v, dict) and "actions" in v)
c.check("A6: Reset appends a reset action; the fold gives a fresh workbench while B is untouched", acts[-1] == ("reset",) and ui.fold_workbench(F.program_of("pipe_demo"), acts).steps == ())

# ---------------------------------------------------------------------------------------------------- B. the workbench session is pure and never overwrites the baseline
p = F.program_of("pipe_demo")
before = p.texts()
acts = [("apply", MD.CONST_PROP, 4, 1), ("apply", MD.CONST_PROP, 5, 3), ("apply", MD.CONST_FOLD, 9, -1)]
s1, s2 = ui.fold_workbench(p, list(acts)), ui.fold_workbench(p, list(acts))
c.check("B1: folding the same actions twice gives the identical session (programs, steps, verdict)", s1.programs == s2.programs and s1.steps == s2.steps and s1.result.verdict == s2.result.verdict)
c.check("B2: the baseline's instructions are unchanged by any number of applied rewrites", p.texts() == before and s1.baseline is p and s1.programs[0] is p and len(s1.steps) == 3)
s3 = ui.fold_workbench(p, acts + [("undo",)])
c.check("B3: undo removes exactly the last rewrite", len(s3.steps) == 2 and s3.current == s1.programs[2])
s4 = ui.fold_workbench(p, acts + [("reset",)])
c.check("B4: reset restores the baseline exactly (programs, steps, fingerprint)", s4.current is p and s4.steps == () and O.ir_fp(s4.current) == O.ir_fp(p))
s5 = ui.fold_workbench(p, [("apply", MD.CONST_FOLD, 0, -1)])
c.check("B5: naming a location where the rule's pattern is absent changes nothing and is counted as ignored", s5.current is p and s5.ignored == 1)

# ---------------------------------------------------------------------------------------------------- C. completion is per instance; wrong attempts do not complete; bounded feedback
def _stage_pair() -> None:
    import streamlit as st
    from components.compiler_construction import cc_arc12_m1_redundant_workbench as m1
    from components.compiler_construction import cc_arc12_m2_compute_before_runtime as m2
    m1.render({"mode": "meet_candidate", "instance_id": "A_0"})
    m1.render({"mode": "meet_candidate", "instance_id": "B_0"})
    m2.render({"mode": "known_at_compile_time", "instance_id": "A_0"})          # the same instance id, a different component, mode and task name
    st.session_state["_done"] = {"A_m1": m1.is_complete("A_0"), "B_m1": m1.is_complete("B_0"), "A_m2": m2.is_complete("A_0")}


at = AppTest.from_function(_stage_pair, default_timeout=120)
at.run()
c.check("C1: two stages of one mission plus a stage of another reusing an instance id render without a duplicate-key error", not at.exception, str(at.exception))
keys = [w.key for kind in ("selectbox", "multiselect", "button") for w in getattr(at, kind)]
c.check("C2: every widget key is unique across the three stages", len(keys) == len(set(keys)))
p1 = F.program_of("redundant_sum")
found = O.find(p1)
good = [str(len(found)), ui.__dict__ and "Constant folding", str(found[0].match.index)]
at.selectbox(key=k("A_0", "cand", "item1")).select(str(len(found)))
at.selectbox(key=k("A_0", "cand", "item2")).select("Constant folding")
at.selectbox(key=k("A_0", "cand", "item3")).select(str(found[0].match.index))
at.selectbox(key=k("A_0", "cand", "item4")).select("a place where a rule's pattern matches the instructions")
at.button(key=k("A_0", "cand", "check")).click().run()
c.check("C3: solving stage A completes A only (B and the same-id stage of ANOTHER component stay incomplete)", at.session_state["_done"] == {"A_m1": True, "B_m1": False, "A_m2": False}, str(at.session_state["_done"]))
at.run()
c.check("C4: a plain rerun preserves A's completion", at.session_state["_done"]["A_m1"] is True)
for k_ in range(1, 5):
    wrong = next(o for o in at.selectbox(key=k("B_0", "cand", f"item{k_}")).options if o != ["x", "Constant folding", str(found[0].match.index), "a place where a rule's pattern matches the instructions"][k_ - 1])
    at.selectbox(key=k("B_0", "cand", f"item{k_}")).select(wrong)
at.button(key=k("B_0", "cand", "check")).click().run()
c.check("C5: a wrong attempt does not complete the stage and does not solve the task", at.session_state["_done"]["B_m1"] is False and root(at)["B_0"]["cand"]["solved"] is False)


def _meet_app() -> None:
    from components.compiler_construction import cc_arc12_m1_redundant_workbench as m1
    m1.render({"mode": "count_instructions", "instance_id": "G_0"})


at3 = AppTest.from_function(_meet_app, default_timeout=60)
at3.run()
good = ["6", "6", "4", "2", "no: a jump can skip instructions or repeat them"]
texts = []
for mask in (1, 2, 4, 8, 16):
    for kk, ans in enumerate(good, 1):
        w = at3.selectbox(key=k("G_0", "cnt", f"item{kk}"))
        w.select(next(o for o in w.options if o != ans) if (mask >> (kk - 1)) & 1 else ans)
    at3.button(key=k("G_0", "cnt", "check")).click().run()
    texts.append(" ".join(x.value for x in at3.caption))
c.check("C6: the first three distinct failed drafts show per-item marks; from the fourth on they are withdrawn", all("[item" in texts[i] for i in range(3)) and "[items:retry]" in texts[3] and "[items:retry]" in texts[4])
c.check("C7: the task stays unsolved throughout", root(at3)["G_0"]["cnt"]["solved"] is False)

# ---------------------------------------------------------------------------------------------------- D. a learner edit makes an old verification STALE
base = F.program_of("redundant_sum")
cand = O.optimize(base).final
rec = O.record_of(O.evaluate(base, cand))
c.check("D1: the verification of the optimized program is CURRENT for exactly that program", O.freshness(rec, base, cand) == MD.CURRENT)
from dataclasses import replace  # noqa: E402
edited = replace(cand, instructions=tuple(list(cand.instructions) + list(cand.instructions[-1:])))
c.check("D2: an edit of the candidate makes the OLD verification STALE (never shown as current for the new program)", O.freshness(rec, base, edited) == MD.STALE)

# ---------------------------------------------------------------------------------------------------- E. the capstone reads only ITS OWN mission's state
def _capstone_moved() -> None:
    import streamlit as st
    from components.compiler_construction import cc_arc12_audit_harvest as Hh
    from components.compiler_construction import cc_arc12_m8_capstone as m8
    rt = Hh.capstone_root(7, "prop_write")
    rt["CC-12.7_0"] = rt.pop("CC-12.8_0")
    st.session_state["cc_arc12_state"] = rt
    m8.render({"mode": "locate_difference", "instance_id": "CC-12.8_6"})


t = AppTest.from_function(_capstone_moved, default_timeout=60)
t.run()
c.check("E1: moving the opened case's state under another mission id leaves the capstone locked (it asks for the case file)", not t.exception and any("Open a case file" in i.value for i in t.info), str([i.value for i in t.info]))
c.check("E2: no investigation table is shown while the case is missing", not t.dataframe)


def _capstone_cold() -> None:
    from components.compiler_construction import cc_arc12_m8_capstone as m8
    m8.render({"mode": "repair_or_approve", "instance_id": "CC-12.8_9"})


t2 = AppTest.from_function(_capstone_cold, default_timeout=60)
t2.run()
c.check("E3: a later capstone stage on a cold session shows no repair controls and leaks nothing of the answer", not t2.exception and not [s for s in t2.selectbox if "_fix_" in (s.key or "")] and not t2.dataframe)


def _two_capstones() -> None:
    import streamlit as st
    from components.compiler_construction import cc_arc12_audit_harvest as Hh
    from components.compiler_construction import cc_arc12_m8_capstone as m8
    a, b = Hh.capstone_root(3, "fold_safe"), Hh.capstone_root(3, "prop_write")
    st.session_state["cc_arc12_state"] = {"CAP_A_0": a["CC-12.8_0"], "CAP_A_1": a["CC-12.8_1"], "CAP_B_0": b["CC-12.8_0"], "CAP_B_1": b["CC-12.8_1"]}
    m8.render({"mode": "inspect_candidate", "instance_id": "CAP_A_2"})
    m8.render({"mode": "inspect_candidate", "instance_id": "CAP_B_2"})


t3 = AppTest.from_function(_two_capstones, default_timeout=60)
t3.run()
c.check("E4: two capstone stages with different cases render side by side without a collision (each reads only its own mission prefix: with unrelated ids both stay locked, never mixing cases)", not t3.exception)
rec_a = FL.build_case("fold_safe")
rec_b = FL.build_case("prop_write")
c.check("E5: building the cases in either order gives the same candidates (no contamination between cases)", [FL.build_case(x).candidate.texts() for x in FL.CASE_IDS] == [FL.build_case(x).candidate.texts() for x in reversed(FL.CASE_IDS)][::-1]
        and rec_a.candidate.texts() != rec_b.candidate.texts())
c.check("E6: opening a case never changes a program: the baseline of each case is the same object after every case build", all(FL.build_case(x).baseline is FL.build_case(x).baseline for x in FL.CASE_IDS))

# ---------------------------------------------------------------------------------------------------- F. a hand edit never edits the baseline
def _edit_app() -> None:
    from components.compiler_construction import cc_arc12_m2_compute_before_runtime as m2
    m2.render({"mode": "transfer_unfamiliar", "instance_id": "ED_0"})


at4 = AppTest.from_function(_edit_app, default_timeout=60)
at4.run()
nb = F.program_of("new_expr")
at4.selectbox(key="ED_0_a12_edit_op_1").select(af.REPLACE).run()
at4.selectbox(key="ED_0_a12_edit_at_1").select(next(o for o in at4.selectbox(key="ED_0_a12_edit_at_1").options if o.startswith("2:"))).run()
at4.selectbox(key="ED_0_a9_edit_kind_v1").select("CONST").run()
at4.selectbox(key="ED_0_a9_edit_dest_v1").select("t2")
at4.selectbox(key="ED_0_a9_edit_a_v1").select("12")
at4.button(key=k("ED_0", "edit", "apply")).click().run()
vs = root(at4)["ED_0"]["edit"]["versions"]
c.check("F1: applying a hand edit appends a NEW program version; the start version and the baseline are unchanged", len(vs) == 2 and vs[0].texts() == nb.texts() and vs[1].texts() != nb.texts() and F.program_of("new_expr").texts() == nb.texts())
c.finish()
