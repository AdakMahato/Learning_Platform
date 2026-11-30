"""Arc 12 ("Same Language, Different Machine") - the CFG -> NPDA
construction, built on Arc 10's frozen Grammar model and Arc 9's frozen
PDA/Stack model, reusing both unmodified.

CONSTRUCTION (derived directly from this repo's own PDATransition/Stack
conventions - see toc_stack_model.py's documented replacement orientation:
`replacement[-1]` becomes the new stack top):

    Two states only:

        q_start  - fires exactly once, pushes the grammar's start symbol
                   on top of the bottom marker, then moves to q_loop and
                   is never revisited (this is what prevents the
                   "re-push S after acceptance" bug: q_start's transition
                   requires being IN q_start, which the machine leaves
                   permanently after its one firing).
        q_loop   - every other transition lives here.

    For every production A -> X1 X2 ... Xk (k may be 0, i.e. an epsilon
    production):

        (q_loop, EPSILON, required_top=A, q_loop, replacement=(Xk,...,X1))

        so that X1 - the LEFTMOST symbol, the one that must be processed
        FIRST - ends up on top (replacement[-1] == X1). k == 0 gives
        replacement == (), a pure pop: the epsilon production discharges
        the obligation with no further work and no input consumed.

        Multiple productions for the same A become SIBLING epsilon
        transitions (same from_state, same required_top) - genuinely
        nondeterministic by construction, which
        toc_pda_model.find_nondeterminism correctly flags (multiple
        epsilon transitions competing at the same (state, top) pair).

    For every terminal a in the grammar's terminal alphabet:

        (q_loop, a, required_top=a, q_loop, replacement=())

        Reads a, requires a to already be the stack's top (i.e. some
        earlier production expansion put it there), pops it. A mismatched
        top or exhausted input simply yields no applicable transition for
        this rule at that configuration - the branch is a dead end,
        exactly the "must not incorrectly proceed" requirement.

    Acceptance: ACCEPT_EMPTY_STACK. Once every real symbol above the
    bottom marker has been expanded-and-matched away, the stack holds
    only the bottom marker; since the bottom marker is a FRESH symbol
    that no production or terminal-matching rule ever targets as a
    required_top, there is no further applicable transition once that
    happens - the accepting configuration is automatically a dead end
    (a leaf), which is what toc_pda_model.tree_leaf_verdicts requires to
    ever recognize a node as "accept" (it only evaluates LEAVES).

SCOPE (documented, not silently assumed): toc_pda_model's own
`applicable_transitions` matches input via `remaining_input[0] ==
t.input_symbol` - single-character comparison. This construction
therefore requires every terminal in the grammar's alphabet to be exactly
one character. This is checked and reported, never silently violated.

CONSTRUCTION DETERMINISM (never confused with MACHINE nondeterminism,
spec S45): given the same grammar, this function always produces the
same states/transitions in the same order - the q_start transition
first, then one transition per production in the grammar's own declared
`productions` order, then one transition per terminal in SORTED order
(terminals is a frozenset with no inherent order). The MACHINE itself can
still be nondeterministic (multiple epsilon choices at runtime); that is
a property of the constructed PDA, not of how deterministically we build
it.
"""

from __future__ import annotations

from dataclasses import dataclass

from components.theory_of_computation import toc_cfg_model as m
from components.theory_of_computation import toc_pda_model as p

Q_START = "q_start"
Q_LOOP = "q_loop"

SOURCE_START_INITIALIZATION = "start_initialization"
SOURCE_GRAMMAR_PRODUCTION = "grammar_production"
SOURCE_TERMINAL_MATCHING = "terminal_matching"


@dataclass(frozen=True)
class TranslationStep:
    """One constructed transition's provenance - kept as a SEPARATE
    sidecar structure (never mutating Arc 9's frozen PDATransition) so
    the UI can answer "why does this PDA transition exist?" without
    touching the frozen model at all."""
    transition: p.PDATransition
    source_type: str
    source_reference: str
    explanation: str


