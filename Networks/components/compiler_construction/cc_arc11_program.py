"""Building the thing the ForgeMachine executes: ForgeIR (Arc 9) + the storage binding (Arc 10).

    source --(Arc 9)--> ForgeIR --(Arc 10)--> StorageMap --(this module)--> ExecutionProgram --(machine)--> run

Arc 11 owns no allocator and no lowering: the storage binding is READ from the Arc 10 runtime program, and the scope information the machine needs to detect
INACTIVE storage accesses is READ from the Arc 10 handoff. A learner's EDITED program (one instruction replaced / inserted / deleted) keeps the same binding;
its per-instruction scope list is transformed by the same documented rule (replace: unchanged; delete: the entry is removed; insert: the new instruction takes
the scope of the instruction before it, or of the first instruction when inserted at the front).
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, replace
from functools import lru_cache

from components.compiler_construction import cc_arc9_faults as af
from components.compiler_construction import cc_arc9_fixtures as F9
from components.compiler_construction import cc_arc9_ir_model as ir
from components.compiler_construction import cc_arc10_profile as RP
from components.compiler_construction.cc_arc11_model import ExecutionProgram

PROGRAM_NOT_READY = "PROGRAM_NOT_READY"
READY = "READY"


def _hash(*parts) -> str:
    h = hashlib.sha1()
    for p in parts:
        h.update(("|" + str(p)).encode("utf-8"))
    return h.hexdigest()[:12]


def ir_fingerprint(instructions) -> str:
    return _hash(*[i.text() for i in instructions])


def storage_fingerprint(symbol_cells, temp_cells) -> str:
    return _hash(*sorted(symbol_cells), "T", *sorted(temp_cells))


@dataclass(frozen=True)
class Prepared:
    status: str
    reasons: tuple[str, ...]
    program: ExecutionProgram | None
    runtime: RP.RuntimeProgram | None

    @property
    def ready(self) -> bool:
        return self.status == READY and self.program is not None


def from_runtime(rt: RP.RuntimeProgram, name: str = "") -> ExecutionProgram:
    inp = rt.input
    sym_cells = tuple((o.owner_id, o.location.text) for o in rt.smap.symbols())
    tmp_cells = tuple((o.owner_id, o.location.text) for o in rt.smap.temps())
    return ExecutionProgram(
        tuple(inp.unit.instructions), sym_cells, tmp_cells, tuple((s.sid, s.scope_id) for s in inp.symbols), tuple((s.id, s.parent) for s in inp.scopes), tuple(inp.scope_of_instr),
        inp.source, name, storage_fingerprint(sym_cells, tmp_cells), rt.fingerprint)


@lru_cache(maxsize=256)
def prepare(source: str, smap=None) -> Prepared:
    """The machine's input for a ForgeLang V1 source: its canonical ForgeIR bound to the Arc 10 storage map (the canonical map unless `smap` is given)."""
    rt = RP.build_runtime(source, None, smap)
    if not rt.input.ready:
        return Prepared(PROGRAM_NOT_READY, tuple(rt.input.reasons), None, rt)
    return Prepared(READY, (), from_runtime(rt), rt)


def program_of(source: str, smap=None) -> ExecutionProgram:
    p = prepare(source, smap)
    if not p.ready:
        raise ValueError("; ".join(p.reasons) or "the program is not ready to execute")
    return p.program


def from_unit(unit: ir.IRUnit, name: str = "") -> ExecutionProgram:
    """A SOURCE-LESS program (an abstract IR example or a hand-written unit). Symbols are bound S_k -> F0.slotN in numeric order and temporaries t_k -> F0.tempK;
    there is no scope information, so no inactive-storage fault can occur."""
    sids = sorted({o.sid for i in unit.instructions for o in i.symbols_touched() if isinstance(o, ir.Sym)}, key=lambda s: (int("".join(c for c in s if c.isdigit()) or 0), s))
    temps = sorted({t.name for i in unit.instructions for t in ([i.dest] if i.dest is not None else []) + [u for u in i.uses() if isinstance(u, ir.Temp)]},
                   key=lambda s: (int("".join(c for c in s if c.isdigit()) or 0), s))
    sym_cells = tuple((s, f"F0.slot{k}") for k, s in enumerate(sids))
    tmp_cells = tuple((t, f"F0.temp{int(''.join(c for c in t if c.isdigit()) or 0)}") for t in temps)
    return ExecutionProgram(tuple(unit.instructions), sym_cells, tmp_cells, (), (), (), None, name, storage_fingerprint(sym_cells, tmp_cells), "")


def from_lines(lines, name: str = "") -> ExecutionProgram:
    return from_unit(ir.parse_unit(lines), name)


def ir_example(name: str) -> ExecutionProgram:
    return from_unit(F9.ir_example(name), name)


def edit(program: ExecutionProgram, e: af.Edit) -> ExecutionProgram:
    """Apply one learner edit to the instructions, transforming the scope list by the documented rule. The binding is unchanged."""
    xs = list(program.instructions)
    sc = list(program.scope_of_instr)
    if e.op == af.REPLACE:
        xs[e.index] = e.instr
    elif e.op == af.INSERT:
        xs.insert(e.index, e.instr)
        if sc:
            sc.insert(e.index, sc[e.index - 1] if e.index > 0 else sc[0])
    elif e.op == af.DELETE:
        del xs[e.index]
        if sc:
            del sc[e.index]
    else:
        raise ValueError(e.op)
    return replace(program, instructions=tuple(xs), scope_of_instr=tuple(sc))


def with_instructions(program: ExecutionProgram, instructions) -> ExecutionProgram:
    """Replace the whole instruction list (only for same-length edits, which keep the scope list)."""
    xs = tuple(instructions)
    sc = program.scope_of_instr if len(xs) == len(program.instructions) else ()
    return replace(program, instructions=xs, scope_of_instr=sc)


def with_symbol_cell(program: ExecutionProgram, sid: str, location: str) -> ExecutionProgram:
    cells = tuple((s, location if s == sid else c) for s, c in program.symbol_cells)
    return replace(program, symbol_cells=cells, storage_fingerprint=storage_fingerprint(cells, program.temp_cells))


def without_symbol_cell(program: ExecutionProgram, sid: str) -> ExecutionProgram:
    cells = tuple((s, c) for s, c in program.symbol_cells if s != sid)
    return replace(program, symbol_cells=cells, storage_fingerprint=storage_fingerprint(cells, program.temp_cells))


def fingerprints(program: ExecutionProgram) -> dict[str, str]:
    return {"source": _hash(program.source or ""), "ir": ir_fingerprint(program.instructions), "storage": program.storage_fingerprint}
