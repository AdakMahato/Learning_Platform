"""The ONE storage resolver: Arc 9 instruction operands -> semantic symbol / temporary -> storage object -> runtime location.

    READ  t3, S_1   resolve S_1 -> its storage object -> its location -> LOAD the current value -> put it in t3 (and t3 lives in its own temporary cell)
    WRITE S_1, t7   resolve t7 (its cell) and S_1 (its location) -> STORE the value of t7 there

A missing owner is reported (None location), never silently created.
"""

from __future__ import annotations

from components.compiler_construction import cc_arc9_ir_model as ir
from components.compiler_construction import cc_arc10_handoff as H
from components.compiler_construction.cc_arc10_model import Access, StorageMap


def _where(smap: StorageMap, owner: str | None) -> str | None:
    obj = smap.by_owner(owner) if owner else None
    return obj.location.text if obj is not None else None


def resolve(inp: H.RuntimeInput, smap: StorageMap, index: int) -> Access:
    i = inp.unit.instructions[index]
    k = i.kind
    if k == ir.READ:
        return Access(index, "READ", i.a.sid, _where(smap, i.a.sid), i.dest.name, _where(smap, i.dest.name), direction="load")
    if k == ir.WRITE:
        return Access(index, "WRITE", i.a.sid, _where(smap, i.a.sid), i.b.name, _where(smap, i.b.name), direction="store")
    if k == ir.CONST:
        return Access(index, "CONST", None, None, i.dest.name, _where(smap, i.dest.name))
    srcs = tuple((u.name, _where(smap, u.name) or "?") for u in i.uses() if isinstance(u, ir.Temp))
    dest = i.dest.name if i.dest is not None else None
    return Access(index, k, None, None, dest, _where(smap, dest), sources=srcs)


def resolve_all(inp: H.RuntimeInput, smap: StorageMap) -> tuple[Access, ...]:
    if not inp.ready:
        return ()
    return tuple(resolve(inp, smap, n) for n in range(len(inp.unit)))


def symbol_accesses(accesses: tuple[Access, ...]) -> tuple[Access, ...]:
    return tuple(a for a in accesses if a.kind in ("READ", "WRITE"))
