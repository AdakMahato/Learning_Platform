"""Compiler Construction Arc 7's ForgeLang V1 language layer.

CANONICAL vs DERIVED (the discipline every earlier arc uses):

    V0 language contract (Arc 1/2/3 - FROZEN, never mutated here)
    + V1 extension delta   (`V1_EXTENSION_DELTA`, this module)
    = materialized V1 view (`materialize_v1_contract`, derived on demand)

V1 reuses - never duplicates - the frozen frontend machinery:

  * lexer:   Arc 2's `LexRule`/`compile_rules`/`tokenize` run over
             `V0 rule specs + V1 delta specs` (the V0 spec tuple is imported,
             not copied).
  * grammar: a V1 `Grammar` object fed through Arc 4's real
             `full_pipeline` (nullable -> FIRST -> FOLLOW -> prediction sets
             -> table); LL(1)-ness is COMPUTED, never asserted.
  * parser:  Arc 5's real `run_parser` over that table, then Arc 5's own
             trace -> tree replay, then the V1 CST -> AST transform.
  * failure: parser-level failure is routed to Arc 6's real
             `capture_failure` / `build_diagnostic` (grammar/table are
             parameters there), never a second diagnostic system.

Nothing in the V0 modules is edited; V0 programs still go through the V0
pipeline unchanged (`cc_arc7_language_tests.py` re-verifies this).
"""

from __future__ import annotations

import copy
from dataclasses import dataclass
from functools import lru_cache
from typing import Any

from components.compiler_construction import cc_arc2_lexer_model as lx
from components.compiler_construction import cc_arc3_grammar_model as gm3
from components.compiler_construction import cc_arc4_syntax_model as sx4
from components.compiler_construction import cc_arc5_parser_model as pmod
from components.compiler_construction import cc_arc5_tree_execution as tx
from components.compiler_construction import cc_arc6_diagnostic_model as dm6
from components.compiler_construction import cc_arc7_ast_v1 as ast1
from components.compiler_construction.cc_arc3_grammar_model import Grammar, Production

LANGUAGE_VERSION_V0 = "FL-0"
LANGUAGE_VERSION_V1 = "FL-1"

# ---------------------------------------------------------------------------
# V1 extension delta (CANONICAL) - exactly what V1 adds to V0.
# ---------------------------------------------------------------------------

V1_NEW_KEYWORDS: tuple[str, ...] = ("bool", "true", "false", "if", "else")
V1_NEW_OPERATORS: tuple[str, ...] = ("==", "!=", "<", "<=", ">", ">=", "&&", "||", "!")
V1_NEW_DELIMITERS: tuple[str, ...] = ("{", "}")

# (rule name, category, regex pattern, action, priority) - Arc 2's own spec shape.
V1_EXTENSION_RULE_SPECS: tuple[tuple[str, str, str, str, int], ...] = (
    ("KEYWORD_BOOL", "KEYWORD", "bool", lx.ACTION_EMIT, 0),
    ("KEYWORD_TRUE", "KEYWORD", "true", lx.ACTION_EMIT, 0),
    ("KEYWORD_FALSE", "KEYWORD", "false", lx.ACTION_EMIT, 0),
    ("KEYWORD_IF", "KEYWORD", "if", lx.ACTION_EMIT, 0),
    ("KEYWORD_ELSE", "KEYWORD", "else", lx.ACTION_EMIT, 0),
    ("EQ", "OPERATOR", "==", lx.ACTION_EMIT, 0),
    ("NE", "OPERATOR", "!=", lx.ACTION_EMIT, 0),
    ("LE", "OPERATOR", "<=", lx.ACTION_EMIT, 0),
    ("GE", "OPERATOR", ">=", lx.ACTION_EMIT, 0),
    ("LT", "OPERATOR", "<", lx.ACTION_EMIT, 0),
    ("GT", "OPERATOR", ">", lx.ACTION_EMIT, 0),
    ("AND", "OPERATOR", "&&", lx.ACTION_EMIT, 0),
    ("OR", "OPERATOR", r"\|\|", lx.ACTION_EMIT, 0),
    ("NOT", "OPERATOR", "!", lx.ACTION_EMIT, 0),
    ("LBRACE", "DELIMITER", "{", lx.ACTION_EMIT, 0),
    ("RBRACE", "DELIMITER", "}", lx.ACTION_EMIT, 0),
)

V1_TYPE_KEYWORDS: tuple[str, ...] = ("int", "bool")

V1_EXTENSION_DELTA: dict[str, Any] = {
    "version": LANGUAGE_VERSION_V1,
    "extends": LANGUAGE_VERSION_V0,
    "keywords": list(V1_NEW_KEYWORDS),
    "operators": list(V1_NEW_OPERATORS),
    "delimiters": list(V1_NEW_DELIMITERS),
    "types": list(V1_TYPE_KEYWORDS),
    "statements": ["if", "if-else", "block", "typed declaration"],
}


