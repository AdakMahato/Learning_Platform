"""Arc 5's regular-expression model: a controlled educational formalism,
not a wrapper around Python's `re` engine (spec S6-S9, S84).

Supported syntax only: literal alphabet symbols, alternation `|`,
concatenation (juxtaposition), Kleene star `*`, grouping `()`, and the two
optional reserved tokens `ε` (empty string) and `∅` (empty language).
Anything else (`+`, `?`, `.`, character classes, anchors, escaping) is a
deliberate non-feature (spec S6) and is rejected with a structural
diagnostic, never silently reinterpreted as programming-regex syntax.

Architecture, in the same "pure model, no Streamlit" spirit as
toc_dfa_model.py / toc_nfa_model.py:

    parse(text) -> Node                  (recursive-descent parser, spec S9's
                                           precedence: star > concat > union)
    matches(node, w) -> bool             (Brzozowski derivatives - a real
                                           structural evaluator, never eval())
    bounded_samples(node, alphabet, ...) (bounded Sigma* enumeration filtered
                                           by `matches`, spec S13/S65)

Nothing here calls eval()/exec() on learner input (spec S84) - a regex is
parsed into an immutable dataclass AST and every subsequent operation is
ordinary structural recursion over that AST.
"""

from __future__ import annotations

from dataclasses import dataclass
from itertools import product
from typing import Any

EPSILON = "ε"
EMPTY_SET = "∅"
_RESERVED = {"|", "*", "(", ")", EPSILON, EMPTY_SET}


# --- AST -------------------------------------------------------------------


@dataclass(frozen=True)
class Literal:
    symbol: str


@dataclass(frozen=True)
class Epsilon:
    pass


@dataclass(frozen=True)
class EmptyLanguage:
    pass


@dataclass(frozen=True)
class Union:
    left: Any
    right: Any


@dataclass(frozen=True)
class Concat:
    left: Any
    right: Any


@dataclass(frozen=True)
class Star:
    inner: Any


Node = Literal | Epsilon | EmptyLanguage | Union | Concat | Star


class RegexSyntaxError(Exception):
    """A learner-facing, structural parse error - never a raw parser stack
    trace (spec S15/S79). `position` is the 0-indexed character offset the
    problem was detected at, for highlighting in the UI."""

    def __init__(self, message: str, position: int):
        super().__init__(message)
        self.message = message
        self.position = position


# --- Parser (recursive descent; spec S9 precedence: star > concat > union) -


class _Parser:
    def __init__(self, text: str):
        self.text = text
        self.pos = 0

    def _peek(self) -> str | None:
        return self.text[self.pos] if self.pos < len(self.text) else None

    def _advance(self) -> str:
        c = self.text[self.pos]
        self.pos += 1
        return c

    def parse(self) -> Node:
        if not self.text.strip():
            raise RegexSyntaxError(
                "This expression is empty. This course's formal system does not treat an empty "
                "string of characters as itself a regular expression - if you mean the language "
                f"containing just the empty string, write the reserved symbol {EPSILON} explicitly.",
                0,
            )
        node = self._parse_union()
        if self.pos != len(self.text):
            raise RegexSyntaxError(
                f"Unexpected `{self._peek()}` here - the expression before this point already "
                "formed a complete regular expression, so this trailing text has no way to attach "
                "to it. A stray `)` with no matching `(` is a common cause.",
                self.pos,
            )
        return node

    def _parse_union(self) -> Node:
        left = self._parse_concat()
        while self._peek() == "|":
            self._advance()
            if self._peek() in (None, "|", ")"):
                raise RegexSyntaxError(
                    "Alternation `|` needs a right-hand side - it means \"this OR that\", so "
                    "something must follow the `|`.",
                    self.pos,
                )
            right = self._parse_concat()
            left = Union(left, right)
        return left

    def _parse_concat(self) -> Node:
        factors = []
        while self._peek() is not None and self._peek() not in ("|", ")"):
            factors.append(self._parse_star())
        if not factors:
            raise RegexSyntaxError(
                "Alternation `|` needs a left-hand side too - something must come before it.",
                self.pos,
            )
        node = factors[0]
        for f in factors[1:]:
            node = Concat(node, f)
        return node

    def _parse_star(self) -> Node:
        node = self._parse_atom()
        while self._peek() == "*":
            self._advance()
            node = Star(node)
        return node

    def _parse_atom(self) -> Node:
        c = self._peek()
        if c is None:
            raise RegexSyntaxError("Expected a symbol, `(`, or `ε`/`∅` here, but the expression ended.", self.pos)
        if c == "*":
            raise RegexSyntaxError(
                "`*` needs something to its LEFT to repeat - it cannot start an expression or "
                "follow another operator with nothing in between.",
                self.pos,
            )
        if c == "(":
            open_pos = self.pos
            self._advance()
            if self._peek() == ")":
                raise RegexSyntaxError(
                    "Empty parentheses `()` are not a supported expression here - a group must "
                    "contain something.",
                    self.pos,
                )
            inner = self._parse_union()
            if self._peek() != ")":
                raise RegexSyntaxError(
                    f"This `(` at position {open_pos} is never closed - every `(` needs a "
                    "matching `)`.",
                    open_pos,
                )
            self._advance()
            return inner
        if c == ")":
            raise RegexSyntaxError(
                "This `)` has no matching `(` - it closes a group that was never opened.",
                self.pos,
            )
        if c == "|":
            raise RegexSyntaxError("Expected a symbol here, not `|` - alternation needs operands on both sides.", self.pos)
        if c == EPSILON:
            self._advance()
            return Epsilon()
        if c == EMPTY_SET:
            self._advance()
            return EmptyLanguage()
        if c in "+?.^$[]\\{}":
            raise RegexSyntaxError(
                f"`{c}` is not part of this course's formal regular-expression system. Only "
                "literal symbols, `|` (alternation), juxtaposition (concatenation), `*` (Kleene "
                "star), and `(...)` (grouping) are supported here - programming-language regex "
                "features like this one are deliberately left out.",
                self.pos,
            )
        if c.isspace():
            self._advance()
            return self._parse_atom()
        self._advance()
        return Literal(c)


