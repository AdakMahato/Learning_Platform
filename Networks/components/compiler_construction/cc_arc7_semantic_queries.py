"""Compiler Construction Arc 7's pure query layer over `SemanticProgram`.

Every visual and every mission task reads the semantic model THROUGH this
module. It contains no analysis logic of its own: each function is a
deterministic projection of real `SemanticProgram` data (a lookup, a
join, a formatting). The key entry point is `focus()`, the single
cross-view synchronization function (Part 26/62): give it a selection
(source occurrence, symbol, scope, diagnostic, or AST node) and it returns
every related entity from the same authoritative model - so a selection
in one pane can never drift from what another pane shows.
"""

from __future__ import annotations

from dataclasses import dataclass

from components.compiler_construction import cc_arc7_ast_v1 as ast1
from components.compiler_construction import cc_arc7_semantic_model as sm
from components.compiler_construction import cc_arc7_semantic_rules as rules
from components.compiler_construction.cc_arc3_ast_model import Declaration, Assignment, Print, BinaryExpression, Identifier, IntegerLiteral

SEL_OCCURRENCE = "occurrence"
SEL_SYMBOL = "symbol"
SEL_SCOPE = "scope"
SEL_DIAGNOSTIC = "diagnostic"
SEL_NODE = "node"


@dataclass(frozen=True)
class Focus:
    kind: str
    ident: str
    span: tuple[int, int] | None = None
    occurrence_id: str | None = None
    node_id: str | None = None
    scope_id: str | None = None
    symbol_id: str | None = None
    declaration_node_id: str | None = None
    binding_id: str | None = None
    type_text: str | None = None
    diagnostic_ids: tuple[str, ...] = ()
    reference_binding_ids: tuple[str, ...] = ()
    expected: str | None = None
    actual: str | None = None
    dependency_status: str | None = None
    caused_by: tuple[str, ...] = ()


# ---------------------------------------------------------------------------
# Lookup helpers
# ---------------------------------------------------------------------------


def symbol(sp: sm.SemanticProgram, symbol_id: str | None) -> sm.Symbol | None:
    return next((s for s in sp.symbols if s.symbol_id == symbol_id), None) if symbol_id else None


def scope(sp: sm.SemanticProgram, scope_id: str | None) -> sm.Scope | None:
    return next((s for s in sp.scopes if s.scope_id == scope_id), None) if scope_id else None


def occurrence(sp: sm.SemanticProgram, occurrence_id: str | None) -> sm.Occurrence | None:
    return next((o for o in sp.occurrences if o.occurrence_id == occurrence_id), None) if occurrence_id else None


def diagnostic(sp: sm.SemanticProgram, diagnostic_id: str | None) -> sm.Diagnostic | None:
    return next((d for d in sp.diagnostics if d.diagnostic_id == diagnostic_id), None) if diagnostic_id else None


def binding_of_occurrence(sp: sm.SemanticProgram, occurrence_id: str) -> sm.Binding | None:
    return next((b for b in sp.bindings if b.occurrence_id == occurrence_id), None)


def uses_of(sp: sm.SemanticProgram, symbol_id: str) -> tuple[sm.Binding, ...]:
    return tuple(b for b in sp.bindings if b.symbol_id == symbol_id)


def diagnostics_at_node(sp: sm.SemanticProgram, node_id: str) -> tuple[sm.Diagnostic, ...]:
    return tuple(d for d in sp.diagnostics if d.primary_node_id == node_id)


def type_of_node(sp: sm.SemanticProgram, node_id: str | None) -> str | None:
    tr = sp.expression_types.get(node_id) if node_id else None
    return tr.type if tr is not None else None


