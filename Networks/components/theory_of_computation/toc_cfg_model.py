"""Arc 10's authoritative context-free grammar model ("Build the Rules").

This is a deliberately GENERAL recursive CFG model - not to be confused
with `toc_grammar_model.py`, which is Arc 5's simplified right-linear
REGULAR grammar (RHS = one terminal, then at most one nonterminal in the
last position). Arc 5's model cannot express `S -> ( S ) S`, `E -> E + E`,
or any RHS with more than one nonterminal, so it cannot be extended or
reused here - Arc 10 needs its own model with unrestricted RHS sequences.
`grammar_tree_graph.py`'s rendering technique (not its code) is mirrored
in the new `parse_tree_graph.py`, the same way Arc 9's `pda_graph.py`
mirrored `dfa_graph.py`'s conventions without importing from it.

Grammar symbols are plain strings (`GrammarSymbol = str`) and MAY be
multi-character tokens (e.g. "id", "Expr") - the repository convention of
never splitting a token character-by-character is preserved throughout.
Whether a given string is a terminal or a nonterminal is never inferred
from spelling; it is always looked up against the `Grammar`'s own
declared `terminals`/`nonterminals` sets.

Epsilon is represented structurally, never as an ordinary terminal
character: a `Production` whose `rhs` is the empty tuple `()` IS the
epsilon production. No literal "ε" string is ever a member of a
grammar's terminal alphabet; "ε" only ever appears as a display string
(`Production.rhs_text()`) or as an explicit UI-facing epsilon leaf.

Every structure here is a frozen dataclass over tuples/frozensets, so a
`Grammar`, `Production`, or `ParseTree` can never be mutated in place and
can never alias with a sibling branch's structure by accident - the same
branch-isolation-by-construction discipline `toc_stack_model.Stack` uses
for Arc 9's nondeterministic PDA exploration, needed here for exploring
multiple candidate derivations/parse trees for the same string.
"""

from __future__ import annotations

from dataclasses import dataclass

GrammarSymbol = str
SententialForm = tuple[GrammarSymbol, ...]


class GrammarValidationError(Exception):
    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


@dataclass(frozen=True)
class Production:
    lhs: GrammarSymbol
    rhs: SententialForm  # empty tuple == epsilon production; never contains a literal "ε"

    def is_epsilon(self) -> bool:
        return len(self.rhs) == 0

    def rhs_text(self) -> str:
        return "".join(self.rhs) if self.rhs else "ε"

    def text(self) -> str:
        return f"{self.lhs} → {self.rhs_text()}"


@dataclass(frozen=True)
class Grammar:
    terminals: frozenset[GrammarSymbol]
    nonterminals: frozenset[GrammarSymbol]
    productions: tuple[Production, ...]  # canonical declared order - never re-sorted, never set-iterated
    start: GrammarSymbol

    def is_terminal(self, symbol: GrammarSymbol) -> bool:
        return symbol in self.terminals

    def is_nonterminal(self, symbol: GrammarSymbol) -> bool:
        return symbol in self.nonterminals

    def productions_for(self, nonterminal: GrammarSymbol) -> tuple[Production, ...]:
        return tuple(p for p in self.productions if p.lhs == nonterminal)

    def is_completed_form(self, form: SententialForm) -> bool:
        return all(self.is_terminal(s) for s in form)


def display_string(form: SententialForm) -> str:
    """Render a sentential form as a display string. Only meaningful for
    reading/UI purposes - never conflate this joined string with the
    sentential form object itself (spec: sentential form vs completed
    terminal string must remain distinguishable)."""
    return "".join(form)


# --- Structural validation (never raises on learner-malformed input) -------


def validate_grammar(grammar: Grammar) -> list[str]:
    """Check the invariants a `Grammar` must satisfy. Returns a list of
    human-readable error messages (empty if valid)."""
    errors: list[str] = []
    overlap = grammar.terminals & grammar.nonterminals
    if overlap:
        errors.append(f"Terminals and nonterminals must be disjoint sets; both declare: {sorted(overlap)}.")
    if grammar.start not in grammar.nonterminals:
        errors.append(f"Start symbol '{grammar.start}' must be a declared nonterminal.")
    for p in grammar.productions:
        if p.lhs not in grammar.nonterminals:
            errors.append(f"Production '{p.text()}' has left-hand side '{p.lhs}', which is not a declared nonterminal.")
        for sym in p.rhs:
            if sym not in grammar.terminals and sym not in grammar.nonterminals:
                errors.append(f"Production '{p.text()}' references undeclared symbol '{sym}'.")
    return errors


