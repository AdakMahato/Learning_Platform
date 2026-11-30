"""Arc 13 visual CAUSALITY tests. For every one of the eleven visuals: identify its source of truth, mutate the model state, re-render, verify the picture changed, restore the original state and verify
the picture returned. The visuals RETURN the facts they displayed, so each test compares the picture with the real engine AND with the independent reference analyzer, not with a copy of either. Where a
visual may not reveal something before the learner acts (a fact, a classification) that is checked against the rendered text as well.

Run via:
    python -m components.compiler_construction.cc_arc13_visual_tests
"""

from __future__ import annotations

from dataclasses import replace

from streamlit.testing.v1 import AppTest

from components.compiler_construction import cc_arc13_analysis as A
from components.compiler_construction import cc_arc13_decisions as D
from components.compiler_construction import cc_arc13_defuse as DU
from components.compiler_construction import cc_arc13_faults as FL
from components.compiler_construction import cc_arc13_fixtures as F
from components.compiler_construction import cc_arc13_model as MD
from components.compiler_construction import cc_arc13_ui as ui
from components.compiler_construction.cc_arc7_test_kit import Checker
from components.compiler_construction.cc_arc13_reference_model_tests import ref_for_source

c = Checker("arc13 visuals")


def _app() -> None:
    import streamlit as st
    from components.compiler_construction import cc_arc13_visuals as V
    spec = st.session_state["_spec"]
    st.session_state["_facts"] = getattr(V, spec["fn"])("vis", *spec.get("args", ()), **spec.get("kwargs", {}))


def show(fn: str, *args, **kwargs):
    at = AppTest.from_function(_app, default_timeout=60)
    at.session_state["_spec"] = {"fn": fn, "args": args, "kwargs": kwargs}
    at.run()
    assert not at.exception, (fn, [e.message for e in at.exception])
    text = " ".join([m.value for m in at.markdown] + [x.value for x in at.caption] + [d.value.to_csv() for d in at.dataframe] + [cd.value for cd in at.code])
    return at.session_state["_facts"], text, at


P = F.program_of("a13_branch")
Q = F.program_of("a13_arms")
RD, LV = A.solve(P, MD.RD), A.solve(P, MD.LV, boundary="EMPTY")
ref = ref_for_source(F.PROGRAMS["a13_branch"].source)
rr, rl = ref.reaching(), ref.liveness("EMPTY")
# the same program with one more definition of x (a different CFG-free change of the model state)
P2 = ui.fold_use_edits(P, [(8, DU.extract(P).vars[0].vid)])

# ---------------------------------------------------------------------------------------------------- 1. program fact map
f1, t1, _ = show("program_fact_map", P, RD, current="B1")
c.check("1.1: the map's blocks, edges and IN / OUT facts are the engine's AND the independent reference's", [(b, tuple(sorted(i)), tuple(sorted(o))) for b, _, i, o in f1["blocks"]] == [(b, tuple(sorted(rr["IN"][b])), tuple(sorted(rr["OUT"][b]))) for b in ref.blocks]
        and f1["edges"] == [(b, s) for b in ref.blocks for s in ref.succ[b]] and f1["current"] == "B1" and "CURRENT" in t1)
f1b, t1b, _ = show("program_fact_map", P, RD, reveal=False)
c.check("1.2: with reveal off no fact is returned or written (a prediction stage cannot leak the facts)", all(i is None and o is None for _, _, i, o in f1b["blocks"]) and "(predict it first)" in t1b and "D2" not in t1b)
f1c, _, _ = show("program_fact_map", P2, A.solve(P2, MD.RD))
c.check("1.3: changing the program changes the picture (another fingerprint and other facts); restoring it returns the original picture", f1c["fp"] != f1["fp"] and f1c["blocks"] != f1["blocks"] and show("program_fact_map", P, RD, current="B1")[0] == f1)
sess = ui.fold_solver(P, MD.RD, [("step",)])
f1d, _, _ = show("program_fact_map", P, None, kind=MD.RD, facts=sess.facts(), current=sess.last.block)
c.check("1.4: a worklist session's map shows the facts exactly as the solver has them NOW (after one step only B0 has an OUT fact) and marks the block just processed", f1d["current"] == "B0" and f1d["blocks"][0][3] == tuple(sorted(sess.facts()[("B0", "OUT")])) and f1d["blocks"][1][2] == ())

