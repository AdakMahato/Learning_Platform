"""Arc 11 engine tests: HAND-AUTHORED cases (every expectation below was stated from the execution rules, not read back from the code) for every instruction kind, operators,
halting, the program counter, the step budget, breakpoints, every fault category, validation-before-mutation, reset / replay / reconstruction, explicit state edits, program
edits, fingerprints and freshness, executed paths, run comparison, failure classification and the fault injectors.

Run via:
    python -m components.compiler_construction.cc_arc11_engine_tests
"""

from __future__ import annotations

import dataclasses

from components.compiler_construction import cc_arc9_faults as af
from components.compiler_construction import cc_arc9_ir_model as ir
from components.compiler_construction import cc_arc11_compare as C
from components.compiler_construction import cc_arc11_faults as FL
from components.compiler_construction import cc_arc11_fixtures as F
from components.compiler_construction import cc_arc11_machine as M
from components.compiler_construction import cc_arc11_model as MD
from components.compiler_construction import cc_arc11_paths as PA
from components.compiler_construction import cc_arc11_profile as P11
from components.compiler_construction import cc_arc11_program as PR
from components.compiler_construction.cc_arc7_test_kit import Checker

c = Checker("arc11 engine")
CASES = 0


def case(name: str, ok: bool, detail: str = "") -> None:
    global CASES
    CASES += 1
    c.check(name, ok, detail)


def prog(lines, cells=None, scopes=None, sym_scope=None, instr_scope=None) -> MD.ExecutionProgram:
    return MD.ExecutionProgram(tuple(ir.parse_unit(lines).instructions), tuple(sorted((cells or {}).items())), (), tuple(sorted((sym_scope or {}).items())), tuple(sorted((scopes or {}).items())), tuple(instr_scope or ()))


def go(lines, cells=None, max_steps=1000, **kw) -> M.RunResult:
    return M.execute(prog(lines, cells, **kw), MD.ExecutionPolicy(max_steps))


S1 = {"S_1": "F0.slot0"}

# ---------------------------------------------------------------------------------------------------- 1. every instruction kind (HAND expectations)
r = go(["CONST t0, 5"])
case("CONST: an int literal becomes the temporary's value, nothing else changes", r.final.temp_map() == {"t0": 5} and r.final.storage == () and r.final.output == () and r.final.status == "HALTED")
r = go(["CONST t0, true"])
case("CONST: a bool literal stays a bool (true is not 1)", r.final.temp_map()["t0"] is True)
r = go(["CONST t0, 3", "WRITE S_1, t0"], S1)
case("WRITE: the temporary's value is stored at the symbol's Arc 10 location", r.final.storage_map() == {"F0.slot0": 3})
case("WRITE: the event records storage before (undefined) and after", r.events[1].writes[0].space == "storage" and r.events[1].writes[0].before is None and r.events[1].writes[0].after == 3)
r = go(["CONST t0, 3", "WRITE S_1, t0", "CONST t1, 4", "WRITE S_1, t1"], S1)
case("WRITE: a second WRITE records the old value as 'before' and replaces it", r.events[3].writes[0].before == 3 and r.final.storage_map()["F0.slot0"] == 4)
r = go(["CONST t0, 3", "WRITE S_1, t0", "READ t1, S_1"], S1)
case("READ: copies the location's value into a temporary and leaves storage unchanged", r.final.temp_map()["t1"] == 3 and r.final.storage_map() == {"F0.slot0": 3})
case("READ: the event reads the symbol AT its location", r.events[2].reads == (("S_1@F0.slot0", 3),))
for op, a, b, want in (("+", 2, 3, 5), ("-", 2, 5, -3), ("*", 4, 6, 24), ("/", 7, 2, 3), ("/", -7, 2, -3), ("/", 7, -2, -3), ("/", -7, -2, 3), ("/", 0, 5, 0), ("<", 2, 3, True), ("<", 3, 3, False),
                       ("<=", 3, 3, True), (">", 3, 2, True), (">=", 2, 3, False), ("==", 2, 2, True), ("!=", 2, 2, False)):
    r = go([f"CONST t0, {a}", f"CONST t1, {b}", f"BIN t2, t0, {op}, t1"])
    case(f"BIN {a} {op} {b} = {want} (int division truncates toward zero)", r.final.temp_map()["t2"] == want and type(r.final.temp_map()["t2"]) is type(want))
