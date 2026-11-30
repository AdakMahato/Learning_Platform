"""Backend equivalence: does the ForgeCPU run mean the same thing as the ForgeIR run it was generated from? (Arc 12's observable-equivalence philosophy, applied across the IR / target boundary.)

    Obs(ForgeIR program on ForgeMachine)  =?=  Obs(ForgeASM program on ForgeCPU)

OBSERVABLE BEHAVIOR (the same four things Arc 12 compares):  1. final status   2. the ordered output   3. the final value at every program symbol's location   4. the fault category when faulted.
Matching output alone is NEVER enough: a target run that prints the same numbers but ends in a different state, status or fault is DIFFERENT. These may differ without making the programs unequal: register
assignment, temporary storage, labels, the trace, the static instruction count, the step count, the number of loads and stores.

TYPES. A register holds a bare integer, so the final value of a symbol and every printed value are rendered with the static type ForgeIR assigns them (`bool` as true / false, `int` as the number).
DETERMINATE ONLY WHEN THE SOURCE TERMINATES. If the ForgeIR run reached its step limit the comparison is UNDETERMINED: neither run is a complete behavior. (Generated and learner programs in Arc 14 terminate.)

FIRST DIVERGENCE. Two runs are compared as sequences of OBSERVABLE EFFECTS - a write to a program symbol's location, a printed value, a fault, the way the run ended - not step by step (the target takes several
steps for one IR instruction, so step numbers never line up). The first effect at which the two sequences differ is located on BOTH sides: the IR step and instruction, and the target step, instruction,
provenance (the IR instruction and source span that generated it) and generation rule. A wrong output is an observation, not a diagnosis; the divergence is the evidence a diagnosis can start from.
"""

from __future__ import annotations

from dataclasses import dataclass

from components.compiler_construction import cc_arc11_machine as M11
from components.compiler_construction import cc_arc12_equivalence as EQ12
from components.compiler_construction import cc_arc12_model as MD12
from components.compiler_construction import cc_arc14_codegen as CG
from components.compiler_construction import cc_arc14_isa as ISA
from components.compiler_construction import cc_arc14_machine as MC
from components.compiler_construction.cc_arc11_model import ExecutionProgram, value_text

EQUIVALENT, DIFFERENT, UNDETERMINED = "EQUIVALENT", "DIFFERENT", "UNDETERMINED"
IR_MAX_STEPS = M11.DEFAULT_POLICY.max_steps


def _typed(v: int | None, ty: str) -> str:
    if v is None:
        return value_text(None)
    return value_text(bool(v)) if ty == "bool" else value_text(int(v))


def source_run(program: ExecutionProgram) -> M11.RunResult:
    return M11.execute(program)


def source_observable(program: ExecutionProgram, run: M11.RunResult | None = None) -> MD12.Observable:
    return EQ12.observable(run or source_run(program))


def target_observable(gen: CG.Generated, run: MC.Run) -> MD12.Observable:
    types = gen.type_map()
    mem = run.final.memory()
    symbols = tuple((sid, _typed(mem.get(cell), types.get(sid, "int"))) for sid, cell in gen.program.symbol_cells)
    fault = run.final.fault.code if run.final.fault else None
    fault = MC.SHARED_FAULTS.get(fault, fault) if fault else None
    return MD12.Observable(run.final.status, run.output, symbols, fault)


@dataclass(frozen=True)
class Effect:
    kind: str                       # write | print | fault | end
    where: str | None               # the location of a write
    value: str                      # the value text / fault code / final status


@dataclass(frozen=True)
class Divergence:
    index: int                      # the position in the effect sequence
    source: Effect | None
    target: Effect | None
    ir_step: int | None
    ir_pc: int | None
    ir_text: str | None
    target_step: int | None
    target_pc: int | None
    target_text: str | None
    aid: int | None                 # the target item id
    ir_index: int | None            # the IR instruction the target instruction came from (provenance)
    span: tuple[int, int] | None
    rule: str | None
    block: str | None


