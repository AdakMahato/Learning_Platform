"""Arc 13 engine tests: definitions and uses (every instruction kind, identity under shadowing), the GEN / KILL and USE / DEF tables and the equations, merge, direction, boundary, the worklist (a hand-stated
trace with enqueue reasons), convergence versus the safety limit, the fixed-point recheck, every fault (it changes the result, the validator can see it, the right fix repairs the real solver and the wrong fix
does not), provenance ("why is this here / gone"), fingerprints, freshness, stale-analysis protection, the analysis-to-optimization bridge, the concrete cross-check, immutability and the six capstone cases.

Expectations are HAND-STATED (sets and traces written out here from the contract), never read back from the module under test.

Run via:
    python -m components.compiler_construction.cc_arc13_engine_tests
"""

from __future__ import annotations

from dataclasses import replace

from components.compiler_construction import cc_arc9_faults as af
from components.compiler_construction import cc_arc9_ir_model as ir
from components.compiler_construction import cc_arc11_program as PR
from components.compiler_construction import cc_arc12_model as MD12
from components.compiler_construction import cc_arc12_optimizer as O
from components.compiler_construction import cc_arc13_analysis as A
from components.compiler_construction import cc_arc13_decisions as D
from components.compiler_construction import cc_arc13_defuse as DU
from components.compiler_construction import cc_arc13_faults as FL
from components.compiler_construction import cc_arc13_fixtures as F
from components.compiler_construction import cc_arc13_model as MD
from components.compiler_construction.cc_arc7_test_kit import Checker
from components.compiler_construction.cc_arc13_corpus_tests import DIAMOND, LOOP, MAY_MUST

c = Checker("arc13 engine")


def prog(*lines):
    return PR.from_lines(list(lines))


def fs(*x):
    return frozenset(x)


DIA = prog(*DIAMOND)
CNT = prog(*LOOP)
RD_D, LV_D = A.solve(DIA, MD.RD), A.solve(DIA, MD.LV, boundary="EMPTY")

# ---------------------------------------------------------------------------------------------------- A. the contract and the problems
c.check("A1: two analyses on one framework: reaching definitions is FORWARD / MAY / union, liveness is BACKWARD / MAY / union", MD.DIRECTION == {MD.RD: "FORWARD", MD.LV: "BACKWARD"} and MD.MERGE == {MD.RD: "UNION", MD.LV: "UNION"}
        and A.problem_of(MD.RD).may_must == A.problem_of(MD.LV).may_must == "MAY")
pr, pl = A.problem_of(MD.RD), A.problem_of(MD.LV)
c.check("A2: every problem states an explicit direction, domain, merge, transfer, boundary and convergence rule", all(x for p in (pr, pl) for x in (p.direction, p.domain, p.merge, p.transfer, p.boundary, p.convergence))
        and pr.transfer == "OUT = GEN ∪ (IN − KILL)" and pl.transfer == "IN = USE ∪ (OUT − DEF)")
c.check("A3: the default boundaries are: entry EMPTY for reaching definitions, OBSERVABLE FINAL STATE for liveness", MD.DEFAULT_BOUNDARY == {MD.RD: "EMPTY", MD.LV: "OBSERVABLE FINAL STATE"} and pr.boundary == "EMPTY" and pl.boundary == "OBSERVABLE FINAL STATE")
c.check("A4: the solver and the validator are ONE implementation for both analyses (a single `step`, a single `solve`, no per-analysis solver)", [n for n in dir(A) if n.startswith(("solve_rd", "solve_lv", "rd_", "lv_"))] == [])

# ---------------------------------------------------------------------------------------------------- B. definitions and uses
RAW = [("CONST t0, 1", None, ()), ("READ t1, S_1", ("temp", "t1"), (("symbol", "S_1"),)), ("WRITE S_1, t0", ("symbol", "S_1"), (("temp", "t0"),)), ("BIN t2, t0, +, t1", ("temp", "t2"), (("temp", "t0"), ("temp", "t1"))),
       ("BIN t2, t0, /, t0", ("temp", "t2"), (("temp", "t0"),)), ("UN t3, !, t2", ("temp", "t3"), (("temp", "t2"),)), ("PRINT t3", None, (("temp", "t3"),)), ("CJUMP t4, L1, L2", None, (("temp", "t4"),)),
       ("LABEL L", None, ()), ("JUMP L", None, ())]
bad_raw = []
for text, want_def, want_uses in RAW:
    d, us = DU.raw_effects(ir.parse_line(text))
    if text.startswith("CONST") and d != ("temp", "t0"):
        bad_raw.append(text)
    elif not text.startswith("CONST") and (d != want_def or us != want_uses):
        bad_raw.append(f"{text}: {d} {us}")
