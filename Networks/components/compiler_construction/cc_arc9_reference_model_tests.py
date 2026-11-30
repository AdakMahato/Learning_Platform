"""Arc 9 INDEPENDENT REFERENCE MODEL (test support).

It imports NOTHING from the production Arc 9 modules. The only thing it shares with the rest of the code base is Arc 8's
independent semantic reference (`cc_arc8_reference_model_tests.RefModel`: its own tokenizer, parser, node numbering and
environment-passing evaluator, itself differential-tested against the engine), from which it takes STRUCTURE and SEMANTIC FACTS
(types, bindings). Everything Arc 9 is about is re-derived here, separately and in a different style (plain text lines, plain
tuples):

    RefLowerer          source -> ForgeIR as text lines, with its own temporary / label allocation
    ref_blocks/ref_edges/ref_reachable   own leader, block, edge and reachability computation over those text lines
    RefInterpreter      own executor over the text lines (own operator semantics)
    ref_source_eval     own source-level evaluation from the reference tree

Self-test:  python -m components.compiler_construction.cc_arc9_reference_model_tests
"""

from __future__ import annotations

from components.compiler_construction.cc_arc8_reference_model_tests import RefModel as Sem


def sym_name(decl_node: str) -> str:
    return "S_" + decl_node[1:]


# ------------------------------------------------------------------------------------------------ lowering
class RefLowerer:
    def __init__(self, source: str):
        self.m = Sem(source)
        self.valid = self.m.semantic_status() == "ANALYSIS_COMPLETED_CLEAN"
        self.lines: list[str] = []
        self.origin: list[str] = []          # node id that produced each line
        self._t = 0
        self._if = 0

    def run(self) -> list[str]:
        if not self.valid:
            return []
        self._stmts(self.m.kids(self.m.root)["body"])
        return self.lines

    def _emit(self, line: str, node: str) -> None:
        self.lines.append(line)
        self.origin.append(node)

    def _fresh(self) -> str:
        n = f"t{self._t}"
        self._t += 1
        return n

    def _stmts(self, lst: str) -> None:
        for _, c in sorted(self.m.nodes[lst].children, key=lambda rc: int(rc[0][1:])):
            self._stmt(c)

    def _stmt(self, nid: str) -> None:
        n = self.m.nodes[nid]
        k = self.m.kids(nid)
        if n.kind == "Declaration":
            t = self._expr(k["initializer"])
            self._emit(f"WRITE {sym_name(nid)}, {t}", nid)
        elif n.kind == "Assignment":
            t = self._expr(k["rhs"])
            self._emit(f"WRITE {sym_name(self.m.binds[k['lhs']])}, {t}", nid)
        elif n.kind == "Print":
            t = self._expr(k["value"])
            self._emit(f"PRINT {t}", nid)
        elif n.kind == "Block":
            self._stmts(k["body"])
        elif n.kind == "If":
            c = self._expr(k["condition"])
            i = self._if
            self._if += 1
            then_l, else_l, end_l = f"L_then{i}", f"L_else{i}", f"L_end{i}"
            has_else = "else" in k
            self._emit(f"CJUMP {c}, {then_l}, {else_l if has_else else end_l}", nid)
            self._emit(f"LABEL {then_l}", nid)
            self._stmts(self.m.kids(k["then"])["body"])
            if has_else:
                self._emit(f"JUMP {end_l}", nid)
                self._emit(f"LABEL {else_l}", nid)
                self._stmts(self.m.kids(k["else"])["body"])
            self._emit(f"LABEL {end_l}", nid)

    def _expr(self, nid: str) -> str:
        n = self.m.nodes[nid]
        k = self.m.kids(nid)
        if n.kind in ("IntegerLiteral", "BooleanLiteral"):
            v = n.intr["value"]
            t = self._fresh()
            self._emit(f"CONST {t}, {'true' if v is True else 'false' if v is False else v}", nid)
            return t
        if n.kind == "Identifier":
            t = self._fresh()
            self._emit(f"READ {t}, {sym_name(self.m.binds[nid])}", nid)
            return t
        if n.kind == "Unary":
            o = self._expr(k["operand"])
            t = self._fresh()
            self._emit(f"UN {t}, {n.intr['operator']}, {o}", nid)
            return t
        left = self._expr(k["left"])
        right = self._expr(k["right"])
        t = self._fresh()
        self._emit(f"BIN {t}, {left}, {n.intr['operator']}, {right}", nid)
        return t


