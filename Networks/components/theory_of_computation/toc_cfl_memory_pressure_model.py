"""Theory of Computation - Arc 13 model layer, part 3 ("When a Stack
Isn't Enough": memory pressure / obligation-timeline analysis).

Deliberately NOT a new execution engine: every event this module reports
is extracted directly from a REAL `toc_pda_model.DeterministicRunResult`
trace (or a real `AcceptanceSearchResult` witness path for a
nondeterministic machine) - never a second, parallel notion of what a
PDA "does". This is presentation/analysis over an already-correct,
already-tested execution, exactly the discipline the rest of this
course's synchronized-view components use (never recompute what the
model layer already computed).

EXPLORATORY, NOT A PROOF (master prompt S9/S33): an obligation timeline
is evidence for the learner's own intuition-building, never treated
anywhere in this module as an impossibility argument. Nothing here
concludes a language is not context-free; that is exclusively
toc_cfl_pumping_model's job.
"""

from __future__ import annotations

from dataclasses import dataclass

from components.theory_of_computation import toc_pda_model as pm


@dataclass(frozen=True)
class ObligationEvent:
    position: int          # how many input symbols had been consumed when this happened
    action: str             # "created" | "discharged"
    symbol: str              # the stack working symbol involved
    state: str                # the PDA state this happened in


def _input_position(w: str, remaining: str) -> int:
    return len(w) - len(remaining)


def extract_obligation_timeline(pda: pm.PDA, w: str, mode: str, max_steps: int = 500) -> list[ObligationEvent]:
    """Walks a REAL deterministic run's configuration trace and reports,
    for every step, which working stack symbol was discharged (popped)
    and/or created (pushed) - skipping pure structural no-ops (a
    transition whose replacement exactly reproduces the popped symbol,
    e.g. a bottom-marker self-check). Requires a deterministic PDA (the
    machine attempts this arc explores are hand-built by the learner and
    checked one path at a time, exactly like Arc 9's own
    run_deterministic-based components)."""
    result = pm.run_deterministic(pda, w, mode, max_steps=max_steps)
    events: list[ObligationEvent] = []
    for i, t in enumerate(result.transitions_used):
        if t is None:
            continue
        before = result.configurations[i]
        popped = t.required_top
        pushed = t.replacement
        position = _input_position(w, before.remaining_input)
        # toc_stack_model.replace_top always pops exactly `popped`, then
        # pushes every symbol of `pushed` in order. When pushed[0] ==
        # popped, the conventional reading (used throughout this course's
        # own reference PDAs, e.g. required_top='Z0' -> replacement=
        # ('Z0','A') for "push A") is that the popped symbol is being
        # KEPT in place and only the remaining pushed symbols are newly
        # created on top - never double-counted as one discharge plus a
        # re-creation of the same instance.
        if pushed and pushed[0] == popped:
            newly_created = pushed[1:]
            truly_discharged = False
        else:
            newly_created = pushed
            truly_discharged = True
        if truly_discharged and popped != pda.bottom_marker:
            events.append(ObligationEvent(position, "discharged", popped, t.from_state))
        for sym in newly_created:
            if sym != pda.bottom_marker:
                events.append(ObligationEvent(position, "created", sym, t.to_state))
    return events


@dataclass(frozen=True)
class ObligationSpan:
    symbol: str
    created_at: int
    discharged_at: int | None  # None if never discharged within this run


def obligation_spans(events: list[ObligationEvent]) -> list[ObligationSpan]:
    """Pairs each 'created' event with its matching later 'discharged'
    event for the SAME symbol, LIFO order (the most recently created
    unmatched obligation of that symbol is the one a pop discharges -
    exactly the stack's own access discipline). Symbols never discharged
    by the end of the run get discharged_at=None, honestly."""
    open_stack: dict[str, list[int]] = {}
    spans: list[ObligationSpan] = []
    pending: dict[str, list[ObligationSpan]] = {}
    for ev in events:
        if ev.action == "created":
            open_stack.setdefault(ev.symbol, []).append(ev.position)
        elif ev.action == "discharged":
            starts = open_stack.get(ev.symbol)
            if starts:
                created_at = starts.pop()
                spans.append(ObligationSpan(ev.symbol, created_at, ev.position))
            else:
                spans.append(ObligationSpan(ev.symbol, ev.position, ev.position))
    for symbol, starts in open_stack.items():
        for created_at in starts:
            spans.append(ObligationSpan(symbol, created_at, None))
    return spans


@dataclass(frozen=True)
class SymbolPressureSummary:
    symbol: str
    max_concurrent: int  # the largest number of that symbol simultaneously "open" (unresolved) during the run


def concurrent_pressure(events: list[ObligationEvent]) -> dict[str, int]:
    """For each distinct working symbol, the maximum number of
    simultaneously-open (created-but-not-yet-discharged) obligations
    observed during the run - a real, computed number (never a
    decorative estimate), reflecting exactly how much of that symbol the
    stack had to hold onto at the run's most demanding moment."""
    current: dict[str, int] = {}
    peak: dict[str, int] = {}
    for ev in events:
        if ev.action == "created":
            current[ev.symbol] = current.get(ev.symbol, 0) + 1
            peak[ev.symbol] = max(peak.get(ev.symbol, 0), current[ev.symbol])
        elif ev.action == "discharged":
            current[ev.symbol] = max(0, current.get(ev.symbol, 0) - 1)
    return peak
