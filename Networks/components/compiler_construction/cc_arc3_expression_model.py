"""Compiler Construction Arc 3's ambiguity/precedence/associativity
fixtures (Mission 3.5 "Expression Wars").

Per Part 22 of the spec, ambiguity is taught through explicit, independently
hand-specified competing trees - never a general ambiguity-detection
algorithm (that is undecidable in general and out of this course's scope).
Both trees below are built as REAL `TreeNode` objects against the
deliberately ambiguous flat grammar (`cc_arc3_grammar_model.AMBIGUOUS_EXPRESSION_GRAMMAR`)
and pass the same `validate_tree` check every other Arc 3 tree does - so
"both are structurally legal" is verified fact, not narrated fiction.
"""

from __future__ import annotations

from dataclasses import dataclass

from components.compiler_construction import cc_arc3_grammar_model as gm
from components.compiler_construction import cc_arc3_tree_model as tm

_G = gm.AMBIGUOUS_EXPRESSION_GRAMMAR


def _binary(op_symbol: str, left: tm.TreeNode, op_leaf: tm.TreeNode, right: tm.TreeNode) -> tm.TreeNode:
    prod = gm.Production("expression", ("expression", op_symbol, "expression"))
    return tm.make_internal("expression", prod, [left, op_leaf, right])


def _atom(symbol: str) -> tm.TreeNode:
    prod = gm.Production("expression", (symbol,))
    leaf = tm.make_leaf(symbol)
    return tm.make_internal("expression", prod, [leaf])


def tree_signature(node: tm.TreeNode) -> tuple:
    """A comparison-friendly nested-tuple shape (mirrors Arc 2's
    `ast_shape()` pattern) - two trees are "the same structure" iff their
    signatures are equal."""
    if node.is_terminal:
        return (node.symbol,)
    return (node.symbol, tuple(tree_signature(c) for c in node.children))


@dataclass(frozen=True)
class AmbiguousWitness:
    token_sequence: tuple[str, ...]
    tree_a: tm.TreeNode
    tree_b: tm.TreeNode
    tree_a_label: str
    tree_b_label: str


def build_xyz_ambiguous_witness() -> AmbiguousWitness:
    """`x + y * z` under the flat ambiguous grammar: Tree A groups as
    `(x + y) * z`, Tree B groups as `x + (y * z)`. Both are genuine parse
    trees of the SAME token sequence under the SAME grammar."""
    x, y, z = _atom("IDENTIFIER"), _atom("IDENTIFIER"), _atom("IDENTIFIER")
    tree_a = _binary("STAR", _binary("PLUS", x, tm.make_leaf("PLUS"), y), tm.make_leaf("STAR"), z)
    x2, y2, z2 = _atom("IDENTIFIER"), _atom("IDENTIFIER"), _atom("IDENTIFIER")
    tree_b = _binary("PLUS", x2, tm.make_leaf("PLUS"), _binary("STAR", y2, tm.make_leaf("STAR"), z2))
    tokens = ("IDENTIFIER", "PLUS", "IDENTIFIER", "STAR", "IDENTIFIER")
    return AmbiguousWitness(tokens, tree_a, tree_b, "(x + y) * z", "x + (y * z)")


def build_xyz_subtract_witness() -> AmbiguousWitness:
    """`x - y - z`: left-associated `(x - y) - z` versus right-associated
    `x - (y - z)` - same tokens, same (ambiguous) grammar, different trees."""
    x, y, z = _atom("IDENTIFIER"), _atom("IDENTIFIER"), _atom("IDENTIFIER")
    left_assoc = _binary("MINUS", _binary("MINUS", x, tm.make_leaf("MINUS"), y), tm.make_leaf("MINUS"), z)
    x2, y2, z2 = _atom("IDENTIFIER"), _atom("IDENTIFIER"), _atom("IDENTIFIER")
    right_assoc = _binary("MINUS", x2, tm.make_leaf("MINUS"), _binary("MINUS", y2, tm.make_leaf("MINUS"), z2))
    tokens = ("IDENTIFIER", "MINUS", "IDENTIFIER", "MINUS", "IDENTIFIER")
    return AmbiguousWitness(tokens, left_assoc, right_assoc, "(x - y) - z", "x - (y - z)")


def verify_ambiguous_witness(witness: AmbiguousWitness) -> dict:
    """Real verification (never assumed): both trees valid under the
    grammar, both yield the same token sequence, and the two structures
    differ. This is exactly the definition in Part 43: "a grammar is
    ambiguous if some token sequence it generates has more than one
    distinct parse tree" - demonstrated with one concrete witness."""
    v_a = tm.validate_tree(_G, witness.tree_a, witness.token_sequence)
    v_b = tm.validate_tree(_G, witness.tree_b, witness.token_sequence)
    same_yield = tm.yield_symbols(witness.tree_a) == tm.yield_symbols(witness.tree_b) == witness.token_sequence
    different_structure = tree_signature(witness.tree_a) != tree_signature(witness.tree_b)
    return {
        "tree_a_valid": v_a.valid, "tree_a_error": v_a.first_error,
        "tree_b_valid": v_b.valid, "tree_b_error": v_b.first_error,
        "same_yield": same_yield,
        "different_structure": different_structure,
        "is_ambiguous_witness": v_a.valid and v_b.valid and same_yield and different_structure,
    }


def real_forgelang_precedence_tree(token_sequence: tuple[str, ...]) -> tm.TreeNode:
    """Build the ONE real tree ForgeLang's actual (unambiguous, layered)
    grammar produces for a token sequence - used to contrast against the
    ambiguous-grammar witnesses above (Mission 3.5.8/3.5.9)."""
    from components.compiler_construction import cc_arc3_derivation_model as dm
    trace = dm.bounded_derive(gm.FORGELANG_GRAMMAR, token_sequence, start_symbol="expression")
    if trace is None:
        raise ValueError(f"'{' '.join(token_sequence)}' is not derivable from ForgeLang's real expression grammar.")
    return tm.build_tree_from_derivation(gm.FORGELANG_GRAMMAR, trace)
