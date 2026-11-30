"""Theory of Computation - Arc 14 model layer, part 1 ("Give It a Tape":
the Turing machine and its tape memory).

A genuine, independent machine model - never a PDA with its stack swapped
for a tape. The load-bearing difference from every earlier machine model
in this course is the MEMORY STRUCTURE itself (spec S4): a PDA's stack is
restricted to LIFO access at one end; a TM's tape is an unbounded,
freely-revisitable, freely-rewritable workspace addressed by an integer
position, with a single head that can move in either direction and land
on any previously-visited cell again.

SPARSE TAPE DISCIPLINE (spec S29/S59): the tape is never represented as a
giant fixed-size list. `Tape.cells` holds only the cells some transition
has actually written a non-blank symbol to; any other position - including
every position not yet visited at all - reads as `Tape.blank` implicitly.
This keeps memory proportional to the number of REAL writes a computation
performs, not to some arbitrary "tape length," and supports negative
positions for free (a genuinely two-way-infinite tape), exactly like a
Python dict naturally would.

IMMUTABILITY / BRANCH-ISOLATION DISCIPLINE (spec S15/S51, the same
discipline `toc_stack_model.Stack` and `toc_pda_model.Configuration`
already establish for Arc 9): `Tape` is a frozen dataclass; `write()`
never mutates `self.cells` in place - it always builds a brand-new dict
and returns a brand-new `Tape`. Two nondeterministic branches that diverge
from the same tape can therefore never alias each other's later writes,
by construction, not by convention.

FORMAL MACHINE TUPLE: M = (Q, Σ, Γ, δ, q0, q_accept, q_reject) - `states`,
`input_alphabet`, `tape_alphabet`, `transitions` (encoding δ), `start`,
`accept_state`, `reject_state`. Γ (tape_alphabet) always includes the
blank symbol and typically extends Σ (input_alphabet) with extra working
symbols (spec S27's "the tape alphabet must be at least as rich as the
input alphabet, plus blank, plus any markers the machine needs").

HALTING CONVENTION (spec S31/S61's non-halting guardrail, honored here at
the engine level so no UI component can misrepresent it): a computation
HALTS by reaching `accept_state` or `reject_state`, OR IMPLICITLY rejects
by reaching a configuration with no applicable transition (the standard
"undefined transition means reject" convention - both are reported as
REJECTED, never conflated with "the simulator gave up"). A bounded
simulation that has not reached either after `max_steps` reports
TRUNCATED - an observational fact about the simulator's bound, never a
semantic verdict about the machine. `STATUS_TRUNCATED` must always be
checked before treating a non-accept result as a real rejection.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

LEFT = "L"
RIGHT = "R"
STAY = "S"
DIRECTIONS = (LEFT, RIGHT, STAY)

DEFAULT_BLANK = "_"

STATUS_ACCEPTED = "ACCEPTED"
STATUS_REJECTED = "REJECTED"
STATUS_RUNNING = "RUNNING"
STATUS_TRUNCATED = "TRUNCATED"
STATUS_AMBIGUOUS = "AMBIGUOUS"
STATUS_INVALID = "INVALID"


@dataclass(frozen=True)
class Tape:
    """A sparse, two-way-infinite tape. `cells[position]` holds a written
    symbol; any position absent from `cells` reads as `blank` (spec S29).
    Never mutated in place (spec S15) - `write` always returns a new Tape
    over a freshly-built dict."""
    cells: dict[int, str] = field(default_factory=dict)
    blank: str = DEFAULT_BLANK

    def read(self, position: int) -> str:
        return self.cells.get(position, self.blank)

    def write(self, position: int, symbol: str) -> "Tape":
        new_cells = dict(self.cells)
        if symbol == self.blank:
            new_cells.pop(position, None)  # writing blank is equivalent to erasing - keeps `cells` truly sparse
        else:
            new_cells[position] = symbol
        return Tape(new_cells, self.blank)

    def written_positions(self) -> list[int]:
        return sorted(self.cells)

    def bounds(self) -> tuple[int, int]:
        """(leftmost, rightmost) written position, or (0, 0) if the tape
        has never been written to - used only for display windows, never
        for semantics (an unwritten cell is still a real blank cell)."""
        if not self.cells:
            return (0, 0)
        positions = self.cells.keys()
        return (min(positions), max(positions))

    def to_string(self, start: int, end: int) -> str:
        """Contiguous rendering of positions [start, end] inclusive -
        for display and for independent-predicate comparison against a
        plain Python string, never used inside the execution engine
        itself (which always addresses the tape by integer position)."""
        return "".join(self.read(p) for p in range(start, end + 1))


def tape_from_string(w: str, blank: str = DEFAULT_BLANK) -> Tape:
    """The starting tape for input `w`: written at positions 0..len(w)-1,
    blank everywhere else - the standard TM input convention."""
    cells = {i: ch for i, ch in enumerate(w) if ch != blank}
    return Tape(cells, blank)


@dataclass(frozen=True)
class TMTransition:
    """One structured TM transition - never a free-form string a learner
    must type. `direction` is one of LEFT/RIGHT/STAY."""
    from_state: str
    read_symbol: str
    write_symbol: str
    direction: str
    to_state: str

    def label(self) -> str:
        return f"{self.read_symbol}→{self.write_symbol},{self.direction}"


@dataclass
class TM:
    states: list[str] = field(default_factory=list)
    input_alphabet: list[str] = field(default_factory=list)
    tape_alphabet: list[str] = field(default_factory=list)
    blank: str = DEFAULT_BLANK
    start: str | None = None
    accept_state: str | None = None
    reject_state: str | None = None
    transitions: list[TMTransition] = field(default_factory=list)
    meanings: dict[str, str] = field(default_factory=dict)

    def formal_label(self, state: str) -> str:
        return f"q{self.states.index(state)}"


@dataclass(frozen=True)
class Configuration:
    """(state, tape, head, step) - the central object of Arc 14, mirroring
    Arc 9's own Configuration: every TM execution is a sequence of these,
    connected by transitions."""
    state: str
    tape: Tape
    head: int
    step: int = 0

    def read_symbol(self) -> str:
        return self.tape.read(self.head)


def start_configuration(tm: TM, w: str) -> Configuration:
    if tm.start is None:
        raise ValueError("TM has no start state")
    return Configuration(tm.start, tape_from_string(w, tm.blank), 0, 0)


# ============================================================================
# Structural validation (spec S27/S60: never silently run a malformed
# machine - same "structured diagnostics, never a bare bool" discipline as
# toc_pda_model.find_nondeterminism / toc_dfa_model.validate).
# ============================================================================


def validate(tm: TM) -> list[str]:
    issues: list[str] = []
    state_set = set(tm.states)
    if tm.start is None or tm.start not in state_set:
        issues.append(f"start state {tm.start!r} is not one of the machine's declared states")
    if tm.accept_state is None or tm.accept_state not in state_set:
        issues.append(f"accept state {tm.accept_state!r} is not one of the machine's declared states")
    if tm.reject_state is None or tm.reject_state not in state_set:
        issues.append(f"reject state {tm.reject_state!r} is not one of the machine's declared states")
    if tm.accept_state == tm.reject_state and tm.accept_state is not None:
        issues.append("accept state and reject state must be different states")
    if tm.blank not in tm.tape_alphabet:
        issues.append(f"blank symbol {tm.blank!r} must be a member of the tape alphabet")
    for sym in tm.input_alphabet:
        if sym not in tm.tape_alphabet:
            issues.append(f"input symbol {sym!r} must also be a member of the tape alphabet")
    if tm.blank in tm.input_alphabet:
        issues.append("the blank symbol must not be a member of the input alphabet")
    for t in tm.transitions:
        if t.from_state not in state_set:
            issues.append(f"transition references unknown from_state {t.from_state!r}")
        if t.to_state not in state_set:
            issues.append(f"transition references unknown to_state {t.to_state!r}")
        if t.read_symbol not in tm.tape_alphabet:
            issues.append(f"transition reads symbol {t.read_symbol!r} outside the tape alphabet")
        if t.write_symbol not in tm.tape_alphabet:
            issues.append(f"transition writes symbol {t.write_symbol!r} outside the tape alphabet")
        if t.direction not in DIRECTIONS:
            issues.append(f"transition has invalid direction {t.direction!r} (must be one of {DIRECTIONS})")
        if t.from_state in (tm.accept_state, tm.reject_state):
            issues.append(f"a transition is defined out of the halting state {t.from_state!r} - halting states never transition further")
    return issues


def is_valid(tm: TM) -> bool:
    return len(validate(tm)) == 0


def find_nondeterminism(tm: TM) -> list[str]:
    """Structured diagnostics for every (state, read_symbol) pair with more
    than one defined transition - the deterministic engine below refuses
    to silently pick one; see `step_once`'s "ambiguous" status."""
    issues: list[str] = []
    by_key: dict[tuple[str, str], list[TMTransition]] = {}
    for t in tm.transitions:
        by_key.setdefault((t.from_state, t.read_symbol), []).append(t)
    for (state, symbol), group in by_key.items():
        if len(group) > 1:
            issues.append(f"At state {state!r} reading {symbol!r}: {len(group)} transitions are defined - nondeterministic.")
    return issues


