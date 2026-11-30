"""Arc 13 INDEPENDENT REFERENCE ANALYZER (test support).

It imports NOTHING from production Arc 13 (no model, defuse, analysis, decisions, faults, fixtures, UI, visuals, Sandbox, kit or mission module) and nothing from production Arc 9 / 10 / 11 / 12
either. It builds only on the INDEPENDENT references of the earlier arcs (Arc 11's plain-text instruction parser and reference machine, Arc 10's reference storage model) and re-implements analysis
itself, written from the contract in the production model's docstring and in a deliberately DIFFERENT style and ALGORITHM:

    production   a WORKLIST solver; GEN / KILL and USE / DEF TABLES per block; the Arc 9 CFG builder;
    reference    repeated FULL SWEEPS over every block in a fixed order until a whole sweep changes nothing; each block's transfer computed by WALKING its instructions one by one (no tables);
                 its own leader / edge / reachability construction from the plain instruction lines.

    RefAnalysis(lines, symbols)   .blocks  .succ  .pred  .reachable  .defs  .uses   .reaching(boundary)  .liveness(boundary)  -> dict results (IN, OUT, before, after, sweeps)

Self-test:  python -m components.compiler_construction.cc_arc13_reference_model_tests
"""

from __future__ import annotations

import re

from components.compiler_construction.cc_arc10_reference_model_tests import RefStorage
from components.compiler_construction.cc_arc11_reference_model_tests import parse


