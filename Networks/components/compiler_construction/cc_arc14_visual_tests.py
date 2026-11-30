"""Arc 14 VISUAL tests: every one of the eleven signature visuals returns the facts it displayed, and those facts are compared with the model (the machine, the generator and its provenance, the Arc 13 liveness, the
pipeline artifacts). Causality: changing an input (a policy, a register count, a defect, an edit to the IR) changes what the picture shows, in the way the model says it must.

Run via:
    python -m components.compiler_construction.cc_arc14_visual_tests
"""

from __future__ import annotations

from dataclasses import replace

from components.compiler_construction import cc_arc14_cases as CS
from components.compiler_construction import cc_arc14_codegen as CG
from components.compiler_construction import cc_arc14_fixtures as FX
from components.compiler_construction import cc_arc14_isa as ISA
from components.compiler_construction import cc_arc14_machine as MC
from components.compiler_construction import cc_arc14_mission_kit as mk
from components.compiler_construction import cc_arc14_pipeline as PL
from components.compiler_construction import cc_arc14_reference as R
from components.compiler_construction import cc_arc14_regalloc as RA
from components.compiler_construction import cc_arc14_visuals as V
from components.compiler_construction.cc_arc7_test_kit import Checker

c = Checker("arc14 visuals")
INST = "vis"


def ir_lines(p):
    return [x.text() for x in p.instructions]


# ---------------------------------------------------------------------------------------------------- 1. architecture map
a_calc = mk.art("a14_calc", optimize=False)
arch0 = V.forgecpu_architecture_map(INST)
arch1 = V.forgecpu_architecture_map(INST, a_calc.run.final)
c.check("V1: the architecture map lists the PC, the six registers R0-R5, the three memory regions, the output and the status; with no machine state every 'Now' is a dash", arch0["registers"] == ISA.REGISTERS and arch0["regions"] == ("F0.slotN", "F0.tempN", "F0.spillN")
        and len(arch0["rows"]) == 1 + 6 + 3 + 2 and all(r["Now"] == "-" for r in arch0["rows"]), "")
fin = a_calc.run.final
c.check("V1b: given a real machine state it shows that state: each register's value, the PC and the output are the machine's", all(r["Now"] == ("(not written yet)" if fin.reg(r["Place"]) is None else str(fin.reg(r["Place"]))) for r in arch1["rows"] if r["Place"] in ISA.REGISTERS)
        and next(r for r in arch1["rows"] if r["Place"] == "PC")["Now"] == str(fin.pc) and next(r for r in arch1["rows"] if r["Place"] == "output")["Now"] == ", ".join(fin.output_text()), "")

# ---------------------------------------------------------------------------------------------------- 2. translation ladder
g = a_calc.gen
lad = V.translation_ladder(INST, g)
p = a_calc.optimized
c.check("V2: the ladder has one row per ForgeIR instruction, and each row's ForgeASM is exactly the text of the target instructions whose provenance names that IR instruction", len(lad["rows"]) == len(p.instructions)
        and all(row["ForgeASM"] == (" ; ".join(g.items[q.aid].text() for q in g.prov if q.ir_index == k) or "(nothing emitted)") for k, row in enumerate(lad["rows"]) if p.instructions[k].kind != "LABEL"), "")
hid = V.translation_ladder(INST, g, reveal=False)
c.check("V2b: with reveal off the target text and the rules are hidden behind the prediction prompt (a prediction stage never leaks them)", all(r["ForgeASM"] == V.HIDDEN and r["Rule"] == V.HIDDEN for r in hid["rows"]) and hid["rules"] == (), "")
mem = mk.art("a14_calc", allocation=CG.MEMORY, optimize=False)
lad_m = V.translation_ladder(INST, mem.gen)
c.check("V2c: causality - the memory-only backend's ladder shows more target text for the same IR than the register backend's (the picture changes with the policy)", sum(len(r["ForgeASM"]) for r in lad_m["rows"]) > sum(len(r["ForgeASM"]) for r in lad["rows"]), "")

# ---------------------------------------------------------------------------------------------------- 3. target trace
tr = V.target_trace(INST, a_calc.run, selectable=False)
c.check("V3: the trace has one row per executed step, in order, with the instruction text of each event, the step numbers 1..n and the final status", len(tr["rows"]) == len(a_calc.run.events) and [r["Step"] for r in tr["rows"]] == list(range(1, len(a_calc.run.events) + 1))
        and all(r["Instruction"] == e.text for r, e in zip(tr["rows"], a_calc.run.events)) and tr["status"] == a_calc.run.final.status, "")
