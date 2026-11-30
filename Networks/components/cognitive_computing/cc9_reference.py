"""Independent reference (oracle) for the Arc 9 engine: exact rational arithmetic and a different organisation (explicit chain-rule products, Kahn on adjacency sets, brute-force
evidence sums). It does NOT import cc9_model; tests compare the two on every fixture. Used only by tests and by the design review - never to produce learner-facing keys."""

from __future__ import annotations

from fractions import Fraction as Fr
from itertools import product


def F(x):
    return Fr(str(x)) if not isinstance(x, Fr) else x


class RefNet:
    """order: list of names; parents: {n: [..]}; cpt: {n: {tuple(parent values): P(n=1)}} with Fraction or decimal-string probabilities."""

    def __init__(self, order, parents, cpt):
        self.order, self.parents = list(order), {n: list(p) for n, p in parents.items()}
        self.cpt = {n: {k: F(v) for k, v in t.items()} for n, t in cpt.items()}

    def joint(self, a):
        p = Fr(1)
        for n in self.order:
            p1 = self.cpt[n][tuple(a[q] for q in self.parents[n])]
            p *= p1 if a[n] else 1 - p1
        return p

    def worlds(self):
        for vals in product((0, 1), repeat=len(self.order)):
            yield dict(zip(self.order, vals))

    def p(self, target=None, evidence=None):
        num = den = Fr(0)
        for w in self.worlds():
            if evidence and any(w[k] != v for k, v in evidence.items()):
                continue
            j = self.joint(w)
            den += j
            if not target or all(w[k] == v for k, v in target.items()):
                num += j
        return num, den

    def post(self, var, evidence=None):
        num, den = self.p({var: 1}, evidence)
        return None if den == 0 else num / den


def ref_bayes(prior, sens, fpr, alarm=True):
    prior, sens, fpr = F(prior), F(sens), F(fpr)
    l1, l0 = (sens, fpr) if alarm else (1 - sens, 1 - fpr)
    j1, j0 = prior * l1, (1 - prior) * l0
    return j1, j0, j1 + j0, (j1 / (j1 + j0) if j1 + j0 else None)


def ref_net1():
    return RefNet("OFAT", {"O": "", "F": "O", "A": "F", "T": "F"},
                  {"O": {(): "0.30"}, "F": {(1,): "0.10", (0,): "0.01"}, "A": {(1,): "0.95", (0,): "0.10"}, "T": {(1,): "0.80", (0,): "0.15"}})


def ref_has_cycle(edges):
    """Repeatedly delete nodes with no incoming edge; a non-empty remainder means a cycle."""
    edges = {(u, v) for u, v in edges}
    nodes = {x for e in edges for x in e}
    while True:
        sinks = {n for n in nodes if not any(v == n for u, v in edges)}
        if not sinks:
            return bool(nodes)
        nodes -= sinks
        edges = {(u, v) for u, v in edges if u in nodes and v in nodes}
        if not nodes:
            return False