def node_label(node) -> str:
    if isinstance(node, IntegerLiteral):
        return f"IntegerLiteral {node.value}"
    if isinstance(node, ast1.BooleanLiteral):
        return f"BooleanLiteral {str(node.value).lower()}"
    if isinstance(node, Identifier):
        return f"Identifier {node.name}"
    if isinstance(node, BinaryExpression):
        return f"Binary {node.operator}"
    if isinstance(node, ast1.UnaryExpression):
        return f"Unary {node.operator}"
    if isinstance(node, ast1.VarDeclaration):
        return f"Declaration {node.declared_type} {node.name}"
    if isinstance(node, ast1.TargetedAssignment):
        return f"Assignment {node.target}"
    if isinstance(node, Print):
        return "Print"
    if isinstance(node, ast1.IfStatement):
        return "If" + (" / else" if node.else_block else "")
    if isinstance(node, ast1.Block):
        return "Block"
    return node.kind


# ---------------------------------------------------------------------------
# The synchronization function
# ---------------------------------------------------------------------------


def focus(sp: sm.SemanticProgram, kind: str, ident: str) -> Focus:
    """Resolve one selection to every related entity of the SAME model."""
    if kind == SEL_OCCURRENCE:
        occ = occurrence(sp, ident)
        if occ is None:
            return Focus(kind, ident)
        b = binding_of_occurrence(sp, occ.occurrence_id)
        sym = symbol(sp, occ.symbol_id)
        node_type = type_of_node(sp, occ.node_id) if occ.role == sm.ROLE_USE else (sym.declared_type if sym else None)
        if occ.role == sm.ROLE_ASSIGN_TARGET and sym is not None:
            node_type = sym.declared_type
        diags = tuple(d.diagnostic_id for d in sp.diagnostics if d.span == occ.span)
        return Focus(kind, ident, occ.span, occ.occurrence_id, occ.node_id, occ.scope_id,
                     occ.symbol_id, sym.declaration_node_id if sym else None, b.binding_id if b else None,
                     node_type, diags)
    if kind == SEL_SYMBOL:
        sym = symbol(sp, ident)
        if sym is None:
            return Focus(kind, ident)
        decl_occ = next((o for o in sp.occurrences if o.node_id == sym.declaration_node_id and o.role == sm.ROLE_DECLARATION), None)
        diags = tuple(d.diagnostic_id for d in sp.diagnostics if d.related_symbol_id == sym.symbol_id or d.primary_node_id == sym.declaration_node_id)
        return Focus(kind, ident, sym.declaration_span, decl_occ.occurrence_id if decl_occ else None, sym.declaration_node_id,
                     sym.scope_id, sym.symbol_id, sym.declaration_node_id, None, sym.declared_type, diags, sym.reference_ids)
    if kind == SEL_SCOPE:
        sc = scope(sp, ident)
        if sc is None:
            return Focus(kind, ident)
        diags = tuple(d.diagnostic_id for d in sp.diagnostics if d.related_scope_id == sc.scope_id)
        return Focus(kind, ident, sc.span, None, sc.node_id, sc.scope_id, None, None, None, None, diags)
    if kind == SEL_DIAGNOSTIC:
        d = diagnostic(sp, ident)
        if d is None:
            return Focus(kind, ident)
        node_scope_id = sp.node_scope.get(d.primary_node_id)
        return Focus(kind, ident, d.span, None, d.primary_node_id, d.related_scope_id or node_scope_id, d.related_symbol_id,
                     symbol(sp, d.related_symbol_id).declaration_node_id if symbol(sp, d.related_symbol_id) else None,
                     None, type_of_node(sp, d.primary_node_id), (d.diagnostic_id,), (), d.expected, d.actual,
                     d.dependency_status, d.caused_by)
    if kind == SEL_NODE:
        node = sp.node_index.get(ident)
        if node is None:
            return Focus(kind, ident)
        return Focus(kind, ident, node.span, None, ident, sp.node_scope.get(ident), None, None, None,
                     type_of_node(sp, ident), tuple(d.diagnostic_id for d in diagnostics_at_node(sp, ident)))
    return Focus(kind, ident)


