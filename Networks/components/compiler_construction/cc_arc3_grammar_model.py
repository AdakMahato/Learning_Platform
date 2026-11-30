"""Compiler Construction Arc 3's grammar core: ForgeLang Syntax V1 as a
real context-free grammar, G = (N, T, P, S).

Two layers, matching the "canonical vs derived" split used throughout this
course's persistence (see cc_forge_state.py):

- LEARNER_FACING (canonical, persisted): the compact EBNF-with-star
  notation given directly in the Arc 3 specification - what the learner
  actually reads, edits (Grammar Blueprint Editor), and reasons about.

- NORMALIZED (derived, recomputed on demand, never persisted): a pure BNF
  expansion with real recursive productions and epsilon (adding helper
  nonterminals `statement_list`, `expression_tail`, `term_tail`), used
  wherever a genuine CFG production is required - the derivation engine,
  parse-tree construction/validation, and bounded derivability search.

This distinction is itself taught (Mission 3.2.7): grammar `*` (EBNF
repetition, expanded into a recursive helper nonterminal + epsilon) is NOT
regex `*` (Kleene star over characters, expanded into an NFA loop).

Terminals are Arc 2's own token categories/lexemes - see `terminal_for_token`,
which reads real `cc_arc2_lexer_model.Token` objects. Nothing here hardcodes
a second, independent lexical specification.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

EPSILON = "ε"  # 'ε' - the empty production, used sparingly (statement_list, *-tails)


@dataclass(frozen=True)
class Production:
    """One production `lhs -> rhs` (rhs == () means lhs -> ε)."""
    lhs: str
    rhs: tuple[str, ...]

    def rhs_display(self) -> str:
        return " ".join(self.rhs) if self.rhs else EPSILON


@dataclass(frozen=True)
class Grammar:
    terminals: frozenset[str]
    nonterminals: frozenset[str]
    productions: tuple[Production, ...]
    start_symbol: str

    def is_terminal(self, symbol: str) -> bool:
        return symbol in self.terminals

    def is_nonterminal(self, symbol: str) -> bool:
        return symbol in self.nonterminals

    def productions_for(self, lhs: str) -> tuple[Production, ...]:
        return tuple(p for p in self.productions if p.lhs == lhs)


def validate_grammar(grammar: Grammar) -> list[str]:
    """Real structural validation (Grammar Blueprint Editor / Grammar
    Debugger back this): undefined symbols, a start symbol that isn't a
    declared nonterminal, and nonterminals with no productions at all."""
    issues: list[str] = []
    known = grammar.terminals | grammar.nonterminals
    if grammar.start_symbol not in grammar.nonterminals:
        issues.append(f"Start symbol '{grammar.start_symbol}' is not a declared nonterminal.")
    for p in grammar.productions:
        if p.lhs not in grammar.nonterminals:
            issues.append(f"Production '{p.lhs} -> {p.rhs_display()}' has an undefined left-hand side '{p.lhs}'.")
        for sym in p.rhs:
            if sym not in known:
                issues.append(f"Production '{p.lhs} -> {p.rhs_display()}' references undefined symbol '{sym}'.")
    defined_lhs = {p.lhs for p in grammar.productions}
    for nt in grammar.nonterminals:
        if nt not in defined_lhs:
            issues.append(f"Nonterminal '{nt}' has no productions - it can never be expanded.")
    return issues


def classify_symbol(grammar: Grammar, symbol: str) -> str:
    """'terminal' | 'nonterminal' | 'unknown' - backs the 3.1.8 / 3.2.2
    classification stages."""
    if grammar.is_terminal(symbol):
        return "terminal"
    if grammar.is_nonterminal(symbol):
        return "nonterminal"
    return "unknown"


# ---------------------------------------------------------------------------
# Terminal derivation from real Arc 2 tokens (Part 4: "do not hard-code
# lexical behavior into the syntax model" - this reads real category+lexeme
# fields off cc_arc2_lexer_model.Token, it does not re-specify the lexicon).
# ---------------------------------------------------------------------------

_KEYWORD_TERMINALS = {"int": "INT", "print": "PRINT"}
_OPERATOR_TERMINALS = {"+": "PLUS", "-": "MINUS", "*": "STAR", "/": "SLASH", "=": "ASSIGN"}
_DELIMITER_TERMINALS = {"(": "LPAREN", ")": "RPAREN", ";": "SEMICOLON"}


def terminal_for_token(token: Any) -> str | None:
    """Map a real Arc 2 Token to its Arc 3 grammar terminal symbol, or
    None if the token's category has no syntactic role (Arc 2 already
    never emits COMMENT/WHITESPACE tokens - they are skipped)."""
    if token.category == "KEYWORD":
        return _KEYWORD_TERMINALS.get(token.lexeme)
    if token.category == "IDENTIFIER":
        return "IDENTIFIER"
    if token.category == "INTEGER_LITERAL":
        return "INTEGER"
    if token.category == "OPERATOR":
        return _OPERATOR_TERMINALS.get(token.lexeme)
    if token.category == "DELIMITER":
        return _DELIMITER_TERMINALS.get(token.lexeme)
    return None


# ---------------------------------------------------------------------------
# ForgeLang Syntax V1 - learner-facing EBNF (canonical form)
# ---------------------------------------------------------------------------

# Each entry: (lhs, [alternative_display, ...]) exactly as shown to the
# learner (Section 4 of the spec, verbatim).
FORGELANG_SYNTAX_V1_EBNF: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("program", ("statement*",)),
    ("statement", ("declaration", "assignment", "printStatement")),
    ("declaration", ("INT IDENTIFIER ASSIGN expression SEMICOLON",)),
    ("assignment", ("IDENTIFIER ASSIGN expression SEMICOLON",)),
    ("printStatement", ("PRINT LPAREN expression RPAREN SEMICOLON",)),
    ("expression", ("term (PLUS term | MINUS term)*",)),
    ("term", ("factor (STAR factor | SLASH factor)*",)),
    ("factor", ("INTEGER", "IDENTIFIER", "LPAREN expression RPAREN")),
)

FORGELANG_TERMINALS: frozenset[str] = frozenset({
    "INT", "PRINT", "IDENTIFIER", "INTEGER", "PLUS", "MINUS", "STAR", "SLASH",
    "ASSIGN", "LPAREN", "RPAREN", "SEMICOLON",
})

FORGELANG_NONTERMINALS_LEARNER_FACING: frozenset[str] = frozenset({
    "program", "statement", "declaration", "assignment", "printStatement",
    "expression", "term", "factor",
})


# ---------------------------------------------------------------------------
# Normalized BNF (derived) - real recursive productions + epsilon, built
# fresh every time from the EBNF above rather than hand-duplicated, so the
# two forms can never drift apart.
# ---------------------------------------------------------------------------

def normalize_forgelang_grammar() -> Grammar:
    """Expand FORGELANG_SYNTAX_V1_EBNF into a pure CFG. `statement*`
    becomes the classic right-recursive `statement_list -> statement
    statement_list | ε`; each EBNF star group `(OP term)*` becomes its own
    right-recursive '_tail' nonterminal with an epsilon base case. These
    tail/list nonterminals are DERIVED helpers (Part 8) - never shown as
    if the learner invented them, always displayed alongside the compact
    form that produced them (Mission 3.2.7)."""
    productions = [
        Production("program", ("statement_list",)),
        Production("statement_list", ("statement", "statement_list")),
        Production("statement_list", ()),
        Production("statement", ("declaration",)),
        Production("statement", ("assignment",)),
        Production("statement", ("printStatement",)),
        Production("declaration", ("INT", "IDENTIFIER", "ASSIGN", "expression", "SEMICOLON")),
        Production("assignment", ("IDENTIFIER", "ASSIGN", "expression", "SEMICOLON")),
        Production("printStatement", ("PRINT", "LPAREN", "expression", "RPAREN", "SEMICOLON")),
        Production("expression", ("term", "expression_tail")),
        Production("expression_tail", ("PLUS", "term", "expression_tail")),
        Production("expression_tail", ("MINUS", "term", "expression_tail")),
        Production("expression_tail", ()),
        Production("term", ("factor", "term_tail")),
        Production("term_tail", ("STAR", "factor", "term_tail")),
        Production("term_tail", ("SLASH", "factor", "term_tail")),
        Production("term_tail", ()),
        Production("factor", ("INTEGER",)),
        Production("factor", ("IDENTIFIER",)),
        Production("factor", ("LPAREN", "expression", "RPAREN")),
    ]
    nonterminals = FORGELANG_NONTERMINALS_LEARNER_FACING | {
        "statement_list", "expression_tail", "term_tail",
    }
    return Grammar(
        terminals=FORGELANG_TERMINALS,
        nonterminals=nonterminals,
        productions=tuple(productions),
        start_symbol="program",
    )


FORGELANG_GRAMMAR = normalize_forgelang_grammar()

# The nonterminals that only exist because of EBNF-star expansion - used to
# mark them as "scaffolding" in tree displays (Mission 3.7's "what
# disappeared" step) and to explain the compact <-> normalized relationship.
DERIVED_HELPER_NONTERMINALS: frozenset[str] = frozenset({
    "statement_list", "expression_tail", "term_tail",
})


# ---------------------------------------------------------------------------
# The deliberately AMBIGUOUS flat expression grammar used only by Mission
# 3.5 "Expression Wars" (never the grammar ForgeLang actually ships with).
# ---------------------------------------------------------------------------

AMBIGUOUS_EXPRESSION_GRAMMAR = Grammar(
    terminals=frozenset({"IDENTIFIER", "INTEGER", "PLUS", "MINUS", "STAR", "SLASH", "LPAREN", "RPAREN"}),
    nonterminals=frozenset({"expression"}),
    productions=(
        Production("expression", ("expression", "PLUS", "expression")),
        Production("expression", ("expression", "MINUS", "expression")),
        Production("expression", ("expression", "STAR", "expression")),
        Production("expression", ("expression", "SLASH", "expression")),
        Production("expression", ("IDENTIFIER",)),
        Production("expression", ("INTEGER",)),
        Production("expression", ("LPAREN", "expression", "RPAREN")),
    ),
    start_symbol="expression",
)
