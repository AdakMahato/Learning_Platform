"""Seeded execution faults: the "inject -> run -> observe -> diagnose -> repair -> replay -> verify" material of Arc 11.

An INJECTOR turns an ExecutionProgram into a NEW broken program (the input is never mutated) by applying learner-sized edits through the same `edit` rule a learner uses
(so the per-instruction scope list stays aligned). Each injector is deterministic and states which fault category the machine will report; `applicable` lists the
injectors that make sense for a program. A STATE injection (an out-of-range pc, a cleared storage location) changes a MachineState instead of the program and is
applied by the Sandbox.

CAPSTONE CASES (`CASES`) are single-edit injections chosen so the repair is one learner edit: control flow, storage interaction, uninitialized storage, a missing control
target, a hidden extra step (correct output, wrong trace) and missing output.
"""

from __future__ import annotations

from dataclasses import dataclass

from components.compiler_construction import cc_arc9_faults as af
from components.compiler_construction import cc_arc9_ir_model as ir
from components.compiler_construction import cc_arc11_model as MD
from components.compiler_construction import cc_arc11_program as PR
from components.compiler_construction.cc_arc11_model import ExecutionProgram

SWAP_BRANCH = "SWAP_BRANCH"
WRONG_READ_SYMBOL = "WRONG_READ_SYMBOL"
DELETE_WRITE = "DELETE_WRITE"
DELETE_CONST = "DELETE_CONST"
MISSING_LABEL = "MISSING_LABEL"
ZERO_DIVISOR = "ZERO_DIVISOR"
TYPE_ERROR = "TYPE_ERROR"
EXTRA_INSTRUCTION = "EXTRA_INSTRUCTION"
DELETE_PRINT = "DELETE_PRINT"
RUNAWAY_JUMP = "RUNAWAY_JUMP"
INACTIVE_READ = "INACTIVE_READ"
UNBOUND_SYMBOL = "UNBOUND_SYMBOL"
WRONG_JUMP_TARGET = "WRONG_JUMP_TARGET"
INJECTORS = (SWAP_BRANCH, WRONG_READ_SYMBOL, DELETE_WRITE, DELETE_CONST, MISSING_LABEL, ZERO_DIVISOR, TYPE_ERROR, EXTRA_INSTRUCTION, DELETE_PRINT, RUNAWAY_JUMP, INACTIVE_READ, UNBOUND_SYMBOL, WRONG_JUMP_TARGET)
STATE_INJECTIONS = ("OUT_OF_RANGE_PC", "CLEAR_STORAGE")

TITLE = {SWAP_BRANCH: "Swap the targets of the first CJUMP", WRONG_READ_SYMBOL: "Make a READ copy a different (active, initialized) symbol", DELETE_WRITE: "Delete the first WRITE that a later READ depends on",
         DELETE_CONST: "Delete a CONST whose temporary is used later", MISSING_LABEL: "Make the first JUMP name a label that does not exist", ZERO_DIVISOR: "Append an integer division by zero",
         TYPE_ERROR: "Append a boolean NOT applied to an integer", EXTRA_INSTRUCTION: "Insert a harmless extra CONST after the first instruction", DELETE_PRINT: "Delete the first PRINT",
         RUNAWAY_JUMP: "Make execution jump back to the start forever", INACTIVE_READ: "Make a READ name a symbol whose scope is not active there", UNBOUND_SYMBOL: "Make the first READ / WRITE name a symbol with no storage location",
         WRONG_JUMP_TARGET: "Make the first JUMP name a different EXISTING label"}
EXPECTED = {SWAP_BRANCH: "OUTPUT_MISMATCH", WRONG_READ_SYMBOL: "OUTPUT_MISMATCH", DELETE_WRITE: MD.UNINITIALIZED_STORAGE, DELETE_CONST: MD.UNINITIALIZED_TEMP, MISSING_LABEL: MD.EXECUTION_LABEL_ERROR,
            ZERO_DIVISOR: MD.DIVIDE_BY_ZERO, TYPE_ERROR: MD.RUNTIME_TYPE_ERROR, EXTRA_INSTRUCTION: MD.TRACE_MISMATCH, DELETE_PRINT: MD.OUTPUT_MISMATCH, RUNAWAY_JUMP: MD.STEP_LIMIT,
            INACTIVE_READ: MD.INACTIVE_STORAGE_ACCESS, UNBOUND_SYMBOL: MD.STORAGE_BINDING_ERROR, WRONG_JUMP_TARGET: "OUTPUT_MISMATCH"}


