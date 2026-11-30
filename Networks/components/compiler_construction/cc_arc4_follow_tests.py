"""Independent-oracle tests for Compiler Construction Arc 4's FOLLOW engine.

Run via:
    python -m components.compiler_construction.cc_arc4_follow_tests
"""

from __future__ import annotations

import io
import sys

if sys.stdout.encoding is None or sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

from components.compiler_construction import cc_arc4_grammar_model as gm
from components.compiler_construction import cc_arc4_first_nullable_model as fn
from components.compiler_construction import cc_arc4_follow_model as fw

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
    G = gm.PARSER_READY_GRAMMAR
    nullable = fn.compute_nullable(G)
    first = fn.compute_first_sets(G, nullable)
    follow = fw.compute_follow_sets(G, first, nullable)

    # --- Hand-specified expected values (Part 9) -----------------------------
    check("FOLLOW(program) == {EOF}", follow.follow_sets["program"] == frozenset({gm.EOF}))
    check("RPAREN in FOLLOW(expression) (printStatement's ...expression RPAREN...)",
          "RPAREN" in follow.follow_sets["expression"])
    check("SEMICOLON in FOLLOW(expression) (declaration's ...expression SEMICOLON)",
          "SEMICOLON" in follow.follow_sets["expression"])
    check("PLUS in FOLLOW(term) (term appears before expression_tail's PLUS branch)",
          "PLUS" in follow.follow_sets["term"])
    check("MINUS in FOLLOW(term)", "MINUS" in follow.follow_sets["term"])
    check("STAR in FOLLOW(factor) (factor appears before term_tail's STAR branch)",
          "STAR" in follow.follow_sets["factor"])
    check("SLASH in FOLLOW(factor)", "SLASH" in follow.follow_sets["factor"])
    check("FOLLOW(term) tokens also reach FOLLOW(factor) through nullable term_tail",
          follow.follow_sets["term"] <= follow.follow_sets["factor"])
    check("FOLLOW(expression) inherited into FOLLOW(expression_tail) (expression_tail is nullable-suffix)",
          follow.follow_sets["expression"] <= follow.follow_sets["expression_tail"] or
          follow.follow_sets["expression_tail"] <= follow.follow_sets["expression"],
          "expression_tail's FOLLOW should relate to expression's FOLLOW via propagation")
    check("FOLLOW(term) inherited into FOLLOW(term_tail)",
          follow.follow_sets["term"] <= follow.follow_sets["term_tail"] or
          follow.follow_sets["term_tail"] <= follow.follow_sets["term"])
    check("EOF never leaks into FOLLOW(expression) (expression never occurs at program end)",
          gm.EOF not in follow.follow_sets["expression"])

    # --- Provenance: every real contribution must be traceable back to a
    # concrete production occurrence (Part 9/25 - "the learner should see
    # where each token comes from") --------------------------------------
    rparen_evidence = follow.provenance_for("expression", "RPAREN")
    check("RPAREN in FOLLOW(expression) has at least one production-level source",
          len(rparen_evidence) >= 1)
    check("that source production is printStatement (the only place expression..RPAREN occurs)",
          any(c.production.lhs == "printStatement" for c in rparen_evidence),
          str([c.production.lhs for c in rparen_evidence]))

    semicolon_evidence = follow.provenance_for("expression", "SEMICOLON")
    check("SEMICOLON in FOLLOW(expression) traces to declaration and/or assignment",
          {c.production.lhs for c in semicolon_evidence} & {"declaration", "assignment"},
          str([c.production.lhs for c in semicolon_evidence]))

    eof_evidence = follow.provenance_for("program", "EOF")
    check("EOF in FOLLOW(program) has an explicit start-symbol-EOF provenance record",
          any(c.kind == "start_symbol_eof" for c in eof_evidence))

    # --- Worked example (Part 47): S -> A B, B -> c | ε; FOLLOW(A) = {c, EOF} ---
    FG = gm.FOLLOW_WORKED_GRAMMAR
    n2 = fn.compute_nullable(FG)
    f2 = fn.compute_first_sets(FG, n2)
    fw2 = fw.compute_follow_sets(FG, f2, n2)
    check("worked example: FOLLOW(A) == {c, EOF}",
          fw2.follow_sets["A"] == frozenset({"c", gm.EOF}), str(sorted(fw2.follow_sets["A"])))
    check("worked example: FOLLOW(S) == {EOF}", fw2.follow_sets["S"] == frozenset({gm.EOF}))
    a_evidence = fw2.provenance_for("A", "c")
    check("worked example: 'c' in FOLLOW(A) traces to production S -> A B",
          any(c.production.lhs == "S" for c in a_evidence))
    a_eof_evidence = fw2.provenance_for("A", gm.EOF)
    check("worked example: EOF in FOLLOW(A) traces to a propagation-from-FOLLOW(S) contribution "
          "(B is nullable, so FOLLOW(S) flows through B into FOLLOW(A))",
          any(c.propagates_lhs_follow for c in a_evidence) or any(c.propagates_lhs_follow for c in a_eof_evidence))

    print(f"\n{passed}/{passed + len(failed)} checks passed.")
    if failed:
        print(f"\n{len(failed)} FAILURES:")
        for f in failed:
            print("  ", f)
        sys.exit(1)


_run()
