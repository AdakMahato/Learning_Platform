"""Independent oracle for Arc 12 (does NOT import cc12_model): instances as value tuples, a hypothesis as the SET of instance indices it covers (so generality is set inclusion), the
version space by enumerating every distinct coverage set, and the theory as closed-form Boolean formulas rather than a prover."""

from __future__ import annotations

from itertools import product

SHUT_VALS = [("low", "mid", "high"), ("normal", "hot"), ("light", "heavy"), ("clean", "dirty"), ("up", "down")]
GAS_VALS = [("low", "high"), ("off", "on"), ("steady", "drop"), ("open", "sealed"), ("on", "off")]


def shut_truth(x):
    vib, heat, load, oil, backup = x
    return vib == "high" and (oil == "dirty" or heat == "hot") and (load == "heavy" or backup == "down")


def gas_truth(x):
    smell, alarm, pressure, door, fan = x
    return smell == "high" and (alarm == "on" or pressure == "drop") and (door == "sealed" or fan == "off")


def instances(vals):
    return list(product(*vals))


def hypothesis_cover(vals, h):
    """h: tuple of value or '?'; returns the frozenset of covered instance indices."""
    return frozenset(i for i, x in enumerate(instances(vals)) if all(v == "?" or v == xv for v, xv in zip(h, x)))


def all_hypotheses(vals):
    return list(product(*[list(v) + ["?"] for v in vals]))


def version_space_size(vals, examples):
    """Number of non-empty conjunctive hypotheses consistent with the examples [(instance tuple, label)], excluding the empty hypothesis unless nothing is positive."""
    idx = {x: i for i, x in enumerate(instances(vals))}
    n = 0
    for h in all_hypotheses(vals):
        cov = hypothesis_cover(vals, h)
        if all((idx[x] in cov) == y for x, y in examples):
            n += 1
    if all(not y for _, y in examples):                    # the empty hypothesis is also consistent when every example is negative
        n += 1
    return n


def confusion(truth, vals, predicted_cover):
    tp = fp = fn = tn = 0
    for i, x in enumerate(instances(vals)):
        t, p = truth(x), i in predicted_cover
        tp += t and p
        fp += p and not t
        fn += t and not p
        tn += (not t) and (not p)
    return tp, fp, fn, tn


def leaf_rule_cover(vals, conditions):
    """conditions: {attribute index: value} - the instances where all conditions hold."""
    return frozenset(i for i, x in enumerate(instances(vals)) if all(x[a] == v for a, v in conditions.items()))
