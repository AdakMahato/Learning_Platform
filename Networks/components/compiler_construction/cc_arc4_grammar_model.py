"""Compiler Construction Arc 4's grammar layer: consumes Arc 3's real,
persisted syntax contract as the ONLY source of ForgeLang grammar truth.

Source-of-truth chain (Part 4 of the spec):

    language_contract (Arc 1)
        -> lexical_spec (Arc 2)
            -> syntax_contract (Arc 3, cc_arc3_grammar_model.FORGELANG_GRAMMAR)
                -> parser_prediction_spec (Arc 4, this module + the other
                   cc_arc4_* engines)

`PARSER_READY_GRAMMAR` below is NOT a second, competing definition of
ForgeLang - it *is* `cc_arc3_grammar_model.FORGELANG_GRAMMAR` (the same
object), re-exported under an Arc-4-meaningful name because Arc 4 asks a
new question of the same structure: "is this grammar already suitable for
one-token prediction, and if not, what transformation makes it so?" For
ForgeLang specifically the answer is "yes, already" (no left recursion, no
shared prefixes between a nonterminal's alternatives) - that fact is itself
something the learner verifies computationally in CC-4.5/4.6, never
asserted here.

Every OTHER grammar in this module (toy nullable-chain grammar, FOLLOW
worked example, prediction worked example, the deliberately conflicting
statement-alternative grammar, the direct/indirect left-recursion
examples, and the CC-4.8.9 transfer grammar) is an explicitly-labeled
BOUNDED TEACHING FIXTURE - never presented as ForgeLang, never used to
silently redefine ForgeLang's real grammar (Part 4's explicit instruction).
"""

from __future__ import annotations

from components.compiler_construction.cc_arc3_grammar_model import (
    EPSILON,
    Grammar,
    Production,
    FORGELANG_GRAMMAR,
    FORGELANG_TERMINALS,
    FORGELANG_NONTERMINALS_LEARNER_FACING,
    DERIVED_HELPER_NONTERMINALS,
)

# EOF is a PARSER-LEVEL sentinel, never a real ForgeLang source token (Part
# 6's explicit instruction) - it is added to FOLLOW(start_symbol) and to
# the predictive table's column set, but it is never in FORGELANG_TERMINALS
# and terminal_for_token() never produces it.
EOF = "EOF"

# The parser-ready grammar Arc 4 reasons about IS Arc 3's canonical
# normalized grammar - re-exported, not redefined.
PARSER_READY_GRAMMAR: Grammar = FORGELANG_GRAMMAR


def table_columns(grammar: Grammar) -> frozenset[str]:
    """Terminal columns for a predictive table over `grammar`: every real
    terminal the grammar declares, plus the EOF sentinel (Part 9: FOLLOW of
    the start symbol contains EOF, so the table must have a column for it)."""
    return grammar.terminals | {EOF}


# ---------------------------------------------------------------------------
# CC-4.1: toy grammars for the "can one token decide?" investigation
# ---------------------------------------------------------------------------

# 4.1.8 / 4.8: two productions sharing a lookahead - a FIRST/FIRST conflict
# the learner discovers BEFORE the term "FIRST" is introduced.
TWO_DOORS_GRAMMAR = Grammar(
    terminals=frozenset({"IDENTIFIER", "DOOR_X", "DOOR_Y"}),
    nonterminals=frozenset({"A"}),
    productions=(
        Production("A", ("IDENTIFIER", "DOOR_X")),
        Production("A", ("IDENTIFIER", "DOOR_Y")),
    ),
    start_symbol="A",
)


# ---------------------------------------------------------------------------
# CC-4.2/4.3/4.7 worked-example fixtures (Parts 45/46/48 of the spec) -
# small, hand-designed, never confused with ForgeLang.
# ---------------------------------------------------------------------------

# Part 45/46: A -> B C D, with B and C nullable, D not - the canonical
# "multiple nullable symbols" FIRST/nullable worked example.
NULLABLE_CHAIN_GRAMMAR = Grammar(
    terminals=frozenset({"b", "c", "d"}),
    nonterminals=frozenset({"A", "B", "C", "D"}),
    productions=(
        Production("A", ("B", "C", "D")),
        Production("B", ()),
        Production("B", ("b",)),
        Production("C", ()),
        Production("C", ("c",)),
        Production("D", ("d",)),
    ),
    start_symbol="A",
)

# Part 46: indirect nullability through a chain, A -> B C, B -> ε, C -> D,
# D -> ε (all four symbols nullable, none of them directly obviously so
# except B and D).
INDIRECT_NULLABLE_GRAMMAR = Grammar(
    terminals=frozenset(),
    nonterminals=frozenset({"A", "B", "C", "D"}),
    productions=(
        Production("A", ("B", "C")),
        Production("B", ()),
        Production("C", ("D",)),
        Production("D", ()),
    ),
    start_symbol="A",
)

