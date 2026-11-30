"""Arc 7 type tests: the full operator table checked against an
independently authored oracle, contextual constraints, nested expressions,
and UNKNOWN propagation. The oracle below is written straight from the
Arc 7 specification (Part 10), NOT derived from the rules module.

Run via:
    python -m components.compiler_construction.cc_arc7_type_tests
"""

from __future__ import annotations

import itertools

from components.compiler_construction import cc_arc7_semantic_model as S
from components.compiler_construction import cc_arc7_semantic_queries as Q
from components.compiler_construction import cc_arc7_semantic_rules as R
from components.compiler_construction.cc_arc7_test_kit import Checker

c = Checker("types")

LIT = {"int": "3", "bool": "true"}

# operator -> {(left, right): result}  (anything absent is INVALID)
ORACLE = {
    "+": {("int", "int"): "int"}, "-": {("int", "int"): "int"}, "*": {("int", "int"): "int"}, "/": {("int", "int"): "int"},
    "<": {("int", "int"): "bool"}, "<=": {("int", "int"): "bool"}, ">": {("int", "int"): "bool"}, ">=": {("int", "int"): "bool"},
    "==": {("int", "int"): "bool", ("bool", "bool"): "bool"}, "!=": {("int", "int"): "bool", ("bool", "bool"): "bool"},
    "&&": {("bool", "bool"): "bool"}, "||": {("bool", "bool"): "bool"},
}


def root_type(src):
    sp = S.analyze_program(src)
    root = Q.expression_roots(sp)[0]
    return sp, sp.expression_types[root.node_id]


# ---- every binary operator over every literal-type pair ------------------
mismatch = []
for op, table in ORACLE.items():
    for lt, rt in itertools.product(("int", "bool"), repeat=2):
        sp, tr = root_type(f"print({LIT[lt]} {op} {LIT[rt]});")
        expected = table.get((lt, rt))
        if expected is None:
            ok = tr.status == "INVALID" and tr.type == "UNKNOWN" and tr.rule_id is None and any(d.category == S.CAT_OPERATOR for d in sp.diagnostics)
        else:
            ok = tr.status == "VALID" and tr.type == expected and tr.rule_id is not None and not sp.diagnostics
        if not ok:
            mismatch.append((lt, op, rt, tr.status, tr.type))
c.check("T1: all 12 binary operators x 4 literal-type pairs (48 cases) agree with the independent oracle", not mismatch, str(mismatch))

for t in ("int", "bool"):
    sp, tr = root_type(f"print(!{LIT[t]});")
    ok = (tr.status == "VALID" and tr.type == "bool") if t == "bool" else (tr.status == "INVALID" and tr.type == "UNKNOWN")
    c.check(f"T2: unary ! over {t} is {'valid -> bool' if t == 'bool' else 'invalid'}", ok)

# spot checks named in the spec
c.check("T3: int + bool and bool + int and bool * int are all invalid",
        all(root_type(s)[1].status == "INVALID" for s in ("print(3 + true);", "print(true + 3);", "print(true * 4);")))
c.check("T4: bool < bool is invalid (no ordering of Booleans)", root_type("print(true < false);")[1].status == "INVALID")
c.check("T5: int == bool is invalid; int == int and bool == bool are valid",
        root_type("print(3 == true);")[1].status == "INVALID" and root_type("print(3 == 4);")[1].type == "bool" and root_type("print(true == false);")[1].type == "bool")
c.check("T6: int && bool is invalid", root_type("print(3 && true);")[1].status == "INVALID")

# ---- literals ------------------------------------------------------------
sp = S.analyze_program("print(17);\nprint(false);")
kinds = [(sp.expression_types[r.node_id].type, sp.expression_types[r.node_id].rule_id) for r in Q.expression_roots(sp)]
c.check("T7: integer literals are int, Boolean literals are bool (literal rules)", kinds == [("int", "LIT_INT"), ("bool", "LIT_BOOL")])

# ---- nested expressions --------------------------------------------------
sp, tr = root_type("print((1 + 2) < 4 && true);")
c.check("T8: ((1+2) < 4) && true is bool and valid, and every node has a result",
        tr.type == "bool" and not sp.diagnostics and len(sp.expression_types) == 7, str(len(sp.expression_types)))
sp, tr = root_type("print((1 < 2) + 3);")
c.check("T9: (1 < 2) + 3 is invalid because the LEFT operand is bool - and only ONE operator diagnostic exists",
        tr.status == "INVALID" and tr.operand_types == ("bool", "int") and len([d for d in sp.diagnostics if d.category == S.CAT_OPERATOR]) == 1)