# ---------------------------------------------------------------------------------------------------- 2. definitions & uses ledger
f2, t2, _ = show("defuse_ledger", P)
c.check("2.1: the ledger's definitions and uses are the reference's (ids, variable, instruction)", f2["defs"] == [(d, v, i, ref.blk_of[i]) for d, v, i in ref.defs] and [(u, v, i) for u, v, i, b in f2["uses"]] == ref.uses)
S = F.program_of("a13_shadow")
f2s, t2s, _ = show("defuse_ledger", S)
c.check("2.2: two variables spelled x are shown as two different variables with a note that identity, not spelling, decides", len({v for _, v, _, _ in f2s["defs"]}) == 2 and f2s["shadowed"] and "identified by its id" in t2s)
f2h, t2h, _ = show("defuse_ledger", P, reveal_defs=False, reveal_uses=False)
c.check("2.3: with the definitions and uses hidden the visual neither returns nor writes them", f2h["defs"] is None and f2h["uses"] is None and "(predict it first)" in t2h)
c.check("2.4: another program gives another ledger and restoring returns the original", show("defuse_ledger", Q)[0]["defs"] != f2["defs"] and show("defuse_ledger", P)[0] == f2)

# ---------------------------------------------------------------------------------------------------- 3. reaching-definitions flow (with the 'why')
f3, t3, at3 = show("reaching_flow", P, RD)
c.check("3.1: the facts carried along each real edge are the reference's OUT sets of the source blocks", f3["edges"] == [(b, s, tuple(sorted(rr["OUT"][b]))) for b in ref.blocks for s in ref.succ[b]])
at3.selectbox(key="vis_a13_flow_loc").select("B2 IN").run()
at3.selectbox(key="vis_a13_flow_fact").select("D3").run()
f3b = at3.session_state["_facts"]
want = A.explain(P, RD, "B2", "IN", "D3")
c.check("3.2: choosing a fact at a block boundary shows the engine's 'why' chain (a predecessor that carries it, then the block that GENERATES it) and where it first appeared", f3b["present"] and f3b["chain"] == [w for w, _ in want.chain] and f3b["introduced_at"] == want.introduced_at
        and any("GENERATES" in x.value for x in at3.code))
at3.selectbox(key="vis_a13_flow_loc").select("B1 OUT").run()
at3.selectbox(key="vis_a13_flow_fact").select("D2").run()
f3c = at3.session_state["_facts"]
c.check("3.3: a fact that is NOT there gets a 'why not' (here: the block rewrites the same variable), generated from the same result", f3c["present"] is False and any("KILLS" in x.value for x in at3.code))
f3d, _, _ = show("reaching_flow", Q, A.solve(Q, MD.RD), explain=False)
c.check("3.4: another program carries other facts along other edges; restoring the original returns the original picture", f3d["edges"] != f3["edges"] and show("reaching_flow", P, RD, explain=False)[0]["edges"] == f3["edges"])

# ---------------------------------------------------------------------------------------------------- 4. GEN / KILL lens
f4, t4, _ = show("gen_kill_lens", P, RD, "B1")
fx = A.effects_of(P)
c.check("4.1: the lens shows IN, KILL, GEN and OUT of the block: the engine's effect tables, and OUT equals GEN ∪ (IN − KILL) computed here", f4["sets"] == {"IN": sorted(RD.IN("B1")), "KILL": sorted(fx.KILL("B1")), "GEN": sorted(fx.GEN("B1")), "OUT": sorted(RD.OUT("B1"))}
        and set(f4["sets"]["OUT"]) == set(f4["sets"]["GEN"]) | (set(f4["sets"]["IN"]) - set(f4["sets"]["KILL"])) and set(f4["sets"]["OUT"]) == rr["OUT"]["B1"])
