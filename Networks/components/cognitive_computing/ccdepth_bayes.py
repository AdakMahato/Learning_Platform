"""Depth stage CC9-M6-D1: reading conditional independence off a Bayesian network (d-separation) and checking it against exact numbers.

One six-variable teaching network (binary variables, stated probabilities) contains the three building blocks of a path: a chain O -> F -> A, a fork T <- F -> A and a collider F -> A <- M with a
descendant R of the collider. `d_separated` decides by path blocking; `dependence` decides by exact enumeration of the joint distribution. The two always agree for this network (the test suite
checks every pair and every conditioning set), which is the faithfulness the lesson relies on: the arrows are modelling assumptions, d-separation is only as true as they are, and an open path
means dependence is *possible*, not guaranteed for every choice of numbers. Nothing here is a real station or a real model."""

from __future__ import annotations

import itertools

VARS = ("O", "F", "M", "A", "T", "R")
MEANING = {"O": "overload logged", "F": "bearing fault", "M": "alarm sensor miscalibrated", "A": "vibration alarm raised", "T": "heat reading high", "R": "crew dispatched"}
PARENTS = {"O": (), "F": ("O",), "M": (), "A": ("F", "M"), "T": ("F",), "R": ("A",)}
# P(variable = 1 | parent values, in the order of PARENTS)
CPT = {"O": {(): 0.30},
       "F": {(1,): 0.40, (0,): 0.05},
       "M": {(): 0.15},
       "A": {(1, 1): 0.97, (1, 0): 0.90, (0, 1): 0.60, (0, 0): 0.05},
       "T": {(1,): 0.80, (0,): 0.15},
       "R": {(1,): 0.90, (0,): 0.05}}
POS = {"O": (0.0, 1.0), "F": (1.0, 1.0), "T": (1.0, 0.0), "A": (2.0, 1.0), "M": (2.0, 2.0), "R": (3.0, 1.0)}
EDGES = tuple((p, c) for c in VARS for p in PARENTS[c])
EPS = 1e-12


def p_var_given_parents(v: str, value: int, assign: dict) -> float:
    p1 = CPT[v][tuple(assign[p] for p in PARENTS[v])]
    return p1 if value == 1 else 1.0 - p1


def joint(assign: dict) -> float:
    out = 1.0
    for v in VARS:
        out *= p_var_given_parents(v, assign[v], assign)
    return out


def prob(query: dict, given: dict | None = None) -> float:
    """P(query | given) by summing the joint over every world that agrees with the fixed values."""
    given = given or {}
    fixed = {**given, **query}
    if any(given.get(k, v) != v for k, v in query.items()):
        return 0.0
    num = den = 0.0
    free = [v for v in VARS]
    for bits in itertools.product((0, 1), repeat=len(free)):
        w = dict(zip(free, bits))
        if any(w[k] != v for k, v in given.items()):
            continue
        j = joint(w)
        den += j
        if all(w[k] == v for k, v in fixed.items()):
            num += j
    return num / den if den > 0 else float("nan")


# ---------------------------------------------------------------------------------------- graph reading
def children(v: str) -> tuple[str, ...]:
    return tuple(c for c in VARS if v in PARENTS[c])


def descendants(v: str) -> set[str]:
    out, stack = set(), [v]
    while stack:
        for c in children(stack.pop()):
            if c not in out:
                out.add(c)
                stack.append(c)
    return out


def _neighbours(v: str) -> list[tuple[str, str]]:
    """(neighbour, '->' if the arrow leaves v, '<-' if it enters v)"""
    return [(c, "->") for c in children(v)] + [(p, "<-") for p in PARENTS[v]]


def paths(x: str, y: str) -> list[list[tuple[str, str]]]:
    """Every simple undirected path from x to y as [(node, arrow to the next node), ...]; the last node has arrow ''."""
    out: list[list[tuple[str, str]]] = []

    def walk(node: str, seen: tuple[str, ...], acc: list[tuple[str, str]]) -> None:
        if node == y:
            out.append(acc + [(y, "")])
            return
        for nxt, arrow in _neighbours(node):
            if nxt not in seen:
                walk(nxt, seen + (nxt,), acc + [(node, arrow)])

    if x != y:
        walk(x, (x,), [])
    return out


