"""Boundary probes: NEUTRAL audits a learner can run against one artifact boundary of the compiler.

A probe checks ONE contract at ONE boundary and reports, for every item it examined, what the contract requires and what the artifact does. It reports evidence, never a diagnosis: the report names no defect and no
culprit; whether a failed row is a symptom of the layer that was probed or of an earlier one is the learner's inference to make.

    storage     the IR names a storage location for every READ and WRITE; the target must use exactly that location
    selection   each IR operation has a defined target opcode and an operand order; the target must follow both
    branch      each IR CJUMP names a true and a false destination; the target must send each outcome to the right one
    registers   every register a target instruction reads must hold the value the lowering intended (a symbolic simulation of register CONTENTS, not of arithmetic)
    freshness   every artifact in the chain must have been made from the artifact now on file
    optimizer   the optimized IR must have the same observable behavior as the IR it was made from
    machine     the target machine itself must give the known answers for a few tiny programs
"""

from __future__ import annotations

from dataclasses import dataclass

from components.compiler_construction import cc_arc9_ir_model as ir
from components.compiler_construction import cc_arc14_codegen as CG
from components.compiler_construction import cc_arc14_isa as ISA
from components.compiler_construction import cc_arc14_machine as MC

STORAGE, SELECTION, BRANCH, REGISTERS, FRESHNESS, MACHINE, OPTIMIZER = "storage", "selection", "branch", "registers", "freshness", "machine", "optimizer"
PROBES = (OPTIMIZER, FRESHNESS, STORAGE, SELECTION, BRANCH, REGISTERS, MACHINE)
PROBE_TITLES = {STORAGE: "Storage-location audit", SELECTION: "Instruction-selection audit", BRANCH: "Branch-destination audit", REGISTERS: "Register-content audit",
                FRESHNESS: "Artifact-freshness audit", MACHINE: "Target-machine self-test", OPTIMIZER: "Optimizer behavior-preservation audit"}
PROBE_QUESTIONS = {STORAGE: "Does the target read and write the location the storage map assigns?", SELECTION: "Does the target use the opcode and operand order the IR operation defines?",
                   BRANCH: "Does each outcome of each condition reach the destination the IR names?", REGISTERS: "Does every register hold the value the lowering intended when it is read?",
                   FRESHNESS: "Was every artifact made from the artifact now on file?", MACHINE: "Does the machine give the known answers for tiny programs?", OPTIMIZER: "Does the optimized IR behave like the IR it was made from?"}


@dataclass(frozen=True)
class Row:
    ir_index: int | None
    aid: int | None
    required: str
    actual: str
    ok: bool


@dataclass(frozen=True)
class ProbeReport:
    probe: str
    title: str
    question: str
    rows: tuple[Row, ...]

    @property
    def checked(self) -> int:
        return len(self.rows)

    @property
    def failed(self) -> tuple[Row, ...]:
        return tuple(r for r in self.rows if not r.ok)

    @property
    def passed(self) -> bool:
        return not self.failed

    @property
    def verdict(self) -> str:
        return "no mismatch found" if self.passed else f"{len(self.failed)} of {self.checked} checked items do not match"


def _aids_with(gen: CG.Generated, ir_index: int, rules: tuple[str, ...]) -> list[int]:
    return [p.aid for p in gen.prov if p.ir_index == ir_index and p.rule in rules]


def storage_probe(gen: CG.Generated) -> ProbeReport:
    prog, rows = gen.program, []
    for k, x in enumerate(prog.instructions):
        if x.kind == ir.READ:
            req = CG.symbol_loc(prog, x.a.sid)
            for a in _aids_with(gen, k, (CG.R_READ,)):
                rows.append(Row(k, a, f"read {req} ({x.a.sid})", f"reads {gen.items[a].loc}", gen.items[a].loc == req))
        elif x.kind == ir.WRITE:
            req = CG.symbol_loc(prog, x.a.sid)
            for a in _aids_with(gen, k, (CG.R_WRITE,)):
                rows.append(Row(k, a, f"write {req} ({x.a.sid})", f"writes {gen.items[a].loc}", gen.items[a].loc == req))
    return ProbeReport(STORAGE, PROBE_TITLES[STORAGE], PROBE_QUESTIONS[STORAGE], tuple(rows))


