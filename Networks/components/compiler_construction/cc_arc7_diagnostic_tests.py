"""Arc 7 diagnostic tests: category, severity, message, span, expected /
actual, related symbol / scope, dependency status, deterministic ordering,
cascade control. Hand-authored expectations from the Arc 7 spec.

Run via:
    python -m components.compiler_construction.cc_arc7_diagnostic_tests
"""

from __future__ import annotations

from components.compiler_construction import cc_arc7_fixtures as F
from components.compiler_construction import cc_arc7_semantic_model as S
from components.compiler_construction import cc_arc7_semantic_queries as Q
from components.compiler_construction.cc_arc7_test_kit import Checker

c = Checker("diagnostics")


def rows(fixture_or_src):
    src = F.FIXTURES[fixture_or_src].source if fixture_or_src in F.FIXTURES else fixture_or_src
    sp = S.analyze_program(src)
    return sp, [(d.category, d.dependency_status, sp.source[slice(*d.span)]) for d in sp.diagnostics]


# (fixture, expected [(category, dependency, exact source text of span)])
EXPECTED = {
    "undeclared": [("UNDECLARED_IDENTIFIER", "PRIMARY", "x")],
    "use_before": [("USE_BEFORE_DECLARATION", "PRIMARY", "x")],
    "self_ref": [("USE_BEFORE_DECLARATION", "PRIMARY", "x"), ("UNVERIFIABLE_DEPENDENCY", "DEPENDENT", "x + 1")],
    "dup_same_scope": [("DUPLICATE_DECLARATION", "PRIMARY", "x")],
    "init_int_true": [("TYPE_MISMATCH", "PRIMARY", "true")],
    "init_bool_3": [("TYPE_MISMATCH", "PRIMARY", "3")],
    "arith_bool": [("INVALID_OPERATOR_OPERANDS", "PRIMARY", "true + 3")],
    "and_int_bool": [("INVALID_OPERATOR_OPERANDS", "PRIMARY", "3 && true")],
    "not_int": [("INVALID_OPERATOR_OPERANDS", "PRIMARY", "!3")],
    "cond_int": [("INVALID_CONDITION_TYPE", "PRIMARY", "3")],
    "eq_mixed": [("INVALID_OPERATOR_OPERANDS", "PRIMARY", "true == 3")],
    "rel_bool": [("INVALID_OPERATOR_OPERANDS", "PRIMARY", "true < false")],
    "assign_mismatch": [("INVALID_ASSIGNMENT", "PRIMARY", "4")],
    "scope_leak": [("UNDECLARED_IDENTIFIER", "PRIMARY", "y")],
    "cascade_simple": [("UNDECLARED_IDENTIFIER", "PRIMARY", "missing"), ("UNVERIFIABLE_DEPENDENCY", "DEPENDENT", "missing + 3")],
    "transfer_a": [("INVALID_ASSIGNMENT", "PRIMARY", "ok")],
    "transfer_b": [("UNDECLARED_IDENTIFIER", "PRIMARY", "factor"), ("UNVERIFIABLE_DEPENDENCY", "DEPENDENT", "base * factor")],
}
for fid, expected in EXPECTED.items():
    _, got = rows(fid)
    # DEPENDENT rows are matched on category + dependency only where their span text is analyzer-shaped
    c.check(f"D-{fid}: diagnostics equal the hand-authored list", got == expected, str(got))

for fid in ("shadow_basic", "simple_decl", "sibling_blocks", "three_level", "typed_mix", "if_else_scopes", "nested_ab"):
    c.check(f"D-clean-{fid}: a valid program has ZERO diagnostics and status CLEAN",
            rows(fid)[0].diagnostics == () and rows(fid)[0].semantic_status == S.SEMANTIC_STATUS_CLEAN)

# ---- the capstone: three independent primaries, not one vague error ------
sp, got = rows("capstone_review")
prim = [(cat, txt) for cat, dep, txt in got if dep == "PRIMARY"]
c.check("D1: the capstone yields exactly three independent PRIMARY diagnostics",
        prim == [("INVALID_OPERATOR_OPERANDS", "ready && total"), ("DUPLICATE_DECLARATION", "total"), ("UNDECLARED_IDENTIFIER", "missing")], str(prim))
