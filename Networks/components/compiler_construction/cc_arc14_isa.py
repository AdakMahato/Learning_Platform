"""ForgeCPU-1: the instruction set of Arc 14's teaching target machine, and its assembler text (ForgeASM).

ForgeCPU is a TEACHING architecture. It exists to make backend concepts visible: it is intentionally far smaller than a production x86 / ARM / RISC-V backend, and it is not a model of any commercial CPU.
What generalizes to real backends is the set of IDEAS it carries: instruction selection, storage-to-operand mapping, register allocation, spilling and reloading, control-flow lowering, provenance and
equivalence checking.

MACHINE (the full contract; `cc_arc14_machine` is the executable truth)
    PC                   the index of the next instruction (labels are positions, not instructions)
    registers            R0 R1 R2 R3 R4 R5: six registers; each holds a mathematical (unbounded, signed) integer or is UNDEFINED until written
    memory               abstract frame locations, never physical addresses: F0.slotN (a program variable's canonical storage, Arc 10), F0.tempN (a temporary's canonical storage, Arc 10) and
                         F0.spillN (backend spill storage, owned by the register allocator and NOT a program variable); a location is UNINITIALIZED until written
    output, status, fault, step count

INSTRUCTIONS (nothing else exists: no CALL, no RET, no stack, no ABI, no linker, no SSA, no pipeline)
    data      LI rd, imm      MOV rd, rs      LOAD rd, loc      STORE loc, rs
    arith     ADD SUB MUL DIV rd, ra, rb (DIV truncates toward zero, like ForgeIR)       NEG rd, rs
    compare   CMPEQ CMPNE CMPLT CMPLE CMPGT CMPGE rd, ra, rb      -> 1 for true, 0 for false
    boolean   AND OR rd, ra, rb      NOT rd, rs        (false = 0, true = 1; the operands are 0 or 1)
    control   JMP label      BRZ rs, label       (BRZ: if rs == 0 then PC := label else PC := PC + 1)
    I/O       READ rd (input; ForgeLang V1 has no input, so the code generator never emits it)      PRINT rs      HALT

A register holds a bare integer. ForgeIR distinguishes booleans from integers, so the assembler carries a TYPE TAG on PRINT (`PRINT R1 ;bool`): it tells the output formatter whether 0 / 1 are written as
`false` / `true`. The tag is part of the assembled program (it comes from ForgeIR's types), not a machine instruction.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

TARGET_VERSION = "ForgeCPU-1"
ISA_VERSION = "ForgeCPU-1 ISA 1.0"
REGISTERS = ("R0", "R1", "R2", "R3", "R4", "R5")
NUM_REGISTERS = len(REGISTERS)

ARITH = ("ADD", "SUB", "MUL", "DIV")
COMPARE = ("CMPEQ", "CMPNE", "CMPLT", "CMPLE", "CMPGT", "CMPGE")
BOOL2 = ("AND", "OR")
THREE = ARITH + COMPARE + BOOL2                    # rd, ra, rb
TWO = ("MOV", "NEG", "NOT")                        # rd, rs
OPCODES = ("LI", "MOV", "LOAD", "STORE") + ARITH + ("NEG",) + COMPARE + BOOL2 + ("NOT", "JMP", "BRZ", "READ", "PRINT", "HALT")
CONTROL = ("JMP", "BRZ", "HALT")

# the IR operator -> the target opcode that implements it
BIN_OPCODE = {"+": "ADD", "-": "SUB", "*": "MUL", "/": "DIV", "==": "CMPEQ", "!=": "CMPNE", "<": "CMPLT", "<=": "CMPLE", ">": "CMPGT", ">=": "CMPGE", "&&": "AND", "||": "OR"}
UN_OPCODE = {"!": "NOT"}

# the documented meaning of each instruction (teaching tables read this; the machine's step function is the executable truth)
ISA_TABLE: dict[str, dict[str, str]] = {
    "LI": {"form": "LI rd, imm", "meaning": "rd := imm (an immediate constant)", "reads": "-", "writes": "rd", "faults": "none"},
    "MOV": {"form": "MOV rd, rs", "meaning": "rd := rs", "reads": "rs", "writes": "rd", "faults": "UNINITIALIZED_REGISTER"},
    "LOAD": {"form": "LOAD rd, loc", "meaning": "rd := the value in the memory location loc", "reads": "loc", "writes": "rd", "faults": "UNINITIALIZED_STORAGE, INVALID_LOCATION"},
    "STORE": {"form": "STORE loc, rs", "meaning": "the memory location loc := rs", "reads": "rs", "writes": "loc", "faults": "UNINITIALIZED_REGISTER, INVALID_LOCATION"},
    "ADD": {"form": "ADD rd, ra, rb", "meaning": "rd := ra + rb", "reads": "ra, rb", "writes": "rd", "faults": "UNINITIALIZED_REGISTER"},
    "SUB": {"form": "SUB rd, ra, rb", "meaning": "rd := ra - rb (the FIRST source is the minuend)", "reads": "ra, rb", "writes": "rd", "faults": "UNINITIALIZED_REGISTER"},
    "MUL": {"form": "MUL rd, ra, rb", "meaning": "rd := ra * rb", "reads": "ra, rb", "writes": "rd", "faults": "UNINITIALIZED_REGISTER"},
    "DIV": {"form": "DIV rd, ra, rb", "meaning": "rd := ra / rb, truncating toward zero (the FIRST source is the dividend)", "reads": "ra, rb", "writes": "rd", "faults": "DIVIDE_BY_ZERO, UNINITIALIZED_REGISTER"},
    "NEG": {"form": "NEG rd, rs", "meaning": "rd := -rs", "reads": "rs", "writes": "rd", "faults": "UNINITIALIZED_REGISTER"},
    "CMPEQ": {"form": "CMPEQ rd, ra, rb", "meaning": "rd := 1 if ra == rb else 0", "reads": "ra, rb", "writes": "rd", "faults": "UNINITIALIZED_REGISTER"},
    "CMPNE": {"form": "CMPNE rd, ra, rb", "meaning": "rd := 1 if ra != rb else 0", "reads": "ra, rb", "writes": "rd", "faults": "UNINITIALIZED_REGISTER"},
    "CMPLT": {"form": "CMPLT rd, ra, rb", "meaning": "rd := 1 if ra < rb else 0", "reads": "ra, rb", "writes": "rd", "faults": "UNINITIALIZED_REGISTER"},
    "CMPLE": {"form": "CMPLE rd, ra, rb", "meaning": "rd := 1 if ra <= rb else 0", "reads": "ra, rb", "writes": "rd", "faults": "UNINITIALIZED_REGISTER"},
    "CMPGT": {"form": "CMPGT rd, ra, rb", "meaning": "rd := 1 if ra > rb else 0", "reads": "ra, rb", "writes": "rd", "faults": "UNINITIALIZED_REGISTER"},
    "CMPGE": {"form": "CMPGE rd, ra, rb", "meaning": "rd := 1 if ra >= rb else 0", "reads": "ra, rb", "writes": "rd", "faults": "UNINITIALIZED_REGISTER"},
    "AND": {"form": "AND rd, ra, rb", "meaning": "rd := 1 if ra and rb are both 1 else 0", "reads": "ra, rb", "writes": "rd", "faults": "UNINITIALIZED_REGISTER"},
    "OR": {"form": "OR rd, ra, rb", "meaning": "rd := 1 if ra or rb is 1 else 0", "reads": "ra, rb", "writes": "rd", "faults": "UNINITIALIZED_REGISTER"},
    "NOT": {"form": "NOT rd, rs", "meaning": "rd := 1 if rs == 0 else 0", "reads": "rs", "writes": "rd", "faults": "UNINITIALIZED_REGISTER"},
    "JMP": {"form": "JMP label", "meaning": "PC := the position of label", "reads": "-", "writes": "PC", "faults": "EXECUTION_LABEL_ERROR"},
    "BRZ": {"form": "BRZ rs, label", "meaning": "if rs == 0 then PC := the position of label, otherwise PC := PC + 1", "reads": "rs", "writes": "PC", "faults": "UNINITIALIZED_REGISTER, EXECUTION_LABEL_ERROR"},
    "READ": {"form": "READ rd", "meaning": "rd := the next input value", "reads": "input", "writes": "rd", "faults": "INPUT_EXHAUSTED"},
    "PRINT": {"form": "PRINT rs", "meaning": "append rs to the output", "reads": "rs", "writes": "output", "faults": "UNINITIALIZED_REGISTER"},
    "HALT": {"form": "HALT", "meaning": "status := HALTED", "reads": "-", "writes": "status", "faults": "none"},
}

_LOC = re.compile(r"^F0\.(slot|temp|spill)(\d+)$")
_REG = re.compile(r"^R\d+$")
_LABEL = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


def is_register(x) -> bool:
    return isinstance(x, str) and x in REGISTERS


def is_location(x) -> bool:
    return isinstance(x, str) and _LOC.match(x) is not None


def location_kind(loc: str) -> str:
    m = _LOC.match(loc)
    return m.group(1) if m else "?"


def loc_sort_key(loc: str) -> tuple:
    m = _LOC.match(loc)
    return ({"slot": 0, "temp": 1, "spill": 2}[m.group(1)], int(m.group(2))) if m else (9, 0)


@dataclass(frozen=True)
class Instr:
    """One ForgeASM instruction. Field use by opcode: rd / ra / rb are register names, imm an integer, loc a memory location, label a label name, ty the PRINT type tag ('int' | 'bool')."""
    op: str
    rd: str | None = None
    ra: str | None = None
    rb: str | None = None
    imm: int | None = None
    loc: str | None = None
    label: str | None = None
    ty: str | None = None

    def text(self) -> str:
        o = self.op
        if o == "LI":
            return f"LI {self.rd}, {self.imm}"
        if o in TWO:
            return f"{o} {self.rd}, {self.ra}"
        if o == "LOAD":
            return f"LOAD {self.rd}, {self.loc}"
        if o == "STORE":
            return f"STORE {self.loc}, {self.ra}"
        if o in THREE:
            return f"{o} {self.rd}, {self.ra}, {self.rb}"
        if o == "JMP":
            return f"JMP {self.label}"
        if o == "BRZ":
            return f"BRZ {self.ra}, {self.label}"
        if o == "READ":
            return f"READ {self.rd}"
        if o == "PRINT":
            return f"PRINT {self.ra}" + (f" ;{self.ty}" if self.ty else "")
        if o == "HALT":
            return "HALT"
        return f"{o} ?"

    def reads(self) -> tuple[str, ...]:
        """The REGISTERS this instruction reads."""
        o = self.op
        if o in TWO:
            return (self.ra,)
        if o in THREE:
            return (self.ra, self.rb)
        if o in ("STORE", "BRZ", "PRINT"):
            return (self.ra,)
        return ()

    def writes(self) -> str | None:
        """The register this instruction writes, if any."""
        return self.rd if self.op in ("LI", "LOAD", "READ") + THREE + TWO else None

    def mem_read(self) -> str | None:
        return self.loc if self.op == "LOAD" else None

    def mem_write(self) -> str | None:
        return self.loc if self.op == "STORE" else None


@dataclass(frozen=True)
class Label:
    name: str

    def text(self) -> str:
        return f"{self.name}:"


Item = Instr | Label


def li(rd, imm):
    return Instr("LI", rd=rd, imm=imm)


def mov(rd, rs):
    return Instr("MOV", rd=rd, ra=rs)


def load(rd, loc):
    return Instr("LOAD", rd=rd, loc=loc)


def store(loc, rs):
    return Instr("STORE", ra=rs, loc=loc)


def op3(op, rd, ra, rb):
    return Instr(op, rd=rd, ra=ra, rb=rb)


def op2(op, rd, rs):
    return Instr(op, rd=rd, ra=rs)


def jmp(label):
    return Instr("JMP", label=label)


def brz(rs, label):
    return Instr("BRZ", ra=rs, label=label)


def print_(rs, ty=None):
    return Instr("PRINT", ra=rs, ty=ty)


def halt():
    return Instr("HALT")


# ---------------------------------------------------------------------------------------------------- a program: instructions and labels, assembled
@dataclass(frozen=True)
class Assembled:
    """The ASSEMBLED program: the instructions (labels removed) and where each label points."""
    instrs: tuple[Instr, ...]
    labels: tuple[tuple[str, int], ...]

    def label_map(self) -> dict[str, int]:
        return dict(self.labels)

    def __len__(self) -> int:
        return len(self.instrs)


def assemble(items) -> Assembled:
    instrs, labels = [], []
    seen: set[str] = set()
    for it in items:
        if isinstance(it, Label):
            if it.name not in seen:                       # a duplicate label keeps its FIRST position (the validator reports the duplicate)
                labels.append((it.name, len(instrs)))
                seen.add(it.name)
        else:
            instrs.append(it)
    return Assembled(tuple(instrs), tuple(labels))


def listing(items, numbered: bool = True) -> str:
    """The assembler listing: labels on their own lines, instructions indented, each instruction numbered by its position (the PC value that selects it)."""
    out, pc = [], 0
    for it in items:
        if isinstance(it, Label):
            out.append(f"{it.name}:")
        else:
            out.append((f"  {pc:>3}  " if numbered else "  ") + it.text())
            pc += 1
    return "\n".join(out)


def texts(items) -> tuple[str, ...]:
    return tuple(it.text() for it in items)


# ---------------------------------------------------------------------------------------------------- parsing assembler text (the Sandbox's instruction builder and the reference tests use it)
class AsmSyntaxError(ValueError):
    pass


def parse_line(line: str) -> Item:
    s = line.split(";")[0].strip() if not re.search(r";\s*(int|bool)\s*$", line) else line.strip()
    ty = None
    m = re.search(r"\s*;\s*(int|bool)\s*$", s)
    if m:
        ty, s = m.group(1), s[:m.start()].strip()
    if not s:
        raise AsmSyntaxError("empty line")
    if s.endswith(":"):
        name = s[:-1].strip()
        if not _LABEL.match(name):
            raise AsmSyntaxError(f"`{name}` is not a label name")
        return Label(name)
    parts = s.replace(",", " ").split()
    op, args = parts[0].upper(), parts[1:]
    if op not in OPCODES:
        raise AsmSyntaxError(f"`{parts[0]}` is not a ForgeCPU instruction")
    try:
        if op == "LI":
            return Instr("LI", rd=args[0], imm=int(args[1]))
        if op in TWO:
            return Instr(op, rd=args[0], ra=args[1])
        if op == "LOAD":
            return Instr("LOAD", rd=args[0], loc=args[1])
        if op == "STORE":
            return Instr("STORE", loc=args[0], ra=args[1])
        if op in THREE:
            return Instr(op, rd=args[0], ra=args[1], rb=args[2])
        if op == "JMP":
            return Instr("JMP", label=args[0])
        if op == "BRZ":
            return Instr("BRZ", ra=args[0], label=args[1])
        if op == "READ":
            return Instr("READ", rd=args[0])
        if op == "PRINT":
            return Instr("PRINT", ra=args[0], ty=ty)
        return Instr("HALT")
    except (IndexError, ValueError) as exc:
        raise AsmSyntaxError(f"`{op}` has the wrong operands: expected `{ISA_TABLE[op]['form']}`") from exc


def parse_program(text: str) -> tuple[Item, ...]:
    return tuple(parse_line(ln) for ln in text.splitlines() if ln.split(";")[0].strip() or re.search(r";\s*(int|bool)", ln))


# ---------------------------------------------------------------------------------------------------- validation (before anything runs)
MALFORMED = "MALFORMED_INSTRUCTION"
BAD_REGISTER = "INVALID_REGISTER"
BAD_LOCATION = "INVALID_LOCATION"
UNDEFINED_LABEL = "UNDEFINED_LABEL"
DUPLICATE_LABEL = "DUPLICATE_LABEL"
VALIDATION_CODES = (MALFORMED, BAD_REGISTER, BAD_LOCATION, UNDEFINED_LABEL, DUPLICATE_LABEL)


@dataclass(frozen=True)
class Issue:
    code: str
    index: int            # the instruction (or item) position
    message: str


def validate(items) -> tuple[Issue, ...]:
    """Structural validation of a ForgeASM program: opcodes and operand shapes, register and location names, label definitions and uses. A program that does not validate is never executed as current."""
    issues: list[Issue] = []
    defined: dict[str, int] = {}
    for k, it in enumerate(items):
        if isinstance(it, Label):
            if not _LABEL.match(it.name):
                issues.append(Issue(MALFORMED, k, f"`{it.name}` is not a label name"))
            if it.name in defined:
                issues.append(Issue(DUPLICATE_LABEL, k, f"the label {it.name} is defined twice"))
            defined.setdefault(it.name, k)
    for k, it in enumerate(items):
        if isinstance(it, Label):
            continue
        if it.op not in OPCODES:
            issues.append(Issue(MALFORMED, k, f"{it.op} is not a ForgeCPU instruction"))
            continue
        regs = [r for r in (it.rd, it.ra, it.rb) if r is not None]
        need = {"LI": ("rd",), "READ": ("rd",), "LOAD": ("rd",), "STORE": ("ra",), "PRINT": ("ra",), "BRZ": ("ra",), "JMP": (), "HALT": ()}.get(it.op, ("rd", "ra") if it.op in TWO else ("rd", "ra", "rb"))
        for field in need:
            v = getattr(it, field)
            if v is None:
                issues.append(Issue(MALFORMED, k, f"`{it.text()}` is missing an operand (expected `{ISA_TABLE[it.op]['form']}`)"))
        for r in regs:
            if not is_register(r):
                issues.append(Issue(BAD_REGISTER, k, f"`{r}` is not a ForgeCPU register (R0..R5)"))
        if it.op == "LI" and not isinstance(it.imm, int):
            issues.append(Issue(MALFORMED, k, "LI needs an integer immediate"))
        if it.op in ("LOAD", "STORE") and not is_location(it.loc):
            issues.append(Issue(BAD_LOCATION, k, f"`{it.loc}` is not a memory location (F0.slotN, F0.tempN or F0.spillN)"))
        if it.op in ("JMP", "BRZ"):
            if it.label is None:
                issues.append(Issue(MALFORMED, k, f"`{it.op}` needs a label"))
            elif it.label not in defined:
                issues.append(Issue(UNDEFINED_LABEL, k, f"the label {it.label} is not defined anywhere in the program"))
    return tuple(issues)
