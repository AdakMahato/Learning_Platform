"""Arc 7 symbol tests: declarations, identity, duplicates, shadowing,
source-order visibility. Every expectation is hand-authored from the
ForgeLang V1 semantic rules (Arc 7 Part 8/9/80) - never read back from
the analyzer.

Run via:
    python -m components.compiler_construction.cc_arc7_symbol_tests
"""

from __future__ import annotations

from components.compiler_construction import cc_arc7_fixtures as F
from components.compiler_construction import cc_arc7_language_v1 as L
from components.compiler_construction import cc_arc7_semantic_model as S
from components.compiler_construction.cc_arc7_test_kit import Checker

c = Checker("symbols")


def sym_rows(src):
    sp = S.analyze_program(src)
    return [(s.symbol_id, s.name, s.declared_type, s.scope_id, s.status, s.duplicate_of, s.shadowed_symbol_id) for s in sp.symbols]


# ---- simple declaration --------------------------------------------------
src = "int x = 3;\nprint(x);"
sp = S.analyze_program(src)
c.check("S1: one declaration makes exactly one canonical symbol SY1 (x:int, global)",
        sym_rows(src) == [("SY1", "x", "int", "SC0", "CANONICAL", None, None)])
sy = sp.symbols[0]
c.check("S2: visibility starts just past the declaration's semicolon (offset 10) and lasts to the end of its scope",
        sy.visibility_start == len("int x = 3;") == 10 and sy.visibility_end == len(src))
c.check("S3: the declaration span is the NAME's exact span", src[slice(*sy.declaration_span)] == "x" and sy.declaration_span == (4, 5))
c.check("S4: the symbol records its single reference", len(sy.reference_ids) == 1)

# ---- multiple declarations ----------------------------------------------
c.check("S5: three declarations -> SY1..SY3 in source order with their declared types",
        sym_rows(F.source_of("ledger_multi")) == [("SY1", "x", "int", "SC0", "CANONICAL", None, None),
                                                   ("SY2", "total", "int", "SC0", "CANONICAL", None, None),
                                                   ("SY3", "ready", "bool", "SC0", "CANONICAL", None, None)])

# ---- duplicates are NOT shadows -----------------------------------------
rows = sym_rows("int x = 1;\nint x = 2;")
c.check("S6: a same-scope duplicate is a rejected symbol pointing at the first (no shadowing recorded)",
        rows == [("SY1", "x", "int", "SC0", "CANONICAL", None, None), ("SY2", "x", "int", "SC0", "DUPLICATE_REJECTED", "SY1", None)])
sp = S.analyze_program("int x = 1;\nint x = 2;\nprint(x);")
c.check("S7: uses after a duplicate still bind to the first (canonical) symbol",
        [b.symbol_id for b in sp.bindings] == ["SY1"])
c.check("S8: only ONE canonical symbol exists for a duplicated name", len([s for s in sp.symbols if s.status == S.SYMBOL_CANONICAL]) == 1)

# ---- shadowing creates a NEW symbol and keeps the outer one --------------
sp = S.analyze_program(F.source_of("shadow_basic"))
sy1, sy2 = sp.symbols
c.check("S9: shadowing creates a second, distinct symbol in the inner scope",
        (sy1.symbol_id, sy1.scope_id, sy2.symbol_id, sy2.scope_id) == ("SY1", "SC0", "SY2", "SC1"))
c.check("S10: the inner symbol records which symbol it shadows; the outer records nothing", sy2.shadowed_symbol_id == "SY1" and sy1.shadowed_symbol_id is None)
c.check("S11: the outer symbol is NOT mutated or replaced (type, scope, visibility unchanged)",
        (sy1.declared_type, sy1.scope_id, sy1.status) == ("int", "SC0", "CANONICAL") and sy1.visibility_end == len(sp.source))
c.check("S12: the inner symbol's visibility ends where its block ends (before the final print)",
        sy2.visibility_end < sp.source.rindex("print(x);"))
uses = [(b.name, b.symbol_id) for b in sp.bindings]
c.check("S13: the two uses of x bind to DIFFERENT symbols (inner then outer)", uses == [("x", "SY2"), ("x", "SY1")], str(uses))
c.check("S14: each symbol owns exactly its own reference", [len(s.reference_ids) for s in sp.symbols] == [1, 1])

# ---- sibling scopes may reuse a name -------------------------------------
rows = sym_rows(F.source_of("sibling_blocks"))
c.check("S15: `y` in two SIBLING blocks yields two canonical symbols (not duplicates, not shadows)",
        [(r[1], r[3], r[4], r[5], r[6]) for r in rows if r[1] == "y"] == [("y", "SC1", "CANONICAL", None, None), ("y", "SC2", "CANONICAL", None, None)])

# ---- unresolved / use-before / self-reference / post-scope ---------------
sp = S.analyze_program("print(x);")
b = sp.bindings[0]
c.check("S16: an undeclared use binds to nothing with reason UNDECLARED (never a guessed symbol)",
        b.symbol_id is None and b.declaration_node_id is None and b.failure_reason == S.FAIL_UNDECLARED)
sp = S.analyze_program("print(x);\nint x = 3;")
b = sp.bindings[0]
c.check("S17: use-before-declaration is unresolved with its own reason and the later symbol exists but is not bound",
        b.symbol_id is None and b.failure_reason == S.FAIL_USE_BEFORE_DECLARATION and len(sp.symbols) == 1 and sp.symbols[0].reference_ids == ())
sp = S.analyze_program("int x = x + 1;")
c.check("S18: self-reference cannot see its own symbol (visibility starts after the statement)",
        sp.bindings[0].symbol_id is None and sp.bindings[0].failure_reason == S.FAIL_USE_BEFORE_DECLARATION
        and sp.symbols[0].visibility_start > sp.bindings[0].lookup.offset)
sp = S.analyze_program("int x = 1;\n{\n    int x = x + 1;\n}")
c.check("S19: an inner self-referencing initializer resolves to the OUTER x (inner not yet visible)",
        sp.bindings[0].symbol_id == "SY1")
sp = S.analyze_program(F.source_of("scope_leak"))
b = sp.bindings[0]
c.check("S20: a name used after its scope ended is UNDECLARED (the ended scope is never searched)",
        b.failure_reason == S.FAIL_UNDECLARED and b.lookup.searched_scopes == ("SC0",))

# ---- source order --------------------------------------------------------
sp = S.analyze_program(F.source_of("visibility_demo"))
c.check("S21: `int b = a + 1;` sees `a` (declared earlier, visible from the end of its statement)",
        [(x.name, x.symbol_id) for x in sp.bindings[:1]] == [("a", "SY1")])
c.check("S22: visibility offsets are strictly increasing in source order for one scope",
        sp.symbols[0].visibility_start < sp.symbols[1].visibility_start)

# ---- deterministic identity ---------------------------------------------
def ids():
    S._analyze.cache_clear()
    L.parse_v1.cache_clear()
    s = S.analyze_program(F.source_of("capstone_review"))
    return ([x.symbol_id for x in s.symbols], [x.scope_id for x in s.scopes], [b.binding_id for b in s.bindings],
            [d.diagnostic_id for d in s.diagnostics], [o.occurrence_id for o in s.occurrences])


first = ids()
S.analyze_program("int q = 1;")  # unrelated analysis between runs
c.check("S23: every id family is identical across cache-cleared re-analyses", first == ids())
c.check("S24: symbol ids are SY1.. with no gaps", first[0] == [f"SY{i}" for i in range(1, len(first[0]) + 1)])
c.finish()
