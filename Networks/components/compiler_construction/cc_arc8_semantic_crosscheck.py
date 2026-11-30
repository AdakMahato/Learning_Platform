"""Arc 8 <-> Arc 7 semantic cross-check (Parts 16, 105).

Arc 7's frozen semantic model is a COMPATIBILITY ORACLE. Arc 8's attribute
engine derives semantic facts on its own (from rules, environments and
dependencies); only AFTER evaluation are the two compared, over NORMALIZED
facts keyed by AST node id:

    scopes        owner node -> parent owner node
    declarations  declaration node -> (status, shadowed declaration node, scope owner)
    bindings      use node -> declaration node | UNRESOLVED:<reason>
    types         expression node -> int | bool | UNKNOWN
    operator ok   operator node -> VALID | INVALID | UNKNOWN
    statement ok  statement node -> OK | ERROR | UNVERIFIABLE
    status        program-level semantic status

Arc 8 never calls Arc 7 to fill an attribute; a mismatch is reported as a
precise `Diff`, never papered over.
"""

from __future__ import annotations

from dataclasses import dataclass

from components.compiler_construction import cc_arc7_semantic_model as sm7
from components.compiler_construction import cc_arc8_attribute_model as am
from components.compiler_construction import cc_arc8_profile as prof
from components.compiler_construction import cc_arc8_scope_flow_model as sf

_CHECK_TO_STATUS = {am.VALID: "OK", am.INVALID: "ERROR", am.UNKNOWN: "UNVERIFIABLE"}
_CHECK_TO_TYPESTATUS = {am.VALID: "VALID", am.INVALID: "INVALID", am.UNKNOWN: "INDETERMINATE"}


@dataclass(frozen=True)
class Diff:
    fact: str
    key: str
    arc8: object
    arc7: object

    def text(self) -> str:
        return f"{self.fact}[{self.key}]: Arc 8 says {self.arc8!r}, Arc 7 says {self.arc7!r}"


@dataclass(frozen=True)
class CrossCheck:
    applicable: bool
    passed: bool
    compared: int
    diffs: tuple[Diff, ...]
    note: str = ""
    arc8_facts: dict | None = None
    arc7_facts: dict | None = None


def _owner(scope_id: str, program_id: str) -> str:
    return program_id if scope_id == sf.GLOBAL_SCOPE_ID else scope_id.split(":", 1)[1]


def _use_key(node_id: str) -> str:
    return node_id.rsplit(".lhs", 1)[0] if node_id.endswith(".lhs") else node_id


def arc8_facts(flow: prof.FlowProgram) -> dict:
    tree, res = flow.tree, flow.result
    pid = tree.root.node_id
    facts: dict = {"scopes": {pid: None}, "declarations": {}, "bindings": {}, "types": {}, "operators": {}, "statements": {}}
    decl_symbols = {s.declaration_node_id: s for s in prof.declaration_symbols(flow)}
    all_decl = list(decl_symbols.values())
    for node in tree.walk():
        nid = node.node_id
        if node.kind == "Block":
            inner = flow.value(am.instance_id(nid, "inner_env"))
            if isinstance(inner, sf.Env):
                parent = inner.parent.scope_id if inner.parent else sf.GLOBAL_SCOPE_ID
                facts["scopes"][nid] = _owner(parent, pid)
        elif node.kind == "Declaration":
            s = flow.value(am.instance_id(nid, "symbol"))
            if isinstance(s, sf.FlowSymbol):
                shadows = decl_symbols_by_id(all_decl).get(s.shadows).declaration_node_id if s.shadows else None
                facts["declarations"][nid] = ("CANONICAL" if s.status == sf.CANONICAL else "DUPLICATE", shadows, _owner(s.scope_id, pid))
        elif node.kind in ("Identifier", "LHS"):
            s = flow.value(am.instance_id(nid, "symbol"))
            key = _use_key(nid)
            if isinstance(s, sf.FlowSymbol):
                facts["bindings"][key] = s.declaration_node_id
            else:
                env = flow.value(am.instance_id(nid, "env_in"))
                chain = {f.scope_id for f in sf.frames(env)} if isinstance(env, sf.Env) else set()
                later = any(d.name == node.intrinsics["name"] and d.scope_id in chain and d.status == sf.CANONICAL for d in all_decl)
                facts["bindings"][key] = "UNRESOLVED:" + ("USE_BEFORE_DECLARATION" if later else "UNDECLARED")
        if node.kind in ("Identifier", "IntegerLiteral", "BooleanLiteral", "Binary", "Unary"):
            facts["types"][nid] = flow.value(am.instance_id(nid, "type"))
        if node.kind in ("Binary", "Unary"):
            facts["operators"][nid] = flow.value(am.instance_id(nid, "check"))
        if node.kind in ("Declaration", "Assignment", "Print", "If"):
            facts["statements"][nid] = _CHECK_TO_STATUS.get(flow.value(am.instance_id(nid, "check")))
    facts["status"] = prof.semantic_status(flow)
    return facts