def materialize_v1_contract(v0_contract: dict[str, Any] | None) -> dict[str, Any]:
    """Derived view: V0 contract + V1 delta. Returns a NEW dict; the V0
    contract passed in is never modified (Part 6/7's core requirement)."""
    base = copy.deepcopy(v0_contract or {})
    for key in ("keywords", "operators", "delimiters"):
        merged = list(base.get(key) or [])
        for item in V1_EXTENSION_DELTA[key]:
            if item not in merged:
                merged.append(item)
        base[key] = merged
    base["types"] = list(V1_TYPE_KEYWORDS)
    base["language_version"] = LANGUAGE_VERSION_V1
    base["extends"] = LANGUAGE_VERSION_V0
    return base


# ---------------------------------------------------------------------------
# Lexer: V0 specs (imported) + V1 delta
# ---------------------------------------------------------------------------


def build_v1_rules() -> tuple[lx.LexRule, ...]:
    return tuple(lx.LexRule(*spec) for spec in (*lx.FORGELANG_RULE_SPECS, *V1_EXTENSION_RULE_SPECS))


@lru_cache(maxsize=1)
def _compiled_v1_rules():
    return lx.compile_rules(build_v1_rules())


@lru_cache(maxsize=512)
def tokenize_v1(source: str) -> lx.LexResult:
    return lx.tokenize(source, _compiled_v1_rules())


_KEYWORD_TERMINALS = {"int": "INT", "bool": "BOOL", "print": "PRINT", "true": "TRUE", "false": "FALSE", "if": "IF", "else": "ELSE"}
_OPERATOR_TERMINALS = {
    "+": "PLUS", "-": "MINUS", "*": "STAR", "/": "SLASH", "=": "ASSIGN",
    "==": "EQ", "!=": "NE", "<": "LT", "<=": "LE", ">": "GT", ">=": "GE",
    "&&": "AND", "||": "OR", "!": "NOT",
}
_DELIMITER_TERMINALS = {"(": "LPAREN", ")": "RPAREN", ";": "SEMICOLON", "{": "LBRACE", "}": "RBRACE"}


def terminal_for_token_v1(token: Any) -> str | None:
    """V1 token -> grammar terminal. Every V0 token maps EXACTLY as in V0
    (`gm3.terminal_for_token` is consulted first); only the V1 additions
    are handled here."""
    v0 = gm3.terminal_for_token(token)
    if v0 is not None:
        return v0
    if token.category == "KEYWORD":
        return _KEYWORD_TERMINALS.get(token.lexeme)
    if token.category == "OPERATOR":
        return _OPERATOR_TERMINALS.get(token.lexeme)
    if token.category == "DELIMITER":
        return _DELIMITER_TERMINALS.get(token.lexeme)
    return None


# ---------------------------------------------------------------------------
# V1 grammar (normalized BNF; Arc 7 Part 13) + real Arc 4 derivation
# ---------------------------------------------------------------------------

V1_TERMINALS: frozenset[str] = frozenset({
    "INT", "BOOL", "PRINT", "IF", "ELSE", "TRUE", "FALSE", "IDENTIFIER", "INTEGER",
    "PLUS", "MINUS", "STAR", "SLASH", "ASSIGN", "EQ", "NE", "LT", "LE", "GT", "GE",
    "AND", "OR", "NOT", "LPAREN", "RPAREN", "LBRACE", "RBRACE", "SEMICOLON",
})


def _p(lhs: str, *rhs: str) -> Production:
    return Production(lhs, tuple(rhs))


def _tower(level: str, operand: str, ops: tuple[str, ...]) -> list[Production]:
    prods = [_p(level, operand, f"{level}_tail")]
    for op in ops:
        prods.append(_p(f"{level}_tail", op, operand, f"{level}_tail"))
    prods.append(_p(f"{level}_tail"))
    return prods


