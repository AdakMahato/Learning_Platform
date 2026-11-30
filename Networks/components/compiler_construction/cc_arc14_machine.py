"""ForgeCPU-1: the executable target machine. A deterministic, bounded small-step interpreter of ForgeASM (see `cc_arc14_isa` for the contract).

    S_t --instruction at PC--> S_(t+1)

STATE (`State`, immutable): PC; the six registers (an integer, or None while UNDEFINED); memory (location -> integer, a location absent from the mapping is UNINITIALIZED); the ordered output (each entry an
integer plus the type tag of the PRINT that produced it); the status RUNNING | HALTED | FAULTED | STEP_LIMIT_REACHED; the fault; the number of COMPLETED steps.

EXECUTION RULES
    * validation comes first: a program that does not validate is not run as current (`execute` reports it as FAULTED before step 0 with the validator's first issue);
    * a step validates everything it needs BEFORE it changes anything, so a faulting step changes nothing but status and fault;
    * running off the end of the program without HALT is a fault (EXECUTION_PC_ERROR): ForgeCPU does not guess that the program is finished;
    * the step budget bounds every run: STEP_LIMIT_REACHED is NOT termination;
    * arithmetic is on mathematical integers (no wraparound); DIV truncates toward zero and a zero divisor is DIVIDE_BY_ZERO; comparisons and boolean operations produce 0 or 1;
    * a trace event (`Event`) records one attempted step: the PC, the instruction, the registers and memory it read, what it wrote (before -> after), the output, and the PC that followed.
There is no randomness, no clock and no hidden state: the same program, memory and input always give the same run.
"""

from __future__ import annotations

from dataclasses import dataclass

from components.compiler_construction import cc_arc14_isa as ISA

MACHINE_VERSION = "ForgeCPU-1 machine 1.0"
DEFAULT_MAX_STEPS = 20000

RUNNING, HALTED, FAULTED, STEP_LIMIT_REACHED = "RUNNING", "HALTED", "FAULTED", "STEP_LIMIT_REACHED"
STATUSES = (RUNNING, HALTED, FAULTED, STEP_LIMIT_REACHED)
STATUS_TEXT = {RUNNING: "RUNNING", HALTED: "HALTED", FAULTED: "FAULTED", STEP_LIMIT_REACHED: "STEP LIMIT"}

DIVIDE_BY_ZERO = "DIVIDE_BY_ZERO"
UNINITIALIZED_STORAGE = "UNINITIALIZED_STORAGE"
UNINITIALIZED_REGISTER = "UNINITIALIZED_REGISTER"
EXECUTION_PC_ERROR = "EXECUTION_PC_ERROR"
EXECUTION_LABEL_ERROR = "EXECUTION_LABEL_ERROR"
INVALID_REGISTER = "INVALID_REGISTER"
INVALID_LOCATION = "INVALID_LOCATION"
INPUT_EXHAUSTED = "INPUT_EXHAUSTED"
INVALID_PROGRAM = "INVALID_PROGRAM"
FAULT_CODES = (DIVIDE_BY_ZERO, UNINITIALIZED_STORAGE, UNINITIALIZED_REGISTER, EXECUTION_PC_ERROR, EXECUTION_LABEL_ERROR, INVALID_REGISTER, INVALID_LOCATION, INPUT_EXHAUSTED, INVALID_PROGRAM)
FAULT_MEANING = {
    DIVIDE_BY_ZERO: "a DIV had a zero divisor",
    UNINITIALIZED_STORAGE: "a LOAD read a memory location nothing had written yet",
    UNINITIALIZED_REGISTER: "an instruction read a register nothing had written yet",
    EXECUTION_PC_ERROR: "the PC pointed outside the program (for example the program ran off its end without HALT)",
    EXECUTION_LABEL_ERROR: "a jump named a label that is not defined",
    INVALID_REGISTER: "an instruction named a register that does not exist",
    INVALID_LOCATION: "an instruction named a memory location that is not a frame location",
    INPUT_EXHAUSTED: "a READ found no input value",
    INVALID_PROGRAM: "the assembled program did not validate, so it was never run",
}
# the fault categories that mean the SAME thing as an Arc 11 ForgeMachine fault (used by backend equivalence)
SHARED_FAULTS = {DIVIDE_BY_ZERO: "DIVIDE_BY_ZERO", UNINITIALIZED_STORAGE: "UNINITIALIZED_STORAGE"}


