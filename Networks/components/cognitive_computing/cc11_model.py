"""Cognitive Computing Arc 11 - the constraint-satisfaction engine (pure; no Streamlit). Constraints are DATA drawn from a fixed catalogue of relations (no code is ever built from
learner text). Conventions fixed once:
  * a *node* is one tentative assignment variable := value; a *backtrack* is the undoing of a node; a run is capped by `node_limit` and then reports 'budget exhausted', never
    'unsatisfiable';
  * AC-3: the queue is FIFO, initially every directed arc sorted by (first variable, second variable); when D(xi) shrinks during revise(xi, xj), every arc (xk, xi) with xk != xj that is
    not already queued is appended, xk in ascending order; an empty domain stops the run with a wipe-out;
  * static variable order = the listed order; MRV = fewest remaining values, ties by more unassigned neighbours (degree) and then the smaller name; LCV = fewest values ruled out in
    unassigned neighbours' domains, ties by ascending value;
  * forward checking prunes only the direct neighbours of the assigned variable.
"""

from __future__ import annotations

import operator
from dataclasses import dataclass, field
from itertools import product
from typing import Callable, Iterable

OPS: dict[str, Callable] = {"<": operator.lt, ">": operator.gt, "!=": operator.ne, "=": operator.eq, "<=": operator.le}
MAX_VARS, MAX_VALUES, MAX_NODE_LIMIT = 8, 12, 5000


class ModelError(ValueError):
    """The model is not a valid CSP (unknown variable, empty domain, duplicate or unknown constraint, too large)."""


@dataclass(frozen=True)
class Csp:
    name: str
    vars: tuple[str, ...]
    dom: dict[str, tuple]
    unary: tuple[tuple[str, str, object], ...] = ()            # (var, op, constant)
    binary: tuple[tuple[str, str, str], ...] = ()              # (a, op, b)

    def constraint_names(self) -> list[str]:
        return [f"{v}{op}{c}" for v, op, c in self.unary] + [f"{a}{op}{b}" for a, op, b in self.binary]

    def without(self, name: str) -> "Csp":
        return Csp(self.name, self.vars, self.dom, tuple(u for u in self.unary if f"{u[0]}{u[1]}{u[2]}" != name), tuple(b for b in self.binary if f"{b[0]}{b[1]}{b[2]}" != name))

    def with_binary(self, a: str, op: str, b: str, name: str | None = None) -> "Csp":
        return Csp(name or self.name, self.vars, self.dom, self.unary, self.binary + ((a, op, b),))

    def with_domain(self, values: Iterable) -> "Csp":
        return Csp(self.name, self.vars, {v: tuple(values) for v in self.vars}, self.unary, self.binary)

    def replace_binary(self, old: str, new: tuple[str, str, str]) -> "Csp":
        return Csp(self.name, self.vars, self.dom, self.unary, tuple(new if f"{b[0]}{b[1]}{b[2]}" == old else b for b in self.binary))


def validate(csp: Csp) -> Csp:
    if not csp.vars or len(csp.vars) > MAX_VARS or len(set(csp.vars)) != len(csp.vars):
        raise ModelError("between 1 and 8 distinct variables are required")
    for v in csp.vars:
        if v not in csp.dom or not csp.dom[v] or len(csp.dom[v]) > MAX_VALUES or len(set(csp.dom[v])) != len(csp.dom[v]):
            raise ModelError(f"variable {v} needs a non-empty domain of at most {MAX_VALUES} distinct values")
    seen = set()
    for a, op, b in csp.binary:
        if op not in OPS or a not in csp.vars or b not in csp.vars or a == b:
            raise ModelError(f"unknown or invalid constraint {a}{op}{b}")
        key = (a, op, b)
        if key in seen:
            raise ModelError(f"duplicate constraint {a}{op}{b}")
        seen.add(key)
    for v, op, c in csp.unary:
        if op not in OPS or v not in csp.vars:
            raise ModelError(f"unknown or invalid unary constraint on {v}")
    return csp