def chain_steps(sp: sm.SemanticProgram, f: Focus) -> list[tuple[str, str]]:
    """The Meaning Map's textual chain: SOURCE -> AST -> SCOPE -> SYMBOL ->
    DECLARATION -> TYPE -> DIAGNOSTICS, using only what `focus` resolved."""
    steps: list[tuple[str, str]] = []
    if f.span is not None:
        steps.append(("SOURCE", f"`{ast1.span_text(sp.source, f.span)}` at {ast1.span_label(sp.source, f.span)}"))
    if f.node_id:
        node = sp.node_index.get(f.node_id)
        steps.append(("AST", f"{f.node_id}: {node_label(node) if node is not None else '?'}"))
    if f.scope_id:
        sc = scope(sp, f.scope_id)
        steps.append(("SCOPE", f"{f.scope_id} ({sc.origin}, depth {sc.depth})" if sc else f.scope_id))
    if f.symbol_id:
        sym = symbol(sp, f.symbol_id)
        steps.append(("SYMBOL", f"{f.symbol_id}: {sym.name} : {sym.declared_type}" + (f" [{sym.status}]" if sym.status != sm.SYMBOL_CANONICAL else "")))
    if f.declaration_node_id:
        dn = sp.node_index.get(f.declaration_node_id)
        steps.append(("DECLARATION", f"{f.declaration_node_id}: {node_label(dn) if dn is not None else '?'}"))
    if f.type_text:
        steps.append(("TYPE", rules.display_type(f.type_text)))
    for did in f.diagnostic_ids:
        d = diagnostic(sp, did)
        if d:
            steps.append(("DIAGNOSTIC", f"{d.diagnostic_id} {d.category} ({d.dependency_status})"))
    return steps


# ---------------------------------------------------------------------------
# Labels and source rendering
# ---------------------------------------------------------------------------


def occurrence_label(sp: sm.SemanticProgram, occ: sm.Occurrence) -> str:
    line, col = ast1.line_col(sp.source, occ.span[0])
    role = {sm.ROLE_DECLARATION: "declares", sm.ROLE_USE: "uses", sm.ROLE_ASSIGN_TARGET: "assigns"}[occ.role]
    return f"{occ.occurrence_id}: {occ.name} (line {line}, col {col}) - {role}"


def symbol_label(sp: sm.SemanticProgram, sym: sm.Symbol) -> str:
    line, _ = ast1.line_col(sp.source, sym.declaration_span[0])
    return f"{sym.symbol_id}: {sym.name} : {sym.declared_type} (declared line {line})"


def mark_source(source: str, spans: list[tuple[int, int]], open_mark: str = "⟦", close_mark: str = "⟧") -> str:
    """Return `source` with every span wrapped in visible textual markers
    (never colour-only). Overlapping/nested spans are merged."""
    merged: list[list[int]] = []
    for a, b in sorted(s for s in spans if s):
        if merged and a <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], b)
        else:
            merged.append([a, b])
    out, pos = [], 0
    for a, b in merged:
        out.append(source[pos:a])
        out.append(open_mark + source[a:b] + close_mark)
        pos = b
    out.append(source[pos:])
    return "".join(out)


def numbered(source: str) -> str:
    return "\n".join(f"{i + 1:>2} | {ln}" for i, ln in enumerate(source.split("\n")))


# ---------------------------------------------------------------------------
# Scope / symbol / cross-reference projections
# ---------------------------------------------------------------------------


def scope_tree_rows(sp: sm.SemanticProgram) -> list[tuple[int, sm.Scope]]:
    """Pre-order (depth, scope) rows of the real scope tree."""
    children: dict[str | None, list[sm.Scope]] = {}
    for s in sp.scopes:
        children.setdefault(s.parent_scope_id, []).append(s)
    rows: list[tuple[int, sm.Scope]] = []

    def walk(parent: str | None) -> None:
        for s in children.get(parent, []):
            rows.append((s.depth, s))
            walk(s.scope_id)

    walk(None)
    return rows


