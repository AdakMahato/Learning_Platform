"""Arc 7 binding tests: use node -> symbol id -> declaration node id,
checked as exact relationships (not merely names), plus lookup evidence and
the cross-view synchronization function. Hand-authored expectations.

Run via:
    python -m components.compiler_construction.cc_arc7_binding_tests
"""

from __future__ import annotations

from components.compiler_construction import cc_arc7_ast_v1 as ast1
from components.compiler_construction import cc_arc7_fixtures as F
from components.compiler_construction import cc_arc7_semantic_model as S
from components.compiler_construction import cc_arc7_semantic_queries as Q
from components.compiler_construction.cc_arc7_test_kit import Checker

c = Checker("bindings")

src = F.source_of("shadow_basic")
sp = S.analyze_program(src)
outer_decl = next(n for n in ast1.walk(sp.ast) if isinstance(n, ast1.VarDeclaration) and n.span[0] == src.index("int x = 1;"))
inner_decl = next(n for n in ast1.walk(sp.ast) if isinstance(n, ast1.VarDeclaration) and n.span[0] == src.index("int x = 2;"))
inner_use_off = src.index("print(x);") + len("print(")
outer_use_off = src.rindex("print(x);") + len("print(")
b_inner = next(b for b in sp.bindings if sp.occurrences[[o.occurrence_id for o in sp.occurrences].index(b.occurrence_id)].span[0] == inner_use_off)
b_outer = next(b for b in sp.bindings if sp.occurrences[[o.occurrence_id for o in sp.occurrences].index(b.occurrence_id)].span[0] == outer_use_off)

c.check("B1: the inner use binds to SY2 and to the INNER declaration node", (b_inner.symbol_id, b_inner.declaration_node_id) == ("SY2", inner_decl.node_id))
c.check("B2: the outer use binds to SY1 and to the OUTER declaration node", (b_outer.symbol_id, b_outer.declaration_node_id) == ("SY1", outer_decl.node_id))
c.check("B3: the use node id in the binding is the Identifier node itself",
        sp.node_index[b_inner.use_node_id].name == "x" and sp.node_index[b_inner.use_node_id].span[0] == inner_use_off)
c.check("B4: the two bindings have different symbols AND different declaration nodes", b_inner.symbol_id != b_outer.symbol_id and b_inner.declaration_node_id != b_outer.declaration_node_id)

# unresolved bindings
sp2 = S.analyze_program("print(nothing);")
b = sp2.bindings[0]
c.check("B5: an unresolved use carries symbol=None, declaration=None and a failure reason",
        (b.symbol_id, b.declaration_node_id, b.failure_reason) == (None, None, "UNDECLARED"))
c.check("B6: an unresolved occurrence has no symbol either", sp2.occurrences[0].symbol_id is None)

# occurrences
sp3 = S.analyze_program("int a = 1;\nint b = a;\nb = a + b;")
occ = [(o.name, o.role) for o in sp3.occurrences]
c.check("B7: name occurrences in source order with roles (declaration / use / assignment target)",
        occ == [("a", "DECLARATION"), ("b", "DECLARATION"), ("a", "USE"), ("b", "ASSIGN_TARGET"), ("a", "USE"), ("b", "USE")], str(occ))
c.check("B8: every declaration occurrence carries its own symbol id; occurrence ids are O1..On",
        [o.symbol_id for o in sp3.occurrences if o.role == "DECLARATION"] == ["SY1", "SY2"] and [o.occurrence_id for o in sp3.occurrences] == [f"O{i}" for i in range(1, 7)])
c.check("B9: symbol reference lists match the bindings exactly (a used twice, b used twice: assignment target + read)",
        [(s.name, len(s.reference_ids)) for s in sp3.symbols] == [("a", 2), ("b", 2)])
c.check("B10: an assignment TARGET is a binding like any other use",
        any(bd.name == "b" and sp3.node_index[bd.use_node_id].kind == "Assignment" for bd in sp3.bindings))

# focus / synchronization
occ_id = next(o.occurrence_id for o in sp.occurrences if o.span[0] == inner_use_off)
f = Q.focus(sp, Q.SEL_OCCURRENCE, occ_id)
c.check("B11: selecting a source occurrence resolves node, scope, symbol, declaration, binding and type together",
        (f.node_id, f.scope_id, f.symbol_id, f.declaration_node_id, f.type_text) == (b_inner.use_node_id, "SC1", "SY2", inner_decl.node_id, "int") and f.binding_id == b_inner.binding_id)
f2 = Q.focus(sp, Q.SEL_SYMBOL, "SY1")
c.check("B12: selecting a symbol resolves its declaration, owning scope, type and ALL bound references",
        (f2.scope_id, f2.declaration_node_id, f2.type_text, f2.reference_binding_ids) == ("SC0", outer_decl.node_id, "int", (b_outer.binding_id,)))
d_sp = S.analyze_program(F.source_of("capstone_review"))
dup = next(d for d in d_sp.diagnostics if d.category == S.CAT_DUPLICATE)
f3 = Q.focus(d_sp, Q.SEL_DIAGNOSTIC, dup.diagnostic_id)
c.check("B13: selecting a diagnostic resolves its source span, AST node, related symbol and scope",
        f3.span == dup.span and f3.node_id == dup.primary_node_id and f3.symbol_id == dup.related_symbol_id and f3.scope_id == dup.related_scope_id
        and d_sp.source[slice(*f3.span)] == "total")
f4 = Q.focus(sp, Q.SEL_SCOPE, "SC1")
c.check("B14: selecting a scope resolves its span and owning node", f4.span == sp.scopes[1].span and f4.scope_id == "SC1")
c.check("B15: the meaning-map chain lists SOURCE, AST, SCOPE, SYMBOL, DECLARATION and TYPE for a resolved use",
        [k for k, _ in Q.chain_steps(sp, f)] == ["SOURCE", "AST", "SCOPE", "SYMBOL", "DECLARATION", "TYPE"])
f5 = Q.focus(d_sp, Q.SEL_OCCURRENCE, next(o.occurrence_id for o in d_sp.occurrences if o.name == "missing"))
c.check("B16: focusing the unresolved name shows NO symbol but DOES show its diagnostic",
        f5.symbol_id is None and len(f5.diagnostic_ids) == 1 and Q.diagnostic(d_sp, f5.diagnostic_ids[0]).category == S.CAT_UNDECLARED)
groups, unresolved = Q.cross_reference(d_sp)
c.check("B17: the cross-reference graph is built from real bindings: unresolved uses are listed apart from resolved ones",
        [b.name for b in unresolved] == ["missing"] and sum(len(u) for _, u in groups) == len(d_sp.bindings) - 1)
c.check("B18: focus on an unknown id returns an empty focus rather than crashing", Q.focus(sp, Q.SEL_SYMBOL, "SY99").symbol_id is None)
c.check("B19: source marking is textual, not colour-only", "⟦x⟧" in Q.mark_source("x = 1;", [(0, 1)]))
c.finish()