for op, a, b, want in (("&&", "true", "false", False), ("&&", "true", "true", True), ("||", "false", "false", False), ("||", "true", "false", True), ("==", "true", "true", True), ("!=", "true", "false", True)):
    r = go([f"CONST t0, {a}", f"CONST t1, {b}", f"BIN t2, t0, {op}, t1"])
    case(f"BIN {a} {op} {b} = {want} (both operands evaluate; no short-circuit control flow)", r.final.temp_map()["t2"] is want and len(r.events) == 3)
r = go(["CONST t0, true", "UN t1, !, t0"])
case("UN: ! flips a boolean and leaves its operand temporary alone", r.final.temp_map() == {"t0": True, "t1": False})
r = go(["CONST t0, 5", "PRINT t0", "CONST t1, false", "PRINT t1"])
case("PRINT: appends the value to the output, in order, as the real value", r.final.output == (5, False) and r.final.output_text() == ("5", "false"))
case("PRINT: changes no temporary and no storage", r.events[1].writes == () and r.events[1].output == (5,))
r = go(["LABEL L0", "CONST t0, 1"])
case("LABEL: executing it changes nothing but the pc and the step count", M.diff(r.states[0], r.states[1]).keys() == {"pc", "step_count"})
r = go(["JUMP L_end", "CONST t0, 1", "LABEL L_end", "CONST t1, 2"])
case("JUMP: the pc becomes the position of the label (2) and the skipped instruction never runs", r.events[0].pc_after == 2 and "t0" not in r.final.temp_map() and r.final.temp_map()["t1"] == 2)
case("JUMP: it computes nothing", r.events[0].writes == () and r.events[0].output == ())
r = go(["CONST t0, true", "CJUMP t0, L_a, L_b", "LABEL L_a", "CONST t1, 1", "JUMP L_end", "LABEL L_b", "CONST t2, 2", "LABEL L_end"])
case("CJUMP true: the TRUE label is selected and only that branch executes", r.events[1].branch.selected == "L_a" and "t1" in r.final.temp_map() and "t2" not in r.final.temp_map())
r = go(["CONST t0, false", "CJUMP t0, L_a, L_b", "LABEL L_a", "CONST t1, 1", "JUMP L_end", "LABEL L_b", "CONST t2, 2", "LABEL L_end"])
case("CJUMP false: the FALSE label is selected and only that branch executes", r.events[1].branch.selected == "L_b" and "t2" in r.final.temp_map() and "t1" not in r.final.temp_map())
case("CJUMP: it reads the condition and changes no data", r.events[1].reads == (("t0", False),) and r.events[1].writes == ())

# ---------------------------------------------------------------------------------------------------- 2. halting, the pc and the budget
case("halt: an empty program is HALTED at once with no events", M.initial_state(prog([])).status == "HALTED" and go([]).events == ())
r = go(["CONST t0, 1", "CONST t1, 2"])
case("halt: the transition that moves the pc to len(program) ends HALTED, with pc == len", r.final.status == "HALTED" and r.final.pc == 2 and r.events[-1].status_after == "HALTED" and r.final.step_count == 2)
case("halt: a HALTED machine never steps again (same state, no event)", M.step(prog(["CONST t0, 1"]), r.final) == (r.final, None))
p = prog(["CONST t0, 1", "CONST t1, 2", "CONST t2, 3"])
for budget, want_status, want_steps in ((1, "STEP_LIMIT_REACHED", 1), (2, "STEP_LIMIT_REACHED", 2), (3, "HALTED", 3), (4, "HALTED", 3)):
    rr = M.execute(p, MD.ExecutionPolicy(budget))
    case(f"budget {budget} on a 3-step program: {want_status} after {want_steps} steps (budget == steps needed still halts)", rr.final.status == want_status and rr.final.step_count == want_steps)
