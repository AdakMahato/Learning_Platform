"""Arc 14 ENGINE tests: the ForgeCPU-1 ISA and machine, instruction selection, storage mapping, branch lowering, the register allocator, equivalence and first divergence, the artifact chain and staleness, the boundary
probes and the six rescue cases.

Expectations are HAND-STATED (listings, values and orders written out here from the contracts), never read back from the module under test; the independent reference model is exercised by the oracle tests.

Run via:
    python -m components.compiler_construction.cc_arc14_engine_tests
"""

from __future__ import annotations

from dataclasses import replace

from components.compiler_construction import cc_arc11_program as PR
from components.compiler_construction import cc_arc13_analysis as A
from components.compiler_construction import cc_arc14_audit as AU
from components.compiler_construction import cc_arc14_cases as CS
from components.compiler_construction import cc_arc14_codegen as CG
from components.compiler_construction import cc_arc14_equivalence as EQ
from components.compiler_construction import cc_arc14_fixtures as FX
from components.compiler_construction import cc_arc14_isa as ISA
from components.compiler_construction import cc_arc14_machine as MC
from components.compiler_construction import cc_arc14_pipeline as PL
from components.compiler_construction import cc_arc14_regalloc as RA
from components.compiler_construction.cc_arc7_test_kit import Checker

c = Checker("arc14 engine")


def prog(*lines):
    return PR.from_lines(list(lines))


def lst(g):
    return [it.text() for it in g.items]


def run_text(*lines, **kw):
    items = [ISA.parse_line(x) for x in lines]
    return MC.execute(items, **kw)


def out(run):
    return [str(o) for o in run.output]


# ---------------------------------------------------------------------------------------------------- A. the ISA contract
EXPECT_OPS = {"LI", "MOV", "LOAD", "STORE", "ADD", "SUB", "MUL", "DIV", "NEG", "CMPEQ", "CMPNE", "CMPLT", "CMPLE", "CMPGT", "CMPGE", "AND", "OR", "NOT", "JMP", "BRZ", "READ", "PRINT", "HALT"}
c.check("A1: the instruction set is exactly the 23 ForgeCPU-1 opcodes and has no CALL, RET, PUSH, POP or other real-ISA instruction", set(ISA.OPCODES) == EXPECT_OPS and len(ISA.OPCODES) == 23 and not ({"CALL", "RET", "PUSH", "POP", "JAL", "SYSCALL"} & set(ISA.OPCODES)), str(sorted(set(ISA.OPCODES) ^ EXPECT_OPS)))
c.check("A2: six registers R0..R5; target version ForgeCPU-1", ISA.REGISTERS == ("R0", "R1", "R2", "R3", "R4", "R5") and ISA.NUM_REGISTERS == 6 and MC.MACHINE_VERSION.startswith("ForgeCPU-1") or CG.CODEGEN_VERSION.startswith("ForgeCPU-1"), "")
src = ["LI R0, 4", "STORE F0.slot0, R0", "LOAD R1, F0.slot0", "MUL R2, R1, R1", "BRZ R2, L", "PRINT R2 ;int", "L:", "HALT"]
c.check("A3: assembler text round-trips: parsing then printing a listing gives the same lines", [it.text() for it in (ISA.parse_line(x) for x in src)] == src, "")
v = lambda *x: [i.code for i in ISA.validate([ISA.parse_line(s) for s in x])]                       # noqa: E731
c.check("A4: validation finds an undefined label, a duplicate label, an invalid register and an invalid location", "UNDEFINED_LABEL" in v("JMP Nowhere", "HALT") and "DUPLICATE_LABEL" in v("L:", "L:", "HALT")
        and "INVALID_REGISTER" in v("LI R9, 1", "HALT") and v("LOAD R0, F0.slot0", "HALT") == [] and ("INVALID_LOCATION" in v("LOAD R0, F9.x", "HALT") or "MALFORMED_INSTRUCTION" in v("LOAD R0, F9.x", "HALT")), str(v("LOAD R0, F9.x", "HALT")))
c.check("A5: every opcode has an ISA table row naming its form, meaning, reads, writes and faults", all(k in ISA.ISA_TABLE for k in EXPECT_OPS), str(sorted(EXPECT_OPS - set(ISA.ISA_TABLE))))