def _arcs(csp: Csp) -> dict[tuple[str, str], Callable]:
    fn: dict[tuple[str, str], Callable] = {}
    for a, op, b in csp.binary:
        f = OPS[op]
        fn[(a, b)] = f
        fn[(b, a)] = (lambda g: (lambda x, y: g(y, x)))(f)
    return fn


def apply_unary(csp: Csp) -> tuple[dict, list]:
    d = {v: list(csp.dom[v]) for v in csp.vars}
    log = []
    for v, op, c in csp.unary:
        keep = [x for x in d[v] if OPS[op](x, c)]
        removed = [x for x in d[v] if x not in keep]
        if removed:
            log.append((v, removed, f"unary {v}{op}{c}"))
        d[v] = keep
    return d, log


def revise(csp: Csp, dom: dict, xi: str, xj: str) -> list:
    f = _arcs(csp)[(xi, xj)]
    return [x for x in dom[xi] if not any(f(x, y) for y in dom[xj])]


def ac3(csp: Csp, dom: dict | None = None) -> dict:
    """{ok, dom, steps, log: [(step, (xi, xj), removed, domain_after, appended)], wipeout: (var, step) | None, queue0}"""
    d = {v: list(vals) for v, vals in (dom if dom is not None else apply_unary(csp)[0]).items()}
    fn = _arcs(csp)
    arcs = sorted(fn)
    nbrs = {v: sorted({a for a, b in arcs if b == v}) for v in d}
    q = list(arcs)
    steps, log = 0, []
    while q:
        xi, xj = q.pop(0)
        steps += 1
        removed = [x for x in d[xi] if not any(fn[(xi, xj)](x, y) for y in d[xj])]
        appended = []
        if removed:
            d[xi] = [x for x in d[xi] if x not in removed]
            if not d[xi]:
                log.append((steps, (xi, xj), removed, [], appended))
                return {"ok": False, "dom": d, "steps": steps, "log": log, "wipeout": (xi, steps), "queue0": arcs}
            for xk in nbrs[xi]:
                if xk != xj and (xk, xi) not in q:
                    q.append((xk, xi))
                    appended.append((xk, xi))
        log.append((steps, (xi, xj), removed, list(d[xi]), appended))
    return {"ok": True, "dom": d, "steps": steps, "log": log, "wipeout": None, "queue0": arcs}


def consistent(csp: Csp, asg: dict) -> bool:
    return all(OPS[op](asg[v], c) for v, op, c in csp.unary if v in asg) and all(OPS[op](asg[a], asg[b]) for a, op, b in csp.binary if a in asg and b in asg)


def violated(csp: Csp, asg: dict) -> list[str]:
    out = [f"{v}{op}{c}" for v, op, c in csp.unary if v in asg and not OPS[op](asg[v], c)]
    return out + [f"{a}{op}{b}" for a, op, b in csp.binary if a in asg and b in asg and not OPS[op](asg[a], asg[b])]


def solutions(csp: Csp) -> list[dict]:
    out = []
    for vals in product(*[csp.dom[v] for v in csp.vars]):
        asg = dict(zip(csp.vars, vals))
        if consistent(csp, asg):
            out.append(asg)
    return out


def search_space(csp: Csp, filtered: bool = False) -> int:
    d = apply_unary(csp)[0] if filtered else csp.dom
    n = 1
    for v in csp.vars:
        n *= len(d[v])
    return n


def cost(asg: dict) -> int:
    return sum(asg.values())


def best_plan(sols: list[dict], vars_: Iterable[str]) -> dict | None:
    vs = list(vars_)
    return min(sols, key=lambda s: (cost(s), tuple(s[v] for v in vs))) if sols else None


def tightness(csp: Csp, a: str, op: str, b: str) -> float:
    pairs = [(x, y) for x in csp.dom[a] for y in csp.dom[b]]
    return sum(1 for x, y in pairs if OPS[op](x, y)) / len(pairs)


