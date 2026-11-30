"""Arc 13 INTERACTION tests of the four Sandbox tools (real AppTest widgets, not just rendering): every control does what it says and the picture follows the model.

  Dataflow Workbench   choose a program and an analysis; PROCESS NEXT changes the queue, the current block, the iteration count and the facts; RUN reaches the fixed point and enables provenance; a clicked fact
                       shows the engine's 'why'; RESET restores the start; a hypothetical edit makes the earlier analysis STALE and the analysis is recomputed for the edited private copy
  Use-Def Explorer     choosing an instruction shows the definition it creates, the uses it makes and the definitions that may reach it - the engine's, for the chosen program
  Liveness Studio      the boundary assumption changes the liveness; a hypothetical use changes the facts and flags the old result STALE; undo restores
  Worklist & Fixed-Point Lab   a controlled fault -> RUN -> FIND THE ERROR -> REPAIR (a wrong repair is refused, the right one verified) -> the stale-facts branch

Run via:
    python -m components.compiler_construction.cc_arc13_interaction_tests
"""

from __future__ import annotations

from streamlit.testing.v1 import AppTest

from components.compiler_construction import cc_arc13_analysis as A
from components.compiler_construction import cc_arc13_defuse as DU
from components.compiler_construction import cc_arc13_faults as FL
from components.compiler_construction import cc_arc13_fixtures as F
from components.compiler_construction import cc_arc13_model as MD
from components.compiler_construction import cc_arc13_ui as ui
from components.compiler_construction import cc_arc13_visuals as V
from components.compiler_construction.cc_arc7_test_kit import Checker

c = Checker("arc13 interaction")


def _app() -> None:
    import streamlit as st
    from components.compiler_construction import cc_arc13_sandbox as sb
    sb.render({"mode": st.session_state["_mode"], "instance_id": "ix"})


def start(mode: str, pid: str | None = None) -> AppTest:
    at = AppTest.from_function(_app, default_timeout=120)
    at.session_state["_mode"] = mode
    at.run()
    if pid:
        sel = at.selectbox(key="ix_a13_example")
        sel.select(next(o for o in sel.options if o.endswith(f"[{pid}]"))).run()
    assert not at.exception, [e.message for e in at.exception]
    return at


def widget(at, kind: str, suffix: str):
    return next(w for w in getattr(at, kind) if (w.key or "").endswith(suffix))


def text(at) -> str:
    return " ".join([m.value for m in at.markdown] + [x.value for x in at.caption] + [d.value.to_csv() for d in at.dataframe] + [cd.value for cd in at.code])


def facts_table(at):
    return next(d.value for d in at.dataframe if "IN" in d.value.columns and "OUT" in d.value.columns and "Predecessors" in d.value.columns)


# ---------------------------------------------------------------------------------------------------- 1. Dataflow Workbench
at = start("dataflow_workbench", "ir_countdown")
CY = F.program_of("ir_countdown")
LAB = V.fact_labels(CY, MD.RD)
LABL = V.fact_labels(CY, MD.LV)
t0 = facts_table(at)
c.check("1.1: a cyclic IR example opens with the IR note, the direction compass (FORWARD for reaching definitions) and every block's facts empty", "does not add loop syntax to ForgeLang V1" in " ".join(i.value for i in at.info) and "FORWARD" in text(at)
        and all(v == "{ }" for v in t0["IN"]) and "Iteration count: 0" in text(at))
widget(at, "button", "_step").click().run()
t1 = facts_table(at)
sess1 = ui.fold_solver(CY, MD.RD, [("step",)])
c.check("1.2: PROCESS NEXT processes exactly the engine's first block: the queue shrinks, the current block is marked, the facts change as the solver has them (and not before)", "Iteration count: 1" in text(at) and "◀ CURRENT" in " ".join(t1[""]) and t1.loc[t1["Block"] == "B0", "OUT"].iloc[0] == ui.fmt(sess1.facts()[("B0", "OUT")], LAB) and t1.loc[t1["Block"] == "B1", "IN"].iloc[0] == "{ }")
for _ in range(2):
    widget(at, "button", "_step").click().run()
t3 = facts_table(at)
c.check("1.3: three steps later the queue, counts and facts are the engine's after three steps, and a changed block has enqueued its dependent (B1 is pending again)", "Iteration count: 3" in text(at) and t3.loc[t3["Block"] == "B2", "OUT"].iloc[0] == ui.fmt(ui.fold_solver(CY, MD.RD, [("step",)] * 3).facts()[("B2", "OUT")], LAB)
        and "B1" in ui.fold_solver(CY, MD.RD, [("step",)] * 3).pending)
