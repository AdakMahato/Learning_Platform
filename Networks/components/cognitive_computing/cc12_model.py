"""Cognitive Computing Arc 12 - concept learning and explanation-based learning (pure; no Streamlit). A `Domain` is DATA: attributes with finite value lists, an ordered Horn-clause domain
theory over operational facts (attribute = value), and a goal. Conventions fixed once:
  * a conjunctive hypothesis gives each attribute a value or '?' (any); the all-None tuple is the single EMPTY hypothesis (covers nothing);
  * h1 >= h2 (more general or equal) is decided semantically: h1 covers every instance h2 covers;
  * the version space is computed by brute-force enumeration of the whole hypothesis space; S = minimal-by-generality members, G = maximal;
  * Find-S starts from the first positive, generalises mismatching attributes to '?', and ignores negatives;
  * proofs try clauses in the LISTED order (first applicable clause); a rule is the list of operational leaves of the proof (EBL);
  * a rule fires only if every leaf is known true; an unknown attribute makes its leaves unknown (policy UV1).
"""

from __future__ import annotations

from dataclasses import dataclass
from itertools import product
from typing import Iterable

Hyp = tuple


class DomainError(ValueError):
    """An instance, label or domain is invalid (unknown value, wrong arity, bad label, non-finite)."""


@dataclass(frozen=True)
class Domain:
    name: str
    attrs: tuple[str, ...]
    vals: dict[str, tuple[str, ...]]
    theory: tuple[tuple[str, tuple[str, ...]], ...]           # ordered Horn clauses (head, body)
    facts: dict[str, tuple[str, str]]                         # operational predicate -> (attribute, value)
    goal: str

    @property
    def instances(self) -> list[dict]:
        return [dict(zip(self.attrs, t)) for t in product(*[self.vals[a] for a in self.attrs])]

    def inst(self, *values: str) -> dict:
        return self.validate_instance(dict(zip(self.attrs, values)))

    def validate_instance(self, x: dict) -> dict:
        if not isinstance(x, dict) or set(x) != set(self.attrs):
            raise DomainError("wrong_arity")
        for a in self.attrs:
            v = x[a]
            if isinstance(v, float) and v != v:
                raise DomainError("non_finite")
            if v not in self.vals[a]:
                raise DomainError("unknown_value")
        return x

    def validate_example(self, x: dict, label) -> tuple[dict, bool]:
        if label not in (True, False):
            raise DomainError("bad_label")
        return self.validate_instance(x), bool(label)

    def n_instances(self) -> int:
        n = 1
        for a in self.attrs:
            n *= len(self.vals[a])
        return n

    def hypotheses(self) -> list[Hyp]:
        out = list(product(*[list(self.vals[a]) + ["?"] for a in self.attrs]))
        out.append(tuple([None] * len(self.attrs)))
        return out

    def covers(self, h: Hyp, x: dict) -> bool:
        if h[0] is None:
            return False
        return all(hv == "?" or hv == x[a] for hv, a in zip(h, self.attrs))

    def coverage(self, h: Hyp) -> int:
        return sum(1 for x in self.instances if self.covers(h, x))

    def ge(self, h1: Hyp, h2: Hyp) -> bool:
        return all((not self.covers(h2, x)) or self.covers(h1, x) for x in self.instances)

    def relation(self, h1: Hyp, h2: Hyp) -> str:
        a, b = self.ge(h1, h2), self.ge(h2, h1)
        return "equal" if a and b else "first is more general" if a else "first is more specific" if b else "incomparable"

    # --- version space -------------------------------------------------------------------------------------------------------------------------------
    def vs(self, examples: Iterable[tuple[dict, bool]]) -> list[Hyp]:
        ex = list(examples)
        return [h for h in self.hypotheses() if all(self.covers(h, x) == y for x, y in ex)]

    def boundaries(self, vs: list[Hyp]) -> tuple[list[Hyp], list[Hyp]]:
        S = [h for h in vs if not any(h2 != h and self.ge(h, h2) and not self.ge(h2, h) for h2 in vs)]
        G = [h for h in vs if not any(h2 != h and self.ge(h2, h) and not self.ge(h, h2) for h2 in vs)]
        return S, G

    def find_s(self, examples: Iterable[tuple[dict, bool]]) -> Hyp:
        s = [None] * len(self.attrs)
        for x, y in examples:
            if not y:
                continue
            for i, a in enumerate(self.attrs):
                if s[i] is None:
                    s[i] = x[a]
                elif s[i] != x[a]:
                    s[i] = "?"
        return tuple(s)

    def votes(self, vs: list[Hyp], x: dict) -> tuple[int, int]:
        pos = sum(1 for h in vs if self.covers(h, x))
        return pos, len(vs) - pos

    def best_query(self, vs: list[Hyp], labelled: Iterable[dict] = ()) -> dict | None:
        """The unlabelled instance that splits the version space most evenly; ties: the smallest tuple in attribute order with values sorted alphabetically."""
        seen = [tuple(x[a] for a in self.attrs) for x in labelled]
        best = None
        for x in self.instances:
            t = tuple(x[a] for a in self.attrs)
            if t in seen:
                continue
            p, n = self.votes(vs, x)
            if p == 0 or n == 0:
                continue
            key = (abs(p - n), t)
            if best is None or key < best[0]:
                best = (key, x)
        return best[1] if best else None

    # --- explanation-based learning ------------------------------------------------------------------------------------------------------------------
    def fact_true(self, name: str, x: dict) -> bool | None:
        a, v = self.facts[name]
        if x.get(a) is None:
            return None
        return x[a] == v

    def prove(self, goal: str, x: dict, log: list | None = None):
        """Proof tree (goal, clause_id, children) or None; clauses are tried in listed order and failed ones are logged as (clause id, failing leaf)."""
        if goal in self.facts:
            ok = self.fact_true(goal, x)
            return (goal, None, []) if ok else None
        for i, (head, body) in enumerate(self.theory, 1):
            if head != goal:
                continue
            kids = []
            for b in body:
                p = self.prove(b, x, log)
                if p is None:
                    kids = None
                    if log is not None:
                        log.append((f"C{i}", b))
                    break
                kids.append(p)
            if kids is not None:
                return (goal, f"C{i}", kids)
        return None

    def clauses_of(self, proof) -> list[str]:
        g, cid, kids = proof
        out = [cid] if cid else []
        for k in kids:
            out += self.clauses_of(k)
        return out

    def leaves(self, proof) -> list[str]:
        g, cid, kids = proof
        if not kids:
            return [g]
        out: list[str] = []
        for k in kids:
            out += self.leaves(k)
        return out

    def truth(self, x: dict) -> bool:
        return self.prove(self.goal, x) is not None

    def rule_of(self, x: dict) -> tuple[str, ...] | None:
        p = self.prove(self.goal, x)
        return None if p is None else tuple(self.leaves(p))

    def rule_covers(self, rule: Iterable[str], x: dict) -> bool:
        return all(self.fact_true(f, x) is True for f in rule)

    def rule_hypothesis(self, rule: Iterable[str]) -> Hyp:
        h = ["?"] * len(self.attrs)
        for f in rule:
            a, v = self.facts[f]
            h[self.attrs.index(a)] = v
        return tuple(h)

    def proof_count(self, goal: str, x: dict) -> int:
        """Number of distinct proofs: the product over body goals of their proof counts, summed over the applicable clauses."""
        if goal in self.facts:
            return 1 if self.fact_true(goal, x) else 0
        total = 0
        for head, body in self.theory:
            if head == goal:
                n = 1
                for b in body:
                    n *= self.proof_count(b, x)
                total += n
        return total

    def with_theory(self, drop: Iterable[int]) -> "Domain":
        drop = set(drop)
        return Domain(self.name + "'", self.attrs, self.vals, tuple(c for i, c in enumerate(self.theory, 1) if i not in drop), self.facts, self.goal)


def confusion(domain: Domain, predict, truth=None) -> tuple[int, int, int, int]:
    truth = truth or domain.truth
    tp = fp = fn = tn = 0
    for x in domain.instances:
        t, p = truth(x), predict(x)
        if t and p:
            tp += 1
        elif p and not t:
            fp += 1
        elif t and not p:
            fn += 1
        else:
            tn += 1
    return tp, fp, fn, tn


def ratios(tp: int, fp: int, fn: int, tn: int) -> dict:
    n = tp + fp + fn + tn
    return {"precision": tp / (tp + fp) if tp + fp else 0.0, "recall": tp / (tp + fn) if tp + fn else 0.0, "accuracy": (tp + tn) / n if n else 0.0}


def fmt(h: Hyp) -> str:
    return "<" + ",".join("∅" if v is None else v for v in h) + ">"


def union_coverage(domain: Domain, rules: Iterable[Iterable[str]]) -> list[dict]:
    rs = [tuple(r) for r in rules]
    return [x for x in domain.instances if any(domain.rule_covers(r, x) for r in rs)]
