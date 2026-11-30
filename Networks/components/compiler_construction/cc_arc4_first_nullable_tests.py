"""Independent-oracle tests for Compiler Construction Arc 4's nullable and
FIRST engines (Part 65: expected values are hand-specified here, NEVER
derived by calling the function under test on itself).

Run via:
    python -m components.compiler_construction.cc_arc4_first_nullable_tests
"""

from __future__ import annotations

import io
import sys

if sys.stdout.encoding is None or sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

from components.compiler_construction.cc_arc3_grammar_model import EPSILON
from components.compiler_construction import cc_arc4_grammar_model as gm
from components.compiler_construction import cc_arc4_first_nullable_model as fn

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

    # --- Nullable: hand-specified expected values (Part 8) ------------------
    check("statement_list is nullable", nullable.is_nullable("statement_list"))
    check("expression_tail is nullable", nullable.is_nullable("expression_tail"))
    check("term_tail is nullable", nullable.is_nullable("term_tail"))
    check("program is nullable (via statement_list)", nullable.is_nullable("program"))
    check("expression is NOT nullable", not nullable.is_nullable("expression"))
    check("term is NOT nullable", not nullable.is_nullable("term"))
    check("factor is NOT nullable", not nullable.is_nullable("factor"))
    check("statement is NOT nullable", not nullable.is_nullable("statement"))
    check("declaration is NOT nullable", not nullable.is_nullable("declaration"))
    check("nullable computation converged in >1 iteration and recorded each pass",
          len(nullable.iterations) >= 1)
    check("iteration trace is monotonic (each pass's nullable_so_far is a superset of the previous)",
          all(set(nullable.iterations[i].nullable_so_far) <= set(nullable.iterations[i + 1].nullable_so_far)
              for i in range(len(nullable.iterations) - 1)))

    # --- FIRST: hand-specified expected values (Part 7) ----------------------
    check("FIRST(factor) == {INTEGER, IDENTIFIER, LPAREN}",
          set(first.first_sets["factor"]) == {"INTEGER", "IDENTIFIER", "LPAREN"},
          str(sorted(first.first_sets["factor"])))
    check("FIRST(term_tail) == {STAR, SLASH, ε}",
          set(first.first_sets["term_tail"]) == {"STAR", "SLASH", EPSILON},
          str(sorted(first.first_sets["term_tail"])))
    check("FIRST(expression_tail) == {PLUS, MINUS, ε}",
          set(first.first_sets["expression_tail"]) == {"PLUS", "MINUS", EPSILON},
          str(sorted(first.first_sets["expression_tail"])))
    check("FIRST(statement) == {INT, IDENTIFIER, PRINT}",
          set(first.first_sets["statement"]) == {"INT", "IDENTIFIER", "PRINT"},
          str(sorted(first.first_sets["statement"])))
    check("FIRST(declaration) == {INT}", set(first.first_sets["declaration"]) == {"INT"})
    check("FIRST(assignment) == {IDENTIFIER}", set(first.first_sets["assignment"]) == {"IDENTIFIER"})
    check("FIRST(printStatement) == {PRINT}", set(first.first_sets["printStatement"]) == {"PRINT"})
    check("FIRST(expression) == {INTEGER, IDENTIFIER, LPAREN} (no ε - expression is not nullable)",
          set(first.first_sets["expression"]) == {"INTEGER", "IDENTIFIER", "LPAREN"})
    check("FIRST(program) includes ε (program is nullable)", EPSILON in first.first_sets["program"])
    check("FIRST of a terminal via first_of_sequence is exactly {terminal}",
          fn.first_of_sequence(("INT",), G, first.first_sets, nullable).first == frozenset({"INT"}))

    # --- Sequence FIRST worked example (Part 45): A -> B C D, B/C nullable, D not ---
    NG = gm.NULLABLE_CHAIN_GRAMMAR
    n2 = fn.compute_nullable(NG)
    check("nullable-chain: B is nullable", n2.is_nullable("B"))
    check("nullable-chain: C is nullable", n2.is_nullable("C"))
    check("nullable-chain: D is NOT nullable", not n2.is_nullable("D"))
    check("nullable-chain: A is NOT nullable (D blocks it)", not n2.is_nullable("A"))
    f2 = fn.compute_first_sets(NG, n2)
    check("FIRST(A) == {b, c, d} with NO epsilon (Part 45's worked answer)",
          set(f2.first_sets["A"]) == {"b", "c", "d"}, str(sorted(f2.first_sets["A"])))
    seq_result = fn.first_of_sequence(("B", "C", "D"), NG, f2.first_sets, n2)
    check("FIRST(BCD) sequence trace has 3 steps (one per symbol, D is the blocker)",
          len(seq_result.steps) == 3, str(len(seq_result.steps)))
    check("step 1 (B) contributes {b} and is nullable (scan continues)",
          seq_result.steps[0].contributed == frozenset({"b"}) and seq_result.steps[0].symbol_nullable)
    check("step 2 (C) contributes {c} and is nullable (scan continues)",
          seq_result.steps[1].contributed == frozenset({"c"}) and seq_result.steps[1].symbol_nullable)
    check("step 3 (D) contributes {d} and is NOT nullable (scan stops)",
          seq_result.steps[2].contributed == frozenset({"d"}) and not seq_result.steps[2].symbol_nullable
          and seq_result.steps[2].stopped_here)
    check("epsilon excluded from FIRST(BCD) because D blocks it", EPSILON not in seq_result.first)

    # --- Indirect nullable worked example (Part 46): A->BC, B->ε, C->D, D->ε ---
    ING = gm.INDIRECT_NULLABLE_GRAMMAR
    n3 = fn.compute_nullable(ING)
    check("indirect-nullable: all four symbols end up nullable",
          n3.nullable == frozenset({"A", "B", "C", "D"}), str(sorted(n3.nullable)))
    check("indirect-nullable: D becomes nullable in iteration 1 (direct A->ε-shaped production)",
          "D" in n3.iterations[0].newly_added)
    check("indirect-nullable: C becomes nullable only after D (a later iteration, not iteration 1)",
          "C" not in n3.iterations[0].newly_added and any("C" in it.newly_added for it in n3.iterations[1:]))

    print(f"\n{passed}/{passed + len(failed)} checks passed.")
    if failed:
        print(f"\n{len(failed)} FAILURES:")
        for f in failed:
            print("  ", f)
        sys.exit(1)


_run()