class NotApplicable(Exception):
    pass


def _idx(program: ExecutionProgram, pred) -> int | None:
    return next((n for n, i in enumerate(program.instructions) if pred(i)), None)


def _used_later(program: ExecutionProgram, n: int, temp: str) -> bool:
    return any(isinstance(u, ir.Temp) and u.name == temp for i in program.instructions[n + 1:] for u in i.uses())


def edits_for(program: ExecutionProgram, kind: str) -> list[af.Edit]:
    ins = program.instructions
    if kind == SWAP_BRANCH:
        n = _idx(program, lambda i: i.kind == ir.CJUMP)
        if n is None:
            raise NotApplicable("no CJUMP")
        c = ins[n]
        return [af.Edit(af.REPLACE, n, ir.cjump(c.a.name, c.c.name, c.b.name, c.prov))]
    if kind == WRONG_READ_SYMBOL:
        from components.compiler_construction import cc_arc11_machine as M
        base = M.execute(program)
        for n in range(len(ins) - 1, -1, -1):          # the LAST read first: its wrong value is the one most likely to be printed
            if ins[n].kind != ir.READ:
                continue
            for sid, _ in program.symbol_cells:
                if sid == ins[n].a.sid:
                    continue
                e = af.Edit(af.REPLACE, n, ir.read(ins[n].dest.name, sid, ins[n].prov))
                trial = M.execute(PR.edit(program, e))
                if trial.final.status == MD.HALTED and trial.final.output_text() != base.final.output_text():
                    return [e]
        raise NotApplicable("no READ can be redirected to another active symbol with an observable effect")
    if kind == DELETE_WRITE:
        for n, i in enumerate(ins):
            if i.kind == ir.WRITE and any(j.kind == ir.READ and j.a.sid == i.a.sid for j in ins[n + 1:]):
                return [af.Edit(af.DELETE, n)]
        raise NotApplicable("no WRITE followed by a READ of the same symbol")
    if kind == DELETE_CONST:
        for n, i in enumerate(ins):
            if i.kind == ir.CONST and _used_later(program, n, i.dest.name):
                return [af.Edit(af.DELETE, n)]
        raise NotApplicable("no CONST used later")
    if kind == MISSING_LABEL:
        n = _idx(program, lambda i: i.kind == ir.JUMP)
        if n is None:
            raise NotApplicable("no JUMP")
        return [af.Edit(af.REPLACE, n, ir.jump("L_nowhere", ins[n].prov))]
    if kind == ZERO_DIVISOR:
        k = len(ins)
        return [af.Edit(af.INSERT, k, ir.const("t90", 1)), af.Edit(af.INSERT, k + 1, ir.const("t91", 0)), af.Edit(af.INSERT, k + 2, ir.binary("t92", "t90", "/", "t91"))]
    if kind == TYPE_ERROR:
        k = len(ins)
        return [af.Edit(af.INSERT, k, ir.const("t90", 1)), af.Edit(af.INSERT, k + 1, ir.unary("t91", "!", "t90"))]
    if kind == EXTRA_INSTRUCTION:
        if len(ins) < 2:
            raise NotApplicable("needs two instructions")
        return [af.Edit(af.INSERT, 1, ir.const("t90", 1))]
    if kind == DELETE_PRINT:
        n = _idx(program, lambda i: i.kind == ir.PRINT)
        if n is None:
            raise NotApplicable("no PRINT")
        return [af.Edit(af.DELETE, n)]
    if kind == RUNAWAY_JUMP:
        if not len(ins):
            raise NotApplicable("empty program")
        return [af.Edit(af.INSERT, 0, ir.label("L_spin")), af.Edit(af.INSERT, len(ins) + 1, ir.jump("L_spin"))]
    if kind == INACTIVE_READ:
        for n, i in enumerate(ins):
            if i.kind in (ir.READ, ir.WRITE) and program.scope_of_instr:
                for sid, _ in program.symbol_cells:
                    if sid != i.a.sid and not program.active_at(n, sid):
                        sym = ir.Sym(sid)
                        return [af.Edit(af.REPLACE, n, ir.Instr(i.kind, i.dest, sym, i.b, i.c, i.op, i.prov))]
        raise NotApplicable("no symbol is inactive at a memory instruction")
    if kind == WRONG_JUMP_TARGET:
        n = _idx(program, lambda i: i.kind == ir.JUMP)
        names = [i.a.name for i in ins if i.kind == ir.LABEL]
        pos = program.labels()
        others = [x for x in names if n is not None and x != ins[n].a.name]
        others.sort(key=lambda x: (pos[x] < (n or 0), pos[x]))          # a label AFTER the jump first: the code it skips over now runs
        if n is None or not others:
            raise NotApplicable("needs a JUMP and a second label")
        return [af.Edit(af.REPLACE, n, ir.jump(others[0], ins[n].prov))]
    if kind == UNBOUND_SYMBOL:
        n = _idx(program, lambda i: i.kind in (ir.READ, ir.WRITE))
        if n is None:
            raise NotApplicable("no READ / WRITE")
        i = ins[n]
        return [af.Edit(af.REPLACE, n, ir.Instr(i.kind, i.dest, ir.Sym("S_99"), i.b, i.c, i.op, i.prov))]
    raise ValueError(kind)


