"""The ForgeIR validator: explicit issue codes, never scattered ad-hoc checks.

Every ForgeIR unit - lowered by the engine, built by a learner, or seeded with a fault - is judged here. A report lists
issues (code, instruction index, message, the INVARIANT that failed) and a status: VALID or INVALID. The CFG invariants
(`cc_arc9_cfg_model.check_cfg`) are folded in when a CFG is supplied.

Operand types are judged with Arc 7's frozen operator table (`cc_arc7_semantic_rules`): IR does not get its own copy.
"""

from __future__ import annotations

from dataclasses import dataclass

from components.compiler_construction import cc_arc7_semantic_rules as tr
from components.compiler_construction import cc_arc9_cfg_model as cfgm
from components.compiler_construction import cc_arc9_ir_model as ir

VALID, INVALID = "VALID", "INVALID"

# issue codes (closed vocabulary) -> the invariant a learner should be able to state
INVARIANTS = {
    "MALFORMED_INSTRUCTION": "every instruction has exactly the operand fields its kind requires, in the right categories",
    "UNSUPPORTED_OPERATOR": "operators come from the closed ForgeIR operator set",
    "UNDEFINED_TEMP": "every temporary an instruction consumes is defined by an instruction",
    "USE_BEFORE_DEF": "a temporary is defined before any instruction consumes it",
    "DUPLICATE_TEMP_DEF": "each temporary is defined exactly once (fresh temporaries)",
    "UNKNOWN_SYMBOL": "every symbol operand names a declared semantic symbol",
    "OPERAND_CATEGORY": "temporaries, symbols, literals and labels are different kinds of operand and each slot accepts one kind",
    "UNKNOWN_LABEL": "every jump target names a label defined in the unit",
    "DUPLICATE_LABEL": "each label is defined exactly once",
    "MALFORMED_BRANCH": "a conditional branch has a temporary condition and two label targets",
    "OPERAND_TYPE": "operands have the types the operator (or the symbol) requires",
    "PROVENANCE_MISMATCH": "an instruction's operands agree with the source construct it was generated from",
    "BLOCK_RANGE": "blocks cover valid instruction ranges",
    "UNCOVERED_INSTRUCTION": "every instruction belongs to exactly one block",
    "OVERLAPPING_BLOCKS": "every instruction belongs to exactly one block",
    "NO_ENTRY": "the entry block contains the first instruction",
    "BLOCK_ORDER": "blocks are in instruction order",
    "TERMINATOR_NOT_LAST": "a jump or branch is the last instruction of its block",
    "LABEL_MID_BLOCK": "a label starts a block",
    "UNRESOLVED_TARGET": "every jump target starts a block",
    "UNJUSTIFIED_EDGE": "every CFG edge is justified by a terminator or by fall-through",
    "MISSING_EDGE": "every terminator / fall-through transfer has its CFG edge",
    "DANGLING_EDGE": "CFG edges connect existing blocks",
}


@dataclass(frozen=True)
class Issue:
    code: str
    index: int | None
    message: str

    @property
    def invariant(self) -> str:
        return INVARIANTS.get(self.code, "")


@dataclass(frozen=True)
class Report:
    status: str
    issues: tuple[Issue, ...]

    @property
    def valid(self) -> bool:
        return self.status == VALID

    def codes(self) -> tuple[str, ...]:
        return tuple(i.code for i in self.issues)

    def at(self, index: int) -> tuple[Issue, ...]:
        return tuple(i for i in self.issues if i.index == index)


_SHAPE = {
    # kind: (dest?, a class, b class, c class, op?)
    ir.CONST: (True, ir.Lit, None, None, False), ir.READ: (True, ir.Sym, None, None, False), ir.WRITE: (False, ir.Sym, ir.Temp, None, False),
    ir.BIN: (True, ir.Temp, ir.Temp, None, True), ir.UN: (True, ir.Temp, None, None, True), ir.PRINT: (False, ir.Temp, None, None, False),
    ir.LABEL: (False, ir.Lab, None, None, False), ir.JUMP: (False, ir.Lab, None, None, False), ir.CJUMP: (False, ir.Temp, ir.Lab, ir.Lab, False),
}


_NAME = {ir.Temp: "temporary", ir.Sym: "symbol", ir.Lit: "literal", ir.Lab: "label"}


