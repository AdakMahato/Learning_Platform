"""ForgeOptimizer V1: the ONE authoritative implementation of every optimization rule (Arc 12).

Each rule is a (pattern, preconditions, rewrite) triple over a ForgeMachine `ExecutionProgram` (Arc 11): the instructions plus the Arc 10 storage binding, whose symbol -> location
map and scope information the rules need. The module-level contract (what a pattern is, what makes a candidate SAFE / UNSAFE / NOT APPLICABLE, how local knowledge works) is the
text in `cc_arc12_model`; this file only implements it.

    find(program)                      every pattern match with its classification (SAFE or UNSAFE; NOT APPLICABLE locations are not matches)
    check_at(program, rule, i, aux)    the classification of one rule at one location, with every precondition (NOT APPLICABLE when the pattern is absent)
    apply(program, match)              the rewrite, WITHOUT checking safety (an unsafe application is how a wrong optimization is built on purpose)

Knowledge is bounded and local: a backward look inside one straight-line block. Pure functions; no randomness; the same program always gives the same matches and rewrites.
"""

from __future__ import annotations

from dataclasses import replace
from functools import lru_cache

from components.compiler_construction import cc_arc9_cfg_model as cfgm
from components.compiler_construction import cc_arc9_ir_model as ir
from components.compiler_construction import cc_arc9_semantics as sem
from components.compiler_construction import cc_arc11_program as PR
from components.compiler_construction.cc_arc11_model import ExecutionProgram
from components.compiler_construction.cc_arc12_model import (ALG_ADD_ZERO, ALG_DIV_SELF, ALG_MUL_ONE, BRANCH_SIMPLIFY, CONST_FOLD, CONST_PROP, COPY_PROP, JUMP_CLEANUP, NOT_APPLICABLE, PATTERN_IDS,
                                                             RULE_PRECONDITIONS, RULES, SAFE, UNREACHABLE_BLOCK, UNSAFE, UNUSED_LABEL, Check, Match, Precondition, Transform)

_ARITH = ("+", "-", "*", "/")


# ------------------------------------------------------------------------------------------------ static facts about a program
@lru_cache(maxsize=256)
def _types_for_source(source: str) -> tuple[tuple[str, str], ...]:
    p = PR.prepare(source)
    return tuple((s.sid, s.type) for s in p.runtime.input.symbols) if p.ready and p.runtime is not None else ()


def types_of(program: ExecutionProgram) -> dict[str, str]:
    """symbol id -> declared type, from the program's source (empty for a source-less program: nothing is then known about a symbol's type)."""
    return dict(_types_for_source(program.source)) if program.source else {}


@lru_cache(maxsize=512)
def _cfg(ins: tuple) -> cfgm.CFG:
    return cfgm.build_cfg(ir.IRUnit(ins))


def cfg_of_instructions(ins) -> cfgm.CFG:
    return _cfg(tuple(ins))


def temp_type(program: ExecutionProgram, name: str) -> str | None:
    """The static type of a temporary from its (single) definition anywhere in the program, or None when it is not known."""
    ty = types_of(program)
    for i in program.instructions:
        d = i.defines()
        if isinstance(d, ir.Temp) and d.name == name:
            if i.kind == ir.CONST:
                return i.a.ty
            if i.kind == ir.READ:
                return ty.get(i.a.sid)
            if i.kind == ir.BIN:
                return "int" if i.op in _ARITH else "bool"
            return "bool"
    return None


def _back(ins, i):
    """Indices i-1 ... down to the start of the straight-line block containing i (nearest first). A LABEL or a JUMP / CJUMP ends the look."""
    j = i - 1
    while j >= 0 and ins[j].kind != ir.LABEL and ins[j].kind not in ir.TERMINATORS:
        yield j
        j -= 1


def _block_end(ins, i) -> int:
    k = i
    while k < len(ins):
        if k > i and ins[k].kind == ir.LABEL:
            return k
        if ins[k].kind in ir.TERMINATORS:
            return k + 1
        k += 1
    return len(ins)


def _def_in_block(ins, i, name):
    for j in _back(ins, i):
        d = ins[j].defines()
        if isinstance(d, ir.Temp) and d.name == name:
            return j
    return None


