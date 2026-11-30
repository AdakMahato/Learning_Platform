"""Seeded IR faults and learner edits (the "break -> diagnose -> repair" material of Arc 9).

A `Fault` is a precise, structured description of one deliberate defect; `inject(unit, fault)` returns a NEW IRUnit (the
input is never mutated). `enumerate_faults(unit)` lists every applicable fault deterministically, which is also how the
validator-is-not-vacuous mutation tests are driven. An `Edit` is what a learner applies when repairing: replace, insert or
delete ONE instruction; `apply_edit` returns the repaired unit, which the real validator / interpreter then judge.

CFG-level faults work on edge sets (`cfg_fault_*`): a fake edge or a missing edge relative to what the terminators justify.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

from components.compiler_construction import cc_arc9_cfg_model as cfgm
from components.compiler_construction import cc_arc9_ir_model as ir

MISSING_INSTRUCTION = "MISSING_INSTRUCTION"
DUPLICATE_INSTRUCTION = "DUPLICATE_INSTRUCTION"
WRONG_TEMP = "WRONG_TEMP"
UNDEFINED_TEMP = "UNDEFINED_TEMP"
WRONG_SYMBOL = "WRONG_SYMBOL"
SWAPPED_OPERANDS = "SWAPPED_OPERANDS"
WRONG_OPERATOR = "WRONG_OPERATOR"
DUPLICATE_LABEL = "DUPLICATE_LABEL"
MISSING_LABEL = "MISSING_LABEL"
WRONG_BRANCH_TARGET = "WRONG_BRANCH_TARGET"
SWAPPED_BRANCH_TARGETS = "SWAPPED_BRANCH_TARGETS"
REMOVED_JOIN_JUMP = "REMOVED_JOIN_JUMP"

FAULT_KINDS = (MISSING_INSTRUCTION, DUPLICATE_INSTRUCTION, WRONG_TEMP, UNDEFINED_TEMP, WRONG_SYMBOL, SWAPPED_OPERANDS, WRONG_OPERATOR,
               DUPLICATE_LABEL, MISSING_LABEL, WRONG_BRANCH_TARGET, SWAPPED_BRANCH_TARGETS, REMOVED_JOIN_JUMP)

UNDEFINED_TEMP_NAME = "t99"
_FAMILIES = (("+", "-", "*", "/"), ("<", "<=", ">", ">="), ("==", "!="), ("&&", "||"))
OPERATOR_FAMILY = {op: fam for fam in _FAMILIES for op in fam}


@dataclass(frozen=True)
class Fault:
    kind: str
    index: int                   # the instruction the fault is applied to
    arg: str | None = None       # e.g. the replacement temporary / symbol / operator / label

    def describe(self) -> str:
        return f"{self.kind} at instruction {self.index}" + (f" ({self.arg})" if self.arg else "")


def _swap_temp(ins: ir.Instr, slot: str, name: str) -> ir.Instr:
    return replace(ins, **{slot: ir.Temp(name)})


def inject(unit: ir.IRUnit, fault: Fault) -> ir.IRUnit:
    xs = list(unit.instructions)
    i = fault.index
    ins = xs[i]
    k = fault.kind
    if k == MISSING_INSTRUCTION or k == REMOVED_JOIN_JUMP or k == MISSING_LABEL:
        del xs[i]
    elif k == DUPLICATE_INSTRUCTION:
        xs.insert(i, ins)
    elif k in (WRONG_TEMP, UNDEFINED_TEMP):
        slot = fault.arg.split(":")[0] if fault.arg and ":" in fault.arg else _first_temp_use_slot(ins)
        name = fault.arg.split(":")[1] if fault.arg and ":" in fault.arg else (fault.arg or UNDEFINED_TEMP_NAME)
        xs[i] = _swap_temp(ins, slot, name)
    elif k == WRONG_SYMBOL:
        xs[i] = replace(ins, a=ir.Sym(fault.arg))
    elif k == SWAPPED_OPERANDS:
        xs[i] = replace(ins, a=ins.b, b=ins.a)
    elif k == WRONG_OPERATOR:
        xs[i] = replace(ins, op=fault.arg)
    elif k == DUPLICATE_LABEL:
        xs[i] = replace(ins, a=ir.Lab(fault.arg))
    elif k == WRONG_BRANCH_TARGET:
        slot, name = fault.arg.split(":")
        xs[i] = replace(ins, **{slot: ir.Lab(name)})
    elif k == SWAPPED_BRANCH_TARGETS:
        xs[i] = replace(ins, b=ins.c, c=ins.b)
    else:
        raise ValueError(f"unknown fault kind {k}")
    return unit.with_instructions(xs)


def _first_temp_use_slot(ins: ir.Instr) -> str:
    for slot in ("a", "b"):
        if isinstance(getattr(ins, slot), ir.Temp):
            return slot
    return "a"


def enumerate_faults(unit: ir.IRUnit) -> list[Fault]:
    """Every applicable deterministic fault of every kind (one or a few per instruction, never random)."""
    out: list[Fault] = []
    ins = unit.instructions
    labels = [i.a.name for i in ins if i.kind == ir.LABEL]
    syms = [s.sid for s in unit.symbols]
    defined_before: list[str] = []
    for n, i in enumerate(ins):
        d = i.defines()
        out.append(Fault(MISSING_INSTRUCTION, n))
        out.append(Fault(DUPLICATE_INSTRUCTION, n))
        if i.kind in (ir.BIN, ir.UN, ir.PRINT, ir.WRITE, ir.CJUMP):
            slot = _first_temp_use_slot(ins[n]) if i.kind != ir.WRITE else "b"
            out.append(Fault(UNDEFINED_TEMP, n, f"{slot}:{UNDEFINED_TEMP_NAME}"))
            other = [t for t in defined_before if t != getattr(i, slot).name]
            if other:
                out.append(Fault(WRONG_TEMP, n, f"{slot}:{other[-1]}"))
        if i.kind in (ir.READ, ir.WRITE):
            other_s = [s for s in syms if s != i.a.sid]
            if other_s:
                out.append(Fault(WRONG_SYMBOL, n, other_s[0]))
        if i.kind == ir.BIN:
            out.append(Fault(SWAPPED_OPERANDS, n))
            alt = next((o for o in OPERATOR_FAMILY.get(i.op, ()) if o != i.op), None)
            if alt:
                out.append(Fault(WRONG_OPERATOR, n, alt))          # same family: type-valid, so only semantics can reveal it
        if i.kind == ir.LABEL and len(labels) > 1:
            out.append(Fault(DUPLICATE_LABEL, n, next(l for l in labels if l != i.a.name)))
            out.append(Fault(MISSING_LABEL, n))
        if i.kind == ir.CJUMP:
            out.append(Fault(SWAPPED_BRANCH_TARGETS, n))
            other_l = [l for l in labels if l not in (i.b.name, i.c.name)]
            if other_l:
                out.append(Fault(WRONG_BRANCH_TARGET, n, f"b:{other_l[0]}"))
        if i.kind == ir.JUMP:
            out.append(Fault(REMOVED_JOIN_JUMP, n))
        if isinstance(d, ir.Temp):
            defined_before.append(d.name)
    # de-duplicate (MISSING_LABEL / REMOVED_JOIN_JUMP already unique; MISSING_INSTRUCTION repeats them harmlessly)
    seen, uniq = set(), []
    for f in out:
        if f not in seen:
            seen.add(f)
            uniq.append(f)
    return uniq


# ------------------------------------------------------------------------------------------------ learner edits
REPLACE, INSERT, DELETE = "replace", "insert", "delete"


@dataclass(frozen=True)
class Edit:
    op: str
    index: int
    instr: ir.Instr | None = None

    def describe(self) -> str:
        return {REPLACE: f"replace instruction {self.index} with `{self.instr.text() if self.instr else '?'}`",
                INSERT: f"insert `{self.instr.text() if self.instr else '?'}` before instruction {self.index}",
                DELETE: f"delete instruction {self.index}"}[self.op]


def apply_edit(unit: ir.IRUnit, edit: Edit) -> ir.IRUnit:
    xs = list(unit.instructions)
    if edit.op == REPLACE:
        xs[edit.index] = edit.instr
    elif edit.op == INSERT:
        xs.insert(edit.index, edit.instr)
    elif edit.op == DELETE:
        del xs[edit.index]
    else:
        raise ValueError(edit.op)
    return unit.with_instructions(xs)


# ------------------------------------------------------------------------------------------------ CFG edge faults
def cfg_fault_fake_edge(edges: frozenset[tuple[str, str, str]], block_ids: list[str]) -> list[frozenset]:
    """Every single FAKE edge that could be added (a `jump` edge between two blocks that no terminator justifies)."""
    out = []
    for a in block_ids:
        for b in block_ids:
            e = (a, b, cfgm.JUMP_EDGE)
            if a != b and e not in edges and not any(x[0] == a and x[1] == b for x in edges):
                out.append(edges | {e})
    return out


def cfg_fault_missing_edge(edges: frozenset[tuple[str, str, str]]) -> list[frozenset]:
    return [edges - {e} for e in sorted(edges)]