c.check("D2: the capstone's one dependent diagnostic is caused by the `missing` primary only",
        len(S_dep := [d for d in sp.diagnostics if d.dependency_status == "DEPENDENT"]) == 1
        and [sp.diagnostics[[d.diagnostic_id for d in sp.diagnostics].index(k)].category for k in S_dep[0].caused_by] == ["UNDECLARED_IDENTIFIER"])
op = next(d for d in sp.diagnostics if d.category == S.CAT_OPERATOR)
c.check("D3: the operator diagnostic states expected signature and actual operand types as facts",
        op.expected == "bool && bool -> bool" and op.actual == "operand types (bool, int)" and op.severity == "ERROR", f"{op.expected!r} / {op.actual!r}")
dup = next(d for d in sp.diagnostics if d.category == S.CAT_DUPLICATE)
c.check("D4: the duplicate diagnostic names the canonical symbol (SY3, the FIRST inner `total`) and the owning scope SC1",
        dup.related_symbol_id == "SY3" and dup.related_scope_id == "SC1" and "line 5" in dup.message, dup.message)
und = next(d for d in sp.diagnostics if d.category == S.CAT_UNDECLARED)
c.check("D5: the undeclared diagnostic relates to the scope where the lookup began (global SC0), not to a guessed symbol",
        und.related_symbol_id is None and und.related_scope_id == "SC0")
c.check("D6: the capstone's semantic status is WITH_ERRORS although the parser ACCEPTED it (two different facts)",
        sp.parser_status == "ACCEPTED" and sp.semantic_status == S.SEMANTIC_STATUS_WITH_ERRORS)

# ---- fact vs suggestion ---------------------------------------------------
tm = next(d for d in S.analyze_program("int x = true;").diagnostics)
c.check("D7: FACT is separate from SUGGESTION - the fact never says 'probably meant'; the suggestion is labelled optional",
        "probably" not in tm.fact.lower() and "meant" not in tm.fact.lower() and tm.suggestion.startswith("Optional suggestion:"))
c.check("D8: undeclared/use-before/duplicate suggestions never assert intent", all(
    "probably" not in (d.suggestion or "").lower() and "meant" not in (d.suggestion or "").lower()
    for d in S.analyze_program(F.source_of("capstone_review")).diagnostics))

# ---- cascade control ------------------------------------------------------
sp = S.analyze_program("print(missing + 3);")
types = sp.expression_types
c.check("D9: `missing + 3` - the undeclared identifier is the ONLY primary; the sum stays UNKNOWN (no fabricated operand type)",
        len([d for d in sp.diagnostics if d.dependency_status == "PRIMARY"]) == 1
        and all(t.type == "UNKNOWN" for t in types.values() if t.rule_id in ("IDENT_UNRESOLVED",) or t.operator == "+"))
c.check("D10: the dependent diagnostic points at its cause and never claims a concrete type",
        sp.diagnostics[1].caused_by == ("D1",) and sp.diagnostics[1].expected is None and sp.diagnostics[1].actual is None)
sp = S.analyze_program("if (missing) { }")
c.check("D11a: a condition that IS the unresolved name adds NO extra dependent diagnostic (suppressed)",
        [(d.category, d.dependency_status) for d in sp.diagnostics] == [("UNDECLARED_IDENTIFIER", "PRIMARY")])
sp = S.analyze_program("if (true && missing) { }")
c.check("D11b: a condition whose operand chain passes THROUGH the unresolved name gets one dependent diagnostic",
        [(d.category, d.dependency_status) for d in sp.diagnostics] == [("UNDECLARED_IDENTIFIER", "PRIMARY"), ("UNVERIFIABLE_DEPENDENCY", "DEPENDENT")])
sp = S.analyze_program("if (3 && true) { print(1); }")
c.check("D12: an invalid operator in a condition yields ONE primary and no dependent duplicate of it",
        [(d.category, d.dependency_status) for d in sp.diagnostics] == [("INVALID_OPERATOR_OPERANDS", "PRIMARY")])