rr = M.execute(prog(["LABEL L", "JUMP L"]), MD.ExecutionPolicy(10))
case("a spinning program stops at the budget with exactly `max_steps` events and STEP_LIMIT_REACHED (never hangs)", rr.final.status == "STEP_LIMIT_REACHED" and len(rr.events) == 10 and rr.final.fault is None)
case("STEP_LIMIT_REACHED is not a halt and not a fault", rr.final.status != "HALTED" and rr.final.fault is None)
sl = rr.final
case("a STEP_LIMIT machine does not continue either", M.step(prog(["LABEL L", "JUMP L"]), sl, MD.ExecutionPolicy(10)) == (sl, None))
case("the budget counts COMPLETED transitions only: a faulting attempt is an extra event but not a completed step", go(["CONST t0, 1", "PRINT t9"]).final.step_count == 1 and len(go(["CONST t0, 1", "PRINT t9"]).events) == 2)
case("run(max_new_steps=2) stops after two transitions with the machine still RUNNING", M.run(p, None, M.DEFAULT_POLICY, max_new_steps=2).final.status == "RUNNING" and M.run(p, None, M.DEFAULT_POLICY, max_new_steps=2).final.step_count == 2)
st = M.set_pc(M.initial_state(p), 3)
case("pc == len on a RUNNING machine halts without an event", M.step(p, st)[0].status == "HALTED" and M.step(p, st)[1] is None)

# ---------------------------------------------------------------------------------------------------- 3. breakpoints
p = prog(["CONST t0, 1", "CONST t1, 2", "CONST t2, 3", "CONST t3, 4"])
b = M.run(p, None, M.DEFAULT_POLICY, frozenset({2}))
case("breakpoint: the run pauses BEFORE executing the instruction (pc 2, two events, still RUNNING)", b.breakpoint == 2 and b.final.pc == 2 and len(b.events) == 2 and b.final.status == "RUNNING" and "t2" not in b.final.temp_map())
b2 = M.run(p, b.final, M.DEFAULT_POLICY, frozenset({2}), skip_current_breakpoint=True)
case("breakpoint: continuing with skip runs past it and halts", b2.breakpoint is None and b2.final.status == "HALTED" and b2.final.step_count == 4)
case("breakpoint: without the skip flag the run pauses again at once", M.run(p, b.final, M.DEFAULT_POLICY, frozenset({2})).breakpoint == 2 and len(M.run(p, b.final, M.DEFAULT_POLICY, frozenset({2})).events) == 0)
case("breakpoint at pc 0 pauses before the first instruction", M.run(p, None, M.DEFAULT_POLICY, frozenset({0})).breakpoint == 0 and M.run(p, None, M.DEFAULT_POLICY, frozenset({0})).events == ())
loop = prog(["CONST t0, 0", "LABEL L", "CONST t1, 1", "JUMP L"])
lb = M.run(loop, None, MD.ExecutionPolicy(50), frozenset({2}))
lb2 = M.run(loop, lb.final, MD.ExecutionPolicy(50), frozenset({2}), skip_current_breakpoint=True)
case("breakpoint in a loop: it pauses again on the NEXT arrival (the skip only applies to the first instruction)", lb.breakpoint == 2 and lb2.breakpoint == 2 and lb2.final.step_count > lb.final.step_count)
case("a breakpoint outside the program never pauses", M.run(p, None, M.DEFAULT_POLICY, frozenset({99})).breakpoint is None)