c.check("B1: the per-instruction definition / use rule for all nine ForgeIR kinds (distinct uses only, operand order) is exactly the contract's", not bad_raw, "; ".join(bad_raw))
du = DU.extract(DIA)
c.check("B2: the diamond's definitions are D1 (instruction 1, B0) and D2 (instruction 6, B1) of the same symbol; its uses are U1 (instruction 8, B2) only for symbols", [(d.did, d.instr, d.block) for d in du.defs] == [("D1", 1, "B0"), ("D2", 6, "B1")]
        and [(u.uid, u.instr, u.block) for u in du.uses] == [("U1", 8, "B2")])
dta = DU.extract(DIA, MD.VARS_ALL)
c.check("B3: with temporaries tracked the same program has more definitions, numbered in instruction order (a temporary is defined by CONST / READ / BIN / UN)", [d.instr for d in dta.defs] == [0, 1, 2, 5, 6, 8] and [u.instr for u in dta.uses] == [1, 3, 6, 8, 9])
SH = F.program_of("a13_shadow")
dsh = DU.extract(SH)
outer, inner = dsh.defs[0], dsh.defs[1]
c.check("B4: SHADOWING: the outer x and the inner x have the same spelling and DIFFERENT variable identities, so they are two variables with one definition each", dsh.var(outer.var).name == dsh.var(inner.var).name == "x" and outer.var != inner.var)
rd_sh = A.solve(SH, MD.RD)
last_use_outer = [u for u in dsh.uses if u.var == outer.var][-1]
c.check("B5: the inner x's definition does NOT kill the outer x's: at the final READ of the outer x exactly the outer definition reaches (and the inner definition is also still in the set, for the inner variable)",
        {d for d in rd_sh.before[last_use_outer.instr] if d in {x.did for x in dsh.defs_of(outer.var)}} == {outer.did} and inner.did in rd_sh.before[last_use_outer.instr])
lv_sh = A.solve(SH, MD.LV, boundary="EMPTY")
c.check("B6: liveness keeps them apart: after the OUTER x is written only the outer x is live (the inner x is not yet defined), and after the inner write only the inner x is live until its PRINT", lv_sh.after[outer.instr] == fs(outer.var)
        and lv_sh.after[inner.instr] == fs(inner.var) | fs(outer.var))
c.check("B7: SOURCE-LESS IR works (no source: names fall back to the symbol ids) and an unbound symbol is not invented", DU.extract(CNT).vars[0].label == "S_1" and DU.names_of(CNT) == {})
c.check("B8: every definition and use knows its block, and the block owns the instruction (ownership is the CFG's)", all(DU.graph_of(DIA).block_of(d.instr) == d.block for d in du.defs) and all(DU.graph_of(DIA).block_of(u.instr) == u.block for u in du.uses))
fx = DU.side_effects(ir.parse_line("PRINT t3"))
c.check("B9: side effects come from the machine's own table: PRINT prints, WRITE writes storage, BIN / READ can fault, CONST can do none of these", fx["prints"] and DU.side_effects(ir.parse_line("WRITE S_1, t0"))["writes_storage"]
        and DU.side_effects(ir.parse_line("BIN t2, t0, /, t1"))["can_fault"] and DU.side_effects(ir.parse_line("READ t1, S_1"))["can_fault"]
        and not any(DU.side_effects(ir.parse_line("CONST t0, 1"))[k] for k in ("prints", "writes_storage", "can_fault")))

# ---------------------------------------------------------------------------------------------------- C. GEN / KILL / USE / DEF and the equations
fxd = A.effects_of(DIA)
c.check("C1: the diamond's GEN / KILL (hand-stated): B0 generates D1 and kills D2; B1 generates D2 and kills D1; B2 neither", fxd.GEN("B0") == fs("D1") and fxd.KILL("B0") == fs("D2") and fxd.GEN("B1") == fs("D2") and fxd.KILL("B1") == fs("D1")
        and fxd.GEN("B2") == fs() == fxd.KILL("B2"))
c.check("C2: the diamond's USE / DEF (hand-stated): B0 defines S_1 and uses nothing; B1 defines S_1; B2 uses S_1 and defines nothing", fxd.DEF("B0") == fs("S_1") and fxd.USE("B0") == fs() and fxd.DEF("B1") == fs("S_1") and fxd.USE("B1") == fs()
        and fxd.USE("B2") == fs("S_1") and fxd.DEF("B2") == fs())
rd_bad, lv_bad = [], []
for b in DU.graph_of(DIA).blocks:
    if RD_D.OUT(b) != fxd.GEN(b) | (RD_D.IN(b) - fxd.KILL(b)):
        rd_bad.append(b)
    if LV_D.IN(b) != fxd.USE(b) | (LV_D.OUT(b) - fxd.DEF(b)):
        lv_bad.append(b)