class RefAnalysis:
    def __init__(self, lines, symbols, vars_policy: str = "symbols"):
        self.lines = list(lines)
        self.code = [parse(x) for x in self.lines]
        self.n = len(self.code)
        self.symbols = sorted(symbols, key=lambda s: int(re.sub(r"\D", "", s) or 0))
        self.all_vars = vars_policy == "all"
        self._graph()
        self._defuse()

    # ---- the graph, from the plain lines
    def _graph(self):
        code, n = self.code, self.n
        starts = sorted(({0} if n else set()) | {i for i, t in enumerate(code) if t[0] == "LABEL"} | {i + 1 for i, t in enumerate(code) if t[0] in ("JUMP", "CJUMP") and i + 1 < n})
        self.blocks = [f"B{k}" for k in range(len(starts))]
        self.span = {}
        for k, s in enumerate(starts):
            self.span[f"B{k}"] = (s, starts[k + 1] if k + 1 < len(starts) else n)
        self.blk_of = {}
        for b, (s, e) in self.span.items():
            for i in range(s, e):
                self.blk_of[i] = b
        lab = {}
        for i, t in enumerate(code):
            if t[0] == "LABEL":
                lab.setdefault(t[1][1], self.blk_of[i])
        self.succ = {b: [] for b in self.blocks}
        for k, b in enumerate(self.blocks):
            s, e = self.span[b]
            last = code[e - 1]
            targets = []
            if last[0] == "JUMP":
                targets = [last[1][1]]
            elif last[0] == "CJUMP":
                targets = [last[2][1], last[3][1]]
            elif k + 1 < len(self.blocks):
                targets = None
                self.succ[b].append(self.blocks[k + 1])
            if targets is not None:
                for lb in targets:
                    if lb in lab and lab[lb] not in self.succ[b]:
                        self.succ[b].append(lab[lb])
            self.succ[b].sort(key=lambda x: int(x[1:]))
        self.pred = {b: sorted([a for a in self.blocks if b in self.succ[a]], key=lambda x: int(x[1:])) for b in self.blocks}
        seen, stack = set(), self.blocks[:1]
        while stack:
            x = stack.pop()
            if x not in seen:
                seen.add(x)
                stack += self.succ[x]
        self.reachable = seen
        self.exits = [b for b in self.blocks if not self.succ[b]]

    # ---- definitions and uses
    def _effects(self, t):
        op = t[0]
        d = None
        us = []
        temp = lambda o: ("t", o[1]) if o[0] == "T" else None      # noqa: E731
        if op in ("CONST", "READ", "BIN", "UN") and t[1][0] == "T":
            d = ("t", t[1][1])
        if op == "WRITE" and t[1][0] == "S":
            d = ("S", t[1][1])
        if op == "READ" and t[2][0] == "S":
            us.append(("S", t[2][1]))
        srcs = {"WRITE": [t[2]] if len(t) > 2 else [], "BIN": [t[2], t[4]] if len(t) > 4 else [], "UN": [t[3]] if len(t) > 3 else [], "PRINT": [t[1]] if len(t) > 1 else [], "CJUMP": [t[1]] if len(t) > 1 else []}.get(op, [])
        for o in srcs:
            x = temp(o)
            if x is not None and x not in us:
                us.append(x)
        keep = lambda v: self.all_vars or v[0] == "S"     # noqa: E731
        return (d if d is not None and keep(d) else None), [u for u in us if keep(u)]

    def _defuse(self):
        self.defs = []                     # (did, var, instr)
        self.def_at = {}
        self.uses = []                     # (uid, var, instr)
        self.use_vars = {}
        for i, t in enumerate(self.code):
            d, us = self._effects(t)
            self.use_vars[i] = [v[1] for v in us]
            for v in us:
                self.uses.append((f"U{len(self.uses) + 1}", v[1], i))
            if d is not None:
                did = f"D{len(self.defs) + 1}"
                self.defs.append((did, d[1], i))
                self.def_at[i] = (did, d[1])
        self.vars = sorted({v for _, v, _ in self.defs} | {v for _, v, _ in self.uses} | set(self.symbols), key=lambda v: (v[0] != "S", int(re.sub(r"\D", "", v) or 0), v))

    # ---- boundary
    def boundary(self, kind, name):
        if name == "EMPTY":
            return set()
        if name == "ALL":
            return {d for d, _, _ in self.defs} if kind == "RD" else set(self.vars)
        return {v for v in self.vars if v.startswith("S_")}

    # ---- reaching definitions: forward, may, union; full sweeps; the block transfer is a WALK over the block's instructions
    def reaching(self, boundary: str = "EMPTY") -> dict:
        IN = {b: set() for b in self.blocks}
        OUT = {b: set() for b in self.blocks}
        bnd = self.boundary("RD", boundary)
        sweeps = 0
        while True:
            sweeps += 1
            changed = False
            for b in self.blocks:
                inn = set(bnd) if b == self.blocks[0] else set()
                for p in self.pred[b]:
                    inn |= OUT[p]
                cur = set(inn)
                s, e = self.span[b]
                for i in range(s, e):
                    if i in self.def_at:
                        did, var = self.def_at[i]
                        cur = {d for d in cur if next(v for x, v, _ in self.defs if x == d) != var} | {did}
                if inn != IN[b] or cur != OUT[b]:
                    changed = True
                IN[b], OUT[b] = inn, cur
            if not changed:
                break
        before, after = {}, {}
        for b in self.blocks:
            cur = set(IN[b])
            s, e = self.span[b]
            for i in range(s, e):
                before[i] = set(cur)
                if i in self.def_at:
                    did, var = self.def_at[i]
                    cur = {d for d in cur if next(v for x, v, _ in self.defs if x == d) != var} | {did}
                after[i] = set(cur)
        return {"IN": IN, "OUT": OUT, "before": before, "after": after, "sweeps": sweeps}

    # ---- liveness: backward, may, union; full sweeps in descending order; the block transfer is a BACKWARD WALK
    def liveness(self, boundary: str = "OBSERVABLE") -> dict:
        IN = {b: set() for b in self.blocks}
        OUT = {b: set() for b in self.blocks}
        bnd = self.boundary("LV", boundary)
        sweeps = 0
        while True:
            sweeps += 1
            changed = False
            for b in reversed(self.blocks):
                out = set(bnd) if not self.succ[b] else set()
                for s_ in self.succ[b]:
                    out |= IN[s_]
                cur = set(out)
                s, e = self.span[b]
                for i in range(e - 1, s - 1, -1):
                    if i in self.def_at:
                        cur.discard(self.def_at[i][1])
                    cur |= set(self.use_vars[i])
                if out != OUT[b] or cur != IN[b]:
                    changed = True
                IN[b], OUT[b] = cur, out
            if not changed:
                break
        before, after = {}, {}
        for b in self.blocks:
            cur = set(OUT[b])
            s, e = self.span[b]
            for i in range(e - 1, s - 1, -1):
                after[i] = set(cur)
                if i in self.def_at:
                    cur.discard(self.def_at[i][1])
                cur |= set(self.use_vars[i])
                before[i] = set(cur)
        return {"IN": IN, "OUT": OUT, "before": before, "after": after, "sweeps": sweeps}

    def solve(self, kind: str, boundary: str | None = None) -> dict:
        return self.reaching(boundary or "EMPTY") if kind == "RD" else self.liveness(boundary or "OBSERVABLE")