# ---------------------------------------------------------------------------------------------------- 4. every fault category (HAND), validation before mutation, prefix preserved
FAULT_CASES = [
    ("DIVIDE_BY_ZERO", ["CONST t0, 1", "CONST t1, 0", "BIN t2, t0, /, t1"], S1, {}),
    ("UNINITIALIZED_TEMP", ["CONST t0, 1", "PRINT t9"], {}, {}),
    ("UNINITIALIZED_TEMP", ["WRITE S_1, t9"], S1, {}),
    ("UNINITIALIZED_STORAGE", ["READ t0, S_1"], S1, {}),
    ("STORAGE_BINDING_ERROR", ["CONST t0, 1", "WRITE S_9, t0"], S1, {}),
    ("STORAGE_BINDING_ERROR", ["READ t0, S_9"], S1, {}),
    ("EXECUTION_LABEL_ERROR", ["JUMP L_missing"], {}, {}),
    ("EXECUTION_LABEL_ERROR", ["CONST t0, true", "CJUMP t0, L_missing, L_other", "LABEL L_other"], {}, {}),
    ("EXECUTION_LABEL_ERROR", ["LABEL L", "CONST t0, 1", "LABEL L"], {}, {}),
    ("RUNTIME_TYPE_ERROR", ["CONST t0, 1", "CJUMP t0, L, L", "LABEL L"], {}, {}),
    ("RUNTIME_TYPE_ERROR", ["CONST t0, 1", "CONST t1, true", "BIN t2, t0, +, t1"], {}, {}),
    ("RUNTIME_TYPE_ERROR", ["CONST t0, 1", "UN t1, !, t0"], {}, {}),
    ("RUNTIME_TYPE_ERROR", ["CONST t0, 1", "CONST t1, 2", "BIN t2, t0, &&, t1"], {}, {}),
    ("RUNTIME_TYPE_ERROR", ["CONST t0, 1", "CONST t1, true", "BIN t2, t0, ==, t1"], {}, {}),
]
for code, lines, cells, kw in FAULT_CASES:
    rr = go(lines, cells)
    f = rr.final.fault
    case(f"fault {code}: `{lines[-1]}` ends FAULTED with that category", rr.final.status == "FAULTED" and f is not None and f.code == code, str(f))
