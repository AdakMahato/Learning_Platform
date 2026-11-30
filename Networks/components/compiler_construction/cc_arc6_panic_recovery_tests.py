"""Independent-oracle tests for Compiler Construction Arc 6's panic-mode
recovery engine (Parts 98/117/151 of the spec).

Run via:
    python -m components.compiler_construction.cc_arc6_panic_recovery_tests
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
from components.compiler_construction import cc_arc6_panic_recovery_model as pr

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
_F = sx.FOLLOW


def _fail_for(src: str):
    tokens = sm3.tokenize_syntax(src)
    terms = sm3.terminals_of(tokens)
    trace = pmod.run_parser(_G, _T, terms, tokens=tokens)
    return dm.capture_failure(trace), terms, tokens


# ---------------------------------------------------------------------------
# A. Synchronization set = FOLLOW ∪ {EOF} - hand-derived, not self-referential
# ---------------------------------------------------------------------------

sync_term_tail = pr.synchronization_set(_F, "term_tail")
# Hand-derived: FOLLOW(term_tail) = FOLLOW(term) (nullable propagation) =
# {PLUS, MINUS, RPAREN, SEMICOLON} (Arc 4's own established FOLLOW facts).
check("A1: Sync(term_tail) = FOLLOW(term_tail) | {EOF} (hand-derived FOLLOW superset check)",
      {"PLUS", "MINUS", "RPAREN", "SEMICOLON"} <= sync_term_tail.follow_set, str(sync_term_tail.follow_set))
check("A2: Sync always includes EOF even when EOF is not literally in FOLLOW",
      "EOF" in sync_term_tail.sync_set)
check("A3: Sync set is a STRICT superset relationship to FOLLOW (FOLLOW plus EOF, nothing removed)",
      sync_term_tail.sync_set == (sync_term_tail.follow_set | {"EOF"}))

# ---------------------------------------------------------------------------
# B. Fixture A: print(2; -> recovers by discarding SEMICOLON, resumes, accepts
# ---------------------------------------------------------------------------

fail, terms, tokens = _fail_for("print(2;")
result = pr.run_panic_recovery(_G, _T, _F, terms, tokens, fail)
check("B1: recovery status is RECOVERED", result.status == pr.STATUS_RECOVERED)
check("B2: exactly one token discarded (the stray SEMICOLON)", len(result.discarded_tokens) == 1, str(result.discarded_tokens))
check("B3: the discarded token IS the real SEMICOLON at its real original index",
      result.discarded_tokens[0].terminal == "SEMICOLON" and result.discarded_tokens[0].original_index == fail.input_index)
check("B4: resumed configuration's continuation reaches real ACCEPT", result.continuation is not None and result.continuation.accepted)

# ---------------------------------------------------------------------------
# C. Fixture C: print(2)); -> recovers by discarding the extra RPAREN
# ---------------------------------------------------------------------------

fail, terms, tokens = _fail_for("print(2));")
result = pr.run_panic_recovery(_G, _T, _F, terms, tokens, fail)
check("C1: recovery status is RECOVERED", result.status == pr.STATUS_RECOVERED)
check("C2: the discarded token is the real extra RPAREN", len(result.discarded_tokens) == 1 and result.discarded_tokens[0].terminal == "RPAREN")
check("C3: continuation reaches real ACCEPT", result.continuation is not None and result.continuation.accepted)

# ---------------------------------------------------------------------------
# D. No-discard recovery: int x = 3 + ; (already-synchronized lookahead)
# ---------------------------------------------------------------------------

fail, terms, tokens = _fail_for("int x = 3 + ;")
result = pr.run_panic_recovery(_G, _T, _F, terms, tokens, fail)
check("D1: recovery status is RECOVERED with ZERO discards (SEMICOLON was already a valid sync point)",
      result.status == pr.STATUS_RECOVERED and len(result.discarded_tokens) == 0)
check("D2: recovery popped the active nonterminal (stack shrank vs the failure stack)",
      len(result.resumed_stack) < len(fail.stack_before))

# ---------------------------------------------------------------------------
# E. Over-aggressive discard case: real evidence of the panic-mode tradeoff
# ---------------------------------------------------------------------------

fail, terms, tokens = _fail_for("int x = 3\nprint(x);")
result = pr.run_panic_recovery(_G, _T, _F, terms, tokens, fail)
check("E1: recovery status is RECOVERED", result.status == pr.STATUS_RECOVERED)
check("E2: multiple real tokens were discarded (a genuine, honestly-reported over-discard case)",
      len(result.discarded_tokens) >= 2, str(len(result.discarded_tokens)))
check("E3: every discarded token's terminal is a REAL terminal from the actual token stream",
      all(t.terminal in terms for t in result.discarded_tokens))
check("E4: discarded tokens' original_index values are strictly increasing (real sequential consumption)",
      [t.original_index for t in result.discarded_tokens] == sorted(t.original_index for t in result.discarded_tokens))
check("E5: this recovery's continuation still fails (a genuine secondary/cascade failure, not silently hidden)",
      not result.continuation.accepted)

# ---------------------------------------------------------------------------
# F. Progress guarantee / boundedness (Part 25/117)
# ---------------------------------------------------------------------------

for src in ["print(2;", "int x = 3", "print(2));", "int x = 3 + ;", "print(3 *);", "int x = 3\nprint(x);"]:
    fail, terms, tokens = _fail_for(src)
    result = pr.run_panic_recovery(_G, _T, _F, terms, tokens, fail, max_steps=200)
    check(f"F: '{src}' recovery terminates within the bounded step budget (never hangs)",
          len(result.events) <= 200)

# A deliberately pathological (very short) max_steps still terminates cleanly (no infinite loop).
fail, terms, tokens = _fail_for("int x = 3\nprint(x);")
tiny_result = pr.run_panic_recovery(_G, _T, _F, terms, tokens, fail, max_steps=1)
check("F-tiny: a 1-step budget terminates deterministically without crashing", tiny_result.status in (pr.STATUS_RECOVERED, pr.STATUS_UNRECOVERABLE))

# ---------------------------------------------------------------------------
# G. Determinism (Part 97) - identical inputs produce identical recovery twice
# ---------------------------------------------------------------------------

for src in ["print(2;", "int x = 3\nprint(x);"]:
    fail1, terms1, tokens1 = _fail_for(src)
    fail2, terms2, tokens2 = _fail_for(src)
    r1 = pr.run_panic_recovery(_G, _T, _F, terms1, tokens1, fail1)
    r2 = pr.run_panic_recovery(_G, _T, _F, terms2, tokens2, fail2)
    check(f"G: '{src}' produces an IDENTICAL discard sequence and status across two independent runs",
          r1.status == r2.status and [d.terminal for d in r1.discarded_tokens] == [d.terminal for d in r2.discarded_tokens])

# ---------------------------------------------------------------------------
# H. EOF handling (Part 26) - unrecoverable-before-EOF case
# ---------------------------------------------------------------------------

# A grammar-legitimate failure with nothing left to synchronize on: cut the
# input down to just the failure point with no trailing tokens at all.
fail, terms, tokens = _fail_for("int x = 3 +")
result = pr.run_panic_recovery(_G, _T, _F, terms, tokens, fail)
check("H1: a failure with immediate EOF and no usable sync terminates cleanly (RECOVERED or UNRECOVERABLE, never hangs)",
      result.status in (pr.STATUS_RECOVERED, pr.STATUS_UNRECOVERABLE))
check("H2: no discards happen past the real end of input", all(t.original_index < len(terms) for t in result.discarded_tokens))

# ---------------------------------------------------------------------------
# I. PANIC is not PHRASE (closure audit): exact semantics of `print(2;`
# ---------------------------------------------------------------------------

from components.compiler_construction import cc_arc6_recovery_model as _rm

_fail_i, _terms_i, _tokens_i = _fail_for("print(2;")
_res_i = pr.run_panic_recovery(_G, _T, _F, _terms_i, _tokens_i, _fail_i)
check("I1: failure is TERMINAL_MISMATCH with RPAREN on top and SEMICOLON as lookahead",
      _fail_i.failure_kind == dm.FAILURE_TERMINAL_MISMATCH and _fail_i.top_symbol == "RPAREN" and _fail_i.lookahead == "SEMICOLON")
check("I2: the failure stack is exactly (EOF, statement_list, SEMICOLON, RPAREN)",
      tuple(_fail_i.stack_before) == ("EOF", "statement_list", "SEMICOLON", "RPAREN"), str(_fail_i.stack_before))
check("I3: event kinds are exactly DISCARD_TOKEN, POP_TERMINAL, POP_TERMINAL (terminals never mislabeled as nonterminal pops)",
      [e.kind for e in _res_i.events] == [pr.EVENT_DISCARD_TOKEN, pr.EVENT_POP_TERMINAL, pr.EVENT_POP_TERMINAL],
      str([e.kind for e in _res_i.events]))
check("I4: input cursor only moved forward by discarding (final index == terminal count; nothing synthesized)",
      _res_i.resumed_input_index == len(_terms_i))
check("I5: the stack only SHRANK during recovery - nothing pushed or inserted",
      all(len(e.stack_after) <= len(_fail_i.stack_before) for e in _res_i.events) and tuple(_res_i.resumed_stack) == ("EOF", "statement_list"))
check("I6: PANIC creates NO virtual token for print(2;",
      len(_rm.run_recovery(_rm.STRATEGY_PANIC, "print(2;").virtual_tokens) == 0)
check("I7: PANIC never creates a virtual token on any malformed fixture",
      all(len(_rm.run_recovery(_rm.STRATEGY_PANIC, src).virtual_tokens) == 0
          for src in ("print(2;", "int x = 3", "print(2));", "int x = 3 + ;", "print(3 *);", "int x = 3\nprint(x);")))
check("I8: resumed continuation is real Arc 5 semantics and ends in ACCEPT",
      _res_i.continuation is not None and _res_i.continuation.accepted)
check("I9: the recovered original is still NOT natively accepted",
      _rm.run_recovery(_rm.STRATEGY_PANIC, "print(2;").native_accepted is False)


print(f"\n{passed}/{passed + len(failed)} checks passed.")
if failed:
    print(f"\n{len(failed)} FAILURES:")
    for f in failed:
        print("  ", f)
    sys.exit(1)