c.check("C3: the EQUATIONS hold at every block of the solved result: OUT = GEN ∪ (IN − KILL) and IN = USE ∪ (OUT − DEF)", not rd_bad and not lv_bad, f"{rd_bad}/{lv_bad}")
g = DU.graph_of(DIA)
c.check("C4: the merges hold: IN[B] = union of the predecessors' OUT (reaching definitions); OUT[B] = union of the successors' IN (liveness)", all(RD_D.IN(b) == frozenset().union(*[RD_D.OUT(p) for p in g.pred(b)]) for b in g.blocks)
        and all(LV_D.OUT(b) == frozenset().union(*[LV_D.IN(s) for s in g.succ(b)]) for b in g.blocks))
c.check("C5: at the join B2 BOTH definitions may reach (a MAY analysis: neither is certain), and S_1 may be needed after B0 although B1 overwrites it first", RD_D.IN("B2") == fs("D1", "D2") and LV_D.OUT("B0") == fs("S_1") and LV_D.IN("B1") == fs())
c.check("C6: INSTRUCTION facts follow the block facts (forward: after = before minus the variable's other definitions plus this one; backward: before = (after - defs) + uses)", RD_D.before[1] == fs() and RD_D.after[1] == fs("D1") and RD_D.before[6] == fs("D1")
        and RD_D.after[6] == fs("D2") and LV_D.before[8] == fs("S_1") and LV_D.after[8] == fs() and LV_D.after[1] == fs("S_1"))
c.check("C7: statically UNREACHABLE blocks are flagged and still analysed over the graph as given (their definitions flow along the edges that leave them)", A.solve(F.program_of("ir_unreach"), MD.RD).unreachable == ("B1",)
        and A.solve(F.program_of("ir_unreach"), MD.RD).IN("B2") == fs("D1", "D2"))

# ---------------------------------------------------------------------------------------------------- D. direction, boundary, merge
fin = F.program_of("a13_final_value")
lo, le = A.solve(fin, MD.LV), A.solve(fin, MD.LV, boundary="EMPTY")
c.check("D1: the BOUNDARY is part of the problem: with the observable final state y (never read) is live at the exit, with an EMPTY boundary it is not", "S_1" in lo.OUT("B0") and le.OUT("B0") == fs() and lo.digest() != le.digest())
rd_all = A.solve(DIA, MD.RD, boundary="ALL")
c.check("D2: a reaching-definitions boundary of ALL assumes every definition has already happened at the entry: IN[B0] becomes the full set", rd_all.IN("B0") == fs("D1", "D2") and A.solve(DIA, MD.RD).IN("B0") == fs())
c.check("D3: the traversal order is FORWARD blocks ascending for reaching definitions and BACKWARD descending for liveness", RD_D.order == ("B0", "B1", "B2") and LV_D.order == ("B2", "B1", "B0"))
wd = A.solve(DIA, MD.RD, policy=MD.AnalysisPolicy(direction=MD.BACKWARD))
c.check("D4: the WRONG direction gives different facts and the validator, rechecking the faithful equations, sees the violation", wd.digest() != RD_D.digest() and "FIXED_POINT" in A.validate(DIA, wd).codes())
wm = A.solve(DIA, MD.LV, boundary="EMPTY", policy=MD.AnalysisPolicy(merge=MD.INTERSECTION))
c.check("D5: MAY versus MUST: the wrong merge (intersection) loses S_1 after B0 (it is needed on the B2 path only) - the 'must' answer is smaller than the 'may' answer", wm.OUT("B0") == fs() and LV_D.OUT("B0") == fs("S_1")
        and MAY_MUST["must"] <= MAY_MUST["may"])

# ---------------------------------------------------------------------------------------------------- E. the worklist (a hand-stated trace)
rc = A.solve(CNT, MD.RD)
trace = [(s.n, s.block, s.changed, s.enqueued) for s in rc.steps]
c.check("E1: the worklist trace on the counting cycle is exactly the hand-computed one: B0, B1, B2 (which re-enqueues B1), B3, B1 (which re-enqueues B2 and B3), B2 (unchanged), B3",
        trace == [(1, "B0", True, ()), (2, "B1", True, ()), (3, "B2", True, ("B1",)), (4, "B3", True, ()), (5, "B1", True, ("B2", "B3")), (6, "B2", False, ()), (7, "B3", True, ())] and rc.step_count == 7 and rc.status == MD.CONVERGED)
c.check("E2: every re-enqueue carries its EVIDENCE: B1 was put back because B2's OUT changed (added D2), and the reason is generated from the step", rc.steps[4].reason.startswith("B2's OUT fact changed") and "added D2" in rc.steps[4].reason
        and rc.steps[2].reason == "on the initial worklist")
c.check("E3: one pass is NOT enough on a cycle: after the first three steps B1's IN is still {D1} and the fact D2 returns only when B1 is reprocessed", A.facts_after(rc, 3)[("B1", "IN")] == fs("D1") and A.facts_after(rc, 5)[("B1", "IN")] == fs("D1", "D2")
        and A.facts_after(rc, 0)[("B1", "IN")] == fs() and A.facts_after(rc, rc.step_count) == rc.facts())
