"""Arc 11 INDEPENDENT REFERENCE MACHINE (test support).

It imports NOTHING from production Arc 11 (no model, machine, program, paths, compare or profile module) and nothing from production Arc 9 / Arc 10 either. It
builds only on the INDEPENDENT references of the earlier arcs - Arc 9's reference lowerer / source evaluator (plain text IR lines) and Arc 10's reference storage
model (canonical layout, scope tree) - and re-implements execution itself, in a deliberately DIFFERENT style from production: plain dicts, tuples and
text lines; mutable state copied explicitly; operators written out here; faults as short code strings; labels resolved by a dictionary of line numbers.

Documented contract it implements (from the Arc 11 semantics, not from the production code):
  * state: pc, status RUNNING|HALTED|FAULTED|STEP_LIMIT_REACHED, storage (location -> value), temps, output, step count (completed transitions), fault
  * halt: a transition whose next pc equals the program length ends HALTED; an empty program starts HALTED
  * step budget: checked before every attempted instruction; a still-running machine at the budget is STEP_LIMIT_REACHED (no event)
  * pc outside 0..len -> EXECUTION_PC_ERROR (an event with no instruction)
  * validation BEFORE mutation; operand order: temporaries in operand order, then storage (bound -> active -> initialized for READ), then the computation
  * a fault appends the faulting attempt as the last event and changes nothing but status / fault
  * duplicate labels -> the machine starts FAULTED (EXECUTION_LABEL_ERROR, no events)

An instruction is a tuple (kind, *operands) where every operand is (category, text); the category comes from the SHAPE of the token (t<n> temporary, S_<n> symbol,
integer / true / false literal, anything else a label) so malformed instructions can be written down in plain text.

Self-test:  python -m components.compiler_construction.cc_arc11_reference_model_tests
"""

from __future__ import annotations

import re

from components.compiler_construction.cc_arc9_reference_model_tests import RefLowerer, ref_source_eval
from components.compiler_construction.cc_arc10_reference_model_tests import RefStorage


# ------------------------------------------------------------------------------------------------ plain-text instruction parsing
def category(tok: str) -> str:
    if re.fullmatch(r"t\d+", tok):
        return "T"
    if re.fullmatch(r"S_\d+", tok):
        return "S"
    if tok in ("true", "false") or re.fullmatch(r"-?\d+", tok):
        return "V"
    return "L"


def parse(line: str) -> tuple:
    op, _, rest = line.strip().partition(" ")
    toks = [x.strip() for x in rest.split(",")] if rest.strip() else []
    if op == "BIN":
        return (op, ("T", toks[0]), (category(toks[1]), toks[1]), toks[2], (category(toks[3]), toks[3]))
    if op == "UN":
        return (op, ("T", toks[0]), toks[1], (category(toks[2]), toks[2]))
    if op in ("LABEL", "JUMP"):
        return (op, ("L", toks[0]))
    if op == "CJUMP":
        return (op, (category(toks[0]), toks[0]), ("L", toks[1]), ("L", toks[2]))
    if op in ("CONST", "READ"):
        return (op, ("T", toks[0]), (category(toks[1]), toks[1]))
    if op == "WRITE":
        return (op, (category(toks[0]), toks[0]), (category(toks[1]), toks[1]))
    if op == "PRINT":
        return (op, (category(toks[0]), toks[0]))
    return (op,)


def lit(tok: str):
    return True if tok == "true" else False if tok == "false" else int(tok)