def decl_symbols_by_id(symbols) -> dict:
    return {s.flow_symbol_id: s for s in symbols}


def arc7_facts(sp) -> dict:
    scope_node = {s.scope_id: s.node_id for s in sp.scopes}
    pid = sp.ast.node_id
    facts: dict = {"scopes": {}, "declarations": {}, "bindings": {}, "types": {}, "operators": {}, "statements": {}}
    for s in sp.scopes:
        facts["scopes"][s.node_id] = scope_node.get(s.parent_scope_id) if s.parent_scope_id else None
    by_id = {s.symbol_id: s for s in sp.symbols}
    for s in sp.symbols:
        shadows = by_id[s.shadowed_symbol_id].declaration_node_id if s.shadowed_symbol_id else None
        facts["declarations"][s.declaration_node_id] = ("CANONICAL" if s.status == sm7.SYMBOL_CANONICAL else "DUPLICATE", shadows, scope_node[s.scope_id])
    for b in sp.bindings:
        facts["bindings"][b.use_node_id] = b.declaration_node_id if b.symbol_id else "UNRESOLVED:" + str(b.failure_reason).replace("UNDECLARED", "UNDECLARED")
    for nid, t in sp.expression_types.items():
        facts["types"][nid] = t.type
        if sp.node_index[nid].kind in ("BinaryExpression", "UnaryExpression"):
            facts["operators"][nid] = {"VALID": am.VALID, "INVALID": am.INVALID, "INDETERMINATE": am.UNKNOWN}[t.status]
    for st in sp.statement_results:
        facts["statements"][st.node_id] = st.status
    facts["status"] = {sm7.SEMANTIC_STATUS_CLEAN: prof.SEM_CLEAN, sm7.SEMANTIC_STATUS_WITH_ERRORS: prof.SEM_ERRORS}.get(sp.semantic_status, prof.SEM_NOT)
    return facts


def cross_check(source: str, flow: prof.FlowProgram | None = None) -> CrossCheck:
    flow = flow or prof.analyze_flow(source)
    sp = sm7.analyze_program(source)
    if not flow.analyzed or not sp.analyzed:
        both = (not flow.analyzed) and (not sp.analyzed)
        return CrossCheck(False, both, 0, (), "neither model analyzes a program the parser rejects" if both else "one model analyzed and the other did not")
    a8, a7 = arc8_facts(flow), arc7_facts(sp)
    diffs: list[Diff] = []
    compared = 0
    for fact in ("scopes", "declarations", "bindings", "types", "operators", "statements"):
        keys = sorted(set(a8[fact]) | set(a7[fact]))
        for k in keys:
            compared += 1
            if a8[fact].get(k, "<absent>") != a7[fact].get(k, "<absent>"):
                diffs.append(Diff(fact, k, a8[fact].get(k, "<absent>"), a7[fact].get(k, "<absent>")))
    compared += 1
    if a8["status"] != a7["status"]:
        diffs.append(Diff("status", "program", a8["status"], a7["status"]))
    return CrossCheck(True, not diffs, compared, tuple(diffs), "", a8, a7)
