"""ForgeCPU-1 code generation: ForgeIR (Arc 9) over the Arc 10 storage binding -> ForgeASM.

    ForgeIR instruction  --(instruction selection)-->  target instructions   with operands chosen by --(storage lowering)--> F0.slotN / F0.tempN / registers   and control flow by --(label resolution)--> labels

THE BACKEND CONTRACT (the document the production generator and every test are written from)
  * INPUT: an `ExecutionProgram` (ForgeIR instructions + the Arc 10 storage map). ForgeIR is NOT machine code: no IR instruction is executable on ForgeCPU until it is lowered. The IR's own semantics win: `&&` and `||`
    are ordinary (eager) BIN instructions in ForgeIR, so they lower to AND / OR; a CJUMP is the only conditional branch.
  * INSTRUCTION SELECTION (one rule per IR kind; rule ids are recorded in provenance):  CONST -> LI;  READ t, S -> LOAD from S's slot;  WRITE S, t -> STORE to S's slot;  BIN -> the arithmetic / comparison /
    boolean opcode of its operator (the FIRST IR operand is the FIRST source register: SUB and DIV are not commutative);  UN ! -> NOT;  PRINT -> PRINT with a type tag;  LABEL -> a label;  JUMP -> JMP;
    CJUMP c, T, F -> BRZ c, F then JMP T (the JMP is omitted when T is the label that immediately follows: fall-through), or, under the `branch-true` shape, NOT then BRZ to T with F falling through.
  * STORAGE LOWERING: a semantic symbol's canonical storage is its Arc 10 location (F0.slotN); a temporary's is F0.tempN. Registers are an optimization over this: a value in a register is a COPY of a value whose
    canonical home is in memory. Spill slots (F0.spillN) are backend storage, not program variables.
  * ALLOCATIONS (`policy.allocation`): `memory` keeps every temporary in canonical storage (correct and slow: the correctness oracle for the register backend); `registers` is the block-local allocator of
    `cc_arc14_regalloc`.
  * DETERMINISM: no randomness, no clock, no object identity, no dictionary-order dependence; labels are the IR's labels; fingerprints hash the listing. The same inputs always give the same ForgeASM.
  * PROVENANCE: every emitted item records the IR instruction it came from, that instruction's source span, the rule that selected it, the operands chosen, the storage operand, the basic block, the pass and the
    artifact fingerprint. It is produced WHILE generating, never reconstructed.
  * STALENESS: a backend input that depends on an analysis carries the analysis' fingerprint; an analysis whose program fingerprint differs from the IR being compiled is STALE and refused (`StaleArtifactError`)
    unless a policy explicitly bypasses the gate (a release script that skipped it: Arc 14's capstone models exactly that).
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field, replace

from components.compiler_construction import cc_arc9_cfg_model as cfgm
from components.compiler_construction import cc_arc9_ir_model as ir
from components.compiler_construction import cc_arc14_isa as ISA
from components.compiler_construction.cc_arc11_model import ExecutionProgram

CODEGEN_VERSION = "ForgeCPU-1 codegen 1.0"
MEMORY, REGISTERS = "memory", "registers"
BRANCH_FALSE, BRANCH_TRUE = "branch-false", "branch-true"
BRANCH_SHAPES = (BRANCH_FALSE, BRANCH_TRUE)

# deliberately wrong generator behaviors (policy flags of the SAME generator; the capstone and the mutation tests use them)
D_SWAP_NONCOMMUTATIVE = "SWAP_NONCOMMUTATIVE_OPERANDS"
D_INVERT_BRANCH = "INVERT_BRANCH"
D_WRONG_LABEL = "WRONG_BRANCH_LABEL"
D_NAME_COLLAPSE = "STORAGE_BY_SPELLING"
D_MISSING_RELOAD = "MISSING_RELOAD"
D_MISSING_SPILL = "MISSING_SPILL"
D_WRONG_SPILL_VICTIM = "SPILL_A_LIVE_OPERAND"
D_MISSING_STORE = "MISSING_CANONICAL_STORE"
D_WRONG_COMPARE = "WRONG_COMPARISON_OPCODE"
D_WRONG_SLOT = "OFF_BY_ONE_SLOT"
D_WRONG_BOOL = "WRONG_BOOLEAN_OPCODE"
DEFECTS = (D_SWAP_NONCOMMUTATIVE, D_INVERT_BRANCH, D_WRONG_LABEL, D_NAME_COLLAPSE, D_MISSING_RELOAD, D_MISSING_SPILL, D_WRONG_SPILL_VICTIM, D_MISSING_STORE, D_WRONG_COMPARE, D_WRONG_SLOT, D_WRONG_BOOL)

# rule ids (instruction selection and allocation)
R_CONST, R_READ, R_WRITE, R_ARITH, R_COMPARE, R_BOOL, R_NOT, R_PRINT, R_LABEL, R_JUMP, R_CJUMP, R_CJUMP_FT, R_CJUMP_NOT, R_HALT = (
    "SEL_CONST_LI", "SEL_READ_LOAD", "SEL_WRITE_STORE", "SEL_BIN_ARITH", "SEL_BIN_COMPARE", "SEL_BIN_BOOL", "SEL_UN_NOT", "SEL_PRINT", "SEL_LABEL", "SEL_JUMP", "SEL_CJUMP_BRZ_JMP", "SEL_CJUMP_FALLTHROUGH",
    "SEL_CJUMP_NOT_BRZ", "SEL_HALT")
R_TEMP_STORE, R_TEMP_LOAD, R_LIVEIN, R_RELOAD, R_SPILL, R_MATERIALIZE = "ST_TEMP_STORE", "ST_TEMP_LOAD", "RA_LIVE_IN_LOAD", "RA_RELOAD", "RA_SPILL", "RA_MATERIALIZE"
SELECTION_RULES = {
    R_CONST: "CONST t, v  ->  LI rd, v", R_READ: "READ t, S  ->  LOAD rd, S's slot", R_WRITE: "WRITE S, t  ->  STORE S's slot, rs", R_ARITH: "BIN + - * /  ->  ADD SUB MUL DIV rd, ra, rb (operand order is IR order)",
    R_COMPARE: "BIN == != < <= > >=  ->  CMPEQ CMPNE CMPLT CMPLE CMPGT CMPGE rd, ra, rb", R_BOOL: "BIN && ||  ->  AND OR rd, ra, rb", R_NOT: "UN !  ->  NOT rd, rs", R_PRINT: "PRINT t  ->  PRINT rs ;type",
    R_LABEL: "LABEL L  ->  the label L", R_JUMP: "JUMP L  ->  JMP L", R_CJUMP: "CJUMP c, T, F  ->  BRZ c, F ; JMP T", R_CJUMP_FT: "CJUMP c, T, F with T next  ->  BRZ c, F (T falls through)",
    R_CJUMP_NOT: "CJUMP c, T, F with F next  ->  NOT n, c ; BRZ n, T (F falls through)", R_HALT: "end of program  ->  HALT",
    R_TEMP_STORE: "a temporary's value -> its canonical F0.tempN", R_TEMP_LOAD: "an operand temporary <- its canonical F0.tempN", R_LIVEIN: "a value live into the block is loaded from its canonical storage",
    R_RELOAD: "a spilled value is loaded back from its spill slot before its use", R_SPILL: "a value is stored to a spill slot to free its register", R_MATERIALIZE: "a value live out of the block is stored to its canonical storage",
}


class StaleArtifactError(Exception):
    """A downstream artifact was asked to consume an upstream artifact computed for something else."""

    def __init__(self, message: str, evidence: tuple[str, ...] = ()):
        super().__init__(message)
        self.evidence = evidence


@dataclass(frozen=True)
class BackendPolicy:
    allocation: str = REGISTERS
    branch_shape: str = BRANCH_FALSE
    num_registers: int = ISA.NUM_REGISTERS
    defects: tuple[str, ...] = ()
    allow_stale: bool = False

    @property
    def faithful(self) -> bool:
        return not self.defects and not self.allow_stale


DEFAULT_POLICY = BackendPolicy()
MEMORY_POLICY = BackendPolicy(allocation=MEMORY)


def _h(*parts) -> str:
    h = hashlib.sha1()
    for p in parts:
        h.update(("|" + str(p)).encode("utf-8"))
    return h.hexdigest()[:12]


def policy_fp(policy: BackendPolicy) -> str:
    return _h(CODEGEN_VERSION, ISA.ISA_VERSION, policy.allocation, policy.branch_shape, policy.num_registers)         # defects are NOT part of the contract: a defect is a deviation from it


def ir_fp(program: ExecutionProgram) -> str:
    return _h("IR", *[i.text() for i in program.instructions])


def storage_fp(program: ExecutionProgram) -> str:
    return _h("ST", *sorted(program.symbol_cells), "T", *sorted(program.temp_cells))


def listing_fp(items) -> str:
    return _h("ASM", *ISA.texts(items))


# ---------------------------------------------------------------------------------------------------- provenance
@dataclass(frozen=True)
class Prov:
    """Where one target item came from. `ir_index` is None only for the final HALT and for allocator-generated items that serve a whole block (their `ir_index` still names the instruction that needed them)."""
    aid: int                               # target item id: the position in the item list
    ir_index: int | None
    span: tuple[int, int] | None
    rule: str
    operands: tuple[str, ...]              # the allocated operands (registers) the item uses
    storage: str | None                    # the memory operand, if any
    block: str | None
    pass_: str
    fp: str                                # the artifact fingerprint of the listing this item belongs to
    note: str = ""
    reads: tuple[tuple[str, str], ...] = ()      # (value, register): the value each SOURCE register is supposed to hold when this item executes
    defines: tuple[tuple[str, str], ...] = ()    # (register, value): the value the destination register holds afterwards


@dataclass(frozen=True)
class AllocEvent:
    """One decision of the register allocator (for the pressure / spill visuals and the audits)."""
    ir_index: int
    block: str
    kind: str                              # assign | release | spill | reload | live-in | materialize | evict-clean
    value: str
    reg: str | None
    where: str | None                      # a memory location (spill slot / canonical storage)
    why: str
    pressure: int                          # temporaries resident in registers just after this decision
    candidates: tuple[tuple[str, int], ...] = ()      # for a spill: (value, next use) of every candidate victim


@dataclass(frozen=True)
class Generated:
    program: ExecutionProgram
    policy: BackendPolicy
    items: tuple[ISA.Item, ...]
    prov: tuple[Prov, ...]
    types: tuple[tuple[str, str], ...]
    events: tuple[AllocEvent, ...]
    ir_fp: str
    storage_fp: str
    analysis_fp: str | None
    backend_fp: str
    target_fp: str
    spill_slots: int = 0

    def asm(self) -> ISA.Assembled:
        return ISA.assemble(self.items)

    def listing(self) -> str:
        return ISA.listing(self.items)

    def prov_of(self, aid: int) -> Prov:
        return self.prov[aid]

    def instr_aids(self) -> tuple[int, ...]:
        return tuple(k for k, it in enumerate(self.items) if isinstance(it, ISA.Instr))

    def pc_to_aid(self) -> tuple[int, ...]:
        return self.instr_aids()

    def type_map(self) -> dict[str, str]:
        return dict(self.types)


# ---------------------------------------------------------------------------------------------------- facts about the IR program
def infer_types(program: ExecutionProgram) -> dict[str, str]:
    """Static type of every temporary and symbol ('int' | 'bool'), from the IR itself: literals carry their type, comparisons and boolean operators give bool, arithmetic gives int, a READ has its symbol's type and
    a WRITE gives its symbol the temporary's type. (ForgeIR is already type-checked upstream; this only RECOVERS the types the target needs, because registers hold bare integers.)"""
    ty: dict[str, str] = {}
    for _ in range(len(program.instructions) + 2):
        changed = False
        for i in program.instructions:
            new = None
            if i.kind == ir.CONST and isinstance(i.a, ir.Lit):
                new = (i.dest.name, i.a.ty)
            elif i.kind == ir.READ and isinstance(i.a, ir.Sym) and i.a.sid in ty:
                new = (i.dest.name, ty[i.a.sid])
            elif i.kind == ir.WRITE and isinstance(i.a, ir.Sym) and isinstance(i.b, ir.Temp) and i.b.name in ty:
                new = (i.a.sid, ty[i.b.name])
            elif i.kind == ir.BIN:
                new = (i.dest.name, "int" if i.op in ("+", "-", "*", "/") else "bool")
            elif i.kind == ir.UN:
                new = (i.dest.name, "bool")
            if new is not None and ty.get(new[0]) != new[1]:
                ty[new[0]] = new[1]
                changed = True
        if not changed:
            break
    return ty


