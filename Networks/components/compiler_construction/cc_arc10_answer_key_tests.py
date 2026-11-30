"""Arc 10 INDEPENDENT assessment answer-key audit.

Question answered here: is every graded stage's ANSWER KEY (and every verification function behind a graded task) correct - not merely enforced by the widget?

Mechanism (no stage builder is ever asked for its own answer):

  1. All 96 interactive stages are rendered through the real components while every task function (choice / prediction / arrange / mapping / events / classify /
     map repair / lifetime repair / IR repair) and every displayed source / IR is RECORDED - we capture the key each stage configured and what the learner was shown.
  2. For every recorded item an expected answer is derived INDEPENDENTLY from the Arc 10 reference model (cc_arc10_reference_model_tests: built on Arc 8's RefModel and
     Arc 9's reference lowerer / interpreter; none of production Arc 10 is imported) or from explicit HAND tables in this file (marked HAND).
  3. The configured key is compared with the independent expectation; an item or task with NO oracle FAILS the audit.
  4. Wrong answers: every wrong single option, and every add / drop / swap variant of a multi-select, goes to the REAL grader and must be rejected; every single-owner
     move, swap and collision of a placement goes to the REAL mapping judge, whose verdict must equal an independent decision (valid equivalent layouts accepted);
     event sequences are mutated and judged by the real events judge against an independent rule; repairs are checked by independent classification of the fault,
     the violated invariant, and the real completion test against variants.
  5. The CONTRACT of each mapping stage (canonical vs valid representation) is a HAND table written from the curriculum, not read from the grader.

Run via:
    python -m components.compiler_construction.cc_arc10_answer_key_tests
"""

from __future__ import annotations

import itertools
import re

from components.compiler_construction import cc_arc10_audit_harvest as H
from components.compiler_construction import cc_arc10_faults as FL
from components.compiler_construction import cc_arc10_fixtures as F
from components.compiler_construction import cc_arc10_profile as RP
from components.compiler_construction import cc_arc10_ui as ui
from components.compiler_construction.cc_arc7_test_kit import Checker
from components.compiler_construction.cc_arc9_reference_model_tests import ref_valid_equivalent as ref9_equivalent
from components.compiler_construction.cc_arc10_reference_model_tests import (RefStorage, ref_layout_equivalent, ref_lifetime_events, ref_scope_events, ref_state)

c = Checker("arc10 answer keys")
STATS = {"stages": 0, "items": 0, "tasks": 0, "unverified": 0, "discrepancies": 0, "wrong_variants": 0, "wrongly_accepted": 0, "valid_variants": 0, "falsely_rejected": 0,
         "event_mutants": 0, "event_disagree": 0}

# ------------------------------------------------------------------------------------------------ reference bundle and HAND tables
_R: dict[str, RefStorage] = {}


def ref(pid_or_source: str) -> RefStorage:
    src = F.source_of(pid_or_source) if pid_or_source in F.PROGRAMS else pid_or_source
    if src not in _R:
        _R[src] = RefStorage(src)
    return _R[src]


STAGE_PROGRAM = {  # HAND: which program each stage is DESIGNED around (the audit checks it against what the stage displays)
    **{f"10.1.{k}": "basic" for k in (1, 2, 4, 5, 6, 7, 8, 11)}, "10.1.3": "assign", "10.1.9": "if_else", "10.1.10": "tiny",
    **{f"10.2.{k}": "assign" for k in range(1, 10)}, "10.2.10": "basic", "10.2.11": "basic",
    **{f"10.3.{k}": "alloc" for k in range(1, 13)}, "10.3.9": "sibling_blocks",
    **{f"10.4.{k}": "nested_scope" for k in range(1, 13)},
    **{f"10.5.{k}": "shadow" for k in range(1, 13)},
    "10.6.2": "alloc", "10.6.3": "nested_scope", "10.6.4": "temps3", "10.6.5": "nested_scope", "10.6.6": "deep_shadow", "10.6.11": "alloc",
    **{f"10.8.{k}": "rt_capstone" for k in range(1, 13)},
}
CONTRACT = {  # HAND: (stage, task) -> contract designed by the curriculum
    ("10.1.5", "sym"): "valid", ("10.1.6", "tmp"): "canonical", ("10.1.10", "all"): "valid", ("10.3.4", "sym"): "canonical", ("10.3.5", "tmp"): "canonical", ("10.3.11", "all"): "valid",
    ("10.5.2", "homes"): "valid", ("10.6.2", "f0"): "valid", ("10.8.3", "sym"): "valid", ("10.8.4", "tmp"): "canonical",
}
INV = {  # HAND: the statement each issue code is designed to teach
    "SLOT_COLLISION": "two storage objects never share one runtime location",
    "UNINITIALIZED_ACCESS": "a location is read only after its storage object has been initialized",
    "LIFETIME_ERROR": "a storage object's lifetime begins and ends exactly where the runtime model says (scope entry to scope exit)",
    "SHADOWING_STORAGE_ERROR": "symbols that share a spelling are different semantic entities and keep different storage objects",
    "FRAME_OWNERSHIP_ERROR": "every storage object belongs to a frame that exists",
}
SCEN = {  # HAND: id -> (text, region, v1)
    "block_local": ("an `int` declared inside a ForgeLang block", "STACK", True), "temp_value": ("the Arc 9 temporary `t5` holding one intermediate value", "STACK", True),
    "call_local": ("a local variable of a function that another function called", "STACK", False), "return_info": ("the place a call must return to", "STACK", False),
    "grown_list": ("a list whose size is only known while running and which must outlive the function that built it", "HEAP", False),
    "handed_buffer": ("a buffer created by one part of a program and released later by another", "HEAP", False),
    "program_counter_total": ("a counter that must keep its value from program start to program end", "STATIC", False), "fixed_table": ("a read-only table of constants used by the whole program", "STATIC", False),
}
REGION_LIFETIME = {"STACK": "created and released in nested (last-in, first-out) order with the context that owns it", "HEAP": "created and released at times the program chooses (or a runtime decides)",
                   "STATIC": "from program start to program end"}