def _const_of(ins, i, op):
    if not isinstance(op, ir.Temp):
        return None
    j = _def_in_block(ins, i, op.name)
    if j is not None and ins[j].kind == ir.CONST and isinstance(ins[j].a, ir.Lit):
        return j, ins[j].a
    return None


def _cell(program, o):
    return program.cell_of(o.sid) if isinstance(o, ir.Sym) else None


def _writes_to(program, ins, i, cell) -> list[int]:
    return [j for j in _back(ins, i) if ins[j].kind == ir.WRITE and _cell(program, ins[j].a) == cell]


def _consumers(ins, name, skip=frozenset()) -> list[int]:
    return [n for n, x in enumerate(ins) if n not in skip and any(isinstance(u, ir.Temp) and u.name == name for u in x.uses())]


def _lit_text(l: ir.Lit) -> str:
    return l.text()


# ------------------------------------------------------------------------------------------------ building a Check
def _check(rule: str, match: Match, rows: list[tuple[str, bool | None, str]], reason_ok: str) -> Check:
    texts = dict(RULE_PRECONDITIONS[rule])
    pat = PATTERN_IDS[rule]
    got = {pid: (h, ev) for pid, h, ev in rows}
    pre = tuple(Precondition(pid, texts[pid], got[pid][0] if pid in got else None, got[pid][1] if pid in got else "", pid in pat) for pid, _ in RULE_PRECONDITIONS[rule])
    if not all(p.holds for p in pre if p.is_pattern):
        miss = next(p for p in pre if p.is_pattern and not p.holds)
        return Check(match, NOT_APPLICABLE, pre, f"the pattern is absent: {miss.text} - {miss.evidence}" if miss.evidence else f"the pattern is absent: {miss.text} does not hold")
    bad = [p for p in pre if p.holds is False]
    if bad:
        return Check(match, UNSAFE, pre, "UNSAFE - the pattern matches but " + "; ".join(f"{p.text} does not hold ({p.evidence})" if p.evidence else f"{p.text} does not hold" for p in bad))
    return Check(match, SAFE, pre, reason_ok)


def _na(rule: str, match: Match, pid: str, why: str) -> Check:
    return _check(rule, match, [(pid, False, why)], "")


# ------------------------------------------------------------------------------------------------ the rules: check_at
def _check_const_fold(program, i, aux):
    ins = program.instructions
    m = Match(CONST_FOLD, i, -1)
    if not (0 <= i < len(ins)) or ins[i].kind not in (ir.BIN, ir.UN):
        return _na(CONST_FOLD, m, "OPERAND_A_CONSTANT", "the instruction is not a BIN or a UN")
    x = ins[i]
    a = _const_of(ins, i, x.a)
    b = _const_of(ins, i, x.b) if x.kind == ir.BIN else None
    rows = [("OPERAND_A_CONSTANT", a is not None, f"{x.a.name} is {_lit_text(a[1])}, set by the CONST at instruction {a[0]}" if a else f"{x.a.name} is not defined by a CONST in this block"),
            ("OPERAND_B_CONSTANT", (b is not None) if x.kind == ir.BIN else True,
             (f"{x.b.name} is {_lit_text(b[1])}, set by the CONST at instruction {b[0]}" if b else f"{x.b.name} is not defined by a CONST in this block") if x.kind == ir.BIN else "a unary operation has no second operand")]
    if a is not None and (b is not None or x.kind == ir.UN):
        try:
            v = sem.apply_binary(x.op, a[1].value, b[1].value) if x.kind == ir.BIN else sem.apply_unary(x.op, a[1].value)
            rows.append(("OPERATION_DEFINED", True, f"the operation gives {sem.value_text(v)}"))
        except sem.RuntimeFault as e:
            rows.append(("OPERATION_DEFINED", False, f"the operation faults at run time ({e.message}); folding would hide the fault"))
    return _check(CONST_FOLD, m, rows, "both operands are compile-time constants and the operation is defined on them")