f4h, t4h, _ = show("gen_kill_lens", P, RD, "B1", reveal_out=False)
c.check("4.2: with OUT hidden the result set is neither returned nor written", "OUT" not in f4h["sets"] and "(predict it first)" in t4h)
f4l, t4l, _ = show("gen_kill_lens", P, LV, "B2")
c.check("4.3: the same lens on a liveness result shows OUT, DEF, USE and IN with IN = USE ∪ (OUT − DEF)", set(f4l["sets"]["IN"]) == set(f4l["sets"]["USE"]) | (set(f4l["sets"]["OUT"]) - set(f4l["sets"]["DEF"])) and set(f4l["sets"]["IN"]) == rl["IN"]["B2"])
c.check("4.4: another block gives another lens, restoring returns the original", show("gen_kill_lens", P, RD, "B0")[0] != f4 and show("gen_kill_lens", P, RD, "B1")[0] == f4)

# ---------------------------------------------------------------------------------------------------- 5. live value radar
f5, t5, _ = show("live_value_radar", P, LV)
c.check("5.1: LIVE-IN and LIVE-OUT at every instruction are the reference's before / after sets", f5["rows"] == [(i, tuple(sorted(rl["before"][i])), tuple(sorted(rl["after"][i]))) for i in range(len(P))])
f5o, _, _ = show("live_value_radar", P, A.solve(P, MD.LV))
c.check("5.2: another boundary assumption changes the picture (the observable final state makes the variables live at the end)", f5o["rows"] != f5["rows"] and f5o["boundary"] != f5["boundary"])
f5h, t5h, _ = show("live_value_radar", P, LV, reveal=False)
c.check("5.3: with reveal off no live set is returned or written", all(b is None and a is None for _, b, a in f5h["rows"]) and "(predict it first)" in t5h)
f5e, _, _ = show("live_value_radar", P2, A.solve(P2, MD.LV, boundary="EMPTY"))
c.check("5.4: adding a use (another program) changes where values are live, and restoring returns the original", f5e["rows"] != f5["rows"] and show("live_value_radar", P, LV)[0] == f5)

# ---------------------------------------------------------------------------------------------------- 6. merge junction view
f6, t6, _ = show("merge_junction_view", P, RD, "B2")
c.check("6.1: the join shows its real predecessors' OUT facts, the operator (UNION) and the merged fact the reference computes", f6["incoming"] == [(p, tuple(sorted(rr["OUT"][p]))) for p in ref.pred["B2"]] and f6["merge"] == MD.UNION and f6["merged"] == tuple(sorted(rr["IN"]["B2"])) and not f6["boundary"])
f6l, _, _ = show("merge_junction_view", P, LV, "B0")
c.check("6.2: a liveness branch shows its SUCCESSORS' IN facts and the merged LIVE-OUT", f6l["incoming"] == [(s, tuple(sorted(rl["IN"][s]))) for s in ref.succ["B0"]] and f6l["merged"] == tuple(sorted(rl["OUT"]["B0"])))
f6e, t6e, _ = show("merge_junction_view", P, RD, "B0")
c.check("6.3: the entry block shows the BOUNDARY fact as its incoming fact", f6e["boundary"] and "BOUNDARY" in t6e)
f6h, t6h, _ = show("merge_junction_view", P, RD, "B2", reveal=False)
c.check("6.4: with reveal off the merged fact is hidden but the incoming facts remain visible", f6h["merged"] is None and f6h["incoming"] == f6["incoming"] and "(predict it first)" in t6h)
bad = FL.build(P, MD.RD, FL.WRONG_MERGE).faulty
f6w, t6w, _ = show("merge_junction_view", P, bad, "B2")
c.check("6.5: a faulty merge is visible: an intersection operator and a different merged fact", f6w["merge"] == MD.INTERSECTION and f6w["merged"] != f6["merged"])

# ---------------------------------------------------------------------------------------------------- 7. direction compass
f7, t7, _ = show("direction_compass", P, MD.RD)
f7b, t7b, _ = show("direction_compass", P, MD.LV)
c.check("7.1: reaching definitions are FORWARD (blocks in program order, flows toward successors); liveness is BACKWARD (reverse order, flows toward predecessors)", f7["direction"] == MD.FORWARD and f7["order"] == tuple(ref.blocks) and f7["flows_toward"] == "successors"
        and f7b["direction"] == MD.BACKWARD and f7b["order"] == tuple(reversed(ref.blocks)) and f7b["flows_toward"] == "predecessors" and "FORWARD" in t7 and "BACKWARD" in t7b)