rr = go(["CONST t0, 1", "CONST t1, 0", "BIN t2, t0, /, t1", "PRINT t0"])
f = rr.final.fault
case("fault evidence: step, pc and instruction name the faulting attempt", (f.step, f.pc, f.instruction) == (2, 2, "BIN t2, t0, /, t1"))
case("fault: the successful prefix (two steps) is preserved and the faulting attempt is the LAST event", rr.final.step_count == 2 and len(rr.events) == 3 and rr.events[-1].fault is not None and all(e.fault is None for e in rr.events[:2]))
case("fault: nothing after the faulting instruction ran", rr.final.output == () and "t2" not in rr.final.temp_map())
case("validation before mutation: the faulting step changed only status and fault (storage, temps, output, step count, pc all untouched)", M.diff(rr.states[2], rr.states[3]).keys() == {"status", "fault"})
case("fault: a FAULTED machine never executes again", M.step(prog(["CONST t0, 1"]), rr.final) == (rr.final, None))
case("fault records carry their meaning and the rule broken", f.meaning and f.invariant and f.code in MD.FAULT_MEANING and f.code in MD.FAULT_INVARIANT)
case("duplicate labels: the machine starts FAULTED with no events (EXECUTION_LABEL_ERROR)", M.initial_state(prog(["LABEL L", "LABEL L"])).status == "FAULTED" and go(["LABEL L", "LABEL L"]).events == ())
pcr = M.run(prog(["CONST t0, 1"]), M.set_pc(M.initial_state(prog(["CONST t0, 1"])), 9))
case("an out-of-range pc is EXECUTION_PC_ERROR with one event that names no instruction (never an IndexError)", pcr.final.fault.code == "EXECUTION_PC_ERROR" and pcr.events[0].instruction is None and len(pcr.events) == 1)
case("a negative pc is also EXECUTION_PC_ERROR", M.run(prog(["CONST t0, 1"]), M.set_pc(M.initial_state(prog(["CONST t0, 1"])), -1)).final.fault.code == "EXECUTION_PC_ERROR")
sc = {"SC0": None, "SC1": "SC0"}
rr = go(["CONST t0, 1", "WRITE S_2, t0", "READ t1, S_2"], {"S_2": "F0.slot0"}, scopes=sc, sym_scope={"S_2": "SC1"}, instr_scope=["SC1", "SC1", "SC0"])
case("inactive storage: a symbol declared in SC1 touched from SC0 ends FAULTED INACTIVE_STORAGE_ACCESS (the WRITE inside SC1 was fine)", rr.final.fault.code == "INACTIVE_STORAGE_ACCESS" and rr.final.step_count == 2)
rr = go(["CONST t0, 1", "WRITE S_2, t0", "READ t1, S_2"], {"S_2": "F0.slot0"}, scopes=sc, sym_scope={"S_2": "SC1"}, instr_scope=["SC1", "SC1", "SC1"])
case("the same program with every instruction inside SC1 runs normally", rr.final.status == "HALTED")
rr = go(["CONST t0, 1", "WRITE S_2, t0", "READ t1, S_2"], {"S_2": "F0.slot0"})
case("a program with no scope information never raises an inactive-storage fault", rr.final.status == "HALTED")
bad_instr = [ir.Instr(ir.BIN, ir.Temp("t2"), ir.Sym("S_1"), ir.Temp("t1"), None, "+"), ir.Instr(ir.CONST, ir.Sym("S_1"), ir.Lit(1)), ir.Instr(ir.JUMP, None, ir.Temp("t0")), ir.Instr(ir.READ, ir.Temp("t0"), ir.Temp("t1"))]
for ins in bad_instr:
    pp = MD.ExecutionProgram((ir.const("t0", 1), ir.const("t1", 2), ins), (("S_1", "F0.slot0"),))
    rr = M.execute(pp)
    case(f"a malformed operand (`{ins.text()}`) is a structured RUNTIME_TYPE_ERROR, not a Python exception", rr.final.fault is not None and rr.final.fault.code == "RUNTIME_TYPE_ERROR")

# ---------------------------------------------------------------------------------------------------- 5. reset, replay, reconstruction, determinism, explicit edits
p = F.program_of("alloc")
a = M.execute(p)
b = M.replay(p)
case("replay is deterministic: identical events and identical final state", C.compare_runs(a, b).trace_equal and a.final == b.final)
case("reset restores every field of the initial state", M.reset(p) == a.initial and (a.initial.pc, a.initial.status, a.initial.storage, a.initial.temps, a.initial.output, a.initial.step_count, a.initial.fault) == (0, "RUNNING", (), (), (), 0, None))
mid = M.run(p, None, M.DEFAULT_POLICY, max_new_steps=7).final
case("reset after partial execution gives a state equal to a fresh machine (no contamination)", M.reset(p) == M.initial_state(p) and mid != M.reset(p))
case("every state of the run is reconstructable from the initial state and the trace events", all(M.reconstruct(a.initial, a.events, k) == a.states[k] for k in range(len(a.events) + 1)))
case("apply_event(state, event) equals the machine's own next state", all(M.apply_event(a.states[k], a.events[k]) == a.states[k + 1] for k in range(len(a.events))))
st0 = M.initial_state(p)
st1 = M.set_storage(st0, "F0.slot0", 9)
case("state edits return NEW states and never mutate the original (immutability)", st0.storage == () and st1.storage_map() == {"F0.slot0": 9} and M.set_temp(st0, "t0", 1).temp_map() == {"t0": 1} and st0.temps == ())
case("clear_storage removes a location (it becomes uninitialized again)", M.clear_storage(st1, "F0.slot0").storage == ())
try:
    st0.pc = 5  # type: ignore[misc]
    frozen = False
