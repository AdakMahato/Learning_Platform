"""INDEPENDENT reference model for Arc 14. It imports NOTHING from the production Arc 14 modules (isa, machine, codegen, regalloc, equivalence, pipeline, cases, audit) and shares no code with them: it re-implements,
from the written contracts alone and working on TEXT,

  * a ForgeIR interpreter (the source of truth for what a program means),
  * a ForgeASM interpreter (what the target does with a listing),
  * a simple, always-correct memory-only lowering of ForgeIR text to ForgeASM text,
  * a backward liveness analysis over ForgeIR text and the register pressure derived from it,
  * a seeded generator of valid ForgeLang programs.

The comparison against the production backend lives in the oracle tests, which import both sides. Values are mathematical integers; DIV truncates toward zero; false = 0 and true = 1; a printed boolean prints true / false.
"""

from __future__ import annotations

import random
import re

MAX_STEPS = 20000


def trunc_div(a: int, b: int) -> int:
    q = abs(a) // abs(b)
    return q if (a >= 0) == (b >= 0) else -q


def show(value: int, ty: str) -> str:
    return ("true" if value else "false") if ty == "bool" else str(value)


# ---------------------------------------------------------------------------------------------------- ForgeIR text
def parse_ir(lines):
    out = []
    for ln in lines:
        head, _, rest = ln.strip().partition(" ")
        args = [a.strip() for a in rest.split(",")] if rest else []
        out.append((head, args))
    return out


def _lit(s: str):
    if s == "true":
        return 1, "bool"
    if s == "false":
        return 0, "bool"
    return int(s), "int"


CMP = {"<": lambda a, b: a < b, "<=": lambda a, b: a <= b, ">": lambda a, b: a > b, ">=": lambda a, b: a >= b, "==": lambda a, b: a == b, "!=": lambda a, b: a != b}


def _binop(op: str, a: int, b: int):
    """(value, type, fault)"""
    if op == "+":
        return a + b, "int", None
    if op == "-":
        return a - b, "int", None
    if op == "*":
        return a * b, "int", None
    if op == "/":
        return (0, "int", "DIVIDE_BY_ZERO") if b == 0 else (trunc_div(a, b), "int", None)
    if op in CMP:
        return int(CMP[op](a, b)), "bool", None
    if op == "&&":
        return int(bool(a) and bool(b)), "bool", None
    if op == "||":
        return int(bool(a) or bool(b)), "bool", None
    raise ValueError(op)


def run_ir(lines, symbols, max_steps: int = MAX_STEPS):
    """(status, output strings, {symbol: shown value or None}, fault). Every symbol is declared by `symbols`; its value is None until written."""
    prog = parse_ir(lines)
    labels = {a[0]: k for k, (h, a) in enumerate(prog) if h == "LABEL"}
    temps: dict[str, tuple[int, str]] = {}
    mem: dict[str, tuple[int, str] | None] = {s: None for s in symbols}
    out: list[str] = []
    pc = steps = 0
    status, fault = "HALTED", None
    while pc < len(prog):
        if steps >= max_steps:
            status = "STEP_LIMIT_REACHED"
            break
        steps += 1
        h, a = prog[pc]
        nxt = pc + 1
        if h == "CONST":
            temps[a[0]] = _lit(a[1])
        elif h == "READ":
            v = mem[a[1]]
            if v is None:
                status, fault = "FAULTED", "UNINITIALIZED_STORAGE"
                break
            temps[a[0]] = v
        elif h == "WRITE":
            mem[a[0]] = temps[a[1]]
        elif h == "BIN":
            (x, _), (y, _) = temps[a[1]], temps[a[3]]
            v, ty, f = _binop(a[2], x, y)
            if f:
                status, fault = "FAULTED", f
                break
            temps[a[0]] = (v, ty)
        elif h == "UN":
            x, _ = temps[a[2]]
            temps[a[0]] = (int(not x), "bool")
        elif h == "PRINT":
            v, ty = temps[a[0]]
            out.append(show(v, ty))
        elif h == "JUMP":
            nxt = labels[a[0]]
        elif h == "CJUMP":
            nxt = labels[a[1]] if temps[a[0]][0] else labels[a[2]]
        pc = nxt
    return status, tuple(out), {s: (None if v is None else show(*v)) for s, v in mem.items()}, fault


# ---------------------------------------------------------------------------------------------------- ForgeASM text
REG = re.compile(r"^R[0-5]$")
LOC = re.compile(r"^F0\.(slot|temp|spill)\d+$")


