"""ForgeIR V1: the ONE authoritative target-neutral intermediate representation (Arc 9).

ForgeIR is a deliberately small, structured, TAC-style representation that makes computation and control flow
explicit. It is NOT machine code, NOT assembly and NOT an optimization IR: there are no registers, no addresses,
no stack, no calling convention and no target. Variables are ABSTRACT SYMBOL OPERANDS (semantic identities carried
from the frozen Arc 7/8 handoff); intermediate values are TEMPORARIES.

One closed instruction vocabulary, one schema. Every mission, visual, Sandbox tool, validator, interpreter and test
reads these definitions; nothing duplicates them.

    CONST t, value            READ t, S          WRITE S, t
    BIN t, a, op, b           UN t, op, a        PRINT a
    LABEL L                   JUMP L             CJUMP cond, L_true, L_false

Operands are typed objects (Temp / Sym / Lit / Lab), never undifferentiated strings: a temporary and a semantic
symbol are different entities. Provenance is STRUCTURAL (node id, span, rule id, symbol id, destination) and the
explanation text is built from it.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Union

IR_VERSION = "ForgeIR V1"

CONST, READ, WRITE, BIN, UN, PRINT, LABEL, JUMP, CJUMP = "CONST", "READ", "WRITE", "BIN", "UN", "PRINT", "LABEL", "JUMP", "CJUMP"
KINDS: tuple[str, ...] = (CONST, READ, WRITE, BIN, UN, PRINT, LABEL, JUMP, CJUMP)
TERMINATORS: tuple[str, ...] = (JUMP, CJUMP)

BINARY_OPERATORS: tuple[str, ...] = ("+", "-", "*", "/", "<", "<=", ">", ">=", "==", "!=", "&&", "||")
UNARY_OPERATORS: tuple[str, ...] = ("!",)

KIND_SUMMARY = {
    CONST: "put a literal value into a temporary",
    READ: "copy a symbol's current value into a temporary",
    WRITE: "store a temporary's value into a symbol",
    BIN: "combine two temporaries with a binary operator into a new temporary",
    UN: "apply a unary operator to a temporary, giving a new temporary",
    PRINT: "output a temporary's value",
    LABEL: "name a position execution can jump to",
    JUMP: "continue at a label",
    CJUMP: "continue at one label if a temporary is true, at another if it is false",
}


@dataclass(frozen=True)
class Temp:
    name: str

    def text(self) -> str:
        return self.name


@dataclass(frozen=True)
class Sym:
    sid: str

    def text(self) -> str:
        return self.sid


@dataclass(frozen=True)
class Lit:
    value: Union[int, bool]
    ty: str = ""             # "int" | "bool", derived: Lit(1) and Lit(true) are DIFFERENT literals although 1 == True in Python

    def __post_init__(self) -> None:
        object.__setattr__(self, "ty", "bool" if isinstance(self.value, bool) else "int")

    def text(self) -> str:
        return ("true" if self.value else "false") if isinstance(self.value, bool) else str(self.value)


@dataclass(frozen=True)
class Lab:
    name: str

    def text(self) -> str:
        return self.name


Operand = Union[Temp, Sym, Lit, Lab]


@dataclass(frozen=True)
class Prov:
    """Structural provenance: where an instruction came from. Text is derived, never stored."""
    source_node_id: str | None = None
    span: tuple[int, int] | None = None
    rule_id: str | None = None
    symbol_id: str | None = None
    temp: str | None = None


@dataclass(frozen=True)
class Instr:
    """One ForgeIR instruction. Field use by kind:

        CONST  dest, a=Lit                 READ   dest, a=Sym             WRITE  a=Sym, b=Temp
        BIN    dest, a=Temp, op, b=Temp    UN     dest, op, a=Temp        PRINT  a=Temp
        LABEL  a=Lab                       JUMP   a=Lab                   CJUMP  a=Temp(cond), b=Lab(true), c=Lab(false)

    Equality compares STRUCTURE only; provenance never makes two instructions differ.
    """
    kind: str
    dest: Temp | None = None
    a: Operand | None = None
    b: Operand | None = None
    c: Operand | None = None
    op: str | None = None
    prov: Prov | None = field(default=None, compare=False)

    # ---- named accessors -----------------------------------------------------------------------------------------------------
    @property
    def symbol(self) -> Sym | None:
        return self.a if self.kind in (READ, WRITE) and isinstance(self.a, Sym) else None

    @property
    def cond(self) -> Operand | None:
        return self.a if self.kind == CJUMP else None

    @property
    def true_label(self) -> Operand | None:
        return self.b if self.kind == CJUMP else None

    @property
    def false_label(self) -> Operand | None:
        return self.c if self.kind == CJUMP else None

    @property
    def target(self) -> Operand | None:
        return self.a if self.kind in (JUMP, LABEL) else None

    def uses(self) -> tuple[Operand, ...]:
        """TEMPORARY operands this instruction consumes (structurally, whatever their type)."""
        if self.kind == WRITE:
            return (self.b,) if self.b is not None else ()
        if self.kind == BIN:
            return tuple(x for x in (self.a, self.b) if x is not None)
        if self.kind in (UN, PRINT, CJUMP):
            return (self.a,) if self.a is not None else ()
        return ()

    def defines(self) -> Temp | None:
        return self.dest if self.kind in (CONST, READ, BIN, UN) else None

    def symbols_touched(self) -> tuple[Operand, ...]:
        return (self.a,) if self.kind in (READ, WRITE) and self.a is not None else ()

    def labels_referenced(self) -> tuple[Operand, ...]:
        if self.kind == JUMP:
            return (self.a,) if self.a is not None else ()
        if self.kind == CJUMP:
            return tuple(x for x in (self.b, self.c) if x is not None)
        return ()

    def text(self) -> str:
        t = lambda o: "?" if o is None else o.text() if hasattr(o, "text") else str(o)
        k = self.kind
        if k == CONST:
            return f"CONST {t(self.dest)}, {t(self.a)}"
        if k == READ:
            return f"READ {t(self.dest)}, {t(self.a)}"
        if k == WRITE:
            return f"WRITE {t(self.a)}, {t(self.b)}"
        if k == BIN:
            return f"BIN {t(self.dest)}, {t(self.a)}, {self.op or '?'}, {t(self.b)}"
        if k == UN:
            return f"UN {t(self.dest)}, {self.op or '?'}, {t(self.a)}"
        if k == PRINT:
            return f"PRINT {t(self.a)}"
        if k == LABEL:
            return f"LABEL {t(self.a)}"
        if k == JUMP:
            return f"JUMP {t(self.a)}"
        if k == CJUMP:
            return f"CJUMP {t(self.a)}, {t(self.b)}, {t(self.c)}"
        return f"{k}?"

    def with_prov(self, prov: Prov | None) -> "Instr":
        return Instr(self.kind, self.dest, self.a, self.b, self.c, self.op, prov)


@dataclass(frozen=True)
class SymbolInfo:
    sid: str                 # S_<k>: the semantic identity (k is the declaring node's number)
    name: str                # the source spelling - which may differ between symbols and never identifies one
    type: str                # int | bool
    decl_node: str           # the declaring node (Arc 8's id)


@dataclass(frozen=True)
class IRUnit:
    instructions: tuple[Instr, ...]
    symbols: tuple[SymbolInfo, ...] = ()
    version: str = IR_VERSION

    def __len__(self) -> int:
        return len(self.instructions)

    def texts(self) -> tuple[str, ...]:
        return tuple(i.text() for i in self.instructions)

    def label_positions(self) -> dict[str, int]:
        """label name -> index of the LABEL instruction naming it (first occurrence wins; duplicates are the validator's business)."""
        out: dict[str, int] = {}
        for n, ins in enumerate(self.instructions):
            if ins.kind == LABEL and isinstance(ins.a, Lab):
                out.setdefault(ins.a.name, n)
        return out

    def symbol(self, sid: str) -> SymbolInfo | None:
        return next((s for s in self.symbols if s.sid == sid), None)

    def definitions(self) -> dict[str, int]:
        """temporary name -> index of the FIRST instruction defining it."""
        out: dict[str, int] = {}
        for n, ins in enumerate(self.instructions):
            d = ins.defines()
            if isinstance(d, Temp):
                out.setdefault(d.name, n)
        return out

    def consumers(self) -> dict[str, tuple[int, ...]]:
        out: dict[str, list[int]] = {}
        for n, ins in enumerate(self.instructions):
            for u in ins.uses():
                if isinstance(u, Temp):
                    out.setdefault(u.name, []).append(n)
        return {k: tuple(v) for k, v in out.items()}

    def with_instructions(self, instructions) -> "IRUnit":
        return IRUnit(tuple(instructions), self.symbols, self.version)

    def dump(self) -> str:
        return "\n".join(f"{n:>3}  {i.text()}" for n, i in enumerate(self.instructions))


# ------------------------------------------------------------------------------------------------ normalization
def _operand_key(o: Operand | None, tmap: dict, lmap: dict):
    if o is None:
        return None
    if isinstance(o, Temp):
        return ("T", tmap.setdefault(o.name, f"t{len(tmap)}"))
    if isinstance(o, Lab):
        return ("L", lmap.setdefault(o.name, f"L{len(lmap)}"))
    if isinstance(o, Sym):
        return ("S", o.sid)
    if isinstance(o, Lit):
        return ("V", o.ty, o.value)
    return ("?", str(o))


def normalize(instructions) -> tuple:
    """Canonical form that erases ONLY cosmetic naming: temporaries and labels are renamed by first occurrence.
    Symbol identities, operand order, operators, instruction order and branch targets all stay significant.
    Provenance never participates."""
    tmap: dict = {}
    lmap: dict = {}
    out = []
    for ins in instructions:
        out.append((ins.kind, _operand_key(ins.dest, tmap, lmap), _operand_key(ins.a, tmap, lmap), _operand_key(ins.b, tmap, lmap),
                    _operand_key(ins.c, tmap, lmap), ins.op))
    return tuple(out)


def equivalent(a, b) -> bool:
    """Two instruction sequences (or IRUnits) are equivalent iff identical after erasing temporary / label NAMES."""
    xa = a.instructions if isinstance(a, IRUnit) else a
    xb = b.instructions if isinstance(b, IRUnit) else b
    return normalize(xa) == normalize(xb)


# ------------------------------------------------------------------------------------------------ construction helpers
def const(dest: str, value, prov: Prov | None = None) -> Instr:
    return Instr(CONST, Temp(dest), Lit(value), prov=prov)


def read(dest: str, sid: str, prov: Prov | None = None) -> Instr:
    return Instr(READ, Temp(dest), Sym(sid), prov=prov)


def write(sid: str, src: str, prov: Prov | None = None) -> Instr:
    return Instr(WRITE, None, Sym(sid), Temp(src), prov=prov)


def binary(dest: str, left: str, op: str, right: str, prov: Prov | None = None) -> Instr:
    return Instr(BIN, Temp(dest), Temp(left), Temp(right), op=op, prov=prov)


def unary(dest: str, op: str, operand: str, prov: Prov | None = None) -> Instr:
    return Instr(UN, Temp(dest), Temp(operand), op=op, prov=prov)


def print_(src: str, prov: Prov | None = None) -> Instr:
    return Instr(PRINT, None, Temp(src), prov=prov)


def label(name: str, prov: Prov | None = None) -> Instr:
    return Instr(LABEL, None, Lab(name), prov=prov)


def jump(name: str, prov: Prov | None = None) -> Instr:
    return Instr(JUMP, None, Lab(name), prov=prov)


def cjump(cond: str, true_label: str, false_label: str, prov: Prov | None = None) -> Instr:
    return Instr(CJUMP, None, Temp(cond), Lab(true_label), Lab(false_label), prov=prov)


def parse_line(text: str) -> Instr:
    """Parse one ForgeIR text line (used by fixtures and tests; a CLOSED grammar, no evaluation of any kind).
    Operands: `t<k>` temporaries, `S_<k>` symbols, integers / true / false literals, anything else after LABEL/JUMP/CJUMP is a label."""
    kind, _, rest = text.strip().partition(" ")
    parts = [p.strip() for p in rest.split(",")] if rest else []
    def lit(s):
        return Lit(True) if s == "true" else Lit(False) if s == "false" else Lit(int(s))
    if kind == CONST:
        return Instr(CONST, Temp(parts[0]), lit(parts[1]))
    if kind == READ:
        return Instr(READ, Temp(parts[0]), Sym(parts[1]))
    if kind == WRITE:
        return Instr(WRITE, None, Sym(parts[0]), Temp(parts[1]))
    if kind == BIN:
        return Instr(BIN, Temp(parts[0]), Temp(parts[1]), Temp(parts[3]), op=parts[2])
    if kind == UN:
        return Instr(UN, Temp(parts[0]), Temp(parts[2]), op=parts[1])
    if kind == PRINT:
        return Instr(PRINT, None, Temp(parts[0]))
    if kind == LABEL:
        return Instr(LABEL, None, Lab(parts[0]))
    if kind == JUMP:
        return Instr(JUMP, None, Lab(parts[0]))
    if kind == CJUMP:
        return Instr(CJUMP, None, Temp(parts[0]), Lab(parts[1]), Lab(parts[2]))
    raise ValueError(f"unknown instruction kind {kind!r}")


def parse_unit(lines, symbols=()) -> IRUnit:
    return IRUnit(tuple(parse_line(x) for x in lines), tuple(symbols))