def selection_probe(gen: CG.Generated) -> ProbeReport:
    prog, rows = gen.program, []
    for k, x in enumerate(prog.instructions):
        if x.kind != ir.BIN:
            continue
        want = ISA.BIN_OPCODE[x.op]
        for a in _aids_with(gen, k, (CG.R_ARITH, CG.R_COMPARE, CG.R_BOOL)):
            it, pv = gen.items[a], gen.prov[a]
            order_ok = len(pv.reads) == 2 and pv.reads[0][0] == x.a.name and pv.reads[1][0] == x.b.name and it.ra == pv.reads[0][1] and it.rb == pv.reads[1][1]
            rows.append(Row(k, a, f"{want} with the left operand {x.a.name} first", f"{it.op} {it.ra}, {it.rb}", it.op == want and order_ok))
    return ProbeReport(SELECTION, PROBE_TITLES[SELECTION], PROBE_QUESTIONS[SELECTION], tuple(rows))


def branch_probe(gen: CG.Generated) -> ProbeReport:
    """Each CJUMP's outcome is followed through the ASSEMBLED program: for the zero (false) and the nonzero (true) value of the condition, which IR label does control reach first?"""
    prog, rows = gen.program, []
    asm = gen.asm()
    lm = asm.label_map()
    aid_pc = {a: pc for pc, a in enumerate(gen.instr_aids())}
    label_ir = {x.a.name: k for k, x in enumerate(prog.instructions) if x.kind == ir.LABEL}

    def label_at_pc(pc: int) -> str | None:
        names = sorted(n for n, p in lm.items() if p == pc and n in label_ir)
        return names[0] if names else None

    def reach(pc: int) -> str | None:
        seen = set()
        while 0 <= pc < len(asm.instrs) and pc not in seen:
            seen.add(pc)
            nm = label_at_pc(pc)
            if nm is not None:
                return nm
            ins = asm.instrs[pc]
            if ins.op == "JMP":
                pc = lm[ins.label]
            else:
                return None
        return None

    for k, x in enumerate(prog.instructions):
        if x.kind != ir.CJUMP:
            continue
        brs = [a for a in _aids_with(gen, k, (CG.R_CJUMP, CG.R_CJUMP_FT, CG.R_CJUMP_NOT)) if gen.items[a].op == "BRZ"]
        for a in brs:
            pc = aid_pc[a]
            ins = asm.instrs[pc]
            taken, fall = lm.get(ins.label), pc + 1
            inverted = gen.prov[a].rule == CG.R_CJUMP_NOT
            to_zero, to_nonzero = (fall, taken) if inverted else (taken, fall)
            lab = lambda p: reach(p) or "(unnamed)"                                   # noqa: E731
            rows.append(Row(k, a, f"false -> {x.c.name}", f"false -> {lab(to_zero)}", lab(to_zero) == x.c.name))
            rows.append(Row(k, a, f"true -> {x.b.name}", f"true -> {lab(to_nonzero)}", lab(to_nonzero) == x.b.name))
    return ProbeReport(BRANCH, PROBE_TITLES[BRANCH], PROBE_QUESTIONS[BRANCH], tuple(rows))


def register_probe(gen: CG.Generated) -> ProbeReport:
    """Walk the listing keeping a map register -> the value it holds. A register's contents are forgotten at every label (the allocator starts each block empty); an item that names the value it expects in a register
    is checked against the map; an item that defines a register updates it."""
    rows, state = [], {}
    for a, it in enumerate(gen.items):
        if isinstance(it, ISA.Label):
            state = {}
            continue
        pv = gen.prov[a]
        for value, reg in pv.reads:
            held = state.get(reg)
            rows.append(Row(pv.ir_index, a, f"{reg} holds {value}", f"{reg} holds {held if held else 'nothing known'}", held == value))
        w = it.writes()
        if w is not None:
            state.pop(w, None)
        for reg, value in pv.defines:
            state[reg] = value
        if it.op in ("JMP", "BRZ"):
            pass
    return ProbeReport(REGISTERS, PROBE_TITLES[REGISTERS], PROBE_QUESTIONS[REGISTERS], tuple(rows))