def symbol_loc(program: ExecutionProgram, sid: str) -> str:
    loc = dict(program.symbol_cells).get(sid)
    if loc is None:
        raise KeyError(f"the symbol {sid} has no storage location in the storage map")
    return loc


def temp_loc(program: ExecutionProgram, name: str) -> str:
    loc = dict(program.temp_cells).get(name)
    if loc is not None:
        return loc
    digits = "".join(c for c in name if c.isdigit())
    return f"F0.temp{int(digits or 0)}"


def names_of(program: ExecutionProgram) -> dict[str, str]:
    """symbol id -> its spelling in the source (an IR-level program has none: the id itself)."""
    try:
        from components.compiler_construction import cc_arc13_defuse as DU
        return dict(DU.names_of(program))
    except Exception:       # noqa: BLE001 - spelling is only used by the deliberately wrong spelling-based lowering
        return {}


def cfg_of(program: ExecutionProgram) -> cfgm.CFG:
    return cfgm.build_cfg(ir.IRUnit(tuple(program.instructions)))


def labels_at(program: ExecutionProgram, index: int) -> tuple[str, ...]:
    out, k = [], index
    while k < len(program.instructions) and program.instructions[k].kind == ir.LABEL:
        out.append(program.instructions[k].a.name)
        k += 1
    return tuple(out)