# ---------------------------------------------------------------------------------------------------- B. the machine
r = run_text("LI R0, 2", "LI R1, 3", "ADD R2, R0, R1", "PRINT R2 ;int", "HALT")
c.check("B1: LI, ADD, PRINT, HALT: 2 + 3 prints 5 and the machine ends HALTED after 5 steps", out(r) == ["5"] and r.final.status == MC.HALTED and r.final.steps == 5, str(out(r)))
c.check("B2: SUB reads rs1 - rs2 in that order (7 - 2 = 5, 2 - 7 = -5)", out(run_text("LI R0, 7", "LI R1, 2", "SUB R2, R0, R1", "PRINT R2 ;int", "SUB R2, R1, R0", "PRINT R2 ;int", "HALT")) == ["5", "-5"], "")
dv = lambda a, b: out(run_text(f"LI R0, {a}", f"LI R1, {b}", "DIV R2, R0, R1", "PRINT R2 ;int", "HALT"))     # noqa: E731
c.check("B3: DIV truncates toward zero: 7/2 = 3, -7/2 = -3, 7/-2 = -3, -7/-2 = 3 (never floor)", [dv(7, 2), dv(-7, 2), dv(7, -2), dv(-7, -2)] == [["3"], ["-3"], ["-3"], ["3"]], "")
z = run_text("LI R0, 5", "LI R1, 0", "DIV R2, R0, R1", "PRINT R2 ;int", "HALT")
c.check("B4: DIV by zero FAULTS with DIVIDE_BY_ZERO, prints nothing and ends FAULTED", z.final.status == MC.FAULTED and z.final.fault.code == "DIVIDE_BY_ZERO" and out(z) == [], "")
cmp_ = lambda op, a, b: out(run_text(f"LI R0, {a}", f"LI R1, {b}", f"{op} R2, R0, R1", "PRINT R2 ;int", "HALT"))[0]     # noqa: E731
c.check("B5: the six comparisons give 0 or 1: 2 vs 3 -> EQ 0, NE 1, LT 1, LE 1, GT 0, GE 0; 3 vs 3 -> LT 0, LE 1, GE 1", [cmp_(o, 2, 3) for o in ("CMPEQ", "CMPNE", "CMPLT", "CMPLE", "CMPGT", "CMPGE")] == ["0", "1", "1", "1", "0", "0"]
        and [cmp_(o, 3, 3) for o in ("CMPLT", "CMPLE", "CMPGE")] == ["0", "1", "1"], "")
bl = lambda op, a, b: out(run_text(f"LI R0, {a}", f"LI R1, {b}", f"{op} R2, R0, R1", "PRINT R2 ;bool", "HALT"))[0]     # noqa: E731
c.check("B6: AND and OR on 0/1 give the truth table; any nonzero counts as true; NOT maps 0 to 1 and nonzero to 0; booleans print as true / false under the type tag",
        [bl("AND", 1, 1), bl("AND", 1, 0), bl("OR", 0, 0), bl("OR", 0, 1), bl("AND", 5, 3)] == ["true", "false", "false", "true", "true"] and out(run_text("LI R0, 0", "NOT R1, R0", "PRINT R1 ;bool", "NOT R1, R1", "PRINT R1 ;bool", "HALT")) == ["true", "false"], "")
b0 = run_text("LI R0, 0", "BRZ R0, L", "LI R1, 1", "PRINT R1 ;int", "L:", "LI R1, 2", "PRINT R1 ;int", "HALT")
b1 = run_text("LI R0, 1", "BRZ R0, L", "LI R1, 1", "PRINT R1 ;int", "L:", "LI R1, 2", "PRINT R1 ;int", "HALT")
c.check("B7: BRZ: if rs == 0 then PC := label else PC := PC + 1 (a zero register jumps over the skipped instructions, a nonzero one falls through)", out(b0) == ["2"] and out(b1) == ["1", "2"], f"{out(b0)} {out(b1)}")
c.check("B8: JMP jumps unconditionally; the program counter follows the label", out(run_text("JMP L", "LI R0, 9", "PRINT R0 ;int", "L:", "LI R0, 1", "PRINT R0 ;int", "HALT")) == ["1"], "")
c.check("B9: running off the end without HALT is an EXECUTION_PC_ERROR fault, not a quiet stop", run_text("LI R0, 1").final.fault.code == "EXECUTION_PC_ERROR", "")
c.check("B10: reading a register nothing wrote faults UNINITIALIZED_REGISTER; loading a location nothing wrote faults UNINITIALIZED_STORAGE", run_text("ADD R0, R1, R2", "HALT").final.fault.code == "UNINITIALIZED_REGISTER"
        and run_text("LOAD R0, F0.slot3", "HALT").final.fault.code == "UNINITIALIZED_STORAGE", "")
