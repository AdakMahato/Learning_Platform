"""Independent-oracle tests for cc_arc3_ast_model.py (Part 52). Every
expected shape is hand-specified directly in this file - the AST
transform is never tested against itself.

Run via:
    python -m components.compiler_construction.cc_arc3_ast_tests
"""

from __future__ import annotations

import io
import sys

if sys.stdout.encoding is None or sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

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
    # --- x + 2 * 3 (Part 52's own worked example) ---------------------------------
    r = sm.parse_expression("x + 2 * 3")
    check("parse succeeds", r.ok, r.error)
    expected = ("BinaryExpression", "+", ("Identifier", "x"),
                ("BinaryExpression", "*", ("IntegerLiteral", 2), ("IntegerLiteral", 3)))
    check("x + 2 * 3 -> Add(Identifier(x), Multiply(2,3)) exactly", am.ast_shape(r.ast) == expected, str(am.ast_shape(r.ast)))
    check("node types are correct", type(r.ast).__name__ == "BinaryExpression")
    check("child order is left-then-right", r.ast.left.name == "x" and r.ast.right.operator == "*")

    # --- print(x + 2); (Part 67 fixture) -------------------------------------------
    r2 = sm.parse_program("print(x + 2);")
    prog = r2.ast
    check("Program has exactly one statement", len(prog.statements) == 1)
    print_node = prog.statements[0]
    check("statement is a Print node", print_node.kind == "Print")
    check("print(x + 2) -> Print(Add(Identifier(x), IntegerLiteral(2)))",
          am.ast_shape(print_node) == ("Print", ("BinaryExpression", "+", ("Identifier", "x"), ("IntegerLiteral", 2))))

    # --- int result = (3 + 4) * 2; (Part 67 fixture) -------------------------------
    r3 = sm.parse_program("int result = (3 + 4) * 2;")
    decl = r3.ast.statements[0]
    check("statement is a Declaration node", decl.kind == "Declaration")
    check("declaration name is 'result'", decl.name == "result")
    expected_decl = ("Declaration", "result",
                      ("BinaryExpression", "*",
                       ("BinaryExpression", "+", ("IntegerLiteral", 3), ("IntegerLiteral", 4)),
                       ("IntegerLiteral", 2)))
    check("full declaration shape matches Part 67's hand-specified fixture", am.ast_shape(decl) == expected_decl, str(am.ast_shape(decl)))

    # --- x - y - z (Part 67 fixture) -----------------------------------------------
    r4 = sm.parse_expression("x - y - z")
    expected_sub = ("BinaryExpression", "-", ("BinaryExpression", "-", ("Identifier", "x"), ("Identifier", "y")), ("Identifier", "z"))
    check("x - y - z matches Part 67's Subtract(Subtract(x,y),z) fixture exactly", am.ast_shape(r4.ast) == expected_sub)

    # --- assignment ------------------------------------------------------------------
    r5 = sm.parse_program("x = 5;")
    assign = r5.ast.statements[0]
    check("assignment node kind is correct", assign.kind == "Assignment")
    check("assignment target is 'x'", assign.target == "x")
    check("assignment value is IntegerLiteral(5)", am.ast_shape(assign.value) == ("IntegerLiteral", 5))

    # --- multiple statements preserve child order -----------------------------------
    r6 = sm.parse_program("int x = 4; int y = 7; print(x + y);")
    stmts = r6.ast.statements
    check("exactly 3 statements, in source order", [s.kind for s in stmts] == ["Declaration", "Declaration", "Print"])
    check("first declaration is x", stmts[0].name == "x")
    check("second declaration is y", stmts[1].name == "y")

    # --- nested parentheses ------------------------------------------------------------
    r7 = sm.parse_program("print((x + 2) * (y - 3));")
    p = r7.ast.statements[0].value
    check("nested-parens AST has the correct shape",
          am.ast_shape(p) == ("BinaryExpression", "*",
                              ("BinaryExpression", "+", ("Identifier", "x"), ("IntegerLiteral", 2)),
                              ("BinaryExpression", "-", ("Identifier", "y"), ("IntegerLiteral", 3))))

    # --- source spans propagate correctly ---------------------------------------------
    r8 = sm.parse_program("print(x + 2);")
    add_node = r8.ast.statements[0].value
    check("BinaryExpression span covers 'x + 2' (indices 6-11)", add_node.span == (6, 11), str(add_node.span))
    check("Identifier span covers just 'x' (indices 6-7)", add_node.left.span == (6, 7))

    # --- CST -> AST mapping is a real structural walk, not per-example special-casing:
    #     two different source strings sharing the same shape produce the same AST shape.
    ra = sm.parse_expression("a + b")
    rb = sm.parse_expression("p + q")
    check("structurally identical expressions with different names produce structurally identical AST shapes (ignoring names)",
          (ra.ast.operator, ra.ast.left.kind, ra.ast.right.kind) == (rb.ast.operator, rb.ast.left.kind, rb.ast.right.kind))

    print(f"\n{passed}/{passed + len(failed)} checks passed.")
    if failed:
        print(f"\n{len(failed)} FAILURES:")
        for f in failed:
            print("  ", f)
        sys.exit(1)


_run()
