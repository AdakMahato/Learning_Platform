"""Arc 10 INDEPENDENT REFERENCE MODEL (test support).

It imports NOTHING from production Arc 10 and nothing from production Arc 9. It builds on the independent semantic reference of Arc 8 (`RefModel`: its own
parser, node numbering and binding) and on Arc 9's independent reference lowerer / interpreter (`RefLowerer`, `RefInterpreter`: plain text IR lines), and
re-derives everything Arc 10 is about in a DIFFERENT style from production (plain tuples and dicts):

    scopes and symbol scopes      from the reference syntax tree
    canonical layout              slot per declaration in node order; temp cell per temporary number
    lifetimes                     min / max executed step of each scope (production walks a scope STACK instead)
    storage replay                values stored by location text, operators re-implemented here
    validity of a layout          a set of issue codes from plain rules (production: structured Issue objects)
    layout equivalence            the PARTITION of owners induced by shared cells (production: normalized rank tuples)

A layout is a dict  owner -> (kind, frame, index, region, type, scope)  with kind in {"slot", "temp"}.

Self-test:  python -m components.compiler_construction.cc_arc10_reference_model_tests
"""

from __future__ import annotations

import re
from collections import Counter

from components.compiler_construction.cc_arc9_reference_model_tests import RefInterpreter, RefLowerer, ref_source_eval


def _num(nid: str) -> int:
    return int(nid[1:])