def validate(unit: ir.IRUnit, cfg: cfgm.CFG | None = None) -> Report:
    issues: list[Issue] = []
    ins = unit.instructions
    known_symbols = {s.sid: s for s in unit.symbols}
    wellformed = [True] * len(ins)
    for n, i in enumerate(ins):
        shape = _SHAPE.get(i.kind)
        if shape is None:
            issues.append(Issue("MALFORMED_INSTRUCTION", n, f"unknown instruction kind {i.kind!r}"))
            wellformed[n] = False
            continue
        want_dest, ca, cb, cc, want_op = shape
        bad = []
        if want_dest != isinstance(i.dest, ir.Temp):
            bad.append("destination")
        for slot, cls_, val in (("first operand", ca, i.a), ("second operand", cb, i.b), ("third operand", cc, i.c)):
            if cls_ is None:
                if val is not None:
                    bad.append(f"{slot} (not used by {i.kind})")
            elif not isinstance(val, cls_):
                bad.append(f"{slot} (needs a {_NAME[cls_]}, found {_NAME.get(type(val), 'nothing')})")
        if want_op and i.op is None:
            bad.append("operator")
        if bad:
            wellformed[n] = False
            cat = any("needs a" in b for b in bad)
            issues.append(Issue("OPERAND_CATEGORY" if cat else "MALFORMED_INSTRUCTION", n, f"`{i.text()}`: problem with {', '.join(bad)}"))
            if i.kind == ir.CJUMP and not (isinstance(i.b, ir.Lab) and isinstance(i.c, ir.Lab)):
                issues.append(Issue("MALFORMED_BRANCH", n, f"`{i.text()}`: a conditional branch needs a true label and a false label"))
            continue
        if i.kind == ir.BIN and i.op not in ir.BINARY_OPERATORS:
            issues.append(Issue("UNSUPPORTED_OPERATOR", n, f"`{i.op}` is not a ForgeIR binary operator"))
        if i.kind == ir.UN and i.op not in ir.UNARY_OPERATORS:
            issues.append(Issue("UNSUPPORTED_OPERATOR", n, f"`{i.op}` is not a ForgeIR unary operator"))
    # temporaries: definition and use
    def_at: dict[str, list[int]] = {}
    for n, i in enumerate(ins):
        d = i.defines()
        if isinstance(d, ir.Temp) and wellformed[n]:
            def_at.setdefault(d.name, []).append(n)
    for name, where in def_at.items():
        if len(where) > 1:
            issues.append(Issue("DUPLICATE_TEMP_DEF", where[1], f"{name} is defined again at instruction {where[1]} (first defined at {where[0]}); each computed value gets a fresh temporary"))
    for n, i in enumerate(ins):
        if not wellformed[n]:
            continue
        for u in i.uses():
            if isinstance(u, ir.Temp):
                if u.name not in def_at:
                    issues.append(Issue("UNDEFINED_TEMP", n, f"`{i.text()}` consumes {u.name}, but no instruction defines it"))
                elif def_at[u.name][0] >= n:
                    issues.append(Issue("USE_BEFORE_DEF", n, f"`{i.text()}` consumes {u.name} before the instruction that defines it (instruction {def_at[u.name][0]})"))
    # symbols
    for n, i in enumerate(ins):
        if wellformed[n] and i.kind in (ir.READ, ir.WRITE) and isinstance(i.a, ir.Sym) and i.a.sid not in known_symbols:
            issues.append(Issue("UNKNOWN_SYMBOL", n, f"`{i.text()}` names {i.a.sid}, which is not a declared semantic symbol of this program"))
    # labels
    where_label: dict[str, list[int]] = {}
    for n, i in enumerate(ins):
        if i.kind == ir.LABEL and isinstance(i.a, ir.Lab):
            where_label.setdefault(i.a.name, []).append(n)
    for name, where in where_label.items():
        if len(where) > 1:
            issues.append(Issue("DUPLICATE_LABEL", where[1], f"label {name} is defined at instructions {where[0]} and {where[1]}"))
    for n, i in enumerate(ins):
        for lab in i.labels_referenced():
            if isinstance(lab, ir.Lab) and lab.name not in where_label:
                issues.append(Issue("UNKNOWN_LABEL", n, f"`{i.text()}` targets {lab.name}, which no LABEL defines"))
    # operand types (only along well-formed, defined temporaries)
    types: dict[str, str] = {}
    for n, i in enumerate(ins):
        if not wellformed[n]:
            continue
        k = i.kind
        tv = lambda o: types.get(o.name, tr.UNKNOWN) if isinstance(o, ir.Temp) else tr.UNKNOWN
        if k == ir.CONST:
            types[i.dest.name] = i.a.ty
        elif k == ir.READ:
            s = known_symbols.get(i.a.sid)
            types[i.dest.name] = s.type if s else tr.UNKNOWN
        elif k == ir.WRITE:
            s = known_symbols.get(i.a.sid)
            t = tv(i.b)
            if s and t != tr.UNKNOWN and t != s.type:
                issues.append(Issue("OPERAND_TYPE", n, f"`{i.text()}` stores a {t} value into {s.sid}, which holds {s.type}"))
        elif k in (ir.BIN, ir.UN):
            ops = (tv(i.a), tv(i.b)) if k == ir.BIN else (tv(i.a),)
            if i.op in (ir.BINARY_OPERATORS if k == ir.BIN else ir.UNARY_OPERATORS):
                r = tr.apply_operator(i.op, ops)
                types[i.dest.name] = r.result_type
                if r.status == tr.STATUS_INVALID:
                    issues.append(Issue("OPERAND_TYPE", n, f"`{i.text()}`: operator `{i.op}` does not accept operand types {', '.join(ops)}"))
            else:
                types[i.dest.name] = tr.UNKNOWN
        elif k == ir.CJUMP:
            t = tv(i.a)
            if t not in (tr.UNKNOWN, tr.BOOL):
                issues.append(Issue("OPERAND_TYPE", n, f"`{i.text()}`: the condition {i.a.name} holds {t}, not bool"))
    # provenance agreement (only where provenance exists)
    for n, i in enumerate(ins):
        p = i.prov
        if p is None or not wellformed[n]:
            continue
        if i.kind in (ir.READ, ir.WRITE) and p.symbol_id is not None and isinstance(i.a, ir.Sym) and i.a.sid != p.symbol_id:
            issues.append(Issue("PROVENANCE_MISMATCH", n, f"`{i.text()}` uses {i.a.sid}, but the source construct it came from refers to {p.symbol_id}"))
        if i.kind in (ir.CONST, ir.READ, ir.BIN, ir.UN) and p.temp is not None and isinstance(i.dest, ir.Temp) and i.dest.name != p.temp:
            issues.append(Issue("PROVENANCE_MISMATCH", n, f"`{i.text()}` defines {i.dest.name}, but the value recorded for its source construct is {p.temp}"))
    if cfg is not None:
        for ci in cfgm.check_cfg(cfg, unit):
            issues.append(Issue(ci.code, None, ci.message))
    return Report(VALID if not issues else INVALID, tuple(issues))