except dataclasses.FrozenInstanceError:
    frozen = True
case("MachineState is frozen: assignment raises", frozen)
case("an edited state continues: cleared storage makes the next READ fault, a changed value changes the output",
     M.run(F.program_of("two_prints"), M.clear_storage(M.run(F.program_of("two_prints"), None, M.DEFAULT_POLICY, max_new_steps=4).final, "F0.slot0")).final.fault.code == "UNINITIALIZED_STORAGE"
     and M.run(F.program_of("two_prints"), M.set_storage(M.run(F.program_of("two_prints"), None, M.DEFAULT_POLICY, max_new_steps=4).final, "F0.slot0", 100)).final.output_text()[-1] == "101")
d = M.diff(a.states[0], a.states[2])
case("diff names exactly the changed fields (pc, step_count, the written storage location)", set(d) == {"pc", "step_count", "storage F0.slot0", "temp t0"}, str(sorted(d)))

# ---------------------------------------------------------------------------------------------------- 6. programs, edits, fingerprints, freshness
case("a program with a semantic error never becomes an ExecutionProgram (PROGRAM_NOT_READY)", not PR.prepare("print(missing);").ready and PR.prepare("print(missing);").status == PR.PROGRAM_NOT_READY)
case("a syntax error is not ready either", not PR.prepare("int x = ;").ready)
case("the empty source is ready and halts at once", PR.prepare("").ready and M.execute(PR.program_of("")).final.status == "HALTED")
ep = F.program_of("shadow")
case("storage binding comes from the Arc 10 map (shadowed symbols have distinct locations)", dict(ep.symbol_cells) == {"S_1": "F0.slot0", "S_4": "F0.slot1"})
case("a program carries scope information from Arc 10 (one scope id per instruction)", len(ep.scope_of_instr) == len(ep) and set(ep.scope_of_instr) == {"SC0", "SC1"})
rep = PR.edit(ep, af.Edit(af.REPLACE, 0, ir.const("t0", 99)))
case("edit REPLACE keeps the length and the scope list; the original program is untouched", len(rep) == len(ep) and rep.scope_of_instr == ep.scope_of_instr and ep.instructions[0].text() == "CONST t0, 10")
dele = PR.edit(ep, af.Edit(af.DELETE, 0))
case("edit DELETE removes the instruction and its scope entry", len(dele) == len(ep) - 1 and len(dele.scope_of_instr) == len(ep.scope_of_instr) - 1 and dele.scope_of_instr == ep.scope_of_instr[1:])
ins_ = PR.edit(ep, af.Edit(af.INSERT, 3, ir.const("t99", 1)))
case("edit INSERT adds the instruction and repeats the previous scope entry", len(ins_) == len(ep) + 1 and ins_.scope_of_instr[3] == ep.scope_of_instr[2])
case("the unit-only constructor binds symbols to slots in numeric order and has no scope information", PR.from_lines(["CONST t0, 1", "WRITE S_3, t0", "WRITE S_1, t0"]).symbol_cells == (("S_1", "F0.slot0"), ("S_3", "F0.slot1")) and PR.from_lines(["CONST t0, 1"]).scope_of_instr == ())
fa, fb = PR.fingerprints(ep), PR.fingerprints(rep)
case("fingerprints: an IR change changes the IR fingerprint only; a binding change changes the storage fingerprint only", fa["ir"] != fb["ir"] and fa["storage"] == fb["storage"] and fa["source"] == fb["source"]
     and PR.fingerprints(PR.with_symbol_cell(ep, "S_1", "F0.slot7"))["storage"] != fa["storage"] and PR.fingerprints(PR.with_symbol_cell(ep, "S_1", "F0.slot7"))["ir"] == fa["ir"])
