"""Arc 12 INDEPENDENT REFERENCE OPTIMIZER (test support).

It imports NOTHING from production Arc 12 (no model, rules, optimizer, cost, equivalence, faults, fixtures, UI, visuals, Sandbox or mission module) and nothing from production
Arc 9 / 10 / 11 either. It builds only on the INDEPENDENT references of the earlier arcs - Arc 9's reference lowerer, Arc 10's reference storage model and Arc 11's reference
machine (which it also uses to EXECUTE baselines and candidates) - and re-implements optimization itself in a deliberately DIFFERENT style from production:

    production   looks BACKWARD from each instruction inside its block (nearest definition / nearest write);
    reference    makes ONE FORWARD pass, carrying "what is known right now" (constants, definitions, writes) and snapshotting it before every instruction.

Both are written from the rule contract in the production model's docstring. Operators are the Arc 11 reference's own; instructions are plain text lines; every rule returns the same
ingredients: the classification, the list of (precondition id, holds), the rewritten lines and scopes.

    RefOpt(lines, cells, types, instr_scope, ...)   .find()  .check(rule, i, aux)  .apply(rule, i, aux)  .optimize(order)   .behavior()   .cost()

Self-test:  python -m components.compiler_construction.cc_arc12_reference_model_tests
"""

from __future__ import annotations

import re

from components.compiler_construction.cc_arc10_reference_model_tests import RefStorage
from components.compiler_construction.cc_arc11_reference_model_tests import Fault, RefMachine, binop, parse, unop

RULES = ("CONST_FOLD", "CONST_PROP", "COPY_PROP", "ALG_ADD_ZERO", "ALG_MUL_ONE", "ALG_DIV_SELF", "BRANCH_SIMPLIFY", "UNREACHABLE_BLOCK", "JUMP_CLEANUP", "UNUSED_LABEL")
SAFE, UNSAFE, NA = "SAFE", "UNSAFE", "NOT APPLICABLE"
PRE = {  # rule -> ordered precondition ids ; the first PAT[rule] ids form the pattern
    "CONST_FOLD": ["OPERAND_A_CONSTANT", "OPERAND_B_CONSTANT", "OPERATION_DEFINED"],
    "CONST_PROP": ["WRITE_IN_BLOCK", "STORED_VALUE_CONSTANT", "NO_INTERVENING_WRITE", "STORAGE_ACCESS_ACTIVE"],
    "COPY_PROP": ["WRITE_IN_BLOCK", "STORED_VALUE_IS_COPY", "NO_INTERVENING_WRITE", "ORIGINAL_UNCHANGED", "ORIGINAL_ACTIVE"],
    "ALG_ADD_ZERO": ["IDENTITY_OPERAND", "OTHER_OPERAND_INTEGER", "CONSUMERS_LOCAL"], "ALG_MUL_ONE": ["IDENTITY_OPERAND", "OTHER_OPERAND_INTEGER", "CONSUMERS_LOCAL"],
    "ALG_DIV_SELF": ["OPERANDS_EQUAL", "OPERAND_INTEGER", "OPERAND_NONZERO"], "BRANCH_SIMPLIFY": ["CONDITION_CONSTANT", "CONDITION_BOOLEAN", "TARGETS_DEFINED"],
    "UNREACHABLE_BLOCK": ["NOT_ENTRY", "STATICALLY_UNREACHABLE", "NO_LABEL_REFERENCES", "NO_OUTSIDE_TEMP_USE"], "JUMP_CLEANUP": ["IS_JUMP", "TARGET_FOLLOWS"], "UNUSED_LABEL": ["IS_LABEL", "LABEL_UNREFERENCED"],
}
PAT = {"CONST_FOLD": 2, "CONST_PROP": 2, "COPY_PROP": 2, "ALG_ADD_ZERO": 1, "ALG_MUL_ONE": 1, "ALG_DIV_SELF": 1, "BRANCH_SIMPLIFY": 1, "UNREACHABLE_BLOCK": 1, "JUMP_CLEANUP": 1, "UNUSED_LABEL": 1}


