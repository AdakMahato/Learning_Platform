"""Arc 10's input: the frozen Arc 9 program (ForgeIR + provenance + bounded execution) plus the scope structure of the frozen Arc 7/8 semantic view.

Arc 10 never re-lowers and never re-resolves names. It reads:
    * semantic symbols (id, spelling, type, declaring node) and bindings from Arc 9's handoff view,
    * ForgeIR instructions with their provenance from Arc 9,
    * the executed instruction sequence from Arc 9's bounded interpreter,
and derives the LEXICAL SCOPES (SC0 = the program, SC1.. = braces in source order) from the same syntax tree.

If the Arc 9 handoff is not ready (invalid program, invalid IR) the result is LOWERING_NOT_READY with the reasons: Arc 10 never fabricates IR.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

from components.compiler_construction import cc_arc9_ir_model as ir
from components.compiler_construction import cc_arc9_profile as P
from components.compiler_construction.cc_arc10_model import Scope

READY = "READY"
LOWERING_NOT_READY = "LOWERING_NOT_READY"
ARITHMETIC = ("+", "-", "*", "/")


@dataclass(frozen=True)
class SymbolRec:
    sid: str
    name: str
    type: str
    decl_node: str
    scope_id: str
    span: tuple[int, int] | None = None


@dataclass(frozen=True)
class TempRec:
    name: str
    type: str
    def_index: int | None
    node_id: str | None = None


@dataclass(frozen=True)
class RuntimeInput:
    source: str
    status: str
    reasons: tuple[str, ...]
    prog: P.IRProgram | None
    unit: ir.IRUnit | None
    scopes: tuple[Scope, ...] = ()
    symbols: tuple[SymbolRec, ...] = ()
    temps: tuple[TempRec, ...] = ()
    scope_of_instr: tuple[str, ...] = ()
    pcs: tuple[int, ...] = ()                      # executed instruction indices, in order (Arc 9 bounded interpreter)
    bindings: tuple[tuple[str, str], ...] = ()     # syntax node id -> semantic symbol id (frozen Arc 7/8 identity)

    @property
    def ready(self) -> bool:
        return self.status == READY

    def scope(self, sid: str) -> Scope | None:
        return next((s for s in self.scopes if s.id == sid), None)

    def chain(self, scope_id: str) -> tuple[str, ...]:
        """Scope ids from the root down to `scope_id`."""
        out, cur = [], scope_id
        while cur is not None:
            out.append(cur)
            cur = self.scope(cur).parent
        return tuple(reversed(out))

    def symbol(self, sid: str) -> SymbolRec | None:
        return next((s for s in self.symbols if s.sid == sid), None)

    def temp(self, name: str) -> TempRec | None:
        return next((t for t in self.temps if t.name == name), None)

    def binding(self, node_id: str) -> str | None:
        return dict(self.bindings).get(node_id)

    @property
    def n_steps(self) -> int:
        return len(self.pcs)


def _result_type(i: ir.Instr, by_temp: dict[str, str], sym_type: dict[str, str]) -> str:
    if i.kind == ir.CONST:
        return i.a.ty
    if i.kind == ir.READ:
        return sym_type.get(i.a.sid, "int")
    if i.kind == ir.UN:
        return "bool"
    return "int" if i.op in ARITHMETIC else "bool"


@lru_cache(maxsize=256)
def build_input(source: str, unit: ir.IRUnit | None = None) -> RuntimeInput:
    prog = P.build_program(source, unit)
    if not prog.view.ready or prog.unit is None:
        why = tuple(prog.view.reasons) or ("the Arc 9 lowering produced no ForgeIR",)
        return RuntimeInput(source, LOWERING_NOT_READY, why, prog, prog.unit)
    if prog.report is None or not prog.report.valid:
        why = tuple(f"[{i.code}] {i.message}" for i in (prog.report.issues if prog.report else ())[:3]) or ("the ForgeIR is not valid",)
        return RuntimeInput(source, LOWERING_NOT_READY, why, prog, prog.unit)
    view = prog.view
    nodes = dict(view.nodes)
    scope_nodes = [n for n, vn in view.nodes if vn.kind in ("Program", "Block")]
    sc_id = {n: f"SC{k}" for k, n in enumerate(scope_nodes)}

    def scope_node_of(node_id: str | None) -> str:
        cur = node_id
        while cur is not None and cur not in sc_id:
            cur = nodes[cur].parent if cur in nodes else None
        return cur if cur is not None else scope_nodes[0]

    parent_scope = {}
    for n in scope_nodes:
        up = nodes[n].parent
        parent_scope[n] = sc_id[scope_node_of(up)] if up is not None else None
    symbols = tuple(SymbolRec(s.sid, s.name, s.type, s.decl_node, sc_id[scope_node_of(nodes[s.decl_node].parent)], nodes[s.decl_node].span) for s in view.symbols)
    parent_of_id = {sc_id[n]: parent_scope[n] for n in scope_nodes}
    scopes = []
    for n in scope_nodes:
        depth, cur = 0, parent_scope[n]
        while cur is not None:
            depth += 1
            cur = parent_of_id[cur]
        scopes.append(Scope(sc_id[n], n, parent_scope[n], depth, tuple(s.sid for s in symbols if s.scope_id == sc_id[n])))
    sym_type = {s.sid: s.type for s in symbols}
    scope_of_instr, prev = [], "SC0"
    for i in prog.unit.instructions:
        node = i.prov.source_node_id if i.prov is not None else None
        prev = sc_id[scope_node_of(node)] if node is not None else prev
        scope_of_instr.append(prev)
    by_temp: dict[str, str] = {}
    temps: dict[str, TempRec] = {}
    for n, i in enumerate(prog.unit.instructions):
        d = i.defines()
        if d is not None and d.name not in temps:
            by_temp[d.name] = _result_type(i, by_temp, sym_type)
            temps[d.name] = TempRec(d.name, by_temp[d.name], n, i.prov.source_node_id if i.prov is not None else None)
        for u in i.uses():
            if isinstance(u, ir.Temp) and u.name not in temps:
                temps[u.name] = TempRec(u.name, "int", None, None)
    ordered = tuple(sorted(temps.values(), key=lambda t: int(t.name[1:]) if t.name[1:].isdigit() else 0))
    pcs = tuple(s.pc for s in prog.execution.steps) if prog.execution is not None else ()
    return RuntimeInput(source, READY, (), prog, prog.unit, tuple(scopes), symbols, ordered, tuple(scope_of_instr), pcs, tuple(view.bindings))