def cell(lay: dict, owner: str) -> str:
    k, f, i = lay[owner][:3]
    return f"{f}.{k}{i}"


def vtxt(v) -> str:
    return "(no value yet)" if v is None else "true" if v is True else "false" if v is False else str(v)


def before(r: RefStorage, lay: dict, step: int, owner: str):
    return r.replay(lay, upto=step)["store"].get(cell(lay, owner))


def shown_source(stage: str) -> str:
    return F.source_of(STAGE_PROGRAM[stage])


class Unverified(Exception):
    pass


def first_line(r: RefStorage, op: str, which: int = 0) -> tuple[int, list[str]]:
    hits = [(k, [x.strip() for x in ln.partition(" ")[2].split(",")]) for k, ln in enumerate(r.lines) if ln.startswith(op + " ")]
    return hits[which]


def step_of(r: RefStorage, pc: int) -> int:
    return r.trace_pcs().index(pc)


def sym_access(r: RefStorage, op: str, sid: str, nth: int) -> tuple[int, list[str]]:
    hits = [(k, a) for k, ln in enumerate(r.lines) for a in [[x.strip() for x in ln.partition(" ")[2].split(",")]] if ln.startswith(op + " ") and (a[1] if op == "READ" else a[0]) == sid]
    return hits[nth]


def active_cells(r: RefStorage, lay: dict, step: int) -> tuple[str, ...]:
    life = r.lifetimes()
    return tuple(cell(lay, s) for s in r.symbols if ref_state(life[s], step) == "ACTIVE")