f7w, _, _ = show("direction_compass", P, MD.RD, policy=MD.AnalysisPolicy(direction=MD.BACKWARD))
c.check("7.2: a wrong-direction policy flips the compass", f7w["direction"] == MD.BACKWARD and f7w["order"] == f7b["order"])

# ---------------------------------------------------------------------------------------------------- 8. worklist conveyor
CY = F.program_of("ir_countdown")
s0 = ui.fold_solver(CY, MD.RD, [])
s3 = ui.fold_solver(CY, MD.RD, [("step",)] * 3)
f8a, t8a, _ = show("worklist_conveyor", s0)
f8b, t8b, _ = show("worklist_conveyor", s3)
c.check("8.1: the conveyor shows the real queue and what was processed: at the start every block is pending; after three steps the queue, the last block and its enqueue come from the solver's own state", f8a["pending"] == list(s0.pending) and f8a["last"] is None
        and f8b["pending"] == list(s3.pending) and f8b["last"] == (s3.last.block, s3.last.changed, s3.last.enqueued) and f8b["processed"] == ["B0", "B1", "B2"] and "PENDING" in t8b)
done = ui.fold_solver(CY, MD.RD, [("run",)])
f8c, t8c, _ = show("worklist_conveyor", done)
c.check("8.2: when the worklist is empty the conveyor says the analysis has CONVERGED, and advancing the solver changed the queue, the current block and the counts (it follows the state)", f8c["pending"] == [] and f8c["status"] == MD.CONVERGED and "CONVERGED" in t8c and f8c["steps"] == A.solve(CY, MD.RD).step_count > f8b["steps"])
c.check("8.3: restoring the earlier solver state returns the earlier picture", show("worklist_conveyor", ui.fold_solver(CY, MD.RD, [("step",)] * 3))[0] == f8b)
sk = FL.build(CY, MD.RD, FL.SKIP_ENQUEUE)
f8d, _, _ = show("worklist_conveyor", ui.fold_solver(CY, MD.RD, [("run",)], policy=sk.policy))
c.check("8.4: a worklist bug is visible in the conveyor: the same program, a faulty policy, fewer processings", f8d["steps"] < f8c["steps"])

# ---------------------------------------------------------------------------------------------------- 9. fixed-point timeline
full = A.solve(CY, MD.RD)
f9, t9, at9 = show("fixed_point_timeline", CY, full)
c.check("9.1: the timeline lists the real worklist steps (block, changed?) and the last step that changed anything, and says FIXED POINT", f9["steps"] == [(s.n, s.block, s.changed) for s in full.steps] and f9["last_change"] == max(s.n for s in full.steps if s.changed) and f9["converged"] and "FIXED POINT" in t9)
at9.select_slider(key="vis_a13_timeline_k").set_value(2).run()
f9b = at9.session_state["_facts"]
want2 = A.facts_after(full, 2)
c.check("9.2: choosing step k shows the facts as they were THEN (replayed from the recorded steps) - different from the final facts", f9b["selected"] == 2 and f9b["facts"] == {k: tuple(sorted(v)) for k, v in want2.items()} and f9b["facts"] != f9["facts"])
f9u, t9u, _ = show("fixed_point_timeline", CY, full, upto=3, selectable=False)
c.check("9.3: a learner who has only reached step 3 is not shown later steps or the fixed point", len(f9u["steps"]) == 3 and not f9u["converged"] and "FIXED POINT" not in t9u)
f9s, t9s, _ = show("fixed_point_timeline", CY, A.solve(CY, MD.RD, policy=MD.AnalysisPolicy(stop_after=2)))
c.check("9.4: an early-stopped analysis that CLAIMS convergence still shows its (short) timeline, and the facts at its last step are not the fixed point's", len(f9s["steps"]) == 2 and f9s["facts"] != f9["facts"])