def _check_const_prop(program, i, aux):
    ins = program.instructions
    m = Match(CONST_PROP, i, aux)
    if not (0 <= i < len(ins)) or ins[i].kind != ir.READ or _cell(program, ins[i].a) is None:
        return _na(CONST_PROP, m, "WRITE_IN_BLOCK", "the instruction is not a READ of a bound symbol")
    cell = _cell(program, ins[i].a)
    ws = _writes_to(program, ins, i, cell)
    if not ws:
        return _na(CONST_PROP, m, "WRITE_IN_BLOCK", f"no earlier WRITE to {cell} in this block")
    j = ws[0] if aux < 0 else aux
    m = Match(CONST_PROP, i, j)
    if j not in ws:
        return _na(CONST_PROP, m, "WRITE_IN_BLOCK", f"instruction {j} is not an earlier WRITE to {cell} in this block")
    c = _const_of(ins, j, ins[j].b)
    rows = [("WRITE_IN_BLOCK", True, f"WRITE at instruction {j}"),
            ("STORED_VALUE_CONSTANT", c is not None, f"the WRITE stored {ins[j].b.name}, which is {_lit_text(c[1])}" if c else f"the WRITE stored {ins[j].b.name}, which is not a CONST in this block")]
    if c is not None:
        rows.append(("NO_INTERVENING_WRITE", j == ws[0], "the WRITE is the latest write to the location" if j == ws[0] else f"the location is written again at instruction {ws[0]}"))
        act = program.active_at(i, ins[i].a.sid)
        rows.append(("STORAGE_ACCESS_ACTIVE", act, "the symbol's scope is active here" if act else "the symbol's scope is not active here; the READ would fault, and replacing it would hide that"))
    return _check(CONST_PROP, m, rows, "the location holds the constant most recently written")


def _copy_source(program, ins, j):
    """If the WRITE at j stored a temp defined (in its block) by a READ of a different symbol, return (def index, that Sym)."""
    d = _def_in_block(ins, j, ins[j].b.name) if isinstance(ins[j].b, ir.Temp) else None
    if d is not None and ins[d].kind == ir.READ and isinstance(ins[d].a, ir.Sym) and _cell(program, ins[d].a) is not None and _cell(program, ins[d].a) != _cell(program, ins[j].a):
        return d, ins[d].a
    return None


def _check_copy_prop(program, i, aux):
    ins = program.instructions
    m = Match(COPY_PROP, i, aux)
    if not (0 <= i < len(ins)) or ins[i].kind != ir.READ or _cell(program, ins[i].a) is None:
        return _na(COPY_PROP, m, "WRITE_IN_BLOCK", "the instruction is not a READ of a bound symbol")
    cell = _cell(program, ins[i].a)
    ws = _writes_to(program, ins, i, cell)
    if not ws:
        return _na(COPY_PROP, m, "WRITE_IN_BLOCK", f"no earlier WRITE to {cell} in this block")
    j = ws[0] if aux < 0 else aux
    m = Match(COPY_PROP, i, j)
    if j not in ws:
        return _na(COPY_PROP, m, "WRITE_IN_BLOCK", f"instruction {j} is not an earlier WRITE to {cell} in this block")
    cp = _copy_source(program, ins, j)
    rows = [("WRITE_IN_BLOCK", True, f"WRITE at instruction {j}"),
            ("STORED_VALUE_IS_COPY", cp is not None, f"the WRITE stored {ins[j].b.name}, read from {cp[1].sid} at instruction {cp[0]}" if cp else f"the WRITE stored {ins[j].b.name}, which was not read from another symbol in this block")]
    if cp is not None:
        d, s1 = cp
        c1 = _cell(program, s1)
        rows.append(("NO_INTERVENING_WRITE", j == ws[0], "the copy is the latest write to its location" if j == ws[0] else f"the copy's location is written again at instruction {ws[0]}"))
        moved = [k for k in range(d + 1, i) if ins[k].kind == ir.WRITE and _cell(program, ins[k].a) == c1]
        rows.append(("ORIGINAL_UNCHANGED", not moved, f"{s1.sid} is not written between the copy and this READ" if not moved else f"{s1.sid}'s location is written at instruction {moved[0]}, after the copy"))
        act = program.active_at(i, s1.sid)
        rows.append(("ORIGINAL_ACTIVE", act, f"{s1.sid}'s scope is active here" if act else f"{s1.sid}'s scope is not active here"))
    return _check(COPY_PROP, m, rows, "the copy still holds the original's value")


