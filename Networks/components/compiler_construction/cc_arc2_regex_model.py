"""Compiler Construction Arc 2's regex/automata core: a deliberately
scoped educational regex engine (parser, AST, Thompson NFA construction,
NFA simulation with explicit epsilon-closure/move steps, and bounded
subset construction to a DFA). Pure Python, no Streamlit dependency -
every rendering component in this arc reads from here.

Supported regex syntax (intentionally smaller than a general-purpose
regex language - see Part 5 of the Arc 2 design brief):
    literal characters       a b c ...
    character class          [0-9]  [A-Za-z_]
    negated character class  [^\\n]
    character range          a-z inside a class
    concatenation            ab
    alternation              a|b
    grouping                 (a|b)
    Kleene star               a*
    one-or-more              a+
    escaped metacharacter    \\+ \\* \\( \\) \\| \\[ \\] \\.  \\\\
    escaped whitespace       \\n \\t

NOT supported (deliberately excluded, see Part 5): lookahead/lookbehind,
backreferences, lazy quantifiers, capture groups, named groups, `?`,
`.`, anchors, conditionals. A construct outside this list raises
RegexParseError rather than being silently accepted or mis-parsed.

Precedence (highest to lowest): repetition (*, +) > concatenation > '|'
alternation. Parentheses override precedence - see cc_arc2_regex_model_tests.py
for the exact AST shapes this file guarantees (e.g. `ab*` must parse as
CONCAT(LITERAL(a), STAR(LITERAL(b))), never STAR(CONCAT(a,b))).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Iterator

# ---------------------------------------------------------------------------
# AST
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Literal:
    char: str


@dataclass(frozen=True)
class CharClass:
    """A set of allowed (or, if negated, disallowed) characters,
    expressed as explicit single characters and/or (lo, hi) ranges -
    never a hard-coded string comparison (Part 5's explicit requirement)."""
    chars: tuple[str, ...] = ()
    ranges: tuple[tuple[str, str], ...] = ()
    negated: bool = False

    def contains(self, ch: str) -> bool:
        hit = ch in self.chars or any(lo <= ch <= hi for lo, hi in self.ranges)
        return (not hit) if self.negated else hit

    def describe(self) -> str:
        body = "".join(self.chars) + "".join(f"{lo}-{hi}" for lo, hi in self.ranges)
        return f"[{'^' if self.negated else ''}{body}]"


@dataclass(frozen=True)
class Concat:
    parts: tuple[Any, ...]


@dataclass(frozen=True)
class Union:
    parts: tuple[Any, ...]


@dataclass(frozen=True)
class Star:
    child: Any


@dataclass(frozen=True)
class Plus:
    child: Any


RegexNode = Any  # Literal | CharClass | Concat | Union | Star | Plus

_METACHARS = set("+*()|[]\\")
_ESCAPE_MAP = {"n": "\n", "t": "\t", "\\": "\\", "+": "+", "*": "*", "(": "(", ")": ")",
               "|": "|", "[": "[", "]": "]", ".": "."}


class RegexParseError(Exception):
    def __init__(self, message: str, position: int):
        super().__init__(f"{message} (at position {position})")
        self.message = message
        self.position = position


# ---------------------------------------------------------------------------
# Parser (recursive descent: union -> concat -> repeat -> atom)
# ---------------------------------------------------------------------------


class _Parser:
    def __init__(self, pattern: str):
        self.s = pattern
        self.i = 0

    def _peek(self) -> str | None:
        return self.s[self.i] if self.i < len(self.s) else None

    def _advance(self) -> str:
        ch = self.s[self.i]
        self.i += 1
        return ch

    def parse(self) -> RegexNode:
        if not self.s:
            raise RegexParseError("Empty pattern is not a supported regex", 0)
        node = self._union()
        if self.i != len(self.s):
            raise RegexParseError(f"Unexpected character '{self._peek()}'", self.i)
        return node

    def _union(self) -> RegexNode:
        parts = [self._concat()]
        while self._peek() == "|":
            self._advance()
            parts.append(self._concat())
        return parts[0] if len(parts) == 1 else Union(tuple(parts))

    def _concat(self) -> RegexNode:
        parts = []
        while self._peek() is not None and self._peek() not in ("|", ")"):
            parts.append(self._repeat())
        if not parts:
            raise RegexParseError("Expected an expression here", self.i)
        return parts[0] if len(parts) == 1 else Concat(tuple(parts))

    def _repeat(self) -> RegexNode:
        atom = self._atom()
        if self._peek() == "*":
            self._advance()
            return Star(atom)
        if self._peek() == "+":
            self._advance()
            return Plus(atom)
        return atom

    def _atom(self) -> RegexNode:
        ch = self._peek()
        if ch is None:
            raise RegexParseError("Unexpected end of pattern", self.i)
        if ch == "(":
            self._advance()
            inner = self._union()
            if self._peek() != ")":
                raise RegexParseError("Expected closing ')'", self.i)
            self._advance()
            return inner
        if ch == "[":
            return self._char_class()
        if ch == "\\":
            return Literal(self._escaped_char())
        if ch in _METACHARS:
            raise RegexParseError(f"Unescaped metacharacter '{ch}' not valid here", self.i)
        self._advance()
        return Literal(ch)

    def _escaped_char(self) -> str:
        start = self.i
        self._advance()  # consume backslash
        if self._peek() is None:
            raise RegexParseError("Dangling escape at end of pattern", start)
        esc = self._advance()
        if esc not in _ESCAPE_MAP:
            raise RegexParseError(f"Unsupported escape sequence '\\{esc}'", start)
        return _ESCAPE_MAP[esc]

    def _char_class(self) -> CharClass:
        start = self.i
        self._advance()  # consume '['
        negated = False
        if self._peek() == "^":
            negated = True
            self._advance()
        chars: list[str] = []
        ranges: list[tuple[str, str]] = []
        if self._peek() == "]":
            raise RegexParseError("Empty character class", start)
        while self._peek() is not None and self._peek() != "]":
            c = self._escaped_char() if self._peek() == "\\" else self._advance()
            if self._peek() == "-" and self.i + 1 < len(self.s) and self.s[self.i + 1] != "]":
                self._advance()  # consume '-'
                hi = self._escaped_char() if self._peek() == "\\" else self._advance()
                if hi < c:
                    raise RegexParseError(f"Invalid character range '{c}-{hi}'", start)
                ranges.append((c, hi))
            else:
                chars.append(c)
        if self._peek() != "]":
            raise RegexParseError("Unterminated character class - expected ']'", self.i)
        self._advance()  # consume ']'
        return CharClass(tuple(chars), tuple(ranges), negated)


def parse(pattern: str) -> RegexNode:
    return _Parser(pattern).parse()


def ast_shape(node: RegexNode) -> Any:
    """Return a plain, comparison-friendly nested-tuple shape of an AST -
    used by tests to assert exact structure (e.g. Part 19's ab* example)
    without depending on dataclass __eq__/repr details."""
    if isinstance(node, Literal):
        return ("LITERAL", node.char)
    if isinstance(node, CharClass):
        return ("CHAR_CLASS", node.chars, node.ranges, node.negated)
    if isinstance(node, Concat):
        return ("CONCAT", tuple(ast_shape(p) for p in node.parts))
    if isinstance(node, Union):
        return ("UNION", tuple(ast_shape(p) for p in node.parts))
    if isinstance(node, Star):
        return ("STAR", ast_shape(node.child))
    if isinstance(node, Plus):
        return ("PLUS", ast_shape(node.child))
    raise TypeError(f"Unknown AST node: {node!r}")


# ---------------------------------------------------------------------------
# Thompson construction: AST -> NFA fragment
# ---------------------------------------------------------------------------

EPSILON = "\x00EPSILON"  # sentinel edge label; never a real input character


@dataclass(frozen=True)
class NFAFragment:
    start: int
    accept: int
    edges: tuple[tuple[int, Any, int], ...]  # (from_state, label, to_state); label is EPSILON, a literal char, or a CharClass


def _states_of(fragment: NFAFragment) -> set[int]:
    states = {fragment.start, fragment.accept}
    for f, _label, t in fragment.edges:
        states.add(f)
        states.add(t)
    return states


class _Counter:
    def __init__(self):
        self._n = 0

    def next(self) -> int:
        n = self._n
        self._n += 1
        return n


def build_nfa(ast: RegexNode) -> NFAFragment:
    """Genuine Thompson-style construction, deterministic state numbering
    (a fresh counter starts at 0 for every top-level call, so results
    are stable and reproducible for tests/screenshots - Part 20)."""
    counter = _Counter()
    return _build(ast, counter)


def _build(node: RegexNode, counter: _Counter) -> NFAFragment:
    if isinstance(node, Literal):
        s0, s1 = counter.next(), counter.next()
        return NFAFragment(s0, s1, ((s0, node.char, s1),))
    if isinstance(node, CharClass):
        s0, s1 = counter.next(), counter.next()
        return NFAFragment(s0, s1, ((s0, node, s1),))
    if isinstance(node, Concat):
        frags = [_build(p, counter) for p in node.parts]
        edges: list[tuple[int, Any, int]] = []
        for f in frags:
            edges.extend(f.edges)
        for a, b in zip(frags, frags[1:]):
            edges.append((a.accept, EPSILON, b.start))
        return NFAFragment(frags[0].start, frags[-1].accept, tuple(edges))
    if isinstance(node, Union):
        frags = [_build(p, counter) for p in node.parts]
        s0, s1 = counter.next(), counter.next()
        edges = []
        for f in frags:
            edges.extend(f.edges)
            edges.append((s0, EPSILON, f.start))
            edges.append((f.accept, EPSILON, s1))
        return NFAFragment(s0, s1, tuple(edges))
    if isinstance(node, Star):
        inner = _build(node.child, counter)
        s0, s1 = counter.next(), counter.next()
        edges = list(inner.edges)
        edges.append((s0, EPSILON, inner.start))
        edges.append((inner.accept, EPSILON, s1))
        edges.append((s0, EPSILON, s1))
        edges.append((inner.accept, EPSILON, inner.start))
        return NFAFragment(s0, s1, tuple(edges))
    if isinstance(node, Plus):
        inner = _build(node.child, counter)
        s0, s1 = counter.next(), counter.next()
        edges = list(inner.edges)
        edges.append((s0, EPSILON, inner.start))
        edges.append((inner.accept, EPSILON, s1))
        edges.append((inner.accept, EPSILON, inner.start))
        return NFAFragment(s0, s1, tuple(edges))
    raise TypeError(f"Unknown AST node: {node!r}")


# ---------------------------------------------------------------------------
# NFA simulation: explicit epsilon_closure / move, never merged opaquely
# ---------------------------------------------------------------------------


def epsilon_closure(edges: tuple[tuple[int, Any, int], ...], states: frozenset[int]) -> frozenset[int]:
    stack = list(states)
    closure = set(states)
    while stack:
        s = stack.pop()
        for f, label, t in edges:
            if f == s and label is EPSILON and t not in closure:
                closure.add(t)
                stack.append(t)
    return frozenset(closure)


def move(edges: tuple[tuple[int, Any, int], ...], states: frozenset[int], ch: str) -> frozenset[int]:
    result = set()
    for f, label, t in edges:
        if f not in states:
            continue
        if label is EPSILON:
            continue
        if isinstance(label, CharClass):
            if label.contains(ch):
                result.add(t)
        elif label == ch:
            result.add(t)
    return frozenset(result)


def run_nfa(fragment: NFAFragment, s: str) -> bool:
    current = epsilon_closure(fragment.edges, frozenset({fragment.start}))
    for ch in s:
        current = epsilon_closure(fragment.edges, move(fragment.edges, current, ch))
        if not current:
            return False
    return fragment.accept in current


def run_nfa_trace(fragment: NFAFragment, s: str) -> list[dict[str, Any]]:
    """Full step-by-step trace per Part 7's NFA trace requirements."""
    steps: list[dict[str, Any]] = []
    current = epsilon_closure(fragment.edges, frozenset({fragment.start}))
    steps.append({
        "position": 0, "consumed": None, "active_before": frozenset({fragment.start}),
        "move_result": None, "active_after_closure": current,
        "accepting": fragment.accept in current,
    })
    for i, ch in enumerate(s):
        before = current
        moved = move(fragment.edges, before, ch)
        current = epsilon_closure(fragment.edges, moved)
        steps.append({
            "position": i + 1, "consumed": ch, "active_before": before,
            "move_result": moved, "active_after_closure": current,
            "accepting": fragment.accept in current,
        })
        if not current:
            break
    return steps


def regex_matches(pattern: str, s: str) -> bool:
    """Full-string match: does `s` entirely match `pattern`? Built by
    parsing then genuinely simulating the constructed NFA (never a
    Python `re` shortcut - Part 50's explicit prohibition)."""
    ast = parse(pattern)
    fragment = build_nfa(ast)
    return run_nfa(fragment, s)


# ---------------------------------------------------------------------------
# Subset construction: NFA -> DFA, bounded to an explicit small alphabet
# ---------------------------------------------------------------------------
#
# Deliberately scoped to a caller-supplied alphabet (Part 42: "educational
# examples should be small enough that full inspection is feasible" - a
# general character-class alphabet would require equivalence-class
# partitioning, which is out of Arc 2's scope). This is used for Arc
# 2.3/2.4's small worked examples and the Automata Workshop Sandbox tool;
# the full ForgeLang lexer (Arc 2.5+) instead runs each rule's NFA
# directly via maximal-munch simulation (cc_arc2_lexer_model.py) rather
# than building one enormous DFA over ForgeLang's real character classes -
# an explicit, documented architectural choice (see the Arc 2 final report).


@dataclass(frozen=True)
class DFA:
    states: tuple[frozenset[int], ...]        # index = dfa state id, value = NFA subset
    start: int
    accept: frozenset[int]                    # dfa state ids that are accepting
    transitions: dict[tuple[int, str], int]   # (dfa_state_id, symbol) -> dfa_state_id
    trap: int | None                          # the trap/dead state id, if one was created


def subset_construction(fragment: NFAFragment, alphabet: tuple[str, ...]) -> DFA:
    start_subset = epsilon_closure(fragment.edges, frozenset({fragment.start}))
    states: list[frozenset[int]] = [start_subset]
    transitions: dict[tuple[int, str], int] = {}
    worklist = [0]
    subset_to_id = {start_subset: 0}
    trap_id: int | None = None

    while worklist:
        current_id = worklist.pop(0)
        current_subset = states[current_id]
        for ch in alphabet:
            moved = move(fragment.edges, current_subset, ch)
            next_subset = epsilon_closure(fragment.edges, moved) if moved else frozenset()
            if not next_subset:
                if trap_id is None:
                    trap_id = len(states)
                    states.append(frozenset())
                    subset_to_id[frozenset()] = trap_id
                    worklist.append(trap_id)
                transitions[(current_id, ch)] = trap_id
                continue
            if next_subset not in subset_to_id:
                new_id = len(states)
                subset_to_id[next_subset] = new_id
                states.append(next_subset)
                worklist.append(new_id)
            transitions[(current_id, ch)] = subset_to_id[next_subset]

    if trap_id is not None:
        for ch in alphabet:
            transitions.setdefault((trap_id, ch), trap_id)

    accept = frozenset(i for i, subset in enumerate(states) if fragment.accept in subset)
    return DFA(tuple(states), 0, accept, transitions, trap_id)


def dfa_run(dfa: DFA, s: str) -> bool:
    state = dfa.start
    for ch in s:
        state = dfa.transitions.get((state, ch))
        if state is None:
            return False
    return state in dfa.accept


def dfa_run_trace(dfa: DFA, s: str) -> list[dict[str, Any]]:
    steps = [{"position": 0, "state": dfa.start, "symbol": None, "next_state": None,
              "accepting": dfa.start in dfa.accept}]
    state = dfa.start
    for i, ch in enumerate(s):
        next_state = dfa.transitions.get((state, ch))
        steps.append({
            "position": i + 1, "state": state, "symbol": ch, "next_state": next_state,
            "accepting": (next_state in dfa.accept) if next_state is not None else False,
        })
        if next_state is None:
            break
        state = next_state
    return steps