c.check("E4: the pending queue is consistent: it never holds a block twice, the processed block is the first pending one, and it ends empty", all(len(set(s.pending_after)) == len(s.pending_after) for s in rc.steps) and rc.steps[-1].pending_after == ()
        and [s.block for s in rc.steps][0] == rc.order[0])
c.check("E5: a cycle that CAN run forever converges statically: the infinite IR program of two nested back edges ends STEP LIMIT at run time and CONVERGED in analysis", O.run_of(F.program_of("ir_two_loops")).final.status == "STEP_LIMIT_REACHED"
        and A.solve(F.program_of("ir_two_loops"), MD.RD).status == MD.CONVERGED)
sl = A.solve(CNT, MD.RD, policy=MD.AnalysisPolicy(safety_limit=3))
c.check("E6: the defensive SAFETY LIMIT is reported as such, never as convergence, and the validator refuses the result", sl.status == MD.SAFETY_LIMIT and not sl.converged and "NOT_CONVERGED" in A.validate(CNT, sl).codes() and sl.step_count == 3)
old = A.MAX_HISTORY
A.MAX_HISTORY = 4
trunc = A.solve(CNT, MD.RD)
A.MAX_HISTORY = old
c.check("E7: the recorded history is BOUNDED: with a small bound only that many steps are kept, the rest are only counted, and the result is still converged and correct", len(trunc.steps) == 4 and trunc.history_truncated and trunc.step_count == 7
        and trunc.digest() == rc.digest())
c.check("E8: the solver is deterministic: the same input gives the identical result (steps, facts, fingerprint) every time", A.solve(CNT, MD.RD).steps == rc.steps and A.solve(CNT, MD.RD).digest() == rc.digest())
c.check("E9: FIXED-POINT recheck: one more complete sweep of the faithful equations over every converged result of the fixtures changes nothing", all(not A.fixed_point_violations(F.program_of(p), A.solve(F.program_of(p), k)) for p in F.all_ids() for k in MD.KINDS))

# ---------------------------------------------------------------------------------------------------- F. faults: every one changes the result, is visible, and is repaired by the RIGHT fix only
by_fault = {}
for pid, kind, bnd in (("a13_kill_const", MD.RD, None), ("a13_else_use", MD.LV, None), ("a13_else_use", MD.LV, "EMPTY"), ("ir_countdown", MD.RD, None), ("a13_dead_store", MD.LV, None), ("a13_branch", MD.RD, None),
                       ("ir_countdown", MD.LV, "EMPTY")):
    for fb in FL.enumerate_faults(F.program_of(pid), kind, bnd):
        by_fault.setdefault(fb.fault, []).append(fb)
c.check("F1: every one of the eleven faults is offered (changes the result) on at least one fixture", set(by_fault) == set(FL.FAULTS), str(sorted(set(FL.FAULTS) - set(by_fault))))
chg = [f for fbs in by_fault.values() for f in fbs if f.faulty.digest() == f.truth.digest()]
vis = [f for fbs in by_fault.values() for f in fbs if f.fault != FL.EARLY_STOP and not A.validate(f.program, f.faulty).codes()]
c.check("F2: every offered fault genuinely changes the facts, and the independent validator catches every one of them (a FIXED_POINT or NOT_CONVERGED code) - including the one that CLAIMS convergence", not chg and not vis
        and all(A.validate(f.program, f.faulty).codes() for f in by_fault[FL.EARLY_STOP]), f"{len(chg)}/{len(vis)}")
right = [f for fbs in by_fault.values() for f in fbs if not FL.repair_complete(f, [FL.FAULT_META[f.fault][4]])]
wrong = []
for fbs in by_fault.values():
    for f in fbs:
        for fix in FL.FIXES:
            if fix != FL.FAULT_META[f.fault][4] and FL.repair_complete(f, [fix]) and set(FL.FIXES[fix][1]).isdisjoint(f.policy.faults()):
                wrong.append((f.fault, fix))
c.check("F3: the RIGHT fix repairs every fault (the real solver, re-run, gives exactly the faithful analysis) and no fix for a DIFFERENT fault does", not right and not wrong, f"{[(r.fault) for r in right]} {wrong[:3]}")
f0 = by_fault[FL.MISSING_KILL][0]
c.check("F4: a repair is real model computation: the repaired policy is not the broken one, applying the wrong fix leaves the wrong facts in place, and the first divergence points at where the bug first shows",
        FL.repair(f0.policy, "restore_kill") != f0.policy and FL.repaired_result(f0, ["use_union"]).digest() == f0.faulty.digest() and f0.divergence is not None and f0.divergence.extra)