sp, tr = root_type("print(!(3 < 4) || 5 == 6);")
c.check("T10: !(3<4) || 5==6 is bool", tr.type == "bool" and not sp.diagnostics)

# ---- contexts ------------------------------------------------------------
c.check("T11: `int x = 3;` and `bool b = true;` are valid", not S.analyze_program("int x = 3;\nbool b = true;").diagnostics)
c.check("T12: `int x = true;` -> TYPE_MISMATCH(expected int, actual bool)",
        [(d.category, d.expected, d.actual) for d in S.analyze_program("int x = true;").diagnostics] == [("TYPE_MISMATCH", "int", "bool")])
c.check("T13: `bool b = 3;` -> TYPE_MISMATCH(expected bool, actual int)",
        [(d.category, d.expected, d.actual) for d in S.analyze_program("bool b = 3;").diagnostics] == [("TYPE_MISMATCH", "bool", "int")])
c.check("T14: `if (3)` -> INVALID_CONDITION_TYPE; `if (x < 3)` and `if (ready)` are valid",
        [d.category for d in S.analyze_program("if (3) { }").diagnostics] == ["INVALID_CONDITION_TYPE"]
        and not S.analyze_program("int x = 1;\nif (x < 3) { }").diagnostics
        and not S.analyze_program("bool ready = true;\nif (ready) { }").diagnostics)
c.check("T15: print accepts both int and bool expressions", not S.analyze_program("print(1 + 2);\nprint(1 < 2);").diagnostics)
c.check("T16: assignment needs the exact declared type: `x = 4` invalid for bool x, `x = 4` valid for int x",
        [d.category for d in S.analyze_program("bool x = true;\nx = 4;").diagnostics] == ["INVALID_ASSIGNMENT"]
        and not S.analyze_program("int x = 1;\nx = 4;").diagnostics)
c.check("T17: no implicit conversion either way (int <- bool and bool <- int both rejected)",
        S.analyze_program("int x = 1;\nx = true;").semantic_status == S.SEMANTIC_STATUS_WITH_ERRORS
        and S.analyze_program("bool b = true;\nb = 1;").semantic_status == S.SEMANTIC_STATUS_WITH_ERRORS)

# ---- UNKNOWN is internal and never fabricated -----------------------------
sp, tr = root_type("print(missing + 3);")
c.check("T18: an unresolved operand makes the expression UNKNOWN (indeterminate), not a made-up type",
        tr.type == "UNKNOWN" and tr.status == "INDETERMINATE" and tr.operand_types == ("UNKNOWN", "int"))
ident = next(t for t in sp.expression_types.values() if t.rule_id == "IDENT_UNRESOLVED")
c.check("T19: the unresolved identifier itself has no concrete type", ident.type == "UNKNOWN")
c.check("T20: UNKNOWN is not a surface type and displays as `unresolved`",
        "UNKNOWN" not in R.SURFACE_TYPES and R.display_type("UNKNOWN") == "unresolved" and R.display_type("int") == "int")
c.check("T21: `missing && 3` is invalid REGARDLESS of `missing` (the int operand can never be bool)",
        root_type("print(missing && 3);")[1].status == "INVALID")
c.check("T22: `missing == 3` is merely indeterminate (some type for missing would make it valid)",
        root_type("print(missing == 3);")[1].status == "INDETERMINATE")
c.check("T23: `missing + true` is invalid regardless of missing (a bool can never be an arithmetic operand)",
        root_type("print(missing + true);")[1].status == "INVALID")
sp, tr = root_type("print((true + 3) * 2);")
c.check("T24: an invalid inner operation yields UNKNOWN upward (no fabricated int) and no second operator diagnostic",
        tr.type == "UNKNOWN" and len([d for d in sp.diagnostics if d.category == S.CAT_OPERATOR]) == 1)

# ---- the single rule table ------------------------------------------------
ids = [r.rule_id for r in R.ALL_RULES]
c.check("T25: rule ids are unique", len(ids) == len(set(ids)))
c.check("T26: the table has 14 binary + 1 unary operator rules", len(R.BINARY_RULES) == 14 and len(R.UNARY_RULES) == 1)
c.check("T27: every operator rule signature is inspectable text", all("->" in r.signature for r in (*R.BINARY_RULES, *R.UNARY_RULES)))
c.check("T28: every selected rule id in a valid analysis exists in the rule table",
        all(R.rule_by_id(t.rule_id) is not None for t in S.analyze_program("int a = 1;\nprint(a + 2 < 5 && !false);").expression_types.values() if t.rule_id and t.rule_id != "IDENT_FROM_SYMBOL"))
c.finish()
