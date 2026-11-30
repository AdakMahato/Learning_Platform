"""The Arc 7/8 -> Arc 9 handoff: a thin, read-only LOWERING VIEW over the frozen semantic facts.

Arc 9 never re-implements semantic analysis. `build_view(source)` asks Arc 8's single entry point (`analyze_flow`, which in
turn uses Arc 7's frozen parser and Arc 8's attribute engine) for the facts lowering needs - structure, spans, operators,
declared types, each expression's type, and the symbol every name occurrence is bound to - and repackages them WITHOUT
altering any of them. If the source is not accepted by the parser, or its semantic status is not clean, lowering is BLOCKED:
the compiler does not invent a meaning for a program whose meaning was never established.

Symbol identity: a declaration's semantic symbol is named `S_<k>` where `N<k>` is the declaring node. The spelling never
identifies a symbol (two different `x` declarations are two different symbols).
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

from components.compiler_construction import cc_arc8_profile as prof
from components.compiler_construction import cc_arc8_scope_flow_model as sf
from components.compiler_construction.cc_arc9_ir_model import SymbolInfo

READY = "READY"
BLOCKED_SYNTAX = "BLOCKED_SYNTAX"
BLOCKED_SEMANTICS = "BLOCKED_SEMANTICS"
BLOCKED_BOUNDS = "BLOCKED_BOUNDS"


def symbol_id_for(decl_node_id: str) -> str:
    return "S_" + decl_node_id.lstrip("N")


@dataclass(frozen=True)
class VNode:
    id: str
    kind: str
    parent: str | None
    role: str | None
    children: tuple[tuple[str, str], ...]
    name: str | None = None
    operator: str | None = None
    declared_type: str | None = None
    value: object = None
    span: tuple[int, int] | None = None


@dataclass(frozen=True)
class LoweringView:
    source: str
    status: str
    reasons: tuple[str, ...] = ()
    nodes: tuple[tuple[str, VNode], ...] = ()                 # pre-order
    types: tuple[tuple[str, str], ...] = ()                   # node id -> int | bool   (expressions)
    bindings: tuple[tuple[str, str], ...] = ()                # Identifier/LHS/Declaration node id -> symbol id
    symbols: tuple[SymbolInfo, ...] = ()

    @property
    def ready(self) -> bool:
        return self.status == READY

    def node(self, nid: str) -> VNode:
        return dict(self.nodes)[nid]

    def kids(self, nid: str) -> dict[str, str]:
        return dict(self.node(nid).children)

    def order(self) -> list[str]:
        return [n for n, _ in self.nodes]

    def type_of(self, nid: str) -> str | None:
        return dict(self.types).get(nid)

    def symbol_of(self, nid: str) -> SymbolInfo | None:
        sid = dict(self.bindings).get(nid)
        return next((s for s in self.symbols if s.sid == sid), None)

    def text_of(self, nid: str) -> str:
        sp = self.node(nid).span
        return self.source[sp[0]:sp[1]] if sp else ""


def _role(tree, n) -> str | None:
    if n.parent_id is None:
        return None
    for r, c in tree.nodes[n.parent_id].children:
        if c.node_id == n.node_id:
            return r
    return None


@lru_cache(maxsize=256)
def build_view(source: str) -> LoweringView:
    flow = prof.analyze_flow(source)
    if flow.status == prof.ST_BOUNDS:
        return LoweringView(source, BLOCKED_BOUNDS, (flow.note or "the program exceeds the analysis bounds",))
    if not flow.analyzed:
        return LoweringView(source, BLOCKED_SYNTAX, ("the parser did not accept this source, so there is no syntax tree to lower",))
    sem = prof.semantic_status(flow)
    if sem != prof.SEM_CLEAN:
        reasons = []
        unresolved = sum(1 for _, _, s in prof.name_uses(flow) if isinstance(s, sf.UnknownReference))
        dup = sum(1 for s in prof.declaration_symbols(flow) if s.status == sf.DUPLICATE)
        if unresolved:
            reasons.append(f"{unresolved} name occurrence(s) are not bound to any declaration")
        if dup:
            reasons.append(f"{dup} duplicate declaration(s)")
        bad = sum(1 for i, inst in flow.graph.instances.items() if inst.attr == "check" and str(flow.value(i)) == "INVALID")
        if bad:
            reasons.append(f"{bad} construct(s) violate a type or context rule")
        if not reasons:
            reasons.append(f"semantic status is {sem}")
        return LoweringView(source, BLOCKED_SEMANTICS, tuple(reasons))
    nodes, types, binds, syms = [], [], [], {}
    tree = flow.tree

    def walk(n):
        nodes.append((n.node_id, VNode(n.node_id, n.kind, n.parent_id, _role(tree, n), tuple((r, c.node_id) for r, c in n.children),
                                       n.intrinsics.get("name"), n.intrinsics.get("operator"), n.intrinsics.get("declared_type"),
                                       n.intrinsics.get("value"), n.span)))
        for _, c in n.children:
            walk(c)

    walk(tree.root)
    for nid, vn in nodes:
        if f"{nid}.type" in flow.graph.instances:
            types.append((nid, str(flow.value(f"{nid}.type"))))
        if vn.kind in ("Declaration", "Identifier", "LHS"):
            sym = flow.value(f"{nid}.symbol")
            if isinstance(sym, sf.FlowSymbol):
                sid = symbol_id_for(sym.declaration_node_id)
                binds.append((nid, sid))
                syms.setdefault(sid, SymbolInfo(sid, sym.name, sym.type, sym.declaration_node_id))
    ordered = tuple(syms[k] for k in sorted(syms, key=lambda s: int(s[2:])))
    return LoweringView(source, READY, (), tuple(nodes), tuple(types), tuple(binds), ordered)
