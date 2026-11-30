"""Cognitive Computing Arc 9 - the Bayesian-network engine (pure; no Streamlit).

Binary variables only, tables stored as P(X=1 | parents). Exact-enough floating point enumeration over the full joint (at most 2^6 assignments); every function has an explicit
tie rule, evidence rule and failure mode, and the independent oracle in `cc9_reference` re-derives the same numbers with exact fractions and a different enumeration order.

Conventions fixed once:
  * variables are bound in a stated topological order; an assignment is a tuple of 0/1 in that order, listed lexicographically with 0 before 1;
  * evidence is {name: 0|1}; a variable that is missing from the dict is UNOBSERVED (summed out) - never read as 0;
  * a posterior whose evidence has probability 0 raises `EvidenceImpossible` (no number, no NaN);
  * a CPT row is valid iff its entries are finite, in [0, 1] and (for the stored pair P(X=1), P(X=0)) sum to 1 within 1e-9.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from itertools import product
from typing import Iterable

TOL = 1e-9


class EvidenceImpossible(ValueError):
    """The evidence has probability zero under the model, so no posterior exists."""


@dataclass(frozen=True)
class Net:
    name: str
    order: tuple[str, ...]
    parents: dict[str, tuple[str, ...]]
    cpt: dict[str, dict[tuple[int, ...], float]]          # P(node = 1 | parent values in `parents` order)
    meaning: dict[str, str]

    def edges(self) -> list[tuple[str, str]]:
        return [(p, n) for n in self.order for p in self.parents[n]]

    def n_free_parameters(self) -> int:
        return sum(2 ** len(self.parents[n]) for n in self.order)

    def with_cpt(self, node: str, key: tuple[int, ...], value: float, name: str | None = None) -> "Net":
        cpt = {n: dict(t) for n, t in self.cpt.items()}
        cpt[node][key] = value
        return Net(name or self.name, self.order, self.parents, cpt, self.meaning)


def _p(p1: float, v: int) -> float:
    return p1 if v == 1 else 1.0 - p1


def joint(net: Net, asg: dict[str, int]) -> float:
    prob = 1.0
    for n in net.order:
        prob *= _p(net.cpt[n][tuple(asg[p] for p in net.parents[n])], asg[n])
    return prob


def assignments(net: Net) -> list[dict[str, int]]:
    return [dict(zip(net.order, vals)) for vals in product((0, 1), repeat=len(net.order))]


def rows(net: Net, evidence: dict[str, int] | None = None) -> list[dict]:
    """Every assignment with its joint probability and whether it is consistent with the evidence."""
    ev = evidence or {}
    out = []
    for a in assignments(net):
        ok = all(a[k] == v for k, v in ev.items())
        out.append({"assignment": tuple(a[n] for n in net.order), "label": "".join(str(a[n]) for n in net.order), "joint": joint(net, a), "consistent": ok})
    return out


def prob_of(net: Net, targets: dict[str, int], evidence: dict[str, int] | None = None) -> tuple[float, float]:
    """(P(targets AND evidence), P(evidence))."""
    ev = evidence or {}
    num = den = 0.0
    for a in assignments(net):
        if any(a[k] != v for k, v in ev.items()):
            continue
        j = joint(net, a)
        den += j
        if all(a[k] == v for k, v in targets.items()):
            num += j
    return num, den


def posterior(net: Net, target: str, evidence: dict[str, int] | None = None, value: int = 1) -> float:
    num, den = prob_of(net, {target: value}, evidence)
    if den <= 0.0:
        raise EvidenceImpossible(f"the evidence {evidence} has probability 0 under {net.name}")
    return num / den


def evidence_probability(net: Net, evidence: dict[str, int] | None = None) -> float:
    return prob_of(net, {}, evidence)[1]


def marginal(net: Net, var: str) -> float:
    return posterior(net, var, {})


def contributions(net: Net, evidence: dict[str, int]) -> list[dict]:
    """The consistent rows with their products, the evidence total and the share of each target value - the 'ledger' a posterior is normalised from."""
    rs = [r for r in rows(net, evidence) if r["consistent"]]
    total = sum(r["joint"] for r in rs)
    return [{**r, "share": (r["joint"] / total if total > 0 else None)} for r in rs]


def dependence_deviation(net: Net, a: str, b: str, given: Iterable[str] = ()) -> float:
    """max over assignments of |P(a,b | g) - P(a | g) P(b | g)| - zero (to rounding) exactly when a and b are independent given `given`."""
    given = tuple(given)
    worst = 0.0
    for gv in product((0, 1), repeat=len(given)):
        g = dict(zip(given, gv))
        _, pg = prob_of(net, {}, g)
        if pg <= 0.0:
            continue
        for av, bv in product((0, 1), repeat=2):
            pab = prob_of(net, {a: av, b: bv}, g)[0] / pg
            pa = prob_of(net, {a: av}, g)[0] / pg
            pb = prob_of(net, {b: bv}, g)[0] / pg
            worst = max(worst, abs(pab - pa * pb))
    return worst


def expected_posterior(net: Net, target: str, base_evidence: dict[str, int], observe: str) -> dict:
    """Preposterior analysis: belief after reading `observe`, weighted by how likely each reading is. Equals the current belief (law of total probability)."""
    p1 = posterior(net, observe, base_evidence)
    b1 = posterior(net, target, {**base_evidence, observe: 1})
    b0 = posterior(net, target, {**base_evidence, observe: 0})
    return {"p_read_1": p1, "belief_if_1": b1, "belief_if_0": b0, "expected": p1 * b1 + (1 - p1) * b0, "current": posterior(net, target, base_evidence)}


# --- the two-hypothesis Bayes calculator ------------------------------------------------------------------------------------------------------------------
def bayes(prior: float, sens: float, fpr: float, alarm: bool = True) -> dict:
    """Two hypotheses (F, not F) and one reading. alarm=False uses the complementary likelihoods (the sensor reported silence)."""
    for name, v in (("prior", prior), ("sens", sens), ("fpr", fpr)):
        if not (isinstance(v, (int, float)) and math.isfinite(v) and 0.0 <= v <= 1.0):
            raise ValueError(f"{name} must be a number in [0, 1], got {v!r}")
    l1, l0 = (sens, fpr) if alarm else (1.0 - sens, 1.0 - fpr)
    j1, j0 = prior * l1, (1.0 - prior) * l0
    pe = j1 + j0
    if pe <= 0.0:
        raise EvidenceImpossible("both hypotheses give the reading probability 0")
    return {"j1": j1, "j0": j0, "evidence": pe, "posterior": j1 / pe, "lr": (l1 / l0 if l0 > 0 else math.inf), "prior_odds": (prior / (1 - prior) if prior < 1 else math.inf)}


def natural_frequencies(n: int, prior: float, sens: float, fpr: float) -> dict:
    faulty = n * prior
    healthy = n - faulty
    a_f, a_h = faulty * sens, healthy * fpr
    return {"n": n, "faulty": faulty, "healthy": healthy, "alarm_faulty": a_f, "alarm_healthy": a_h, "alarms": a_f + a_h, "posterior": a_f / (a_f + a_h) if a_f + a_h else None}


def odds_update(prior: float, lr: float, times: int = 1) -> dict:
    odds = prior / (1.0 - prior) * lr ** times
    return {"posterior_odds": odds, "posterior": odds / (1.0 + odds)}


def sequential_posterior(prior: float, sens: float, fpr: float, k: int) -> list[float]:
    """Posterior after 0..k alarms, each independent given the fault state (an ASSUMPTION - see double counting)."""
    out, p = [prior], prior
    for _ in range(k):
        p = bayes(p, sens, fpr)["posterior"]
        out.append(p)
    return out


def double_counted(prior_f: float, sens: float, fpr: float) -> dict:
    """A copied alarm A' (wired to the same transducer): the naive update squares the likelihood ratio; the correct posterior equals the single-alarm value."""
    naive_num = prior_f * sens * sens
    naive = naive_num / (naive_num + (1 - prior_f) * fpr * fpr)
    correct = bayes(prior_f, sens, fpr)["posterior"]
    return {"naive": naive, "correct": correct, "overstatement": naive / correct}