def source_effects(run: M11.RunResult) -> tuple[tuple[Effect, int, int, str], ...]:
    out = []
    for e in run.events:
        for w in e.writes:
            if w.space == "storage":
                out.append((Effect("write", w.target, value_text(w.after)), e.step, e.pc_before, e.instruction or ""))
        for o in e.output:
            out.append((Effect("print", None, value_text(o)), e.step, e.pc_before, e.instruction or ""))
        if e.fault is not None:
            out.append((Effect("fault", None, e.fault.code), e.step, e.pc_before, e.instruction or ""))
    fin = run.final
    out.append((Effect("end", None, fin.status), len(run.events), fin.pc, ""))
    return tuple(out)


def target_effects(gen: CG.Generated, run: MC.Run) -> tuple[tuple[Effect, int, int, str], ...]:
    types = gen.type_map()
    sym_of = {cell: sid for sid, cell in gen.program.symbol_cells}
    out = []
    for e in run.events:
        for place, before, after in e.writes:
            if ISA.is_location(place) and ISA.location_kind(place) == "slot":
                out.append((Effect("write", place, _typed(after, types.get(sym_of.get(place, ""), "int"))), e.n, e.pc, e.text))
        if e.output is not None:
            v, ty = e.output
            out.append((Effect("print", None, MC._fmt(v, ty)), e.n, e.pc, e.text))
        if e.fault is not None:
            code = MC.SHARED_FAULTS.get(e.fault.code, e.fault.code)
            out.append((Effect("fault", None, code), e.n, e.pc, e.text))
    fin = run.final
    out.append((Effect("end", None, fin.status), len(run.events), fin.pc, ""))
    return tuple(out)


def first_divergence(gen: CG.Generated, src: M11.RunResult, tgt: MC.Run) -> Divergence | None:
    a, b = source_effects(src), target_effects(gen, tgt)
    n = min(len(a), len(b))
    k = next((x for x in range(n) if a[x][0] != b[x][0]), None)
    if k is None:
        if len(a) == len(b):
            return None
        k = n
    ea = a[k] if k < len(a) else None
    eb = b[k] if k < len(b) else None
    aids = gen.instr_aids()
    aid = aids[eb[2]] if eb is not None and 0 <= eb[2] < len(aids) and eb[3] else None
    pv = gen.prov[aid] if aid is not None and aid < len(gen.prov) else None          # a hand-edited listing can have more items than provenance records: those have no known origin
    return Divergence(k, ea[0] if ea else None, eb[0] if eb else None, ea[1] if ea else None, ea[2] if ea else None, ea[3] if ea else None, eb[1] if eb else None, eb[2] if eb else None, eb[3] if eb else None,
                      aid, pv.ir_index if pv else None, pv.span if pv else None, pv.rule if pv else None, pv.block if pv else None)


@dataclass(frozen=True)
class BackendEquivalence:
    status: str                              # EQUIVALENT | DIFFERENT | UNDETERMINED
    source: MD12.Observable
    target: MD12.Observable
    field: str | None                        # the first observable field that differs: status | fault | output | symbols
    why: str
    divergence: Divergence | None
    source_steps: int
    target_steps: int
    target_fp: str

    @property
    def equivalent(self) -> bool:
        return self.status == EQUIVALENT


def compare(gen: CG.Generated, src: M11.RunResult | None = None, tgt: MC.Run | None = None) -> BackendEquivalence:
    src = src or source_run(gen.program)
    tgt = tgt or MC.execute(gen.items)
    so, to = source_observable(gen.program, src), target_observable(gen, tgt)
    if src.final.status == M11.STEP_LIMIT_REACHED:
        return BackendEquivalence(UNDETERMINED, so, to, None, "the ForgeIR run reached its step limit: it is not a complete behavior to compare against", None, len(src.events), tgt.final.steps, gen.target_fp)
    if tgt.final.status == MC.STEP_LIMIT_REACHED:
        return BackendEquivalence(DIFFERENT, so, to, "status", "the target run reached its step limit although the ForgeIR run terminated", first_divergence(gen, src, tgt), len(src.events), tgt.final.steps, gen.target_fp)
    field, why = EQ12._first_difference(so, to)
    div = first_divergence(gen, src, tgt) if field is not None else None
    return BackendEquivalence(EQUIVALENT if field is None else DIFFERENT, so, to, field, why.replace("baseline", "ForgeIR").replace("candidate", "ForgeCPU"), div, len(src.events), tgt.final.steps, gen.target_fp)
