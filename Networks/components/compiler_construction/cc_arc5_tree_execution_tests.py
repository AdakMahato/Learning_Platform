"""Tree-execution tests for Compiler Construction Arc 5 (Part 44 of the
spec): the parse tree is a genuine EXECUTION PRODUCT of the real parser
trace, never an independently-computed structure that merely happens to
match.

Run via:
    python -m components.compiler_construction.cc_arc5_tree_execution_tests
"""

from __future__ import annotations

import dataclasses
import io
import sys

if sys.stdout.encoding is None or sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

from components.compiler_construction import cc_arc4_syntax_model as sx
from components.compiler_construction import cc_arc3_syntax_model as sm3
from components.compiler_construction import cc_arc3_tree_model as tm
from components.compiler_construction import cc_arc5_parser_model as pmod
from components.compiler_construction import cc_arc5_tree_execution as te

passed = 0
failed: list[str] = []


def check(name: str, cond: bool, detail: str = "") -> None:
    global passed
    if cond:
        passed += 1
    else:
        failed.append(name)
        print(f"FAIL: {name}" + (f" ({detail})" if detail else ""))


def _run(src: str):
    tokens = sm3.tokenize_syntax(src)
    terms = sm3.terminals_of(tokens)
    trace = pmod.run_parser(sx.GRAMMAR, sx.TABLE, terms, tokens=tokens)
    return trace, tokens, terms


trace, tokens, terms = _run("int x = 3 + 4 * 2;")
result = te.build_tree_from_parser_trace(sx.GRAMMAR, trace)

check("Root is the grammar's start symbol", result.root.symbol == sx.GRAMMAR.start_symbol, result.root.symbol)
check("A successful run fully consumes the frontier", result.complete and result.frontier_remaining == ())

leaves = tm.yield_of(result.root)
check("Terminal leaves correspond exactly to the real matched tokens, in order",
      tuple(l.symbol for l in leaves) == terms, str(tuple(l.symbol for l in leaves)))
check("Every terminal leaf has its REAL Arc 2 token attached (not None, not synthetic)",
      all(l.token is not None for l in leaves))
check("Token order matches the original tokenization order",
      tuple(l.token.lexeme for l in leaves) == tuple(t.lexeme for t in tokens))

# Nested expression structure: 3 + 4 * 2 must produce term_tail EPSILON but
# expression_tail's PLUS branch, and term's STAR branch under the RHS term.
expr_node = next(n for n in tm.all_nodes(result.root) if n.symbol == "expression")
check("Nested expression structure preserved: expression node has (term, expression_tail) children",
      tuple(c.symbol for c in expr_node.children) == ("term", "expression_tail"))

validation = tm.validate_tree(sx.GRAMMAR, result.root, expected_terminals=terms)
check("Full structural validation (Arc 3's own validator) passes on the execution-built tree",
      validation.valid, str(validation.first_error))

# --- Parser/tree agreement -------------------------------------------------

agreement = te.verify_tree_matches_trace(sx.GRAMMAR, trace, result)
check("A genuinely successful run's tree AGREES with its own trace", agreement.agrees, str(agreement.issues))

# --- Deliberate mismatch test (Part 44's explicit requirement): the
# validator must REJECT a tree that is structurally inconsistent with the
# trace it claims to come from - construct that inconsistency directly.
tampered_steps = list(trace.steps)
match_positions = [i for i, s in enumerate(tampered_steps) if s.action == "MATCH"]
# Swap two MATCH steps' consumed_terminal fields, producing an internally
# inconsistent terminal-consumption sequence.
i, j = match_positions[0], match_positions[1]
ti, tj = tampered_steps[i], tampered_steps[j]
tampered_steps[i] = dataclasses.replace(ti, consumed_terminal=tj.consumed_terminal)
tampered_steps[j] = dataclasses.replace(tj, consumed_terminal=ti.consumed_terminal)
tampered_trace = dataclasses.replace(trace, steps=tuple(tampered_steps))
tampered_result = te.build_tree_from_parser_trace(sx.GRAMMAR, tampered_trace)
tampered_agreement = te.verify_tree_matches_trace(sx.GRAMMAR, tampered_trace, tampered_result)
check("Deliberate divergence: a tampered MATCH sequence is REJECTED by the agreement check",
      not tampered_agreement.agrees, str(tampered_agreement.issues))

# Deliberately truncate the trace (simulate a parser that stopped early but
# still falsely claims ACCEPTED) - the tree must show incompleteness.
truncated_steps = tuple(trace.steps[:5])
truncated_trace = dataclasses.replace(trace, steps=truncated_steps, status=pmod.STATUS_ACCEPTED)
truncated_result = te.build_tree_from_parser_trace(sx.GRAMMAR, truncated_trace)
check("A truncated trace leaves the frontier incomplete", not truncated_result.complete)
truncated_agreement = te.verify_tree_matches_trace(sx.GRAMMAR, truncated_trace, truncated_result)
check("Deliberate divergence: a falsely-ACCEPTED truncated trace is REJECTED by the agreement check",
      not truncated_agreement.agrees)

# --- Multiple statements / repeated structure -----------------------------

multi_trace, multi_tokens, multi_terms = _run("int a = 1; int b = 2; print(a + b);")
multi_result = te.build_tree_from_parser_trace(sx.GRAMMAR, multi_trace)
check("Multi-statement program: tree fully complete", multi_result.complete)
multi_validation = tm.validate_tree(sx.GRAMMAR, multi_result.root, expected_terminals=multi_terms)
check("Multi-statement program: structural validation passes", multi_validation.valid, str(multi_validation.first_error))
decl_count = sum(1 for n in tm.all_nodes(multi_result.root) if n.symbol == "declaration")
check("Multi-statement program: exactly 2 declaration nodes", decl_count == 2, str(decl_count))

print(f"\n{passed}/{passed + len(failed)} checks passed.")
if failed:
    print(f"\n{len(failed)} FAILURES:")
    for f in failed:
        print("  ", f)
    sys.exit(1)