def decision_threshold(c_inspect: float, c_miss: float) -> float:
    if c_inspect < 0 or c_miss <= 0:
        raise ValueError("costs must satisfy c_inspect >= 0 and c_miss > 0")
    return c_inspect / c_miss


def decide(p: float, c_inspect: float, c_miss: float) -> str:
    """Inspect iff the expected cost of a miss c_miss * p exceeds the inspection cost (strictly greater, so a posterior equal to the threshold monitors)."""
    return "inspect" if c_miss * p > c_inspect else "monitor"


# --- graph audits -----------------------------------------------------------------------------------------------------------------------------------------
def find_cycle(nodes: Iterable[str], edges: Iterable[tuple[str, str]]) -> list[str] | None:
    """Depth-first search in sorted node order; returns the sorted members of the first cycle found, or None for a DAG."""
    adj: dict[str, list[str]] = {n: [] for n in nodes}
    for u, v in edges:
        adj.setdefault(u, []).append(v)
        adj.setdefault(v, [])
    for n in adj:
        adj[n].sort()
    state: dict[str, int] = {}
    stack: list[str] = []

    def dfs(u: str) -> list[str] | None:
        state[u] = 1
        stack.append(u)
        for v in adj[u]:
            if state.get(v, 0) == 1:
                return sorted(stack[stack.index(v):])
            if state.get(v, 0) == 0:
                c = dfs(v)
                if c:
                    return c
        stack.pop()
        state[u] = 2
        return None

    for n in sorted(adj):
        if state.get(n, 0) == 0:
            c = dfs(n)
            if c:
                return c
    return None


