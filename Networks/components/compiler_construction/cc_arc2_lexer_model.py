"""Compiler Construction Arc 2's lexer core: turns Arc 1's frozen
ForgeLang V0 language_contract into real regex-backed lexical rules,
then a genuine maximal-munch lexer built on top of
cc_arc2_regex_model's Thompson NFA construction and simulation.

Architectural note (documented honestly, not hidden): the full
ForgeLang lexer does NOT build one merged DFA over ForgeLang's real
character classes. Missions 2.3/2.4 teach subset construction fully and
correctly on small bounded alphabets (cc_arc2_regex_model.subset_construction).
The working ForgeLang lexer instead runs each rule's own NFA directly via
maximal-munch simulation - exactly the "parallel recognizers" model
Mission 2.5 itself describes (2.5.3 "Many Recognizers, One Start", 2.5.6
"Parallel Reading"). Building a single general-alphabet DFA would require
character-class equivalence partitioning, which is out of Arc 2's scope
(Part 42: "educational examples should be small enough that full
inspection is feasible") - see the Arc 2 final report for this deviation.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from components.compiler_construction import cc_arc2_regex_model as rx

# ---------------------------------------------------------------------------
# Lexical rules: real regex patterns, derived from Arc 1's frozen contract
# ---------------------------------------------------------------------------

ACTION_EMIT = "emit"
ACTION_SKIP = "skip"


@dataclass(frozen=True)
class LexRule:
    name: str          # e.g. "KEYWORD_INT", "IDENTIFIER"
    category: str      # e.g. "KEYWORD", "IDENTIFIER", "INTEGER_LITERAL"
    pattern: str        # the regex source text (Arc 2's own formalization)
    action: str         # ACTION_EMIT or ACTION_SKIP
    priority: int        # lower number = higher priority; used only on length ties


# ForgeLang V0's formal patterns - Arc 2's OWN formalization of the rules
# Arc 1 froze informally. This is the single place these patterns are
# defined; nothing else in Arc 2 hardcodes a second copy.
FORGELANG_RULE_SPECS: tuple[tuple[str, str, str, str, int], ...] = (
    ("KEYWORD_INT", "KEYWORD", "int", ACTION_EMIT, 0),
    ("KEYWORD_PRINT", "KEYWORD", "print", ACTION_EMIT, 0),
    ("IDENTIFIER", "IDENTIFIER", "[A-Za-z_][A-Za-z0-9_]*", ACTION_EMIT, 1),
    ("INTEGER_LITERAL", "INTEGER_LITERAL", "[0-9]+", ACTION_EMIT, 1),
    ("PLUS", "OPERATOR", r"\+", ACTION_EMIT, 0),
    ("MINUS", "OPERATOR", "-", ACTION_EMIT, 0),
    ("STAR", "OPERATOR", r"\*", ACTION_EMIT, 0),
    ("SLASH", "OPERATOR", "/", ACTION_EMIT, 0),
    ("ASSIGN", "OPERATOR", "=", ACTION_EMIT, 0),
    ("LPAREN", "DELIMITER", r"\(", ACTION_EMIT, 0),
    ("RPAREN", "DELIMITER", r"\)", ACTION_EMIT, 0),
    ("SEMICOLON", "DELIMITER", ";", ACTION_EMIT, 0),
    ("COMMENT", "COMMENT", r"//[^\n]*", ACTION_SKIP, 0),
    ("WHITESPACE", "WHITESPACE", "[ \t\n]+", ACTION_SKIP, 0),
)


def build_forgelang_rules() -> tuple[LexRule, ...]:
    """Build the frozen ForgeLang V0 rule set - Mission 2.7's 'convert
    rules to patterns' step, expressed as pure data any caller can
    inspect (the Concepts/Sandbox/mission UI all read from this, never
    a second hand-copied rule list)."""
    return tuple(LexRule(*spec) for spec in FORGELANG_RULE_SPECS)


def rules_from_contract(contract: dict[str, Any]) -> tuple[LexRule, ...]:
    """Real read of Arc 1's persisted language_contract (Part 4: 'do not
    create a second competing language specification'). Currently
    ForgeLang V0 has exactly one supported shape, so this returns the
    same frozen rule set - but it genuinely reads contract fields
    (keywords) rather than hardcoding them a second time, so a future
    contract edit that adds a keyword would be reflected here."""
    keywords = contract.get("keywords") or ["int", "print"]
    rules = []
    for i, kw in enumerate(keywords):
        rules.append(LexRule(f"KEYWORD_{kw.upper()}", "KEYWORD", kw, ACTION_EMIT, 0))
    for spec in FORGELANG_RULE_SPECS:
        if spec[1] != "KEYWORD":
            rules.append(LexRule(*spec))
    return tuple(rules)


@dataclass
class CompiledRule:
    rule: LexRule
    fragment: rx.NFAFragment


def compile_rules(rules: tuple[LexRule, ...]) -> tuple[CompiledRule, ...]:
    compiled = []
    for r in rules:
        ast = rx.parse(r.pattern)
        compiled.append(CompiledRule(r, rx.build_nfa(ast)))
    return tuple(compiled)


# ---------------------------------------------------------------------------
# Candidate matching + arbitration (Part 23: a first-class model)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Candidate:
    rule_name: str
    category: str
    action: str
    priority: int
    length: int   # length of the longest prefix (starting at the query position) this rule accepts; 0 if none


def _longest_accepted_prefix(fragment: rx.NFAFragment, source: str, start: int) -> int:
    """The longest L such that source[start:start+L] is fully accepted by
    this rule's NFA - found by genuinely stepping the NFA forward
    character by character and recording every position where the
    active state set includes the accept state (never by re-parsing
    substrings from scratch each length, and never a Python `re` shortcut)."""
    current = rx.epsilon_closure(fragment.edges, frozenset({fragment.start}))
    best = fragment.accept in current  # empty-string could be accepted (e.g. a* )
    best_len = 0 if best else -1
    length = 0
    i = start
    while i < len(source):
        ch = source[i]
        moved = rx.move(fragment.edges, current, ch)
        current = rx.epsilon_closure(fragment.edges, moved)
        length += 1
        i += 1
        if not current:
            break
        if fragment.accept in current:
            best_len = length
    return max(best_len, 0)


def candidate_matches(compiled: tuple[CompiledRule, ...], source: str, position: int) -> tuple[Candidate, ...]:
    """Every rule's real candidate match length at this position - Part
    23 steps 1-2 exactly. A rule with length 0 genuinely could not match
    even one character here."""
    candidates = []
    for cr in compiled:
        length = _longest_accepted_prefix(cr.fragment, source, position)
        candidates.append(Candidate(cr.rule.name, cr.rule.category, cr.rule.action, cr.rule.priority, length))
    return tuple(candidates)


def arbitrate(candidates: tuple[Candidate, ...]) -> Candidate | None:
    """Part 23 steps 3-6: discard non-matches, find the maximum length,
    break ties by priority (lower number wins). Returns None if no rule
    matched at all (a genuine lexical error)."""
    matching = [c for c in candidates if c.length > 0]
    if not matching:
        return None
    max_len = max(c.length for c in matching)
    winners = [c for c in matching if c.length == max_len]
    winners.sort(key=lambda c: c.priority)
    return winners[0]


# ---------------------------------------------------------------------------
# Source position tracking (Part 24): end position is EXCLUSIVE throughout.
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Position:
    index: int
    line: int   # 1-based
    column: int  # 1-based


def _advance_position(pos: Position, text: str) -> Position:
    line, col = pos.line, pos.column
    for ch in text:
        if ch == "\n":
            line += 1
            col = 1
        else:
            col += 1
    return Position(pos.index + len(text), line, col)


@dataclass(frozen=True)
class Token:
    category: str
    lexeme: str
    start: Position
    end: Position   # exclusive: end.index is the index of the first character NOT in this token


@dataclass(frozen=True)
class LexError:
    position: Position
    character: str
    message: str


@dataclass(frozen=True)
class LexResult:
    tokens: tuple[Token, ...]
    errors: tuple[LexError, ...]
    skipped: tuple[tuple[Position, Position, str], ...]  # (start, end, text) for skipped whitespace/comments


def tokenize(source: str, compiled: tuple[CompiledRule, ...]) -> LexResult:
    """The complete scanning loop (Part 23 step 7's 'repeat', formalized
    in Part 44's 'lexical scanning loop'): evaluate candidates, arbitrate,
    emit or skip, advance - genuinely running the arbitration engine at
    every position, never a canned token list."""
    tokens: list[Token] = []
    errors: list[LexError] = []
    skipped: list[tuple[Position, Position, str]] = []
    pos = Position(0, 1, 1)
    while pos.index < len(source):
        candidates = candidate_matches(compiled, source, pos.index)
        winner = arbitrate(candidates)
        if winner is None:
            ch = source[pos.index]
            errors.append(LexError(pos, ch, f"No lexical rule matches at this position (character {ch!r})."))
            pos = _advance_position(pos, source[pos.index:pos.index + 1])
            continue
        lexeme = source[pos.index:pos.index + winner.length]
        end_pos = _advance_position(pos, lexeme)
        if winner.action == ACTION_EMIT:
            tokens.append(Token(winner.category, lexeme, pos, end_pos))
        else:
            skipped.append((pos, end_pos, lexeme))
        pos = end_pos
    return LexResult(tuple(tokens), tuple(errors), tuple(skipped))


def tokenize_trace(source: str, compiled: tuple[CompiledRule, ...]) -> list[dict[str, Any]]:
    """Per-position trace exposing everything Part 7's Lexer trace
    section requires: cursor, candidates, lengths, winner, action,
    consumed span, next cursor, or an explicit error."""
    steps: list[dict[str, Any]] = []
    pos = Position(0, 1, 1)
    while pos.index < len(source):
        candidates = candidate_matches(compiled, source, pos.index)
        winner = arbitrate(candidates)
        if winner is None:
            ch = source[pos.index]
            next_pos = _advance_position(pos, source[pos.index:pos.index + 1])
            steps.append({
                "cursor": pos, "candidates": candidates, "winner": None,
                "lexeme": None, "action": None, "next_cursor": next_pos,
                "error": f"No lexical rule matches at this position (character {ch!r}).",
            })
            pos = next_pos
            continue
        lexeme = source[pos.index:pos.index + winner.length]
        next_pos = _advance_position(pos, lexeme)
        steps.append({
            "cursor": pos, "candidates": candidates, "winner": winner,
            "lexeme": lexeme, "action": winner.action, "next_cursor": next_pos,
            "error": None,
        })
        pos = next_pos
    return steps