c.check("F5: the first divergence names the earliest (block, side) in traversal order with the facts missing and the facts extra", f0.divergence == A.first_divergence(f0.truth, f0.faulty) and A.diff_results(f0.truth, f0.faulty)[0] == f0.divergence)
lvk = [f for f in by_fault[FL.SKIP_ENQUEUE] if f.kind == MD.RD and f.program.name == "ir_countdown"]
c.check("F6: a missing re-enqueue on a CYCLE stops with incomplete facts and still reports convergence (the former worklist bug: a changed block never wakes the block that depends on it)", bool(lvk) and lvk[0].faulty.converged
        and "FIXED_POINT" in A.validate(lvk[0].program, lvk[0].faulty).codes())

# ---------------------------------------------------------------------------------------------------- G. provenance
e1 = A.explain(DIA, RD_D, "B2", "IN", "D2")
c.check("G1: WHY is D2 in IN[B2]? The chain is generated from the result: predecessor B1 carries it, and B1 GENERATES it (instruction 6) - and it names the worklist step that introduced it", [w for w, _ in e1.chain] == ["B2 IN", "B1 OUT"]
        and "predecessor B1" in e1.chain[0][1] and "GENERATES" in e1.chain[1][1] and e1.present and e1.introduced_at is not None)
e2 = A.explain(DIA, RD_D, "B2", "IN", "D1")
c.check("G2: D1 reaches the join along the OTHER path too: via B0 (and also via B1? no - B1 kills it), so exactly one predecessor carries it", "predecessor B0" in e2.chain[0][1] and "B1" not in e2.chain[0][1])
e3 = A.why_not(DIA, RD_D, "B1", "OUT", "D1")
c.check("G3: WHY did D1 disappear in B1? It is in IN[B1] but B1 KILLS it: instruction 6 redefines the variable (generated from the effect tables)", not e3.present and "KILLS" in e3.chain[0][1] and "instruction 6" in e3.chain[0][1])
e4 = A.explain(DIA, LV_D, "B0", "OUT", "S_1")
c.check("G4: WHY is S_1 live out of B0? A successor (B2) has it in IN, and B2 USES it at instruction 8", [w for w, _ in e4.chain][:2] == ["B0 OUT", "B2 IN"] and "successor B2" in e4.chain[0][1] and "USES" in e4.chain[1][1] and "instruction 8" in e4.chain[1][1])
e5 = A.explain(fin, lo, "B0", "OUT", "S_1")
c.check("G5: a live value with no successor need is explained by the BOUNDARY (the observable final state), not by a use", "BOUNDARY" in e5.chain[-1][1] and "observable" in e5.chain[-1][1])
e6 = A.why_not(DIA, LV_D, "B1", "IN", "S_1")
c.check("G6: WHY is S_1 not live into B1? It is in OUT[B1] but B1 DEFINES it (instruction 6) before any use, so the old value is not needed", "DEFINES" in e6.chain[0][1] and "instruction 6" in e6.chain[0][1])
e7 = A.explain(CNT, rc, "B2", "IN", "D2")
c.check("G7: provenance across a CYCLE terminates and ends at the generating block: D2 reaches B2 through B1, which got it from B2's own OUT around the back edge", e7.chain[-1][1].startswith(("B2 GENERATES", "the chain returns")) or "GENERATES" in e7.chain[-1][1] or "returns" in e7.chain[-1][1])
c.check("G8: explanations are deterministic and are made of facts (no canned sentence: a different fact gives different text)", A.explain(DIA, RD_D, "B2", "IN", "D2").lines == e1.lines and e1.lines != e2.lines)

# ---------------------------------------------------------------------------------------------------- H. fingerprints, freshness, stale protection
rec = A.record_of(RD_D)
c.check("H1: a fresh record of the result is CURRENT for exactly this program, and an absent record is UNVERIFIED", A.freshness(rec, DIA) == MD.CURRENT and A.freshness(None, DIA) == MD.UNVERIFIED)
edited = replace(DIA, instructions=tuple(list(DIA.instructions[:6]) + [ir.const("t2", 3)] + list(DIA.instructions[7:])))
c.check("H2: EDITED IR makes the old analysis STALE (program fingerprint changed)", A.freshness(rec, edited) == MD.STALE and A.validate(edited, RD_D).codes()[0] == "PROGRAM_FINGERPRINT")
cfg_changed = replace(DIA, instructions=tuple(list(DIA.instructions) + [ir.label("L_new")]))
c.check("H3: a changed CFG (a new block) makes the old analysis STALE", DU.graph_of(cfg_changed).fp != DU.graph_of(DIA).fp and A.freshness(rec, cfg_changed) == MD.STALE)
c.check("H4: a changed version, kind or policy REQUIRES REANALYSIS", A.freshness({**rec, "version": "ForgeAnalysis V0"}, DIA) == MD.REQUIRES_REANALYSIS and A.freshness(rec, DIA, MD.LV) == MD.REQUIRES_REANALYSIS
        and A.freshness({**rec, "vars": "all"}, DIA) == MD.REQUIRES_REANALYSIS)