# ------------------------------------------------------------------------------------------------ blocks / CFG (over text lines)
def _op(line: str) -> str:
    return line.split(" ", 1)[0]


def ref_leaders(lines: list[str]) -> list[int]:
    out = set()
    if lines:
        out.add(0)
    for i, ln in enumerate(lines):
        if _op(ln) == "LABEL":
            out.add(i)
        if _op(ln) in ("JUMP", "CJUMP") and i + 1 < len(lines):
            out.add(i + 1)
    return sorted(out)


def ref_blocks(lines: list[str], leaders: list[int] | None = None) -> list[tuple[int, int]]:
    ld = ref_leaders(lines) if leaders is None else sorted(set(leaders) | {0}) if lines else []
    return [(s, ld[n + 1] if n + 1 < len(ld) else len(lines)) for n, s in enumerate(ld)]


def ref_edges(lines: list[str], blocks: list[tuple[int, int]]) -> set[tuple[str, str, str]]:
    bid = {}
    for n, (s, e) in enumerate(blocks):
        for i in range(s, e):
            bid[i] = f"B{n}"
    label_at = {}
    for i, ln in enumerate(lines):
        if _op(ln) == "LABEL":
            label_at.setdefault(ln.split(" ", 1)[1].strip(), i)
    out = set()
    for n, (s, e) in enumerate(blocks):
        last = lines[e - 1]
        src = f"B{n}"
        op = _op(last)
        if op == "JUMP":
            tgt = last.split(" ", 1)[1].strip()
            if tgt in label_at:
                out.add((src, bid[label_at[tgt]], "jump"))
        elif op == "CJUMP":
            c, tl, fl = [x.strip() for x in last.split(" ", 1)[1].split(",")]
            if tl in label_at:
                out.add((src, bid[label_at[tl]], "true"))
            if fl in label_at:
                out.add((src, bid[label_at[fl]], "false"))
        elif n + 1 < len(blocks):
            out.add((src, f"B{n + 1}", "fall"))
    return out


def ref_reachable(blocks, edges) -> set[str]:
    if not blocks:
        return set()
    seen, stack = set(), ["B0"]
    while stack:
        x = stack.pop()
        if x in seen:
            continue
        seen.add(x)
        stack += [d for s, d, _ in edges if s == x]
    return seen


# ------------------------------------------------------------------------------------------------ interpreter (over text lines)
def _div(a: int, b: int) -> int:
    if b == 0:
        raise ZeroDivisionError
    q = abs(a) // abs(b)
    return q if (a >= 0) == (b >= 0) else -q


def _lit(s: str):
    return True if s == "true" else False if s == "false" else int(s)


class RefInterpreter:
    def __init__(self, lines: list[str], max_steps: int = 1000):
        self.lines, self.max_steps = lines, max_steps

    def run(self) -> dict:
        lines = self.lines
        label_at = {}
        for i, ln in enumerate(lines):
            if _op(ln) == "LABEL":
                label_at.setdefault(ln.split(" ", 1)[1].strip(), i)
        T: dict = {}
        S: dict = {}
        out: list = []
        pc, steps, status = 0, 0, "HALTED"
        trace: list[tuple[int, str]] = []
        while pc < len(lines):
            if steps >= self.max_steps:
                status = "LIMIT_REACHED"
                break
            ln = lines[pc]
            op = _op(ln)
            args = [x.strip() for x in ln.split(" ", 1)[1].split(",")] if " " in ln else []
            nxt = pc + 1
            try:
                if op == "CONST":
                    T[args[0]] = _lit(args[1])
                elif op == "READ":
                    T[args[0]] = S[args[1]]
                elif op == "WRITE":
                    S[args[0]] = T[args[1]]
                elif op == "BIN":
                    a, o, b = T[args[1]], args[2], T[args[3]]
                    if o == "+": r = a + b
                    elif o == "-": r = a - b
                    elif o == "*": r = a * b
                    elif o == "/": r = _div(a, b)
                    elif o == "<": r = a < b
                    elif o == "<=": r = a <= b
                    elif o == ">": r = a > b
                    elif o == ">=": r = a >= b
                    elif o == "==": r = a == b
                    elif o == "!=": r = a != b
                    elif o == "&&": r = a and b
                    elif o == "||": r = a or b
                    else: raise KeyError(o)
                    T[args[0]] = r
                elif op == "UN":
                    T[args[0]] = not T[args[2]]
                elif op == "PRINT":
                    out.append(T[args[0]])
                elif op == "JUMP":
                    nxt = label_at[args[0]]
                elif op == "CJUMP":
                    nxt = label_at[args[1] if T[args[0]] else args[2]]
            except ZeroDivisionError:
                status = "ERROR"
                break
            except KeyError:
                status = "ERROR"
                break
            trace.append((pc, ln))
            steps += 1
            pc = nxt
        return {"status": status, "output": out, "symbols": dict(sorted(S.items(), key=lambda kv: int(kv[0][2:]))), "steps": steps, "trace": trace, "temps": dict(T), "fault_pc": pc if status == "ERROR" else None}