def is_deterministic(tm: TM) -> bool:
    return len(find_nondeterminism(tm)) == 0


# ============================================================================
# Deterministic execution (spec S30: one step, one configuration - real
# engine output, never fabricated trace data for a UI to display).
# ============================================================================


def applicable_transitions(tm: TM, config: Configuration) -> list[TMTransition]:
    symbol = config.read_symbol()
    return [t for t in tm.transitions if t.from_state == config.state and t.read_symbol == symbol]


def apply_transition(config: Configuration, transition: TMTransition) -> Configuration:
    new_tape = config.tape.write(config.head, transition.write_symbol)
    if transition.direction == LEFT:
        new_head = config.head - 1
    elif transition.direction == RIGHT:
        new_head = config.head + 1
    else:
        new_head = config.head
    return Configuration(transition.to_state, new_tape, new_head, config.step + 1)


@dataclass(frozen=True)
class DeterministicStepResult:
    status: str  # "stepped" | "halted_accept" | "halted_reject" | "stuck_reject" | "ambiguous"
    configuration: Configuration | None
    transition: TMTransition | None
    ambiguous_transitions: tuple[TMTransition, ...] = ()


def step_once(tm: TM, config: Configuration) -> DeterministicStepResult:
    """One step of the real execution semantics (spec S30):
    1. already halted (accept/reject state) -> report that, no further move;
    2. no applicable transition -> IMPLICIT reject (spec S31's documented
       convention - undefined transition means reject, never "stuck" left
       unclassified);
    3. more than one applicable transition -> "ambiguous", never silently
       resolved (this machine is not actually deterministic here);
    4. exactly one -> apply it."""
    if config.state == tm.accept_state:
        return DeterministicStepResult("halted_accept", config, None)
    if config.state == tm.reject_state:
        return DeterministicStepResult("halted_reject", config, None)
    options = applicable_transitions(tm, config)
    if not options:
        return DeterministicStepResult("stuck_reject", config, None)
    if len(options) > 1:
        return DeterministicStepResult("ambiguous", None, None, tuple(options))
    t = options[0]
    return DeterministicStepResult("stepped", apply_transition(config, t), t)


