"""Theory of Computation - Arc 15 model layer, part 2 (dovetailing: the
operational engine behind "L decidable iff L and complement(L) are both
recognizable").

Runs two REAL `toc_tm_model` executions in lock-step, one step of each per
round, using two independent `toc_tm_model.Configuration` objects (no new
execution semantics - this module only interleaves the existing engine).
If the two supplied machines genuinely recognize complementary languages,
then for every input exactly one of them eventually accepts, so the
alternating procedure eventually halts with the correct membership
answer - a real decider built out of two recognizers, never a fabricated
claim about a machine pair that has not actually been checked.

Only ACCEPT matters for either branch. A branch that halts without
accepting (explicit reject, or a genuinely stuck configuration) is simply
retired from further stepping - dovetailing is a purely additive scan for
"who accepts first," not a demand that both machines behave as deciders.
"""

from __future__ import annotations

from dataclasses import dataclass

from components.theory_of_computation import toc_tm_model as tm

STATUS_L_ACCEPTS = "L_ACCEPTS"
STATUS_COMPLEMENT_ACCEPTS = "COMPLEMENT_ACCEPTS"
STATUS_TRUNCATED = "TRUNCATED"


@dataclass(frozen=True)
class DovetailRound:
    round_number: int
    config_l: tm.Configuration | None  # None once that branch has retired
    config_notl: tm.Configuration | None


@dataclass(frozen=True)
class DovetailResult:
    status: str  # STATUS_L_ACCEPTS | STATUS_COMPLEMENT_ACCEPTS | STATUS_TRUNCATED
    rounds: tuple[DovetailRound, ...]
    rounds_used: int
    membership: bool | None  # True if w in L, False if w in complement(L), None if truncated


def dovetail(machine_l: tm.TM, machine_notl: tm.TM, w: str, max_rounds: int = 300) -> DovetailResult:
    config_l: tm.Configuration | None = tm.start_configuration(machine_l, w)
    config_notl: tm.Configuration | None = tm.start_configuration(machine_notl, w)
    rounds = [DovetailRound(0, config_l, config_notl)]

    for r in range(1, max_rounds + 1):
        if config_l is not None:
            if config_l.state == machine_l.accept_state:
                rounds.append(DovetailRound(r, config_l, config_notl))
                return DovetailResult(STATUS_L_ACCEPTS, tuple(rounds), r, True)
            step = tm.step_once(machine_l, config_l)
            if step.status == "stepped":
                config_l = step.configuration
            else:
                config_l = None  # halted without accepting, or ambiguous - retire this branch
        if config_notl is not None:
            if config_notl.state == machine_notl.accept_state:
                rounds.append(DovetailRound(r, config_l, config_notl))
                return DovetailResult(STATUS_COMPLEMENT_ACCEPTS, tuple(rounds), r, False)
            step = tm.step_once(machine_notl, config_notl)
            if step.status == "stepped":
                config_notl = step.configuration
            else:
                config_notl = None
        rounds.append(DovetailRound(r, config_l, config_notl))
        if config_l is None and config_notl is None:
            break  # both branches retired without accepting - neither machine actually recognizes its language

    return DovetailResult(STATUS_TRUNCATED, tuple(rounds), len(rounds) - 1, None)


# ============================================================================
# ARC 15 REMEDIATION ADDITIONS (additive; `dovetail` above is unchanged).
#
# `race` takes the SCHEDULE as a parameter, so the learner can build, compare and break schedulers. The two machines run as
# independent `Configuration` objects - stepping one never touches the other.
# ============================================================================

OUTCOME_A_ACCEPTS = "A_ACCEPTS"
OUTCOME_B_ACCEPTS = "B_ACCEPTS"
OUTCOME_NO_ANSWER = "NO_ANSWER_WITHIN_BUDGET"      # a statement about the budget, never about the machines
OUTCOME_BOTH_RETIRED = "BOTH_RETIRED_WITHOUT_ACCEPTING"


@dataclass(frozen=True)
class RaceEvent:
    tick: int                       # 1-based count of machine steps taken so far (both machines together)
    who: str                        # "A" | "B"
    steps_a: int
    steps_b: int
    state_a: str | None
    state_b: str | None             # None once that machine has halted without accepting