def fmt(v) -> str:
    return "true" if v is True else "false" if v is False else str(v)


def lit_of(tok: str):
    return True if tok == "true" else False if tok == "false" else int(tok)


def ty_of(v) -> str:
    return "bool" if isinstance(v, bool) else "int"


def unparse(t: tuple) -> str:
    k = t[0]
    if k == "BIN":
        return f"BIN {t[1][1]}, {t[2][1]}, {t[3]}, {t[4][1]}"
    if k == "UN":
        return f"UN {t[1][1]}, {t[2]}, {t[3][1]}"
    if k == "CJUMP":
        return f"CJUMP {t[1][1]}, {t[2][1]}, {t[3][1]}"
    if k in ("LABEL", "JUMP"):
        return f"{k} {t[1][1]}"
    if k in ("CONST", "READ", "WRITE"):
        return f"{k} {t[1][1]}, {t[2][1]}"
    if k == "PRINT":
        return f"PRINT {t[1][1]}"
    return k


def uses(t: tuple) -> list[str]:
    k = t[0]
    toks = {"WRITE": [t[2]] if len(t) > 2 else [], "BIN": [t[2], t[4]] if len(t) > 4 else [], "UN": [t[3]] if len(t) > 3 else [], "PRINT": [t[1]] if len(t) > 1 else [],
            "CJUMP": [t[1]] if len(t) > 1 else []}.get(k, [])
    return [x[1] for x in toks if x[0] == "T"]


def defines(t: tuple) -> str | None:
    return t[1][1] if t[0] in ("CONST", "READ", "BIN", "UN") else None


def labels_named(t: tuple) -> list[str]:
    if t[0] == "JUMP":
        return [t[1][1]]
    if t[0] == "CJUMP":
        return [t[2][1], t[3][1]]
    return []