def _check_alg(rule, ident_value, both_ops, right_ops):
    def run(program, i, aux):
        ins = program.instructions
        m = Match(rule, i, -1)
        if not (0 <= i < len(ins)) or ins[i].kind != ir.BIN or ins[i].op not in both_ops + right_ops:
            return _na(rule, m, "IDENTITY_OPERAND", "the instruction is not a BIN with a matching operator")
        x = ins[i]
        side = None
        rb = _const_of(ins, i, x.b)
        if rb is not None and rb[1].ty == "int" and rb[1].value == ident_value:
            side = "b"
        elif x.op in both_ops:
            la = _const_of(ins, i, x.a)
            if la is not None and la[1].ty == "int" and la[1].value == ident_value:
                side = "a"
        if side is None:
            return _na(rule, m, "IDENTITY_OPERAND", f"neither operand of `{x.op}` is the constant {ident_value} in an identity position")
        other = x.a if side == "b" else x.b
        ty = temp_type(program, other.name)
        cons = _consumers(ins, x.dest.name)
        end = _block_end(ins, i)
        local = all(i < c < end for c in cons)
        rows = [("IDENTITY_OPERAND", True, f"the {'second' if side == 'b' else 'first'} operand is the constant {ident_value}"),
                ("OTHER_OPERAND_INTEGER", ty == "int", f"{other.name} is an integer" if ty == "int" else f"{other.name} is not known to be an integer (a boolean would fault in `{x.op}`, the rewrite would not)"),
                ("CONSUMERS_LOCAL", local, "every use of the result is later in this block" if local else "the result is used outside this block, where the replacement is not guaranteed to be defined")]
        return _check(rule, m, rows, "the identity applies to a known integer and every use is local")
    return run


_check_add_zero = _check_alg(ALG_ADD_ZERO, 0, ("+",), ("-",))
_check_mul_one = _check_alg(ALG_MUL_ONE, 1, ("*",), ("/",))


def _same_value(program, ins, i, a, b):
    """Do temporaries a and b hold the same value at i? (the same temp, equal constants, or two READs of one unchanged location)"""
    if a.name == b.name:
        return True, f"both operands are {a.name}"
    ca, cb = _const_of(ins, i, a), _const_of(ins, i, b)
    if ca and cb:
        return ca[1].value == cb[1].value and ca[1].ty == cb[1].ty, f"{a.name} and {b.name} are the constants {_lit_text(ca[1])} and {_lit_text(cb[1])}"
    da, db = _def_in_block(ins, i, a.name), _def_in_block(ins, i, b.name)
    if da is not None and db is not None and ins[da].kind == ir.READ and ins[db].kind == ir.READ and _cell(program, ins[da].a) is not None and _cell(program, ins[da].a) == _cell(program, ins[db].a):
        first = min(da, db)
        moved = [k for k in range(first + 1, i) if ins[k].kind == ir.WRITE and _cell(program, ins[k].a) == _cell(program, ins[da].a)]
        return not moved, f"{a.name} and {b.name} are reads of {ins[da].a.sid}" + (" with a write between them" if moved else "")
    return False, f"{a.name} and {b.name} are not known to hold the same value"


def _check_div_self(program, i, aux):
    ins = program.instructions
    m = Match(ALG_DIV_SELF, i, -1)
    if not (0 <= i < len(ins)) or ins[i].kind != ir.BIN or ins[i].op != "/":
        return _na(ALG_DIV_SELF, m, "OPERANDS_EQUAL", "the instruction is not a division")
    x = ins[i]
    eq, why = _same_value(program, ins, i, x.a, x.b)
    rows = [("OPERANDS_EQUAL", eq, why)]
    if eq:
        ty = temp_type(program, x.a.name)
        c = _const_of(ins, i, x.a)
        rows.append(("OPERAND_INTEGER", ty == "int", f"{x.a.name} is an integer" if ty == "int" else f"{x.a.name} is not known to be an integer"))
        nz = c is not None and c[1].ty == "int" and c[1].value != 0
        rows.append(("OPERAND_NONZERO", nz, f"{x.a.name} is the constant {_lit_text(c[1])}" if nz else "the value is not known to be non-zero: at zero the division faults, while the rewrite would give 1"))
    return _check(ALG_DIV_SELF, m, rows, "the operand is a known non-zero integer, so x / x is 1")