def junction(prev_arrow: str, node: str, next_arrow: str) -> str:
    """The kind of the junction at `node` on a path: chain, fork or collider (prev_arrow points into node when it is '->')."""
    if prev_arrow == "->" and next_arrow == "<-":
        return "collider"
    if prev_arrow == "<-" and next_arrow == "->":
        return "fork"
    return "chain"


def explain_path(path: list[tuple[str, str]], z: set[str]) -> dict:
    """Walk one path and report, for each inner node, its kind and whether the conditioning set blocks it there."""
    steps = []
    blocked = False
    for i in range(1, len(path) - 1):
        node = path[i][0]
        kind = junction(path[i - 1][1], node, path[i][1])
        if kind == "collider":
            opened = node in z or bool(descendants(node) & z)
            if node in z:
                why = f"{node} is a collider and is conditioned on, so it opens the path"
            elif opened:
                why = f"{node} is a collider and a descendant of it is conditioned on, so it opens the path"
            else:
                why = f"{node} is a collider and neither it nor a descendant is conditioned on, so it blocks the path"
            steps.append({"node": node, "kind": kind, "blocks": not opened, "why": why})
            blocked = blocked or not opened
        else:
            hit = node in z
            steps.append({"node": node, "kind": kind, "blocks": hit, "why": f"{node} is a {kind} node: it {'is' if hit else 'is not'} conditioned on, so it {'blocks' if hit else 'passes'} the path"})
            blocked = blocked or hit
    return {"nodes": [n for n, _ in path], "arrows": [a for _, a in path][:-1], "steps": steps, "blocked": blocked}


def d_separated(x: str, y: str, z: set[str] | frozenset = frozenset()) -> bool:
    z = set(z)
    if x in z or y in z or x == y:
        raise ValueError("x and y must be different and outside the conditioning set")
    return all(explain_path(p, z)["blocked"] for p in paths(x, y))


# ---------------------------------------------------------------------------------------- numbers
def dependence(x: str, y: str, z: set[str] | frozenset = frozenset()) -> dict:
    """For every assignment of the conditioning variables: P(y=1 | x=0, z), P(y=1 | x=1, z) and their gap. `max_gap` is the largest gap; independence means it is zero."""
    zs = sorted(set(z))
    rows = []
    for bits in itertools.product((0, 1), repeat=len(zs)):
        zv = dict(zip(zs, bits))
        if prob(zv) <= 0:
            continue
        p0 = prob({y: 1}, {**zv, x: 0})
        p1 = prob({y: 1}, {**zv, x: 1})
        rows.append({"z": zv, "p_y_given_x0": p0, "p_y_given_x1": p1, "gap": p1 - p0})
    return {"rows": rows, "max_gap": max(abs(r["gap"]) for r in rows), "independent": max(abs(r["gap"]) for r in rows) < 1e-9}


def verdict(x: str, y: str, z: set[str] | frozenset = frozenset()) -> dict:
    sep = d_separated(x, y, z)
    num = dependence(x, y, z)
    return {"d_separated": sep, "numerically_independent": num["independent"], "agree": sep == num["independent"], "max_gap": num["max_gap"],
            "paths": [explain_path(p, set(z)) for p in paths(x, y)], "rows": num["rows"]}


def explaining_away() -> dict:
    """The collider A: how much does learning that the sensor is miscalibrated change belief in a fault, once the alarm has fired?"""
    a = prob({"F": 1}, {"A": 1})
    am = prob({"F": 1}, {"A": 1, "M": 1})
    return {"prior_f": prob({"F": 1}), "p_f_given_a": a, "p_f_given_a_m": am, "p_f_given_m": prob({"F": 1}, {"M": 1})}


# the queries of the gate, fixed: (x, y, z, label)
GATE_QUERIES = {
    "q1": ("T", "A", (), "heat high and alarm raised, nothing else known"),
    "q2": ("T", "A", ("F",), "heat high and alarm raised, given the fault status"),
    "q3": ("F", "M", (), "fault and miscalibration, nothing else known"),
    "q4": ("F", "M", ("A",), "fault and miscalibration, given the alarm"),
    "q5": ("F", "M", ("R",), "fault and miscalibration, given only that a crew was dispatched"),
    "q6": ("O", "A", ("F",), "overload and alarm, given the fault status"),
}


def gate_verdicts() -> dict[str, str]:
    return {k: ("independent" if d_separated(x, y, set(z)) else "dependent") for k, (x, y, z, _) in GATE_QUERIES.items()}