def parse(text: str) -> Node:
    return _Parser(text).parse()


def try_parse(text: str) -> tuple[Node | None, RegexSyntaxError | None]:
    try:
        return parse(text), None
    except RegexSyntaxError as e:
        return None, e


# --- Semantics via Brzozowski derivatives (never eval(), spec S7/S84) ------


def nullable(node: Node) -> bool:
    """True iff ε ∈ L(node) - spec S6/S8's "R* includes ε" made operational."""
    if isinstance(node, Literal):
        return False
    if isinstance(node, Epsilon):
        return True
    if isinstance(node, EmptyLanguage):
        return False
    if isinstance(node, Union):
        return nullable(node.left) or nullable(node.right)
    if isinstance(node, Concat):
        return nullable(node.left) and nullable(node.right)
    if isinstance(node, Star):
        return True
    raise TypeError(f"unknown node type: {node!r}")


def derivative(node: Node, c: str) -> Node:
    """d/dc of node's language: {w : cw ∈ L(node)}, expressed as a new AST -
    the Brzozowski-derivative construction (Concat's `if nullable` branch is
    exactly spec S7's L(RS)=L(R)L(S) done incrementally)."""
    if isinstance(node, Literal):
        return Epsilon() if c == node.symbol else EmptyLanguage()
    if isinstance(node, Epsilon):
        return EmptyLanguage()
    if isinstance(node, EmptyLanguage):
        return EmptyLanguage()
    if isinstance(node, Union):
        return Union(derivative(node.left, c), derivative(node.right, c))
    if isinstance(node, Concat):
        head = Concat(derivative(node.left, c), node.right)
        if nullable(node.left):
            return Union(head, derivative(node.right, c))
        return head
    if isinstance(node, Star):
        return Concat(derivative(node.inner, c), node)
    raise TypeError(f"unknown node type: {node!r}")


def matches(node: Node, w: str) -> bool:
    """w ∈ L(node)? - the actual membership test, built purely from
    `derivative`/`nullable`, never Python's own `re` engine and never
    eval() (spec S7/S59/S84)."""
    current = node
    for c in w:
        current = derivative(current, c)
    return nullable(current)


# --- Language description (plain text) --------------------------------------


def describe(node: Node) -> str:
    if isinstance(node, Literal):
        return f"the single symbol `{node.symbol}`"
    if isinstance(node, Epsilon):
        return "the empty string ε (and nothing else)"
    if isinstance(node, EmptyLanguage):
        return "no strings at all (the empty language ∅)"
    if isinstance(node, Union):
        return f"({describe(node.left)}) OR ({describe(node.right)})"
    if isinstance(node, Concat):
        return f"({describe(node.left)}) followed by ({describe(node.right)})"
    if isinstance(node, Star):
        return f"zero or more repetitions of ({describe(node.inner)})"
    raise TypeError(f"unknown node type: {node!r}")


def node_label(node: Node) -> str:
    """A short operator/operand label for one tree node (the syntax-tree
    renderer's per-node text, spec S10)."""
    if isinstance(node, Literal):
        return node.symbol
    if isinstance(node, Epsilon):
        return EPSILON
    if isinstance(node, EmptyLanguage):
        return EMPTY_SET
    if isinstance(node, Union):
        return "|  (union)"
    if isinstance(node, Concat):
        return "•  (concat)"
    if isinstance(node, Star):
        return "*  (star)"
    raise TypeError(f"unknown node type: {node!r}")