def lit_value(v) -> int:
    return int(bool(v)) if isinstance(v, bool) else int(v)


# ---------------------------------------------------------------------------------------------------- the emitter and the selection rules
class Emitter:
    """Collects the items and their provenance. One emitter per generation: private, never shared."""

    def __init__(self, program: ExecutionProgram, policy: BackendPolicy, pass_: str):
        self.program, self.policy, self.pass_ = program, policy, pass_
        self.items: list[ISA.Item] = []
        self.prov: list[Prov] = []
        self.ctx_ir: int | None = None
        self.ctx_block: str | None = None
        self.cfg = cfg_of(program)

    def at(self, ir_index: int | None) -> None:
        self.ctx_ir = ir_index
        self.ctx_block = self.cfg.block_of[ir_index] if ir_index is not None and ir_index < len(self.cfg.block_of) else None

    def emit(self, item: ISA.Item, rule: str, note: str = "", reads: tuple = (), defines: tuple = ()) -> ISA.Item:
        i = self.ctx_ir
        span = None
        if i is not None and i < len(self.program.instructions):
            pv = self.program.instructions[i].prov
            span = pv.span if pv is not None else None
        regs = tuple(r for r in ((item.rd, item.ra, item.rb) if isinstance(item, ISA.Instr) else ()) if r is not None)
        storage = item.loc if isinstance(item, ISA.Instr) else None
        self.items.append(item)
        self.prov.append(Prov(len(self.items) - 1, i, span, rule, regs, storage, self.ctx_block, self.pass_, "", note, tuple(reads), tuple(defines)))
        return item