@dataclass(frozen=True)
class CFGToNPDAConstruction:
    grammar: m.Grammar
    pda: p.PDA
    steps: tuple[TranslationStep, ...]  # same length/order as pda.transitions
    bottom_marker: str


def _fresh_symbol(taken: set[str], base: str) -> str:
    if base not in taken:
        return base
    i = 1
    while f"{base}_{i}" in taken:
        i += 1
    return f"{base}_{i}"


def check_scope(grammar: m.Grammar) -> list[str]:
    """Structural preconditions this construction actually requires -
    checked explicitly and reported, never silently assumed (spec S113's
    "never fabricate a pseudo-general construction" discipline). The
    single-character-terminal requirement below is a direct consequence
    of toc_pda_model's course-wide, load-bearing single-character
    input-symbol convention - see that module's own docstring
    ("SINGLE-CHARACTER INPUT-SYMBOL CONVENTION") for the full rationale
    before changing or relaxing this check."""
    errors: list[str] = []
    multi_char = sorted(t for t in grammar.terminals if len(t) != 1)
    if multi_char:
        errors.append(
            f"This construction requires every terminal to be exactly one character "
            f"(toc_pda_model matches input one character at a time); found multi-character "
            f"terminal(s): {multi_char}."
        )
    return errors


def construct_npda_from_cfg(grammar: m.Grammar) -> tuple[CFGToNPDAConstruction | None, list[str]]:
    """The general CFG -> NPDA construction. Operates on ANY grammar
    meeting `check_scope`'s precondition - never a per-fixture special
    case. Returns (None, errors) if the grammar is out of scope, exactly
    mirroring Arc 11's `convert_to_gnf` honesty pattern."""
    errors = check_scope(grammar)
    if errors:
        return None, errors

    all_symbols = grammar.terminals | grammar.nonterminals
    bottom_marker = _fresh_symbol(set(all_symbols), "Z0")

    transitions: list[p.PDATransition] = []
    steps: list[TranslationStep] = []

    start_t = p.PDATransition(Q_START, None, bottom_marker, Q_LOOP, (bottom_marker, grammar.start))
    transitions.append(start_t)
    steps.append(TranslationStep(
        start_t, SOURCE_START_INITIALIZATION, "start",
        f"Push the grammar's start symbol '{grammar.start}' on top of the bottom marker, then enter the main loop.",
    ))

    for prod in grammar.productions:
        replacement = tuple(reversed(prod.rhs))
        t = p.PDATransition(Q_LOOP, None, prod.lhs, Q_LOOP, replacement)
        transitions.append(t)
        steps.append(TranslationStep(
            t, SOURCE_GRAMMAR_PRODUCTION, prod.text(),
            f"Production {prod.text()} - replace the obligation '{prod.lhs}' with its right-hand side, "
            f"leftmost symbol on top so it is processed first."
            if not prod.is_epsilon() else
            f"Production {prod.text()} - discharge the obligation '{prod.lhs}' with no further work and no input consumed.",
        ))

    for terminal in sorted(grammar.terminals):
        t = p.PDATransition(Q_LOOP, terminal, terminal, Q_LOOP, ())
        transitions.append(t)
        steps.append(TranslationStep(
            t, SOURCE_TERMINAL_MATCHING, terminal,
            f"Match terminal '{terminal}': consume it from input, pop it from the stack.",
        ))

    pda = p.PDA(
        states=[Q_START, Q_LOOP],
        input_alphabet=sorted(grammar.terminals),
        stack_alphabet=sorted(all_symbols) + [bottom_marker],
        bottom_marker=bottom_marker,
        start=Q_START,
        accept=set(),
        transitions=transitions,
        meanings={Q_START: "initializing: push the start symbol", Q_LOOP: "expanding obligations / matching terminals"},
    )
    return CFGToNPDAConstruction(grammar=grammar, pda=pda, steps=tuple(steps), bottom_marker=bottom_marker), []


ACCEPTANCE_MODE = p.ACCEPT_EMPTY_STACK