def solve(csp: Csp, var_order: str = "static", val_order: str = "lex", inference: str = "none", node_limit: int = 100000, preprocess_ac3: bool = False, find_all: bool = False) -> dict:
    """Backtracking search. Returns {solution, solutions, nodes, backtracks, status, trace} where status is 'solved', 'unsatisfiable' (search exhausted) or 'budget exhausted'."""
    node_limit = min(int(node_limit), MAX_NODE_LIMIT * 100)
    dom0, _ = apply_unary(csp)
    if preprocess_ac3:
        r = ac3(csp, dom0)
        if not r["ok"]:
            return {"solution": None, "solutions": 0, "nodes": 0, "backtracks": 0, "status": "unsatisfiable", "trace": []}
        dom0 = r["dom"]
    fn = _arcs(csp)
    nbrs = {v: sorted({b for a, b in fn if a == v}) for v in csp.vars}
    st = dict(nodes=0, back=0, sols=[], trace=[], capped=False)

    def select(asg, dom):
        un = [v for v in csp.vars if v not in asg]
        if var_order == "static":
            return un[0]
        if var_order == "mrv":
            return sorted(un, key=lambda v: (len(dom[v]), v))[0]
        if var_order == "mrv_deg":
            return sorted(un, key=lambda v: (len(dom[v]), -sum(1 for n in nbrs[v] if n not in asg), v))[0]
        raise ValueError(var_order)

    def order_vals(v, asg, dom):
        vals = list(dom[v])
        if val_order == "lex":
            return sorted(vals, key=lambda x: str(x))
        if val_order == "lcv":
            def ruled(x):
                return sum(sum(1 for y in dom[n] if not fn[(v, n)](x, y)) for n in nbrs[v] if n not in asg)
            return sorted(vals, key=lambda x: (ruled(x), str(x)))
        raise ValueError(val_order)

    def rec(asg, dom):
        if len(asg) == len(csp.vars):
            st["sols"].append(dict(asg))
            return not find_all
        v = select(asg, dom)
        for x in order_vals(v, asg, dom):
            if st["nodes"] >= node_limit:
                st["capped"] = True
                return True
            st["nodes"] += 1
            asg[v] = x
            ok = consistent(csp, asg)
            nd = dom
            if ok and inference == "fc":
                nd = {k: list(vv) for k, vv in dom.items()}
                nd[v] = [x]
                for n in nbrs[v]:
                    if n in asg:
                        continue
                    nd[n] = [y for y in nd[n] if fn[(v, n)](x, y)]
                    if not nd[n]:
                        ok = False
                        break
            st["trace"].append((len(asg), v, x, ok))
            if ok and rec(asg, nd):
                return True
            del asg[v]
            st["back"] += 1
        return False

    rec({}, dom0)
    sols = st["sols"]
    status = "budget exhausted" if (st["capped"] and not sols) else ("solved" if sols else "unsatisfiable")
    return {"solution": sols[0] if sols else None, "solutions": len(sols), "nodes": st["nodes"], "backtracks": st["back"], "status": status, "trace": st["trace"]}


def net_value(status_or_result: dict | str, nodes: int, steps: int = 0, value: float = 60.0, c_node: float = 0.05, c_revise: float = 0.02) -> float:
    """Net value of a run: a definite answer (a plan or a proof of impossibility) is worth `value`; every node and AC-3 revise step costs. An exhausted run earns nothing."""
    status = status_or_result["status"] if isinstance(status_or_result, dict) else status_or_result
    gain = value if status in ("solved", "unsatisfiable") else 0.0
    return round(gain - c_node * nodes - c_revise * steps, 10)


def minimal_conflict_set(csp: Csp) -> list[str] | None:
    """Deletion method over the constraint list in model order; None if the model is satisfiable."""
    if solutions(csp):
        return None
    names = csp.constraint_names()
    keep = list(names)
    for n in names:
        trial = [k for k in keep if k != n]
        if not solutions(_restrict(csp, trial)):
            keep = trial
    return keep


def _restrict(csp: Csp, names: list[str]) -> Csp:
    return Csp(csp.name, csp.vars, csp.dom, tuple(u for u in csp.unary if f"{u[0]}{u[1]}{u[2]}" in names), tuple(b for b in csp.binary if f"{b[0]}{b[1]}{b[2]}" in names))