@dataclass(frozen=True)
class DeterministicRunResult:
    configurations: tuple[Configuration, ...]
    transitions_used: tuple[TMTransition | None, ...]  # one fewer than configurations
    status: str  # STATUS_ACCEPTED | STATUS_REJECTED | STATUS_TRUNCATED | STATUS_AMBIGUOUS


def run_deterministic(tm: TM, w: str, max_steps: int = 1000) -> DeterministicRunResult:
    """Bounded simulation (spec S32/S61): `max_steps` is a SIMULATOR bound,
    never a semantic claim. Reaching it without halting is reported as
    STATUS_TRUNCATED - "the observed run did not halt within this bound,"
    never "rejected" and never "will never halt.\""""
    config = start_configuration(tm, w)
    configs = [config]
    transitions: list[TMTransition | None] = []
    for _ in range(max_steps):
        result = step_once(tm, config)
        if result.status == "halted_accept":
            return DeterministicRunResult(tuple(configs), tuple(transitions), STATUS_ACCEPTED)
        if result.status in ("halted_reject", "stuck_reject"):
            return DeterministicRunResult(tuple(configs), tuple(transitions), STATUS_REJECTED)
        if result.status == "ambiguous":
            return DeterministicRunResult(tuple(configs), tuple(transitions), STATUS_AMBIGUOUS)
        config = result.configuration
        transitions.append(result.transition)
        configs.append(config)
    return DeterministicRunResult(tuple(configs), tuple(transitions), STATUS_TRUNCATED)


def tape_window(config: Configuration, margin: int = 2) -> tuple[int, int]:
    """A display window [start, end] covering every written cell plus the
    head plus `margin` cells of context on each side - never the whole
    conceptual infinite tape (spec S58: every visual must come from real
    tape data, but that does not mean rendering unbounded blanks)."""
    lo, hi = config.tape.bounds()
    lo = min(lo, config.head)
    hi = max(hi, config.head)
    return (lo - margin, hi + margin)