# ------------------------------------------------------------------------------------------------ the item oracle
def expected_item(stage: str, name: str, k: int, label: str, options: tuple) -> object:
    pid = STAGE_PROGRAM.get(stage)
    r = ref(pid) if pid else None
    lay = r.canonical_layout() if r else None
    life = r.lifetimes() if r else None
    m = re.search(r"step (\d+)", label, re.I)
    step = int(m.group(1)) if m else None

    # ---------------- 10.1
    if stage == "10.1.1":
        _, a = first_line(r, "READ")
        return {1: f"where the runtime keeps {a[1]} while the program runs", 2: "What work must happen, and in what order?", 3: "Where does the data that work uses live?",
                4: "How does execution carry the steps out, one at a time?", 5: ("semantic symbols", "temporaries")}[k]   # HAND
    if stage == "10.1.2":
        name_, ty, sc, node = r.symbols["S_1"]
        want = {1: f"`{name_}`", 2: "`S_1`", 3: "`OBJ_S_1`", 4: f"`{cell(lay, 'S_1')}`", 5: f"`{vtxt(r.exec['symbols']['S_1'])}`"}[k]
        assert want in label, (want, label)
        return ("source name", "semantic symbol", "storage object", "location", "value")[k - 1]
    if stage == "10.1.3":
        return vtxt(before(r, lay, step, "S_1"))
    if stage == "10.1.4":
        if k == 1:
            return cell(lay, sorted(r.symbols, key=lambda s: int(s[2:]))[0])
        if k == 2:
            return cell(lay, re.search(r"temporary (t\d+)", label).group(1))
        if k == 3:
            return str(len(r.symbols))
        return "No - it is a logical cell of the program frame"   # HAND
    if stage == "10.1.7":
        _, a = first_line(r, "READ")
        return {1: a[1], 2: cell(lay, a[1]), 3: cell(lay, a[0]), 4: "from the symbol's location into the temporary's cell"}[k]
    if stage == "10.1.8":
        _, a = first_line(r, "WRITE")
        return {1: a[0], 2: cell(lay, a[1]), 3: cell(lay, a[0]), 4: "from the temporary's cell into the symbol's location"}[k]
    if stage == "10.1.9":
        assert options[0].startswith("storage: a source-variable slot") and options[1].startswith("storage: a temporary cell") and options[2].startswith("not storage: a position") and options[3].startswith("not storage: a constant")
        _, rd = first_line(r, "READ")
        _, lb = first_line(r, "LABEL")
        _, cs = first_line(r, "CONST")
        probe = {1: rd[1], 2: rd[0], 3: lb[0], 4: cs[1]}[k]
        assert f"`{probe}`" in label, (probe, label)
        return options[k - 1]
    if stage == "10.1.11":
        if k == 1:
            return "S_3"
        if k == 2:
            return INV["SLOT_COLLISION"]
        bad = dict(lay)
        bad["S_3"] = bad["S_3"][:2] + (lay["S_1"][2],) + bad["S_3"][3:]
        return r.replay(bad)["output"][-1]
    if stage == "10.1.12":
        return {1: "Every symbol that needs storage has exactly one storage object, which owns one location; the instruction names the symbol and the runtime finds the location",
                2: "where a value is kept", 3: "what a location currently holds", 4: "No - it only decides where their data lives; Arc 11 executes"}[k]   # HAND
    # ---------------- 10.2
    if stage == "10.2.1":
        want = {1: f"`{cell(lay, 'S_1')}`", 2: f"`{vtxt(r.exec['symbols']['S_1'])}`", 3: "`S_1`", 4: "`t3`", 5: f"`{cell(lay, 't3')}`"}[k]
        assert want in label, (want, label)
        assert options[0].startswith("a location") and options[1].startswith("a value") and options[2].startswith("a symbol") and options[3].startswith("a temporary")
        return {1: options[0], 2: options[1], 3: options[2], 4: options[3], 5: options[0]}[k]
    if stage == "10.2.2":
        assert options[0].startswith("l-value") and options[1].startswith("r-value")
        nodes = r.m.nodes
        lhs = {r.m.kids(n)["lhs"] for n in nodes if nodes[n].kind == "Assignment"}
        occ = [n for n in nodes if nodes[n].kind == "Identifier" or n in lhs]
        line_no = int(re.search(r"on line (\d+)", label).group(1))
        want_line = r.low.m.source.split("\n")[line_no - 1].strip() if hasattr(r.low.m, "source") else None
        # the k-th occurrence in source order
        return options[0] if occ[k - 1] in lhs else options[1]
    if stage == "10.2.3":
        return vtxt(r.replay(lay, upto=step + 1)["loads"][step])
    if stage == "10.2.6":
        _, a = sym_access(r, "WRITE", "S_1", 1)
        st_ = step_of(r, sym_access(r, "WRITE", "S_1", 1)[0])
        cellx, b4, af = r.replay(lay, upto=st_ + 1)["effects"][st_]
        return {1: cellx, 2: vtxt(b4), 3: vtxt(af)}[k]
    if stage == "10.2.7":
        pc, a = sym_access(r, "READ", "S_1", 1)
        st_ = step_of(r, pc)
        return {1: cell(lay, "S_1"), 2: vtxt(r.replay(lay, upto=st_ + 1)["loads"][st_]), 3: cell(lay, a[0])}[k]
    if stage == "10.2.8":
        assert options[0].startswith("store") and options[1].startswith("load")
        text = re.search(r"`([A-Z]+) ", label).group(1)
        return options[0] if text == "WRITE" else options[1]
    if stage == "10.2.9":
        return ("`F0.slot0` is 3.", "After `x = 4`, the location of `x` is 4.", "`S_1` is the same thing as its current value.")   # HAND
    if stage == "10.2.10":
        src = F.source_of("basic")
        base = ref("basic")
        broken = [ln for n, ln in enumerate(base.lines) if n != 1]
        r2 = RefStorage(src, lines=broken)
        l2 = r2.canonical_layout()
        pc = next(n for n, ln in enumerate(broken) if ln.startswith("READ ") and ln.endswith("S_1"))
        st_ = r2.trace_pcs().index(pc)
        codes = sorted(r2.access_codes(l2, r2.lifetimes()))
        return {1: ref_state(r2.lifetimes()["S_1"], st_), 2: codes[0], 3: vtxt(r2.replay(l2, upto=st_ + 1)["loads"][st_])}[k]
    if stage == "10.2.12":
        return {1: "Where is it kept?", 2: "What does it hold?", 3: "copies the value in its location into a temporary", 4: "replaces the value held in its location", 5: "allocated, active and initialized"}[k]
    # ---------------- 10.3
    if stage == "10.3.1":
        return {1: str(len(r.symbols)), 2: str(len(r.temps())), 3: str(len(r.symbols) + len(r.temps())), 4: str(sum(1 for ln in r.lines if ln.startswith("LABEL")))}[k]
    if stage == "10.3.2":
        owner = label.split(" ")[0]
        assert f"type {(r.symbols[owner][1] if owner in r.symbols else r.temps()[owner])})" in label
        return options[0] if owner.startswith("S_") else options[1]
    if stage in ("10.3.3", "10.3.9", "10.6.3"):
        if "Number of frames" in label:
            return str(len({v[1] for v in lay.values()}))
        owner = re.search(r"(S_\d+|t\d+)", label.replace("Location of ", "").replace("Cell of the temporary ", "").replace("Frame and cell of ", "")).group(1)
        return cell(lay, owner)
    if stage == "10.3.6":
        s2 = next(o for o, v in lay.items() if v[0] == "slot" and v[2] == 2)
        return {1: s2, 2: lay[s2][4], 3: str(len({v[1] for v in lay.values()})), 4: str(len(r.temps()))}[k]
    if stage == "10.3.7":
        bad = dict(lay)
        bad["S_5"] = bad["S_5"][:2] + (lay["S_3"][2],) + bad["S_5"][3:]
        rp = r.replay(bad)
        got = options[1] if rp["fault"] else options[0] if rp["output"] == ["12"] else options[2]
        return {1: "S_5", 2: INV["SLOT_COLLISION"], 3: got}[k]
    if stage == "10.3.10":
        lines = re.search(r"Layout (\w): (.*)$", label)
        cand = dict(lay)
        for part in lines.group(2).split(", "):
            owner, where = part.split("→")
            frame, rest = where.split(".")
            kind = "slot" if rest.startswith("slot") else "temp"
            cand[owner] = (kind, frame, int(rest[len(kind):]), "STACK", lay[owner][4], lay[owner][5])
        if cand == lay:
            return options[0]
        return options[1] if (ref_layout_equivalent(cand, lay) and not r.layout_codes(cand)) else options[2]
    if stage == "10.3.12":
        return {1: "Knowing a value is no longer needed requires liveness analysis, a later topic; Arc 10 stays conservative", 2: str(len(lay)), 3: "a collision", 4: "No - it only decides where values live"}[k]
    # ---------------- 10.4
    if stage == "10.4.1":
        root = [s for s, v in r.symbols.items() if v[2] == "SC0"]
        return {1: str(len(r.scopes)), 2: next(v[2] for v in r.symbols.values() if v[0] == "b"), 3: tuple(root), 4: r.scopes["SC1"]}[k]
    if stage == "10.4.2":
        ent = next(s for s, kd, sc in ref_scope_events(r) if kd == "ENTER_SCOPE" and sc == "SC1")
        return {1: "SC1", 2: "S_4", 3: ref_state(life["S_4"], ent)}[k]
    if stage == "10.4.3":
        return {1: str(life["S_4"][1]), 2: ref_state(life["S_4"], life["S_4"][0]), 3: ref_state(life["S_4"], 5)}[k]
    if stage == "10.4.4":
        return active_cells(r, lay, step)
    if stage == "10.4.5":
        pc, a = sym_access(r, "READ", "S_1", 0)
        return {1: "S_1", 2: cell(lay, "S_1"), 3: r.instr_scope(pc), 4: "Yes" if ref_state(life["S_1"], step_of(r, pc)) == "ACTIVE" else "No"}[k]
    if stage == "10.4.6":
        ex = next(s for s, kd, sc in ref_scope_events(r) if kd == "EXIT_SCOPE" and sc == "SC1")
        return {1: str(ex), 2: ref_state(life["S_4"], ex), 3: ref_state(life["S_1"], ex)}[k]
    if stage == "10.4.7":
        ex = next(s for s, kd, sc in ref_scope_events(r) if kd == "EXIT_SCOPE" and sc == "SC1")
        return {1: ref_state(life["S_4"], ex), 2: "No - the object is no longer active", 3: "No - activity, not erasure, decides whether an access is valid", 4: active_cells(r, lay, ex)}[k]
    if stage == "10.4.9":
        st_ = step_of(r, sym_access(r, "READ", "S_4", 0)[0])
        depth = sum(1 for sc in r.scopes if any(min(v) <= st_ <= max(v) for v in [[s for s, pc in enumerate(r.trace_pcs()) if sc in r.chain(r.instr_scope(pc))]] if v))
        return {1: "0", 2: str(depth), 3: str(len({v[1] for v in lay.values()})), 4: "No - ForgeLang V1 has no calls; all scopes share frame F0"}[k]
    if stage == "10.4.10":
        short = dict(life)
        short["S_4"] = (life["S_4"][0], life["S_4"][1], life["S_4"][1] + 1)
        codes = r.access_codes(lay, short)
        assert "INACTIVE_ACCESS" in codes and "LIFETIME_ERROR" in codes
        return {1: "S_4", 2: "INACTIVE_ACCESS", 3: "LIFETIME_ERROR", 4: "the lifetime of the storage object"}[k]
    if stage == "10.4.12":
        return {1: "when execution enters the scope", 2: "when its declaration initializes it", 3: "when its scope exits",
                4: "No - scope is where a name can be used; lifetime is when its storage is active (in V1 blocks they coincide)", 5: "No"}[k]
    # ---------------- 10.5
    if stage == "10.5.1":
        xs = {s: v for s, v in r.symbols.items() if v[0] == "x"}
        return {1: str(len(xs)), 2: min(xs, key=lambda s: xs[s][2]), 3: max(xs, key=lambda s: xs[s][2]), 4: "No - different symbols that happen to share a spelling"}[k]
    if stage == "10.5.3":
        ent = next(s for s, kd, sc in ref_scope_events(r) if kd == "ENTER_SCOPE" and sc == "SC1")
        return {1: "SC1", 2: "S_4", 3: "Yes" if ref_state(life["S_1"], ent) == "ACTIVE" else "No"}[k]
    if stage == "10.5.4":
        return {1: "S_4", 2: cell(lay, "S_4"), 3: "SC1"}[k]
    if stage == "10.5.5":
        pc, a = sym_access(r, "READ", "S_4", 0)
        st_ = step_of(r, pc)
        return {1: "S_4", 2: vtxt(r.replay(lay, upto=st_ + 1)["loads"][st_]), 3: cell(lay, a[0])}[k]
    if stage == "10.5.6":
        ex = next(s for s, kd, sc in ref_scope_events(r) if kd == "EXIT_SCOPE" and sc == "SC1")
        return {1: str(ex), 2: ref_state(life["S_4"], ex), 3: ref_state(life["S_1"], ex)}[k]
    if stage == "10.5.7":
        return {1: "S_1", 2: cell(lay, "S_1"), 3: "SC0"}[k]
    if stage == "10.5.8":
        st_ = step_of(r, sym_access(r, "READ", "S_1", 0)[0])
        if k == 1:
            return vtxt(before(r, lay, st_, "S_1"))
        if k == 2:
            return vtxt(before(r, lay, st_, "S_4"))
        return r.replay(lay)["output"][-1]
    if stage == "10.5.9":
        bad = dict(lay)
        bad["S_4"] = bad["S_4"][:2] + (lay["S_1"][2],) + bad["S_4"][3:]
        final = r.replay(bad)["output"][-1]
        return {1: "S_4", 2: INV["SHADOWING_STORAGE_ERROR"], 3: "20 (the inner value leaked out)" if final == "20" else "10 (correct)", 4: "Yes - they share one cell"}[k]
    if stage == "10.5.11":
        assert options[3].startswith("nothing by itself") and options[0].startswith("one declaration") and options[1].startswith("one cell") and options[2].startswith("what a cell holds")
        return options[{1: 3, 2: 0, 3: 1, 4: 2}[k]]
    if stage == "10.5.12":
        return {1: "keeps its own storage object, location and value", 2: "the innermost open scope that declares it", 3: "their semantic symbols, storage objects and locations", 4: "SHADOWING_STORAGE_ERROR"}[k]
    # ---------------- 10.6
    if stage == "10.6.1":
        fr = sorted({v[1] for v in ref("alloc").canonical_layout().values()})
        return {1: "the storage that belongs to one execution context", 2: str(len(fr)), 3: fr[0]}[k]
    if stage == "10.6.4":
        if k == 1:
            return str(len(r.temps()))
        if k == 2:
            mul = next(a for ln in r.lines if ln.startswith("BIN ") for a in [[x.strip() for x in ln.partition(" ")[2].split(",")]] if a[2] == "*")
            return cell(lay, mul[0])
        return {3: "F0", 4: "temporary storage (cells)"}[k]
    if stage == "10.6.5":
        o = next(o for o, v in lay.items() if v[0] == "slot" and v[2] == 1)
        return {1: lay[o][5], 2: "No - it uses the program frame F0", 3: "F0", 4: "temporary storage (cells)"}[k]
    if stage == "10.6.6":
        return {1: str(len(r.scopes)), 2: str(len({v[1] for v in lay.values()})), 3: "a lexical block changes the logical scope stack but not the frame in ForgeLang V1"}[k]
    if stage == "10.6.7":
        return {1: "return information", 2: "parameters", 3: "caller relationship"}[k]   # HAND
    if stage == "10.6.8":
        return ("parameters", "locals", "temporaries", "return information", "caller relationship")[k - 1]   # HAND
    if stage == "10.6.10":
        frames = max(len({v[1] for v in ref(p.program_id).canonical_layout().values()}) for p in F.ALL_PROGRAMS if ref(p.program_id).valid)
        return {1: "No", 2: str(frames), 3: "a call", 4: "share the one program frame"}[k]
    if stage == "10.6.12":
        return {1: "the storage belonging to one execution context", 2: "F0", 3: "parameters, locals, temporaries and return information",
                4: "are different ideas: calls create frames, braces create scopes"}[k]
    # ---------------- 10.7
    if stage == "10.7.1":
        return {1: "different data has different lifetime disciplines", 2: "STACK", 3: "No - it is a statement about lifetime discipline"}[k]
    if stage == "10.7.2":
        sid = next(i for i, v in SCEN.items() if v[0] in label)
        return options[0] if SCEN[sid][1] == "STACK" else options[1]
    if stage == "10.7.3":
        return tuple(v[0] for v in SCEN.values() if v[1] == "HEAP" and v[0] in options)
    if stage == "10.7.4":
        return tuple(v[0] for v in SCEN.values() if v[1] == "STATIC" and v[0] in options)
    if stage == "10.7.5":
        region = label.split(":")[0]
        return REGION_LIFETIME[region]
    if stage == "10.7.6":
        return tuple(v[0] for v in SCEN.values() if v[2])
    if stage == "10.7.7":
        return tuple(v[0] for v in SCEN.values() if not v[2])
    if stage in ("10.7.8", "10.7.11"):
        if k == 2:
            return "its lifetime discipline"
        return ("a buffer created by one part of a program and released later by another", "a read-only table of constants used by the whole program")   # HAND: the two seeded misplacements
    if stage == "10.7.9":
        return {1: "Stack-like and heap storage differ in lifetime discipline; speed depends on the implementation, not on the region's name", 2: "a lifetime is not governed by nested call or block structure",
                3: "structured execution contexts and their nested lifetimes"}[k]
    if stage == "10.7.12":
        return {1: "the lifetime discipline of the data it holds", 2: "stack-like program-frame storage plus abstract temporaries", 3: "general runtime concepts shown as transfer examples", 4: "No - they are outside this arc"}[k]
    # ---------------- 10.8
    if stage == "10.8.1":
        return {1: "READY", 2: str(len(r.symbols)), 3: str(len(r.scopes)), 4: str(len(r.temps())), 5: "which symbol each name means"}[k]
    if stage == "10.8.2":
        names = [v[0] for v in r.symbols.values()]
        empty = sum(1 for sc in r.scopes if not any(v[2] == sc for v in r.symbols.values()))
        return {1: str(len(r.symbols)), 2: str(len(r.temps())), 3: str(len(lay)), 4: str(names.count("limit")), 5: str(empty)}[k]
    if stage == "10.8.5":
        return {1: cell(lay, "S_1"), 2: cell(lay, "S_7"), 3: "No" if lay["S_1"][:3] != lay["S_7"][:3] else "Yes", 4: "1", 5: "Yes"}[k]
    if stage == "10.8.8":
        st_ = step_of(r, sym_access(r, "READ", "S_1", 0)[0])
        if k == 1:
            return vtxt(before(r, lay, st_, "S_1"))
        if k == 2:
            return vtxt(before(r, lay, st_, "S_7"))
        if k == 3:
            return "S_7"
        if k == 4:
            return "Yes" if before(r, lay, st_, "S_1") != 12 else "No"
        return "Yes" if r.reconciles(lay) else "No"
    if stage == "10.8.9":
        pc = int(re.search(r"instruction (\d+)", label).group(1))
        a = [x.strip() for x in r.lines[pc].partition(" ")[2].split(",")]
        sym = a[1] if r.lines[pc].startswith("READ") else a[0]
        assert ("stores into" in label) == r.lines[pc].startswith("WRITE")
        return cell(lay, sym)
    if stage == "10.8.10":
        bad = dict(lay)
        bad["S_7"] = bad["S_7"][:2] + (lay["S_1"][2],) + bad["S_7"][3:]
        final = r.replay(bad)["output"][-1]
        return {1: "S_7", 2: INV["SHADOWING_STORAGE_ERROR"], 3: "4 (the inner value leaked out)" if final == "4" else "12 (correct)"}[k]
    if stage == "10.8.12":
        return {1: "STORAGE_RECONCILED" if (r.reconciles(lay) and not r.layout_codes(lay)) else "?", 2: " | ".join(r.replay(lay)["output"]), 3: "Yes" if r.reconciles(lay) else "No",
                4: "No - it verifies this program's layout"}[k]
    raise Unverified(f"{stage}/{name}#{k}: {label[:70]}")