tr3 = V.target_trace(INST, a_calc.run, selectable=False, upto=3)
c.check("V3b: upto limits the trace to the first n steps", len(tr3["rows"]) == 3, "")
brz = mk.art("a14_two_paths", optimize=False)
trb = V.target_trace(INST, brz.run, selectable=False)
c.check("V3c: a branch row says which way the branch went (taken or not taken) and every non-branch row says '-'", {r["Branch"] for r in trb["rows"] if r["Instruction"].startswith("BRZ")} <= {"taken", "not taken"} and all(r["Branch"] == "-" for r in trb["rows"] if not r["Instruction"].startswith(("BRZ", "JMP"))), "")

# ---------------------------------------------------------------------------------------------------- 4. storage-to-operand map
a_sh = mk.art("a14_shadow_calc", allocation=CG.MEMORY, optimize=False)
sm = V.storage_operand_map(INST, a_sh.gen)
c.check("V4: the storage map shows every program variable with its real cell and every temporary with its real cell, and which instructions touch each", sm["symbol_cells"] == tuple(a_sh.optimized.symbol_cells) and sm["temp_cells"] == tuple(a_sh.optimized.temp_cells)
        and sum(1 for r in sm["rows"] if r["Kind"] == "program variable") == len(a_sh.optimized.symbol_cells) and all(r["Touched by"] for r in sm["rows"] if r["Kind"] == "program variable"), "")
smh = V.storage_operand_map(INST, a_sh.gen, reveal=False)
c.check("V4b: with reveal off the locations are hidden", all(r["Location"] == V.HIDDEN for r in smh["rows"] if r["Kind"] != "spill slot"), "")
p7 = mk.art("a14_pressure7")
sm7 = V.storage_operand_map(INST, p7.gen)
c.check("V4c: spill slots that the allocation really uses appear as their own rows (a program with a spill shows F0.spill0)", any(r["Kind"] == "spill slot" for r in sm7["rows"]) and not any(r["Kind"] == "spill slot" for r in V.storage_operand_map(INST, mem.gen)["rows"]), "")

# ---------------------------------------------------------------------------------------------------- 5. live-range timeline
lt = V.live_range_timeline(INST, a_calc.optimized)
ivs = {iv.value: iv for iv in lt["intervals"]}
dfn = {x.dest.name: k for k, x in enumerate(a_calc.optimized.instructions) if x.dest is not None}
last = {}
for k, x in enumerate(a_calc.optimized.instructions):
    for u in x.uses():
        last[u.name] = k
c.check("V5: every temporary's range starts at its definition and ends at its last use - re-derived by the reference from the IR text - and each bar is drawn exactly over that range", all((ivs[t].start, ivs[t].end) == (dfn[t], last.get(t, dfn[t])) for t in ivs)
        and all(row["Range"].count("█") == ivs[row["Value"]].end - ivs[row["Value"]].start + 1 for row in lt["rows"]), "")
c.check("V5b: every bar has the width of the IR (one cell per instruction position)", all(len(r["Range"]) == len(a_calc.optimized.instructions) for r in lt["rows"]), "")

# ---------------------------------------------------------------------------------------------------- 6. register-pressure radar
pr = V.register_pressure_radar(INST, p7.optimized)
ref = R.liveness(ir_lines(p7.optimized))
c.check("V6: the pressure at every instruction equals the reference's own backward liveness (the number of temporaries live after it) and the maximum is 7", [len(v) for _, v in pr["profile"]] == [len(s) for s in ref] and pr["max"] == 7, str(pr["max"]))
pr3 = V.register_pressure_radar(INST, p7.optimized, registers=3)
pr6 = V.register_pressure_radar(INST, p7.optimized, registers=6)
c.check("V6b: causality - lowering the register count raises the number of points over the limit (6 registers: fewer over than 3), and the over points are exactly those with more live values than registers", len(pr3["over"]) > len(pr6["over"]) > 0
        and pr6["over"] == tuple(i for i, v in pr6["profile"] if len(v) > 6), f"{len(pr3['over'])} {len(pr6['over'])}")
c.check("V6c: a program whose pressure fits shows no point over the limit", V.register_pressure_radar(INST, a_calc.optimized)["over"] == (), "")

# ---------------------------------------------------------------------------------------------------- 7. spill decision board
sb = V.spill_decision_board(INST, p7.gen)
c.check("V7: the board lists exactly the allocator's spill decisions (one row each) with the candidates and their next uses as the allocator saw them", len(sb["rows"]) == sum(1 for e in p7.gen.events if e.kind == "spill") == len(sb["events"]) and sb["spill_slots"] == p7.gen.spill_slots, "")
more = V.spill_decision_board(INST, mk.art("a14_pressure7", registers=3).gen)["spill_slots"]
c.check("V7b: causality - fewer registers never mean fewer spill slots (3 registers: at least as many as 6) and a program that fits shows an empty board", more >= sb["spill_slots"] and V.spill_decision_board(INST, a_calc.gen)["rows"] == [], f"{more} {sb['spill_slots']}")