def inject(program: ExecutionProgram, kind: str) -> ExecutionProgram:
    p = program
    for e in edits_for(program, kind):
        p = PR.edit(p, e)
    return p


def applicable(program: ExecutionProgram) -> tuple[str, ...]:
    out = []
    for k in INJECTORS:
        try:
            edits_for(program, k)
            out.append(k)
        except NotApplicable:
            pass
    return tuple(out)


# ------------------------------------------------------------------------------------------------ capstone cases
@dataclass(frozen=True)
class Case:
    case_id: str
    title: str
    program_id: str
    injector: str
    blurb: str


CASES: tuple[Case, ...] = (
    Case("control_flow", "The wrong branch ran", "ex_capstone", SWAP_BRANCH, "The control room reports the machine printed the wrong thing even though it halted normally."),
    Case("storage_write", "A read came from the wrong home", "ex_capstone", WRONG_READ_SYMBOL, "The final output is not what the source program means, although nothing crashed."),
    Case("uninitialized", "The machine stopped mid-run", "ex_capstone", DELETE_WRITE, "The machine stopped before finishing and printed nothing."),
    Case("missing_target", "A jump had nowhere to go", "ex_capstone", MISSING_LABEL, "The machine stopped inside the branch it should have completed."),
    Case("extra_step", "Right output, odd execution", "ex_capstone_else", EXTRA_INSTRUCTION, "The output is exactly right, yet the control room flags the trace. Is the output the whole story?"),
    Case("missing_output", "Something was never printed", "ex_capstone", DELETE_PRINT, "The machine halted normally but one expected value never appeared."),
)


def case_of(case_id: str) -> Case:
    return next(c for c in CASES if c.case_id == case_id)


def build_case(case_id: str) -> tuple[ExecutionProgram, ExecutionProgram]:
    """(canonical program, broken program) for a capstone case."""
    from components.compiler_construction import cc_arc11_fixtures as F
    c = case_of(case_id)
    canon = F.program_of(c.program_id)
    return canon, inject(canon, c.injector)


def repair_edit(case_id: str) -> af.Edit:
    """The single edit that undoes a capstone case's injection (used to prefill a learner-equivalent repair for tests; the learner builds their own through the repair controls)."""
    canon, _ = build_case(case_id)
    e = edits_for(canon, case_of(case_id).injector)
    if len(e) != 1:
        raise ValueError("a capstone case is a single-edit injection")
    e = e[0]
    if e.op == af.REPLACE:
        return af.Edit(af.REPLACE, e.index, canon.instructions[e.index])
    if e.op == af.INSERT:
        return af.Edit(af.DELETE, e.index)
    return af.Edit(af.INSERT, e.index, canon.instructions[e.index])
