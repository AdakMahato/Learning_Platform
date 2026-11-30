"""Independent oracle for Arc 11 (does NOT import cc11_model): brute-force enumeration over the Cartesian product, its own AC-3 with an explicit list queue, its own recursive search that
counts tentative assignments, and a conflict-set check by testing every subset (not the deletion method). Problems are re-stated here as plain predicates."""

from __future__ import annotations

import operator
from itertools import combinations, product

OP = {"<": operator.lt, "!=": operator.ne}


def problem(vars_, dom, unary, binary):
    return dict(vars=list(vars_), dom={v: list(dom[v]) for v in vars_}, unary=list(unary), binary=list(binary))


CSP1 = problem("PVSC", {v: [1, 2, 3] for v in "PVSC"}, [("V", "!=", 1)], [("P", "<", "V"), ("V", "!=", "S"), ("S", "<", "C"), ("P", "!=", "C")])
CSP2 = problem("PVSC", {v: [1, 2, 3] for v in "PVSC"}, [], [("P", "<", "V"), ("V", "<", "S"), ("S", "<", "C")])
E3 = [("R1", "R2"), ("R1", "R3"), ("R2", "R3"), ("R2", "R4"), ("R3", "R4"), ("R3", "R5"), ("R3", "R6"), ("R4", "R5"), ("R5", "R6")]
R7 = [f"R{i}" for i in range(1, 8)]
CSP3 = problem(R7, {v: "ABC" for v in R7}, [], [(a, "!=", b) for a, b in E3])
CSP4 = problem(R7, {v: "ABC" for v in R7}, [], [(a, "!=", b) for a, b in E3 + [("R1", "R4")]])
J = [f"J{i}" for i in range(1, 7)]
H = problem(J, {v: [1, 2, 3, 4] for v in J}, [("J3", "!=", 1), ("J6", "!=", 4)],
            [("J1", "<", "J2"), ("J2", "<", "J3"), ("J3", "!=", "J4"), ("J4", "<", "J5"), ("J5", "!=", "J6"), ("J1", "!=", "J6"), ("J2", "!=", "J4")])
HU = problem(J, H["dom"], H["unary"], H["binary"] + [("J3", "<", "J1")])


def ok(p, asg, subset=None):
    cons_u = [c for c in p["unary"] if subset is None or c in subset]
    cons_b = [c for c in p["binary"] if subset is None or c in subset]
    return all(OP[o](asg[v], c) for v, o, c in cons_u if v in asg) and all(OP[o](asg[a], asg[b]) for a, o, b in cons_b if a in asg and b in asg)


def all_solutions(p, subset=None):
    return [dict(zip(p["vars"], vals)) for vals in product(*[p["dom"][v] for v in p["vars"]]) if ok(p, dict(zip(p["vars"], vals)), subset)]


def ac3_steps(p):
    dom = {v: [x for x in p["dom"][v] if all(OP[o](x, c) for u, o, c in p["unary"] if u == v)] for v in p["vars"]}
    arcs = []
    for a, o, b in p["binary"]:
        arcs += [(a, b, o, False), (b, a, o, True)]
    arcs.sort(key=lambda t: (t[0], t[1]))
    queue = [(t[0], t[1]) for t in arcs]
    rel = {(t[0], t[1]): (t[2], t[3]) for t in arcs}
    steps = 0
    while queue:
        xi, xj = queue.pop(0)
        steps += 1
        o, flip = rel[(xi, xj)]
        keep = [x for x in dom[xi] if any((OP[o](y, x) if flip else OP[o](x, y)) for y in dom[xj])]
        if len(keep) < len(dom[xi]):
            dom[xi] = keep
            if not keep:
                return False, dom, steps
            for xk in sorted({t[0] for t in arcs if t[1] == xi}):
                if xk != xj and (xk, xi) not in queue:
                    queue.append((xk, xi))
    return True, dom, steps


def count_nodes(p, order="static", fc=False):
    """Number of tentative assignments of a full exhaustive search (all solutions), static or MRV+degree order."""
    nodes = 0
    nbrs = {v: {b for a, _, b in p["binary"] if a == v} | {a for a, _, b in p["binary"] if b == v} for v in p["vars"]}
    dom0 = {v: [x for x in p["dom"][v] if all(OP[o](x, c) for u, o, c in p["unary"] if u == v)] for v in p["vars"]}

    def rec(asg, dom):
        nonlocal nodes
        left = [v for v in p["vars"] if v not in asg]
        if not left:
            return
        v = left[0] if order == "static" else sorted(left, key=lambda u: (len(dom[u]), -sum(1 for n in nbrs[u] if n not in asg), u))[0]
        for x in sorted(dom[v], key=str):
            nodes += 1
            asg[v] = x
            good = ok(p, asg)
            nd = dom
            if good and fc:
                nd = {k: list(vv) for k, vv in dom.items()}
                nd[v] = [x]
                for a, o, b in p["binary"]:
                    for (s, t, flip) in ((a, b, False), (b, a, True)):
                        if s == v and t not in asg:
                            nd[t] = [y for y in nd[t] if (OP[o](y, x) if flip else OP[o](x, y))]
                            if not nd[t]:
                                good = False
            if good:
                rec(asg, nd)
            del asg[v]

    rec({}, dom0)
    return nodes


def is_minimal_conflict(p, names_subset):
    """names_subset: list of constraint tuples. Unsatisfiable, and every proper subset (dropping one) satisfiable - checked by exhaustive subset testing."""
    if all_solutions(p, names_subset):
        return False
    return all(all_solutions(p, [c for c in names_subset if c != d]) for d in names_subset)


def smallest_conflict_size(p):
    cons = p["unary"] + p["binary"]
    for k in range(1, len(cons) + 1):
        for sub in combinations(cons, k):
            if not all_solutions(p, list(sub)):
                return k
    return None