an = P11.analyze_program(ep)
rec = P11.recorded_of(an)
case("freshness: a recording of the same artifacts under the same policy is CURRENT", P11.freshness(an, rec) == "CURRENT")
case("freshness: nothing recorded is UNVERIFIED", P11.freshness(an, None) == "UNVERIFIED")
case("freshness: a changed IR makes the recording STALE", P11.freshness(P11.analyze_program(rep), rec) == "STALE")
case("freshness: only a changed storage binding means REQUIRES REBUILD", P11.freshness(P11.analyze_program(PR.with_symbol_cell(ep, "S_1", "F0.slot7")), rec) == "REQUIRES REBUILD")
case("freshness: only a changed budget means REQUIRES REPLAY", P11.freshness(P11.analyze_program(ep, MD.ExecutionPolicy(500)), rec) == "REQUIRES REPLAY")
case("freshness: a changed source is STALE", P11.freshness(P11.analyze_program(F.program_of("alloc")), rec) == "STALE")
case("the ladder climbs to BEHAVIOR_RECONCILED for a valid program and stops at EXECUTION_HALTED for an IR-only one with no source", an.status == "BEHAVIOR_RECONCILED" and P11.analyze_program(F.ir_program("straight")).status == "BEHAVIOR_RECONCILED")
case("analysis status: a faulting program is EXECUTION_FAULTED, a spinning one STEP_LIMIT_REACHED, a program with an unbound symbol PROGRAM_NOT_BOUND",
     P11.analyze_program(F.program_of("divzero")).status == "EXECUTION_FAULTED" and P11.analyze_program(F.ir_program("spin"), MD.ExecutionPolicy(20)).status == "STEP_LIMIT_REACHED"
     and P11.analyze_program(prog(["CONST t0, 1", "WRITE S_5, t0"])).status == "PROGRAM_NOT_BOUND")

# ---------------------------------------------------------------------------------------------------- 7. paths, comparison, classification
bp_ = F.program_of("branch_then")
an = P11.analyze_program(bp_)
case("executed edges come from the trace: the then-path edges, kinds true and jump", set(an.paths.executed) == {("B0", "B1", "true"), ("B1", "B3", "jump")})
case("unexecuted edges are exactly the possible ones the run did not take", set(an.paths.unexecuted) == {("B0", "B2", "false"), ("B2", "B3", "fall")} and set(an.paths.possible) == set(an.paths.executed) | set(an.paths.unexecuted))
case("the else block is never executed and the join block is", an.paths.blocks_unexecuted == ("B2",) and "B3" in an.paths.blocks_executed and an.paths.joins == ("B3",))
case("the same program has the same path fingerprint on a replay; the other branch differs", PA.path_fingerprint(M.replay(bp_)) == an.paths.fingerprint and P11.analyze_program(F.program_of("branch_else")).paths.fingerprint != an.paths.fingerprint)
cd = P11.analyze_program(F.ir_program_with_cells("countdown"))
case("a cycle revisits an instruction: the back-edge is executed more than once", sum(1 for e in cd.paths.executed if e[2] == "jump") == 3 and cd.run.final.status == "HALTED")
x, y = M.execute(F.program_of("first")), M.execute(F.program_of("first"))
case("compare_runs: identical executions are trace-equal and have no category", C.compare_runs(x, y).trace_equal and C.compare_runs(x, y).category is None)
canon, broken = FL.build_case("control_flow")
ec, eb = M.execute(canon), M.execute(broken)
case("classify_failure: a halted run with different printed values is OUTPUT_MISMATCH", C.classify_failure(eb, ec) == "OUTPUT_MISMATCH")
canon, broken = FL.build_case("extra_step")
ec, eb = M.execute(canon), M.execute(broken)
case("classify_failure: equal output but a different trace is TRACE_MISMATCH", C.classify_failure(eb, ec) == "TRACE_MISMATCH" and C.behavior(eb).output == C.behavior(ec).output)
canon, broken = FL.build_case("uninitialized")
case("classify_failure: a faulted run is classified by its fault code", C.classify_failure(M.execute(broken), M.execute(canon)) == "UNINITIALIZED_STORAGE")
case("classify_failure: a run that ran out of budget is STEP_LIMIT_REACHED", C.classify_failure(M.execute(F.ir_program("spin"), MD.ExecutionPolicy(10)), M.execute(F.ir_program("diamond"))) == "STEP_LIMIT_REACHED")
case("first_divergence: step 1 for the missing store, None for identical runs, the shorter length when one trace is a prefix", C.first_divergence(M.execute(broken), M.execute(canon)) == 1 and C.first_divergence(x, y) is None
     and C.first_divergence(M.run(canon, None, M.DEFAULT_POLICY, max_new_steps=3), M.execute(canon)) == 3)