sp = S.analyze_program(F.source_of("cascade_chain"))
c.check("D13: `int bigger = total + missing * 2;` - one primary for `missing`, one dependent for the initializer, and `bigger` STILL exists as int",
        [(d.category, d.dependency_status) for d in sp.diagnostics] == [("UNDECLARED_IDENTIFIER", "PRIMARY"), ("UNVERIFIABLE_DEPENDENCY", "DEPENDENT")]
        and [(s.name, s.declared_type) for s in sp.symbols] == [("total", "int"), ("bigger", "int")])

# ---- ordering / uniqueness / determinism ---------------------------------
sp = S.analyze_program(F.source_of("capstone_review"))
c.check("D14: diagnostic ids are D1..Dn with no gaps", [d.diagnostic_id for d in sp.diagnostics] == [f"D{i}" for i in range(1, len(sp.diagnostics) + 1)])
c.check("D15: no duplicate primary diagnostics (unique category+span)",
        len({(d.category, d.span) for d in sp.diagnostics if d.dependency_status == "PRIMARY"}) == len([d for d in sp.diagnostics if d.dependency_status == "PRIMARY"]))
c.check("D16: every dependent lists at least one cause that is a PRIMARY diagnostic in the same result",
        all(all(next(x for x in sp.diagnostics if x.diagnostic_id == k).dependency_status == "PRIMARY" for k in d.caused_by) and d.caused_by
            for d in sp.diagnostics if d.dependency_status == "DEPENDENT"))
S._analyze.cache_clear()
again = S.analyze_program(F.source_of("capstone_review"))
c.check("D17: diagnostics are deterministic across cache-cleared re-analysis",
        [(d.diagnostic_id, d.category, d.span, d.message) for d in sp.diagnostics] == [(d.diagnostic_id, d.category, d.span, d.message) for d in again.diagnostics])
c.check("D18: every diagnostic span points at real source text (non-empty, within the source)",
        all(0 <= d.span[0] < d.span[1] <= len(sp.source) for d in sp.diagnostics))
c.check("D19: every diagnostic's message is specific (names a source name or type, never a generic string)",
        all(any(w in d.message for w in ("`", "bool", "int")) for d in sp.diagnostics))
c.check("D20: the primary node of every diagnostic exists in the AST", all(d.primary_node_id in sp.node_index for d in sp.diagnostics))
c.check("D21: dependent/primary partition helpers agree with the model",
        len(Q.primary_diagnostics(sp)) + len(Q.dependent_diagnostics(sp)) == len(sp.diagnostics))

# ---- regression: assignment dependents follow the same policy as declarations/conditions (found by the independent oracle) ----
sp = S.analyze_program("bool x = true;\nx = 4 + true;")
c.check("D22: an assignment whose ROOT expression is itself the invalid operation gets ONE primary and NO redundant dependent",
        [(d.category, d.dependency_status) for d in sp.diagnostics] == [("INVALID_OPERATOR_OPERANDS", "PRIMARY")])
sp = S.analyze_program("int y = 1;\ny = missing + 1;")
c.check("D23: an assignment blocked THROUGH an unresolved operand gets a dependent pointing at the assigned expression",
        [(d.category, d.dependency_status, sp.source[slice(*d.span)]) for d in sp.diagnostics] == [("UNDECLARED_IDENTIFIER", "PRIMARY", "missing"), ("UNVERIFIABLE_DEPENDENCY", "DEPENDENT", "missing + 1")])
sp = S.analyze_program("z = 1;")
c.check("D24: an unresolved assignment TARGET blocks the whole statement (dependent points at the statement)",
        [(d.category, d.dependency_status, sp.source[slice(*d.span)]) for d in sp.diagnostics] == [("UNDECLARED_IDENTIFIER", "PRIMARY", "z"), ("UNVERIFIABLE_DEPENDENCY", "DEPENDENT", "z = 1;")])
c.finish()