class RefOpt:
    def __init__(self, lines, cells: dict, types: dict, instr_scope=None, sym_scope=None, scope_parent=None, max_steps: int = 1000):
        self.lines = list(lines)
        self.cells = dict(cells)
        self.types = dict(types)
        self.instr_scope = list(instr_scope) if instr_scope else []
        self.sym_scope = dict(sym_scope or {})
        self.scope_parent = dict(scope_parent or {})
        self.max_steps = max_steps
        self.code = [parse(x) for x in self.lines]
        self.n = len(self.lines)
        self._facts = self._forward()
        self._cfg = self._blocks()

    # ---- one FORWARD pass: what is known just before each instruction
    def _forward(self):
        out, const, tdef, writes = [], {}, {}, {}
        for i, t in enumerate(self.code):
            out.append({"const": dict(const), "tdef": dict(tdef), "writes": {c: list(w) for c, w in writes.items()}})
            k = t[0]
            if k == "LABEL" or k in ("JUMP", "CJUMP"):
                const.clear(), tdef.clear(), writes.clear()
                continue
            d = defines(t)
            if d is not None:
                tdef[d] = i
                if k == "CONST":
                    v = lit_of(t[2][1])
                    const[d] = (v, ty_of(v), i)
                else:
                    const.pop(d, None)
            if k == "WRITE":
                c = self.cells.get(t[1][1])
                if c is not None:
                    writes.setdefault(c, []).append(i)
        return out

    def _blocks(self):
        starts = sorted({0} | {i for i, t in enumerate(self.code) if t[0] == "LABEL"} | {i + 1 for i, t in enumerate(self.code) if t[0] in ("JUMP", "CJUMP") and i + 1 < self.n}) if self.n else []
        blocks = [(s, starts[k + 1] if k + 1 < len(starts) else self.n) for k, s in enumerate(starts)]
        block_of = {}
        for b, (s, e) in enumerate(blocks):
            for i in range(s, e):
                block_of[i] = b
        label_block = {}
        for i, t in enumerate(self.code):
            if t[0] == "LABEL":
                label_block.setdefault(t[1][1], block_of[i])
        succ = {b: [] for b in range(len(blocks))}
        for b, (s, e) in enumerate(blocks):
            last = self.code[e - 1]
            if last[0] == "JUMP":
                succ[b] += [label_block[last[1][1]]] if last[1][1] in label_block else []
            elif last[0] == "CJUMP":
                succ[b] += [label_block[x[1]] for x in (last[2], last[3]) if x[1] in label_block]
            elif b + 1 < len(blocks):
                succ[b].append(b + 1)
        seen, stack = set(), [0] if blocks else []
        while stack:
            x = stack.pop()
            if x not in seen:
                seen.add(x)
                stack += succ[x]
        return {"blocks": blocks, "reach": seen}

    # ---- helpers
    def _active(self, pc: int, sid: str) -> bool:
        if not self.instr_scope or not (0 <= pc < len(self.instr_scope)):
            return True
        sc = self.sym_scope.get(sid)
        chain, cur = [], self.instr_scope[pc]
        while cur is not None and cur in self.scope_parent:
            chain.append(cur)
            cur = self.scope_parent[cur]
        return sc is None or sc in chain

    def _ttype(self, name: str):
        for t in self.code:
            if defines(t) == name:
                if t[0] == "CONST":
                    return ty_of(lit_of(t[2][1]))
                if t[0] == "READ":
                    return self.types.get(t[2][1])
                return "int" if t[0] == "BIN" and t[3] in ("+", "-", "*", "/") else "bool"
        return None

    def _end(self, i: int) -> int:
        k = i
        while k < self.n:
            if k > i and self.code[k][0] == "LABEL":
                return k
            if self.code[k][0] in ("JUMP", "CJUMP"):
                return k + 1
            k += 1
        return self.n

    def _consumers(self, name: str, skip=()) -> list[int]:
        return [k for k, t in enumerate(self.code) if k not in skip and name in uses(t)]

    def _cell(self, tok):
        return self.cells.get(tok[1]) if tok[0] == "S" else None

    @staticmethod
    def _classify(rule: str, rows: list) -> tuple[str, list]:
        ids = PRE[rule]
        got = dict(rows)
        full = [(p, got.get(p)) for p in ids]
        if not all(h for p, h in full[:PAT[rule]]):
            return NA, full
        return (SAFE if all(h for _, h in full) else UNSAFE), full

    def _na(self, rule, pid):
        return self._classify(rule, [(pid, False)])

    # ---- check: (classification, [(pid, holds)], aux used)
    def check(self, rule: str, i: int, aux: int = -1):
        t = self.code[i] if 0 <= i < self.n else ("?",)
        f = self._facts[i] if 0 <= i < self.n else None
        k = t[0]
        if rule == "CONST_FOLD":
            if k not in ("BIN", "UN"):
                return (*self._na(rule, "OPERAND_A_CONSTANT"), -1)
            ops = [t[2], t[4]] if k == "BIN" else [t[3]]
            c = [f["const"].get(o[1]) if o[0] == "T" else None for o in ops]
            rows = [("OPERAND_A_CONSTANT", c[0] is not None), ("OPERAND_B_CONSTANT", (c[1] is not None) if k == "BIN" else True)]
            if all(x is not None for x in c):
                try:
                    binop(t[3], c[0][0], c[1][0]) if k == "BIN" else unop(t[2], c[0][0])
                    rows.append(("OPERATION_DEFINED", True))
                except Fault:
                    rows.append(("OPERATION_DEFINED", False))
            return (*self._classify(rule, rows), -1)
        if rule in ("CONST_PROP", "COPY_PROP"):
            cell = self._cell(t[2]) if k == "READ" else None
            if cell is None:
                return (*self._na(rule, "WRITE_IN_BLOCK"), aux)
            ws = f["writes"].get(cell, [])
            if not ws:
                return (*self._na(rule, "WRITE_IN_BLOCK"), aux)
            j = ws[-1] if aux < 0 else aux
            if j not in ws:
                return (*self._na(rule, "WRITE_IN_BLOCK"), j)
            stored = self.code[j][2][1]
            fj = self._facts[j]
            if rule == "CONST_PROP":
                c = fj["const"].get(stored)
                rows = [("WRITE_IN_BLOCK", True), ("STORED_VALUE_CONSTANT", c is not None)]
                if c is not None:
                    rows += [("NO_INTERVENING_WRITE", j == ws[-1]), ("STORAGE_ACCESS_ACTIVE", self._active(i, t[2][1]))]
                return (*self._classify(rule, rows), j)
            d = fj["tdef"].get(stored)
            src = self.code[d] if d is not None and self.code[d][0] == "READ" else None
            c1 = self._cell(src[2]) if src is not None else None
            is_copy = src is not None and c1 is not None and c1 != cell
            rows = [("WRITE_IN_BLOCK", True), ("STORED_VALUE_IS_COPY", is_copy)]
            if is_copy:
                rows += [("NO_INTERVENING_WRITE", j == ws[-1]), ("ORIGINAL_UNCHANGED", not any(w > d for w in f["writes"].get(c1, []))), ("ORIGINAL_ACTIVE", self._active(i, src[2][1]))]
            return (*self._classify(rule, rows), j)
        if rule in ("ALG_ADD_ZERO", "ALG_MUL_ONE"):
            ident, both, right = (0, "+", "-") if rule == "ALG_ADD_ZERO" else (1, "*", "/")
            if k != "BIN" or t[3] not in (both, right):
                return (*self._na(rule, "IDENTITY_OPERAND"), -1)
            def is_id(o):
                c = f["const"].get(o[1]) if o[0] == "T" else None
                return c is not None and c[1] == "int" and c[0] == ident
            side = "b" if is_id(t[4]) else ("a" if t[3] == both and is_id(t[2]) else None)
            if side is None:
                return (*self._na(rule, "IDENTITY_OPERAND"), -1)
            other = t[2] if side == "b" else t[4]
            end = self._end(i)
            rows = [("IDENTITY_OPERAND", True), ("OTHER_OPERAND_INTEGER", self._ttype(other[1]) == "int"), ("CONSUMERS_LOCAL", all(i < c < end for c in self._consumers(t[1][1])))]
            return (*self._classify(rule, rows), -1)
        if rule == "ALG_DIV_SELF":
            if k != "BIN" or t[3] != "/":
                return (*self._na(rule, "OPERANDS_EQUAL"), -1)
            a, b = t[2][1], t[4][1]
            ca, cb = f["const"].get(a), f["const"].get(b)
            if a == b:
                eq = True
            elif ca and cb:
                eq = ca[0] == cb[0] and ca[1] == cb[1]
            else:
                da, db = f["tdef"].get(a), f["tdef"].get(b)
                eq = False
                if da is not None and db is not None and self.code[da][0] == "READ" and self.code[db][0] == "READ" and self._cell(self.code[da][2]) is not None and self._cell(self.code[da][2]) == self._cell(self.code[db][2]):
                    eq = not any(w > min(da, db) for w in f["writes"].get(self._cell(self.code[da][2]), []))
            rows = [("OPERANDS_EQUAL", eq)]
            if eq:
                rows += [("OPERAND_INTEGER", self._ttype(a) == "int"), ("OPERAND_NONZERO", ca is not None and ca[1] == "int" and ca[0] != 0)]
            return (*self._classify(rule, rows), -1)
        if rule == "BRANCH_SIMPLIFY":
            if k != "CJUMP":
                return (*self._na(rule, "CONDITION_CONSTANT"), -1)
            c = f["const"].get(t[1][1]) if t[1][0] == "T" else None
            rows = [("CONDITION_CONSTANT", c is not None)]
            if c is not None:
                names = [x[1][1] for x in self.code if x[0] == "LABEL"]
                rows += [("CONDITION_BOOLEAN", c[1] == "bool"), ("TARGETS_DEFINED", names.count(t[2][1]) == 1 and names.count(t[3][1]) == 1)]
            return (*self._classify(rule, rows), -1)
        if rule == "UNREACHABLE_BLOCK":
            blocks = self._cfg["blocks"]
            b = next((x for x, (s, e) in enumerate(blocks) if s == i), None)
            if b is None or b == 0:
                return (*self._na(rule, "NOT_ENTRY"), -1)
            s, e = blocks[b]
            rng = set(range(s, e))
            inside = {x[1][1] for x in (self.code[m] for m in rng) if x[0] == "LABEL"}
            refs = any(m not in rng and inside & set(labels_named(self.code[m])) for m in range(self.n))
            deft = {defines(self.code[m]) for m in rng if defines(self.code[m])}
            outside = any(m not in rng and deft & set(uses(self.code[m])) for m in range(self.n))
            rows = [("NOT_ENTRY", True), ("STATICALLY_UNREACHABLE", b not in self._cfg["reach"]), ("NO_LABEL_REFERENCES", not refs), ("NO_OUTSIDE_TEMP_USE", not outside)]
            return (*self._classify(rule, rows), -1)
        if rule == "JUMP_CLEANUP":
            if k != "JUMP":
                return (*self._na(rule, "IS_JUMP"), -1)
            m, follows = i + 1, False
            while m < self.n and self.code[m][0] == "LABEL":
                follows = follows or self.code[m][1][1] == t[1][1]
                m += 1
            return (*self._classify(rule, [("IS_JUMP", True), ("TARGET_FOLLOWS", follows)]), -1)
        if k != "LABEL":
            return (*self._na(rule, "IS_LABEL"), -1)
        return (*self._classify(rule, [("IS_LABEL", True), ("LABEL_UNREFERENCED", not any(t[1][1] in labels_named(x) for x in self.code))]), -1)

    # ---- enumeration
    def find(self, rules=RULES):
        out = []
        for rule in rules:
            for i, t in enumerate(self.code):
                k = t[0]
                if rule == "UNREACHABLE_BLOCK":
                    anchors = [(i, -1)] if any(s == i for s, _ in self._cfg["blocks"]) else []
                elif rule in ("CONST_PROP", "COPY_PROP"):
                    cell = self._cell(t[2]) if k == "READ" else None
                    anchors = [(i, j) for j in self._facts[i]["writes"].get(cell, [])] if cell is not None else []
                elif (rule == "CONST_FOLD" and k in ("BIN", "UN")) or (rule in ("ALG_ADD_ZERO", "ALG_MUL_ONE", "ALG_DIV_SELF") and k == "BIN") or (rule == "BRANCH_SIMPLIFY" and k == "CJUMP") \
                        or (rule == "JUMP_CLEANUP" and k == "JUMP") or (rule == "UNUSED_LABEL" and k == "LABEL"):
                    anchors = [(i, -1)]
                else:
                    anchors = []
                for a, aux in anchors:
                    cls, rows, ax = self.check(rule, a, aux)
                    if cls != NA:
                        out.append((a, RULES.index(rule), ax, rule, cls, rows))
        return sorted(out, key=lambda x: x[:3])

    # ---- the rewrite (text lines + scopes)
    def apply(self, rule: str, i: int, aux: int = -1):
        cls, rows, j = self.check(rule, i, aux)
        if cls == NA:
            return None
        t, f = self.code[i], self._facts[i]
        repl: dict[int, str] = {}
        dele: set[int] = set()
        drop: list[int] = []
        if rule == "CONST_FOLD":
            ops = [t[2], t[4]] if t[0] == "BIN" else [t[3]]
            cs = [f["const"][o[1]] for o in ops]
            try:
                v = binop(t[3], cs[0][0], cs[1][0]) if t[0] == "BIN" else unop(t[2], cs[0][0])
            except Fault:
                v = 0
            repl[i] = f"CONST {t[1][1]}, {fmt(v)}"
            drop = [c[2] for c in cs]
        elif rule == "CONST_PROP":
            repl[i] = f"CONST {t[1][1]}, {fmt(self._facts[j]['const'][self.code[j][2][1]][0])}"
        elif rule == "COPY_PROP":
            d = self._facts[j]["tdef"][self.code[j][2][1]]
            repl[i] = f"READ {t[1][1]}, {self.code[d][2][1]}"
        elif rule in ("ALG_ADD_ZERO", "ALG_MUL_ONE"):
            ident = 0 if rule == "ALG_ADD_ZERO" else 1
            c = f["const"].get(t[4][1]) if t[4][0] == "T" else None
            right = c is not None and c[1] == "int" and c[0] == ident
            other, idc = (t[2], c) if right else (t[4], f["const"][t[2][1]])
            for m in self._consumers(t[1][1]):
                u = self.code[m]
                new = u
                if u[0] in ("BIN", "UN", "PRINT", "CJUMP", "WRITE"):
                    parts = list(u)
                    slots = {"WRITE": [2], "BIN": [2, 4], "UN": [3], "PRINT": [1], "CJUMP": [1]}[u[0]]
                    for s in slots:
                        if parts[s] == ("T", t[1][1]):
                            parts[s] = ("T", other[1])
                    new = tuple(parts)
                repl[m] = unparse(new)
            dele = {i}
            drop = [idc[2]]
        elif rule == "ALG_DIV_SELF":
            repl[i] = f"CONST {t[1][1]}, 1"
        elif rule == "BRANCH_SIMPLIFY":
            c = f["const"][t[1][1]]
            repl[i] = f"JUMP {(t[2] if c[0] else t[3])[1]}"
            drop = [c[2]]
        elif rule == "UNREACHABLE_BLOCK":
            s, e = next((s, e) for s, e in self._cfg["blocks"] if s == i)
            dele = set(range(s, e))
        else:
            dele = {i}
        lines = list(self.lines)
        for m, text in repl.items():
            lines[m] = text
        parsed = [parse(x) for x in lines]
        for c in drop:
            if c in dele or parsed[c][0] != "CONST":
                continue
            name = parsed[c][1][1]
            if not any(name in uses(parsed[m]) for m in range(len(parsed)) if m not in dele and m != c):
                dele.add(c)
        keep = [m for m in range(len(lines)) if m not in dele]
        sc = [self.instr_scope[m] for m in keep] if self.instr_scope else []
        return {"lines": [lines[m] for m in keep], "scopes": sc, "replaced": sorted(repl), "removed": sorted(dele), "classification": cls, "rows": rows}

    def with_lines(self, lines, scopes):
        return RefOpt(lines, self.cells, self.types, scopes, self.sym_scope, self.scope_parent, self.max_steps)

    # ---- pipeline
    def optimize(self, order=RULES, max_rounds: int = 6, max_transforms: int = 64):
        cur, steps, stable, truncated = self, [], False, False
        rounds = 0
        for rounds in range(1, max_rounds + 1):
            changed = False
            for rule in order:
                while True:
                    if len(steps) >= max_transforms:
                        truncated = True
                        break
                    pick = next((m for m in cur.find((rule,)) if m[4] == SAFE), None)
                    if pick is None:
                        break
                    res = cur.apply(rule, pick[0], pick[2])
                    steps.append((rule, pick[0], pick[2]))
                    cur = cur.with_lines(res["lines"], res["scopes"])
                    changed = True
            if truncated:
                break
            if not changed:
                stable = True
                break
        if not truncated and not stable:
            stable = not any(m[4] == SAFE for m in cur.find(order))
        return {"opt": cur, "steps": steps, "rounds": rounds, "stable": stable, "truncated": truncated}

    # ---- execution (the Arc 11 reference machine) and the observation contract
    def machine(self) -> RefMachine:
        return RefMachine(self.lines, self.cells, self.scope_parent, self.sym_scope, self.instr_scope, self.max_steps)

    def run(self) -> dict:
        return self.machine().run()

    def behavior(self, res: dict | None = None) -> tuple:
        res = res or self.run()
        st = res["state"]
        return (st["status"], tuple(fmt(v) for v in st["out"]), tuple((sid, fmt(st["store"][c]) if c in st["store"] else "(undefined)") for sid, c in sorted(self.cells.items(), key=lambda kv: kv[1])),
                st["fault"][0] if st["fault"] else None)

    def cost(self, res: dict | None = None) -> dict:  # noqa: D102
        res = res or self.run()
        kinds: dict = {}
        for e in res["events"]:
            if e["fault"] is None and e["text"] is not None:
                kinds[e["text"].split(" ")[0]] = kinds.get(e["text"].split(" ")[0], 0) + 1
        return {"static": self.n, "dynamic": res["state"]["n"], "temps": len({defines(t) for t in self.code if defines(t)}), "kinds": kinds}