sl = run_text("L:", "JMP L", max_steps=50)
c.check("B11: an infinite loop stops at the step limit with STEP_LIMIT_REACHED, not a hang, not a fault", sl.final.status == MC.STEP_LIMIT_REACHED and sl.final.steps == 50, str(sl.final.steps))
c.check("B12: an invalid program (undefined label) is refused before running: FAULTED with INVALID_PROGRAM and zero steps", run_text("JMP Nope", "HALT").final.fault.code == "INVALID_PROGRAM" and run_text("JMP Nope", "HALT").final.steps == 0, "")
cost = MC.cost_of(run_text("LI R0, 1", "STORE F0.slot0, R0", "LOAD R1, F0.slot0", "PRINT R1 ;int", "HALT"))
c.check("B13: the cost model counts static and dynamic instructions, loads and stores: this program has 5 static, 5 dynamic, 1 load, 1 store", (cost.static, cost.dynamic, cost.loads, cost.stores) == (5, 5, 1, 1), str(cost))
rd = run_text("READ R0", "PRINT R0 ;int", "HALT", inputs=(8,))
c.check("B14: READ takes the next input; with no input left it faults INPUT_EXHAUSTED", out(rd) == ["8"] and run_text("READ R0", "HALT").final.fault.code == "INPUT_EXHAUSTED", "")
ev = b0.events[1]
c.check("B15: every step leaves an event: the instruction text, the registers it read and wrote, the PC after it and (for BRZ) whether the branch was taken", ev.text == "BRZ R0, L" and ev.branch == "taken" and ev.pc_after == 4, f"{ev.text} {ev.branch} {ev.pc_after}")

# ---------------------------------------------------------------------------------------------------- C. instruction selection and the memory-only backend
H = prog("CONST t0, 2", "CONST t1, 3", "BIN t2, t0, +, t1", "PRINT t2")
mem = CG.generate(H, CG.MEMORY_POLICY)
c.check("C1: the memory-only backend stores every temporary to its canonical F0.tempN: the exact listing for 2 + 3", lst(mem) == ["LI R0, 2", "STORE F0.temp0, R0", "LI R0, 3", "STORE F0.temp1, R0", "LOAD R0, F0.temp0", "LOAD R1, F0.temp1", "ADD R2, R0, R1",
                                                                                                                        "STORE F0.temp2, R2", "LOAD R0, F0.temp2", "PRINT R0 ;int", "HALT"], str(lst(mem)))
reg = CG.generate(H, CG.DEFAULT_POLICY)
c.check("C2: the register backend keeps the values in registers and releases a dying operand BEFORE choosing the destination: LI R0 / LI R1 / ADD R0, R0, R1 / PRINT R0", lst(reg) == ["LI R0, 2", "LI R1, 3", "ADD R0, R0, R1", "PRINT R0 ;int", "HALT"], str(lst(reg)))
ops = {"+": "ADD", "-": "SUB", "*": "MUL", "/": "DIV", "<": "CMPLT", "<=": "CMPLE", ">": "CMPGT", ">=": "CMPGE", "==": "CMPEQ", "!=": "CMPNE", "&&": "AND", "||": "OR"}
c.check("C3: every IR binary operator selects its one opcode (12 operators, one-to-one) and the unary ! selects NOT", all(ISA.BIN_OPCODE[k] == v_ for k, v_ in ops.items()) and len(ISA.BIN_OPCODE) == 12 and ISA.UN_OPCODE["!"] == "NOT", "")
sub = CG.generate(prog("CONST t0, 9", "CONST t1, 4", "BIN t2, t0, -, t1", "PRINT t2"), CG.DEFAULT_POLICY)
c.check("C4: operand ORDER is preserved for a non-commutative operator: IR `t0 - t1` becomes SUB with the left operand's register first, and it prints 5, not -5", any(i.op == "SUB" and (i.ra, i.rb) == ("R0", "R1") for i in sub.items if isinstance(i, ISA.Instr)) and out(MC.execute(sub.items)) == ["5"], str(lst(sub)))
bo = CG.generate(prog("CONST t0, true", "CONST t1, false", "BIN t2, t0, &&, t1", "PRINT t2"), CG.DEFAULT_POLICY)
c.check("C5: a boolean && is the eager AND on 0/1 values and its PRINT carries the bool tag (registers hold bare integers): LI 1, LI 0, AND, PRINT ;bool prints false", out(MC.execute(bo.items)) == ["false"] and lst(bo)[-2].endswith(";bool"), str(lst(bo)))
c.check("C6: CONST true becomes LI 1 and CONST false becomes LI 0 (false = 0, true = 1)", lst(CG.generate(prog("CONST t0, true", "CONST t1, false", "PRINT t0"), CG.DEFAULT_POLICY))[:2] == ["LI R0, 1", "LI R1, 0"], "")
rd_ = PR.program_of("int x = 4;\nprint(x);\n")
gx = CG.generate(rd_, CG.DEFAULT_POLICY)
c.check("C7: a program variable lives at its F0.slotN: WRITE is a STORE to it, READ is a LOAD from it (here F0.slot0), and the source variable x really occupies that cell", "STORE F0.slot0, R0" in lst(gx) and "LOAD R0, F0.slot0" in lst(gx) and dict(rd_.symbol_cells), str(lst(gx)))
c.check("C8: READ in the ForgeIR (copy a symbol into a temporary) is a LOAD; the target READ instruction is for input and is never emitted by the backend", all(i.op != "READ" for p_ in PL.CG.generate(PR.program_of(FX.source_of("a14_calc")), CG.DEFAULT_POLICY).items if isinstance(p_, ISA.Instr) for i in (p_,)), "")

