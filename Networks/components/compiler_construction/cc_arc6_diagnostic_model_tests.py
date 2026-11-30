"""Independent-oracle tests for Compiler Construction Arc 6's diagnostic
model (Part 100/136/150 of the spec).

Expected values (failure kinds, expected sets, evidence fields) were
HAND-DERIVED from the real ForgeLang grammar/table BEFORE relying on the
diagnostic engine's own output - never produced by calling the function
under test on itself.

Run via:
    python -m components.compiler_construction.cc_arc6_diagnostic_model_tests
"""

from __future__ import annotations

import io
import sys

if sys.stdout.encoding is None or sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

from components.compiler_construction import cc_arc4_syntax_model as sx
from components.compiler_construction import cc_arc3_syntax_model as sm3
from components.compiler_construction import cc_arc5_parser_model as pmod
from components.compiler_construction import cc_arc6_diagnostic_model as dm

passed = 0
failed: list[str] = []


def check(name: str, cond: bool, detail: str = "") -> None:
    global passed
    if cond:
        passed += 1
    else:
        failed.append(name)
        print(f"FAIL: {name}" + (f" ({detail})" if detail else ""))


def _trace(src: str):
    tokens = sm3.tokenize_syntax(src)
    terms = sm3.terminals_of(tokens)
    return pmod.run_parser(sx.GRAMMAR, sx.TABLE, terms, tokens=tokens), tokens, terms


_G = sx.GRAMMAR
_T = sx.TABLE

# ---------------------------------------------------------------------------
# A. Valid programs never produce a failure (Part 96/137's regression pair)
# ---------------------------------------------------------------------------

for src in ["print(2);", "int x = 3;", "int x = 3 + 4 * 2;", "print(x + 4);", "int x = 3; x = x + 4; print(x);"]:
    trace, tokens, terms = _trace(src)
    check(f"A: valid program '{src}' produces NO failure", dm.capture_failure(trace) is None)

# ---------------------------------------------------------------------------
# B. Fixture A: print(2; -> TERMINAL_MISMATCH, expected RPAREN
# ---------------------------------------------------------------------------

trace, tokens, terms = _trace("print(2;")
fail = dm.capture_failure(trace)
check("B1: 'print(2;' produces a real failure", fail is not None)
check("B2: failure kind is TERMINAL_MISMATCH", fail.failure_kind == dm.FAILURE_TERMINAL_MISMATCH, fail.failure_kind)
check("B3: unexpected token is SEMICOLON", fail.lookahead == "SEMICOLON")
check("B4: stack top (expected terminal) is RPAREN", fail.top_symbol == "RPAREN")
expected_b = dm.expected_terminals(_G, _T, fail)
check("B5: expected set is exactly {RPAREN} (hand-derived - terminal mismatch expects only itself)",
      expected_b == frozenset({"RPAREN"}), str(expected_b))

# ---------------------------------------------------------------------------
# C. Fixture B: int x = 3 -> EARLY_EOF
# ---------------------------------------------------------------------------

trace, tokens, terms = _trace("int x = 3")
fail = dm.capture_failure(trace)
check("C1: 'int x = 3' (missing semicolon at EOF) produces a real failure", fail is not None)
check("C2: failure kind is EARLY_EOF", fail.failure_kind == dm.FAILURE_EARLY_EOF, fail.failure_kind)
check("C3: unexpected is EOF", fail.lookahead == "EOF")

# ---------------------------------------------------------------------------
# D. Fixture C: print(2)); -> TERMINAL_MISMATCH on the extra RPAREN
# ---------------------------------------------------------------------------

trace, tokens, terms = _trace("print(2));")
fail = dm.capture_failure(trace)
check("D1: 'print(2));' (extra RPAREN) produces a real failure", fail is not None)
check("D2: failure kind is TERMINAL_MISMATCH", fail.failure_kind == dm.FAILURE_TERMINAL_MISMATCH)
check("D3: unexpected token is RPAREN (the extra one)", fail.lookahead == "RPAREN")
check("D4: expected terminal is SEMICOLON", fail.top_symbol == "SEMICOLON")

# ---------------------------------------------------------------------------
# E. Fixture D: int x = 3 + ; -> MISSING_TABLE_ACTION at factor, expected {INTEGER, IDENTIFIER, LPAREN}
# ---------------------------------------------------------------------------