# ---------------------------------------------------------------------------------------------------- 8. control-flow lowering map
tp = mk.art("a14_two_paths", optimize=False)
cf = V.control_flow_lowering_map(INST, tp.gen)
cfg = CG.cfg_of(tp.optimized)
asm = tp.gen.asm()
c.check("V8: the map shows every IR block with its real range, and every BRZ and JMP of the listing with its target label's real position", len(cf["blocks"]) == len(cfg.blocks) and len(cf["branches"]) == sum(1 for i in asm.instrs if i.op in ("BRZ", "JMP"))
        and all(f"position {asm.label_map()[b['Meaning'].split('continue at ')[1].split(' (')[0]]})" in b["Meaning"] for b in cf["branches"] if "continue at" in b["Meaning"] and "if " not in b["Meaning"]), "")
c.check("V8b: a straight-line program has one block and no branch row", len(V.control_flow_lowering_map(INST, a_calc.gen)["branches"]) == 0 and len(V.control_flow_lowering_map(INST, a_calc.gen)["blocks"]) == 1, "")

# ---------------------------------------------------------------------------------------------------- 9. assembly listing annotator
an = V.assembly_listing_annotator(INST, g, selectable=False)
instr_aids = g.instr_aids()
c.check("V9: the annotator has one row per target instruction; each row's IR parent, rule and block are the provenance record's", len(an["rows"]) == len(instr_aids) and all(r["From IR"] == ("-" if g.prov[a].ir_index is None else g.prov[a].ir_index) and r["Rule"] == g.prov[a].rule
        and r["ForgeASM"] == g.items[a].text() for r, a in zip(an["rows"], instr_aids)), "")
bad = CG.generate(p, CG.BackendPolicy(defects=(CG.D_SWAP_NONCOMMUTATIVE,)))
an_bad = V.assembly_listing_annotator(INST, bad, selectable=False)
c.check("V9b: causality - a generator with swapped operands changes the annotated listing (some row's ForgeASM differs) while the provenance of every row is unchanged", [r["ForgeASM"] for r in an_bad["rows"]] != [r["ForgeASM"] for r in an["rows"]] and [r["From IR"] for r in an_bad["rows"]] == [r["From IR"] for r in an["rows"]], "")

# ---------------------------------------------------------------------------------------------------- 10. pipeline explorer
fa = mk.art("a14_final")
pe = V.pipeline_explorer(INST, fa, selectable=False)
c.check("V10: the explorer's fingerprints are the artifact chain's, every stage of a fresh build is CURRENT and the execution row shows the equivalence verdict", pe["fingerprints"] == fa.fps() and pe["stale"] == () and all(r["Status"] == "CURRENT" for r in pe["rows"][:-1]) and pe["rows"][-1]["Status"] == "EQUIVALENT", "")
new = PR_from = __import__("components.compiler_construction.cc_arc11_program", fromlist=["x"]).from_lines([x.text() for x in fa.baseline.instructions][:-1] + ["CONST t99, 1", "PRINT t99"])
st = V.pipeline_explorer(INST, PL.with_new_ir(fa, new), selectable=False)
c.check("V10b: causality - after the IR is edited the explorer reports the optimized IR STALE (and names it), exactly the artifact the chain check reports", st["stale"] == ("optimized IR",) and next(r for r in st["rows"] if r["Stage"] == "Optimized ForgeIR")["Status"] == "STALE", str(st["stale"]))

# ---------------------------------------------------------------------------------------------------- 11. rescue dossier
dos = V.rescue_dossier(INST, {"Expected behavior": "5", "First divergence": "x"})
c.check("V11: the dossier has nine sections; the ones not yet reached say so and the filled ones are listed", len(dos["rows"]) == 9 and dos["filled"] == ("Expected behavior", "First divergence") and sum(1 for r in dos["rows"] if r["Entry"] == "(not reached yet)") == 7, "")

# ---------------------------------------------------------------------------------------------------- 12. the visuals draw from the real engines (no typed-in facts)
import inspect  # noqa: E402
src = inspect.getsource(V)
c.check("V12: the visuals module reads the machine, the generator, the liveness and the pipeline (no hand-typed program facts): it imports them and contains no literal listing", all(m in src for m in ("cc_arc14_codegen", "cc_arc14_machine", "cc_arc14_regalloc", "cc_arc14_pipeline")) and "LI R0," not in src, "")

c.finish()