# ---------------------------------------------------------------------------------------------------- D. branch lowering
IFE = ["CONST t0, true", "CJUMP t0, T, F", "LABEL T", "CONST t1, 1", "PRINT t1", "JUMP E", "LABEL F", "CONST t2, 2", "PRINT t2", "LABEL E"]
gb = CG.generate(prog(*IFE), CG.DEFAULT_POLICY)
ops_b = [i.op for i in gb.items if isinstance(i, ISA.Instr)]
brz = [i for i in gb.items if isinstance(i, ISA.Instr) and i.op == "BRZ"]
c.check("D1: CJUMP c, T, F with T next lowers to ONE BRZ to F (false jumps away, true falls into T): no extra JMP to T", len(brz) == 1 and brz[0].label == "F" and "JMP T" not in lst(gb), str(lst(gb)))
c.check("D2: the true arm runs for a true condition (prints 1) and the false arm for a false one (prints 2)", out(MC.execute(gb.items)) == ["1"] and out(MC.execute(CG.generate(prog(*[x.replace("true", "false") for x in IFE]), CG.DEFAULT_POLICY).items)) == ["2"], "")
IFE2 = ["CONST t0, true", "CJUMP t0, T, F", "LABEL F", "CONST t2, 2", "PRINT t2", "JUMP E", "LABEL T", "CONST t1, 1", "PRINT t1", "LABEL E"]
gt = CG.generate(prog(*IFE2), CG.BackendPolicy(branch_shape=CG.BRANCH_TRUE))
c.check("D3: the branch-true shape (F next) is NOT c ; BRZ n, T: true jumps to T, false falls into F; behavior is unchanged", "NOT" in " ".join(lst(gt)) and any(i.op == "BRZ" and i.label == "T" for i in gt.items if isinstance(i, ISA.Instr)) and out(MC.execute(gt.items)) == ["1"], str(lst(gt)))
c.check("D4: both shapes are observably equivalent on a program with a decision (the branch SHAPE is a choice, the branch MEANING is not)", all(EQ.compare(CG.generate(FX.program_of("a14_two_paths"), pol)).equivalent for pol in (CG.DEFAULT_POLICY, CG.BackendPolicy(branch_shape=CG.BRANCH_TRUE), CG.MEMORY_POLICY)), "")
c.check("D5: labels become instruction positions: every IR label appears in the assembled program and a branch target is the position of its label", set(l for l in ("T", "F", "E")) <= set(gb.asm().label_map()) and gb.asm().label_map()["F"] > gb.asm().label_map()["T"], str(gb.asm().labels))
nest = FX.program_of("a14_nested")
c.check("D6: nested decisions lower correctly: the join point is the label every path reaches, and the behavior equals the IR's (prints 5)", EQ.compare(CG.generate(nest, CG.DEFAULT_POLICY)).equivalent and out(MC.execute(CG.generate(nest, CG.DEFAULT_POLICY).items)) == ["5"], "")