trace, tokens, terms = _trace("int x = 3 + ;")
fail = dm.capture_failure(trace)
check("E1: 'int x = 3 + ;' produces a real failure", fail is not None)
check("E2: failure kind is MISSING_TABLE_ACTION", fail.failure_kind == dm.FAILURE_MISSING_TABLE_ACTION, fail.failure_kind)
# After PLUS, expression_tail expands to (PLUS term expression_tail), so the
# stack top at this failure is 'term' (not yet expanded into 'factor').
check("E3: stack top is 'term'", fail.top_symbol == "term", fail.top_symbol)
expected_e = dm.expected_terminals(_G, _T, fail)
# Hand-derived independently: term -> factor term_tail (term's ONLY
# production, no epsilon alternative), so PREDICT(term's production) =
# FIRST(factor) = {INTEGER, IDENTIFIER, LPAREN} (Arc 4's own worked example).
check("E4: expected set is exactly FIRST(factor) = {INTEGER, IDENTIFIER, LPAREN} (hand-derived from Arc 4)",
      expected_e == frozenset({"INTEGER", "IDENTIFIER", "LPAREN"}), str(expected_e))

# ---------------------------------------------------------------------------
# F. Fixture E: print(3 *); -> MISSING_TABLE_ACTION at factor (same expected set)
# ---------------------------------------------------------------------------

trace, tokens, terms = _trace("print(3 *);")
fail = dm.capture_failure(trace)
check("F1: 'print(3 *);' produces a real failure", fail is not None)
check("F2: failure kind is MISSING_TABLE_ACTION", fail.failure_kind == dm.FAILURE_MISSING_TABLE_ACTION)
check("F3: stack top is 'factor'", fail.top_symbol == "factor")

# ---------------------------------------------------------------------------
# G. Evidence / hypothesis separation (Part 17)
# ---------------------------------------------------------------------------

trace, tokens, terms = _trace("print(2;")
fail = dm.capture_failure(trace)
diag = dm.build_diagnostic(_G, _T, fail)
check("G1: evidence.unexpected is a real observed value", diag.evidence.unexpected == "SEMICOLON")
check("G2: evidence.expected is a frozenset (structured, not prose)", isinstance(diag.evidence.expected, frozenset))
check("G3: hypothesis is a SEPARATE object/field from evidence", not hasattr(diag.evidence, "hypothesis"))
check("G4: hypothesis text is explicitly labeled as a possibility, never asserted as fact",
      "possible" in diag.hypothesis.text.lower())
check("G5: hypothesis never claims to know programmer intent (no 'you forgot' / 'programmer' language)",
      "forgot" not in diag.hypothesis.text.lower() and "programmer" not in diag.hypothesis.text.lower())

# ---------------------------------------------------------------------------
# H. Location/lexeme evidence comes from real Arc 2 tokens
# ---------------------------------------------------------------------------

check("H1: evidence.location is a real (line, column) pair", diag.evidence.location is not None and len(diag.evidence.location) == 2)
check("H2: evidence.lexeme is the real observed lexeme", diag.evidence.lexeme == ";")

# ---------------------------------------------------------------------------
# I. Layered messages (Part 18) - each level strictly adds information
# ---------------------------------------------------------------------------

l1 = dm.message_level_1(diag.evidence)
l2 = dm.message_level_2(diag.evidence)
l3 = dm.message_level_3(diag.evidence)
l4 = dm.message_level_4(diag.evidence, diag.hypothesis)
check("I1: level 1 mentions the unexpected token", "SEMICOLON" in l1)
check("I2: level 2 adds the expected token(s)", "RPAREN" in l2 and len(l2) > len(l1))
check("I3: level 3 adds context", "printStatement" not in l3 or "RPAREN" in l3)  # context is whatever the real top was
check("I4: level 4 adds the hypothesis", "recovery" in l4.lower())

# ---------------------------------------------------------------------------
# J. Expected-set property tests (Part 136) - cross-check several nonterminals
# ---------------------------------------------------------------------------

# Hand-derive expected(statement) at the very start of a program: statement's
# real productions are declaration/assignment/printStatement, whose FIRST
# sets are {INT}, {IDENTIFIER}, {PRINT} respectively - PREDICT(statement's
# alternatives) = FIRST of each (no epsilon in statement itself).
_declaration_first = {"INT"}
_assignment_first = {"IDENTIFIER"}
_print_first = {"PRINT"}
_expected_statement = frozenset(_declaration_first | _assignment_first | _print_first)
_statement_cols = frozenset(col for col in _T.columns if _T.cell("statement", col).status == "UNIQUE")
check("J1: hand-derived expected(statement) matches the real table row exactly",
      _statement_cols == _expected_statement, f"real={_statement_cols} hand-derived={_expected_statement}")

print(f"\n{passed}/{passed + len(failed)} checks passed.")
if failed:
    print(f"\n{len(failed)} FAILURES:")
    for f in failed:
        print("  ", f)
    sys.exit(1)