def symbol_rows(sp: sm.SemanticProgram) -> list[dict]:
    rows = []
    for s in sp.symbols:
        line, col = ast1.line_col(sp.source, s.declaration_span[0])
        vline, vcol = ast1.line_col(sp.source, s.visibility_start)
        rows.append({
            "ID": s.symbol_id, "Name": s.name, "Type": s.declared_type, "Scope": s.scope_id,
            "Declaration": f"line {line}, col {col}", "Visible from": f"line {vline}, col {vcol}",
            "References": len(s.reference_ids),
            "Status": s.status + (f" (duplicate of {s.duplicate_of})" if s.duplicate_of else "") + (f"; shadows {s.shadowed_symbol_id}" if s.shadowed_symbol_id else ""),
        })
    return rows


def cross_reference(sp: sm.SemanticProgram) -> tuple[list[tuple[sm.Symbol, tuple[sm.Binding, ...]]], tuple[sm.Binding, ...]]:
    """Declaration -> bound uses (from the REAL bindings), plus unresolved uses."""
    groups = [(s, uses_of(sp, s.symbol_id)) for s in sp.symbols if s.status == sm.SYMBOL_CANONICAL]
    unresolved = tuple(b for b in sp.bindings if b.symbol_id is None)
    return groups, unresolved


def shadow_pairs(sp: sm.SemanticProgram) -> list[tuple[sm.Symbol, sm.Symbol]]:
    """(inner symbol, outer symbol it shadows)."""
    out = []
    for s in sp.symbols:
        if s.shadowed_symbol_id:
            out.append((s, symbol(sp, s.shadowed_symbol_id)))
    return out


def expression_roots(sp: sm.SemanticProgram) -> list:
    """Root expression nodes of every statement-level expression, source order."""
    roots = []
    for node in ast1.walk(sp.ast) if sp.ast is not None else ():
        if isinstance(node, Declaration):
            roots.append(node.initializer)
        elif isinstance(node, (Assignment, Print)):
            roots.append(node.value)
        elif isinstance(node, ast1.IfStatement):
            roots.append(node.condition)
    return [r for r in roots if r is not None]


def expression_tree_lines(sp: sm.SemanticProgram, root, indent: int = 0) -> list[str]:
    """Indented pre-order lines `label : type [rule]` - types read straight
    from `sp.expression_types`, never authored separately."""
    tr = sp.expression_types.get(root.node_id)
    label = node_label(root)
    t = rules.display_type(tr.type) if tr else "?"
    status = "" if not tr or tr.status == rules.STATUS_VALID else f"  [{tr.status.lower()}]"
    rule = f"  via {tr.rule_id}" if tr and tr.rule_id and tr.operator else ""
    lines = [f"{'  ' * indent}{label} : {t}{rule}{status}"]
    for c in ast1.children_of(root):
        if isinstance(c, ast1.Block):
            continue
        lines.extend(expression_tree_lines(sp, c, indent + 1))
    return lines


def primary_diagnostics(sp: sm.SemanticProgram) -> tuple[sm.Diagnostic, ...]:
    return tuple(d for d in sp.diagnostics if d.dependency_status == sm.DEP_PRIMARY)


def dependent_diagnostics(sp: sm.SemanticProgram) -> tuple[sm.Diagnostic, ...]:
    return tuple(d for d in sp.diagnostics if d.dependency_status == sm.DEP_DEPENDENT)


def use_occurrences(sp: sm.SemanticProgram) -> tuple[sm.Occurrence, ...]:
    return tuple(o for o in sp.occurrences if o.role != sm.ROLE_DECLARATION)


def declaration_occurrences(sp: sm.SemanticProgram) -> tuple[sm.Occurrence, ...]:
    return tuple(o for o in sp.occurrences if o.role == sm.ROLE_DECLARATION)


def visible_at(sp: sm.SemanticProgram, occ: sm.Occurrence) -> tuple[sm.Symbol, ...]:
    return sm.visible_symbols(sp.scopes, sp.symbols, occ.scope_id, occ.span[0])
