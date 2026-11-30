"""Independent-oracle tests for cc_arc3_expression_model.py and the
expression-level parts of cc_arc3_ast_model.py (Part 51).

Run via:
    python -m components.compiler_construction.cc_arc3_expression_tests
"""

from __future__ import annotations

import io
import sys

if sys.stdout.encoding is None or sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

from components.compiler_construction import cc_arc3_expression_model as em
from components.compiler_construction import cc_arc3_syntax_model as sm
from components.compiler_construction import cc_arc3_ast_model as am

passed = 0
failed: list[str] = []


def check(name: str, cond: bool, detail: str = "") -> None:
    global passed
    if cond:
        passed += 1
    else:
        failed.append(name)
        print(f"FAIL: {name}" + (f" ({detail})" if detail else ""))


def _run() -> None:
    # --- ambiguity witness: x + y * z --------------------------------------------
    w = em.build_xyz_ambiguous_witness()
    r = em.verify_ambiguous_witness(w)
    check("Tree A ((x+y)*z) is a genuinely valid parse tree", r["tree_a_valid"], r["tree_a_error"])
    check("Tree B (x+(y*z)) is a genuinely valid parse tree", r["tree_b_valid"], r["tree_b_error"])
    check("both trees yield the exact same token sequence", r["same_yield"])
    check("the two trees have different structures", r["different_structure"])
    check("this qualifies as a real ambiguity witness", r["is_ambiguous_witness"])

    # --- associativity witness: x - y - z ----------------------------------------
    w2 = em.build_xyz_subtract_witness()
    r2 = em.verify_ambiguous_witness(w2)
    check("(x-y)-z and x-(y-z) are both valid under the ambiguous grammar", r2["tree_a_valid"] and r2["tree_b_valid"])
    check("they share the same yield but differ structurally", r2["same_yield"] and r2["different_structure"])

    # --- REAL ForgeLang grammar: x + y * z resolves to EXACTLY ONE structure -----
    real_tree = em.real_forgelang_precedence_tree(("IDENTIFIER", "PLUS", "IDENTIFIER", "STAR", "IDENTIFIER"))
    real_ast = sm.parse_expression("x + y * z").ast
    check("real ForgeLang grammar produces Add(x, Multiply(y,z)) - precedence enforced structurally",
          am.ast_shape(real_ast) == ("BinaryExpression", "+", ("Identifier", "x"),
                                      ("BinaryExpression", "*", ("Identifier", "y"), ("Identifier", "z"))),
          str(am.ast_shape(real_ast)))

    # --- (x + y) * z: parentheses override grouping -------------------------------
    paren_ast = sm.parse_expression("(x + y) * z").ast
    check("(x + y) * z produces Multiply(Add(x,y), z)",
          am.ast_shape(paren_ast) == ("BinaryExpression", "*",
                                      ("BinaryExpression", "+", ("Identifier", "x"), ("Identifier", "y")),
                                      ("Identifier", "z")),
          str(am.ast_shape(paren_ast)))

    # --- associativity: x - y - z is LEFT-associative in the real grammar --------
    sub_ast = sm.parse_expression("x - y - z").ast
    check("x - y - z produces Subtract(Subtract(x,y), z) - left associative",
          am.ast_shape(sub_ast) == ("BinaryExpression", "-",
                                    ("BinaryExpression", "-", ("Identifier", "x"), ("Identifier", "y")),
                                    ("Identifier", "z")),
          str(am.ast_shape(sub_ast)))
    check("x - y - z is NOT right-associative (would be a distinct, wrong shape)",
          am.ast_shape(sub_ast) != ("BinaryExpression", "-", ("Identifier", "x"),
                                    ("BinaryExpression", "-", ("Identifier", "y"), ("Identifier", "z"))))

    # --- a / b * c: same-precedence chain, left associative -----------------------
    div_ast = sm.parse_expression("a / b * c").ast
    check("a / b * c produces Multiply(Divide(a,b), c)",
          am.ast_shape(div_ast) == ("BinaryExpression", "*",
                                    ("BinaryExpression", "/", ("Identifier", "a"), ("Identifier", "b")),
                                    ("Identifier", "c")),
          str(am.ast_shape(div_ast)))

    print(f"\n{passed}/{passed + len(failed)} checks passed.")
    if failed:
        print(f"\n{len(failed)} FAILURES:")
        for f in failed:
            print("  ", f)
        sys.exit(1)


_run()