# ------------------------------------------------------------------------------------------------ source-level evaluation
def ref_source_eval(source: str) -> dict:
    m = Sem(source)
    if m.semantic_status() != "ANALYSIS_COMPLETED_CLEAN":
        return {"status": "NOT_EVALUATED", "output": [], "symbols": {}}
    S: dict = {}
    out: list = []

    def ev(nid):
        n = m.nodes[nid]
        k = m.kids(nid)
        if n.kind in ("IntegerLiteral", "BooleanLiteral"):
            return n.intr["value"]
        if n.kind == "Identifier":
            return S[sym_name(m.binds[nid])]
        if n.kind == "Unary":
            return not ev(k["operand"])
        a, b, o = ev(k["left"]), ev(k["right"]), n.intr["operator"]
        return {"+": lambda: a + b, "-": lambda: a - b, "*": lambda: a * b, "/": lambda: _div(a, b), "<": lambda: a < b, "<=": lambda: a <= b,
                ">": lambda: a > b, ">=": lambda: a >= b, "==": lambda: a == b, "!=": lambda: a != b, "&&": lambda: a and b, "||": lambda: a or b}[o]()

    def run(nid):
        n = m.nodes[nid]
        k = m.kids(nid)
        if n.kind in ("Program", "Block"):
            run(k["body"])
        elif n.kind == "StmtList":
            for _, c in sorted(n.children, key=lambda rc: int(rc[0][1:])):
                run(c)
        elif n.kind == "Declaration":
            S[sym_name(nid)] = ev(k["initializer"])
        elif n.kind == "Assignment":
            S[sym_name(m.binds[k["lhs"]])] = ev(k["rhs"])
        elif n.kind == "Print":
            out.append(ev(k["value"]))
        elif n.kind == "If":
            if ev(k["condition"]):
                run(k["then"])
            elif "else" in k:
                run(k["else"])

    try:
        run(m.root)
        status = "OK"
    except ZeroDivisionError:
        status = "ERROR"
    return {"status": status, "output": out, "symbols": dict(sorted(S.items(), key=lambda kv: int(kv[0][2:]))), "m": m}


# ------------------------------------------------------------------------------------------------ independent representation equivalence
# A DIFFERENT method from production (which value-numbers every instruction): here the reference sequence's HAZARD PAIRS are listed explicitly and a
# candidate is accepted iff a bijection exists that (1) matches instructions under consistent renaming of defined temporaries and of labels and
# (2) keeps every hazard pair in order. Backtracking search; plain text lines; nothing imported from production Arc 9.
def _parts(line: str) -> tuple[str, list[str]]:
    k, _, rest = line.partition(" ")
    return k, [a.strip() for a in rest.split(",")] if rest else []


def _is_t(x: str) -> bool:
    return len(x) > 1 and x[0] == "t" and x[1:].isdigit()


def _defs(line: str) -> list[str]:
    k, a = _parts(line)
    return [a[0]] if k in ("CONST", "READ", "BIN", "UN") else []


def _uses(line: str) -> list[str]:
    k, a = _parts(line)
    if k == "WRITE":
        return [a[1]]
    if k == "BIN":
        return [a[1], a[3]]
    if k == "UN":
        return [a[2]]
    if k in ("PRINT", "CJUMP"):
        return [a[0]]
    return []


def _sym(line: str) -> tuple[str, str] | None:
    k, a = _parts(line)
    if k == "READ":
        return ("r", a[1])
    if k == "WRITE":
        return ("w", a[0])
    return None


def _observable(line: str) -> bool:
    k, a = _parts(line)
    return k == "PRINT" or (k == "BIN" and a[2] == "/")