def freshness_probe(art) -> ProbeReport:
    from components.compiler_construction import cc_arc14_pipeline as PL
    found = PL.check_chain(art)
    chain = (("optimized IR", "IR"), ("analysis", "optimized IR"), ("ForgeASM", "optimized IR"), ("ForgeASM", "storage map"), ("ForgeASM", "backend contract"), ("ForgeASM", "analysis"), ("ForgeASM", "its own listing"))
    stale = {(f.artifact, f.depends_on): f for f in found}
    rows = []
    for pair in chain:
        if pair[1] == "analysis" and art.analysis is None:
            continue
        f = stale.get(pair)
        rows.append(Row(None, None, f"{pair[0]} made from the {pair[1]} now on file", f.message if f else "made from the current artifact", f is None))
    return ProbeReport(FRESHNESS, PROBE_TITLES[FRESHNESS], PROBE_QUESTIONS[FRESHNESS], tuple(rows))


KNOWN_ANSWERS = (
    ("LI/ADD/PRINT", (ISA.li("R0", 2), ISA.li("R1", 3), ISA.op3("ADD", "R2", "R0", "R1"), ISA.print_("R2", "int"), ISA.halt()), "5"),
    ("SUB order", (ISA.li("R0", 7), ISA.li("R1", 2), ISA.op3("SUB", "R2", "R0", "R1"), ISA.print_("R2", "int"), ISA.halt()), "5"),
    ("DIV truncation", (ISA.li("R0", -7), ISA.li("R1", 2), ISA.op3("DIV", "R2", "R0", "R1"), ISA.print_("R2", "int"), ISA.halt()), "-3"),
    ("BRZ on zero", (ISA.li("R0", 0), ISA.brz("R0", "L"), ISA.li("R1", 1), ISA.print_("R1", "int"), ISA.Label("L"), ISA.li("R1", 2), ISA.print_("R1", "int"), ISA.halt()), "2"),
    ("BRZ on nonzero", (ISA.li("R0", 1), ISA.brz("R0", "L"), ISA.li("R1", 1), ISA.print_("R1", "int"), ISA.Label("L"), ISA.li("R1", 2), ISA.print_("R1", "int"), ISA.halt()), "1\n2"),
)


def machine_probe() -> ProbeReport:
    rows = []
    for name, items, want in KNOWN_ANSWERS:
        run = MC.execute(items)
        got = "\n".join(str(o) for o in run.output)
        rows.append(Row(None, None, f"{name}: {want!r}", f"{name}: {got!r}", got == want and run.final.status == MC.HALTED))
    return ProbeReport(MACHINE, PROBE_TITLES[MACHINE], PROBE_QUESTIONS[MACHINE], tuple(rows))


def optimizer_probe(art) -> ProbeReport:
    from components.compiler_construction import cc_arc14_equivalence as EQ
    a, b = EQ.source_observable(art.baseline), EQ.source_observable(art.optimized)
    rows = [Row(None, None, "final status " + str(a.status), "final status " + str(b.status), a.status == b.status),
            Row(None, None, "output " + str(list(a.output)), "output " + str(list(b.output)), tuple(a.output) == tuple(b.output)),
            Row(None, None, "final symbol values " + str(list(a.symbols)), "final symbol values " + str(list(b.symbols)), tuple(a.symbols) == tuple(b.symbols)),
            Row(None, None, "fault " + str(a.fault), "fault " + str(b.fault), a.fault == b.fault)]
    return ProbeReport(OPTIMIZER, PROBE_TITLES[OPTIMIZER], PROBE_QUESTIONS[OPTIMIZER], tuple(rows))


def run_probe(probe: str, gen: CG.Generated | None = None, art=None) -> ProbeReport:
    if probe == STORAGE:
        return storage_probe(gen)
    if probe == SELECTION:
        return selection_probe(gen)
    if probe == BRANCH:
        return branch_probe(gen)
    if probe == REGISTERS:
        return register_probe(gen)
    if probe == FRESHNESS:
        return freshness_probe(art)
    if probe == MACHINE:
        return machine_probe()
    if probe == OPTIMIZER:
        return optimizer_probe(art)
    raise KeyError(f"unknown probe {probe!r}; expected one of {PROBES}")