def build_v1_grammar() -> Grammar:
    productions: list[Production] = [
        _p("program", "statement_list"),
        _p("statement_list", "statement", "statement_list"),
        _p("statement_list"),
        _p("statement", "declaration"),
        _p("statement", "assignment"),
        _p("statement", "print_statement"),
        _p("statement", "if_statement"),
        _p("statement", "block"),
        _p("declaration", "type", "IDENTIFIER", "ASSIGN", "expression", "SEMICOLON"),
        _p("assignment", "IDENTIFIER", "ASSIGN", "expression", "SEMICOLON"),
        _p("print_statement", "PRINT", "LPAREN", "expression", "RPAREN", "SEMICOLON"),
        _p("if_statement", "IF", "LPAREN", "expression", "RPAREN", "block", "else_part"),
        _p("else_part", "ELSE", "block"),
        _p("else_part"),
        _p("block", "LBRACE", "statement_list", "RBRACE"),
        _p("type", "INT"),
        _p("type", "BOOL"),
        _p("expression", "logical_or"),
        *_tower("logical_or", "logical_and", ("OR",)),
        *_tower("logical_and", "equality", ("AND",)),
        *_tower("equality", "relational", ("EQ", "NE")),
        *_tower("relational", "additive", ("LT", "LE", "GT", "GE")),
        *_tower("additive", "term", ("PLUS", "MINUS")),
        *_tower("term", "factor", ("STAR", "SLASH")),
        _p("factor", "INTEGER"),
        _p("factor", "TRUE"),
        _p("factor", "FALSE"),
        _p("factor", "IDENTIFIER"),
        _p("factor", "LPAREN", "expression", "RPAREN"),
        _p("factor", "NOT", "factor"),
    ]
    nonterminals = frozenset(p.lhs for p in productions)
    return Grammar(terminals=V1_TERMINALS, nonterminals=nonterminals, productions=tuple(productions), start_symbol="program")


V1_GRAMMAR = build_v1_grammar()
V1_NULLABLE, V1_FIRST, V1_FOLLOW, V1_PREDICTION, V1_TABLE = sx4.full_pipeline(V1_GRAMMAR)


def v1_conflicts() -> list[tuple[str, str]]:
    """(nonterminal, terminal) cells the real Arc 4 table marks as
    conflicting - empty iff V1 is LL(1)."""
    from components.compiler_construction.cc_arc4_prediction_model import CELL_CONFLICT
    out = []
    for nt in sorted(V1_GRAMMAR.nonterminals):
        for term in sorted(V1_TABLE.columns):
            if V1_TABLE.cell(nt, term).status == CELL_CONFLICT:
                out.append((nt, term))
    return out


# ---------------------------------------------------------------------------
# End-to-end V1 pipeline
# ---------------------------------------------------------------------------

# Arc 5's default bound (500 steps) is sized for tiny V0 examples; V1 semantic
# programs are longer, so V1 passes its own larger - still finite - bound.
MAX_V1_PARSER_STEPS = 6000

STATUS_PARSER_ACCEPTED = "ACCEPTED"
STATUS_PARSER_REJECTED = "REJECTED"
STATUS_LEXICAL_ERROR = "LEXICAL_ERROR"


@dataclass(frozen=True)
class V1ParseResult:
    source: str
    parser_status: str                   # ACCEPTED | REJECTED | LEXICAL_ERROR
    tokens: tuple[Any, ...]
    terminals: tuple[str, ...]
    trace: pmod.ParserTrace | None
    ast: Any | None
    parser_failure: Any | None           # Arc 6 ParserFailure when the parser rejected
    parser_diagnostic: Any | None        # Arc 6 Diagnostic for that failure
    lex_errors: tuple[Any, ...]

    @property
    def ok(self) -> bool:
        return self.parser_status == STATUS_PARSER_ACCEPTED


@lru_cache(maxsize=256)
def parse_v1(source: str) -> V1ParseResult:
    """source -> V1 tokens -> real Arc 5 parse -> CST -> V1 AST. Never
    raises on malformed learner input: lexical errors and parser failures
    come back as structured statuses (Part 76)."""
    lexed = tokenize_v1(source)
    if lexed.errors:
        return V1ParseResult(source, STATUS_LEXICAL_ERROR, lexed.tokens, (), None, None, None, None, lexed.errors)
    terminals = tuple(terminal_for_token_v1(t) for t in lexed.tokens)
    if any(t is None for t in terminals):
        return V1ParseResult(source, STATUS_LEXICAL_ERROR, lexed.tokens, (), None, None, None, None, ())
    trace = pmod.run_parser(V1_GRAMMAR, V1_TABLE, terminals, tokens=lexed.tokens, max_steps=MAX_V1_PARSER_STEPS)
    if not trace.accepted:
        failure = dm6.capture_failure(trace)
        diagnostic = dm6.build_diagnostic(V1_GRAMMAR, V1_TABLE, failure) if failure is not None else None
        return V1ParseResult(source, STATUS_PARSER_REJECTED, lexed.tokens, terminals, trace, None, failure, diagnostic, ())
    tree = tx.build_tree_from_parser_trace(V1_GRAMMAR, trace)
    program = ast1.cst_to_ast(tree.root, len(source))
    return V1ParseResult(source, STATUS_PARSER_ACCEPTED, lexed.tokens, terminals, trace, program, None, None, ())