@dataclass(frozen=True)
class Fault:
    code: str
    pc: int
    message: str


@dataclass(frozen=True)
class State:
    pc: int
    regs: tuple[int | None, ...]
    mem: tuple[tuple[str, int], ...]
    output: tuple[tuple[int, str | None], ...]
    status: str
    fault: Fault | None
    steps: int
    inputs: tuple[int, ...] = ()

    def reg(self, r: str) -> int | None:
        return self.regs[ISA.REGISTERS.index(r)]

    def memory(self) -> dict[str, int]:
        return dict(self.mem)

    def output_text(self) -> tuple[str, ...]:
        return tuple(_fmt(v, ty) for v, ty in self.output)

    @property
    def running(self) -> bool:
        return self.status == RUNNING


def _fmt(v: int, ty: str | None) -> str:
    return ("true" if v else "false") if ty == "bool" else str(v)


def initial_state(memory: dict[str, int] | None = None, registers: dict[str, int] | None = None, inputs: tuple[int, ...] = ()) -> State:
    regs = [None] * ISA.NUM_REGISTERS
    for r, v in (registers or {}).items():
        if r in ISA.REGISTERS:
            regs[ISA.REGISTERS.index(r)] = int(v)
    mem = tuple(sorted(((k, int(v)) for k, v in (memory or {}).items() if ISA.is_location(k)), key=lambda kv: ISA.loc_sort_key(kv[0])))
    return State(0, tuple(regs), mem, (), RUNNING, None, 0, tuple(inputs))


@dataclass(frozen=True)
class Event:
    """One attempted step. `reads` and `writes` use 'R3' / 'F0.slot1' / 'PC' as the place; a write is (place, before, after)."""
    n: int                                      # 1-based step number (counts attempts, including a faulting one)
    pc: int
    text: str
    reads: tuple[tuple[str, int | None], ...]
    writes: tuple[tuple[str, int | None, int | None], ...]
    output: tuple[int, str | None] | None
    pc_after: int | None
    branch: str | None                          # 'taken' | 'not taken' | 'jump' | None
    fault: Fault | None


@dataclass(frozen=True)
class Run:
    program: ISA.Assembled
    initial: State
    final: State
    events: tuple[Event, ...]
    max_steps: int

    @property
    def output(self) -> tuple[str, ...]:
        return self.final.output_text()

    @property
    def pcs(self) -> tuple[int, ...]:
        return tuple(e.pc for e in self.events)


def _setmem(mem: tuple[tuple[str, int], ...], loc: str, v: int) -> tuple[tuple[str, int], ...]:
    d = dict(mem)
    d[loc] = v
    return tuple(sorted(d.items(), key=lambda kv: ISA.loc_sort_key(kv[0])))


def _setreg(regs: tuple[int | None, ...], r: str, v: int) -> tuple[int | None, ...]:
    out = list(regs)
    out[ISA.REGISTERS.index(r)] = v
    return tuple(out)


def _div(a: int, b: int) -> int:
    q = abs(a) // abs(b)
    return q if (a >= 0) == (b >= 0) else -q


