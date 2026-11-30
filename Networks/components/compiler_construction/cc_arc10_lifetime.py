"""Scope events and lifetimes, DERIVED from the executed instruction sequence and the lexical scope tree (never typed in).

Walking the executed steps of the Arc 9 interpreter:
    * the first executed instruction inside a block ENTERS its scope and ALLOCATES the symbols declared directly in it (allocated, uninitialized);
    * the first WRITE to a symbol ACTIVATES it (initialized: a declaration's initializing store);
    * the first executed instruction outside a block EXITS its scope and DEACTIVATES its symbols (last declared first);
    * at the end of the run every scope still open exits.
Temporaries are allocated with the frame (step 0), become active at their defining step and live to the end of the run.

SCOPE (where a name can be used) and LIFETIME (when its storage is active) are derived separately here; in ForgeLang V1's brace blocks they happen to
coincide, which is a property of V1, not a law.
"""

from __future__ import annotations

from components.compiler_construction import cc_arc9_ir_model as ir
from components.compiler_construction import cc_arc10_handoff as H
from components.compiler_construction.cc_arc10_model import (ACTIVATE, ALLOCATE, DEACTIVATE, ENTER_SCOPE, EXIT_SCOPE, Event, Interval, LifetimeModel)


def derive(inp: H.RuntimeInput) -> tuple[LifetimeModel, tuple[Event, ...]]:
    if not inp.ready:
        return LifetimeModel(()), ()
    n = inp.n_steps
    events: list[Event] = []
    enter: dict[str, int] = {}
    act: dict[str, int] = {}
    exit_: dict[str, int] = {}
    t_act: dict[str, int] = {}
    stack: list[str] = []

    def leave(k: int) -> None:
        sc = stack.pop()
        events.append(Event(k, EXIT_SCOPE, scope=sc))
        for sym in reversed(inp.scope(sc).symbols):
            if sym in enter and sym not in exit_:
                exit_[sym] = k
                events.append(Event(k, DEACTIVATE, scope=sc, owner=sym))

    for k, pc in enumerate(inp.pcs):
        chain = list(inp.chain(inp.scope_of_instr[pc]))
        while stack and stack != chain[:len(stack)]:
            leave(k)
        for sc in chain[len(stack):]:
            stack.append(sc)
            events.append(Event(k, ENTER_SCOPE, scope=sc))
            for sym in inp.scope(sc).symbols:
                enter[sym] = k
                events.append(Event(k, ALLOCATE, scope=sc, owner=sym))
        ins = inp.unit.instructions[pc]
        if ins.kind == ir.WRITE and ins.a.sid in enter and ins.a.sid not in act:
            act[ins.a.sid] = k
            events.append(Event(k, ACTIVATE, scope=inp.symbol(ins.a.sid).scope_id if inp.symbol(ins.a.sid) else None, owner=ins.a.sid))
        d = ins.defines()
        if d is not None and d.name not in t_act:
            t_act[d.name] = k
    while stack:
        leave(n)
    intervals = [Interval(s.sid, enter.get(s.sid), act.get(s.sid), exit_.get(s.sid)) for s in inp.symbols]
    intervals += [Interval(t.name, 0, t_act.get(t.name), n) for t in inp.temps]
    return LifetimeModel(tuple(intervals), n), tuple(events)


def scope_events(events: tuple[Event, ...]) -> tuple[Event, ...]:
    return tuple(e for e in events if e.kind in (ENTER_SCOPE, EXIT_SCOPE))


def lifetime_events(events: tuple[Event, ...]) -> tuple[Event, ...]:
    return tuple(e for e in events if e.kind in (ACTIVATE, DEACTIVATE))


def scope_stack_at(events: tuple[Event, ...], step: int) -> tuple[str, ...]:
    """The logical scope stack (root first) while step `step` executes."""
    stack: list[str] = []
    for e in events:
        if e.step > step:
            break
        if e.kind == ENTER_SCOPE:
            stack.append(e.scope)
        elif e.kind == EXIT_SCOPE and e.step <= step and stack:
            stack.remove(e.scope)
    return tuple(stack)