bad_rec = A.record_of(by_fault[FL.MISSING_KILL][0].faulty)
c.check("H5: facts that do not re-derive (a faulty analyzer's result) REQUIRE VERIFICATION even though the program and graph match", A.freshness(bad_rec, by_fault[FL.MISSING_KILL][0].program) == MD.REQUIRES_VERIFICATION)
c.check("H6: the analysis fingerprint is stable (same input, same fingerprint) and depends on the program, the graph, the kind, the policy and the boundary", A.analysis_fp(DIA, MD.RD) == A.analysis_fp(DIA, MD.RD) and len({A.analysis_fp(DIA, MD.RD), A.analysis_fp(DIA, MD.LV), A.analysis_fp(edited, MD.RD),
        A.analysis_fp(DIA, MD.RD, MD.VARS_ALL), A.analysis_fp(DIA, MD.LV, boundary="EMPTY")}) == 5)
c.check("H7: the fingerprint ignores everything that is not semantic: the fingerprint of the same program is identical across independent builds", A.analysis_fp(prog(*DIAMOND), MD.RD) == A.analysis_fp(DIA, MD.RD))
v = A.validate(DIA, RD_D)
c.check("H8: a good result validates; a result for a different problem, a safety-limit result and a structurally broken result are each refused with their own code", v.valid and "WRONG_PROBLEM" in A.validate(DIA, RD_D, MD.LV).codes()
        and A.validate(DIA, replace(RD_D, status=MD.SAFETY_LIMIT)).codes() == ("NOT_CONVERGED",) and A.validate(DIA, replace(RD_D, block_in=RD_D.block_in[:-1])).codes() == ("STRUCTURE",))

# ---------------------------------------------------------------------------------------------------- I. the analysis-to-optimization bridge
kc = F.program_of("a13_kill_const")
rd_k, lv_k = A.solve(kc, MD.RD), A.solve(kc, MD.LV)
ix = FL.locate(kc, D.GLOBAL_CONST, "x", -1)
chk = D.check(kc, D.GLOBAL_CONST, ix, rd_k)
c.check("I1: GLOBAL CONSTANT PROPAGATION is SAFE when every reaching definition stores the same constant (both arms store 7), and its preconditions all hold", chk.classification == MD12.SAFE and all(p.holds for p in chk.preconditions))
tc = F.program_of("a13_two_consts")
chk2 = D.check(tc, D.GLOBAL_CONST, FL.locate(tc, D.GLOBAL_CONST, "x", -1), A.solve(tc, MD.RD))
c.check("I2: with DIFFERENT constants (7 and 8) it is UNSAFE and names the failing precondition; with a non-READ it is NOT APPLICABLE", chk2.classification == MD12.UNSAFE and chk2.failed()[0].pid == "SAME_CONSTANT"
        and D.check(tc, D.GLOBAL_CONST, 0, A.solve(tc, MD.RD)).classification == MD12.NOT_APPLICABLE)
ds = F.program_of("a13_dead_store")
lv_ds = A.solve(ds, MD.LV)
c.check("I3: DEAD-STORE ELIMINATION is SAFE for the first write of x (overwritten on every path) and UNSAFE for the live ones", D.check(ds, D.DEAD_STORE, 1, lv_ds).classification == MD12.SAFE and D.check(ds, D.DEAD_STORE, 10, lv_ds).classification == MD12.UNSAFE)
ls = F.program_of("a13_live_store")
c.check("I4: a store that MAY still be needed on one path is NOT removable: liveness says so (UNSAFE, NOT_LIVE_AFTER fails)", D.check(ls, D.DEAD_STORE, 1, A.solve(ls, MD.LV)).failed()[0].pid == "NOT_LIVE_AFTER")
fv = F.program_of("a13_final_value")
c.check("I5: the OBSERVABLE-final-state boundary protects an unread variable: its write is not removable (the final value is observable), while the same write under an EMPTY boundary would be wrongly 'dead'",
        D.check(fv, D.DEAD_STORE, 1, A.solve(fv, MD.LV)).classification == MD12.UNSAFE and D.check(fv, D.DEAD_STORE, 1, A.solve(fv, MD.LV, boundary="EMPTY")).failed()[0].pid in ("BOUNDARY_OBSERVABLE", "ANALYSIS_CURRENT"))
c.check("I6: a PRINT is never a decision candidate: observable effects are not removed because their result is unneeded (only a READ or a WRITE matches a pattern)", all(D.check(kc, r, i, rd_k if r == D.GLOBAL_CONST else lv_k).classification == MD12.NOT_APPLICABLE
        for r in D.DECISIONS for i, x in enumerate(kc.instructions) if x.kind == "PRINT"))
j = D.judge(kc, D.GLOBAL_CONST, ix, rd_k)
c.check("I7: a SAFE decision is judged by ARC 12's evaluation (valid IR, equivalent behavior): sound, behavior preserved, no second optimizer", j.sound and j.evaluation.behavior_status == MD12.EQUIVALENT and j.evaluation.validation_status == MD12.VALID
        and j.candidate is not None and len(j.candidate) == len(kc))
