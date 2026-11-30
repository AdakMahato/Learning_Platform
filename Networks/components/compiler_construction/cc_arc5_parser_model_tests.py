"""Independent-oracle tests for Compiler Construction Arc 5's pure parser
engine (Part 42 of the spec).

Expected values below (stacks, table cells, action sequences, step counts)
were HAND-DERIVED from the real ForgeLang grammar BEFORE relying on the
engine's own output (Part 41's explicit anti-circularity requirement) -
none of these oracle values were produced by calling `run_parser` on
itself and copying its output back into the assertion.

Run via:
    python -m components.compiler_construction.cc_arc5_parser_model_tests
"""

from __future__ import annotations

import io
import sys

if sys.stdout.encoding is None or sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

from components.compiler_construction.cc_arc3_grammar_model import Grammar, Production, EPSILON
from components.compiler_construction.cc_arc4_grammar_model import EOF
from components.compiler_construction.cc_arc4_prediction_model import build_predictive_table, compute_prediction_sets
from components.compiler_construction.cc_arc4_first_nullable_model import compute_nullable, compute_first_sets
from components.compiler_construction.cc_arc4_follow_model import compute_follow_sets
from components.compiler_construction import cc_arc4_syntax_model as sx
from components.compiler_construction import cc_arc3_syntax_model as sm3
from components.compiler_construction import cc_arc5_parser_model as pmod

passed = 0
failed: list[str] = []


def check(name: str, cond: bool, detail: str = "") -> None:
    global passed
    if cond:
        passed += 1
    else:
        failed.append(name)
        print(f"FAIL: {name}" + (f" ({detail})" if detail else ""))


_G = sx.GRAMMAR
_T = sx.TABLE


def _run(src: str):
    tokens = sm3.tokenize_syntax(src)
    terms = sm3.terminals_of(tokens)
    return pmod.run_parser(_G, _T, terms, tokens=tokens), terms, tokens


# ---------------------------------------------------------------------------
# A. Configuration initialization
# ---------------------------------------------------------------------------

trace, terms, tokens = _run("print(2);")
check("A1: first step's stack_before is (EOF, program) - EOF at bottom, start symbol on top",
      trace.steps[0].stack_before == (EOF, "program"), str(trace.steps[0].stack_before))
check("A2: first step's top_symbol is the start symbol", trace.steps[0].top_symbol == "program")
check("A3: initial input_index is 0", trace.steps[0].input_index_before == 0)

# ---------------------------------------------------------------------------
# B. Stack top / C. terminal vs nonterminal recognition
# ---------------------------------------------------------------------------

check("B1: step 1 (top=program, nonterminal) is EXPAND", trace.steps[0].action == pmod.ACTION_EXPAND)
match_steps = [s for s in trace.steps if s.action == pmod.ACTION_MATCH]
check("C1: every MATCH step's top_symbol is a declared terminal",
      all(_G.is_terminal(s.top_symbol) for s in match_steps))
expand_steps = [s for s in trace.steps if s.action in (pmod.ACTION_EXPAND, pmod.ACTION_EPSILON)]
check("C2: every EXPAND/EPSILON step's top_symbol is a declared nonterminal",
      all(_G.is_nonterminal(s.top_symbol) for s in expand_steps))

# ---------------------------------------------------------------------------
# D. RHS reverse push order (Part 9 - hand-derived independently)
# ---------------------------------------------------------------------------

# declaration -> INT IDENTIFIER ASSIGN expression SEMICOLON. Hand-derived
# expected stack_after (top = last element) when this production fires
# from a stack whose declaration sits directly below EOF+statement_list
# remnants: the RHS's FIRST symbol (INT) must end up on top.
decl_trace, _, _ = _run("int x = 3;")
decl_step = next(s for s in decl_trace.steps if s.selected_production is not None and s.selected_production.lhs == "declaration")
check("D1: expanding declaration pushes its RHS in REVERSE order (SEMICOLON at bottom of the new symbols, INT on top)",
      decl_step.stack_after[-5:] == ("SEMICOLON", "expression", "ASSIGN", "IDENTIFIER", "INT"),
      str(decl_step.stack_after))
