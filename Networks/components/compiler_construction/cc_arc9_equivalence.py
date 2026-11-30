"""Representation equivalence for LEARNER-built ForgeIR (the production lowering stays single and canonical; this module only grades).

`valid_equivalent(candidate, reference)` is a deliberately CONSERVATIVE test (a false rejection is acceptable, a false acceptance is not). Two instruction
sequences are accepted as the same program iff, after

    * consistently renaming the temporaries the sequence DEFINES,
    * consistently renaming labels, and
    * reordering instructions that provably do not depend on each other,

every instruction has a counterpart with the same kind, operator, literal, symbol and (renamed) operands. "Independent" is decided from explicit hazards, never
from "the output happened to match":

    * temporaries: a use is ordered after its definition (a use of an undefined temporary or a second definition makes the sequence invalid);
    * symbols: a READ sees the number of WRITEs of that symbol before it; WRITEs of one symbol keep their order;
    * observable behaviour: PRINT and division (which can fault) form one ordered chain, and a WRITE may not cross a division;
    * control: LABEL / JUMP / CJUMP are barriers - nothing crosses them, their order and their labels (up to renaming) are fixed;
    * provenance and temporary NAMES carry no meaning here (provenance is metadata attached afterwards by `match_provenance`).

Implementation: each instruction gets a structural node id (value numbering with the hazard counters above folded in); the sequences are equivalent iff the
multisets of node ids are equal. All state is local to the call (no module-level tables).
"""

from __future__ import annotations

from collections import Counter
from dataclasses import replace

from components.compiler_construction import cc_arc9_ir_model as ir

BARRIERS = (ir.LABEL, ir.JUMP, ir.CJUMP)


def _node_ids(instrs, table: dict, externals: frozenset[str]) -> list | None:
    """One structural node id per instruction, or None if the sequence is structurally invalid (undefined / duplicate temp, undefined / duplicate label)."""
    def intern(key):
        return table.setdefault(key, len(table))

    labels_defined = [i.a.name for i in instrs if i.kind == ir.LABEL and isinstance(i.a, ir.Lab)]
    if len(labels_defined) != len(set(labels_defined)):
        return None
    env: dict[str, int] = {}
    labmap: dict[str, int] = {}
    wver: Counter = Counter()
    eff = divs = seg = 0
    out = []

    def lab(op):
        if not isinstance(op, ir.Lab) or op.name not in labels_defined:
            raise ValueError("label")
        return labmap.setdefault(op.name, len(labmap))

    def use(op):
        if not isinstance(op, ir.Temp):
            raise ValueError("operand")
        if op.name in env:
            return env[op.name]
        if op.name in externals:
            return intern(("X", op.name))
        raise ValueError("undefined")

    def define(op, node):
        if not isinstance(op, ir.Temp) or op.name in env:
            raise ValueError("duplicate")
        env[op.name] = node

    try:
        for n, i in enumerate(instrs):
            k = i.kind
            if k == ir.CONST:
                node = intern(("C", seg, i.a.text() if isinstance(i.a, ir.Lit) else None, repr(i.a)))
                define(i.dest, node)
            elif k == ir.READ:
                node = intern(("R", seg, i.a.sid, wver[i.a.sid]))
                define(i.dest, node)
            elif k == ir.WRITE:
                node = intern(("W", seg, i.a.sid, wver[i.a.sid], use(i.b), divs))
                wver[i.a.sid] += 1
            elif k == ir.BIN:
                a, b = use(i.a), use(i.b)
                if i.op == "/":
                    node = intern(("B", seg, i.op, a, b, eff))
                    eff += 1
                    divs += 1
                else:
                    node = intern(("B", seg, i.op, a, b))
                define(i.dest, node)
            elif k == ir.UN:
                node = intern(("U", seg, i.op, use(i.a)))
                define(i.dest, node)
            elif k == ir.PRINT:
                node = intern(("P", seg, use(i.a), eff))
                eff += 1
            elif k == ir.LABEL:
                node = intern(("K", n, k, lab(i.a)))
                seg += 1
            elif k == ir.JUMP:
                node = intern(("K", n, k, lab(i.a)))
                seg += 1
            elif k == ir.CJUMP:
                node = intern(("K", n, k, use(i.a), lab(i.b), lab(i.c)))
                seg += 1
            else:
                return None
            out.append(node)
    except (ValueError, AttributeError):
        return None
    return out


def valid_equivalent(candidate, reference, externals: frozenset[str] = frozenset()) -> bool:
    """True iff `candidate` is a structurally valid ForgeIR sequence that is the same program as `reference` up to the renamings and the dependency-respecting
    reorderings described in the module docstring. `externals` are temporaries both sequences may use without defining (names must then match exactly)."""
    xa = candidate.instructions if isinstance(candidate, ir.IRUnit) else candidate
    xb = reference.instructions if isinstance(reference, ir.IRUnit) else reference
    if len(xa) != len(xb):
        return False
    table: dict = {}
    a = _node_ids(xa, table, frozenset(externals))
    b = _node_ids(xb, table, frozenset(externals))
    return a is not None and b is not None and Counter(a) == Counter(b)


def defined_temps(instrs) -> frozenset[str]:
    return frozenset(i.dest.name for i in instrs if getattr(i, "dest", None) is not None and isinstance(i.dest, ir.Temp))


def external_temps(instrs) -> frozenset[str]:
    """Temporaries a sequence uses but does not define (it receives them from elsewhere in a larger unit)."""
    defined = defined_temps(instrs)
    return frozenset(u.name for i in instrs for u in i.uses() if isinstance(u, ir.Temp)) - defined


def piece_equivalent(candidate, reference) -> bool:
    """For a PIECE of a larger unit: a valid equivalent that defines exactly the temporaries reserved for the piece (so pieces never collide when assembled)."""
    xa = list(candidate.instructions if isinstance(candidate, ir.IRUnit) else candidate)
    xb = list(reference.instructions if isinstance(reference, ir.IRUnit) else reference)
    ext = external_temps(xb)
    return defined_temps(xa) == defined_temps(xb) and valid_equivalent(xa, xb, ext)


def match_provenance(candidate, reference) -> list | None:
    """Attach the reference instructions' provenance to the matching candidate instructions (structural match, not position). The provenance's recorded
    temporary is updated to the candidate's own name. Returns None if the sequences are not equivalent."""
    xa = list(candidate.instructions if isinstance(candidate, ir.IRUnit) else candidate)
    xb = list(reference.instructions if isinstance(reference, ir.IRUnit) else reference)
    table: dict = {}
    a, b = _node_ids(xa, table, frozenset()), _node_ids(xb, table, frozenset())
    if a is None or b is None or Counter(a) != Counter(b):
        return None
    pool: dict[int, list] = {}
    for node, ins in zip(b, xb):
        pool.setdefault(node, []).append(ins)
    out = []
    for node, ins in zip(a, xa):
        ref_ins = pool[node].pop(0)
        prov = ref_ins.prov
        if prov is not None and isinstance(ins.dest, ir.Temp) and prov.temp is not None:
            prov = replace(prov, temp=ins.dest.name)
        out.append(replace(ins, prov=prov))
    return out