class RefStorage:
    def __init__(self, source: str, lines: list[str] | None = None):
        self.low = RefLowerer(source)
        self.valid = False
        try:
            self.lines = list(lines) if lines is not None else self.low.run()
            self.valid = self.low.valid
        except Exception:  # noqa: BLE001
            self.lines = []
        self.m = self.low.m if self.valid else None
        if lines is not None:
            self.low.run()
            self.origin = self.low.origin if len(self.low.origin) == len(self.lines) else [None] * len(self.lines)
        else:
            self.origin = list(self.low.origin) if self.valid else []
        self.exec = RefInterpreter(self.lines).run() if self.lines else {"status": "HALTED", "output": [], "symbols": {}, "trace": [], "temps": {}, "steps": 0}
        if not self.valid:
            self.scopes, self.symbols = {}, {}
            return
        nodes = self.m.nodes
        real = sorted((n for n in nodes if re.fullmatch(r"N\d+", n)), key=_num)
        self.scope_nodes = [n for n in real if nodes[n].kind in ("Program", "Block")]
        self.scope_name = {n: f"SC{k}" for k, n in enumerate(self.scope_nodes)}
        self.scopes = {self.scope_name[n]: self._parent_scope(n) for n in self.scope_nodes}
        self.symbols = {}
        for n in real:
            if nodes[n].kind == "Declaration":
                self.symbols["S_" + n[1:]] = (nodes[n].intr["name"], nodes[n].intr["declared_type"], self.scope_name[self._scope_node(nodes[n].parent)], n)

    def _scope_node(self, nid: str | None) -> str:
        cur = nid
        while cur is not None and cur not in self.scope_name:
            cur = self.m.nodes[cur].parent if cur in self.m.nodes else None
        return cur if cur is not None else self.scope_nodes[0]

    def _parent_scope(self, n: str) -> str | None:
        up = self.m.nodes[n].parent
        return self.scope_name[self._scope_node(up)] if up is not None else None

    # ---- scope helpers
    def chain(self, sc: str) -> list[str]:
        out = []
        while sc is not None:
            out.append(sc)
            sc = self.scopes[sc]
        return out[::-1]

    def instr_scope(self, k: int) -> str:
        node = self.origin[k] if k < len(self.origin) else None
        return self.scope_name[self._scope_node(node)] if node is not None else "SC0"

    # ---- temporaries
    def temps(self) -> dict[str, str]:
        """temp name -> type (from the defining instruction)."""
        types: dict[str, str] = {}
        symtype = {sid: v[1] for sid, v in self.symbols.items()}
        for ln in self.lines:
            k, _, rest = ln.partition(" ")
            a = [x.strip() for x in rest.split(",")]
            if k == "CONST":
                types.setdefault(a[0], "bool" if a[1] in ("true", "false") else "int")
            elif k == "READ":
                types.setdefault(a[0], symtype.get(a[1], "int"))
            elif k == "UN":
                types.setdefault(a[0], "bool")
            elif k == "BIN":
                types.setdefault(a[0], "int" if a[2] in ("+", "-", "*", "/") else "bool")
        return types

    # ---- canonical layout
    def canonical_layout(self) -> dict[str, tuple]:
        lay = {}
        for slot, sid in enumerate(sorted(self.symbols, key=lambda s: int(s[2:]))):
            name, ty, sc, _ = self.symbols[sid]
            lay[sid] = ("slot", "F0", slot, "STACK", ty, sc)
        for t, ty in sorted(self.temps().items(), key=lambda kv: int(kv[0][1:])):
            lay[t] = ("temp", "F0", int(t[1:]), "STACK", ty, None)
        return lay

    # ---- lifetimes: min / max of executed steps per scope
    def trace_pcs(self) -> list[int]:
        """Executed instruction indices; a run that faults includes the faulting instruction (it was reached and touched storage)."""
        pcs = [pc for pc, _ in self.exec["trace"]]
        if self.exec.get("fault_pc") is not None:
            pcs.append(self.exec["fault_pc"])
        return pcs

    def lifetimes(self) -> dict[str, tuple]:
        pcs = self.trace_pcs()
        n = len(pcs)
        in_scope: dict[str, list[int]] = {}
        for step, pc in enumerate(pcs):
            for sc in self.chain(self.instr_scope(pc)):
                in_scope.setdefault(sc, []).append(step)
        out = {}
        for sid, (name, ty, sc, node) in self.symbols.items():
            steps = in_scope.get(sc)
            if not steps:
                out[sid] = (None, None, None)
                continue
            first_write = next((s for s, pc in enumerate(pcs) if self.lines[pc].startswith("WRITE ") and self.lines[pc].split(" ", 1)[1].split(",")[0].strip() == sid), None)
            out[sid] = (min(steps), first_write, max(steps) + 1 if max(steps) + 1 < n else n)
        defined: dict[str, int] = {}
        for step, pc in enumerate(pcs):
            ln = self.lines[pc]
            k, _, rest = ln.partition(" ")
            if k in ("CONST", "READ", "BIN", "UN"):
                defined.setdefault(rest.split(",")[0].strip(), step)
        for t in self.temps():
            out[t] = (0, defined.get(t), n)
        return out

    # ---- storage replay by location
    def replay(self, layout: dict[str, tuple], upto: int | None = None) -> dict:
        """Replay the executed steps against a layout, values stored BY CELL. `upto` stops before that step; `loads[step]` / `effects[step]` record READ results and
        WRITE (cell, before, after)."""
        store: dict[str, object] = {}
        out: list[str] = []
        loads: dict[int, object] = {}
        effects: dict[int, tuple] = {}
        fault = None

        def cell(owner):
            k, f, i, r, *_ = layout[owner]
            return f"{f}.{k}{i}"

        for step, pc in enumerate(self.trace_pcs()):
            if upto is not None and step >= upto:
                break
            ln = self.lines[pc]
            k, _, rest = ln.partition(" ")
            a = [x.strip() for x in rest.split(",")] if rest else []
            try:
                if k == "CONST":
                    store[cell(a[0])] = True if a[1] == "true" else False if a[1] == "false" else int(a[1])
                elif k == "READ":
                    loads[step] = store.get(cell(a[1]))
                    store[cell(a[0])] = loads[step]
                elif k == "WRITE":
                    effects[step] = (cell(a[0]), store.get(cell(a[0])), store.get(cell(a[1])))
                    store[cell(a[0])] = store.get(cell(a[1]))
                elif k == "BIN":
                    x, y = store.get(cell(a[1])), store.get(cell(a[3]))
                    if x is None or y is None:
                        raise ValueError("unset")
                    store[cell(a[0])] = _bin(a[2], x, y)
                elif k == "UN":
                    x = store.get(cell(a[2]))
                    if x is None:
                        raise ValueError("unset")
                    store[cell(a[0])] = not x
                elif k == "PRINT":
                    v = store.get(cell(a[0]))
                    out.append("true" if v is True else "false" if v is False else str(v))
            except (KeyError, ValueError, ZeroDivisionError):
                fault = "FAULT"
                break
        return {"output": out, "store": store, "fault": fault, "loads": loads, "effects": effects}

    def reconciles(self, layout: dict[str, tuple]) -> bool:
        r = self.replay(layout)
        sv = ref_source_eval(self.low.m.source) if hasattr(self.low.m, "source") else None
        ex_out = ["true" if v is True else "false" if v is False else str(v) for v in self.exec["output"]]
        if r["fault"] or r["output"] != ex_out:
            return False
        for sid, val in self.exec["symbols"].items():
            if sid in layout and r["store"].get(f"{layout[sid][1]}.{layout[sid][0]}{layout[sid][2]}") != val:
                return False
        return True

    # ---- validity of a layout (a set of issue codes)
    def layout_codes(self, layout: dict[str, tuple], frames: tuple = ("F0",)) -> set[str]:
        codes: set[str] = set()
        syms, temps = self.symbols, self.temps()
        for sid in syms:
            if sid not in layout:
                codes.add("STORAGE_MAPPING_ERROR")
        for t in temps:
            if t not in layout:
                codes.add("TEMP_STORAGE_ERROR")
        for owner, (kind, frame, idx, region, ty, scope) in layout.items():
            if owner not in syms and owner not in temps:
                codes.add("STORAGE_MAPPING_ERROR")
                continue
            if idx < 0:
                codes.add("FRAME_LAYOUT_ERROR")
            if owner in syms and kind != "slot":
                codes.add("FRAME_LAYOUT_ERROR")
            if owner in temps and kind != "temp":
                codes.add("TEMP_STORAGE_ERROR")
            if frame not in frames or frame != "F0":
                codes.add("FRAME_OWNERSHIP_ERROR")
            if region != "STACK":
                codes.add("REGION_ERROR")
            want = syms[owner][1] if owner in syms else temps[owner]
            if ty != want:
                codes.add("TYPE_STORAGE_ERROR")
            if owner in syms and scope != syms[owner][2]:
                same = [s for s, v in syms.items() if v[0] == syms[owner][0]]
                codes.add("SHADOWING_STORAGE_ERROR" if len(same) > 1 else "STORAGE_MAPPING_ERROR")
        cells = Counter((v[3], v[1], v[0], v[2]) for v in layout.values())
        for key, n in cells.items():
            if n > 1:
                owners = [o for o, v in layout.items() if (v[3], v[1], v[0], v[2]) == key]
                names = [syms[o][0] for o in owners if o in syms]
                codes.add("SHADOWING_STORAGE_ERROR" if len(names) != len(set(names)) else "SLOT_COLLISION")
        return codes

    def access_codes(self, layout: dict[str, tuple], life: dict[str, tuple]) -> set[str]:
        """Lifetime comparison with the reference lifetimes and the per-step access rules, from plain tuples."""
        codes: set[str] = set()
        ref_life = self.lifetimes()
        for owner, want in ref_life.items():
            got = life.get(owner)
            if got is None or tuple(got) != tuple(want):
                codes.add("LIFETIME_ERROR")

        def state(owner, step):
            iv = life.get(owner)
            if iv is None or iv[0] is None or step < iv[0]:
                return "UNALLOCATED"
            if iv[2] is not None and step >= iv[2]:
                return "INACTIVE"
            if iv[1] is None or step <= iv[1]:
                return "ALLOCATED_UNINITIALIZED"
            return "ACTIVE"

        for step, pc in enumerate(self.trace_pcs()):
            k, _, rest = self.lines[pc].partition(" ")
            a = [x.strip() for x in rest.split(",")] if rest else []
            if k not in ("READ", "WRITE"):
                continue
            sym = a[1] if k == "READ" else a[0]
            if sym not in layout:
                codes.add("SYMBOL_RESOLUTION_ERROR")
                continue
            st = state(sym, step)
            if st == "UNALLOCATED":
                codes.add("LIFETIME_ERROR")
            elif st == "INACTIVE":
                codes.add("INACTIVE_ACCESS")
            elif st == "ALLOCATED_UNINITIALIZED" and k == "READ":
                codes.add("UNINITIALIZED_ACCESS")
        return codes

    def identity_codes(self) -> set[str]:
        """Arc 7/8 binding (reference RefModel.binds) vs the symbol each IR READ/WRITE names, per instruction origin."""
        codes: set[str] = set()
        for k, ln in enumerate(self.lines):
            op, _, rest = ln.partition(" ")
            if op not in ("READ", "WRITE"):
                continue
            sym = [x.strip() for x in rest.split(",")][1 if op == "READ" else 0]
            node = self.origin[k]
            decl = self.m.binds.get(node) if node in self.m.binds else (node if self.m.nodes[node].kind == "Declaration" else None)
            if op == "WRITE" and self.m.nodes[node].kind == "Assignment":
                decl = self.m.binds.get(self.m.kids(node)["lhs"])
            if decl is not None and "S_" + decl[1:] != sym:
                codes.add("IR_STORAGE_MISMATCH")
        return codes


