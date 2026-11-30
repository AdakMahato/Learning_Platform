"""Compiler Construction Arc 5's parser -> parse-tree bridge (Part 11 of
the spec): the parse tree is built by REPLAYING a real, already-executed
`cc_arc5_parser_model.ParserTrace`'s own recorded steps in order - never by
independently deriving an "expected" tree and merely checking it happens
to agree with the parser's output.

Reuses Arc 3's existing `TreeNode`/`make_leaf` (Mission 3.3+) rather than
reinventing a second tree representation (Part 11's explicit instruction:
"do not reinvent Arc 3's tree model unnecessarily"). Node IDs come from
Arc 3's own existing shared counter (`cc_arc3_tree_model.make_leaf`) -
Arc 5 never introduces a second `itertools.count()` (Part 12's hard
requirement); the counter's monotonic-across-reruns behavior is handled
the same way Arc 3's own UI already handles it: a tree is built ONCE per
parser run and cached in instance-scoped session state, never rebuilt
fresh on every Streamlit rerun.

The frontier here mirrors `cc_arc5_parser_model.run_parser`'s REAL stack
exactly (same reversed-RHS-push convention, same top-of-stack processing
order) - so a nonterminal is always expanded/matched at the position that
provably corresponds to the parser's own top-of-stack at that step, never
inferred separately.
"""

from __future__ import annotations

from dataclasses import dataclass

from components.compiler_construction.cc_arc3_grammar_model import Grammar
from components.compiler_construction import cc_arc3_tree_model as tm
from components.compiler_construction.cc_arc5_parser_model import ParserTrace, ACTION_EXPAND, ACTION_EPSILON, ACTION_MATCH


def _new_placeholder(symbol: str, grammar: Grammar) -> tm.TreeNode:
    """A fresh, correctly-classified placeholder node, reusing Arc 3's own
    node-id counter (never a second one)."""
    node = tm.make_leaf(symbol)
    node.is_terminal = grammar.is_terminal(symbol)
    return node


@dataclass(frozen=True)
class TreeExecutionResult:
    root: tm.TreeNode
    complete: bool                 # True iff the frontier was fully consumed (successful run)
    frontier_remaining: tuple[str, ...]  # symbols never reached (only non-empty on a failed/partial trace)


def build_tree_from_parser_trace(grammar: Grammar, trace: ParserTrace, start_symbol: str | None = None) -> TreeExecutionResult:
    """Replay `trace.steps` in order, maintaining a node-frontier that is
    the tree-node analogue of the parser's own real stack (Part 11's exact
    "expansion -> create/activate node -> push child expectations ->
    terminal match -> complete leaf" pipeline). Works for a partial
    (failed/step-limited) trace too - `complete` reports whether every
    frontier symbol was actually reached before the trace ended."""
    ss = start_symbol or grammar.start_symbol
    root = _new_placeholder(ss, grammar)
    frontier: list[tm.TreeNode] = [root]

    for step in trace.steps:
        if not frontier:
            break
        if step.action in (ACTION_EXPAND, ACTION_EPSILON):
            node = frontier.pop()
            production = step.selected_production
            children = [_new_placeholder(sym, grammar) for sym in production.rhs]
            node.is_terminal = False
            node.production = production
            node.children = tuple(children)
            for c in children:
                c.parent = node
            for c in reversed(children):
                frontier.append(c)
        elif step.action == ACTION_MATCH:
            leaf = frontier.pop()
            leaf.token = step.consumed_token
        # ACCEPT/ERROR: no tree mutation - the frontier's final state IS the evidence.

    remaining = tuple(n.symbol for n in reversed(frontier))
    return TreeExecutionResult(root=root, complete=(len(frontier) == 0), frontier_remaining=remaining)


# ---------------------------------------------------------------------------
# Parser/tree agreement verification (Part 8.8 / 44) - detects a DELIBERATE
# divergence rather than assuming agreement.
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class TreeAgreementReport:
    agrees: bool
    issues: tuple[str, ...]


def verify_tree_matches_trace(grammar: Grammar, trace: ParserTrace, result: TreeExecutionResult) -> TreeAgreementReport:
    """Independently re-checks that the built tree's terminal yield equals
    the SEQUENCE OF TERMINALS ACTUALLY CONSUMED BY MATCH STEPS in the real
    trace (not the full `trace.terminals` input, which could exceed what
    was consumed on a failed run) - Part 44's "add a deliberate mismatch
    test" companion: a validator that REJECTS a tree built from a
    tampered/inconsistent step sequence."""
    issues: list[str] = []
    if not trace.accepted:
        if result.complete:
            issues.append("Trace did not reach ACCEPT, but the tree frontier reports fully consumed - inconsistent.")
        return TreeAgreementReport(agrees=not issues, issues=tuple(issues))
    if not result.complete:
        issues.append("Trace ACCEPTED, but the tree frontier still has unreached symbols - parser/tree diverge.")
    matched_terminals = tuple(s.consumed_terminal for s in trace.steps if s.action == ACTION_MATCH)
    tree_yield = tm.yield_symbols(result.root)
    if tree_yield != matched_terminals:
        issues.append(
            f"Tree's terminal yield {tree_yield} does not match the parser's actual MATCH sequence {matched_terminals}."
        )
    validation = tm.validate_tree(grammar, result.root)
    if not validation.valid:
        issues.append(f"Tree structural validation failed: {validation.first_error}")
    return TreeAgreementReport(agrees=not issues, issues=tuple(issues))