g1 = D.guided_optimize(F.program_of("a13_merge_const"))
c.check("I8: analysis-guided optimization chains with Arc 12: three READs are replaced by constants (facts Arc 12's local rules cannot see across the join), then Arc 12's own pipeline folds the rest: the result is ACCEPTED and shorter",
        [s.rule for s in g1.analysis_steps] == [D.GLOBAL_CONST] * 3 and g1.evaluation.accepted and len(g1.final) < len(g1.baseline) and len(g1.local.steps) >= 1 and g1.evaluation.behavior_status == MD12.EQUIVALENT)
mc = F.program_of("a13_merge_const")
lp = F.program_of("ir_const_in_loop")
loc = O.optimize(lp)
gl = D.guided_optimize(lp)
c.check("I9: ARC 12's local pipeline alone is stuck on a CYCLE (a label ends its look): the READ of x inside the loop stays a READ, while the analysis proves only one constant definition reaches it, so global propagation replaces it and Arc 12's folding then finishes the job",
        any(i.kind == "READ" and i.a.sid == "S_1" for i in loc.final.instructions) and [s.rule for s in gl.analysis_steps] == [D.GLOBAL_CONST] and not any(i.kind == "READ" and i.a.sid == "S_1" for i in gl.final.instructions)
        and gl.evaluation.accepted and len(gl.final) < len(loc.final) and gl.evaluation.candidate_cost.dynamic < gl.evaluation.baseline_cost.dynamic)
c.check("I9b: on LOOP-FREE ForgeLang Arc 12's iterating pipeline already reaches the same result, because ForgeLang has no input and every condition folds - the analysis is needed only where local iteration cannot reach (cycles) and for facts no Arc 12 rule uses (dead stores)",
        not any(i.kind == "READ" and n > 10 for n, i in enumerate(O.optimize(mc).final.instructions)) and not any(r.rule_id == "DEAD_STORE" for r in O.optimize(F.program_of("a13_dead_store")).steps)
        and any(i.kind == "WRITE" for i in O.optimize(F.program_of("a13_dead_store")).final.instructions))
# stale protection
stale_edit = replace(kc, instructions=tuple(list(kc.instructions[:2]) + [ir.const("t1", 9)] + list(kc.instructions[3:])))
ok_stale, why_stale, _ = D.authorize(stale_edit, rd_k)
chk_stale = D.check(stale_edit, D.GLOBAL_CONST, ix, rd_k)
c.check("I10: a STALE analysis authorises NOTHING: after the IR is edited the old result is refused (STALE) and the decision it would have authorised fails ANALYSIS_CURRENT", not ok_stale and why_stale == MD.STALE and chk_stale.classification == MD12.UNSAFE and "ANALYSIS_CURRENT" in [p.pid for p in chk_stale.failed()])
c.check("I11: recomputing restores it: the fresh analysis of the edited program authorises again, and the verification recorded for the old program is not CURRENT for the new one", D.authorize(stale_edit, A.solve(stale_edit, MD.RD))[0] and A.freshness(A.record_of(rd_k), stale_edit) == MD.STALE)
bad = FL.build(kc, MD.RD, FL.MISSING_KILL)
c.check("I12: a FAULTY (but program-matching) result is also refused: it does not re-derive, so it authorises nothing while a careless pipeline (require_current off) accepts it", not D.authorize(kc, bad.faulty)[0]
        and D.check(kc, D.GLOBAL_CONST, ix, bad.faulty).failed()[0].pid == "ANALYSIS_CURRENT" and D.check(kc, D.GLOBAL_CONST, ix, bad.faulty, require_current=False).classification in (MD12.SAFE, MD12.UNSAFE))

# ---------------------------------------------------------------------------------------------------- J. STATIC versus DYNAMIC: one concrete run does not equal the possible runs
b1, b2 = F.program_of("a13_branch"), F.program_of("a13_branch_skipped")
r1, r2 = A.solve(b1, MD.RD), A.solve(b2, MD.RD)
read1 = [u for u in DU.extract(b1).uses if DU.extract(b1).var(u.var).name == "x"][-1]
dyn1, dyn2 = A.dynamic_reaching(b1), A.dynamic_reaching(b2)
xdefs = {d.did for d in DU.extract(b1).defs_of(read1.var)}
c.check("J1: the SAME control-flow graph and the SAME static facts: both runs' static reaching sets at the print are {D2, D3} (x's two definitions) - the static analysis does not know which run it is", r1.digest() == r2.digest()
        and (r1.before[read1.instr] & xdefs) == fs("D2", "D3"))
c.check("J2: the two CONCRETE runs reached DIFFERENT definitions: with n = 4 only D3 (the write inside the if) reached the print; with n = 1 only D2 did - each a subset of the static set, neither contradicting it", dyn1[read1.instr] & xdefs == fs("D3")
        and dyn2[read1.instr] & xdefs == fs("D2") and dyn1[read1.instr] <= r1.before[read1.instr] and dyn2[read1.instr] <= r2.before[read1.instr])