check("D2: after expanding declaration, the new top symbol is the RHS's FIRST symbol (INT)",
      decl_step.stack_after[-1] == "INT")

# printStatement -> PRINT LPAREN expression RPAREN SEMICOLON
print_trace, _, _ = _run("print(2);")
print_step = next(s for s in print_trace.steps if s.selected_production is not None and s.selected_production.lhs == "printStatement")
check("D3: expanding printStatement pushes SEMICOLON...PRINT with PRINT on top",
      print_step.stack_after[-5:] == ("SEMICOLON", "RPAREN", "expression", "LPAREN", "PRINT"),
      str(print_step.stack_after))

# ---------------------------------------------------------------------------
# E/F/G/H: expansion, match, epsilon, EOF acceptance - hand-derived full
# trace pattern for "int x = 3;" (Part 41's exact worked example).
# ---------------------------------------------------------------------------

expected_pattern = [
    ("EXPAND", "program"), ("EXPAND", "statement_list"), ("EXPAND", "statement"),
    ("EXPAND", "declaration"), ("MATCH", "INT"), ("MATCH", "IDENTIFIER"), ("MATCH", "ASSIGN"),
    ("EXPAND", "expression"), ("EXPAND", "term"), ("EXPAND", "factor"), ("MATCH", "INTEGER"),
    ("EPSILON", "term_tail"), ("EPSILON", "expression_tail"), ("MATCH", "SEMICOLON"),
    ("EPSILON", "statement_list"), ("ACCEPT", "EOF"),
]
decl2, _, _ = _run("int x = 3;")
actual_pattern = [(s.action, s.top_symbol) for s in decl2.steps]
check("E/F/G/H: full hand-derived trace pattern for 'int x = 3;' matches exactly",
      actual_pattern == expected_pattern, str(actual_pattern))
check("H1: ACCEPT only fires at the very last step", decl2.steps[-1].action == pmod.ACTION_ACCEPT)
check("H2: accepted trace's final stack is exactly (EOF,)", decl2.final_stack == (EOF,))

epsilon_steps = [s for s in decl2.steps if s.action == pmod.ACTION_EPSILON]
check("G1: every EPSILON step leaves input_index unchanged",
      all(s.input_index_before == s.input_index_after for s in epsilon_steps))
match_steps2 = [s for s in decl2.steps if s.action == pmod.ACTION_MATCH]
check("F1: every MATCH step advances input_index by exactly 1",
      all(s.input_index_after == s.input_index_before + 1 for s in match_steps2))

# ---------------------------------------------------------------------------
# I. Invalid match
# ---------------------------------------------------------------------------

bad_trace, _, _ = _run("print x;")
check("I1: 'print x;' (missing parens) BLOCKS with an ERROR step", bad_trace.status == pmod.STATUS_BLOCKED)
check("I2: the ERROR step is a MATCH mismatch (LPAREN expected, IDENTIFIER found)",
      bad_trace.steps[-1].action == pmod.ACTION_ERROR and bad_trace.steps[-1].top_symbol == "LPAREN"
      and bad_trace.steps[-1].lookahead_before == "IDENTIFIER")

# ---------------------------------------------------------------------------
# J. Missing table cell (hand-built grammar with a genuine EMPTY cell)
# ---------------------------------------------------------------------------

