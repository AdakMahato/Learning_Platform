"""Compiler Construction Arc 3's derivation engine (Missions 3.2.9, 3.3).

This is explicitly NOT a parser (Part 20/3 of the Arc 3 spec). A parser
predicts which production to apply next from an incoming token stream -
that unresolved problem is Arc 4's. Here, the LEARNER chooses which
nonterminal to expand and which production to apply; the engine only
validates the chosen step and tracks the resulting sentential form. The one
automatic capability - `bounded_derive` - is a bounded backtracking search
used purely as fixture/oracle plumbing (grammar test bench derivability,
generating a reference derivation to check a learner's own attempt against),
never presented to the learner as "how parsing works".
"""

from __future__ import annotations

from dataclasses import dataclass

from components.compiler_construction.cc_arc3_grammar_model import EPSILON, Grammar, Production

SententialForm = tuple[str, ...]

MAX_DERIVATION_STEPS = 60
MAX_FORM_LENGTH = 40


@dataclass(frozen=True)
class StepResult:
    ok: bool
    new_form: SententialForm | None
    error: str | None


@dataclass(frozen=True)
class DerivationStep:
    form_before: SententialForm
    position: int
    production: Production
    form_after: SententialForm


@dataclass(frozen=True)
class DerivationTrace:
    start_form: SententialForm
    steps: tuple[DerivationStep, ...]

    @property
    def final_form(self) -> SententialForm:
        return self.steps[-1].form_after if self.steps else self.start_form


def leftmost_nonterminal(grammar: Grammar, form: SententialForm) -> int | None:
    for i, sym in enumerate(form):
        if grammar.is_nonterminal(sym):
            return i
    return None


def rightmost_nonterminal(grammar: Grammar, form: SententialForm) -> int | None:
    for i in range(len(form) - 1, -1, -1):
        if grammar.is_nonterminal(form[i]):
            return i
    return None


def apply_production(grammar: Grammar, form: SententialForm, position: int, production: Production) -> StepResult:
    """Validate and apply one derivation step. This is the ONLY place a
    step is accepted or rejected - both the learner-driven UI and the
    bounded-search oracle below go through it, so they can never disagree."""
    if position < 0 or position >= len(form):
        return StepResult(False, None, f"Position {position} is out of range for the current sentential form.")
    symbol = form[position]
    if not grammar.is_nonterminal(symbol):
        return StepResult(False, None, f"'{symbol}' at position {position} is a terminal - only nonterminals can be expanded.")
    if production.lhs != symbol:
        return StepResult(
            False, None,
            f"The selected production has left-hand side {production.lhs.upper()}, "
            f"but the selected symbol is {symbol.upper()}.",
        )
    if production not in grammar.productions_for(symbol):
        return StepResult(False, None, f"'{production.lhs} -> {production.rhs_display()}' is not a real production of this grammar.")
    new_form = form[:position] + production.rhs + form[position + 1:]
    if len(new_form) > MAX_FORM_LENGTH:
        return StepResult(False, None, "Exploration limit reached: this expansion would exceed the bounded sentential-form length.")
    return StepResult(True, new_form, None)


def sentential_form_display(form: SententialForm) -> str:
    return " ".join(form) if form else EPSILON


def is_terminal_string(grammar: Grammar, form: SententialForm) -> bool:
    return all(grammar.is_terminal(s) for s in form)


def yield_matches(form: SententialForm, target: tuple[str, ...]) -> bool:
    return form == target


# ---------------------------------------------------------------------------
# Bounded automatic derivation (oracle/fixture plumbing only - see module
# docstring). Leftmost, depth- and length-bounded backtracking search for
# ONE derivation that yields exactly `target_terminals`.
# ---------------------------------------------------------------------------

def bounded_derive(
    grammar: Grammar, target_terminals: tuple[str, ...], start_symbol: str | None = None,
    max_steps: int = MAX_DERIVATION_STEPS,
) -> DerivationTrace | None:
    start = (start_symbol or grammar.start_symbol,)
    steps: list[DerivationStep] = []

    def terminal_prefix_ok(form: SententialForm) -> bool:
        # Every terminal symbol already fixed in `form`, read left to right,
        # must match `target_terminals` at the same position - a cheap but
        # effective prune for this grammar's small size.
        ti = 0
        for sym in form:
            if grammar.is_terminal(sym):
                if ti >= len(target_terminals) or target_terminals[ti] != sym:
                    return False
                ti += 1
            else:
                break
        return True

    def search(form: SententialForm, depth: int) -> bool:
        if depth > max_steps or len(form) > MAX_FORM_LENGTH:
            return False
        if not terminal_prefix_ok(form):
            return False
        pos = leftmost_nonterminal(grammar, form)
        if pos is None:
            return form == target_terminals
        symbol = form[pos]
        for prod in grammar.productions_for(symbol):
            result = apply_production(grammar, form, pos, prod)
            if not result.ok:
                continue
            steps.append(DerivationStep(form, pos, prod, result.new_form))
            if search(result.new_form, depth + 1):
                return True
            steps.pop()
        return False

    if search(start, 0):
        return DerivationTrace(start, tuple(steps))
    return None


@dataclass(frozen=True)
class DerivabilityResult:
    derivable: bool
    trace: DerivationTrace | None
    reason: str | None = None


def check_derivability(grammar: Grammar, target_terminals: tuple[str, ...], start_symbol: str | None = None) -> DerivabilityResult:
    trace = bounded_derive(grammar, target_terminals, start_symbol=start_symbol)
    if trace is not None:
        return DerivabilityResult(True, trace)
    return DerivabilityResult(False, None, "No derivation within the bounded search reaches exactly this token sequence.")
