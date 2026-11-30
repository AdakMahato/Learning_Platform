"""ForgeMachine V1: the data model of Arc 11's abstract execution machine.

The machine is an ABSTRACT model used to understand compiler-generated instructions. It is NOT a real CPU: no registers, no pipeline, no cache, no timing,
no physical addresses and no instruction encoding. Its job is to give the frozen ForgeIR V1 instructions (Arc 9) executable meaning over the frozen Arc 10
storage map.

    S_t --instruction at pc--> S_(t+1)

MACHINE STATE (`MachineState`, immutable):
    pc          index of the instruction about to execute. `pc == len(program)` means "past the last instruction".
    status      RUNNING | HALTED | FAULTED | STEP_LIMIT_REACHED
    storage     Arc 10 logical location -> value (a location absent from the mapping is UNINITIALIZED)
    temps       temporary name -> value (absent = undefined)
    output      the ordered PRINT values
    step_count  number of COMPLETED transitions (a faulting attempt is recorded in the trace but does not complete)
    fault       a structured `RuntimeFault`, or None

STATUS RULES
    * normal halt: a transition whose next pc is `len(program)` ends in HALTED (an empty program is HALTED at once);
    * FAULTED: an instruction could not execute; the successful trace prefix is preserved and the faulting attempt is the LAST trace event;
    * STEP_LIMIT_REACHED: `step_count` reached the policy budget while the machine was still RUNNING. It is NOT termination;
    * a machine that is not RUNNING never executes again until it is reset (a new initial state) or replayed.

EXECUTION TRACE (`TraceEvent`): one event per attempted instruction, in order. Within one event the effects have a fixed canonical order:
    reads (operands in operand order, then the storage read)  ->  data writes (temporary, then storage)  ->  output  ->  control transfer (branch / pc)
Machine state is what the machine IS; the trace is the record of what it DID. Any state can be rebuilt from the initial state and the events.

VALIDATION BEFORE MUTATION: every check an instruction needs (operand categories, temporaries defined, storage bound / active / initialized, divisor, label
resolution, condition type) happens before ANY state change, so a faulting step changes nothing but status and fault.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

MACHINE_VERSION = "ForgeMachine V1"
SEMANTICS_VERSION = "ForgeIR V1 execution semantics 1.0"
DEFAULT_MAX_STEPS = 1000

RUNNING, HALTED, FAULTED, STEP_LIMIT_REACHED = "RUNNING", "HALTED", "FAULTED", "STEP_LIMIT_REACHED"
STATUSES = (RUNNING, HALTED, FAULTED, STEP_LIMIT_REACHED)
STATUS_TEXT = {RUNNING: "RUNNING", HALTED: "HALTED", FAULTED: "FAULTED", STEP_LIMIT_REACHED: "STEP LIMIT"}

# ---- runtime fault categories (a fault is an EXECUTION event; lexical / syntactic / semantic / IR-validation errors happen before the machine exists)
EXECUTION_PC_ERROR = "EXECUTION_PC_ERROR"
EXECUTION_LABEL_ERROR = "EXECUTION_LABEL_ERROR"
DIVIDE_BY_ZERO = "DIVIDE_BY_ZERO"
UNINITIALIZED_TEMP = "UNINITIALIZED_TEMP"
UNINITIALIZED_STORAGE = "UNINITIALIZED_STORAGE"
INACTIVE_STORAGE_ACCESS = "INACTIVE_STORAGE_ACCESS"
RUNTIME_TYPE_ERROR = "RUNTIME_TYPE_ERROR"
STORAGE_BINDING_ERROR = "STORAGE_BINDING_ERROR"
FAULT_CODES = (EXECUTION_PC_ERROR, EXECUTION_LABEL_ERROR, DIVIDE_BY_ZERO, UNINITIALIZED_TEMP, UNINITIALIZED_STORAGE, INACTIVE_STORAGE_ACCESS, RUNTIME_TYPE_ERROR, STORAGE_BINDING_ERROR)
# ---- categories of a DIVERGENCE between two executions (not machine faults)
STEP_LIMIT = "STEP_LIMIT_REACHED"
TRACE_MISMATCH = "TRACE_MISMATCH"
OUTPUT_MISMATCH = "OUTPUT_MISMATCH"
INCIDENT_CATEGORIES = FAULT_CODES + (STEP_LIMIT, TRACE_MISMATCH, OUTPUT_MISMATCH)

FAULT_MEANING = {
    EXECUTION_PC_ERROR: "the program counter pointed outside the program",
    EXECUTION_LABEL_ERROR: "a control transfer named a label that does not resolve to exactly one position",
    DIVIDE_BY_ZERO: "an integer division had a zero divisor",
    UNINITIALIZED_TEMP: "an instruction read a temporary no earlier step had defined",
    UNINITIALIZED_STORAGE: "an instruction read a storage location nothing had written yet",
    INACTIVE_STORAGE_ACCESS: "an instruction touched storage whose scope is not active at that instruction",
    RUNTIME_TYPE_ERROR: "an operand had the wrong category or type for the instruction",
    STORAGE_BINDING_ERROR: "a symbol the instruction names has no location in the storage map",
}
FAULT_INVARIANT = {
    EXECUTION_PC_ERROR: "the program counter always names an instruction, or the position just past the last one",
    EXECUTION_LABEL_ERROR: "every jump target resolves to exactly one label position",
    DIVIDE_BY_ZERO: "integer division is only defined for a non-zero divisor",
    UNINITIALIZED_TEMP: "a temporary is defined by an earlier executed step before any step reads it",
    UNINITIALIZED_STORAGE: "a location holds a value before any step reads it",
    INACTIVE_STORAGE_ACCESS: "a symbol's storage is only accessed while its scope is active",
    RUNTIME_TYPE_ERROR: "each instruction receives operands of the category and type its semantics require",
    STORAGE_BINDING_ERROR: "every symbol an instruction accesses is bound to a location by the storage map",
}

# the documented effect of each ForgeIR instruction kind (used by teaching tables; the machine's step function is the executable truth)
INSTRUCTION_EFFECTS: dict[str, dict[str, str]] = {
    "CONST": {"data": "a literal becomes the value of a temporary", "storage": "temp written", "output": "none", "control": "pc + 1", "faults": "none"},
    "READ": {"data": "the value held in a symbol's location is copied into a temporary", "storage": "temp written; location read", "output": "none", "control": "pc + 1",
             "faults": "UNINITIALIZED_STORAGE, INACTIVE_STORAGE_ACCESS, STORAGE_BINDING_ERROR"},
    "WRITE": {"data": "a temporary's value replaces the value held in a symbol's location", "storage": "location written; temp read", "output": "none", "control": "pc + 1",
              "faults": "UNINITIALIZED_TEMP, INACTIVE_STORAGE_ACCESS, STORAGE_BINDING_ERROR"},
    "BIN": {"data": "two temporaries are combined into a new temporary", "storage": "temp written; two temps read", "output": "none", "control": "pc + 1",
            "faults": "UNINITIALIZED_TEMP, DIVIDE_BY_ZERO, RUNTIME_TYPE_ERROR"},
    "UN": {"data": "one temporary is transformed into a new temporary", "storage": "temp written; one temp read", "output": "none", "control": "pc + 1",
           "faults": "UNINITIALIZED_TEMP, RUNTIME_TYPE_ERROR"},
    "PRINT": {"data": "a temporary's value is read", "storage": "temp read", "output": "the value is appended to the output", "control": "pc + 1", "faults": "UNINITIALIZED_TEMP"},
    "LABEL": {"data": "none", "storage": "none", "output": "none", "control": "pc + 1 (a label is a position, not a computation)", "faults": "none"},
    "JUMP": {"data": "none", "storage": "none", "output": "none", "control": "pc becomes the position of the target label", "faults": "EXECUTION_LABEL_ERROR"},
    "CJUMP": {"data": "a condition temporary is read", "storage": "temp read", "output": "none", "control": "pc becomes the position of the true label if the condition is true, otherwise of the false label",
              "faults": "UNINITIALIZED_TEMP, RUNTIME_TYPE_ERROR, EXECUTION_LABEL_ERROR"},
}


def temp_key(name: str) -> tuple:
    d = "".join(ch for ch in name if ch.isdigit())
    return (0, int(d), name) if d else (1, 0, name)


_LOC = re.compile(r"^(F\d+)\.(slot|temp)(\d+)$")


def loc_key(loc: str) -> tuple:
    m = _LOC.match(loc)
    return (m.group(1), 0 if m.group(2) == "slot" else 1, int(m.group(3))) if m else (loc, 2, 0)


def value_text(v) -> str:
    if v is None:
        return "(undefined)"
    return "true" if v is True else "false" if v is False else str(v)


@dataclass(frozen=True)
class ExecutionPolicy:
    """The execution budget. A run never exceeds `max_steps` completed transitions: a program that is still RUNNING at the budget ends STEP_LIMIT_REACHED."""
    max_steps: int = DEFAULT_MAX_STEPS


@dataclass(frozen=True)
class RuntimeFault:
    code: str
    message: str
    step: int                 # index of the attempted step (== step_count when it happened)
    pc: int
    instruction: str | None

    @property
    def meaning(self) -> str:
        return FAULT_MEANING.get(self.code, "")

    @property
    def invariant(self) -> str:
        return FAULT_INVARIANT.get(self.code, "")


@dataclass(frozen=True)
class MachineState:
    pc: int
    status: str
    storage: tuple[tuple[str, object], ...] = ()
    temps: tuple[tuple[str, object], ...] = ()
    output: tuple = ()
    step_count: int = 0
    fault: RuntimeFault | None = None

    def storage_map(self) -> dict[str, object]:
        return dict(self.storage)

    def temp_map(self) -> dict[str, object]:
        return dict(self.temps)

    def output_text(self) -> tuple[str, ...]:
        return tuple(value_text(v) for v in self.output)

    @property
    def running(self) -> bool:
        return self.status == RUNNING


def make_state(pc: int, status: str, storage: dict, temps: dict, output: tuple, step_count: int, fault: RuntimeFault | None) -> MachineState:
    return MachineState(pc, status, tuple(sorted(storage.items(), key=lambda kv: loc_key(kv[0]))), tuple(sorted(temps.items(), key=lambda kv: temp_key(kv[0]))), tuple(output), step_count, fault)


@dataclass(frozen=True)
class Write:
    space: str                # "storage" | "temp"
    target: str               # location text or temporary name
    before: object
    after: object


@dataclass(frozen=True)
class Branch:
    cond: str
    value: object
    true_label: str
    false_label: str
    selected: str


@dataclass(frozen=True)
class TraceEvent:
    step: int
    pc_before: int
    instruction: str | None
    kind: str | None
    reads: tuple[tuple[str, object], ...]
    writes: tuple[Write, ...]
    output: tuple
    branch: Branch | None
    pc_after: int
    status_after: str
    fault: RuntimeFault | None = None

    @property
    def faulted(self) -> bool:
        return self.fault is not None


@dataclass(frozen=True)
class ExecutionProgram:
    """What the machine executes: the ForgeIR instructions plus the Arc 10 storage binding. Immutable and hashable; every mutable thing lives in a MachineState."""
    instructions: tuple                                   # tuple[cc_arc9_ir_model.Instr]
    symbol_cells: tuple[tuple[str, str], ...] = ()        # symbol id -> Arc 10 location text
    temp_cells: tuple[tuple[str, str], ...] = ()          # temporary name -> Arc 10 location text (display / binding)
    symbol_scopes: tuple[tuple[str, str], ...] = ()       # symbol id -> declaring scope id
    scope_parents: tuple[tuple[str, str | None], ...] = ()
    scope_of_instr: tuple[str, ...] = ()                  # instruction index -> innermost scope id (empty when the program has no scope information)
    source: str | None = None
    name: str = ""
    storage_fingerprint: str = ""
    runtime_fingerprint: str = ""

    def __len__(self) -> int:
        return len(self.instructions)

    def cell_of(self, sid: str) -> str | None:
        return dict(self.symbol_cells).get(sid)

    def labels(self) -> dict[str, int]:
        out: dict[str, int] = {}
        for n, i in enumerate(self.instructions):
            if i.kind == "LABEL" and hasattr(i.a, "name"):
                out.setdefault(i.a.name, n)
        return out

    def duplicate_labels(self) -> tuple[str, ...]:
        seen, dup = set(), []
        for i in self.instructions:
            if i.kind == "LABEL" and hasattr(i.a, "name"):
                if i.a.name in seen and i.a.name not in dup:
                    dup.append(i.a.name)
                seen.add(i.a.name)
        return tuple(dup)

    def chain(self, scope_id: str) -> tuple[str, ...]:
        parents = dict(self.scope_parents)
        out, cur = [], scope_id
        while cur is not None and cur in parents:
            out.append(cur)
            cur = parents[cur]
        return tuple(reversed(out))

    def active_at(self, pc: int, sid: str) -> bool:
        """Is the storage of symbol `sid` active at instruction `pc`? A symbol's storage is active exactly when its declaring scope encloses the instruction."""
        if not self.scope_of_instr or not (0 <= pc < len(self.scope_of_instr)):
            return True
        sc = dict(self.symbol_scopes).get(sid)
        return sc is None or sc in self.chain(self.scope_of_instr[pc])

    def texts(self) -> tuple[str, ...]:
        return tuple(i.text() for i in self.instructions)