def select_binary(op: str, policy: BackendPolicy) -> tuple[str, str]:
    """(opcode, rule id) for an IR binary operator. A policy defect may substitute a wrong opcode."""
    opcode = ISA.BIN_OPCODE[op]
    rule = R_ARITH if op in ("+", "-", "*", "/") else (R_BOOL if op in ("&&", "||") else R_COMPARE)
    if D_WRONG_COMPARE in policy.defects and opcode == "CMPLT":
        opcode = "CMPLE"
    if D_WRONG_BOOL in policy.defects and opcode == "AND":
        opcode = "OR"
    return opcode, rule


def source_order(op: str, ra: str, rb: str, policy: BackendPolicy) -> tuple[str, str]:
    """The source registers in the order the instruction must read them: IR order, always (SUB and DIV are not commutative). The defect reverses non-commutative operations."""
    if D_SWAP_NONCOMMUTATIVE in policy.defects and op in ("-", "/"):
        return rb, ra
    return ra, rb


def slot_for(program: ExecutionProgram, sid: str, policy: BackendPolicy) -> str:
    """A symbol's canonical storage. Defects: look the symbol up by SPELLING (two different variables spelled alike collapse onto one slot), or use the neighbouring slot."""
    if D_NAME_COLLAPSE in policy.defects:
        nm = names_of(program)
        if sid in nm:
            first = next(s for s, _ in program.symbol_cells if nm.get(s) == nm[sid])
            return symbol_loc(program, first)
    loc = symbol_loc(program, sid)
    if D_WRONG_SLOT in policy.defects:
        return f"F0.slot{int(loc.split('slot')[1]) + 1}" if int(loc.split("slot")[1]) + 1 < len(program.symbol_cells) else loc
    return loc