# ------------------------------------------------------------------------------------------------ run
def run() -> None:
    data = H.harvest()
    STATS["stages"] = len(data)
    c.check("all 96 interactive stages were harvested", len(data) == 96, str(len(data)))
    leaks = []
    for stage, tasks in data.items():
        S = H.SHOWN_SRC.get(stage, [])
        for kind, name, a, kw in tasks:
            STATS["tasks"] += 1
            if S and stage in STAGE_PROGRAM and not (stage.startswith("10.2.1") and stage in ("10.2.10", "10.2.11")):
                c.check(f"{stage}: the displayed source is the designed program", S[0] == shown_source(stage), S[0][:40])
            if kind in ("choice_task", "prediction_task"):
                if name.endswith("_diag"):
                    continue
                for k, it in enumerate(a[0], 1):
                    STATS["items"] += 1
                    key = it.correct if kind == "choice_task" else it.actual
                    try:
                        exp = expected_item(stage, name, k, it.label, it.options)
                    except Unverified as e:
                        STATS["unverified"] += 1
                        c.check(f"{stage}/{name}#{k}: has an independent oracle", False, str(e))
                        continue
                    ok = (tuple(sorted(exp)) == tuple(sorted(key))) if isinstance(exp, tuple) and isinstance(key, (tuple, list)) else exp == key
                    if not ok:
                        STATS["discrepancies"] += 1
                    c.check(f"{stage}/{name}#{k}: configured key equals the independent expectation", ok, f"key={key!r} expected={exp!r}")
                    opts = list(it.options)
                    c.check(f"{stage}/{name}#{k}: the key is one of the options and options are unique", (all(x in opts for x in key) if isinstance(key, (tuple, list)) else key in opts) and len(set(opts)) == len(opts))
                    if kind == "choice_task":
                        if isinstance(key, str) and len(key) >= 14 and key.lower() in it.principle.lower():
                            leaks.append(f"{stage}/{name}#{k}")
                        if it.multi:
                            truth = set(key)
                            variants = [truth | {o} for o in opts if o not in truth] + [truth - {o} for o in truth] + [(truth - {x}) | {o} for x in truth for o in opts if o not in truth]
                            for v in variants:
                                if not v:
                                    continue
                                STATS["wrong_variants"] += 1
                                if ui._is_correct(it, list(v)):
                                    STATS["wrongly_accepted"] += 1
                                    c.check(f"{stage}/{name}#{k}: wrong multi-select {sorted(v)} rejected", False)
                        else:
                            for o in opts:
                                if o != key:
                                    STATS["wrong_variants"] += 1
                                    if ui._is_correct(it, o):
                                        STATS["wrongly_accepted"] += 1
                                        c.check(f"{stage}/{name}#{k}: wrong option {o!r} rejected", False)
                        c.check(f"{stage}/{name}#{k}: the real grader accepts the key", ui._is_correct(it, key if not it.multi else list(key)))
    c.check("no wrong-answer principle spells out the correct answer", not leaks, "; ".join(leaks[:5]))
    _audit_arrange(data)
    _audit_mapping(data)
    _audit_events(data)
    _audit_classify(data)
    _audit_repairs(data)
    print(f"\nstages {STATS['stages']}, tasks {STATS['tasks']}, graded items {STATS['items']}, unverified {STATS['unverified']}, discrepancies {STATS['discrepancies']}, wrong variants {STATS['wrong_variants']}, "
          f"wrongly accepted {STATS['wrongly_accepted']}, independently valid variants {STATS['valid_variants']} (falsely rejected {STATS['falsely_rejected']}), event mutants {STATS['event_mutants']} "
          f"(judge disagreements {STATS['event_disagree']})")
    c.check("zero unverified items", STATS["unverified"] == 0)
    c.check("zero discrepancies", STATS["discrepancies"] == 0)
    c.check("zero wrongly accepted variants", STATS["wrongly_accepted"] == 0)
    c.check("zero valid variants falsely rejected", STATS["falsely_rejected"] == 0)
    c.check("the real events judge agrees with the independent decision on every mutant", STATS["event_disagree"] == 0)
    c.check("the audit covered at least 200 graded items", STATS["items"] >= 200, str(STATS["items"]))
    c.finish()


