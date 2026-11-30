"""Independent-oracle tests for Compiler Construction Arc 4's ForgeLang
predictive table (Part 72) and one-token decision traces (Parts 44/69/75).

Run via:
    python -m components.compiler_construction.cc_arc4_table_tests
"""

from __future__ import annotations

import io
import sys

if sys.stdout.encoding is None or sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

from components.compiler_construction import cc_arc4_grammar_model as gm
from components.compiler_construction import cc_arc4_first_nullable_model as fn
from components.compiler_construction import cc_arc4_follow_model as fw
from components.compiler_construction import cc_arc4_prediction_model as pm
from components.compiler_construction import cc_arc3_syntax_model as sm3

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
    pred = pm.compute_prediction_sets(G, first, nullable, follow)
    table = pm.build_predictive_table(G, pred)

    # --- Part 72's exact required cells --------------------------------------
    expected_unique_rhs = {
        ("factor", "INTEGER"): ("INTEGER",),
        ("factor", "IDENTIFIER"): ("IDENTIFIER",),
        ("factor", "LPAREN"): ("LPAREN", "expression", "RPAREN"),
        ("expression_tail", "PLUS"): ("PLUS", "term", "expression_tail"),
        ("expression_tail", "MINUS"): ("MINUS", "term", "expression_tail"),
        ("expression_tail", "RPAREN"): (),
        ("expression_tail", "SEMICOLON"): (),
        ("statement", "INT"): ("declaration",),
        ("statement", "IDENTIFIER"): ("assignment",),
        ("statement", "PRINT"): ("printStatement",),
        ("term_tail", "STAR"): ("STAR", "factor", "term_tail"),
        ("term_tail", "SLASH"): ("SLASH", "factor", "term_tail"),
    }
    for (nt, la), rhs in expected_unique_rhs.items():
        cell = table.cell(nt, la)
        check(f"M[{nt}, {la}] is UNIQUE with rhs {rhs or 'ε'}",
              cell.status == pm.CELL_UNIQUE and cell.productions[0].rhs == rhs,
              f"got status={cell.status} rhs={[p.rhs for p in cell.productions]}")

    # --- Table shape ----------------------------------------------------------
    check("table has a row for every grammar nonterminal", set(table.rows) == set(G.nonterminals))
    check("table has a column for every terminal plus EOF",
          set(table.columns) == set(G.terminals) | {gm.EOF})
    check("ForgeLang's real parser-ready table has zero conflict cells", len(table.conflicts()) == 0)

    # --- Table cell provenance (Part 52) ---------------------------------------
    et_rparen_ev = pred[[p for p in G.productions_for("expression_tail") if p.rhs == ()][0]]
    check("PREDICT(expression_tail -> ε) evidence records epsilon_in_first=True", et_rparen_ev.epsilon_in_first)
    check("PREDICT(expression_tail -> ε) evidence's follow_of_lhs equals FOLLOW(expression_tail)",
          et_rparen_ev.follow_of_lhs == follow.follow_sets["expression_tail"])

    # --- Decision traces for real ForgeLang examples (Part 44) -----------------
    examples = [
        "int x = 4;",
        "print(x);",
        "x = 7;",
        "print(x + 2 * 3);",
    ]
    for src in examples:
        toks = sm3.terminals_of(sm3.tokenize_syntax(src))
        trace = pm.decision_trace_for_target(G, toks, pred, start_symbol="program")
        check(f"decision trace reaches target for {src!r}", trace.reached_target, src)
        check(f"decision trace for {src!r} has at least one step", len(trace.steps) > 0)
        for step in trace.steps:
            check(f"every decision step for {src!r} selects a production actually IN its candidate list",
                  step.selected in step.candidates)
            sel_pred = step.prediction_sets[step.selected]
            check(f"the selected production's own prediction set actually contains its lookahead "
                  f"({step.current_nonterminal}+{step.lookahead})",
                  step.lookahead in sel_pred, f"pred={sorted(sel_pred)}")

    # Example 1 specifically: statement + INT -> declaration (Part 44)
    toks1 = sm3.terminals_of(sm3.tokenize_syntax("int x = 4;"))
    trace1 = pm.decision_trace_for_target(G, toks1, pred, start_symbol="program")
    stmt_step = next(s for s in trace1.steps if s.current_nonterminal == "statement")
    check("statement + INT predicts declaration (Example 1)",
          stmt_step.lookahead == "INT" and stmt_step.selected.rhs == ("declaration",))

    # Example 2: statement + PRINT -> printStatement
    toks2 = sm3.terminals_of(sm3.tokenize_syntax("print(x);"))
    trace2 = pm.decision_trace_for_target(G, toks2, pred, start_symbol="program")
    stmt_step2 = next(s for s in trace2.steps if s.current_nonterminal == "statement")
    check("statement + PRINT predicts printStatement (Example 2)",
          stmt_step2.lookahead == "PRINT" and stmt_step2.selected.rhs == ("printStatement",))

    # Example 3: statement + IDENTIFIER -> assignment
    toks3 = sm3.terminals_of(sm3.tokenize_syntax("x = 7;"))
    trace3 = pm.decision_trace_for_target(G, toks3, pred, start_symbol="program")
    stmt_step3 = next(s for s in trace3.steps if s.current_nonterminal == "statement")
    check("statement + IDENTIFIER predicts assignment (Example 3)",
          stmt_step3.lookahead == "IDENTIFIER" and stmt_step3.selected.rhs == ("assignment",))

    # Example 4: print(x + 2 * 3); - verify the ε decisions at the tail end
    toks4 = sm3.terminals_of(sm3.tokenize_syntax("print(x + 2 * 3);"))
    trace4 = pm.decision_trace_for_target(G, toks4, pred, start_symbol="program")
    tail_eps_steps = [s for s in trace4.steps
                      if s.current_nonterminal in ("term_tail", "expression_tail") and s.selected.rhs == ()]
    check("print(x + 2 * 3); triggers at least one term_tail/expression_tail -> ε decision",
          len(tail_eps_steps) >= 1)
    for s in tail_eps_steps:
        check(f"the ε decision at {s.current_nonterminal}+{s.lookahead} is justified by FOLLOW, not FIRST",
              s.lookahead in follow.follow_sets[s.current_nonterminal])

    print(f"\n{passed}/{passed + len(failed)} checks passed.")
    if failed:
        print(f"\n{len(failed)} FAILURES:")
        for f in failed:
            print("  ", f)
        sys.exit(1)


_run()
