"""Definitions, uses and the program graph the analyses run over (Arc 13). ONE extraction, used by every analysis, visual, mission and Sandbox tool; nothing re-derives a definition or a use.

The graph is the frozen Arc 9 control-flow graph of the program's ForgeIR (the same one Arc 11 reads); variable identities are the semantic symbol ids of Arc 10 (never spellings) plus, when asked
for, the temporaries of the IR. The per-instruction rule (the contract in `cc_arc13_model`):

    CONST t, v   defines t          READ t, S   defines t, uses S          WRITE S, t   defines S, uses t
    BIN t, a, op, b   defines t, uses a and b          UN t, op, a   defines t, uses a
    PRINT a   uses a          CJUMP c, L1, L2   uses c          LABEL / JUMP   neither
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from functools import lru_cache

from components.compiler_construction import cc_arc9_cfg_model as cfgm
from components.compiler_construction import cc_arc9_ir_model as ir
from components.compiler_construction import cc_arc11_model as MD11
from components.compiler_construction import cc_arc11_program as PR
from components.compiler_construction.cc_arc11_model import ExecutionProgram
from components.compiler_construction.cc_arc13_model import VARS_ALL, VARS_SYMBOLS, Definition, Use, Variable


def _h(*parts) -> str:
    h = hashlib.sha1()
    for p in parts:
        h.update(("|" + str(p)).encode("utf-8"))
    return h.hexdigest()[:12]


# ---------------------------------------------------------------------------------------------------- the program graph
@dataclass(frozen=True)
class Graph:
    cfg: cfgm.CFG
    blocks: tuple[str, ...]
    ranges: tuple[tuple[str, int, int], ...]                      # (block id, first instruction, one past the last)
    preds: tuple[tuple[str, tuple[str, ...]], ...]
    succs: tuple[tuple[str, tuple[str, ...]], ...]
    reachable: frozenset[str]
    fp: str                                                        # the control-flow graph's fingerprint

    def pred(self, b: str) -> tuple[str, ...]:
        return dict(self.preds)[b]

    def succ(self, b: str) -> tuple[str, ...]:
        return dict(self.succs)[b]

    def span(self, b: str) -> range:
        s, e = next((s, e) for bid, s, e in self.ranges if bid == b)
        return range(s, e)

    def block_of(self, i: int) -> str:
        return self.cfg.block_of[i]

    @property
    def unreachable(self) -> tuple[str, ...]:
        return tuple(b for b in self.blocks if b not in self.reachable)

    @property
    def exits(self) -> tuple[str, ...]:
        return tuple(b for b in self.blocks if not self.succ(b))


@lru_cache(maxsize=512)
def graph_of(program: ExecutionProgram) -> Graph:
    cfg = cfgm.build_cfg(ir.IRUnit(tuple(program.instructions)))
    ids = tuple(b.id for b in cfg.blocks)
    order = {b: n for n, b in enumerate(ids)}
    succ = {b: sorted({e.dst for e in cfg.edges if e.src == b}, key=order.get) for b in ids}
    pred = {b: sorted({e.src for e in cfg.edges if e.dst == b}, key=order.get) for b in ids}
    ranges = tuple((b.id, b.start, b.end) for b in cfg.blocks)
    fp = _h("CFG", *[f"{b}:{s}-{e}" for b, s, e in ranges], *sorted(f"{x.src}>{x.dst}:{x.kind}" for x in cfg.edges))
    return Graph(cfg, ids, ranges, tuple((b, tuple(pred[b])) for b in ids), tuple((b, tuple(succ[b])) for b in ids), frozenset(cfg.reachable), fp)


# ---------------------------------------------------------------------------------------------------- names (source spellings, for display only)
@lru_cache(maxsize=256)
def _names(source: str) -> tuple[tuple[str, str], ...]:
    p = PR.prepare(source)
    return tuple((s.sid, s.name) for s in p.runtime.input.symbols) if p.ready and p.runtime is not None else ()


def names_of(program: ExecutionProgram) -> dict[str, str]:
    return dict(_names(program.source)) if program.source else {}


# ---------------------------------------------------------------------------------------------------- per-instruction effects
def raw_effects(ins: ir.Instr) -> tuple[tuple[str, str] | None, tuple[tuple[str, str], ...]]:
    """(the variable the instruction defines, the variables it uses), each as (kind, id) with kind 'symbol' or 'temp'; distinct uses only, in operand order."""
    k = ins.kind
    d: tuple[str, str] | None = None
    uses: list[tuple[str, str]] = []

    def T(o):
        return ("temp", o.name) if isinstance(o, ir.Temp) else None

    if k in (ir.CONST, ir.READ, ir.BIN, ir.UN) and isinstance(ins.dest, ir.Temp):
        d = ("temp", ins.dest.name)
    if k == ir.WRITE and isinstance(ins.a, ir.Sym):
        d = ("symbol", ins.a.sid)
    if k == ir.READ and isinstance(ins.a, ir.Sym):
        uses.append(("symbol", ins.a.sid))
    for o in ((ins.b,) if k == ir.WRITE else (ins.a, ins.b) if k == ir.BIN else (ins.a,) if k in (ir.UN, ir.PRINT, ir.CJUMP) else ()):
        t = T(o)
        if t is not None and t not in uses:
            uses.append(t)
    return d, tuple(uses)


def side_effects(ins: ir.Instr) -> dict[str, object]:
    """What the instruction does besides computing a value, from the machine's own table of instruction effects (Arc 11): does it write storage, print, can it fault, how does it move the pc."""
    fx = MD11.INSTRUCTION_EFFECTS[ins.kind]
    return {"writes_storage": "location written" in fx["storage"], "prints": fx["output"] != "none", "can_fault": fx["faults"] != "none", "control": fx["control"], "faults": fx["faults"]}