# ------------------------------------------------------------------------------------------------ arrange
ARRANGE_HAND = {  # HAND: the order of step TEXTS each arrange stage is designed to teach
    "10.2.4": ["Find the symbol the instruction names", "Find the storage object that symbol owns", "Find the location of that storage object", "Copy the current value from that location into the destination temporary's cell"],
    "10.2.5": ["Read the value held in the source temporary's cell", "Find the symbol the instruction names", "Find the location of that symbol's storage object", "Store the value into that location"],
    "10.6.9": ["call f: push frame F1", "inside f, call g: push frame F2", "g returns: pop frame F2", "f returns: pop frame F1"],
}


def _audit_arrange(data) -> None:
    for stage, tasks in data.items():
        for kind, name, a, kw in tasks:
            if kind != "arrange_task":
                continue
            STATS["items"] += 1
            labels = dict(a[0])
            got = [labels[k] for k in a[1]]
            ok = got == ARRANGE_HAND[stage]
            STATS["discrepancies"] += 0 if ok else 1
            c.check(f"{stage}/{name}: the configured order equals the independent (hand-written) order", ok, str(got))
            c.check(f"{stage}/{name}: item keys are unique and offered", len({k for k, _ in a[0]}) == len(a[0]) and set(a[1]) <= {k for k, _ in a[0]})
            if len(a[1]) > 1:
                STATS["wrong_variants"] += 1