def run_asm(lines, max_steps: int = MAX_STEPS, full: bool = False):
    """(status, output strings, {location: value}, fault). `lines` are ForgeASM listing lines: `NAME:`, or an instruction, with an optional `;int` / `;bool` type tag on PRINT."""
    items, labels = [], {}
    for ln in lines:
        s = ln.strip()
        if s.endswith(":"):
            labels[s[:-1]] = len(items)
            continue
        ty = None
        m = re.search(r";\s*(int|bool)\s*$", s)
        if m:
            ty, s = m.group(1), s[: m.start()].strip()
        op, _, rest = s.partition(" ")
        items.append((op, [x.strip() for x in rest.split(",")] if rest else [], ty))
    regs: dict[str, int] = {}
    mem: dict[str, int] = {}
    out: list[str] = []
    pc = steps = 0
    status, fault = "HALTED", None

    def rd(r):
        if r not in regs:
            raise KeyError(r)
        return regs[r]

    try:
        while True:
            if pc < 0 or pc >= len(items):
                status, fault = "FAULTED", "EXECUTION_PC_ERROR"
                break
            if steps >= max_steps:
                status = "STEP_LIMIT_REACHED"
                break
            steps += 1
            op, a, ty = items[pc]
            nxt = pc + 1
            if op == "HALT":
                break
            if op == "LI":
                regs[a[0]] = int(a[1])
            elif op == "MOV":
                regs[a[0]] = rd(a[1])
            elif op == "LOAD":
                if a[1] not in mem:
                    status, fault = "FAULTED", "UNINITIALIZED_STORAGE"
                    break
                regs[a[0]] = mem[a[1]]
            elif op == "STORE":
                mem[a[0]] = rd(a[1])
            elif op in ("ADD", "SUB", "MUL", "DIV", "CMPEQ", "CMPNE", "CMPLT", "CMPLE", "CMPGT", "CMPGE", "AND", "OR"):
                x, y = rd(a[1]), rd(a[2])
                if op == "DIV" and y == 0:
                    status, fault = "FAULTED", "DIVIDE_BY_ZERO"
                    break
                regs[a[0]] = {"ADD": lambda: x + y, "SUB": lambda: x - y, "MUL": lambda: x * y, "DIV": lambda: trunc_div(x, y), "CMPEQ": lambda: int(x == y), "CMPNE": lambda: int(x != y),
                              "CMPLT": lambda: int(x < y), "CMPLE": lambda: int(x <= y), "CMPGT": lambda: int(x > y), "CMPGE": lambda: int(x >= y), "AND": lambda: int(bool(x) and bool(y)),
                              "OR": lambda: int(bool(x) or bool(y))}[op]()
            elif op == "NEG":
                regs[a[0]] = -rd(a[1])
            elif op == "NOT":
                regs[a[0]] = int(not rd(a[1]))
            elif op == "JMP":
                nxt = labels[a[0]]
            elif op == "BRZ":
                nxt = labels[a[1]] if rd(a[0]) == 0 else pc + 1
            elif op == "PRINT":
                out.append(show(rd(a[0]), ty or "int"))
            else:
                status, fault = "FAULTED", "INVALID_PROGRAM"
                break
            pc = nxt
    except KeyError:
        status, fault = "FAULTED", "UNINITIALIZED_REGISTER"
    if full:
        return status, tuple(out), dict(mem), fault, dict(regs)
    return status, tuple(out), dict(mem), fault


# ---------------------------------------------------------------------------------------------------- a simple lowering: every temporary lives in memory
def static_types(lines, symbols):
    ty: dict[str, str] = {}
    for h, a in parse_ir(lines):
        if h == "CONST":
            ty[a[0]] = _lit(a[1])[1]
        elif h == "BIN":
            ty[a[0]] = "bool" if a[2] in CMP or a[2] in ("&&", "||") else "int"
        elif h == "UN":
            ty[a[0]] = "bool"
        elif h == "READ":
            ty[a[0]] = ty.get(a[1], "int")
        elif h == "WRITE":
            ty[a[0]] = ty.get(a[1], "int")
    return ty