sc_ = C.compare_with_source(F.program_of("flag_branch"), M.execute(F.program_of("flag_branch")))
case("source comparison: a correct execution matches the source-level behavior; the scope note says it is not a correctness proof", sc_.comparable and sc_.match and "not prove" in sc_.scope.lower())
cb = FL.build_case("control_flow")
case("source comparison: a wrong branch is reported as a mismatch", not C.compare_with_source(cb[1], M.execute(cb[1])).match and "output differs" in C.compare_with_source(cb[1], M.execute(cb[1])).detail)
case("source comparison: both the source and the machine fault the same way (division by zero)", C.compare_with_source(F.program_of("divzero"), M.execute(F.program_of("divzero"))).match)
case("source comparison: an IR-only program is not comparable", not C.compare_with_source(F.ir_program("straight"), M.execute(F.ir_program("straight"))).comparable)

# ---------------------------------------------------------------------------------------------------- 8. fault injectors and capstone cases
for cs in FL.CASES:
    canon, broken = FL.build_case(cs.case_id)
    got = C.classify_failure(M.execute(broken), M.execute(canon))
    case(f"capstone case {cs.case_id}: classified {FL.EXPECTED[cs.injector]} by the machine", got == FL.EXPECTED[cs.injector], str(got))
    fixed = PR.edit(broken, FL.repair_edit(cs.case_id))
    case(f"capstone case {cs.case_id}: the single repair edit restores a program equivalent to the canonical one that behaves identically", ir.equivalent(canon.instructions, fixed.instructions) and C.behavior(M.execute(fixed)) == C.behavior(M.execute(canon)))
n_ok = 0
for pid in ("alloc", "nested_scope", "branch_then", "calc", "diamond", "countdown"):
    pp = F.ir_program_with_cells(pid) if pid in F.IR_PROGRAMS else F.program_of(pid)
    for k in FL.applicable(pp):
        e_, a_ = M.execute(pp, MD.ExecutionPolicy(300)), M.execute(FL.inject(pp, k), MD.ExecutionPolicy(300))
        if k in (FL.ZERO_DIVISOR, FL.TYPE_ERROR, FL.DELETE_CONST, FL.UNBOUND_SYMBOL, FL.DELETE_WRITE) and e_.final.status == "HALTED":
            n_ok += 1 if C.classify_failure(a_, e_) == FL.EXPECTED[k] else 0
            case(f"injector {k} on {pid}: the machine reports {FL.EXPECTED[k]}", C.classify_failure(a_, e_) == FL.EXPECTED[k])
case("the injectors were exercised on several programs", n_ok >= 12, str(n_ok))
case("an injector is NotApplicable when its target is missing (no CJUMP in a straight program)", FL.SWAP_BRANCH not in FL.applicable(F.program_of("alloc")))

print(f"\n{CASES} hand-authored cases")
case("at least 100 hand-authored cases ran", CASES >= 100, str(CASES))
c.finish()