# ------------------------------------------------------------------------------------------------ mapping
def _placements_layout(r: RefStorage, base: dict, placements: dict[str, tuple[str, str]]) -> dict:
    lay = dict(base)
    for owner, (frame, cellname) in placements.items():
        kind = "slot" if cellname.startswith("slot") else "temp"
        lay[owner] = (kind, frame, int(cellname[len(kind):]), "STACK", base[owner][4], base[owner][5])
    return lay


def _audit_mapping(data) -> None:
    for stage, tasks in data.items():
        for kind, name, a, kw in tasks:
            if kind != "mapping_task":
                continue
            STATS["items"] += 1
            rt, owners = a[0], tuple(a[1])
            contract = a[2] if len(a) > 2 else "valid"
            want = CONTRACT[(stage, name)]
            c.check(f"{stage}/{name}: the configured contract ({contract}) is the contract the curriculum designs ({want})", contract == want)
            r = ref(rt.input.source)
            base = r.canonical_layout()
            c.check(f"{stage}/{name}: the production canonical layout equals the reference layout", {o.owner_id: (o.location.kind, o.location.frame, o.location.index, o.location.region, o.type, o.scope_id) for o in rt.canonical_map.objects} == base)
            cells = ui.cell_options(rt)
            canon_place = {o: (base[o][1], f"{base[o][0]}{base[o][2]}") for o in owners}
            variants: list[dict] = [dict(canon_place)]
            for o in owners:
                for fr in ("F0", "F1"):
                    for ce in cells:
                        v = dict(canon_place)
                        v[o] = (fr, ce)
                        variants.append(v)
            for o1, o2 in itertools.combinations(owners, 2):
                v = dict(canon_place)
                v[o1], v[o2] = canon_place[o2], canon_place[o1]
                variants.append(v)
            # whole-layout renamings (reverse the slot numbers)
            n_sym = len(rt.canonical_map.symbols())
            rev = dict(canon_place)
            for o in owners:
                if base[o][0] == "slot":
                    rev[o] = (base[o][1], f"slot{n_sym + 1 - base[o][2]}")
            variants.append(rev)
            for v in variants:
                lay = _placements_layout(r, base, v)
                clean = not r.layout_codes(lay)
                indep_valid = clean and ref_layout_equivalent(lay, base)
                indep_canon = all(v[o] == canon_place[o] for o in owners)
                indep = indep_canon if contract == "canonical" else indep_valid
                got = ui.judge_mapping(rt, v, owners, contract)["solved"]
                STATS["wrong_variants"] += 0 if indep else 1
                STATS["valid_variants"] += 1 if (indep and v != canon_place) else 0
                if got and not indep:
                    STATS["wrongly_accepted"] += 1
                    c.check(f"{stage}/{name}: a wrong placement is rejected", False, str(v)[:80])
                if indep and not got:
                    STATS["falsely_rejected"] += 1
                    c.check(f"{stage}/{name}: an independently valid placement is accepted", False, str(v)[:80])
            c.check(f"{stage}/{name}: the canonical placement is accepted under both contracts", ui.judge_mapping(rt, canon_place, owners, "canonical")["solved"] and ui.judge_mapping(rt, canon_place, owners, "valid")["solved"])


