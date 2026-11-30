"""Independent oracle for Arc 13 (does NOT import cc13_model): parse COUNTS by dynamic programming over spans (no trees), sentence enumeration by generating the language from the
grammar up to a length bound, and recursive-descent event counts by a separate recursive procedure that never builds trees."""

from __future__ import annotations

from itertools import product

PRODS = [("S", ["NP", "VP"]), ("NP", ["Det", "N"]), ("NP", ["Det", "N", "PP"]), ("VP", ["V"]), ("VP", ["V", "NP"]), ("VP", ["V", "NP", "PP"]), ("PP", ["P", "NP"])]
LEX = {"Det": ["the", "a"], "N": ["pump", "valve", "leak", "gauge", "tank", "operator", "alarm"], "V": ["reported", "closed", "opened", "inspected", "sounded"], "P": ["near", "with", "in"]}
CAT = {w: c for c, ws in LEX.items() for w in ws}


def count_parses(sentence, prods=PRODS):
    toks = sentence.split()
    n = len(toks)
    memo = {}

    def cnt(sym, i, j):
        key = (sym, i, j)
        if key in memo:
            return memo[key]
        total = 0
        if sym in LEX:
            total = 1 if j == i + 1 and CAT.get(toks[i]) == sym else 0
        else:
            for lhs, rhs in prods:
                if lhs == sym:
                    total += seq(rhs, i, j)
        memo[key] = total
        return total

    def seq(rhs, i, j):
        if len(rhs) == 1:
            return cnt(rhs[0], i, j)
        return sum(cnt(rhs[0], i, k) * seq(rhs[1:], k, j) for k in range(i + 1, j))

    return cnt("S", 0, n)


def sentences_of_length(n):
    """All sentences of n words accepted by the grammar, generated from category patterns."""
    out = []
    for cats in product(sorted(LEX), repeat=n):
        probe = " ".join(LEX[c][0] for c in cats)
        if count_parses(probe) > 0:
            out.append(cats)
    return out


def language_size(n):
    total = 0
    for cats in sentences_of_length(n):
        k = 1
        for c in cats:
            k *= len(LEX[c])
        total += k
    return total


def rd_counts(sentence):
    """(tries, matches, fails) of a left-to-right recursive-descent search that stops at the first complete parse, productions in listed order."""
    toks = sentence.split()
    tries = matches = fails = 0

    def parse(sym, pos, cont):
        nonlocal tries, matches, fails
        if sym in LEX:
            if pos < len(toks) and CAT[toks[pos]] == sym:
                matches += 1
                return cont(pos + 1)
            fails += 1
            return False
        for lhs, rhs in PRODS:
            if lhs != sym:
                continue
            tries += 1
            if _go(rhs, pos, cont):
                return True
        return False

    def _go(rhs, pos, cont):
        if not rhs:
            return cont(pos)
        return parse(rhs[0], pos, lambda p: _go(rhs[1:], p, cont))

    parse("S", 0, lambda p: p == len(toks))
    return tries, matches, fails