def to_text(node: Node, _top: bool = True) -> str:
    """Re-render an AST back to concrete regex text, with only the
    parentheses actually required by precedence - used so a learner's
    structured (button-built) expression has one canonical textual form."""
    if isinstance(node, Literal):
        return node.symbol
    if isinstance(node, Epsilon):
        return EPSILON
    if isinstance(node, EmptyLanguage):
        return EMPTY_SET
    if isinstance(node, Star):
        inner = node.inner
        needs_parens = isinstance(inner, (Union, Concat))
        s = to_text(inner, _top=False)
        return f"({s})*" if needs_parens else f"{s}*"
    if isinstance(node, Concat):
        parts = []
        for side in (node.left, node.right):
            needs_parens = isinstance(side, Union)
            s = to_text(side, _top=False)
            parts.append(f"({s})" if needs_parens else s)
        return "".join(parts)
    if isinstance(node, Union):
        left = to_text(node.left, _top=False)
        right = to_text(node.right, _top=False)
        s = f"{left}|{right}"
        return s
    raise TypeError(f"unknown node type: {node!r}")


def explain_mismatch(node: Node, w: str) -> str:
    """A structural, non-generic failure explanation (spec S12: never just
    "regex mismatch"). Walks the derivative chain and reports the first
    point of failure in terms of the expression's own structure."""
    current = node
    consumed = ""
    for i, c in enumerate(w):
        nxt = derivative(current, c)
        if isinstance(nxt, EmptyLanguage) and not _is_trivially_empty(current):
            remaining = w[i:]
            return (
                f"After matching `{consumed}` (position {i}), the expression has no way to "
                f"continue with `{c}`. What remains to match is `{remaining}`, but nothing in "
                f"`{to_text(node)}` at this point can consume `{c}` next."
            )
        current = nxt
        consumed += c
    if not nullable(current):
        return (
            f"The whole input `{w}` was consumed, but the expression `{to_text(node)}` is not "
            f"satisfied yet at this point - the string ended before the pattern was complete."
        )
    return "This string matches."


def _is_trivially_empty(node: Node) -> bool:
    return isinstance(node, EmptyLanguage)


# --- Bounded sampling / enumeration (spec S13/S65 - never claim completeness)


def enumerate_alphabet_star(alphabet: list[str], max_length: int):
    """Yield every string over `alphabet` with 0 <= len <= max_length, in
    length-then-lexicographic order - a bounded Sigma* enumeration, never
    an unbounded generator (spec S65/S74)."""
    yield ""
    for length in range(1, max_length + 1):
        for tup in product(alphabet, repeat=length):
            yield "".join(tup)


def bounded_samples(node: Node, alphabet: list[str], max_length: int = 6, max_count: int = 12) -> list[str]:
    """Bounded, explicitly-not-exhaustive sample of L(node) (spec S13:
    "examples are bounded samples", never "these are all strings")."""
    out = []
    for w in enumerate_alphabet_star(alphabet, max_length):
        if matches(node, w):
            out.append(w)
            if len(out) >= max_count:
                break
    return out


def bounded_rejections(node: Node, alphabet: list[str], max_length: int = 6, max_count: int = 8) -> list[str]:
    out = []
    for w in enumerate_alphabet_star(alphabet, max_length):
        if not matches(node, w):
            out.append(w)
            if len(out) >= max_count:
                break
    return out


# --- Reference expressions used across Arc 5 missions/Sandbox ---------------

# "binary strings ending in 1" - TOC-5.1/5.2's running example.
REGEX_ENDS_IN_1 = "(0|1)*1"

# "a*b" - the regex half of the regex/grammar common-language pair (spec S26).
REGEX_A_STAR_B = "a*b"

LANGUAGE_DESCRIPTIONS: dict[str, str] = {
    REGEX_ENDS_IN_1: "binary strings that end in 1",
    REGEX_A_STAR_B: "strings over {a,b} that are zero or more a's followed by exactly one b",
    "a(b|c)*": "an a, followed by zero or more b's or c's in any order",
    "(a|b)c": "a single a or b, followed immediately by exactly one c",
    "a*": "zero or more a's (includes ε)",
    "ab|c": "either the string ab, or the single symbol c",
    "a(b|c)": "an a, followed by a single b or c",
    "(ab)*": "zero or more repetitions of the two-symbol block ab (includes ε)",
    "ab*": "a single a, followed by zero or more b's",
}