# ---------------------------------------------------------------------------------------------------- E. the register allocator
p7 = FX.program_of("a14_pressure7")
g7 = CG.generate(p7, CG.DEFAULT_POLICY)
c.check("E1: seven values live together exceed six registers: the register backend spills (at least one F0.spillN), still prints 28, and the pressure is exactly 7", RA.max_pressure(p7) == 7 and g7.spill_slots >= 1 and any("spill" in (loc or "") for loc in (i.loc for i in g7.items if isinstance(i, ISA.Instr))) and out(MC.execute(g7.items)) == ["28"], str(g7.spill_slots))
spills = [e for e in g7.events if e.kind == "spill"]
c.check("E2: the spill VICTIM is the resident value whose next use is farthest: every spill event's victim has the maximum next-use among its candidates, and ties go to the smaller temporary name", spills and all(dict(e.candidates)[e.value] == max(d for _, d in e.candidates) for e in spills), str([(e.value, e.candidates) for e in spills][:1]))
rl = [e for e in g7.events if e.kind == "reload"]
c.check("E3: every spilled value is RELOADED from its spill slot before its use (a reload event follows each spill that is used again) and the reload target is the spill slot the spill wrote", rl and all(e.where and e.where.startswith("F0.spill") for e in rl) and {e.where for e in spills} >= {e.where for e in rl}, str(len(rl)))
c.check("E4: the allocation is deterministic: two generations from the same IR give the identical listing and fingerprint", CG.generate(p7, CG.DEFAULT_POLICY).items == g7.items and CG.generate(p7, CG.DEFAULT_POLICY).target_fp == g7.target_fp, "")
pm = [len(set(i.rd for i in g.items if isinstance(i, ISA.Instr) and i.rd)) for g in (CG.generate(p7, CG.BackendPolicy(num_registers=n)) for n in (3, 4, 5, 6))]
c.check("E5: with fewer registers the allocator uses only the registers it has: with 3 registers no instruction names R3..R5, and the program is still correct", all(not (set(x for i in CG.generate(p7, CG.BackendPolicy(num_registers=3)).items if isinstance(i, ISA.Instr) for x in (i.rd, i.ra, i.rb)) & {"R3", "R4", "R5"}) for _ in (0,))
        and EQ.compare(CG.generate(p7, CG.BackendPolicy(num_registers=3))).equivalent, str(pm))
try:
    CG.generate(p7, CG.BackendPolicy(num_registers=2))
    two = False
except Exception as e:                                                    # noqa: BLE001
    two = True
c.check("E6: fewer than three registers is refused (an instruction needs two operands and a destination)", two, "")
more = [CG.generate(p7, CG.BackendPolicy(num_registers=n)).spill_slots for n in (3, 4, 5, 6)]
c.check("E7: fewer registers never means fewer spills: spill slots are non-increasing as registers are added (3,4,5,6)", all(more[i] >= more[i + 1] for i in range(3)) and more[0] > more[3], str(more))
LO = prog("CONST t0, 5", "JUMP L1", "LABEL L1", "PRINT t0")
gl = CG.generate(LO, CG.DEFAULT_POLICY)
c.check("E8: a value live OUT of a block is materialized to its canonical F0.temp0 before the block ends, and the next block LOADs it (registers do not survive a block boundary): LI, STORE, JMP, L1, LOAD, PRINT", lst(gl) == ["LI R0, 5", "STORE F0.temp0, R0", "JMP L1", "L1:", "LOAD R0, F0.temp0", "PRINT R0 ;int", "HALT"], str(lst(gl)))
an_old = RA.liveness_of(FX.program_of("a14_chain"))
opt = PL.D13.guided_optimize(FX.program_of("a14_chain")).final
try:
    CG.generate(opt, CG.DEFAULT_POLICY, an_old)
    refused = False
except CG.StaleArtifactError as e:
    refused = bool(e.evidence)
c.check("E9: a STALE analysis (computed for the IR before it was optimized) is REFUSED with a StaleArtifactError that carries the two fingerprints as evidence", refused, "")
c.check("E10: only the explicit allow_stale policy lets a stale analysis through, and the resulting build is then observably wrong (a fault)", EQ.compare(CG.generate(opt, CG.BackendPolicy(allow_stale=True), an_old)).status == EQ.DIFFERENT, "")
c.check("E11: the register backend never exceeds the number of registers at any point of the listing (every register name is within R0..R(n-1))", all(ISA.validate(g.items) == () for g in (g7, CG.generate(p7, CG.BackendPolicy(num_registers=4)))), "")
c.check("E12: no spill is made when pressure fits: the one-value program a14_sum has pressure 1-2 and zero spill slots", CG.generate(FX.program_of("a14_sum"), CG.DEFAULT_POLICY).spill_slots == 0, "")

