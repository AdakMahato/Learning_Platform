"""Compiler Construction Arc 3's parse-tree (CST) model (Missions 3.3-3.6).

A tree is built FROM a derivation (Mission 3.4.1: "Render a tree from the
completed derivation") - the same `DerivationTrace` object the learner
produces by choosing productions in Mission 3.3, or that `bounded_derive`
produces as bounded oracle/fixture plumbing (never exposed as "the
parser"). Real Arc 2 tokens are attached to terminal leaves afterward, so
every leaf carries a genuine source span - never an invented one.
"""

from __future__ import annotations

import itertools
from dataclasses import dataclass, field
from typing import Any

from components.compiler_construction.cc_arc3_grammar_model import EPSILON, Grammar, Production
from components.compiler_construction.cc_arc3_derivation_model import DerivationTrace

_id_counter = itertools.count(1)


@dataclass
class TreeNode:
    node_id: int
    symbol: str
    is_terminal: bool
    children: tuple["TreeNode", ...] = ()
    production: Production | None = None   # the production that expanded this node (None for leaves/unexpanded)
    token: Any | None = None               # the real Arc 2 Token, for terminal leaves only
    parent: "TreeNode | None" = field(default=None, repr=False)


def _new_node(symbol: str, is_terminal: bool) -> TreeNode:
    return TreeNode(node_id=next(_id_counter), symbol=symbol, is_terminal=is_terminal)


def make_leaf(symbol: str, token: Any | None = None) -> TreeNode:
    node = _new_node(symbol, is_terminal=True)
    node.token = token
    return node


def make_internal(symbol: str, production: Production, children: list[TreeNode]) -> TreeNode:
    node = _new_node(symbol, is_terminal=False)
    node.production = production
    node.children = tuple(children)
    for c in node.children:
        c.parent = node
    return node


def build_tree_from_derivation(grammar: Grammar, trace: DerivationTrace) -> TreeNode:
    """Standard "derivation -> tree" construction (Mission 3.4.1): start
    with one root node for the start symbol, and replay each derivation
    step by replacing the expanded symbol's node with a fresh internal
    node whose children are new nodes for that production's right-hand
    side. Node identity is tracked via a parallel "frontier" list mirroring
    the sentential form at every step."""
    root = _new_node(trace.start_form[0], is_terminal=grammar.is_terminal(trace.start_form[0]))
    frontier: list[TreeNode] = [root]
    for step in trace.steps:
        target = frontier[step.position]
        children = [_new_node(sym, is_terminal=grammar.is_terminal(sym)) for sym in step.production.rhs]
        target.production = step.production
        target.is_terminal = False
        target.children = tuple(children)
        for c in children:
            c.parent = target
        frontier = frontier[:step.position] + children + frontier[step.position + 1:]
    return root


def yield_of(node: TreeNode) -> tuple[TreeNode, ...]:
    """Terminal leaves, left to right."""
    if node.is_terminal:
        return (node,)
    result: list[TreeNode] = []
    for c in node.children:
        result.extend(yield_of(c))
    return tuple(result)


def yield_symbols(node: TreeNode) -> tuple[str, ...]:
    return tuple(n.symbol for n in yield_of(node))


def attach_tokens(node: TreeNode, tokens: tuple[Any, ...]) -> None:
    """Attach real Arc 2 tokens to terminal leaves, left to right. The
    caller is responsible for having already confirmed the tree's terminal
    yield matches `tokens`' terminal-symbol sequence exactly."""
    leaves = yield_of(node)
    for leaf, tok in zip(leaves, tokens):
        leaf.token = tok


def all_nodes(node: TreeNode) -> list[TreeNode]:
    result = [node]
    for c in node.children:
        result.extend(all_nodes(c))
    return result


def find_node(root: TreeNode, node_id: int) -> TreeNode | None:
    for n in all_nodes(root):
        if n.node_id == node_id:
            return n
    return None