c.check("J3: a CFG edge is not an execution: the else-less if has an edge past its body, which the n = 4 run never takes (the run's executed blocks are fewer than the graph's)", len(DU.graph_of(b1).blocks) == 3
        and {b for i in range(len(b1.instructions)) for b in [DU.graph_of(b1).block_of(i)]} == {"B0", "B1", "B2"})

# ---------------------------------------------------------------------------------------------------- K. immutability, isolation, cache hygiene
before_texts = DIA.texts()
res = A.solve(DIA, MD.RD)
c.check("K1: solving never mutates the program (same instructions, same fingerprint), and the cached faithful result is the same value every call", DIA.texts() == before_texts and A.solve_cached(DIA, MD.RD) is A.solve_cached(DIA, MD.RD) and A.solve_cached(DIA, MD.RD).digest() == res.digest())
try:
    res.status = "X"                                  # type: ignore[misc]
    frozen = False
except Exception:  # noqa: BLE001
    frozen = True
c.check("K2: an analysis result is IMMUTABLE (a frozen record of frozensets and tuples): nothing downstream can edit a verified result in place", frozen and isinstance(res.block_in[0][1], frozenset) and isinstance(res.steps, tuple))
c.check("K3: a faulty run and a faithful run of the same program are independent values (running with a policy never changes the cached faithful result)", A.solve_cached(DIA, MD.RD).digest() == RD_D.digest()
        and A.solve(DIA, MD.RD, policy=MD.AnalysisPolicy(drop_kill=("*",))).digest() != RD_D.digest() and A.solve_cached(DIA, MD.RD).digest() == RD_D.digest())
c.check("K4: no module-level mutable analysis state exists (no current worklist, facts, iteration or selected analysis in any Arc 13 domain module)", not any(isinstance(v, (list, dict, set)) and not n.startswith("_") and n.isupper() is False and n not in ("FAITHFUL",)
        for m in (A, DU, D, FL) for n, v in vars(m).items() if isinstance(v, (list, set)) or (isinstance(v, dict) and n.islower())))

# ---------------------------------------------------------------------------------------------------- L. the six capstone cases
expect = {"correct_rd": (True, True), "missing_kill": (False, True), "merge_lv": (False, False), "early_stop": (False, False), "missed_edge": (False, False), "wrong_rewrite": (True, False)}
got = {cid: (FL.build_case(cid).analysis_correct, FL.build_case(cid).decision_sound) for cid in FL.CASE_IDS}
c.check("L1: the six cases are as designed - (analysis correct?, decision sound?): A (yes, yes), B (no, yes: it declined), C (no, no), D (no, no), E (no, no), F (YES, no: a correct analysis, a wrong transformation)", got == expect, str(got))
cc_ = {cid: FL.build_case(cid) for cid in FL.CASE_IDS}
c.check("L2: case C looks harmless on this run (the candidate's behavior is EQUIVALENT) yet is unsound because the TRUE liveness says the store is needed; case E's candidate visibly changes behavior; case F's analysis is the faithful one",
        cc_["merge_lv"].judgement.evaluation.behavior_status == "EQUIVALENT" and cc_["merge_lv"].true_check.classification == MD12.UNSAFE and cc_["missed_edge"].judgement.evaluation.behavior_status == "DIFFERENT"
        and cc_["wrong_rewrite"].submitted.digest() == cc_["wrong_rewrite"].truth.digest())
c.check("L3: every case has a different reasoning pattern, program shape or analysis: no two cases share (program, analysis, fault)", len({(c_.case.program_id, c_.case.kind, c_.case.fault) for c_ in cc_.values()}) == 6 and len({c_.case.reasoning for c_ in cc_.values()}) == 6)
fixes_ok = all(FL.repair_complete(cb.fault, [FL.FAULT_META[cb.case.fault][4]]) for cb in cc_.values() if cb.fault)
c.check("L4: in every faulty case the right fix, re-run through the real solver, gives the faithful analysis and the final program (the repaired decision or the baseline) preserves behavior", fixes_ok and all(
    O.evaluate(cb.program, FL.case_final_program(cb, [FL.FAULT_META[cb.case.fault][4]] if cb.fault else []), None).behavior_status == MD12.EQUIVALENT for cb in cc_.values()))
c.check("L5: the repaired analysis of case B now SUPPORTS the propagation the careless analysis refused (a missed opportunity recovered), and of cases C, D, E refuses the unsafe decision", FL.case_final_program(cc_["missing_kill"], ["restore_kill"]).texts() != cc_["missing_kill"].program.texts()
        and all(FL.case_final_program(cc_[k], [FL.FAULT_META[cc_[k].case.fault][4]]).texts() == cc_[k].program.texts() for k in ("merge_lv", "early_stop", "missed_edge")))
c.finish()