def _check_branch(program, i, aux):
    ins = program.instructions
    m = Match(BRANCH_SIMPLIFY, i, -1)
    if not (0 <= i < len(ins)) or ins[i].kind != ir.CJUMP:
        return _na(BRANCH_SIMPLIFY, m, "CONDITION_CONSTANT", "the instruction is not a CJUMP")
    x = ins[i]
    c = _const_of(ins, i, x.a)
    rows = [("CONDITION_CONSTANT", c is not None, f"{x.a.name} is {_lit_text(c[1])}, set by the CONST at instruction {c[0]}" if c else f"{x.a.name} is not defined by a CONST in this block")]
    if c is not None:
        rows.append(("CONDITION_BOOLEAN", c[1].ty == "bool", "the constant is a boolean" if c[1].ty == "bool" else "the constant is an integer: the CJUMP would fault, and a JUMP would hide that"))
        labs = [n.a.name for n in ins if n.kind == ir.LABEL and isinstance(n.a, ir.Lab)]
        ok = all(isinstance(t, ir.Lab) and labs.count(t.name) == 1 for t in (x.b, x.c))
        rows.append(("TARGETS_DEFINED", ok, "both targets name exactly one label" if ok else "a target names no label, or more than one"))
    return _check(BRANCH_SIMPLIFY, m, rows, "the condition is a known boolean and both targets exist")


def _block_at(program, i):
    cfg = _cfg(tuple(program.instructions))
    return next((b for b in cfg.blocks if b.start == i), None), cfg


def _check_unreachable(program, i, aux):
    ins = program.instructions
    m = Match(UNREACHABLE_BLOCK, i, -1)
    b, cfg = _block_at(program, i)
    if b is None:
        return _na(UNREACHABLE_BLOCK, m, "NOT_ENTRY", f"instruction {i} does not start a basic block")
    if b.id == cfg.entry:
        return _na(UNREACHABLE_BLOCK, m, "NOT_ENTRY", "this is the entry block")
    rng = set(b.indices)
    labels = {ins[k].a.name for k in rng if ins[k].kind == ir.LABEL and isinstance(ins[k].a, ir.Lab)}
    refs = [k for k, x in enumerate(ins) if k not in rng and any(isinstance(t, ir.Lab) and t.name in labels for t in x.labels_referenced())]
    defs = {ins[k].defines().name for k in rng if isinstance(ins[k].defines(), ir.Temp)}
    outside = [k for k, x in enumerate(ins) if k not in rng and any(isinstance(u, ir.Temp) and u.name in defs for u in x.uses())]
    unreach = b.id not in cfg.reachable
    rows = [("NOT_ENTRY", True, f"{b.id} is not the entry block"),
            ("STATICALLY_UNREACHABLE", unreach, f"no path of control-flow edges reaches {b.id}" if unreach else f"{b.id} is reachable from the entry along the control-flow edges"),
            ("NO_LABEL_REFERENCES", not refs, "no instruction names a label inside the block" if not refs else f"the instruction at {refs[0]} names a label inside the block"),
            ("NO_OUTSIDE_TEMP_USE", not outside, "nothing outside the block uses its temporaries" if not outside else f"the instruction at {outside[0]} uses a temporary defined inside the block")]
    return _check(UNREACHABLE_BLOCK, m, rows, "the block can never execute and nothing refers to it")


def _check_jump_cleanup(program, i, aux):
    ins = program.instructions
    m = Match(JUMP_CLEANUP, i, -1)
    if not (0 <= i < len(ins)) or ins[i].kind != ir.JUMP or not isinstance(ins[i].a, ir.Lab):
        return _na(JUMP_CLEANUP, m, "IS_JUMP", "the instruction is not a JUMP to a label")
    k = i + 1
    follows = False
    while k < len(ins) and ins[k].kind == ir.LABEL:
        if ins[k].a.name == ins[i].a.name:
            follows = True
        k += 1
    return _check(JUMP_CLEANUP, m, [("IS_JUMP", True, ""), ("TARGET_FOLLOWS", follows, "only labels lie between the JUMP and its target" if follows else "code lies between the JUMP and its target: deleting the JUMP would run it")],
                  "the jump goes to the next position anyway")


def _check_unused_label(program, i, aux):
    ins = program.instructions
    m = Match(UNUSED_LABEL, i, -1)
    if not (0 <= i < len(ins)) or ins[i].kind != ir.LABEL or not isinstance(ins[i].a, ir.Lab):
        return _na(UNUSED_LABEL, m, "IS_LABEL", "the instruction is not a LABEL")
    refs = [k for k, x in enumerate(ins) if any(isinstance(t, ir.Lab) and t.name == ins[i].a.name for t in x.labels_referenced())]
    return _check(UNUSED_LABEL, m, [("IS_LABEL", True, ""), ("LABEL_UNREFERENCED", not refs, "no jump names it" if not refs else f"the instruction at {refs[0]} jumps to it")], "nothing jumps to this label")