# Part 6/47: S -> A B, B -> c | ε - the canonical worked FOLLOW example.
FOLLOW_WORKED_GRAMMAR = Grammar(
    terminals=frozenset({"a", "c"}),
    nonterminals=frozenset({"S", "A", "B"}),
    productions=(
        Production("S", ("A", "B")),
        Production("A", ("a",)),
        Production("B", ("c",)),
        Production("B", ()),
    ),
    start_symbol="S",
)

# Part 48: A -> B C, B -> b | ε, C -> c - the canonical worked prediction
# example (non-ε branch only; the ε-prediction worked example reuses
# ForgeLang's own expression_tail, see Part 51).
PREDICTION_WORKED_GRAMMAR = Grammar(
    terminals=frozenset({"b", "c"}),
    nonterminals=frozenset({"A", "B", "C"}),
    productions=(
        Production("A", ("B", "C")),
        Production("B", ()),
        Production("B", ("b",)),
        Production("C", ("c",)),
    ),
    start_symbol="A",
)


# ---------------------------------------------------------------------------
# CC-4.5 fixtures: FIRST/FIRST conflict, left factoring, direct + indirect
# left recursion (Parts 49/50/4.5.10) - all explicitly-labeled hypotheticals,
# never a change to canonical ForgeLang (Part 4.5.2's explicit instruction).
# ---------------------------------------------------------------------------

# Part 49: A -> id x | id y - the canonical FIRST/FIRST conflict + left
# factoring worked example.
ID_CONFLICT_GRAMMAR = Grammar(
    terminals=frozenset({"ID", "X", "Y"}),
    nonterminals=frozenset({"A"}),
    productions=(
        Production("A", ("ID", "X")),
        Production("A", ("ID", "Y")),
    ),
    start_symbol="A",
)

# 4.5.2: a controlled hypothetical "what if ForgeLang's statement grammar
# had this shape instead" - explicitly NOT canonical ForgeLang. Reuses the
# real IDENTIFIER/LPAREN/ASSIGN terminals because it is illustrating a
# design mistake ForgeLang's actual grammar avoids, not a fictional
# language with fictional tokens.
HYPOTHETICAL_STATEMENT_GRAMMAR = Grammar(
    terminals=frozenset({"IDENTIFIER", "LPAREN", "RPAREN", "ASSIGN"}),
    nonterminals=frozenset({"statement_v2", "action", "assignment_v2"}),
    productions=(
        Production("statement_v2", ("action",)),
        Production("statement_v2", ("assignment_v2",)),
        Production("action", ("IDENTIFIER", "LPAREN", "RPAREN")),
        Production("assignment_v2", ("IDENTIFIER", "ASSIGN")),
    ),
    start_symbol="statement_v2",
)

# Part 50: E -> E PLUS T | T - the canonical direct left-recursion example.
# Reuses the real PLUS terminal deliberately (this is exactly the shape
# ForgeLang's expression grammar would have had WITHOUT the expression_tail
# right-recursive rewrite Arc 3 already used).
LEFT_RECURSIVE_EXPR_GRAMMAR = Grammar(
    terminals=frozenset({"PLUS", "IDENTIFIER"}),
    nonterminals=frozenset({"E", "T"}),
    productions=(
        Production("E", ("E", "PLUS", "T")),
        Production("E", ("T",)),
        Production("T", ("IDENTIFIER",)),
    ),
    start_symbol="E",
)

# 4.5.10: A -> B a, B -> A b - the canonical indirect left-recursion example.
INDIRECT_LEFT_RECURSIVE_GRAMMAR = Grammar(
    terminals=frozenset({"a", "b"}),
    nonterminals=frozenset({"A", "B"}),
    productions=(
        Production("A", ("B", "a")),
        Production("B", ("A", "b")),
    ),
    start_symbol="A",
)


# ---------------------------------------------------------------------------
# CC-4.8.9: the transfer grammar - an unfamiliar miniature language, NOT
# ForgeLang, used to test whether the learner can transfer left-factoring
# skill to a grammar they have never seen.
# ---------------------------------------------------------------------------

TRANSFER_GRAMMAR = Grammar(
    terminals=frozenset({"SET", "SHOW", "IDENTIFIER", "ASSIGN", "LPAREN", "RPAREN", "VALUE"}),
    nonterminals=frozenset({"command", "value"}),
    productions=(
        Production("command", ("SET", "IDENTIFIER", "ASSIGN", "value")),
        Production("command", ("SHOW", "IDENTIFIER")),
        Production("command", ("SET", "IDENTIFIER", "LPAREN", "value", "RPAREN")),
        Production("value", ("VALUE",)),
    ),
    start_symbol="command",
)