def step(prog: ISA.Assembled, st: State) -> tuple[State, Event | None]:
    """Execute ONE instruction. Returns the next state and the event (None when the machine is not RUNNING)."""
    if st.status != RUNNING:
        return st, None
    n = st.steps + 1
    if not (0 <= st.pc < len(prog.instrs)):
        f = Fault(EXECUTION_PC_ERROR, st.pc, f"PC {st.pc} is outside the program (it has {len(prog.instrs)} instructions)")
        return State(st.pc, st.regs, st.mem, st.output, FAULTED, f, st.steps, st.inputs), Event(n, st.pc, "(no instruction)", (), (), None, None, None, f)
    ins = prog.instrs[st.pc]
    labels = prog.label_map()
    text = ins.text()

    def fault(code: str, msg: str, reads=()) -> tuple[State, Event]:
        f = Fault(code, st.pc, msg)
        return State(st.pc, st.regs, st.mem, st.output, FAULTED, f, st.steps, st.inputs), Event(n, st.pc, text, tuple(reads), (), None, None, None, f)

    # operand validity first
    for r in (ins.rd, ins.ra, ins.rb):
        if r is not None and not ISA.is_register(r):
            return fault(INVALID_REGISTER, f"`{r}` is not a register")
    if ins.op in ("LOAD", "STORE") and not ISA.is_location(ins.loc):
        return fault(INVALID_LOCATION, f"`{ins.loc}` is not a memory location")
    reads: list[tuple[str, int | None]] = []
    vals: dict[str, int] = {}
    for r in ins.reads():
        v = st.reg(r)
        if v is None:
            return fault(UNINITIALIZED_REGISTER, f"{r} was read before anything wrote it", reads)
        vals[r] = v
        reads.append((r, v))
    nxt = st.pc + 1
    regs, mem, out, status = st.regs, st.mem, st.output, RUNNING
    writes: list[tuple[str, int | None, int | None]] = []
    outv: tuple[int, str | None] | None = None
    branch: str | None = None
    inputs = st.inputs
    o = ins.op

    def wreg(r: str, v: int) -> None:
        nonlocal regs
        writes.append((r, st.reg(r), v))
        regs = _setreg(regs, r, v)

    if o == "LI":
        wreg(ins.rd, ins.imm)
    elif o == "MOV":
        wreg(ins.rd, vals[ins.ra])
    elif o == "LOAD":
        m = dict(st.mem)
        if ins.loc not in m:
            return fault(UNINITIALIZED_STORAGE, f"{ins.loc} was read before anything wrote it", reads)
        reads.append((ins.loc, m[ins.loc]))
        wreg(ins.rd, m[ins.loc])
    elif o == "STORE":
        writes.append((ins.loc, dict(st.mem).get(ins.loc), vals[ins.ra]))
        mem = _setmem(mem, ins.loc, vals[ins.ra])
    elif o in ISA.ARITH:
        a, b = vals[ins.ra], vals[ins.rb]
        if o == "DIV" and b == 0:
            return fault(DIVIDE_BY_ZERO, "division by zero", reads)
        wreg(ins.rd, a + b if o == "ADD" else a - b if o == "SUB" else a * b if o == "MUL" else _div(a, b))
    elif o == "NEG":
        wreg(ins.rd, -vals[ins.ra])
    elif o in ISA.COMPARE:
        a, b = vals[ins.ra], vals[ins.rb]
        wreg(ins.rd, int({"CMPEQ": a == b, "CMPNE": a != b, "CMPLT": a < b, "CMPLE": a <= b, "CMPGT": a > b, "CMPGE": a >= b}[o]))
    elif o in ISA.BOOL2:
        a, b = vals[ins.ra], vals[ins.rb]
        wreg(ins.rd, int((a != 0 and b != 0) if o == "AND" else (a != 0 or b != 0)))
    elif o == "NOT":
        wreg(ins.rd, int(vals[ins.ra] == 0))
    elif o == "JMP":
        if ins.label not in labels:
            return fault(EXECUTION_LABEL_ERROR, f"the label {ins.label} is not defined", reads)
        nxt, branch = labels[ins.label], "jump"
        writes.append(("PC", st.pc, nxt))
    elif o == "BRZ":
        if ins.label not in labels:
            return fault(EXECUTION_LABEL_ERROR, f"the label {ins.label} is not defined", reads)
        if vals[ins.ra] == 0:
            nxt, branch = labels[ins.label], "taken"
        else:
            branch = "not taken"
        writes.append(("PC", st.pc, nxt))
    elif o == "READ":
        if not st.inputs:
            return fault(INPUT_EXHAUSTED, "READ found no input value", reads)
        wreg(ins.rd, st.inputs[0])
        inputs = st.inputs[1:]
    elif o == "PRINT":
        outv = (vals[ins.ra], ins.ty)
        out = st.output + (outv,)
    elif o == "HALT":
        status = HALTED
    else:                                                   # pragma: no cover - validated opcodes only
        return fault(INVALID_PROGRAM, f"unknown instruction {o}")
    new = State(nxt, regs, mem, out, status, None, st.steps + 1, inputs)
    return new, Event(n, st.pc, text, tuple(reads), tuple(writes), outv, nxt if status == RUNNING else None, branch, None)


