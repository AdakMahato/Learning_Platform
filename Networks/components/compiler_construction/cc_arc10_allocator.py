"""The ONE canonical allocator: semantic symbols and Arc 9 temporaries -> storage objects in the program frame F0.

Policy (deterministic, no optimization, no reuse):
    * source symbols take slot0, slot1, ... in DECLARATION order (increasing declaring-node number: the order the source declares them);
    * every Arc 9 temporary tN gets its own temporary cell F0.tempN (the number the lowering already made fresh).

All counters live in an explicit per-run `AllocationContext`; nothing is module-global.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from components.compiler_construction import cc_arc10_handoff as H
from components.compiler_construction.cc_arc10_model import ROOT_FRAME, SLOT, STACK, SYMBOL, TEMP, TEMPORARY, StorageMap, StorageObject, loc

R_SYMBOL = "R_ALLOC_SYMBOL_DECLARATION_ORDER"
R_TEMP = "R_ALLOC_TEMP_BY_NUMBER"
RULES = ((R_SYMBOL, "A source symbol takes the next free slot, in the order the source declares symbols."),
         (R_TEMP, "A temporary tN takes the temporary cell with the same number; temporaries are never given slots and never share cells."))


@dataclass
class AllocationContext:
    frame: str = ROOT_FRAME
    slots_used: int = 0
    trace: list = field(default_factory=list)      # (order, owner, rule, location text)

    def next_slot(self) -> int:
        n = self.slots_used
        self.slots_used += 1
        return n

    def note(self, owner: str, rule: str, where: str) -> None:
        self.trace.append((len(self.trace) + 1, owner, rule, where))


def allocate(inp: H.RuntimeInput, ctx: AllocationContext | None = None) -> StorageMap:
    """The canonical storage map of a ready input (empty map for a not-ready input)."""
    ctx = ctx or AllocationContext()
    if not inp.ready:
        return StorageMap((), (ctx.frame,), "canonical")
    objs = []
    for s in sorted(inp.symbols, key=lambda s: int(s.sid[2:])):
        where = loc(ctx.frame, SLOT, ctx.next_slot())
        objs.append(StorageObject(f"OBJ_{s.sid}", SYMBOL, s.sid, s.type, where, s.scope_id, s.decl_node, s.span, R_SYMBOL))
        ctx.note(s.sid, R_SYMBOL, where.text)
    for t in inp.temps:
        where = loc(ctx.frame, TEMP, int(t.name[1:]))
        objs.append(StorageObject(f"OBJ_{t.name}", TEMPORARY, t.name, t.type, where, None, t.node_id, None, R_TEMP))
        ctx.note(t.name, R_TEMP, where.text)
    return StorageMap(tuple(objs), (ctx.frame,), "canonical")


def allocation_rows(inp: H.RuntimeInput) -> list[dict]:
    ctx = AllocationContext()
    allocate(inp, ctx)
    return [{"Order": o, "Owner": w, "Rule": r, "Location": l} for o, w, r, l in ctx.trace]