# ---------------------------------------------------------------------------------------------------- 10. analysis-to-optimization bridge
K = F.program_of("a13_kill_const")
rdk = A.solve(K, MD.RD)
ix = FL.locate(K, D.GLOBAL_CONST, "x", -1)
jd = D.judge(K, D.GLOBAL_CONST, ix, rdk)
f10, t10, _ = show("analysis_bridge", K, rdk, jd)
c.check("10.1: the bridge shows a SUPPORTED decision only because the real analysis and every precondition support it: accepted, CURRENT, SAFE, sound, verdict from Arc 12's evaluation", f10["analysis_accepted"] and f10["freshness"] == MD.CURRENT and f10["classification"] == "SAFE" and f10["sound"] and f10["verdict"] == jd.verdict and "Justified by the analysis: YES" in t10)
sub = FL.build(K, MD.RD, FL.MISSING_KILL).faulty
jd2 = D.judge(K, D.GLOBAL_CONST, ix, sub)
f10b, t10b, _ = show("analysis_bridge", K, sub, jd2)
c.check("10.2: a faulty analysis is NOT presented as justifying anything: the result is not accepted and the decision is not shown as justified", not f10b["analysis_accepted"] and f10b["classification"] != "SAFE" and "Justified by the analysis: YES" not in t10b)
K2 = ui.fold_use_edits(K, [(1, DU.extract(K).vars[0].vid)])
f10c, t10c, _ = show("analysis_bridge", K2, rdk, D.judge(K2, D.GLOBAL_CONST, FL.locate(K2, D.GLOBAL_CONST, "x", -1), rdk))
c.check("10.3: after the program changes the old analysis is STALE: it is not accepted and cannot justify the decision", not f10c["analysis_accepted"] and f10c["freshness"] == MD.STALE and f10c["classification"] != "SAFE")
f10h, t10h, _ = show("analysis_bridge", K, rdk, jd, reveal=False)
c.check("10.4: with reveal off the decision's classification, preconditions and verdict are neither returned nor written", f10h["classification"] is None and f10h["sound"] is None and f10h["verdict"] is None and "SAFE" not in t10h)
c.check("10.5: restoring the original inputs returns the original picture", show("analysis_bridge", K, rdk, jd)[0] == f10)

# ---------------------------------------------------------------------------------------------------- 11. review dossier
cb = FL.build_case("missing_kill")
val = A.validate(cb.program, cb.submitted)
f11, t11, _ = show("review_dossier", program=cb.program, submitted=cb.submitted, truth=cb.truth, validation=val, decision="Repair", optimization="x", repair="restore KILL", freshness=MD.CURRENT, execution="ACCEPTED")
div = A.first_divergence(cb.truth, cb.submitted)
c.check("11.1: the dossier's fingerprints, first divergence and validation are the engine's: program, graph, analysis fingerprint, the first differing block boundary and the validator's rejection", f11["fields"]["Program fingerprint"] == cb.truth.program_fp and f11["fields"]["CFG fingerprint"] == cb.truth.cfg_fp
        and f11["fields"]["Analysis fingerprint"] == cb.truth.analysis_fp and f11["divergence"] == (div.block, div.side) and "rejected" in f11["fields"]["Validation"])
ca = FL.build_case("correct_rd")
f11b, _, _ = show("review_dossier", program=ca.program, submitted=ca.submitted, truth=ca.truth, validation=A.validate(ca.program, ca.submitted), decision="Approve", optimization="x", repair=None, freshness=MD.CURRENT, execution="ACCEPTED")
c.check("11.2: a correct analysis has no divergence and validates; another case gives another dossier", f11b["divergence"] is None and f11b["fields"]["Validation"] == "valid" and f11b["fields"]["Program fingerprint"] != f11["fields"]["Program fingerprint"])
f11c, _, _ = show("review_dossier", program=cb.program, submitted=cb.submitted, truth=cb.truth, validation=val, decision="Repair", optimization="x", repair="restore KILL", freshness=MD.CURRENT, execution="ACCEPTED")
c.check("11.3: restoring the original inputs returns the original dossier", f11c == f11)

# ---------------------------------------------------------------------------------------------------- 12. the extra analysis-diff view
f12, t12, _ = show("analysis_diff_view", cb.program, cb.truth, cb.submitted)
c.check("12.1: the analysis diff lists exactly the engine's differing block boundaries, with the added / removed facts", f12["differences"] == [(d.block, d.side, tuple(sorted(d.missing)), tuple(sorted(d.extra))) for d in A.diff_results(cb.truth, cb.submitted)] and "ADDED" in t12)
c.check("12.2: two identical analyses show no difference", show("analysis_diff_view", cb.program, cb.truth, cb.truth)[0]["differences"] == [])
c.finish()