def same_behavior(b1: tuple, b2: tuple) -> bool:
    """The reference's own statement of the observation contract: same status, output, final symbol values and fault - except that a run cut off by its step budget is
    observed by its status and its output PREFIX; its final symbol values and fault are STILL compared exactly."""
    if b1[0] != b2[0]:
        return False
    if b1[0] == "STEP_LIMIT_REACHED":
        n = min(len(b1[1]), len(b2[1]))
        return b1[1][:n] == b2[1][:n] and b1[2:] == b2[2:]            # the output prefix rule applies to the output ONLY: final symbols and fault are compared exactly
    return b1[1:] == b2[1:]


def ref_opt_for_source(source: str, max_steps: int = 1000) -> RefOpt:
    r = RefStorage(source)
    lay = r.canonical_layout()
    cells = {sid: f"{lay[sid][1]}.{lay[sid][0]}{lay[sid][2]}" for sid in r.symbols}
    types = {sid: v[1] for sid, v in r.symbols.items()}
    sym_scope = {sid: v[2] for sid, v in r.symbols.items()}
    return RefOpt(r.lines, cells, types, [r.instr_scope(k) for k in range(len(r.lines))], sym_scope, dict(r.scopes), max_steps)


# ---- self-test: the reference itself behaves as documented (hand-stated expectations)
if __name__ == "__main__":
    cells = {"S_1": "F0.slot0", "S_2": "F0.slot1"}
    types = {"S_1": "int", "S_2": "int"}
    # fold: CONST 2 / CONST 3 / BIN + / PRINT  -> CONST 5 / PRINT
    o = RefOpt(["CONST t0, 2", "CONST t1, 3", "BIN t2, t0, +, t1", "PRINT t2"], cells, types)
    assert [(m[0], m[3], m[4]) for m in o.find()] == [(2, "CONST_FOLD", SAFE)], o.find()
    r = o.apply("CONST_FOLD", 2)
    assert r["lines"] == ["CONST t2, 5", "PRINT t2"], r
    # a zero divisor is UNSAFE, never folded
    o = RefOpt(["CONST t0, 1", "CONST t1, 0", "BIN t2, t0, /, t1", "PRINT t2"], cells, types)
    assert [(m[3], m[4]) for m in o.find()] == [("CONST_FOLD", UNSAFE)]
    # propagation: nearest write is SAFE, an earlier write across an intervening write is UNSAFE
    o = RefOpt(["CONST t0, 1", "WRITE S_1, t0", "CONST t1, 2", "WRITE S_1, t1", "READ t2, S_1", "PRINT t2"], cells, types)
    got = {(m[2], m[4]) for m in o.find(("CONST_PROP",))}
    assert got == {(3, SAFE), (1, UNSAFE)}, got
    # a label ends the look
    o = RefOpt(["CONST t0, 1", "WRITE S_1, t0", "LABEL L", "READ t1, S_1", "PRINT t1"], cells, types)
    assert o.find(("CONST_PROP",)) == []
    # branch + unreachable + jump cleanup
    o = RefOpt(["CONST t0, true", "CJUMP t0, L1, L2", "LABEL L1", "CONST t1, 1", "PRINT t1", "JUMP L3", "LABEL L2", "CONST t2, 2", "PRINT t2", "LABEL L3"], cells, types)
    res = o.optimize()
    assert res["opt"].lines == ["CONST t1, 1", "PRINT t1"], res["opt"].lines
    assert res["opt"].behavior() == o.behavior()[:1] + (("1",),) + o.behavior()[2:], (res["opt"].behavior(), o.behavior())
    # x / x is UNSAFE when x is not known non-zero
    o = RefOpt(["LABEL L", "READ t0, S_1", "READ t1, S_1", "BIN t2, t0, /, t1", "PRINT t2"], cells, types)
    assert [(m[3], m[4]) for m in o.find(("ALG_DIV_SELF",))] == [("ALG_DIV_SELF", UNSAFE)]
    print("reference optimizer self-test passed")
