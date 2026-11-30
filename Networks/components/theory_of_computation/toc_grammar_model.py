"""Arc 5's regular-grammar model: generation, not recognition (spec S18,
S22). A pure model layer, mirroring toc_dfa_model.py/toc_nfa_model.py's
"no Streamlit in here" discipline.

This course uses one deliberately SIMPLIFIED right-linear convention
(spec S23), matching every example the spec itself gives:

    A -> a B      (one terminal, then one nonterminal)
    A -> a        (one terminal, production ends)
    A -> ε        (production ends, no terminal)

Not the fully general right-linear definition (RHS = w B for an arbitrary
terminal string w) - the simplified single-terminal-per-step form the
spec's own S -> aS | b example uses throughout. `validate_production`
checks productions against exactly this shape and explains why a
production that does not fit is rejected (never a bare "not regular").
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class Production:
    lhs: str
    terminal: str | None        # None only when rhs_nonterminal is also None (pure epsilon)
    rhs_nonterminal: str | None  # None when this production ends the derivation

    def is_epsilon(self) -> bool:
        return self.terminal is None and self.rhs_nonterminal is None

    def rhs_text(self) -> str:
        if self.is_epsilon():
            return "ε"
        if self.rhs_nonterminal is not None:
            return f"{self.terminal}{self.rhs_nonterminal}"
        return self.terminal or ""

    def text(self) -> str:
        return f"{self.lhs} → {self.rhs_text()}"


@dataclass
class Grammar:
    nonterminals: list[str]
    terminals: list[str]
    productions: list[Production]
    start: str

    def productions_for(self, nonterminal: str) -> list[Production]:
        return [p for p in self.productions if p.lhs == nonterminal]


class GrammarValidationError(Exception):
    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


# --- Right-linear form validation (spec S23-24) -----------------------------


def validate_production(lhs: str, rhs_tokens: list[str], nonterminals: set[str]) -> tuple[bool, str]:
    """`rhs_tokens` is the RHS already split into individual symbols (each
    either a declared nonterminal name or a single terminal character).
    Returns (is_valid, explanation) - the explanation is always populated,
    even on success, so the UI can show *why* a production passed too.
    This checks the SHAPE the course uses, not whether the described
    language itself is regular (spec S24's required caveat)."""
    if rhs_tokens == ["ε"] or rhs_tokens == []:
        return True, f"`{lhs} → ε` fits the right-linear form used here: the production simply ends."

    nt_positions = [i for i, tok in enumerate(rhs_tokens) if tok in nonterminals]
    if len(nt_positions) >= 2:
        return False, (
            f"This production has {len(nt_positions)} nonterminals on the right "
            f"(`{''.join(rhs_tokens)}`). The right-linear form used in this course permits AT "
            "MOST ONE nonterminal per production - not several."
        )
    if len(nt_positions) == 1 and nt_positions[0] != len(rhs_tokens) - 1:
        return False, (
            f"The nonterminal `{rhs_tokens[nt_positions[0]]}` appears before the end of "
            f"`{''.join(rhs_tokens)}`. In the right-linear form used here, a nonterminal (if "
            "present) must be the LAST symbol on the right - never followed by more terminals."
        )
    terminal_tokens = [t for i, t in enumerate(rhs_tokens) if i not in nt_positions]
    if len(terminal_tokens) >= 2:
        return False, (
            f"`{''.join(rhs_tokens)}` has {len(terminal_tokens)} terminal symbols before the "
            "nonterminal (or on their own). This course's right-linear form uses exactly ONE "
            "terminal per production step - not a longer terminal string."
        )
    if len(terminal_tokens) == 0 and nt_positions:
        return False, (
            f"`{lhs} → {rhs_tokens[nt_positions[0]]}` has a nonterminal but no terminal before "
            "it. Every step that continues the derivation must consume exactly one terminal "
            "symbol on the way."
        )
    if nt_positions:
        return True, (
            f"`{lhs} → {terminal_tokens[0]}{rhs_tokens[nt_positions[0]]}` fits the right-linear "
            f"form: exactly one terminal (`{terminal_tokens[0]}`), followed by exactly one "
            f"nonterminal (`{rhs_tokens[nt_positions[0]]}`) in the last position."
        )
    return True, f"`{lhs} → {terminal_tokens[0]}` fits the right-linear form: a single terminal, ending the production."


def build_grammar(
    nonterminals: list[str], terminals: list[str], raw_productions: list[tuple[str, list[str]]], start: str
) -> tuple[Grammar | None, list[str]]:
    """Build a `Grammar` from (lhs, rhs_tokens) pairs, validating every
    production's right-linear shape first. Returns (grammar_or_None,
    list_of_error_messages) - never raises on learner-malformed input
    (spec S79/S85: structured data, never executed)."""
    nt_set = set(nonterminals)
    errors: list[str] = []
    productions: list[Production] = []
    for lhs, rhs_tokens in raw_productions:
        ok, msg = validate_production(lhs, rhs_tokens, nt_set)
        if not ok:
            errors.append(f"`{lhs} → {''.join(rhs_tokens) or 'ε'}`: {msg}")
            continue
        if rhs_tokens in ([], ["ε"]):
            productions.append(Production(lhs, None, None))
        elif len(rhs_tokens) == 2:
            productions.append(Production(lhs, rhs_tokens[0], rhs_tokens[1]))
        else:
            productions.append(Production(lhs, rhs_tokens[0], None))
    if errors:
        return None, errors
    return Grammar(nonterminals=nonterminals, terminals=terminals, productions=productions, start=start), []


# --- Derivation (spec S19-21: one sentential form at a time) ----------------


@dataclass
class DerivationStep:
    sentential_prefix: str       # terminals generated so far
    active_nonterminal: str | None  # None once the derivation is complete
    production_used: Production | None  # None for the initial step


def apply_production(prefix: str, nonterminal: str, prod: Production) -> tuple[str, str | None]:
    if prod.lhs != nonterminal:
        raise GrammarValidationError(f"Production `{prod.text()}` does not apply to nonterminal `{nonterminal}`.")
    if prod.is_epsilon():
        return prefix, None
    if prod.rhs_nonterminal is not None:
        return prefix + (prod.terminal or ""), prod.rhs_nonterminal
    return prefix + (prod.terminal or ""), None


def derive(grammar: Grammar, production_choices: list[Production]) -> list[DerivationStep]:
    """Replay a chosen sequence of productions from the start symbol,
    returning every intermediate sentential form (spec S21's conveyor:
    START -> CURRENT FORM -> CHOSEN PRODUCTION -> NEW FORM -> FINAL
    STRING). Raises GrammarValidationError if a chosen production does not
    apply to the currently-active nonterminal."""
    steps = [DerivationStep("", grammar.start, None)]
    prefix, nonterminal = "", grammar.start
    for prod in production_choices:
        if nonterminal is None:
            raise GrammarValidationError("The derivation already ended - no nonterminal remains to expand.")
        prefix, nonterminal = apply_production(prefix, nonterminal, prod)
        steps.append(DerivationStep(prefix, nonterminal, prod))
    return steps


def is_complete(steps: list[DerivationStep]) -> bool:
    return bool(steps) and steps[-1].active_nonterminal is None


def generated_string(steps: list[DerivationStep]) -> str | None:
    return steps[-1].sentential_prefix if is_complete(steps) else None


# --- Bounded generation (spec S19: never infinite, spec S75: depth-bounded)-


def generate_bounded(grammar: Grammar, max_depth: int = 8, max_count: int = 20) -> tuple[list[str], bool]:
    """Every string generatable within `max_depth` production applications,
    capped at `max_count` results. Returns (strings, was_truncated) -
    `was_truncated` is True if any branch was cut off by the depth bound
    before completing, so the UI can honestly say "bounded" (spec S19)."""
    results: list[str] = []
    truncated = [False]

    def rec(prefix: str, nonterminal: str | None, depth: int) -> None:
        if len(results) >= max_count:
            return
        if nonterminal is None:
            if prefix not in results:
                results.append(prefix)
            return
        if depth >= max_depth:
            truncated[0] = True
            return
        for prod in grammar.productions_for(nonterminal):
            new_prefix, new_nt = apply_production(prefix, nonterminal, prod)
            rec(new_prefix, new_nt, depth + 1)
            if len(results) >= max_count:
                return

    rec("", grammar.start, 0)
    return results, truncated[0]


# --- Derivation tree (a genuine branching tree, spec S20 - NOT a linear
# chain: each production application replaces a nonterminal LEAF with its
# RHS symbols as new children) --------------------------------------------


def build_derivation_tree(grammar: Grammar, production_choices: list[Production]) -> dict[str, Any]:
    root: dict[str, Any] = {"symbol": grammar.start, "kind": "nonterminal", "children": [], "production_used": None}
    current = root
    for prod in production_choices:
        if current is None or current["kind"] != "nonterminal" or current["symbol"] != prod.lhs:
            raise GrammarValidationError(f"Production `{prod.text()}` does not apply at the current expansion point.")
        current["production_used"] = prod.text()
        if prod.is_epsilon():
            current["children"] = [{"symbol": "ε", "kind": "terminal", "children": [], "production_used": None}]
            current = None
        elif prod.rhs_nonterminal is not None:
            terminal_node = {"symbol": prod.terminal, "kind": "terminal", "children": [], "production_used": None}
            nt_node = {"symbol": prod.rhs_nonterminal, "kind": "nonterminal", "children": [], "production_used": None}
            current["children"] = [terminal_node, nt_node]
            current = nt_node
        else:
            terminal_node = {"symbol": prod.terminal, "kind": "terminal", "children": [], "production_used": None}
            current["children"] = [terminal_node]
            current = None
    return root


# --- Reference grammars used across Arc 5 missions/Sandbox ------------------

GRAMMAR_A_OR_B, _ = build_grammar(
    nonterminals=["S"], terminals=["a", "b"],
    raw_productions=[("S", ["a", "S"]), ("S", ["b"])],
    start="S",
)  # S -> aS | b  (spec S18's opening example: b, ab, aab, aaab, ...)

GRAMMAR_A_STAR_B, _ = build_grammar(
    nonterminals=["S"], terminals=["a", "b"],
    raw_productions=[("S", ["a", "S"]), ("S", ["b"])],
    start="S",
)  # same shape as above - the regex/grammar common-language pair (spec S26)

GRAMMAR_ENDS_IN_1, _ = build_grammar(
    nonterminals=["S"], terminals=["0", "1"],
    raw_productions=[("S", ["0", "S"]), ("S", ["1", "S"]), ("S", ["1"])],
    start="S",
)  # S -> 0S | 1S | 1  (spec S44's integrated example: binary strings ending in 1)