def ancestor_path(node: TreeNode) -> list[TreeNode]:
    """Root-to-node path, inclusive."""
    path = [node]
    cur = node
    while cur.parent is not None:
        cur = cur.parent
        path.append(cur)
    return list(reversed(path))


def node_span(node: TreeNode) -> tuple[int, int] | None:
    """(start_index, end_index) covering this node's whole subtree, read
    from the real tokens attached to its terminal leaves - None if no
    leaf under this node has a token attached yet."""
    leaves = [n for n in yield_of(node) if n.token is not None]
    if not leaves:
        return None
    return (leaves[0].token.start.index, leaves[-1].token.end.index)


@dataclass(frozen=True)
class TreeValidation:
    valid: bool
    first_error: str | None = None
    evidence: str | None = None


def validate_tree(grammar: Grammar, root: TreeNode, expected_terminals: tuple[str, ...] | None = None) -> TreeValidation:
    """The Grammar Debugger's real check (Part 33/42): root is the start
    symbol, every internal node's children symbols match a REAL production
    of that node's symbol (in order, exact count), and the terminal yield
    matches the expected token sequence when one is supplied. Reports the
    first concrete mismatch as evidence, never just True/False."""
    if root.symbol != grammar.start_symbol:
        return TreeValidation(False, f"The root is '{root.symbol}', but the grammar's start symbol is '{grammar.start_symbol}'.")
    for node in all_nodes(root):
        if node.is_terminal:
            if not grammar.is_terminal(node.symbol):
                return TreeValidation(False, f"'{node.symbol}' is used as a leaf, but it is not a declared terminal.")
            continue
        if not grammar.is_nonterminal(node.symbol):
            return TreeValidation(False, f"'{node.symbol}' is used as an internal node, but it is not a declared nonterminal.")
        child_symbols = tuple(c.symbol for c in node.children)
        candidates = grammar.productions_for(node.symbol)
        if not candidates:
            return TreeValidation(False, f"Nonterminal '{node.symbol}' has no productions at all.")
        if not any(p.rhs == child_symbols for p in candidates):
            expected_options = " | ".join(p.rhs_display() for p in candidates)
            return TreeValidation(
                False,
                f"At node '{node.symbol}', the supplied children are: {' '.join(child_symbols) or EPSILON} "
                f"- but '{node.symbol}' only has these real productions: {expected_options}.",
                evidence=f"node_id={node.node_id}",
            )
    if expected_terminals is not None:
        actual = yield_symbols(root)
        if actual != expected_terminals:
            first_mismatch = next((i for i, (a, b) in enumerate(zip(actual, expected_terminals)) if a != b), min(len(actual), len(expected_terminals)))
            return TreeValidation(
                False,
                f"The tree's terminal yield is {' '.join(actual)}, but the expected token sequence is "
                f"{' '.join(expected_terminals)} - they first differ at position {first_mismatch}.",
            )
    return TreeValidation(True)


def diff_children(node_symbol: str, supplied: tuple[str, ...], grammar: Grammar) -> str:
    """A precise Grammar-Debugger-style explanation for one broken node,
    reusable outside full-tree validation (Mission 3.6.2/3.8.2)."""
    candidates = grammar.productions_for(node_symbol)
    if any(p.rhs == supplied for p in candidates):
        return f"'{node_symbol} -> {' '.join(supplied) or EPSILON}' is valid."
    options = " | ".join(p.rhs_display() for p in candidates)
    first_mismatch = None
    for p in candidates:
        for i, (a, b) in enumerate(zip(supplied, p.rhs)):
            if a != b:
                first_mismatch = i
                break
    detail = f" The first mismatch occurs at child {first_mismatch}." if first_mismatch is not None else ""
    return (
        f"At node {node_symbol}, the supplied children are: {' '.join(supplied) or EPSILON} "
        f"but a real production requires one of: {options}.{detail}"
    )