def ref_for_source(source: str, vars_policy: str = "symbols") -> RefAnalysis:
    """The reference's view of a ForgeLang source, built entirely through the INDEPENDENT Arc 9 / 10 references (reference lowering, reference storage model)."""
    r = RefStorage(source)
    return RefAnalysis(r.lines, list(r.symbols), vars_policy)


# ---- self-test: the reference itself behaves as documented (hand-stated expectations)
if __name__ == "__main__":
    # straight line: x = 1 (D1); x = 2 (D2); print x
    a = RefAnalysis(["CONST t0, 1", "WRITE S_1, t0", "CONST t1, 2", "WRITE S_1, t1", "READ t2, S_1", "PRINT t2"], ["S_1"])
    r = a.reaching()
    assert r["OUT"]["B0"] == {"D2"} and r["before"][4] == {"D2"} and r["before"][3] == {"D1"} and r["sweeps"] == 2, r
    l = a.liveness("EMPTY")
    assert l["before"][3] == set() and l["after"][3] == {"S_1"} and l["before"][4] == {"S_1"} and l["after"][4] == set() and l["after"][1] == set(), l       # the first write is dead
    l2 = a.liveness("OBSERVABLE")
    assert l2["after"][4] == {"S_1"} and l2["after"][1] == set()
    # diamond: two definitions reach the join
    d = RefAnalysis(["CONST t0, 1", "WRITE S_1, t0", "CONST t1, 1", "CJUMP t1, L_t, L_e", "LABEL L_t", "CONST t2, 2", "WRITE S_1, t2", "LABEL L_e", "READ t3, S_1", "PRINT t3"], ["S_1"])
    assert d.blocks == ["B0", "B1", "B2"] and d.succ == {"B0": ["B1", "B2"], "B1": ["B2"], "B2": []}
    assert d.reaching()["IN"]["B2"] == {"D1", "D2"}
    assert d.liveness("EMPTY")["OUT"]["B0"] == {"S_1"} and d.liveness("EMPTY")["IN"]["B1"] == set() and d.liveness("EMPTY")["IN"]["B2"] == {"S_1"}
    # cycle: a fact returns around the back edge
    c = RefAnalysis(["CONST t0, 0", "WRITE S_1, t0", "LABEL L_top", "READ t1, S_1", "CONST t2, 3", "BIN t3, t1, <, t2", "CJUMP t3, L_body, L_out", "LABEL L_body", "READ t4, S_1", "CONST t5, 1", "BIN t6, t4, +, t5",
                     "WRITE S_1, t6", "JUMP L_top", "LABEL L_out"], ["S_1"])
    rc = c.reaching()
    assert c.blocks == ["B0", "B1", "B2", "B3", "B4"] or len(c.blocks) >= 4
    assert rc["sweeps"] >= 3 and {"D1", "D2"} <= rc["IN"]["B1"]
    # unreachable block is flagged
    u = RefAnalysis(["CONST t0, 1", "JUMP L_end", "PRINT t0", "LABEL L_end", "CONST t1, 9", "PRINT t1"], [])
    assert u.reachable == {"B0", "B2"} and "B1" not in u.reachable
    # shadowing: two different symbols are different variables
    s = RefAnalysis(["CONST t0, 1", "WRITE S_1, t0", "CONST t1, 2", "WRITE S_2, t1", "READ t2, S_1", "PRINT t2"], ["S_1", "S_2"])
    assert s.reaching()["before"][4] == {"D1", "D2"} and {x for x in s.reaching()["before"][4] if next(v for dd, v, _ in s.defs if dd == x) == "S_1"} == {"D1"}
    print("reference analyzer self-test passed")