def build_grammar(
    nonterminals: list[GrammarSymbol],
    terminals: list[GrammarSymbol],
    raw_productions: list[tuple[GrammarSymbol, list[GrammarSymbol]]],
    start: GrammarSymbol,
) -> tuple[Grammar | None, list[str]]:
    """Build a `Grammar` from (lhs, rhs_tokens) pairs. Each `rhs_tokens`
    entry is an already-tokenized list of grammar symbols (never split
    character-by-character); `[]` or `["ε"]` both mean the epsilon
    production. Returns (grammar_or_None, error_messages) - never raises,
    so a learner-built grammar with mistakes can be reported structurally
    rather than crashing the app."""
    nt_set, t_set = frozenset(nonterminals), frozenset(terminals)
    errors: list[str] = []
    productions: list[Production] = []
    for lhs, rhs_tokens in raw_productions:
        if lhs not in nt_set:
            errors.append(f"Production left-hand side '{lhs}' must be exactly one declared nonterminal.")
            continue
        if rhs_tokens in ([], ["ε"]):
            productions.append(Production(lhs, ()))
            continue
        undeclared = [tok for tok in rhs_tokens if tok not in nt_set and tok not in t_set]
        if undeclared:
            errors.append(
                f"Production '{lhs} → {''.join(rhs_tokens)}' references undeclared symbol(s): {undeclared}."
            )
            continue
        productions.append(Production(lhs, tuple(rhs_tokens)))
    if errors:
        return None, errors
    grammar = Grammar(terminals=t_set, nonterminals=nt_set, productions=tuple(productions), start=start)
    structural_errors = validate_grammar(grammar)
    if structural_errors:
        return None, structural_errors
    return grammar, []


# --- Deterministic serialization (spec: deserialize(serialize(g)) == g) ----


def serialize_grammar(grammar: Grammar) -> dict:
    return {
        "terminals": sorted(grammar.terminals),
        "nonterminals": sorted(grammar.nonterminals),
        "productions": [{"lhs": p.lhs, "rhs": list(p.rhs)} for p in grammar.productions],
        "start": grammar.start,
    }


def deserialize_grammar(data: dict) -> Grammar:
    productions = tuple(Production(lhs=p["lhs"], rhs=tuple(p["rhs"])) for p in data["productions"])
    return Grammar(
        terminals=frozenset(data["terminals"]),
        nonterminals=frozenset(data["nonterminals"]),
        productions=productions,
        start=data["start"],
    )


# --- Reference grammars used across Arc 10 missions/Sandbox -----------------
# Families A-E, per the arc's own required-coverage list. Kept alongside
# the model (mirroring Arc 5's GRAMMAR_A_OR_B / Arc 9's reference PDAs).
# Alphabets deliberately match the SAME persistent Case File languages
# already investigated in Arc 7 (toc_finite_memory_model.CASE_ZERO_N_ONE_N/
# CASE_MIRROR/CASE_BALANCED_PARENS) and revisited in Arc 9 - continuing the
# same investigation with a new representation, never a duplicate case.

GRAMMAR_ANBN, _ = build_grammar(
    nonterminals=["S"], terminals=["0", "1"],
    raw_productions=[("S", ["0", "S", "1"]), ("S", ["ε"])],
    start="S",
)  # Family A: 0^n 1^n, n >= 0 (CASE_ZERO_N_ONE_N's language, spec's own S -> 0S1 | ε opening example)

GRAMMAR_BALANCED_PARENS, _ = build_grammar(
    nonterminals=["S"], terminals=["(", ")"],
    raw_productions=[("S", ["(", "S", ")", "S"]), ("S", ["ε"])],
    start="S",
)  # Family B: balanced parentheses

GRAMMAR_MIRROR_SEPARATOR, _ = build_grammar(
    nonterminals=["S"], terminals=["0", "1", "#"],
    raw_productions=[("S", ["0", "S", "0"]), ("S", ["1", "S", "1"]), ("S", ["#"])],
    start="S",
)  # Family C: w # reverse(w) for w in {0,1}*

GRAMMAR_AMBIGUOUS_ARITHMETIC, _ = build_grammar(
    nonterminals=["E"], terminals=["+", "*", "(", ")", "id"],
    raw_productions=[
        ("E", ["E", "+", "E"]), ("E", ["E", "*", "E"]), ("E", ["(", "E", ")"]), ("E", ["id"]),
    ],
    start="E",
)  # Family D: classic ambiguous arithmetic-expression grammar

GRAMMAR_EPSILON_LOOP, _ = build_grammar(
    nonterminals=["S"], terminals=[],
    raw_productions=[("S", ["S"]), ("S", ["ε"])],
    start="S",
)  # Family E1: S -> S | ε - a self-loop that must never hang bounded search

GRAMMAR_EXPLOSION, _ = build_grammar(
    nonterminals=["S"], terminals=[],
    raw_productions=[("S", ["S", "S"]), ("S", ["ε"])],
    start="S",
)  # Family E2: S -> SS | ε - branching-factor explosion that must never hang bounded search