_CHECKERS = {CONST_FOLD: _check_const_fold, CONST_PROP: _check_const_prop, COPY_PROP: _check_copy_prop, ALG_ADD_ZERO: _check_add_zero, ALG_MUL_ONE: _check_mul_one, ALG_DIV_SELF: _check_div_self,
             BRANCH_SIMPLIFY: _check_branch, UNREACHABLE_BLOCK: _check_unreachable, JUMP_CLEANUP: _check_jump_cleanup, UNUSED_LABEL: _check_unused_label}


def check_at(program: ExecutionProgram, rule: str, index: int, aux: int = -1) -> Check:
    return _CHECKERS[rule](program, index, aux)


# ------------------------------------------------------------------------------------------------ enumeration
def _anchors(program: ExecutionProgram, rule: str) -> list[tuple[int, int]]:
    ins = program.instructions
    if rule == UNREACHABLE_BLOCK:
        return [(b.start, -1) for b in _cfg(tuple(ins)).blocks]
    kinds = {CONST_FOLD: (ir.BIN, ir.UN), CONST_PROP: (ir.READ,), COPY_PROP: (ir.READ,), ALG_ADD_ZERO: (ir.BIN,), ALG_MUL_ONE: (ir.BIN,), ALG_DIV_SELF: (ir.BIN,), BRANCH_SIMPLIFY: (ir.CJUMP,),
             JUMP_CLEANUP: (ir.JUMP,), UNUSED_LABEL: (ir.LABEL,)}[rule]
    out: list[tuple[int, int]] = []
    for i, x in enumerate(ins):
        if x.kind not in kinds:
            continue
        if rule in (CONST_PROP, COPY_PROP):
            cell = _cell(program, x.a)
            out += [(i, j) for j in (_writes_to(program, ins, i, cell) if cell is not None else [])]
        else:
            out.append((i, -1))
    return out


def find(program: ExecutionProgram, rules=RULES) -> tuple[Check, ...]:
    """Every pattern match (SAFE or UNSAFE), ordered by anchor instruction, then rule order, then supporting write."""
    out: list[Check] = []
    for rule in rules:
        for i, aux in _anchors(program, rule):
            c = check_at(program, rule, i, aux)
            if c.classification != NOT_APPLICABLE:
                out.append(c)
    return tuple(sorted(out, key=lambda c: (c.match.index, RULES.index(c.match.rule_id), c.match.aux)))


# ------------------------------------------------------------------------------------------------ the rewrites
def _subst_use(x: ir.Instr, old: str, new: str) -> ir.Instr:
    def sw(o):
        return ir.Temp(new) if isinstance(o, ir.Temp) and o.name == old else o
    if x.kind == ir.WRITE:
        return ir.Instr(x.kind, x.dest, x.a, sw(x.b), x.c, x.op, None)
    if x.kind == ir.BIN:
        return ir.Instr(x.kind, x.dest, sw(x.a), sw(x.b), x.c, x.op, None)
    if x.kind in (ir.UN, ir.PRINT, ir.CJUMP):
        return ir.Instr(x.kind, x.dest, sw(x.a), x.b, x.c, x.op, None)
    return x


def _finish(program, match, repl: dict, dele: set, drop_candidates, summary: str) -> Transform:
    ins = list(program.instructions)
    for k, v in repl.items():
        ins[k] = v
    dele = set(dele)
    for c in drop_candidates:
        if c in dele or ins[c].kind != ir.CONST:
            continue
        name = ins[c].dest.name
        if not _consumers(ins, name, skip=dele | {c}):
            dele.add(c)
    keep = [n for n in range(len(ins)) if n not in dele]
    sc = program.scope_of_instr
    new_scopes = tuple(sc[n] for n in keep) if sc else ()
    before = tuple(program.instructions[n].text() for n in sorted(set(repl) | dele))
    after = tuple(ins[n].text() for n in sorted(repl) if n not in dele)
    return Transform(match, tuple(ins[n] for n in keep), new_scopes, tuple(sorted(repl)), tuple(sorted(dele)), before, after, summary)