def run(prog: ISA.Assembled, state: State | None = None, max_steps: int = DEFAULT_MAX_STEPS) -> Run:
    st0 = state or initial_state()
    st, events = st0, []
    while st.status == RUNNING:
        if st.steps >= max_steps:
            st = State(st.pc, st.regs, st.mem, st.output, STEP_LIMIT_REACHED, None, st.steps, st.inputs)
            break
        st, ev = step(prog, st)
        if ev is not None:
            events.append(ev)
    return Run(prog, st0, st, tuple(events), max_steps)


def execute(items, memory: dict[str, int] | None = None, inputs: tuple[int, ...] = (), max_steps: int = DEFAULT_MAX_STEPS) -> Run:
    """Assemble, validate and run a program given as items (instructions and labels). An invalid program is reported FAULTED(INVALID_PROGRAM) at step 0 and is never run."""
    prog = ISA.assemble(items)
    issues = ISA.validate(items)
    st0 = initial_state(memory, None, inputs)
    if issues:
        f = Fault(INVALID_PROGRAM, 0, f"{issues[0].code}: {issues[0].message}")
        return Run(prog, st0, State(0, st0.regs, st0.mem, (), FAULTED, f, 0, inputs), (), max_steps)
    return run(prog, st0, max_steps)


def fold(items, actions: list, memory: dict[str, int] | None = None, registers: dict[str, int] | None = None, inputs: tuple[int, ...] = (), max_steps: int = DEFAULT_MAX_STEPS):
    """Replay a learner's actions ("step",) / ("run",) / ("reset",) on a program: returns (prog, state, events, issues). Pure: the same actions always give the same machine."""
    prog = ISA.assemble(items)
    issues = ISA.validate(items)
    st = initial_state(memory, registers, inputs)
    events: list[Event] = []
    if issues:
        return prog, st, tuple(events), issues
    for act in actions:
        if act[0] == "step" and st.status == RUNNING:
            st, ev = step(prog, st)
            if ev is not None:
                events.append(ev)
        elif act[0] == "run":
            while st.status == RUNNING:
                if st.steps >= max_steps:
                    st = State(st.pc, st.regs, st.mem, st.output, STEP_LIMIT_REACHED, None, st.steps, st.inputs)
                    break
                st, ev = step(prog, st)
                if ev is not None:
                    events.append(ev)
        elif act[0] == "reset":
            st, events = initial_state(memory, registers, inputs), []
    return prog, st, tuple(events), issues


# ---------------------------------------------------------------------------------------------------- cost
@dataclass(frozen=True)
class Cost:
    static: int                 # instructions in the listing (labels are not instructions)
    dynamic: int                # completed machine steps of one run
    loads: int                  # executed LOADs
    stores: int
    spill_stores: int           # executed STOREs to F0.spillN
    spill_loads: int
    status: str


def cost_of(run_: Run) -> Cost:
    ev = [e for e in run_.events if e.fault is None]
    def is_(e: Event, op: str, spill: bool) -> bool:
        return e.text.startswith(op + " ") and ("F0.spill" in e.text) == spill
    return Cost(len(run_.program.instrs), run_.final.steps, sum(1 for e in ev if e.text.startswith("LOAD ")), sum(1 for e in ev if e.text.startswith("STORE ")),
                sum(1 for e in ev if is_(e, "STORE", True)), sum(1 for e in ev if is_(e, "LOAD", True)), run_.final.status)