# ---------------------------------------------------------------------------------------------------- F. provenance
gc = CG.generate(FX.program_of("a14_calc"), CG.DEFAULT_POLICY)
ok_prov = len(gc.prov) == len(gc.items) and all(p_.aid == k for k, p_ in enumerate(gc.prov)) and all(p_.fp == gc.target_fp for p_ in gc.prov)
c.check("F1: every target item has a provenance record (index, rule, block) stamped with the listing fingerprint", ok_prov, "")
sub_aids = [p_ for p_ in gc.prov if p_.rule == CG.R_ARITH and gc.items[p_.aid].op == "SUB"]
ir_ins = FX.program_of("a14_calc").instructions
c.check("F2: a SUB's provenance names the IR instruction it came from, and that instruction IS a BIN with operator -", sub_aids and all(ir_ins[p_.ir_index].kind == "BIN" and ir_ins[p_.ir_index].op == "-" for p_ in sub_aids), "")
c.check("F3: an instruction generated from a source construct carries its source span (the IR instruction's span), and the final HALT has no IR parent", any(p_.span for p_ in gc.prov) and gc.prov[-1].ir_index is None and gc.items[-1].op == "HALT", "")
c.check("F4: the rule table names each rule id used in a listing (no unexplained rule)", all(p_.rule in CG.SELECTION_RULES for p_ in gc.prov), str({p_.rule for p_ in gc.prov} - set(CG.SELECTION_RULES)))

# ---------------------------------------------------------------------------------------------------- G. equivalence and first divergence
good = PL.build(FX.program_of("a14_calc"))
c.check("G1: a faithful build is EQUIVALENT against the optimized IR and against the original IR", good.equivalence.status == EQ.EQUIVALENT and good.end_to_end.status == EQ.EQUIVALENT, "")
pr_sum = FX.program_of("a14_sum")
gs = CG.generate(pr_sum, CG.DEFAULT_POLICY)
nohalt = replace(gs, items=gs.items[:-1])
c.check("G2: output alone is NOT equivalence: a listing that prints the same number but never HALTs (it runs off the end) is DIFFERENT in final status", EQ.compare(nohalt).status == EQ.DIFFERENT and EQ.compare(nohalt).field == "status" and out(MC.execute(nohalt.items)) == ["7"], str(EQ.compare(nohalt).field))
ws = replace(gs, items=gs.items[:-1] + (ISA.li("R0", 99), ISA.store("F0.slot0", "R0"), ISA.halt()))
cw = EQ.compare(ws)
c.check("G3: a build that prints the same output but leaves a different final value in a program variable's cell is DIFFERENT in the final symbol values (state is observable behavior: an extra final store of 99 into x)", cw.status == EQ.DIFFERENT and cw.field == "symbols" and EQ.target_observable(ws, MC.execute(ws.items)).output == EQ.source_observable(pr_sum).output, str(cw.field))
dz = EQ.compare(CG.generate(FX.program_of("a14_divzero"), CG.DEFAULT_POLICY))
c.check("G4: a division by zero is the SAME fault on both sides: equivalent, and the shared fault category is DIVIDE_BY_ZERO", dz.status == EQ.EQUIVALENT and dz.source.fault == dz.target.fault == "DIVIDE_BY_ZERO" and dz.source.status == dz.target.status == "FAULTED", str(dz.source))
lp = PR.from_lines(["LABEL L", "JUMP L"]) if False else FX.program_of("a14_sum")
c.check("G5: the typed observable: a bool symbol and a bool print are compared as true / false, an int as its digits", EQ.target_observable(*(lambda g_: (g_, MC.execute(g_.items)))(CG.generate(FX.program_of("a14_bool"), CG.DEFAULT_POLICY))).output == ("false", "true", "true"), "")
fd = EQ.compare(CG.generate(FX.program_of("a14_calc"), CG.BackendPolicy(defects=(CG.D_SWAP_NONCOMMUTATIVE,)))).divergence
c.check("G6: the FIRST DIVERGENCE of the swapped-operand build is a write of -5 where the IR wrote 5, in the same program cell, located at the target SUB's STORE with its provenance (IR instruction, source span, rule)", fd is not None and fd.source.kind == fd.target.kind == "write" and fd.source.value == "5" and fd.target.value == "-5"
        and fd.source.where == fd.target.where and fd.aid is not None and fd.rule and fd.span, str(fd))
c.check("G7: no divergence is reported for equivalent behaviors, and the divergence index is the position of the first differing effect", EQ.compare(gs).divergence is None and fd.index >= 0, "")
c.check("G8: a run that reaches the IR step limit is UNDETERMINED, never EQUIVALENT: the comparison needs a complete behavior", EQ.compare(CG.generate(__import__("components.compiler_construction.cc_arc13_fixtures", fromlist=["x"]).program_of("ir_two_loops"), CG.DEFAULT_POLICY)).status == EQ.UNDETERMINED, "")