def topological_order(nodes: Iterable[str], edges: Iterable[tuple[str, str]]) -> dict:
    """Kahn's algorithm; among nodes with no remaining parent the smallest name is emitted first. Returns {order, trace, cycle}."""
    nodes = sorted(set(nodes))
    edges = list(edges)
    remaining = {n: {u for u, v in edges if v == n} for n in nodes}
    emitted: list[str] = []
    trace = []
    while remaining:
        available = sorted(n for n, ps in remaining.items() if not ps)
        if not available:
            return {"order": emitted, "trace": trace, "cycle": find_cycle(nodes, edges)}
        pick = available[0]
        trace.append({"available": available, "emit": pick})
        emitted.append(pick)
        del remaining[pick]
        for ps in remaining.values():
            ps.discard(pick)
    return {"order": emitted, "trace": trace, "cycle": None}


def cpt_row_valid(p1: float, p0: float) -> dict:
    """Validate a stored pair (P(X=1|.), P(X=0|.)): finite, in [0, 1], sum 1 within 1e-9. 'excess' is sum - 1."""
    finite = all(isinstance(v, (int, float)) and math.isfinite(v) for v in (p1, p0))
    if not finite:
        return {"valid": False, "reason": "non-finite", "excess": None}
    in_range = 0.0 <= p1 <= 1.0 and 0.0 <= p0 <= 1.0
    excess = (p1 + p0) - 1.0
    ok_sum = abs(excess) <= TOL
    return {"valid": in_range and ok_sum, "reason": "ok" if in_range and ok_sum else ("range" if not in_range else "sum"), "excess": excess}


def audit(net: Net) -> dict:
    """The structural and numerical audit used by the arc's model-check stages."""
    cyc = find_cycle(net.order, net.edges())
    invalid = 0
    nrows = 0
    for n in net.order:
        for k, p1 in net.cpt[n].items():
            nrows += 1
            if not cpt_row_valid(p1, 1.0 - p1)["valid"]:
                invalid += 1
    return {"acyclic": cyc is None, "cycle": cyc, "edges": len(net.edges()), "free_parameters": net.n_free_parameters(), "cpt_rows": nrows, "invalid_rows": invalid,
            "order": topological_order(net.order, net.edges())["order"]}


def smooth(p1: float, eps: float) -> float:
    """Replace an overconfident 0 or 1 by eps / 1-eps."""
    return min(max(p1, eps), 1.0 - eps)


def tornado(net: Net, target: str, evidence: dict[str, int], lo: float = 0.8, hi: float = 1.2) -> list[dict]:
    """One-at-a-time sensitivity: scale each stored P(X=1|.) by `lo` and `hi`, recompute the posterior, rank by swing |post(hi) - post(lo)| (ties by name)."""
    base = posterior(net, target, evidence)
    out = []
    for n in net.order:
        for key in sorted(net.cpt[n]):
            vals = []
            for f in (lo, hi):
                v = min(1.0, net.cpt[n][key] * f)
                vals.append(posterior(net.with_cpt(n, key, v), target, evidence))
            label = f"P({n}=1)" if not key else f"P({n}=1|" + ",".join(f"{p}={k}" for p, k in zip(net.parents[n], key)) + ")"
            out.append({"parameter": label, "node": n, "key": key, "low": vals[0], "high": vals[1], "swing": abs(vals[1] - vals[0]), "base": base})
    return sorted(out, key=lambda r: (-r["swing"], r["parameter"]))


def modelling_cost(n: int, evidence_count: int = 0) -> int:
    """Rows a full-joint enumeration touches when `evidence_count` of n binary variables are observed."""
    if not (0 <= evidence_count <= n):
        raise ValueError("evidence_count must be between 0 and n")
    return 2 ** (n - evidence_count)