def _hazard(first: str, second: str) -> bool:
    """True if `second` (later in the reference) must stay after `first`."""
    k1, k2 = _parts(first)[0], _parts(second)[0]
    if k1 in ("LABEL", "JUMP", "CJUMP") or k2 in ("LABEL", "JUMP", "CJUMP"):
        return True
    if set(_defs(first)) & set(_uses(second)):
        return True
    s1, s2 = _sym(first), _sym(second)
    if s1 and s2 and s1[1] == s2[1] and "w" in (s1[0], s2[0]):
        return True
    if _observable(first) and _observable(second):
        return True
    if (k1 == "WRITE" and _parts(second)[0] == "BIN" and _parts(second)[1][2] == "/") or (k2 == "WRITE" and k1 == "BIN" and _parts(first)[1][2] == "/"):
        return True
    return False


def ref_valid_equivalent(cand: list[str], ref: list[str], externals: frozenset[str] = frozenset()) -> bool:
    if len(cand) != len(ref):
        return False
    n = len(ref)
    must_follow = [[i for i in range(j) if _hazard(ref[i], ref[j])] for j in range(n)]
    labels_ref = [_parts(x)[1][0] for x in ref if _parts(x)[0] == "LABEL"]
    labels_cand = [_parts(x)[1][0] for x in cand if _parts(x)[0] == "LABEL"]
    if len(set(labels_cand)) != len(labels_cand) or len(labels_ref) != len(labels_cand):
        return False
    tmap: dict[str, str] = {}     # reference temp -> candidate temp
    used_c: set[str] = set()
    lmap: dict[str, str] = {}
    placed = [False] * n

    def match(i: int, line_c: str):
        """Try to match reference instruction i with candidate line; returns an undo list or None."""
        kr, ar = _parts(ref[i])
        kc, ac = _parts(line_c)
        if kr != kc or len(ar) != len(ac):
            return None
        undo = []
        ok = True
        d_ref = _defs(ref[i])
        for pos, (x, y) in enumerate(zip(ar, ac)):
            is_def = bool(d_ref) and pos == 0
            if _is_t(x) or _is_t(y):
                if not (_is_t(x) and _is_t(y)):
                    ok = False
                    break
                if is_def:
                    if x in tmap or y in used_c:
                        ok = False
                        break
                    tmap[x] = y
                    used_c.add(y)
                    undo.append(("t", x, y))
                elif x in tmap:
                    if tmap[x] != y:
                        ok = False
                        break
                elif x in externals and x == y:
                    pass
                else:
                    ok = False
                    break
            elif x.startswith("L_") or y.startswith("L_"):
                if not (x.startswith("L_") and y.startswith("L_")):
                    ok = False
                    break
                if x in lmap:
                    if lmap[x] != y:
                        ok = False
                        break
                elif y in lmap.values():
                    ok = False
                    break
                else:
                    lmap[x] = y
                    undo.append(("l", x, y))
            elif x != y:
                ok = False
                break
        if not ok:
            rollback(undo)
            return None
        return undo

    def rollback(undo):
        for kind, x, y in undo:
            if kind == "t":
                del tmap[x]
                used_c.discard(y)
            else:
                del lmap[x]

    def dfs(p: int) -> bool:
        if p == n:
            return True
        for i in range(n):
            if placed[i] or not all(placed[j] for j in must_follow[i]):
                continue
            undo = match(i, cand[p])
            if undo is None:
                continue
            placed[i] = True
            if dfs(p + 1):
                return True
            placed[i] = False
            rollback(undo)
        return False

    return dfs(0)


if __name__ == "__main__":
    import sys
    lw = RefLowerer("print(2 + 3 * 4);")
    assert lw.run() == ["CONST t0, 2", "CONST t1, 3", "CONST t2, 4", "BIN t3, t1, *, t2", "BIN t4, t0, +, t3", "PRINT t4"], lw.lines
    r = RefInterpreter(lw.lines).run()
    assert r["output"] == [14] and r["status"] == "HALTED"
    d = RefLowerer("int x = 5;\nif (x < 10) {\n    print(x);\n} else {\n    print(0);\n}").run()
    bl = ref_blocks(d)
    assert len(bl) == 4 and ("B0", "B1", "true") in ref_edges(d, bl) and ref_reachable(bl, ref_edges(d, bl)) == {"B0", "B1", "B2", "B3"}
    assert ref_source_eval("print(7 / 2);")["output"] == [3]
    print("arc9 reference model self-test OK")
    sys.exit(0)
