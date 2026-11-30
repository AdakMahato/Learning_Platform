"""Independent-oracle tests for Compiler Construction Arc 4's prediction
sets, conflict detection, left-factoring, and left-recursion elimination.

Run via:
    python -m components.compiler_construction.cc_arc4_conflict_transformation_tests
"""

from __future__ import annotations

import io
import sys

if sys.stdout.encoding is None or sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

from components.compiler_construction.cc_arc3_grammar_model import EPSILON, Production
from components.compiler_construction import cc_arc4_grammar_model as gm
from components.compiler_construction import cc_arc4_first_nullable_model as fn
from components.compiler_construction import cc_arc4_follow_model as fw
from components.compiler_construction import cc_arc4_prediction_model as pm
from components.compiler_construction import cc_arc4_transform_model as tm

passed = 0
failed: list[str] = []


def check(name: str, cond: bool, detail: str = "") -> None:
    global passed
    if cond:
        passed += 1
    else:
        failed.append(name)
        print(f"FAIL: {name}" + (f" ({detail})" if detail else ""))


def _pipeline(grammar):
    n = fn.compute_nullable(grammar)
    f = fn.compute_first_sets(grammar, n)
    w = fw.compute_follow_sets(grammar, f, n)
    p = pm.compute_prediction_sets(grammar, f, n, w)
    return n, f, w, p