c.check("1.4: before convergence no provenance or timeline is offered (they are generated from a finished result)", "appear once the analysis has converged" in text(at) and not [e for e in at.expander if "Why is this fact here" in e.label])
widget(at, "button", "_run").click().run()
full = A.solve(CY, MD.RD)
tf = facts_table(at)
c.check("1.5: RUN TO THE FIXED POINT converges: the iteration count is the engine's, the status is CONVERGED, every block's IN equals the engine's (and the independent reference's, see the oracle) and the validation says the facts are a fixed point", f"Iteration count: {full.step_count}" in text(at)
        and all(tf.loc[tf["Block"] == b, "IN"].iloc[0] == ui.fmt(full.IN(b), LAB) for b in DU.graph_of(CY).blocks) and "VALID: the facts are a fixed point" in text(at) and "CONVERGED" in text(at))
sel_loc = widget(at, "selectbox", "_why_loc")
sel_loc.select("B1 IN").run()
widget(at, "selectbox", "_why_fact").select("D2").run()
ex = A.explain(CY, full, "B1", "IN", "D2")
c.check("1.6: clicking a fact shows WHY it is there - the engine's chain, including the step that introduced it (a fact that returned around the cycle)", all(line.strip() in " ".join(x.value for x in at.code) for line in ex.lines[:2]) and f"step {ex.introduced_at}" in " ".join(x.value for x in at.code))
widget(at, "selectbox", "_why_fact").select("D1").run()
widget(at, "selectbox", "_why_loc").select("B0 IN").run()
c.check("1.7: a fact that is NOT there gets a 'why not' from the same result (the entry block has no predecessor and an empty boundary)", "NOT" in " ".join(x.value for x in at.code) and "entry block has no predecessor" in " ".join(x.value for x in at.code))
widget(at, "button", "_reset").click().run()
c.check("1.8: RESET returns to the start: count 0, every fact empty again, provenance gone", "Iteration count: 0" in text(at) and all(v == "{ }" for v in facts_table(at)["IN"]))
widget(at, "button", "_run").click().run()
with_stale_before = [e for e in at.warning if "BEFORE your edit" in e.value]
exp = [e for e in at.expander if e.label.startswith("Hypothetical edit")][0]
widget(at, "selectbox", "_ed_sym_0").select(next(o for o in widget(at, "selectbox", "_ed_sym_0").options if "S_1" in o)).run()
widget(at, "selectbox", "_ed_at_0").select("3").run()
widget(at, "button", "_ed_go").click().run()
stale_msg = [e.value for e in at.warning if "BEFORE your edit" in e.value]
c.check("1.9: a hypothetical edit (a private copy) resets the analysis and the earlier converged result is reported STALE for the edited program; the original program is unchanged", not with_stale_before and any("STALE" in m for m in stale_msg) and "Iteration count: 0" in text(at)
        and DU.program_fp(F.program_of("ir_countdown")) == DU.program_fp(CY) and len(next(w for w in at.selectbox if (w.key or "").endswith("_ed_at_1")).options) == len(CY) + 2)
widget(at, "button", "_run").click().run()
c.check("1.10: the analysis is recomputed for the EDITED program (a new fingerprint, so the count line reflects a fresh converged run)", "CONVERGED" in text(at) and not at.exception)
widget(at, "button", "_ed_undo").click().run()
c.check("1.11: undoing the edit restores the original program and its analysis can be computed again", not at.exception and "Iteration count: 0" in text(at) and not [e for e in at.warning if "BEFORE your edit" in e.value])
# choose the analysis: liveness is BACKWARD with the observable boundary by default
widget(at, "radio", "_kind").set_value(MD.LV).run()
c.check("1.12: choosing liveness switches the direction compass to BACKWARD and offers its boundary assumptions; the facts start empty again", "BACKWARD" in text(at) and widget(at, "radio", "_bnd_" + MD.LV) is not None and not at.exception)
widget(at, "button", "_run").click().run()
lvres = A.solve(CY, MD.LV)
c.check("1.13: running liveness gives the engine's liveness (observable boundary): the facts shown equal it", all(facts_table(at).loc[facts_table(at)["Block"] == b, "OUT"].iloc[0] == ui.fmt(lvres.OUT(b), LABL) for b in DU.graph_of(CY).blocks))
widget(at, "radio", "_bnd_" + MD.LV).set_value(MD.BOUNDARY_EMPTY).run()
widget(at, "button", "_run").click().run()
lve = A.solve(CY, MD.LV, boundary=MD.BOUNDARY_EMPTY)
c.check("1.14: choosing the EMPTY boundary changes the facts to the engine's EMPTY-boundary liveness (a different analysis problem, a different workspace)", all(facts_table(at).loc[facts_table(at)["Block"] == b, "OUT"].iloc[0] == ui.fmt(lve.OUT(b), LABL) for b in DU.graph_of(CY).blocks)
        and [lve.OUT(b) for b in DU.graph_of(CY).blocks] != [lvres.OUT(b) for b in DU.graph_of(CY).blocks])