def operand_defs(program: ExecutionProgram, index: int) -> tuple[int, ...]:
    """Indices of the CONST instructions that define the (constant) operand temporaries of the BIN / UN at `index` (empty when an operand is not a compile-time constant)."""
    ins = program.instructions
    if not (0 <= index < len(ins)) or ins[index].kind not in (ir.BIN, ir.UN):
        return ()
    got = [_const_of(ins, index, o) for o in ((ins[index].a, ins[index].b) if ins[index].kind == ir.BIN else (ins[index].a,))]
    return tuple(g[0] for g in got) if all(g is not None for g in got) else ()


def rewrite(program: ExecutionProgram, match: Match, repl: dict, dele: set, drop_candidates, summary: str) -> Transform:
    """Build a Transform from an explicit edit (replacements by index, deletions, CONSTs to drop when unused). Used by the rules and by the wrong-optimizer injectors."""
    return _finish(program, match, repl, dele, drop_candidates, summary)


def apply(program: ExecutionProgram, match: Match) -> Transform | None:
    """The rewrite for `match` (None when the pattern is absent, so there is nothing to rewrite). Safety is NOT checked here."""
    c = check_at(program, match.rule_id, match.index, match.aux)
    if c.classification == NOT_APPLICABLE:
        return None
    m = c.match
    ins = program.instructions
    i, r = m.index, m.rule_id
    x = ins[i]
    if r == CONST_FOLD:
        a = _const_of(ins, i, x.a)
        b = _const_of(ins, i, x.b) if x.kind == ir.BIN else None
        try:
            v = sem.apply_binary(x.op, a[1].value, b[1].value) if x.kind == ir.BIN else sem.apply_unary(x.op, a[1].value)
        except sem.RuntimeFault:
            v = 0                                   # an unsafe fold of a faulting operation (built on purpose): the fault is replaced by a wrong constant
        return _finish(program, m, {i: ir.const(x.dest.name, v)}, set(), [a[0]] + ([b[0]] if b else []), f"replace `{x.text()}` with a CONST holding its result")
    if r == CONST_PROP:
        c0 = _const_of(ins, m.aux, ins[m.aux].b)
        return _finish(program, m, {i: ir.const(x.dest.name, c0[1].value)}, set(), [], f"replace `{x.text()}` with a CONST of the value the WRITE at {m.aux} stored")
    if r == COPY_PROP:
        _, s1 = _copy_source(program, ins, m.aux)
        return _finish(program, m, {i: ir.read(x.dest.name, s1.sid)}, set(), [], f"READ {s1.sid} instead of the copy")
    if r in (ALG_ADD_ZERO, ALG_MUL_ONE):
        ident = 0 if r == ALG_ADD_ZERO else 1
        rb = _const_of(ins, i, x.b)
        right = rb is not None and rb[1].ty == "int" and rb[1].value == ident
        other, idc = (x.a, rb) if right else (x.b, _const_of(ins, i, x.a))
        new = {n: _subst_use(ins[n], x.dest.name, other.name) for n in _consumers(ins, x.dest.name)}
        return _finish(program, m, new, {i}, [idc[0]], f"delete `{x.text()}`: its uses take {other.name} directly")
    if r == ALG_DIV_SELF:
        return _finish(program, m, {i: ir.const(x.dest.name, 1)}, set(), [], f"replace `{x.text()}` with CONST 1")
    if r == BRANCH_SIMPLIFY:
        cv = _const_of(ins, i, x.a)
        target = x.b if cv[1].value else x.c
        return _finish(program, m, {i: ir.jump(target.name)}, set(), [cv[0]], f"replace the CJUMP with a JUMP to {target.name}")
    if r == UNREACHABLE_BLOCK:
        b, _ = _block_at(program, i)
        return _finish(program, m, {}, set(b.indices), [], f"delete the {len(b.indices)} instruction(s) of block {b.id}")
    if r == JUMP_CLEANUP:
        return _finish(program, m, {}, {i}, [], "delete the JUMP")
    return _finish(program, m, {}, {i}, [], "delete the LABEL")


def rewritten_program(program: ExecutionProgram, t: Transform) -> ExecutionProgram:
    """The program after a transform: the new instructions and scopes, the SAME storage binding."""
    return replace(program, instructions=t.instructions, scope_of_instr=t.scopes)