def _run() -> None:
    # --- Prediction worked example (Part 48): A->BC, B->b|ε, C->c -----------
    PG = gm.PREDICTION_WORKED_GRAMMAR
    _, _, _, pred = _pipeline(PG)
    a_bc = Production("A", ("B", "C"))
    check("PREDICT(A->BC) == {b, c}", pred[a_bc].prediction_set == frozenset({"b", "c"}),
          str(sorted(pred[a_bc].prediction_set)))
    check("epsilon not in FIRST(BC) since C is not nullable", not pred[a_bc].epsilon_in_first)

    # --- Epsilon/FOLLOW prediction (Part 51): ForgeLang's expression_tail ----
    G = gm.PARSER_READY_GRAMMAR
    n, f, w, pred2 = _pipeline(G)
    et_eps = Production("expression_tail", ())
    check("PREDICT(expression_tail -> ε) == FOLLOW(expression_tail)",
          pred2[et_eps].prediction_set == w.follow_sets["expression_tail"])
    check("epsilon_in_first is True for the ε production", pred2[et_eps].epsilon_in_first)
    et_plus = Production("expression_tail", ("PLUS", "term", "expression_tail"))
    et_minus = Production("expression_tail", ("MINUS", "term", "expression_tail"))
    check("PREDICT(expression_tail -> PLUS ...) == {PLUS}", pred2[et_plus].prediction_set == frozenset({"PLUS"}))
    check("PREDICT(expression_tail -> MINUS ...) == {MINUS}", pred2[et_minus].prediction_set == frozenset({"MINUS"}))
    check("the three expression_tail alternatives have pairwise-disjoint prediction sets (no conflict)",
          not (pred2[et_plus].prediction_set & pred2[et_minus].prediction_set)
          and not (pred2[et_plus].prediction_set & pred2[et_eps].prediction_set)
          and not (pred2[et_minus].prediction_set & pred2[et_eps].prediction_set))

    # --- Predictive table cells (Parts 52/72) --------------------------------
    table = pm.build_predictive_table(G, pred2)
    factor_int = table.cell("factor", "INTEGER")
    check("M[factor, INTEGER] is UNIQUE and predicts factor -> INTEGER",
          factor_int.status == pm.CELL_UNIQUE and factor_int.productions[0].rhs == ("INTEGER",))
    factor_id = table.cell("factor", "IDENTIFIER")
    check("M[factor, IDENTIFIER] is UNIQUE and predicts factor -> IDENTIFIER",
          factor_id.status == pm.CELL_UNIQUE and factor_id.productions[0].rhs == ("IDENTIFIER",))
    factor_lparen = table.cell("factor", "LPAREN")
    check("M[factor, LPAREN] is UNIQUE and predicts factor -> LPAREN expression RPAREN",
          factor_lparen.status == pm.CELL_UNIQUE and factor_lparen.productions[0].rhs[0] == "LPAREN")
    et_rparen = table.cell("expression_tail", "RPAREN")
    check("M[expression_tail, RPAREN] is UNIQUE and predicts the ε production",
          et_rparen.status == pm.CELL_UNIQUE and et_rparen.productions[0].rhs == ())
    et_semi = table.cell("expression_tail", "SEMICOLON")
    check("M[expression_tail, SEMICOLON] is UNIQUE and predicts the ε production",
          et_semi.status == pm.CELL_UNIQUE and et_semi.productions[0].rhs == ())
    et_plus_cell = table.cell("expression_tail", "PLUS")
    check("M[expression_tail, PLUS] is UNIQUE and predicts the PLUS production",
          et_plus_cell.status == pm.CELL_UNIQUE and et_plus_cell.productions[0].rhs[0] == "PLUS")
    unused_cell = table.cell("factor", "SEMICOLON")
    check("M[factor, SEMICOLON] is EMPTY (no production for factor predicts SEMICOLON)",
          unused_cell.status == pm.CELL_EMPTY and unused_cell.productions == ())

    report = pm.ll1_readiness_report("ForgeLang", table)
    check("ForgeLang's parser-ready grammar has zero table conflicts", len(report.conflict_cells) == 0)
    check("ll1_readiness_report marks ForgeLang LL(1)-compatible for this table", report.is_ll1_for_this_grammar)

    # --- One-token prediction / PredictionOutcome (Part 20) ------------------
    outcome = pm.predict_production(table, G, pred2, "factor", "INTEGER")
    check("predict_production('factor','INTEGER') is UNIQUE with the INTEGER production",
          outcome.status == pm.CELL_UNIQUE and outcome.predicted.rhs == ("INTEGER",))
    outcome_empty = pm.predict_production(table, G, pred2, "factor", "SEMICOLON")
    check("predict_production('factor','SEMICOLON') is EMPTY with no predicted production",
          outcome_empty.status == pm.CELL_EMPTY and outcome_empty.predicted is None)

    # --- Conflict grammar (Part 49): A -> ID X | ID Y ------------------------
    CG = gm.ID_CONFLICT_GRAMMAR
    _, _, _, pred3 = _pipeline(CG)
    table3 = pm.build_predictive_table(CG, pred3)
    conflict_cell = table3.cell("A", "ID")
    check("A -> ID X | ID Y produces a genuine CONFLICT cell at M[A, ID]",
          conflict_cell.status == pm.CELL_CONFLICT and len(conflict_cell.productions) == 2)
    p1, p2 = conflict_cell.productions
    check("both conflicting productions' prediction sets actually intersect at ID",
          "ID" in pred3[p1].prediction_set and "ID" in pred3[p2].prediction_set)

    # --- Left factoring resolves the conflict --------------------------------
    factoring = tm.left_factor(CG, "A")
    check("left_factor detects the shared prefix (ID,)", factoring is not None and factoring.shared_prefix == ("ID",))
    CG2 = tm.apply_left_factoring(CG, factoring)
    check("A' (A_prime) exists in the factored grammar", "A_prime" in CG2.nonterminals)
    _, _, _, pred4 = _pipeline(CG2)
    table4 = pm.build_predictive_table(CG2, pred4)
    check("after factoring, M[A, ID] is UNIQUE (predicts A -> ID A')",
          table4.cell("A", "ID").status == pm.CELL_UNIQUE)
    check("after factoring, M[A_prime, X] and M[A_prime, Y] are each UNIQUE and distinct",
          table4.cell("A_prime", "X").status == pm.CELL_UNIQUE
          and table4.cell("A_prime", "Y").status == pm.CELL_UNIQUE
          and table4.cell("A_prime", "X").productions != table4.cell("A_prime", "Y").productions)

    # --- Left recursion (Part 50): E -> E PLUS T | T -------------------------
    LG = gm.LEFT_RECURSIVE_EXPR_GRAMMAR
    check("has_direct_left_recursion detects E", tm.has_direct_left_recursion(LG, "E"))
    check("has_direct_left_recursion is False for T (no recursion there)",
          not tm.has_direct_left_recursion(LG, "T"))
    elim = tm.eliminate_direct_left_recursion(LG, "E")
    check("elimination identifies exactly 1 recursive and 1 base production",
          len(elim.recursive_productions) == 1 and len(elim.base_productions) == 1)
    LG2 = tm.apply_direct_left_recursion_elimination(LG, elim)
    check("post-elimination grammar has NO direct left recursion on E", not tm.has_direct_left_recursion(LG2, "E"))
    check("post-elimination grammar has NO direct left recursion on E_prime",
          not tm.has_direct_left_recursion(LG2, "E_prime"))
    n5, f5, w5, pred5 = _pipeline(LG2)
    check("FIRST(E) after elimination == FIRST(T) == {IDENTIFIER}", set(f5.first_sets["E"]) == {"IDENTIFIER"})
    check("FIRST(E_prime) after elimination == {PLUS, ε}", set(f5.first_sets["E_prime"]) == {"PLUS", EPSILON})
    table5 = pm.build_predictive_table(LG2, pred5)
    check("post-elimination grammar's table has zero conflicts", len(table5.conflicts()) == 0)

    # --- Indirect left recursion detection (4.5.10): A -> B a, B -> A b ------
    IRG = gm.INDIRECT_LEFT_RECURSIVE_GRAMMAR
    cycles = tm.detect_indirect_left_recursion(IRG)
    check("detect_indirect_left_recursion finds at least one A<->B cycle", len(cycles) >= 1)
    check("the detected cycle actually returns to its own start symbol",
          all(c.cycle[0] == c.cycle[-1] for c in cycles))
    check("eliminate_direct_left_recursion finds NOTHING on A (the recursion is indirect, not direct)",
          tm.eliminate_direct_left_recursion(IRG, "A") is None)

    # --- Transfer grammar (CC-4.8.9): shared prefix SET IDENTIFIER -----------
    TG = gm.TRANSFER_GRAMMAR
    shared = tm.detect_shared_prefix(TG, "command")
    check("transfer grammar: shared prefix detected as (SET, IDENTIFIER)",
          shared == ("SET", "IDENTIFIER"), str(shared))
    tfactoring = tm.left_factor(TG, "command")
    check("transfer grammar: left_factor groups exactly the two SET-prefixed productions",
          len(tfactoring.factored_productions) == 2)
    check("transfer grammar: the SHOW alternative is left untouched (does not share the SET prefix)",
          any(p.rhs[0] == "SHOW" for p in tfactoring.unfactored_productions))
    TG2 = tm.apply_left_factoring(TG, tfactoring)
    _, _, _, predT = _pipeline(TG2)
    tableT = pm.build_predictive_table(TG2, predT)
    check("transfer grammar after factoring: M[command, SET] is UNIQUE",
          tableT.cell("command", "SET").status == pm.CELL_UNIQUE)
    check("transfer grammar after factoring: M[command, SHOW] is UNIQUE",
          tableT.cell("command", "SHOW").status == pm.CELL_UNIQUE)

    print(f"\n{passed}/{passed + len(failed)} checks passed.")
    if failed:
        print(f"\n{len(failed)} FAILURES:")
        for f_ in failed:
            print("  ", f_)
        sys.exit(1)


_run()