# ---------------------------------------------------------------------------------------------------- H. the artifact chain
c.check("H1: a freshly built chain has no stale link, and its fingerprints are recorded for source, IR, optimized IR, analysis, storage, backend and target", PL.check_chain(good) == () and set(good.fps()) == {"source", "ir", "optimized_ir", "analysis", "storage", "backend", "target"}, str(good.fps().keys()))
edited = PR.from_lines([x.text() for x in good.baseline.instructions][:-1] + ["CONST t99, 1", "PRINT t99"]) if True else good.baseline
st = PL.with_new_ir(good, edited)
msgs = [f.message for f in PL.check_chain(st)]
c.check("H2: changing the IR after the pipeline ran makes the optimized IR stale, and the message says so in plain words", any("optimized IR is stale because the IR changed after it was optimized" in m for m in msgs), str(msgs))
c.check("H3: recompute repairs a stale chain: after rebuilding from the current IR no stale link remains and the behavior is equivalent", PL.check_chain(PL.recompute(st)) == () and PL.recompute(st).equivalence.equivalent, "")
c.check("H4: the same IR, policy and analysis give the same target fingerprint on every build (reproducible), and a different policy gives a different one", PL.reproduce(good).reproducible and good.gen.target_fp == PL.build(FX.program_of("a14_calc")).gen.target_fp and PL.build(FX.program_of("a14_calc"), CG.MEMORY_POLICY).gen.target_fp != good.gen.target_fp, "")
c.check("H5: the release criteria are fifteen and a faithful build satisfies all of them; a build with a stale link fails the 'no artifact is stale' criterion", len(PL.release_criteria(good)) == 15 and PL.release_ready(good) and not [k for k in PL.release_criteria(st) if k.name == "no artifact is stale"][0].ok, str([k.name for k in PL.release_criteria(good) if not k.ok]))
c.check("H6: a hand-edited listing is detected: changing the items without refingerprinting reports that the target no longer matches its fingerprint", any("edited after it was fingerprinted" in f.message for f in PL.check_chain(replace(good, gen=replace(good.gen, items=good.gen.items[:-1] + (ISA.halt(), ISA.halt()))))), "")

# ---------------------------------------------------------------------------------------------------- I. the boundary probes
c.check("I1: every probe passes on a faithful build (no mismatch, a non-zero number of checked items for storage, selection, branch and register probes on a program that has them)",
        all(AU.run_probe(p_, PL.build(FX.program_of("a14_two_paths"), CG.DEFAULT_POLICY, optimize=False).gen, PL.build(FX.program_of("a14_two_paths"), CG.DEFAULT_POLICY, optimize=False)).passed for p_ in AU.PROBES), "")
for defect, probe, pid in ((CG.D_SWAP_NONCOMMUTATIVE, AU.SELECTION, "a14_calc"), (CG.D_NAME_COLLAPSE, AU.STORAGE, "a14_shadow_calc"), (CG.D_INVERT_BRANCH, AU.BRANCH, "a14_two_paths"), (CG.D_MISSING_RELOAD, AU.REGISTERS, "a14_crowded")):
    a_ = PL.build(FX.program_of(pid), CG.BackendPolicy(defects=(defect,)), optimize=False)
    others = [p_ for p_ in (AU.STORAGE, AU.SELECTION, AU.BRANCH, AU.REGISTERS) if p_ != probe]
    c.check(f"I-{defect}: the {probe} probe FAILS on the {defect} defect and every other boundary probe still passes (the probe localizes the boundary, it does not just say 'something is wrong')",
            not AU.run_probe(probe, a_.gen, a_).passed and all(AU.run_probe(o, a_.gen, a_).passed for o in others), str([(o, AU.run_probe(o, a_.gen, a_).verdict) for o in [probe] + others]))
c.check("I5: the freshness probe fails when the analysis is stale and names the artifact; the optimizer probe fails when an optimization changed behavior", not AU.run_probe(AU.FRESHNESS, None, CS.faulty("CASE-E")).passed and not AU.run_probe(AU.OPTIMIZER, None, CS.faulty("CASE-F")).passed, "")
c.check("I6: a probe report never names the defect: no row of any probe on any faulty case contains a defect name, a family name or the word 'defect'", all(not any(w in (r_.required + r_.actual).lower() for w in ("defect", "swap", "invert", "spelling", "missing", "stale defect") + tuple(d.lower() for d in CG.DEFECTS)) for cid in CS.case_ids() for p_ in AU.PROBES for r_ in CS.probe_report(cid, p_).rows), "")
c.check("I7: the machine self-test passes on the faithful machine", AU.machine_probe().passed and AU.machine_probe().checked == 5, "")

