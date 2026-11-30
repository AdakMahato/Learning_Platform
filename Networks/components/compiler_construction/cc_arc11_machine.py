"""ForgeMachine V1: the ONE authoritative implementation of ForgeIR execution (Arc 11).

Everything that decides what an instruction DOES lives in `step`. Missions, visuals, Sandbox tools, the capstone and the answer keys call these functions; none of
them re-computes execution. Value-level operator semantics (integer division, comparisons, booleans) are the frozen Arc 9 abstract execution contract
(`cc_arc9_semantics`), reused rather than copied.

API (all pure; a MachineState is immutable, every function returns a NEW one):

    initial_state(program, policy)             -> the starting configuration (RUNNING pc 0, or HALTED for an empty program, FAULTED for duplicate labels)
    step(program, state, policy)               -> (new state, TraceEvent | None); no event when the machine was not RUNNING or only changed status (halt / limit)
    run(program, state, policy, breakpoints)   -> RunResult (events + every intermediate state), bounded by the policy budget
    reset(program, policy)                     -> initial_state (every field restored: pc, status, storage, temps, output, step_count, fault)
    replay(program, policy)                    -> a fresh run from the initial state; deterministic by construction
    apply_event(state, event)                  -> the state after an event (state reconstruction from the trace)
    set_pc / set_temp / set_storage            -> explicit state EDITS (Sandbox / lessons); they never add a trace event

Determinism: no randomness, no clocks, no global counters; the same program, state and policy always give the same states and events.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

from components.compiler_construction import cc_arc9_ir_model as ir
from components.compiler_construction import cc_arc9_semantics as sem
from components.compiler_construction.cc_arc11_model import (DIVIDE_BY_ZERO, EXECUTION_LABEL_ERROR, EXECUTION_PC_ERROR, FAULTED, HALTED, INACTIVE_STORAGE_ACCESS, RUNNING, RUNTIME_TYPE_ERROR,
                                                             STEP_LIMIT_REACHED, STORAGE_BINDING_ERROR, UNINITIALIZED_STORAGE, UNINITIALIZED_TEMP, Branch, ExecutionPolicy, ExecutionProgram,
                                                             MachineState, RuntimeFault, TraceEvent, Write, make_state)

DEFAULT_POLICY = ExecutionPolicy()
_SEM_CODES = {"DIVISION_BY_ZERO": DIVIDE_BY_ZERO, "TYPE_FAULT": RUNTIME_TYPE_ERROR, "UNSUPPORTED_OPERATOR": RUNTIME_TYPE_ERROR}


class _Fault(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code, self.message = code, message


@dataclass(frozen=True)
class RunResult:
    program: ExecutionProgram
    policy: ExecutionPolicy
    initial: MachineState
    events: tuple[TraceEvent, ...]
    states: tuple[MachineState, ...]            # states[k] = the state BEFORE event k; states[-1] = the final state
    breakpoint: int | None = None               # the pc the run paused at (before executing it), or None

    @property
    def final(self) -> MachineState:
        return self.states[-1]

    @property
    def status(self) -> str:
        return self.final.status

    @property
    def output(self) -> tuple[str, ...]:
        return self.final.output_text()

    @property
    def path(self) -> tuple[int, ...]:
        return tuple(e.pc_before for e in self.events)


# ------------------------------------------------------------------------------------------------ construction
def initial_state(program: ExecutionProgram, policy: ExecutionPolicy = DEFAULT_POLICY) -> MachineState:
    dup = program.duplicate_labels()
    if dup:
        f = RuntimeFault(EXECUTION_LABEL_ERROR, f"label {dup[0]} is defined more than once, so a jump to it has no single position", 0, 0, None)
        return make_state(0, FAULTED, {}, {}, (), 0, f)
    return make_state(0, HALTED if len(program) == 0 else RUNNING, {}, {}, (), 0, None)


def reset(program: ExecutionProgram, policy: ExecutionPolicy = DEFAULT_POLICY) -> MachineState:
    return initial_state(program, policy)


# ------------------------------------------------------------------------------------------------ one transition
def _temp(o, temps: dict, reads: list):
    if not isinstance(o, ir.Temp):
        raise _Fault(RUNTIME_TYPE_ERROR, f"expected a temporary operand, found {o.text() if hasattr(o, 'text') else 'nothing'}")
    if o.name not in temps:
        raise _Fault(UNINITIALIZED_TEMP, f"{o.name} is read before any executed step defined it")
    reads.append((o.name, temps[o.name]))
    return temps[o.name]


def _dest(o) -> str:
    if not isinstance(o, ir.Temp):
        raise _Fault(RUNTIME_TYPE_ERROR, "the destination must be a temporary")
    return o.name


def _cell(program: ExecutionProgram, o, pc: int) -> tuple[str, str]:
    if not isinstance(o, ir.Sym):
        raise _Fault(RUNTIME_TYPE_ERROR, "expected a symbol operand")
    cell = program.cell_of(o.sid)
    if cell is None:
        raise _Fault(STORAGE_BINDING_ERROR, f"{o.sid} has no location in the storage map")
    if not program.active_at(pc, o.sid):
        raise _Fault(INACTIVE_STORAGE_ACCESS, f"{o.sid} lives at {cell}, but its scope is not active at instruction {pc}")
    return o.sid, cell


def _label_pos(labels: dict, o) -> tuple[str, int]:
    if not isinstance(o, ir.Lab):
        raise _Fault(RUNTIME_TYPE_ERROR, "expected a label operand")
    if o.name not in labels:
        raise _Fault(EXECUTION_LABEL_ERROR, f"label {o.name} does not name any position in the program")
    return o.name, labels[o.name]


def _binop(op, a, b):
    try:
        return sem.apply_binary(op, a, b)
    except sem.RuntimeFault as e:
        raise _Fault(_SEM_CODES.get(e.code, RUNTIME_TYPE_ERROR), e.message)


def _unop(op, a):
    try:
        return sem.apply_unary(op, a)
    except sem.RuntimeFault as e:
        raise _Fault(_SEM_CODES.get(e.code, RUNTIME_TYPE_ERROR), e.message)


def step(program: ExecutionProgram, state: MachineState, policy: ExecutionPolicy = DEFAULT_POLICY) -> tuple[MachineState, TraceEvent | None]:
    if state.status != RUNNING:
        return state, None
    n = len(program)
    pc = state.pc
    if pc == n:
        return replace(state, status=HALTED), None
    if state.step_count >= policy.max_steps:
        return replace(state, status=STEP_LIMIT_REACHED), None
    idx = state.step_count
    if pc < 0 or pc > n:
        f = RuntimeFault(EXECUTION_PC_ERROR, f"the program counter is {pc}, outside the program (valid positions are 0..{n})", idx, pc, None)
        return replace(state, status=FAULTED, fault=f), TraceEvent(idx, pc, None, None, (), (), (), None, pc, FAULTED, f)
    ins = program.instructions[pc]
    storage, temps = state.storage_map(), state.temp_map()
    reads: list = []
    writes: list[Write] = []
    out: tuple = ()
    branch = None
    nxt = pc + 1
    try:
        k = ins.kind
        if k == ir.CONST:
            if not isinstance(ins.a, ir.Lit):
                raise _Fault(RUNTIME_TYPE_ERROR, "CONST needs a literal operand")
            d = _dest(ins.dest)
            writes.append(Write("temp", d, temps.get(d), ins.a.value))
        elif k == ir.READ:
            d = _dest(ins.dest)
            sid, cell = _cell(program, ins.a, pc)
            if cell not in storage:
                raise _Fault(UNINITIALIZED_STORAGE, f"{sid} at {cell} is read before any step stored a value there")
            reads.append((f"{sid}@{cell}", storage[cell]))
            writes.append(Write("temp", d, temps.get(d), storage[cell]))
        elif k == ir.WRITE:
            v = _temp(ins.b, temps, reads)
            sid, cell = _cell(program, ins.a, pc)
            writes.append(Write("storage", cell, storage.get(cell), v))
        elif k == ir.BIN:
            lv = _temp(ins.a, temps, reads)
            rv = _temp(ins.b, temps, reads)
            d = _dest(ins.dest)
            writes.append(Write("temp", d, temps.get(d), _binop(ins.op, lv, rv)))
        elif k == ir.UN:
            ov = _temp(ins.a, temps, reads)
            d = _dest(ins.dest)
            writes.append(Write("temp", d, temps.get(d), _unop(ins.op, ov)))
        elif k == ir.PRINT:
            out = (_temp(ins.a, temps, reads),)
        elif k == ir.LABEL:
            if not isinstance(ins.a, ir.Lab):
                raise _Fault(RUNTIME_TYPE_ERROR, "LABEL needs a label operand")
        elif k == ir.JUMP:
            _, nxt = _label_pos(program.labels(), ins.a)
        elif k == ir.CJUMP:
            cv = _temp(ins.a, temps, reads)
            if not isinstance(cv, bool):
                raise _Fault(RUNTIME_TYPE_ERROR, f"the CJUMP condition {ins.a.name} holds {sem.value_text(cv)}, which is not a boolean")
            labels = program.labels()
            for lab in (ins.b, ins.c):
                if not isinstance(lab, ir.Lab):
                    raise _Fault(RUNTIME_TYPE_ERROR, "CJUMP needs two label operands")
            sel = ins.b if cv else ins.c
            _, nxt = _label_pos(labels, sel)
            branch = Branch(ins.a.name, cv, ins.b.name, ins.c.name, sel.name)
        else:
            raise _Fault(RUNTIME_TYPE_ERROR, f"unknown instruction kind {k}")
    except _Fault as e:
        f = RuntimeFault(e.code, e.message, idx, pc, ins.text())
        return replace(state, status=FAULTED, fault=f), TraceEvent(idx, pc, ins.text(), ins.kind, tuple(reads), (), (), None, pc, FAULTED, f)
    for w in writes:
        (storage if w.space == "storage" else temps)[w.target] = w.after
    status = HALTED if nxt == n else RUNNING
    new = make_state(nxt, status, storage, temps, state.output + out, idx + 1, None)
    return new, TraceEvent(idx, pc, ins.text(), ins.kind, tuple(reads), tuple(writes), out, branch, nxt, status, None)


# ------------------------------------------------------------------------------------------------ run / replay
def run(program: ExecutionProgram, state: MachineState | None = None, policy: ExecutionPolicy = DEFAULT_POLICY, breakpoints=frozenset(),
        max_new_steps: int | None = None, skip_current_breakpoint: bool = False) -> RunResult:
    """Run until the machine stops (HALTED / FAULTED / STEP_LIMIT_REACHED), pauses BEFORE executing an instruction at a breakpoint, or `max_new_steps` is used.
    `skip_current_breakpoint` lets a run that paused at a breakpoint continue past it; afterwards every breakpoint pauses again (including in a loop)."""
    start = state if state is not None else initial_state(program, policy)
    cur = start
    events: list[TraceEvent] = []
    states = [cur]
    hit = None
    skip = skip_current_breakpoint
    while cur.status == RUNNING:
        if cur.pc in breakpoints and 0 <= cur.pc < len(program) and not skip:
            hit = cur.pc
            break
        skip = False
        if max_new_steps is not None and len(events) >= max_new_steps:
            break
        cur, ev = step(program, cur, policy)
        if ev is not None:
            events.append(ev)
            states.append(cur)
        else:
            states[-1] = cur
    return RunResult(program, policy, start, tuple(events), tuple(states), hit)


def replay(program: ExecutionProgram, policy: ExecutionPolicy = DEFAULT_POLICY) -> RunResult:
    return run(program, initial_state(program, policy), policy)


def execute(program: ExecutionProgram, policy: ExecutionPolicy = DEFAULT_POLICY) -> RunResult:
    return replay(program, policy)


# ------------------------------------------------------------------------------------------------ reconstruction and explicit edits
def apply_event(state: MachineState, event: TraceEvent) -> MachineState:
    """The state after `event`, from the state before it and the event alone (the trace is sufficient to rebuild machine state)."""
    storage, temps = state.storage_map(), state.temp_map()
    for w in event.writes:
        (storage if w.space == "storage" else temps)[w.target] = w.after
    return make_state(event.pc_after, event.status_after, storage, temps, state.output + event.output, event.step + (0 if event.fault else 1), event.fault)


def reconstruct(initial: MachineState, events, k: int) -> MachineState:
    """The state after the first `k` events."""
    cur = initial
    for ev in events[:k]:
        cur = apply_event(cur, ev)
    return cur


def set_pc(state: MachineState, pc: int) -> MachineState:
    return replace(state, pc=pc)


def set_temp(state: MachineState, name: str, value) -> MachineState:
    t = state.temp_map()
    t[name] = value
    return make_state(state.pc, state.status, state.storage_map(), t, state.output, state.step_count, state.fault)


def set_storage(state: MachineState, location: str, value) -> MachineState:
    s = state.storage_map()
    s[location] = value
    return make_state(state.pc, state.status, s, state.temp_map(), state.output, state.step_count, state.fault)


def clear_storage(state: MachineState, location: str) -> MachineState:
    s = state.storage_map()
    s.pop(location, None)
    return make_state(state.pc, state.status, s, state.temp_map(), state.output, state.step_count, state.fault)


# ------------------------------------------------------------------------------------------------ inspection
def current_instruction(program: ExecutionProgram, state: MachineState) -> str | None:
    return program.instructions[state.pc].text() if 0 <= state.pc < len(program) else None


def symbol_values(program: ExecutionProgram, state: MachineState) -> list[tuple[str, str, object]]:
    """(symbol id, location, current value) for every symbol the storage map binds."""
    st = state.storage_map()
    return [(sid, cell, st.get(cell)) for sid, cell in program.symbol_cells]


def diff(before: MachineState, after: MachineState) -> dict[str, tuple]:
    """Field -> (before, after) for every machine field that changed between two states (storage and temps per entry)."""
    out: dict[str, tuple] = {}
    for fld in ("pc", "status", "step_count"):
        if getattr(before, fld) != getattr(after, fld):
            out[fld] = (getattr(before, fld), getattr(after, fld))
    b, a = before.storage_map(), after.storage_map()
    for k in sorted(set(a) | set(b)):
        if b.get(k) != a.get(k) or (k in a) != (k in b):
            out[f"storage {k}"] = (b.get(k), a.get(k))
    b, a = before.temp_map(), after.temp_map()
    for k in sorted(set(a) | set(b)):
        if b.get(k) != a.get(k) or (k in a) != (k in b):
            out[f"temp {k}"] = (b.get(k), a.get(k))
    if before.output != after.output:
        out["output"] = (before.output, after.output)
    if before.fault != after.fault:
        out["fault"] = (before.fault.code if before.fault else None, after.fault.code if after.fault else None)
    return out