def is_int(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


class Fault(Exception):
    def __init__(self, code: str, msg: str = ""):
        super().__init__(msg)
        self.code, self.msg = code, msg


def binop(op: str, a, b):
    if op in ("+", "-", "*", "/", "<", "<=", ">", ">="):
        if not (is_int(a) and is_int(b)):
            raise Fault("RUNTIME_TYPE_ERROR", "int operands needed")
        if op == "/":
            if b == 0:
                raise Fault("DIVIDE_BY_ZERO", "zero divisor")
            q = abs(a) // abs(b)
            return q if (a >= 0) == (b >= 0) else -q
        return {"+": a + b, "-": a - b, "*": a * b, "<": a < b, "<=": a <= b, ">": a > b, ">=": a >= b}[op]
    if op in ("==", "!="):
        if type(a) is not type(b):
            raise Fault("RUNTIME_TYPE_ERROR", "same-type operands needed")
        return a == b if op == "==" else a != b
    if op in ("&&", "||"):
        if not (isinstance(a, bool) and isinstance(b, bool)):
            raise Fault("RUNTIME_TYPE_ERROR", "bool operands needed")
        return (a and b) if op == "&&" else (a or b)
    raise Fault("RUNTIME_TYPE_ERROR", "unknown operator")


def unop(op: str, a):
    if op == "!" and isinstance(a, bool):
        return not a
    raise Fault("RUNTIME_TYPE_ERROR", "bool operand needed for !")


def loc_sort(loc: str):
    m = re.fullmatch(r"(F\d+)\.(slot|temp)(\d+)", loc)
    return (m.group(1), 0 if m.group(2) == "slot" else 1, int(m.group(3))) if m else (loc, 2, 0)


# ------------------------------------------------------------------------------------------------ the reference machine
class RefMachine:
    def __init__(self, lines, cells: dict, scope_parent: dict | None = None, sym_scope: dict | None = None, instr_scope: list | None = None, max_steps: int = 1000):
        self.lines = list(lines)
        self.code = [parse(x) for x in self.lines]
        self.cells = dict(cells)
        self.scope_parent = dict(scope_parent or {})
        self.sym_scope = dict(sym_scope or {})
        self.instr_scope = list(instr_scope) if instr_scope else []
        self.max_steps = max_steps
        self.label_at: dict = {}
        self.dups: list = []
        for i, ins in enumerate(self.code):
            if ins[0] == "LABEL":
                name = ins[1][1]
                if name in self.label_at:
                    if name not in self.dups:
                        self.dups.append(name)
                else:
                    self.label_at[name] = i

    # ---- scope helpers
    def _chain(self, sc):
        out = []
        while sc is not None and sc in self.scope_parent:
            out.append(sc)
            sc = self.scope_parent[sc]
        return out

    def active(self, pc: int, sid: str) -> bool:
        if not self.instr_scope or not (0 <= pc < len(self.instr_scope)):
            return True
        sc = self.sym_scope.get(sid)
        return sc is None or sc in self._chain(self.instr_scope[pc])

    # ---- state
    def initial(self) -> dict:
        n = len(self.code)
        if self.dups:
            return {"pc": 0, "status": "FAULTED", "store": {}, "temps": {}, "out": [], "n": 0,
                    "fault": ("EXECUTION_LABEL_ERROR", 0, 0, None)}
        return {"pc": 0, "status": "HALTED" if n == 0 else "RUNNING", "store": {}, "temps": {}, "out": [], "n": 0, "fault": None}

    @staticmethod
    def copy(st: dict) -> dict:
        return {"pc": st["pc"], "status": st["status"], "store": dict(st["store"]), "temps": dict(st["temps"]), "out": list(st["out"]), "n": st["n"], "fault": st["fault"]}

    # ---- one transition; mutates `st`; returns the event or None
    def step(self, st: dict):
        if st["status"] != "RUNNING":
            return None
        n, pc = len(self.code), st["pc"]
        if pc == n:
            st["status"] = "HALTED"
            return None
        if st["n"] >= self.max_steps:
            st["status"] = "STEP_LIMIT_REACHED"
            return None
        idx = st["n"]
        if pc < 0 or pc > n:
            st["status"], st["fault"] = "FAULTED", ("EXECUTION_PC_ERROR", idx, pc, None)
            return {"step": idx, "pc": pc, "text": None, "reads": [], "writes": [], "out": [], "branch": None, "pc_after": pc, "status": "FAULTED", "fault": "EXECUTION_PC_ERROR"}
        ins = self.code[pc]
        text = self.lines[pc]
        reads: list = []
        writes: list = []
        out: list = []
        branch = None
        nxt = pc + 1

        def temp(o):
            if o[0] != "T":
                raise Fault("RUNTIME_TYPE_ERROR", "temporary operand expected")
            if o[1] not in st["temps"]:
                raise Fault("UNINITIALIZED_TEMP", o[1])
            reads.append((o[1], st["temps"][o[1]]))
            return st["temps"][o[1]]

        def dest(o):
            if o[0] != "T":
                raise Fault("RUNTIME_TYPE_ERROR", "temporary destination expected")
            return o[1]

        def where(o):
            if o[0] != "S":
                raise Fault("RUNTIME_TYPE_ERROR", "symbol operand expected")
            if o[1] not in self.cells:
                raise Fault("STORAGE_BINDING_ERROR", o[1])
            if not self.active(pc, o[1]):
                raise Fault("INACTIVE_STORAGE_ACCESS", o[1])
            return o[1], self.cells[o[1]]

        def target(o):
            if o[0] != "L":
                raise Fault("RUNTIME_TYPE_ERROR", "label operand expected")
            if o[1] not in self.label_at:
                raise Fault("EXECUTION_LABEL_ERROR", o[1])
            return self.label_at[o[1]]

        try:
            op = ins[0]
            if op == "CONST":
                if ins[2][0] != "V":
                    raise Fault("RUNTIME_TYPE_ERROR", "literal expected")
                d = dest(ins[1])
                writes.append(("temp", d, st["temps"].get(d), lit(ins[2][1])))
            elif op == "READ":
                d = dest(ins[1])
                sid, cell = where(ins[2])
                if cell not in st["store"]:
                    raise Fault("UNINITIALIZED_STORAGE", cell)
                reads.append((sid + "@" + cell, st["store"][cell]))
                writes.append(("temp", d, st["temps"].get(d), st["store"][cell]))
            elif op == "WRITE":
                v = temp(ins[2])
                sid, cell = where(ins[1])
                writes.append(("storage", cell, st["store"].get(cell), v))
            elif op == "BIN":
                a = temp(ins[2])
                b = temp(ins[4])
                d = dest(ins[1])
                writes.append(("temp", d, st["temps"].get(d), binop(ins[3], a, b)))
            elif op == "UN":
                a = temp(ins[3])
                d = dest(ins[1])
                writes.append(("temp", d, st["temps"].get(d), unop(ins[2], a)))
            elif op == "PRINT":
                out.append(temp(ins[1]))
            elif op == "LABEL":
                pass
            elif op == "JUMP":
                nxt = target(ins[1])
            elif op == "CJUMP":
                c = temp(ins[1])
                if not isinstance(c, bool):
                    raise Fault("RUNTIME_TYPE_ERROR", "bool condition expected")
                chosen = ins[2] if c else ins[3]
                nxt = target(chosen)
                branch = (ins[1][1], c, ins[2][1], ins[3][1], chosen[1])
            else:
                raise Fault("RUNTIME_TYPE_ERROR", "unknown instruction")
        except Fault as f:
            st["status"], st["fault"] = "FAULTED", (f.code, idx, pc, text)
            return {"step": idx, "pc": pc, "text": text, "reads": reads, "writes": [], "out": [], "branch": None, "pc_after": pc, "status": "FAULTED", "fault": f.code}
        for space, tgt, _, after in writes:
            (st["store"] if space == "storage" else st["temps"])[tgt] = after
        st["out"].extend(out)
        st["pc"] = nxt
        st["n"] = idx + 1
        st["status"] = "HALTED" if nxt == n else "RUNNING"
        return {"step": idx, "pc": pc, "text": text, "reads": reads, "writes": writes, "out": out, "branch": branch, "pc_after": nxt, "status": st["status"], "fault": None}

    # ---- run
    def run(self, start: dict | None = None, breakpoints=(), max_new: int | None = None, skip_first: bool = False) -> dict:
        st = self.copy(start) if start is not None else self.initial()
        events: list = []
        states = [self.copy(st)]
        hit = None
        skip = skip_first
        while st["status"] == "RUNNING":
            pc = st["pc"]
            if pc in breakpoints and 0 <= pc < len(self.code) and not skip:
                hit = pc
                break
            skip = False
            if max_new is not None and len(events) >= max_new:
                break
            ev = self.step(st)
            if ev is not None:
                events.append(ev)
                states.append(self.copy(st))
            else:
                states[-1] = self.copy(st)
        return {"state": st, "events": events, "states": states, "hit": hit}


# ------------------------------------------------------------------------------------------------ building references from a source
def ref_machine_for_source(source: str, max_steps: int = 1000) -> RefMachine:
    r = RefStorage(source)
    lay = r.canonical_layout()
    cells = {sid: f"{lay[sid][1]}.{lay[sid][0]}{lay[sid][2]}" for sid in r.symbols}
    scopes = dict(r.scopes)
    sym_scope = {sid: v[2] for sid, v in r.symbols.items()}
    instr_scope = [r.instr_scope(k) for k in range(len(r.lines))]
    return RefMachine(r.lines, cells, scopes, sym_scope, instr_scope, max_steps)


def ref_edit(m: RefMachine, op: str, index: int, line: str | None = None, max_steps: int | None = None) -> RefMachine:
    """The reference's own edit rule: REPLACE keeps the scope list; DELETE removes the entry; INSERT repeats the previous entry (the first when inserted at the front)."""
    lines, sc = list(m.lines), list(m.instr_scope)
    if op == "REPLACE":
        lines[index] = line
    elif op == "INSERT":
        lines.insert(index, line)
        if sc:
            sc.insert(index, sc[index - 1] if index > 0 else sc[0])
    elif op == "DELETE":
        del lines[index]
        if sc:
            del sc[index]
    return RefMachine(lines, m.cells, m.scope_parent, m.sym_scope, sc, m.max_steps if max_steps is None else max_steps)


def ref_cfg_edges_executed(m: RefMachine, events: list) -> list[tuple[int, int, str]]:
    """Executed control transfers as (pc_before, pc_after, kind) for every event that moved to a non-adjacent pc or took a branch / jump."""
    out = []
    for e in events:
        if e["fault"] is not None or e["text"] is None:
            continue
        op = m.code[e["pc"]][0]
        if op == "JUMP":
            out.append((e["pc"], e["pc_after"], "jump"))
        elif op == "CJUMP":
            out.append((e["pc"], e["pc_after"], "true" if e["branch"][1] else "false"))
    return out


def ref_source_output(source: str) -> list[str]:
    r = ref_source_eval(source)
    return [("true" if v is True else "false" if v is False else str(v)) for v in r.get("output", [])]


# ---- self-test: the reference itself behaves as documented (hand-stated expectations)
if __name__ == "__main__":
    cells = {"S_1": "F0.slot0"}
    m = RefMachine(["CONST t0, 4", "WRITE S_1, t0", "READ t1, S_1", "PRINT t1"], cells)
    r = m.run()
    assert r["state"]["status"] == "HALTED" and r["state"]["out"] == [4] and r["state"]["n"] == 4 and r["state"]["store"] == {"F0.slot0": 4}, r["state"]
    m = RefMachine(["CONST t0, 1", "CONST t1, 0", "BIN t2, t0, /, t1", "PRINT t2"], {})
    r = m.run()
    assert r["state"]["status"] == "FAULTED" and r["state"]["fault"][0] == "DIVIDE_BY_ZERO" and len(r["events"]) == 3 and r["state"]["n"] == 2
    m = RefMachine(["CONST t0, true", "LABEL L", "CJUMP t0, L, L"], {}, max_steps=10)
    r = m.run()
    assert r["state"]["status"] == "STEP_LIMIT_REACHED" and r["state"]["n"] == 10 and len(r["events"]) == 10
    m = RefMachine(["JUMP L_x"], {})
    assert m.run()["state"]["fault"][0] == "EXECUTION_LABEL_ERROR"
    m = RefMachine([], {})
    assert m.initial()["status"] == "HALTED"
    m = RefMachine(["CONST t0, 1", "PRINT t0"], {}, max_steps=1)
    assert m.run()["state"]["status"] == "STEP_LIMIT_REACHED"
    m = RefMachine(["CONST t0, 1", "PRINT t0"], {}, max_steps=2)
    assert m.run()["state"]["status"] == "HALTED"
    m = RefMachine(["CONST t0, 1", "LABEL L", "PRINT t0"], {})
    r = m.run(breakpoints={2})
    assert r["hit"] == 2 and r["state"]["pc"] == 2 and r["state"]["status"] == "RUNNING" and r["state"]["out"] == []
    r2 = m.run(start=r["state"], breakpoints={2}, skip_first=True)
    assert r2["hit"] is None and r2["state"]["status"] == "HALTED" and r2["state"]["out"] == [1]
    print("reference machine self-test passed")