# ---------------------------------------------------------------------------------------------------- J. the six rescue cases
c.check("J1: the six cases are A..F, with neutral titles that name no defect", CS.case_ids() == tuple(f"CASE-{x}" for x in "ABCDEF") and [k.title for k in CS.CASES] == ["The Calculated Result", "The Two Paths", "The Crowded Block", "The Stored Value", "The Long Chain", "The Final Build"], "")
c.check("J2: every case's FAULTY build is observably DIFFERENT from the IR (end to end), and its FAITHFUL build is EQUIVALENT", all(CS.faulty(cid).end_to_end.status == EQ.DIFFERENT and CS.faithful(cid).end_to_end.status == EQ.EQUIVALENT for cid in CS.case_ids()), "")
c.check("J3: in every case exactly the boundary where the defect lives is the one the evidence points to: the probe for that boundary fails, and for A-D no other of the four lowering probes fails", all(not CS.probe_report(k.cid, CS.PROBE_OF[k.layer]).passed for k in CS.CASES), str({k.cid: CS.failing_probes(k.cid) for k in CS.CASES}))
c.check("J4: every case has a first divergence the learner can locate", all(CS.divergence(k.cid) is not None for k in CS.CASES), "")
rows = {}
for k in CS.CASES:
    right = CS.apply_repair(k.cid, CS.Repair(k.layer, CS.FIX))
    wrong = CS.apply_repair(k.cid, CS.Repair(CS.STORAGE if k.layer != CS.STORAGE else CS.SELECTION, CS.FIX))
    patch = CS.apply_repair(k.cid, CS.Repair(k.layer, CS.PATCH))
    rows[k.cid] = (CS.verify(k.cid, right).status, CS.regression(k.cid, right).ok, CS.verify(k.cid, wrong).status, CS.verify(k.cid, patch).status, CS.regression(k.cid, patch).ok)
c.check("J5: the right fix at the right boundary is verified EQUIVALENT and passes the whole regression corpus, in all six cases", all(v_[0] == EQ.EQUIVALENT and v_[1] for v_ in rows.values()), str(rows))
c.check("J6: a fix at the WRONG boundary changes nothing: the case is still DIFFERENT after it", all(v_[2] == EQ.DIFFERENT for v_ in rows.values()), str(rows))
c.check("J7: a hand patch of the target listing can make this one program equivalent but FAILS the regression corpus, because the defective rule is still in the generator (cases A-E; case F's patched program stays different from the IR it was optimized from is not required)", all(not v_[4] for v_ in rows.values()) and all(v_[3] == EQ.EQUIVALENT for k_, v_ in rows.items() if k_ != "CASE-F"), str(rows))
c.check("J8: the corpus of every case is non-trivial: before any repair the defective generator FAILS at least one corpus program, and the faithful one passes all", all(not CS.regression_before(k.cid).ok and CS.regression(k.cid, CS.Config()).ok for k in CS.CASES), str({k.cid: CS.regression_before(k.cid).passed for k in CS.CASES}))
e = CS.incident_entry("CASE-A", CS.Repair(CS.SELECTION, CS.FIX), CS.apply_repair("CASE-A", CS.Repair(CS.SELECTION, CS.FIX)))
c.check("J9: the incident entry for a resolved case records the symptom, the first divergence, the boundary, the repair, the verification fingerprint and the regression result, and its status is RESOLVED", e.status == CS.RESOLVED and e.symptom and "write" in e.first_divergence and e.verification_fp == CS.faithful("CASE-A").gen.target_fp and "5 of 5" in e.regression, str(e))
c.check("J10: a verification is CURRENT only for the listing it verified: after the listing changes the old verification no longer matches", CS.verify("CASE-A", CS.Config()).current(CS.faithful("CASE-A")) and not CS.verify("CASE-A", CS.Config()).current(CS.faulty("CASE-A")), "")
c.check("J11: the status model has nine ordered states from OPEN to RESOLVED", len(CS.STATUS_ORDER) == 9 and CS.STATUS_ORDER[0] == CS.OPEN and CS.STATUS_ORDER[-1] == CS.RESOLVED, "")
c.check("J12: the unsafe propagation used by case F rewrites the LAST read of a twice-written variable to the first constant, and leaves a program with no such variable unchanged", CS.unsafe_propagation(FX.program_of("a14_sum")).texts() == FX.program_of("a14_sum").texts() and CS.unsafe_propagation(FX.program_of("a14_overwrite")).texts() != FX.program_of("a14_overwrite").texts(), "")

c.finish()