def lower_branch(em: Emitter, index: int, cond_reg: str, t_label: str, f_label: str, scratch: str, cond_value: str = "") -> None:
    """CJUMP lowering with one of the contract's shapes. `scratch` is a register the NOT shape may use. Control-flow defects: inverted condition, a wrong target label."""
    pol = em.policy
    follows = labels_at(em.program, index + 1)
    t_to, f_to = t_label, f_label
    if D_INVERT_BRANCH in pol.defects:
        t_to, f_to = f_label, t_label
    if D_WRONG_LABEL in pol.defects and t_to == t_label:
        f_to = t_label if f_to != t_label else f_to
    if pol.branch_shape == BRANCH_TRUE and f_label in follows and t_label not in follows:
        em.emit(ISA.op2("NOT", scratch, cond_reg), R_CJUMP_NOT, reads=((cond_value, cond_reg),), defines=((scratch, "not " + cond_value),))
        em.emit(ISA.brz(scratch, t_to), R_CJUMP_NOT, reads=(("not " + cond_value, scratch),))
        return
    em.emit(ISA.brz(cond_reg, f_to), R_CJUMP_FT if t_label in follows else R_CJUMP, reads=((cond_value, cond_reg),))
    if t_label not in follows or D_INVERT_BRANCH in pol.defects:
        em.emit(ISA.jmp(t_to), R_CJUMP)


def finish(program: ExecutionProgram, policy: BackendPolicy, em: Emitter, events=(), analysis_fp: str | None = None, spill_slots: int = 0) -> Generated:
    """Append HALT, stamp every provenance record with the listing's fingerprint and build the artifact."""
    em.at(None)
    em.emit(ISA.halt(), R_HALT)
    fp = listing_fp(em.items)
    prov = tuple(replace(p, fp=fp) for p in em.prov)
    types = tuple(sorted(infer_types(program).items()))
    return Generated(program, policy, tuple(em.items), prov, types, tuple(events), ir_fp(program), storage_fp(program), analysis_fp, policy_fp(policy), fp, spill_slots)


