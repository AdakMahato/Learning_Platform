"""Compiler Construction Arc 3's orchestration layer: wires Arc 2's real
lexer to the Arc 3 grammar/derivation/tree/AST models. This is the one
place "source text -> tokens -> terminals -> CST -> AST" is assembled -
every mission/Sandbox visualization calls through here rather than
re-implementing the pipeline (Part 19's optional orchestration layer).

Consumes Arc 2's existing lexer unchanged (Part 0: "Arc 2 is frozen. Do not
rebuild or redefine the lexer.") via the same `build_forgelang_rules()` /
`rules_from_contract()` entry points Arc 2 itself uses.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from components.compiler_construction import cc_arc2_lexer_model as lx
from components.compiler_construction import cc_arc3_grammar_model as gm
from components.compiler_construction import cc_arc3_derivation_model as dm
from components.compiler_construction import cc_arc3_tree_model as tm
from components.compiler_construction import cc_arc3_ast_model as am

MAX_DERIVATION_DEPTH_EXCEEDED = "Exploration limit reached. The grammar can continue expanding recursively, so the workshop stopped here to keep the example inspectable."


def _compiled_rules():
    return lx.compile_rules(lx.build_forgelang_rules())


def tokenize_syntax(source: str) -> tuple[lx.Token, ...]:
    """Real Arc 2 tokenization, filtered to the tokens that carry syntactic
    weight (Arc 2 already never emits COMMENT/WHITESPACE - they're skipped
    at the lexer level, not filtered here)."""
    result = lx.tokenize(source, _compiled_rules())
    return result.tokens


def terminals_of(tokens: tuple[lx.Token, ...]) -> tuple[str, ...]:
    out = []
    for t in tokens:
        term = gm.terminal_for_token(t)
        if term is None:
            raise ValueError(f"Token {t.category}('{t.lexeme}') has no syntactic terminal mapping.")
        out.append(term)
    return tuple(out)


@dataclass(frozen=True)
class ParseResult:
    ok: bool
    tokens: tuple[lx.Token, ...]
    tree: tm.TreeNode | None
    ast: Any | None
    error: str | None


def parse_program(source: str) -> ParseResult:
    """Full pipeline for a complete ForgeLang program (one or more
    statements): tokens -> bounded derivation from `program` -> CST with
    real tokens attached -> AST. The bounded derivation is oracle/fixture
    plumbing (Part 20) - the learner never drives this function directly;
    they drive derivation/tree construction by hand in Missions 3.2-3.4."""
    tokens = tokenize_syntax(source)
    terms = terminals_of(tokens)
    trace = dm.bounded_derive(gm.FORGELANG_GRAMMAR, terms, start_symbol="program")
    if trace is None:
        return ParseResult(False, tokens, None, None, "This token sequence cannot be derived from ForgeLang's syntax grammar (a real syntax error).")
    tree = tm.build_tree_from_derivation(gm.FORGELANG_GRAMMAR, trace)
    tm.attach_tokens(tree, tokens)
    ast = am.cst_to_ast(tree)
    return ParseResult(True, tokens, tree, ast, None)


def parse_expression(source: str) -> ParseResult:
    """Same pipeline, but for a bare expression fragment (no statement
    wrapper) - used by the expression-focused fixtures/tests (Part 51)."""
    tokens = tokenize_syntax(source)
    terms = terminals_of(tokens)
    trace = dm.bounded_derive(gm.FORGELANG_GRAMMAR, terms, start_symbol="expression")
    if trace is None:
        return ParseResult(False, tokens, None, None, "This token sequence cannot be derived from ForgeLang's expression grammar.")
    tree = tm.build_tree_from_derivation(gm.FORGELANG_GRAMMAR, trace)
    tm.attach_tokens(tree, tokens)
    ast = am.expression_to_ast(tree)
    return ParseResult(True, tokens, tree, ast, None)


# ---------------------------------------------------------------------------
# Syntax test bench (Mission 3.2.9 / 3.6.9 / Part 44)
# ---------------------------------------------------------------------------

VALID_SYNTAX_CASES: tuple[tuple[str, str], ...] = (
    ("basic declaration", "int x = 4;"),
    ("basic print", "print(x);"),
    ("multiple statements", "int x = 4; int y = 7; print(x + y);"),
    ("precedence", "print(x + 2 * 3);"),
    ("parentheses", "print((x + 2) * 3);"),
    ("nested expression", "print((x + 2) * (y - 3));"),
    ("declaration with complex initializer", "int result = (3 + 4) * 2;"),
    ("self-reference (syntactically fine)", "int x = x;"),
)

INVALID_SYNTAX_CASES: tuple[tuple[str, str], ...] = (
    ("missing parens on print", "print x;"),
    ("missing identifier", "int = 4;"),
    ("missing assign", "int x 4;"),
    ("unclosed paren", "print(x;"),
    ("missing expression", "int x = ;"),
    ("empty print", "print();"),
    ("missing semicolon", "int x = 4"),
)


def run_syntax_test_bench() -> list[dict[str, Any]]:
    results = []
    for label, source in VALID_SYNTAX_CASES:
        r = parse_program(source)
        results.append({"label": label, "source": source, "expected": "valid", "actual": "valid" if r.ok else "invalid", "correct": r.ok, "error": r.error})
    for label, source in INVALID_SYNTAX_CASES:
        r = parse_program(source)
        results.append({"label": label, "source": source, "expected": "invalid", "actual": "valid" if r.ok else "invalid", "correct": not r.ok, "error": r.error})
    return results