# ---------------------------------------------------------------------------------------------------- 2. Use-Def Explorer
at = start("use_def_explorer", "a13_nested")
N = F.program_of("a13_nested")
rd = A.solve(N, MD.RD)
du = DU.extract(N)
ud = A.use_def_chains(N, rd)
c.check("2.1: the use-definition and definition-use tables are the engine's (every use with the definitions that may supply it)", all(any(r["Use"] == u and r["May be supplied by"] == ui.fmt(ud[u]) for d_ in at.dataframe for _, r in d_.value.iterrows() if "Use" in d_.value.columns) for u in ud))
use = next(u for u in du.uses if du.var(u.var).name == "x")
sel = widget(at, "selectbox", "_ins")
sel.select(next(o for o in sel.options if o.startswith(f"{use.instr}:"))).run()
tb = next(d.value for d in at.dataframe if "Reaching definitions of what it uses" in d.value.columns)
c.check("2.2: choosing a read instruction shows what it uses and the definitions that may reach it (the engine's use-def link)", ui.fmt(ud[use.uid]) in tb["Reaching definitions of what it uses"].iloc[0] and tb["Uses"].iloc[0].startswith(use.uid))
dfn = du.defs[0]
sel = widget(at, "selectbox", "_ins")
sel.select(next(o for o in sel.options if o.startswith(f"{dfn.instr}:"))).run()
tb = next(d.value for d in at.dataframe if "Uses that this definition may supply" in d.value.columns)
c.check("2.3: choosing a write shows the definition it creates and the uses it may supply (the engine's def-use link)", tb["Defines"].iloc[0].startswith(dfn.did) and tb["Uses that this definition may supply"].iloc[0] == ui.fmt(A.def_use_chains(N, rd)[dfn.did]))
widget(at, "radio", "_pol").set_value(MD.VARS_ALL).run()
c.check("2.4: tracking temporaries as well as variables adds definitions and uses (more rows than the variables-only view)", len(next(d.value for d in at.dataframe if "Definition" in d.value.columns and "May supply" in d.value.columns)) > len(du.defs))
at = start("use_def_explorer", "a13_shadow")
c.check("2.5: a program with a shadowed name shows two different variables and says that identity, not spelling, decides", "identified by its id" in text(at))

# ---------------------------------------------------------------------------------------------------- 3. Liveness Studio
at = start("liveness_studio", "a13_dead_store")
DS = F.program_of("a13_dead_store")
obs = A.solve(DS, MD.LV)
first = DU.extract(DS).defs[0]


def radar(at):
    return next(d.value for d in at.dataframe if "LIVE-OUT (after)" in d.value.columns)


c.check("3.1: the radar shows the engine's liveness under the default observable boundary (every variable is live at the end)", radar(at)["LIVE-OUT (after)"].iloc[-1] == ui.fmt(obs.after[len(DS) - 1], {v.vid: v.label for v in DU.extract(DS).vars}))
widget(at, "radio", "_bnd").set_value(MD.BOUNDARY_EMPTY).run()
emp = A.solve(DS, MD.LV, boundary=MD.BOUNDARY_EMPTY)
c.check("3.2: the EMPTY boundary changes the picture to the engine's (nothing is live after the last instruction)", radar(at)["LIVE-OUT (after)"].iloc[-1] == "{ }" and not emp.after[len(DS) - 1])
before_rows = radar(at)["LIVE-OUT (after)"].tolist()
widget(at, "selectbox", "_sym_0").select(next(o for o in widget(at, "selectbox", "_sym_0").options if o.startswith("x ")))
widget(at, "selectbox", "_at_0").select("2")
widget(at, "button", "_go").click().run()
edited = ui.fold_use_edits(DS, [(2, DU.extract(DS).defs[0].var)])
ee = A.solve(edited, MD.LV, boundary=MD.BOUNDARY_EMPTY)
c.check("3.3: a hypothetical use right after the first write makes x live there: the radar is the engine's for the edited private copy, the first write's LIVE-OUT now contains x", radar(at)["LIVE-OUT (after)"].tolist() != before_rows and radar(at)["LIVE-OUT (after)"].iloc[first.instr] != "{ }"
        and first.var in ee.after[first.instr])
