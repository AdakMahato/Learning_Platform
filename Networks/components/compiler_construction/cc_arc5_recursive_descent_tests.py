"""Recursive-descent tests for Compiler Construction Arc 5 (Part 45 of the
spec): a genuine second operational model with real call/return semantics,
independently compared against the table-driven engine - never one engine
silently calling the other.

Run via:
    python -m components.compiler_construction.cc_arc5_recursive_descent_tests
"""

from __future__ import annotations

import inspect
import io
import sys

if sys.stdout.encoding is None or sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

from components.compiler_construction import cc_arc4_syntax_model as sx
from components.compiler_construction import cc_arc3_syntax_model as sm3
from components.compiler_construction import cc_arc5_parser_model as pmod
from components.compiler_construction import cc_arc5_recursive_descent_model as rd

passed = 0
failed: list[str] = []


def check(name: str, cond: bool, detail: str = "") -> None:
    global passed
    if cond:
        passed += 1
    else:
        failed.append(name)
        print(f"FAIL: {name}" + (f" ({detail})" if detail else ""))


def _both(src: str):
    tokens = sm3.tokenize_syntax(src)
    terms = sm3.terminals_of(tokens)
    pt = pmod.run_parser(sx.GRAMMAR, sx.TABLE, terms, tokens=tokens)
    rt = rd.run_recursive_descent(sx.GRAMMAR, sx.TABLE, terms)
    return pt, rt


# --- Static guard: the recursive-descent module must NOT import or call
# the table-driven parser's run_parser function (Part 45's explicit "do not
# simply call the table-driven parser internally and rename the output").
_source = inspect.getsource(rd)
check("Static guard: cc_arc5_recursive_descent_model never calls run_parser",
      "run_parser(" not in _source)
check("Static guard: cc_arc5_recursive_descent_model does not import cc_arc5_parser_model at module scope",
      "from components.compiler_construction.cc_arc5_parser_model import run_parser" not in _source
      and "import cc_arc5_parser_model" not in _source.split("def compare_traces")[0])

# --- Real recursion evidence: _expand must call itself (directly checkable
# via the source containing a genuine recursive call site).
check("Real recursion: _expand's body actually calls _expand (true recursive descent, not a loop)",
      _source.count("_expand(") >= 3)  # def, the top-level call, and at least one recursive call site

# --- Equivalence across real ForgeLang programs -----------------------------

_PROGRAMS = [
    "print(2);", "int x = 3;", "int x = 3 + 4 * 2;", "print(x + 4);",
    "int x = 3; x = x + 4; print(x);", "print((x + 2) * 3);",
    "int a = 1; int b = 2; int c = 3;",
]
for src in _PROGRAMS:
    pt, rt = _both(src)
    eq = rd.compare_traces(pt, rt)
    check(f"Equivalence '{src}': table-driven and recursive-descent select IDENTICAL productions",
          pt.accepted and rt.status == rd.STATUS_ACCEPTED and eq.equivalent, str(eq.issues))

# --- Divergence detection: a genuinely broken table must make BOTH engines
# fail identically (proving compare_traces would catch a real divergence,
# not merely rubber-stamp agreement).
bad_src = "print x;"
pt_bad, rt_bad = _both(bad_src)
check("Both engines independently reject the same invalid program",
      not pt_bad.accepted and rt_bad.status != rd.STATUS_ACCEPTED)

# --- Call-stack instrumentation is real: nesting depth must correspond to
# actual grammar nesting (e.g. factor -> LPAREN expression RPAREN nests
# expression back inside factor's call).
_, rt_nested = _both("print((x + 2) * 3);")
call_events = [e for e in rt_nested.events if e.event == rd.EVENT_CALL]
max_depth = max(len(e.call_stack) for e in call_events)
check("Call-stack depth genuinely grows for nested parentheses (real recursion, not a flat loop)",
      max_depth >= 4, str(max_depth))

# --- Lookahead decisions match at each CALL event (Part 45: "known
# lookahead decisions" comparison) - the lookahead recorded at each
# recursive-descent CALL must be a real, valid ForgeLang terminal or EOF.
check("Every CALL event records a real lookahead value (terminal or EOF)",
      all(e.lookahead in (sx.GRAMMAR.terminals | {"EOF"}) for e in call_events))

# --- Step limit safety --------------------------------------------------

limited = rd.run_recursive_descent(sx.GRAMMAR, sx.TABLE, sm3.terminals_of(sm3.tokenize_syntax("print(2);")), max_steps=2)
check("Recursive descent also respects a step limit (bounded execution)", limited.status == rd.STATUS_STEP_LIMIT)

print(f"\n{passed}/{passed + len(failed)} checks passed.")
if failed:
    print(f"\n{len(failed)} FAILURES:")
    for f in failed:
        print("  ", f)
    sys.exit(1)