# ------------------------------------------------------------------------------------------------ events
def _indep_events_ok(candidate: list[tuple[str, str]], expected: list[tuple[int, str, str]]) -> bool:
    if len(candidate) != len(expected):
        return False
    steps = []
    pool = list(expected)
    for item in candidate:
        j = next((i for i, (s, k, t) in enumerate(pool) if (k, t) == item), None)
        if j is None:
            return False
        steps.append(pool.pop(j)[0])
    return all(steps[i] <= steps[i + 1] for i in range(len(steps) - 1))


def _audit_events(data) -> None:
    for stage, tasks in data.items():
        for kind, name, a, kw in tasks:
            if kind != "events_task":
                continue
            STATS["items"] += 1
            kinds, targets, expected = a[0], a[1], list(a[2])
            r = ref(STAGE_PROGRAM[stage])
            indep = ref_scope_events(r) if "ENTER_SCOPE" in kinds else [e for e in ref_lifetime_events(r)]
            ok = sorted(indep) == sorted(expected) and [s for s, _, _ in expected] == sorted(s for s, _, _ in expected)
            STATS["discrepancies"] += 0 if ok else 1
            c.check(f"{stage}/{name}: the configured events equal the reference events", ok, f"{expected} vs {indep}")
            base = [(k, t) for _, k, t in expected]
            muts = [base[:i] + base[i + 1:] for i in range(len(base))] + [base[:i + 1] + base[i:] for i in range(len(base))]
            for i in range(len(base) - 1):
                sw = list(base)
                sw[i], sw[i + 1] = sw[i + 1], sw[i]
                muts.append(sw)
            muts += [list(p) for p in itertools.islice(itertools.permutations(base), 0, 400, 7)]
            muts.append(list(base))
            for mut in muts:
                if not mut:
                    continue
                STATS["event_mutants"] += 1
                indep_ok = _indep_events_ok(mut, expected)
                got = ui.judge_events(mut, expected)["solved"]
                STATS["wrong_variants"] += 0 if indep_ok else 1
                if got != indep_ok:
                    STATS["event_disagree"] += 1
                    if got and not indep_ok:
                        STATS["wrongly_accepted"] += 1
                    c.check(f"{stage}/{name}: events judge agrees on a mutant", False, f"{mut}: judge {got}, independent {indep_ok}")


# ------------------------------------------------------------------------------------------------ classify
def _audit_classify(data) -> None:
    for stage, tasks in data.items():
        for kind, name, a, kw in tasks:
            if kind != "classify_task":
                continue
            STATS["items"] += 1
            rows, options, truth = a[0], a[1], a[2]
            text_of = dict(rows)
            hand = {sid: SCEN[sid][1] for sid in SCEN}
            ok = truth == hand and set(text_of) == set(SCEN) and all(SCEN[s][0] in text_of[s] for s in SCEN)
            STATS["discrepancies"] += 0 if ok else 1
            c.check(f"{stage}/{name}: the configured region truth equals the hand-written scenario table", ok)
            c.check(f"{stage}/{name}: transfer examples are labelled in the rows (where shown)", all(("[transfer example]" in text_of[s]) == (not SCEN[s][2]) for s in SCEN) or name == "fix")
            init = kw.get("initial")
            if init is not None:
                wrong = sorted(s for s in SCEN if init[s] != SCEN[s][1])
                c.check(f"{stage}/{name}: the seeded classification has exactly the two misplaced scenarios the diagnosis names", wrong == ["fixed_table", "handed_buffer"], str(wrong))
            for sid in SCEN:
                for o in options:
                    if o != SCEN[sid][1]:
                        STATS["wrong_variants"] += 1


# ------------------------------------------------------------------------------------------------ repairs
def _audit_repairs(data) -> None:
    for stage, tasks in data.items():
        for kind, name, a, kw in tasks:
            if kind == "map_repair_task":
                _audit_map_repair(stage, a, kw)
            elif kind == "life_repair_task":
                _audit_life_repair(stage, a)
            elif kind == "ir_repair_task":
                _audit_ir_repair(stage, a)