# ---------------------------------------------------------------------------------------------------- def / use tables
@dataclass(frozen=True)
class DefUse:
    vars: tuple[Variable, ...]
    defs: tuple[Definition, ...]
    uses: tuple[Use, ...]
    instr_def: tuple[str | None, ...]                              # per instruction: the id of the definition it creates (None when it defines nothing tracked)
    instr_use_vars: tuple[tuple[str, ...], ...]                    # per instruction: the tracked variables it uses
    instr_use_ids: tuple[tuple[str, ...], ...]
    policy: str

    def var(self, vid: str) -> Variable:
        return next(v for v in self.vars if v.vid == vid)

    def definition(self, did: str) -> Definition:
        return next(d for d in self.defs if d.did == did)

    def defs_of(self, vid: str) -> tuple[Definition, ...]:
        return tuple(d for d in self.defs if d.var == vid)

    def def_at(self, i: int) -> Definition | None:
        d = self.instr_def[i]
        return self.definition(d) if d is not None else None

    def label(self, vid: str) -> str:
        return self.var(vid).label

    def def_label(self, did: str) -> str:
        d = self.definition(did)
        return f"{did}: {self.var(d.var).name} ← instruction {d.instr} ({d.block})"

    def tracked(self, kind: str, vid: str) -> bool:
        return self.policy == VARS_ALL or kind == "symbol"


@lru_cache(maxsize=512)
def extract(program: ExecutionProgram, vars_policy: str = VARS_SYMBOLS) -> DefUse:
    assert vars_policy in (VARS_SYMBOLS, VARS_ALL), vars_policy
    g = graph_of(program)
    names = names_of(program)
    variables: dict[str, Variable] = {}
    defs: list[Definition] = []
    uses: list[Use] = []
    instr_def: list[str | None] = []
    instr_use_vars: list[tuple[str, ...]] = []
    instr_use_ids: list[tuple[str, ...]] = []
    for i, ins in enumerate(program.instructions):
        block = g.block_of(i)
        d, us = raw_effects(ins)
        tracked_uses = [u for u in us if vars_policy == VARS_ALL or u[0] == "symbol"]
        ids = []
        for kind, vid in tracked_uses:
            variables.setdefault(vid, Variable(vid, kind, names.get(vid, vid)))
            uid = f"U{len(uses) + 1}"
            uses.append(Use(uid, vid, i, block))
            ids.append(uid)
        did = None
        if d is not None and (vars_policy == VARS_ALL or d[0] == "symbol"):
            variables.setdefault(d[1], Variable(d[1], d[0], names.get(d[1], d[1])))
            did = f"D{len(defs) + 1}"
            defs.append(Definition(did, d[1], i, block))
        instr_def.append(did)
        instr_use_vars.append(tuple(v for _, v in tracked_uses))
        instr_use_ids.append(tuple(ids))
    # a bound symbol that no instruction touches is still a program variable (its final value is observable)
    for sid, _ in program.symbol_cells:
        variables.setdefault(sid, Variable(sid, "symbol", names.get(sid, sid)))
    order = sorted(variables.values(), key=lambda v: (v.kind != "symbol", int("".join(c for c in v.vid if c.isdigit()) or 0), v.vid))
    return DefUse(tuple(order), tuple(defs), tuple(uses), tuple(instr_def), tuple(instr_use_vars), tuple(instr_use_ids), vars_policy)


def program_fp(program: ExecutionProgram) -> str:
    return PR.ir_fingerprint(program.instructions)