def lower_memory(lines, symbol_loc: dict[str, str]):
    """ForgeASM text for ForgeIR text: temp tN -> F0.tempN, symbols at `symbol_loc`. Straightforward and slow; its only job is to be obviously right."""
    ty = static_types(lines, list(symbol_loc))
    tl = lambda t: f"F0.temp{t[1:]}"                                                    # noqa: E731
    out = []
    for h, a in parse_ir(lines):
        if h == "CONST":
            out += [f"LI R0, {_lit(a[1])[0]}", f"STORE {tl(a[0])}, R0"]
        elif h == "READ":
            out += [f"LOAD R0, {symbol_loc[a[1]]}", f"STORE {tl(a[0])}, R0"]
        elif h == "WRITE":
            out += [f"LOAD R0, {tl(a[1])}", f"STORE {symbol_loc[a[0]]}, R0"]
        elif h == "BIN":
            opc = {"+": "ADD", "-": "SUB", "*": "MUL", "/": "DIV", "<": "CMPLT", "<=": "CMPLE", ">": "CMPGT", ">=": "CMPGE", "==": "CMPEQ", "!=": "CMPNE", "&&": "AND", "||": "OR"}[a[2]]
            out += [f"LOAD R0, {tl(a[1])}", f"LOAD R1, {tl(a[3])}", f"{opc} R2, R0, R1", f"STORE {tl(a[0])}, R2"]
        elif h == "UN":
            out += [f"LOAD R0, {tl(a[2])}", "NOT R1, R0", f"STORE {tl(a[0])}, R1"]
        elif h == "PRINT":
            out += [f"LOAD R0, {tl(a[0])}", f"PRINT R0 ;{ty.get(a[0], 'int')}"]
        elif h == "LABEL":
            out.append(f"{a[0]}:")
        elif h == "JUMP":
            out.append(f"JMP {a[0]}")
        elif h == "CJUMP":
            out += [f"LOAD R0, {tl(a[0])}", f"BRZ R0, {a[2]}", f"JMP {a[1]}"]
    out.append("HALT")
    return out


# ---------------------------------------------------------------------------------------------------- liveness over ForgeIR text
def liveness(lines):
    """live_after[i] = the temporaries live just after instruction i (a classic backward fixed point over the instruction-level control-flow graph)."""
    prog = parse_ir(lines)
    labels = {a[0]: k for k, (h, a) in enumerate(prog) if h == "LABEL"}
    n = len(prog)

    def succ(i):
        h, a = prog[i]
        if h == "JUMP":
            return [labels[a[0]]]
        if h == "CJUMP":
            return [labels[a[1]], labels[a[2]]]
        return [i + 1] if i + 1 < n else []

    def uses(i):
        h, a = prog[i]
        return {"WRITE": [a[1]] if h == "WRITE" else [], "BIN": [a[1], a[3]] if h == "BIN" else [], "UN": [a[2]] if h == "UN" else [], "PRINT": [a[0]] if h == "PRINT" else [], "CJUMP": [a[0]] if h == "CJUMP" else []}.get(h, [])

    def defs(i):
        h, a = prog[i]
        return [a[0]] if h in ("CONST", "READ", "BIN", "UN") else []

    live_in = [set() for _ in range(n)]
    live_out = [set() for _ in range(n)]
    changed = True
    while changed:
        changed = False
        for i in reversed(range(n)):
            lo = set().union(*(live_in[s] for s in succ(i))) if succ(i) else set()
            li = set(uses(i)) | (lo - set(defs(i)))
            if lo != live_out[i] or li != live_in[i]:
                live_out[i], live_in[i], changed = lo, li, True
    return tuple(frozenset(x) for x in live_out)


def max_pressure(lines) -> int:
    return max((len(s) for s in liveness(lines)), default=0)