# ---------------------------------------------------------------------------------------------------- the MEMORY-ONLY backend: every temporary lives in canonical storage; correct, and the oracle for the register backend
def generate_memory(program: ExecutionProgram, policy: BackendPolicy = MEMORY_POLICY) -> Generated:
    em = Emitter(program, policy, "memory-only")
    ty = infer_types(program)
    for k, x in enumerate(program.instructions):
        em.at(k)
        K = x.kind
        if K == ir.CONST:
            em.emit(ISA.li("R0", lit_value(x.a.value)), R_CONST, defines=(("R0", x.dest.name),))
            em.emit(ISA.store(temp_loc(program, x.dest.name), "R0"), R_TEMP_STORE, reads=((x.dest.name, "R0"),))
        elif K == ir.READ:
            em.emit(ISA.load("R0", slot_for(program, x.a.sid, policy)), R_READ, defines=(("R0", x.dest.name),))
            em.emit(ISA.store(temp_loc(program, x.dest.name), "R0"), R_TEMP_STORE, reads=((x.dest.name, "R0"),))
        elif K == ir.WRITE:
            em.emit(ISA.load("R0", temp_loc(program, x.b.name)), R_TEMP_LOAD, defines=(("R0", x.b.name),))
            em.emit(ISA.store(slot_for(program, x.a.sid, policy), "R0"), R_WRITE, reads=((x.b.name, "R0"),))
        elif K == ir.BIN:
            em.emit(ISA.load("R0", temp_loc(program, x.a.name)), R_TEMP_LOAD, defines=(("R0", x.a.name),))
            em.emit(ISA.load("R1", temp_loc(program, x.b.name)), R_TEMP_LOAD, defines=(("R1", x.b.name),))
            opcode, rule = select_binary(x.op, policy)
            a, b = source_order(x.op, "R0", "R1", policy)
            em.emit(ISA.op3(opcode, "R2", a, b), rule, reads=((x.a.name, "R0"), (x.b.name, "R1")), defines=(("R2", x.dest.name),))
            em.emit(ISA.store(temp_loc(program, x.dest.name), "R2"), R_TEMP_STORE, reads=((x.dest.name, "R2"),))
        elif K == ir.UN:
            em.emit(ISA.load("R0", temp_loc(program, x.a.name)), R_TEMP_LOAD, defines=(("R0", x.a.name),))
            em.emit(ISA.op2("NOT", "R1", "R0"), R_NOT, reads=((x.a.name, "R0"),), defines=(("R1", x.dest.name),))
            em.emit(ISA.store(temp_loc(program, x.dest.name), "R1"), R_TEMP_STORE, reads=((x.dest.name, "R1"),))
        elif K == ir.PRINT:
            em.emit(ISA.load("R0", temp_loc(program, x.a.name)), R_TEMP_LOAD, defines=(("R0", x.a.name),))
            em.emit(ISA.print_("R0", ty.get(x.a.name, "int")), R_PRINT, reads=((x.a.name, "R0"),))
        elif K == ir.LABEL:
            em.emit(ISA.Label(x.a.name), R_LABEL)
        elif K == ir.JUMP:
            em.emit(ISA.jmp(x.a.name), R_JUMP)
        elif K == ir.CJUMP:
            em.emit(ISA.load("R0", temp_loc(program, x.a.name)), R_TEMP_LOAD, defines=(("R0", x.a.name),))
            lower_branch(em, k, "R0", x.b.name, x.c.name, "R1", x.a.name)
    return finish(program, policy, em)


def generate(program: ExecutionProgram, policy: BackendPolicy = DEFAULT_POLICY, analysis=None) -> Generated:
    """The one entry point: dispatches on the policy's allocation. For `registers` the analysis (Arc 13 liveness, temporaries included) is consumed; a STALE one is refused unless `policy.allow_stale`."""
    if policy.allocation == MEMORY:
        return generate_memory(program, policy)
    from components.compiler_construction import cc_arc14_regalloc as RA
    return RA.generate_registers(program, policy, analysis)