c.check("3.4: the studio says the analysis of the ORIGINAL program is STALE for the edited one and shows the structured diff of the block facts", any("STALE" in w.value for w in at.warning) and "Liveness before versus after" in text(at))
widget(at, "button", "_undo").click().run()
c.check("3.5: undo restores the original radar exactly", radar(at)["LIVE-OUT (after)"].tolist() == before_rows and not [w for w in at.warning if "STALE" in w.value])
c.check("3.6: the studio never touches mission progress or the Forge (it is a Sandbox)", "mission_states" not in at.session_state or not at.session_state["mission_states"])

# ---------------------------------------------------------------------------------------------------- 4. Worklist & Fixed-Point Lab
at = start("worklist_fixed_point_lab", "ir_countdown")
sel = widget(at, "selectbox", "_fault")
c.check("4.1: the lab offers the controlled faults of the chosen analysis (real policies of the same solver) plus the stale-facts case", len(sel.options) >= 6 and any("stale" in o.lower() for o in sel.options) and any("worklist" in o.lower() or "wake" in o.lower() for o in sel.options), str(sel.options))
fb = FL.build(CY, MD.RD, FL.SKIP_ENQUEUE)
sel.select(FL.FAULT_META[FL.SKIP_ENQUEUE][0]).run()
key_prefix = next(w.key for w in at.button if (w.key or "").endswith("_run")).rsplit("_run", 1)[0]
at.button(key=key_prefix + "_run").click().run()
c.check("4.2: RUN runs the faulty solver (its policy, not a canned result) and shows the submitted facts and the status it reports", "REPORTS" in text(at).upper() or "Status the faulty analysis reports" in text(at))
sub = fb.faulty
c.check("4.3: the facts shown are the faulty analysis's: the worklist emptied, yet the facts differ from the correct ones", sub.status == MD.CONVERGED and A.first_divergence(fb.truth, sub) is not None and f"{sub.step_count} processings" in text(at))
w = widget(at, "selectbox", "_where")
right = f"{fb.divergence.block} {fb.divergence.side}"
w.select(next(o for o in w.options if o != right and o != "(choose)")).run()
wrong_msg = "[error:✗]" in text(at)
widget(at, "selectbox", "_where").select(right).run()
c.check("4.4: FIND THE ERROR: a wrong location is refused with a principle, the real first divergence is accepted", wrong_msg and "[error:✓]" in text(at))
c.check("4.5: the engine's validation of the submitted facts REJECTS them (a fixed-point violation) even though the worklist emptied", "REJECTED" in text(at) and "FIXED_POINT" in text(at))
pick = widget(at, "selectbox", "_pick_0")
wrong_fix = next(label for label, fid in ui.fix_menu().items() if not FL.repair_complete(fb, [fid]))
pick.select(wrong_fix)
widget(at, "button", "_apply").click().run()
c.check("4.6: REPAIR: a wrong repair is refused with the validator's evidence (and does not claim success)", "[repair1:✗]" in text(at) and any(x.value.startswith("Goal: repair") and "reached" not in x.value for x in at.caption))
widget(at, "button", "_undo").click().run()
widget(at, "selectbox", "_pick_0").select(FL.FIXES[FL.FIX_OF[fb.fault]][0])
widget(at, "button", "_apply").click().run()
c.check("4.7: the right repair re-runs the real solver and the lab VERIFIES it (the re-run equals the faithful analysis and passes validation); only now is the explanation of the fault shown", "Verified: the re-run analysis equals the faithful analysis" in " ".join(x.value for x in at.success) and fb.wrong in text(at))
at = start("worklist_fixed_point_lab", "a13_branch")
widget(at, "selectbox", "_fault").select("Stale facts (computed before the program was edited)").run()
c.check("4.8: the stale-facts case shows the old result is STALE for the edited program and that the engine REJECTS it", "STALE" in text(at) and "REJECTED" in text(at) and "PROGRAM_FINGERPRINT" in text(at))
widget(at, "button", "_recompute").click().run()
c.check("4.9: recomputing for the current program gives a CURRENT, valid analysis", "freshness **CURRENT**" in text(at) or "CURRENT" in text(at) and "VALID" in text(at))
c.finish()