def _bin(op: str, x, y):
    is_int = lambda v: isinstance(v, int) and not isinstance(v, bool)
    if op in ("+", "-", "*", "/", "<", "<=", ">", ">=") and not (is_int(x) and is_int(y)):
        raise ValueError("type")
    if op in ("&&", "||") and not (isinstance(x, bool) and isinstance(y, bool)):
        raise ValueError("type")
    if op in ("==", "!=") and type(x) is not type(y):
        raise ValueError("type")
    if op == "+":
        return x + y
    if op == "-":
        return x - y
    if op == "*":
        return x * y
    if op == "/":
        if y == 0:
            raise ZeroDivisionError
        q = abs(x) // abs(y)
        return q if (x >= 0) == (y >= 0) else -q
    return {"<": lambda: x < y, "<=": lambda: x <= y, ">": lambda: x > y, ">=": lambda: x >= y, "==": lambda: x == y, "!=": lambda: x != y, "&&": lambda: x and y, "||": lambda: x or y}[op]()


# ---- independent layout equivalence: the PARTITION of owners induced by shared cells --------------------------------------------------------
def ref_layout_equivalent(candidate: dict[str, tuple], canonical: dict[str, tuple]) -> bool:
    """Equivalent iff the same owners, each with the same kind / type / region / scope, in the same frame (names compared), and the same partition of owners
    into shared cells (for a valid layout: every owner in its own cell)."""
    if set(candidate) != set(canonical):
        return False
    for o in candidate:
        k1, f1, i1, r1, t1, s1 = candidate[o]
        k2, f2, i2, r2, t2, s2 = canonical[o]
        if (k1, f1, r1, t1, s1) != (k2, f2, r2, t2, s2) or i1 < 0:
            return False

    def partition(lay):
        cells: dict[tuple, set] = {}
        for o, (k, f, i, r, *_rest) in lay.items():
            cells.setdefault((r, f, k, i), set()).add(o)
        return {frozenset(v) for v in cells.values()}

    return partition(candidate) == partition(canonical)