@dataclass(frozen=True)
class RaceResult:
    outcome: str
    winner: str | None
    ticks: int
    steps_a: int
    steps_b: int
    events: tuple[RaceEvent, ...]
    schedule: str
    fair: bool                      # does the schedule give BOTH machines unboundedly many steps?
    budget: int


def schedule_is_fair(pattern: str) -> bool:
    """A repeating pattern is fair iff it contains both A and B (each then gets infinitely many steps)."""
    return "A" in pattern and "B" in pattern and set(pattern) <= {"A", "B"}


def race(machine_a: tm.TM, machine_b: tm.TM, w: str, pattern: str = "AB", budget: int = 200) -> RaceResult:
    """Run the two machines on `w`, one step of whoever the repeating `pattern` names per tick, for at most `budget` ticks.
    A machine accepts when it STANDS in its accept state; a machine that halts without accepting is retired and its turns pass.
    `pattern` is a nonempty string over {A, B} (e.g. 'AB', 'AAB', 'A'); the pattern 'A' never lets B move."""
    if not pattern or set(pattern) - {"A", "B"}:
        raise ValueError("pattern must be a nonempty string over {A, B}")
    cfg = {"A": tm.start_configuration(machine_a, w), "B": tm.start_configuration(machine_b, w)}
    machs = {"A": machine_a, "B": machine_b}
    steps = {"A": 0, "B": 0}
    events: list[RaceEvent] = []

    def snap(who: str, tick: int) -> RaceEvent:
        return RaceEvent(tick, who, steps["A"], steps["B"], cfg["A"].state if cfg["A"] else None, cfg["B"].state if cfg["B"] else None)

    for who in ("A", "B"):                       # an accepting START state is already an answer
        if cfg[who].state == machs[who].accept_state:
            return RaceResult(OUTCOME_A_ACCEPTS if who == "A" else OUTCOME_B_ACCEPTS, who, 0, 0, 0, (), pattern, schedule_is_fair(pattern), budget)
    for tick in range(1, budget + 1):
        if cfg["A"] is None and cfg["B"] is None:
            return RaceResult(OUTCOME_BOTH_RETIRED, None, tick - 1, steps["A"], steps["B"], tuple(events), pattern, schedule_is_fair(pattern), budget)
        who = pattern[(tick - 1) % len(pattern)]
        if cfg[who] is not None:
            result = tm.step_once(machs[who], cfg[who])
            if result.status == "stepped":
                cfg[who] = result.configuration
                steps[who] += 1
            else:
                cfg[who] = None                   # halted (reject / stuck) or ambiguous: retire
        events.append(snap(who, tick))
        if cfg[who] is not None and cfg[who].state == machs[who].accept_state:
            return RaceResult(OUTCOME_A_ACCEPTS if who == "A" else OUTCOME_B_ACCEPTS, who, tick, steps["A"], steps["B"], tuple(events), pattern, schedule_is_fair(pattern), budget)
    return RaceResult(OUTCOME_NO_ANSWER, None, budget, steps["A"], steps["B"], tuple(events), pattern, schedule_is_fair(pattern), budget)


def sequential(machine_a: tm.TM, machine_b: tm.TM, w: str, budget: int = 200) -> RaceResult:
    """Run A to completion, THEN B (the naive 'ask the first machine, then the second' plan). If A never halts, B never runs."""
    ra = race(machine_a, machine_b, w, "A", budget)
    if ra.outcome != OUTCOME_NO_ANSWER or not _a_has_halted(machine_a, w, budget):
        return ra                                  # A answered, or A is still running when the budget ends
    return race(machine_a, machine_b, w, "B", max(budget - ra.steps_a, 1))      # B gets whatever A did not use (A's own steps, not the idle ticks after it halted)


def _a_has_halted(machine_a: tm.TM, w: str, budget: int) -> bool:
    run = tm.run_deterministic(machine_a, w, budget)
    return run.status != tm.STATUS_TRUNCATED


def decide_by_race(machine_l: tm.TM, machine_notl: tm.TM, w: str, pattern: str = "AB", budget: int = 400) -> tuple[bool | None, RaceResult]:
    """L is decidable when L and its complement are both recognizable: A recognizes L, B recognizes the complement. Returns
    (membership, race) - membership is None when nobody accepted within the budget (which is NOT a verdict)."""
    r = race(machine_l, machine_notl, w, pattern, budget)
    return (True if r.winner == "A" else False if r.winner == "B" else None), r
