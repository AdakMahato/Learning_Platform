"""Depth stage CC14-M7-D1: a stateful story whose choices change a world and whose consequences arrive later.

A night at Station 12 as a turn-based interactive fiction. The world is a small state (turn, pressure, vent, turns the vent has been open, crew at the station, turns until the crew returns, inspected).
Every choice changes the state, then one turn passes by fixed rules; the vent that was a good idea one turn ago can ice up two turns later (a *delayed consequence*), and waiting is a loop that
drifts toward failure. Because the state space is tiny, `explore` enumerates every reachable state and checks invariants, dead ends and which endings can be reached. Rule *variants* are
deliberately broken versions used to see how an exhaustive check reports a broken world. Deterministic: the same choices always give the same story."""

from __future__ import annotations

from collections import deque
from functools import lru_cache

T_MAX = 8
START = {"turn": 0, "pressure": 5, "vent": 0, "vent_turns": 0, "crew": 1, "away": 0, "inspected": 0}
FIELDS = ("turn", "pressure", "vent", "vent_turns", "crew", "away", "inspected")
ACTIONS = ("open", "close", "wait", "dispatch")
ACTION_TEXT = {"open": "Open the vent", "close": "Close the vent", "wait": "Wait one turn and watch the gauge", "dispatch": "Send the crew to inspect the compressor"}
ENDINGS = ("Handover", "Rupture", "Shutdown", "Shift ends unresolved")
ENDING_TEXT = {"Handover": "The crew has inspected and the pressure is safe: you hand over a stable station.",
               "Rupture": "The pressure reaches 9 and a seal ruptures.",
               "Shutdown": "The vent has been open for three turns in a row, iced open, and the low-pressure trip shuts the compressor down.",
               "Shift ends unresolved": "Eight turns have passed without a safe handover or a failure; the day shift inherits the problem."}
VARIANTS = {"design": "As designed",
            "crew_lost": "Bug: the crew that went to inspect never returns",
            "no_icing": "Change: the vent never ices open (the delayed consequence is removed)"}
INVARIANTS = {"pressure_range": "pressure stays between 0 and 10", "vent_count": "the open-vent counter is zero whenever the vent is closed",
              "crew_conserved": "the crew is conserved: at the station or out inspecting, never lost", "turn_limit": "the turn counter never passes 8",
              "inspected_sticky": "once the compressor has been inspected it stays inspected"}


def key(s: dict) -> tuple:
    return tuple(s[f] for f in FIELDS)


def allowed(s: dict, variant: str = "design") -> list[str]:
    out = []
    if not s["vent"]:
        out.append("open")
    if s["vent"]:
        out.append("close")
    out.append("wait")
    if s["crew"] >= 1 and s["away"] == 0 and not s["inspected"]:
        out.append("dispatch")
    return out


def ending(s: dict, variant: str = "design") -> str | None:
    if s["pressure"] >= 9:
        return "Rupture"
    if variant != "no_icing" and s["vent_turns"] >= 3:
        return "Shutdown"
    if s["inspected"] and s["pressure"] <= 6:
        return "Handover"
    if s["turn"] >= T_MAX:
        return "Shift ends unresolved"
    return None


def step(s: dict, action: str, variant: str = "design") -> dict:
    """Apply one choice and let one turn pass. Raises ValueError for a choice that is not allowed in this state."""
    if action not in allowed(s, variant):
        raise ValueError(f"{action!r} is not available in this state")
    n = dict(s)
    if action == "open":
        n["vent"] = 1
    elif action == "close":
        n["vent"], n["vent_turns"] = 0, 0
    elif action == "dispatch":
        n["crew"] -= 1
        n["away"] = 2
    n["turn"] += 1
    n["pressure"] = min(10, max(0, n["pressure"] + (-1 if n["vent"] else 1) - (1 if action == "open" else 0)))
    if n["vent"]:
        n["vent_turns"] += 1
    if n["away"] > 0:
        n["away"] -= 1
        if n["away"] == 0:
            n["inspected"] = 1
            if variant != "crew_lost":
                n["crew"] += 1
    return n


def play(actions: list[str], variant: str = "design") -> dict:
    """Replay a sequence of choices from the start. Returns the list of states, the ending (or None) and where it stopped."""
    s, states, end = dict(START), [dict(START)], None
    for i, a in enumerate(actions):
        if end is not None:
            return {"states": states, "ending": end, "error": f"the story had already ended before choice {i + 1}"}
        try:
            s = step(s, a, variant)
        except ValueError as e:
            return {"states": states, "ending": None, "error": str(e)}
        states.append(s)
        end = ending(s, variant)
    return {"states": states, "ending": end, "error": None}


def violations(s: dict, prev: dict | None = None) -> list[str]:
    bad = []
    if not 0 <= s["pressure"] <= 10:
        bad.append("pressure_range")
    if s["vent_turns"] > 0 and not s["vent"]:
        bad.append("vent_count")
    if s["crew"] + (1 if s["away"] > 0 else 0) != 1:
        bad.append("crew_conserved")
    if s["turn"] > T_MAX:
        bad.append("turn_limit")
    if prev is not None and prev["inspected"] and not s["inspected"]:
        bad.append("inspected_sticky")
    return bad


@lru_cache(maxsize=None)
def explore(variant: str = "design") -> dict:
    """Breadth-first enumeration of every reachable state. Terminal states (an ending) are not expanded."""
    seen = {key(START): dict(START)}
    queue = deque([(dict(START), 0)])
    depth_of = {key(START): 0}
    endings: dict[str, int] = {}
    broken: dict[str, int] = {}
    dead_ends = 0
    min_depth: dict[str, int] = {}
    while queue:
        s, d = queue.popleft()
        end = ending(s, variant) if d > 0 else None
        if end is not None:
            endings[end] = endings.get(end, 0) + 1
            min_depth.setdefault(end, d)
            continue
        acts = allowed(s, variant)
        if not acts:
            dead_ends += 1
        for a in acts:
            n = step(s, a, variant)
            for v in violations(n, s):
                broken[v] = broken.get(v, 0) + 1
            if key(n) not in seen:
                seen[key(n)] = n
                depth_of[key(n)] = d + 1
                queue.append((n, d + 1))
    return {"states": len(seen), "endings": dict(sorted(endings.items())), "unreachable": [e for e in ENDINGS if e not in endings], "dead_ends": dead_ends,
            "violations": dict(sorted(broken.items())), "min_steps": min_depth}


# the five sequences of the gate (design rules)
SEQUENCES = {"s1": ["dispatch", "open"], "s2": ["wait", "wait", "wait", "wait"], "s3": ["open", "wait", "wait"],
             "s4": ["open", "close", "open", "close", "open", "close", "open", "close"], "s5": ["open", "dispatch", "wait"]}