# ---------------------------------------------------------------------------------------------------- a seeded generator of valid ForgeLang programs
class Gen:
    """Programs are generated with a scope stack so every variable is declared and initialized before use, shadowing happens, and types are tracked: only ints are added, only bools are tested. `risky` lets a divisor be a
    variable (so a division by zero can occur at run time)."""

    def __init__(self, seed: int, risky: bool = False, max_stmts: int = 5, deep: bool = False):
        self.r = random.Random(seed)
        self.risky, self.max_stmts, self.deep = risky, max_stmts, deep
        self.n = 0
        self.scopes: list[dict[str, str]] = [{}]
        self.lines: list[str] = []
        self.depth = 0

    def visible(self, ty: str):
        seen, out = set(), []
        for sc in reversed(self.scopes):
            for nm, t in sc.items():
                if nm not in seen:
                    seen.add(nm)
                    if t == ty:
                        out.append(nm)
        return sorted(out)

    def new_name(self):
        self.n += 1
        return self.r.choice(["a", "b", "c", "d", "x", "y", "n"]) + (str(self.n) if self.r.random() < 0.5 else "")

    def int_expr(self, d: int = 0) -> str:
        r = self.r
        vs = self.visible("int")
        if d >= (3 if self.deep else 1) or r.random() < 0.35:
            return str(r.randint(0, 9)) if (not vs or r.random() < 0.4) else r.choice(vs)
        op = r.choice(["+", "-", "*", "/"] if self.risky else ["+", "-", "*", "+", "-"])
        if op == "/":
            right = r.choice(vs) if (self.risky and vs and r.random() < 0.5) else str(r.randint(1, 5))
            return f"({self.int_expr(d + 1)} / {right})"
        return f"({self.int_expr(d + 1)} {op} {self.int_expr(d + 1)})"

    def bool_expr(self, d: int = 0) -> str:
        r = self.r
        vs = self.visible("bool")
        k = r.random()
        if k < 0.6 or d >= 1:
            return f"({self.int_expr(1)} {r.choice(['<', '<=', '>', '>=', '==', '!='])} {self.int_expr(1)})"
        if k < 0.65 and vs:
            return r.choice(vs)
        if k < 0.8:
            return f"(!{self.bool_expr(d + 1)})"
        return f"({self.bool_expr(d + 1)} {r.choice(['&&', '||'])} {self.bool_expr(d + 1)})"

    def stmt(self, ind: str):
        r, L = self.r, self.lines
        k = r.random()
        ints = self.visible("int")
        if k < 0.25 or not (ints or self.visible("bool")):
            nm, ty = self.new_name(), r.choice(["int", "int", "bool"])
            L.append(f"{ind}{ty} {nm} = {self.int_expr() if ty == 'int' else self.bool_expr()};")
            self.scopes[-1][nm] = ty
        elif k < 0.40 and ints:
            L.append(f"{ind}{r.choice(ints)} = {self.int_expr()};")
        elif k < 0.60:
            L.append(f"{ind}print({self.int_expr() if r.random() < 0.7 else self.bool_expr()});")
        elif k < 0.82 and self.depth < 2:
            L.append(f"{ind}if ({self.bool_expr()}) {{")
            self.block(ind + "    ")
            if r.random() < 0.6:
                L.append(f"{ind}}} else {{")
                self.block(ind + "    ")
            L.append(f"{ind}}}")
        elif self.depth < 2:
            L.append(f"{ind}{{")
            self.block(ind + "    ")
            L.append(f"{ind}}}")
        else:
            L.append(f"{ind}print({self.int_expr()});")

    def block(self, ind: str):
        self.depth += 1
        self.scopes.append({})
        for _ in range(self.r.randint(1, 2)):
            self.stmt(ind)
        self.scopes.pop()
        self.depth -= 1

    def program(self) -> str:
        for _ in range(self.r.randint(2, self.max_stmts)):
            self.stmt("")
        self.lines.append(f"print({self.int_expr()});")
        return "\n".join(self.lines) + "\n"


def generate(seed: int, risky: bool = False, deep: bool = False) -> str:
    return Gen(seed, risky=risky, deep=deep).program()


def pressure_program(seed: int, k: int, shape: str = "right") -> str:
    """k variables, then ONE expression that uses all of them: `right` nests to the right (all k operands are live together), `left` to the left (two live at a time), `balanced` halves."""
    r = random.Random(seed)
    names = [f"v{i}" for i in range(k)]
    lines = [f"int {n} = {r.randint(1, 9)};" for n in names]
    ops = [r.choice(["+", "-", "*"]) for _ in range(k - 1)]

    def right(i):
        return names[i] if i == k - 1 else f"({names[i]} {ops[i]} {right(i + 1)})"

    def left():
        e = names[0]
        for i in range(1, k):
            e = f"({e} {ops[i - 1]} {names[i]})"
        return e

    def bal(lo, hi):
        if lo == hi:
            return names[lo]
        m = (lo + hi) // 2
        return f"({bal(lo, m)} {ops[(lo + hi) % (k - 1)]} {bal(m + 1, hi)})"
    expr = right(0) if shape == "right" else left() if shape == "left" else bal(0, k - 1)
    lines.append(f"print({expr});")
    return "\n".join(lines) + "\n"