def ref_state(interval: tuple, step: int) -> str:
    """Storage state while step `step` executes, from a plain (enter, activate, exit) tuple."""
    enter, activate, exit_ = interval
    if enter is None or step < enter:
        return "UNALLOCATED"
    if exit_ is not None and step >= exit_:
        return "INACTIVE"
    if activate is None or step <= activate:
        return "ALLOCATED_UNINITIALIZED"
    return "ACTIVE"


def ref_scope_events(r: "RefStorage") -> list[tuple[int, str, str]]:
    """Scope events from the min / max executed step of each scope (production walks a stack): (step, kind, scope)."""
    pcs = r.trace_pcs()
    n = len(pcs)
    span: dict[str, list[int]] = {}
    for step, pc in enumerate(pcs):
        for sc in r.chain(r.instr_scope(pc)):
            span.setdefault(sc, []).append(step)
    ev = [(min(v), "ENTER_SCOPE", sc, len(r.chain(sc))) for sc, v in span.items()] + [(max(v) + 1 if max(v) + 1 < n else n, "EXIT_SCOPE", sc, -len(r.chain(sc))) for sc, v in span.items()]
    ev.sort(key=lambda e: (e[0], 0 if e[1] == "EXIT_SCOPE" else 1, e[3] if e[1] == "ENTER_SCOPE" else e[3]))
    return [(st_, k, sc) for st_, k, sc, _ in ev]


def ref_lifetime_events(r: "RefStorage") -> list[tuple[int, str, str]]:
    life = r.lifetimes()
    ev = []
    for sid in r.symbols:
        enter, act, exit_ = life[sid]
        if act is not None:
            ev.append((act, "ACTIVATE", sid))
        if exit_ is not None and enter is not None:
            ev.append((exit_, "DEACTIVATE", sid))
    ev.sort(key=lambda e: (e[0], 0 if e[1] == "DEACTIVATE" else 1))
    return ev


def ref_layout_identical(candidate: dict[str, tuple], canonical: dict[str, tuple]) -> bool:
    return candidate == canonical


if __name__ == "__main__":
    import sys
    r = RefStorage("int x = 10;\n{\n    int x = 20;\n    print(x);\n}\nprint(x);")
    lay = r.canonical_layout()
    assert lay["S_1"][:3] == ("slot", "F0", 0) and lay["S_4"][:3] == ("slot", "F0", 1)
    assert r.layout_codes(lay) == set() and r.reconciles(lay)
    assert r.lifetimes()["S_4"] == (2, 3, 6) and r.lifetimes()["S_1"] == (0, 1, 8)
    bad = dict(lay)
    bad["S_4"] = ("slot", "F0", 0, "STACK", "int", "SC1")
    assert r.layout_codes(bad) == {"SHADOWING_STORAGE_ERROR"} and not r.reconciles(bad)
    assert r.access_codes(lay, r.lifetimes()) == set()
    print("arc10 reference model self-test OK")
    sys.exit(0)