_TOY = Grammar(
    terminals=frozenset({"A", "B"}), nonterminals=frozenset({"S"}),
    productions=(Production("S", ("A",)),), start_symbol="S",
)
_toy_nullable = compute_nullable(_TOY)
_toy_first = compute_first_sets(_TOY, _toy_nullable)
_toy_follow = compute_follow_sets(_TOY, _toy_first, _toy_nullable)
_toy_pred = compute_prediction_sets(_TOY, _toy_first, _toy_nullable, _toy_follow)
_toy_table = build_predictive_table(_TOY, _toy_pred)
# Hand-derived: M[S, B] is EMPTY (S only has one production, predicted by A).
toy_trace = pmod.run_parser(_TOY, _toy_table, ("B",))
check("J1: an undefined table cell (M[S,B]=EMPTY) produces a clean ERROR, not a crash", toy_trace.status == pmod.STATUS_BLOCKED)
check("J2: the ERROR step records the exact table row/column that was missing",
      toy_trace.steps[-1].table_row == "S" and toy_trace.steps[-1].table_column == "B")

# ---------------------------------------------------------------------------
# K. Deterministic replay
# ---------------------------------------------------------------------------

t1, terms1, tk1 = _run("int x = 3 + 4 * 2;")
t2, terms2, tk2 = _run("int x = 3 + 4 * 2;")
check("K1: identical input produces an identical action sequence twice",
      [(s.action, s.top_symbol) for s in t1.steps] == [(s.action, s.top_symbol) for s in t2.steps])
check("K2: identical input produces identical final stack/status twice",
      (t1.status, t1.final_stack) == (t2.status, t2.final_stack))

# ---------------------------------------------------------------------------
# L. Step limits
# ---------------------------------------------------------------------------

limited = pmod.run_parser(_G, _T, sm3.terminals_of(sm3.tokenize_syntax("print(2);")), max_steps=3)
check("L1: a step limit below the true trace length reports STEP_LIMIT_EXCEEDED", limited.status == pmod.STATUS_STEP_LIMIT)
check("L2: a step-limited trace has AT MOST max_steps recorded steps", len(limited.steps) <= 3)

# ---------------------------------------------------------------------------
# M. Parser result classification / adversarial cases (Part 42)
# ---------------------------------------------------------------------------

_CASES = [
    ("print(2);", True),
    ("int x = 3;", True),
    ("int x = 3 + 4 * 2;", True),
    ("print(x + 4);", True),
    ("int x = 3; x = x + 4; print(x);", True),
    ("print((x + 2) * 3);", True),       # nested parentheses
    ("int a = 1; int b = 2; int c = 3;", True),  # multiple/repeated statements
    ("int x = 1 + 2 + 3 + 4;", True),    # consecutive epsilon-producing tails (expression_tail chain)
    ("print x;", False),
    ("int = 4;", False),
]
for src, expect_ok in _CASES:
    t, _, _ = _run(src)
    check(f"M: '{src}' classification matches expectation (expected accepted={expect_ok})",
          t.accepted == expect_ok, f"actual status={t.status}")

# EOF-after-statement_list: confirm the LAST real action before ACCEPT is
# always the epsilon reduction of statement_list (never a leftover MATCH).
multi_trace, _, _ = _run("int a = 1; int b = 2;")
check("M-extra: statement_list's final ε-reduction immediately precedes ACCEPT",
      multi_trace.steps[-2].action == pmod.ACTION_EPSILON and multi_trace.steps[-2].top_symbol == "statement_list"
      and multi_trace.steps[-1].action == pmod.ACTION_ACCEPT)

# ---------------------------------------------------------------------------
# Run report sanity (Part 24) - derived purely from an actual trace.
# ---------------------------------------------------------------------------

report = pmod.build_run_report(decl2)
check("Report: token_count matches the real terminal count", report.token_count == 5, str(report.token_count))
check("Report: match_count equals the number of real MATCH steps", report.match_count == len(match_steps2))
check("Report: expand_count + epsilon_count + match_count + 1(accept) == total_steps",
      report.expand_count + report.epsilon_count + report.match_count + 1 == report.total_steps)

print(f"\n{passed}/{passed + len(failed)} checks passed.")
if failed:
    print(f"\n{len(failed)} FAILURES:")
    for f in failed:
        print("  ", f)
    sys.exit(1)