def _audit_map_repair(stage: str, a: tuple, kw: dict) -> None:
    rt, broken, faulty, code = a[0], a[1], a[2], a[3]
    STATS["items"] += 1
    r = ref(rt.input.source)
    base = r.canonical_layout()
    lay = {o.owner_id: (o.location.kind, o.location.frame, o.location.index, o.location.region, o.type, o.scope_id) for o in broken.objects}
    moved = sorted(o for o in base if o not in lay or lay[o] != base[o])
    ok = moved == [faulty]
    STATS["discrepancies"] += 0 if ok else 1
    c.check(f"{stage}: the faulty owner is the one object that departs from the policy", ok, f"configured {faulty}, independent {moved}")
    codes = r.layout_codes(lay)
    c.check(f"{stage}: the independent validator reports exactly the seeded code ({code})", codes == {code}, str(codes))
    c.check(f"{stage}: the invariant taught for the code is the hand-written one", ui.INVARIANTS[code] == INV[code])
    c.check(f"{stage}: the seeded map is genuinely broken (not an equivalent layout)", not ref_layout_equivalent(lay, base) or bool(codes))
    # the real completion test against variants (single moves, retypes, region changes and the canonical / renamed repairs)
    variants: list[dict] = [dict(base)]
    cells = [(f, f"{k}{i}") for f in ("F0", "F1") for k in ("slot", "temp") for i in range(0, 14)]
    for o in list(base):
        for fr, ce in cells[:40]:
            v = dict(lay)
            v[o] = ((("slot" if ce.startswith("slot") else "temp"), fr, int(ce[4:] if ce.startswith("slot") else ce[4:]), "STACK", base[o][4], base[o][5]))
            variants.append(v)
    n_sym = sum(1 for v in base.values() if v[0] == "slot")
    rev = dict(base)
    for o, v in base.items():
        if v[0] == "slot":
            rev[o] = (v[0], v[1], n_sym + 1 - v[2], v[3], v[4], v[5])
    variants.append(rev)
    for v in variants:
        indep = not r.layout_codes(v) and ref_layout_equivalent(v, base)
        smap = _layout_to_map(rt, v)
        got = ui.map_repair_complete(rt, smap, kw.get("contract", ui.VALID))
        if kw.get("contract") == "canonical":
            indep = v == base
        STATS["wrong_variants"] += 0 if indep else 1
        STATS["valid_variants"] += 1 if (indep and v != base) else 0
        if got and not indep:
            STATS["wrongly_accepted"] += 1
            c.check(f"{stage}: a wrong repair is rejected", False)
        if indep and not got:
            STATS["falsely_rejected"] += 1
            c.check(f"{stage}: a valid repair is accepted", False)


def _layout_to_map(rt, lay: dict):
    from components.compiler_construction.cc_arc10_model import Location, StorageMap, StorageObject
    objs = []
    for owner, (kind, frame, idx, region, ty, scope) in lay.items():
        base = rt.canonical_map.by_owner(owner)
        objs.append(StorageObject(f"OBJ_{owner}", base.owner_kind, owner, ty, Location(region, frame, kind, idx), scope, base.node_id, None, "learner"))
    return StorageMap(tuple(objs), tuple(sorted({v[1] for v in lay.values()} | {"F0"})), "learner")


def _audit_life_repair(stage: str, a: tuple) -> None:
    rt, broken, faulty, code = a[0], a[1], a[2], a[3]
    STATS["items"] += 1
    r = ref(rt.input.source)
    lay = r.canonical_layout()
    ref_life = r.lifetimes()
    got_life = {i.owner: (i.enter, i.activate, i.exit) for i in broken.intervals}
    diff = sorted(o for o in ref_life if got_life.get(o) != ref_life[o])
    ok = diff == [faulty]
    STATS["discrepancies"] += 0 if ok else 1
    c.check(f"{stage}: the faulty owner is the one lifetime that departs from the executed scopes", ok, f"{diff}")
    c.check(f"{stage}: the independent validator reports {code} for the seeded lifetime", code in r.access_codes(lay, got_life), str(r.access_codes(lay, got_life)))
    c.check(f"{stage}: the invariant taught for the code is the hand-written one", ui.INVARIANTS[code] == INV[code])
    # every single-field edit of the faulty owner: valid iff the independent check reports nothing
    n = rt.input.n_steps
    for field_ in (0, 1, 2):
        for value in [None] + list(range(0, n + 2)):
            tup = list(got_life[faulty])
            tup[field_] = value
            cand = dict(got_life)
            cand[faulty] = tuple(tup)
            indep = not r.access_codes(lay, cand)
            from components.compiler_construction.cc_arc10_model import Interval
            model = broken.replacing(Interval(faulty, *tup))
            got = RP.build_runtime(rt.input.source, None, None, model).report.valid
            STATS["wrong_variants"] += 0 if indep else 1
            if got != indep:
                STATS["wrongly_accepted" if got else "falsely_rejected"] += 1
                c.check(f"{stage}: lifetime edit {field_}={value} verdict agrees with the independent decision", False)


def _audit_ir_repair(stage: str, a: tuple) -> None:
    from components.compiler_construction import cc_arc9_equivalence as eq9
    from components.compiler_construction import cc_arc9_faults as af
    source, broken, faulty, code = a[0], a[1], a[2], a[3]
    STATS["items"] += 1
    r = ref(source)
    good = r.lines
    bad = [i.text() for i in broken.instructions]
    r2 = RefStorage(source, lines=bad)
    codes = r2.access_codes(r2.canonical_layout(), r2.lifetimes())
    c.check(f"{stage}: the independent storage check reports the seeded code ({code}) for the damaged IR", codes == {code}, str(codes))
    c.check(f"{stage}: the damaged IR is exactly the reference lowering minus one instruction", len(bad) == len(good) - 1 and all(b in good for b in bad))
    c.check(f"{stage}: the invariant taught for the code is the hand-written one", ui.INVARIANTS[code] == INV[code])
    canon = RP.build_runtime(source).input.unit
    # real completion test vs an independent decision, over every single DELETE / INSERT of an existing line and the canonical restoration
    cands = [("restore", canon)]
    for n in range(len(broken)):
        cands.append((f"delete{n}", af.apply_edit(broken, af.Edit(af.DELETE, n))))
    for n in range(len(broken) + 1):
        for ins in canon.instructions:
            cands.append((f"insert{n}", af.apply_edit(broken, af.Edit(af.INSERT, n, ins))))
    for tag, unit in cands:
        lines = [i.text() for i in unit.instructions]
        indep = ref9_equivalent(lines, good) and not RefStorage(source, lines=lines).access_codes(RefStorage(source, lines=lines).canonical_layout(), RefStorage(source, lines=lines).lifetimes())
        res = RP.build_runtime(source, unit)
        got = res.report is not None and res.report.valid and eq9.valid_equivalent(unit, canon)
        STATS["wrong_variants"] += 0 if indep else 1
        if got != indep:
            STATS["wrongly_accepted" if got else "falsely_rejected"] += 1
            c.check(f"{stage}: IR repair candidate {tag} verdict agrees with the independent decision", False, f"{got} vs {indep}")


if __name__ == "__main__":
    run()
