"""Arc 7 scope tests: scope tree, parents, depth, lookup chain and order,
visibility, exit behavior. Hand-authored expectations.

Run via:
    python -m components.compiler_construction.cc_arc7_scope_tests
"""

from __future__ import annotations

from components.compiler_construction import cc_arc7_fixtures as F
from components.compiler_construction import cc_arc7_semantic_model as S
from components.compiler_construction import cc_arc7_semantic_queries as Q
from components.compiler_construction.cc_arc7_test_kit import Checker

c = Checker("scopes")

sp = S.analyze_program(F.source_of("nested_ab"))
rows = [(s.scope_id, s.parent_scope_id, s.depth, s.kind, s.origin) for s in sp.scopes]
c.check("SC1: nested blocks A and B give SC0 (global) -> SC1 -> SC2 with depths 0,1,2",
        rows == [("SC0", None, 0, "global", "program"), ("SC1", "SC0", 1, "block", "block"), ("SC2", "SC1", 2, "block", "block")], str(rows))
c.check("SC2: scope spans nest strictly (inner span inside outer span)",
        sp.scopes[2].span[0] > sp.scopes[1].span[0] and sp.scopes[2].span[1] < sp.scopes[1].span[1] and sp.scopes[1].span[1] < sp.scopes[0].span[1])
c.check("SC3: the scope chain from the innermost scope is SC2, SC1, SC0", S.scope_chain(sp.scopes, "SC2") == ("SC2", "SC1", "SC0"))
c.check("SC4: symbols are owned by the scope that declared them (g:SC0, a:SC1, b:SC2)",
        {s.name: s.scope_id for s in sp.symbols} == {"g": "SC0", "a": "SC1", "b": "SC2"})
c.check("SC5: scope symbol lists agree with symbol ownership", [tuple(s.symbol_ids) for s in sp.scopes] == [("SY1",), ("SY2",), ("SY3",)])

# lookup order: inner -> outer, evidence lists every searched scope in order
inner_g = next(b for b in sp.bindings if b.name == "g" and b.lookup.from_scope_id == "SC2")
c.check("SC6: a lookup from SC2 for `g` searches SC2, SC1, then finds it in SC0 (in that order)",
        [(st.scope_id, st.outcome) for st in inner_g.lookup.steps] == [("SC2", "NOT_FOUND"), ("SC1", "NOT_FOUND"), ("SC0", "FOUND")])
c.check("SC7: a lookup from SC2 for `a` stops at SC1 (nearest visible declaration wins; SC0 is never searched)",
        next(b for b in sp.bindings if b.name == "a" and b.lookup.from_scope_id == "SC2").lookup.searched_scopes == ("SC2", "SC1"))
vis = S.visible_symbols(sp.scopes, sp.symbols, "SC2", sp.source.index("print(g + a + b)"))
c.check("SC8: inside SC2 the visible symbols are exactly g, a, b", sorted(s.name for s in vis) == ["a", "b", "g"])
after_exit = S.visible_symbols(sp.scopes, sp.symbols, "SC1", sp.source.index("print(a);"))
c.check("SC9: after leaving SC2 (back in SC1) `b` is no longer visible", sorted(s.name for s in after_exit) == ["a", "g"])
ev = S.lookup_name(sp.scopes, sp.symbols, "b", "SC1", sp.source.index("print(a);"))
c.check("SC10: looking up `b` from SC1 after SC2 has exited fails as UNDECLARED", ev.matched_symbol_id is None and ev.failure_reason == S.FAIL_UNDECLARED)
c.check("SC11: at global level after all blocks, only `g` is visible",
        [s.name for s in S.visible_symbols(sp.scopes, sp.symbols, "SC0", len(sp.source))] == ["g"])

# shadowing: nearest declaration wins, and only from its own visibility point
sp = S.analyze_program(F.source_of("three_level"))
c.check("SC12: three_level builds 3 nested scopes with depths 0,1,2",
        [(s.scope_id, s.parent_scope_id, s.depth) for s in sp.scopes] == [("SC0", None, 0), ("SC1", "SC0", 1), ("SC2", "SC1", 2)])
c.check("SC13: the five uses of x bind, in source order, to SY1, SY2, SY3, SY2, SY1 (nearest declaration, source order)",
        [b.symbol_id for b in sp.bindings if b.name == "x"] == ["SY1", "SY2", "SY3", "SY2", "SY1"], str([b.symbol_id for b in sp.bindings]))
c.check("SC14: SY3 shadows SY2 and SY2 shadows SY1 (a chain, all preserved)",
        {s.symbol_id: s.shadowed_symbol_id for s in sp.symbols} == {"SY1": None, "SY2": "SY1", "SY3": "SY2"})

# if / else blocks
sp = S.analyze_program(F.source_of("if_else_scopes"))
c.check("SC15: `if` then-block and else-block are two SIBLING scopes with distinct origins",
        [(s.scope_id, s.parent_scope_id, s.origin) for s in sp.scopes] == [("SC0", None, "program"), ("SC1", "SC0", "if-then"), ("SC2", "SC0", "if-else")])
c.check("SC16: the same name in then/else blocks is two canonical symbols, no diagnostics",
        [(s.name, s.scope_id, s.status) for s in sp.symbols if s.name == "label"] == [("label", "SC1", "CANONICAL"), ("label", "SC2", "CANONICAL")]
        and sp.semantic_status == S.SEMANTIC_STATUS_CLEAN)
c.check("SC17: the `if` condition belongs to the ENCLOSING scope, not the block it guards",
        sp.node_scope[sp.ast.statements[1].condition.node_id] == "SC0")

# node -> scope map, block ownership
sp = S.analyze_program(F.source_of("nested_read"))
blk = sp.ast.statements[1]
c.check("SC18: a Block node maps to the scope it opens; its contents map to that scope too",
        sp.node_scope[blk.node_id] == "SC1" and sp.node_scope[blk.statements[0].node_id] == "SC1")

# tree projection
rows = [(d, s.scope_id) for d, s in Q.scope_tree_rows(S.analyze_program(F.source_of("sibling_blocks")))]
c.check("SC19: the scope-tree rows are pre-order with sibling depths equal", rows == [(0, "SC0"), (1, "SC1"), (1, "SC2")], str(rows))
c.check("SC20: an empty program still has its global scope", [s.scope_id for s in S.analyze_program("").scopes] == ["SC0"])
c.finish()
