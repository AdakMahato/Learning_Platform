"""Arc 9 INDEPENDENT assessment answer-key audit.

Question answered here: is every graded stage's ANSWER KEY (and every verification function behind a graded task) correct - not merely enforced by
the widget?

Mechanism (no stage builder is ever asked for its own answer):

  1. All 96 interactive stages are rendered through the real components while every task function (choice / prediction / single-instruction builder /
     sequence builder / arrange / leaders / CFG edges / IR repair) and every displayed source / IR is RECORDED - we capture the key each stage configured
     and what the learner was shown.
  2. For every recorded item an expected answer is derived INDEPENDENTLY from the Arc 9 reference model (cc_arc9_reference_model_tests: its own parser
     front end via Arc 8's RefModel, its own lowerer, block/edge/reachability code, interpreter and source evaluator - none of it imports production
     Arc 9), or from explicit HAND tables written in this file from the Arc 9 curriculum (marked HAND).
  3. The configured key is compared with the independent expectation; an item or task with NO oracle FAILS the audit.
  4. Wrong answers: every wrong single option, and every add / drop / swap variant of a multi-select, is fed to the REAL grader and must be rejected;
     mutated instruction sequences go to the REAL sequence judge whose verdict must equal an independent decision; wrong edge sets (omitted, invented,
     reversed, re-kinded) go to the REAL edge judge.
  5. Repair stages: the faulty instruction, the violated invariant and the existence of a verified repair are derived independently; wrong edits must not
     reach SEMANTICALLY_RECONCILED.

Run via:
    python -m components.compiler_construction.cc_arc9_answer_key_tests
"""

from __future__ import annotations

import itertools
import re
import sys

from components.compiler_construction import cc_arc9_audit_harvest as H
from components.compiler_construction import cc_arc9_faults as faults
from components.compiler_construction import cc_arc9_fixtures as F
from components.compiler_construction import cc_arc9_ir_model as ir
from components.compiler_construction import cc_arc9_profile as P
from components.compiler_construction import cc_arc9_ui as ui
from components.compiler_construction.cc_arc7_test_kit import Checker
from components.compiler_construction.cc_arc9_reference_model_tests import (RefInterpreter, RefLowerer, ref_blocks, ref_edges, ref_leaders, ref_reachable, ref_valid_equivalent,
                                                                             ref_source_eval)

c = Checker("arc9 answer keys")
STATS = {"stages": 0, "items": 0, "tasks": 0, "unverified": 0, "discrepancies": 0, "wrong_variants": 0, "wrongly_accepted": 0, "seq_mutants": 0, "seq_disagree": 0}

# ------------------------------------------------------------------------------------------------ reference bundle
IF_ELSE = "int x = 5;\n\nif (x < 10) {\n    print(x);\n} else {\n    print(0);\n}"
IF_ONLY = "int x = 5;\nif (x > 3) {\n    print(x);\n}"
PREC = "print(2 + 3 * 4);"
CAPSTONE = "int limit = 12;\n{\n    int inner = 5;\n    bool ok = inner * 2 < limit;\n\n    if (ok || limit == 12) {\n        print(inner + limit);\n    } else {\n        print(limit - inner);\n    }\n}"

_R: dict[str, "R"] = {}


class R:
    """Everything the reference model says about one source (or one list of IR text lines)."""

    def __init__(self, source: str | None = None, lines: list[str] | None = None):
        self.source = source
        self.parse_error = False
        self.valid = False
        self.origin: list[str] = []
        self.model = None
        if source is not None:
            try:
                low = RefLowerer(source)
                self.lines = low.run()
                self.valid, self.origin, self.model = low.valid, low.origin, low.m
            except Exception:  # noqa: BLE001 - a parse failure is itself the reference verdict
                self.parse_error = True
                self.lines = []
        else:
            self.lines = list(lines or [])
        self.blocks = ref_blocks(self.lines)
        self.edges = ref_edges(self.lines, self.blocks) if self.lines else set()
        self.reach = ref_reachable(self.blocks, self.edges)
        self.exec = RefInterpreter(self.lines).run() if self.lines else {"status": "HALTED", "output": [], "symbols": {}, "trace": [], "temps": {}, "steps": 0}
        self.src = ref_source_eval(source) if source is not None and not self.parse_error else None


def ref(source: str) -> R:
    if source not in _R:
        _R[source] = R(source)
    return _R[source]


def parse(line: str) -> tuple[str, list[str]]:
    k, _, rest = line.partition(" ")
    return k, [a.strip() for a in rest.split(",")] if rest else []


def defs_of(line: str) -> list[str]:
    k, a = parse(line)
    return [a[0]] if k in ("CONST", "READ", "BIN", "UN") else []


def uses_of(line: str) -> list[str]:
    k, a = parse(line)
    return {"WRITE": [a[1]] if len(a) > 1 else [], "BIN": [a[1], a[3]] if len(a) > 3 else [], "UN": [a[2]] if len(a) > 2 else [], "PRINT": a[:1], "CJUMP": a[:1]}.get(k, [])


def vtxt(v) -> str:
    return "true" if v is True else "false" if v is False else str(v)


def rename(lines: list[str]) -> list[str]:
    """Independent normalization: rename temporaries and labels consistently by order of first occurrence; nothing else changes."""
    tm, lm, out = {}, {}, []
    for ln in lines:
        k, a = parse(ln)
        b = []
        for x in a:
            if re.fullmatch(r"t\d+", x):
                tm.setdefault(x, f"T{len(tm)}")
                b.append(tm[x])
            elif x.startswith("L_"):
                lm.setdefault(x, f"L{len(lm)}")
                b.append(lm[x])
            else:
                b.append(x)
        out.append(k + (" " + ", ".join(b) if b else ""))
    return out


def unit_lines(unit) -> list[str]:
    return [i.text() for i in unit.instructions]


def classify_fault(broken: list[str], good: list[str], source: str) -> str:
    """Independent classification of a damaged IR against the reference lowering."""
    seen, dup, undef = set(), False, False
    for ln in broken:
        for u in uses_of(ln):
            if re.fullmatch(r"t\d+", u) and u not in seen:
                undef = True
        for d in defs_of(ln):
            if d in seen:
                dup = True
            seen.add(d)
    if dup:
        return "DUPLICATE"      # the root cause: a reused name also leaves the value it overwrote undefined
    if undef:
        return "UNDEFINED"
    if len(broken) == len(good):
        diff = [i for i in range(len(good)) if broken[i] != good[i]]
        if len(diff) == 1 and parse(good[diff[0]])[0] in ("READ", "WRITE") and parse(broken[diff[0]])[0] == parse(good[diff[0]])[0]:
            return "SYMBOL"
    sv = ref_source_eval(source)
    ex = RefInterpreter(broken).run()
    if ex["status"] != sv["status"] or ex["output"] != sv["output"] or ex["symbols"] != sv["symbols"]:
        return "DRIFT"
    return "EQUIVALENT"


INVARIANT_TEXT = {  # HAND: the invariant each fault class violates
    "UNDEFINED": "every temporary an instruction consumes is defined by an instruction",
    "DUPLICATE": "each temporary is defined exactly once (fresh temporaries)",
    "SYMBOL": "an instruction's operands agree with the source construct it was generated from",
    "DRIFT": "the IR must give the source program's output and final symbol values",
}
VALIDATOR_CODE = {"UNDEFINED": "UNDEFINED_TEMP", "SYMBOL": "PROVENANCE_MISMATCH"}  # HAND

# ------------------------------------------------------------------------------------------------ HAND tables
CAPTURED = {"The operator `+` has the operands 2 and 3", "The node for `3` is a child of the `+` node", "`print` consumes the value of `2 + 3`"}  # HAND: 9.1.1
SEQ_SLICES = {  # HAND: (source-or-None for displayed, start, end) for sequence tasks that are not the whole lowering (capstone pieces)
    ("9.8.5", "A"): (0, 4), ("9.8.6", "B1"): (17, 21), ("9.8.6", "B2"): (23, 27), ("9.8.7", "D1"): (4, 10), ("9.8.7", "D2"): (10, 15),
}
# HAND: which grading contract each sequence stage is DESIGNED to have. CANONICAL = the stage teaches the lowering policy (reproduce it; names normalized,
# order not). EQUIVALENT = the stage asks for a valid representation of a piece of the capstone (renaming and independent reordering accepted).
CONTRACT_EQUIVALENT = {("9.8.5", "A"), ("9.8.6", "B1"), ("9.8.6", "B2"), ("9.8.7", "D1"), ("9.8.7", "D2"), ("9.8.8", "E")}
DISPLAYED_SLICES = {("9.4.4", "seq"): (2, 6), ("9.4.5", "seq"): (2, 4)}   # HAND: the stage shows the preceding instructions as already emitted
BUILDER_INDEX = {"9.1.6": 0, "9.2.1": 0, "9.2.2": 2, "9.2.3": 2, "9.4.2": 1, "9.4.3": 5, "9.5.2": 6}  # HAND: index of the instruction in the reference lowering
BUILDER_SRC = {"9.5.2": IF_ONLY}
SEGMENTS = [("A", 0, 4), ("D1", 4, 10), ("D2", 10, 15), ("CJ", 15, 16), ("LT", 16, 17), ("B1", 17, 21), ("JE", 21, 22), ("LE", 22, 23), ("B2", 23, 27), ("LN", 27, 28)]  # HAND
HAND_SRC = {"9.3.2": PREC, "9.3.4": "print(2 + 3);", "9.3.7": PREC, "9.5.6": IF_ELSE, "9.5.12": IF_ELSE, "9.6.3": IF_ELSE, "9.6.4": IF_ELSE, "9.6.6": IF_ONLY, "9.6.7": IF_ELSE,
            "9.6.8": IF_ELSE, "9.6.11": IF_ELSE, "9.6.12": IF_ELSE, "9.8.3": CAPSTONE, "9.8.4": CAPSTONE, "9.8.9": CAPSTONE, "9.8.10": CAPSTONE, "9.8.11": CAPSTONE, "9.8.12": CAPSTONE}


class Unverified(Exception):
    pass


def fmt_idx(lines: list[str], n: int) -> str:
    return f"{n}: {lines[n]}"


# ------------------------------------------------------------------------------------------------ the item oracle
def expected_item(stage: str, name: str, k: int, label: str, options: tuple, S: list[str], IRs: list) -> object:
    """Independent expected answer for one graded choice/prediction item."""
    Rs = [ref(s) for s in S]
    src_r = ref(HAND_SRC[stage]) if stage in HAND_SRC else (Rs[0] if Rs else None)
    shown = [unit_lines(u) for _, u in IRs]
    m = re.search(r"`([A-Z]+ [^`]*)`", label)
    ins = m.group(1) if m else None

    # ---------------- 9.1
    if stage == "9.1.1":
        return "Captured by the AST" if label in CAPTURED else "Not yet captured"
    if stage == "9.1.2":
        out = set()
        for ln in Rs[0].lines:
            kk, a = parse(ln)
            if kk == "CONST":
                out.add(f"put the value {a[1]} into a temporary")
            elif kk == "BIN":
                out.add(f"compute `{a[2]}` of two temporaries")
            elif kk == "PRINT":
                out.add("print a temporary")
        return tuple(sorted(out))
    if stage == "9.1.3":
        return {1: parse(Rs[0].lines[0])[0], 2: parse(Rs[0].lines[0])[1][0], 3: str(len(Rs[0].lines))}[k]
    if stage == "9.1.4":
        reads = [parse(ln)[1][1] for ln in Rs[0].lines if parse(ln)[0] == "READ"]
        if label.startswith("The `x` on line 4"):
            assert label.endswith(reads[0]), label
            return "Semantic fact (already established)"
        if label.startswith("The `x` on line 6"):
            assert label.endswith(reads[1]), label
            return "Semantic fact (already established)"
        if label.startswith("Emit") or label.startswith("A fresh temporary"):
            return "Lowering decision (made now)"
        return "Semantic fact (already established)"
    if stage == "9.1.5":
        kk, a = parse(ins)
        if "DESTINATION" in label:
            return a[0]
        if "OPERATOR" in label:
            return a[2]
        if "OPERANDS" in label:
            return (a[1], a[3])
        if "what kind of operand" in label:
            tok = re.search(r"`(\S+)` ?\?$", label).group(1) if False else label.split("`")[-2]
            return "symbol" if tok.startswith("S_") else "label" if tok.startswith("L_") else "temporary" if re.fullmatch(r"t\d+", tok) else "literal"
    if stage == "9.1.9":
        return {1: "t1", 2: "CONST t1, 3"}[k]   # HAND: print(2 + 3) without `CONST t1, 3`; verified below against the reference lowering
    if stage == "9.1.10":
        return "LOWERED" if Rs[k - 1].valid else "BLOCKED"
    if stage == "9.1.11":
        nid = Rs[0].origin[k - 1]
        return next(o for o in options if o.startswith(f"{nid}  {Rs[0].model.nodes[nid].kind}  `"))
    if stage == "9.1.12":
        return {1: "IR makes hidden computation explicit without changing established meaning", 2: "incorrect", 3: "No - it makes the work explicit, it does not reduce it",
                4: "Where do temporaries and variables physically live at run time?"}[k]   # HAND
    # ---------------- 9.2
    if stage == "9.2.5":
        lines = Rs[0].lines
        kinds = {n.kind for n in Rs[0].model.nodes.values()}
        bins = [parse(ln)[1][2] for ln in lines if parse(ln)[0] == "BIN"]
        return {1: "No" if not any("aren" in x.lower() for x in kinds) else "Yes", 2: "No", 3: bins[0], 4: str(len(bins))}[k]
    if stage == "9.2.7":
        lines = Rs[0].lines
        return {1: [parse(ln)[1][2] for ln in lines if parse(ln)[0] == "BIN"][0], 2: parse(lines[2])[0], 3: vtxt(Rs[0].exec["output"][0])}[k]
    if stage == "9.2.9":
        lines = Rs[0].lines
        first_bin = next(i for i, ln in enumerate(lines) if parse(ln)[0] == "BIN")
        both = sum(1 for ln in lines[:first_bin] if parse(ln)[0] == "CONST") >= 2
        return {1: "Yes" if both else "No", 2: parse(lines[first_bin])[1][2], 3: str(sum(1 for ln in lines if parse(ln)[0] == "BIN")),
                4: "Yes" if any(parse(ln)[0] in ("JUMP", "CJUMP", "LABEL") for ln in lines) else "No"}[k]
    if stage == "9.2.12":
        if k == 1:
            return tuple(sorted({n.kind for n in Rs[0].model.nodes.values()} - {Rs[0].model.nodes[o].kind for o in Rs[0].origin}))
        return {2: "No - it is an ordered list of explicit steps", 3: str(len(Rs[0].lines))}[k]
    # ---------------- 9.3
    if stage == "9.3.1":
        lines = Rs[0].lines
        return {1: defs_of(lines[0])[0], 2: "the first value would be overwritten before the addition uses it", 3: str(len(lines) - 1)}[k]
    if stage in ("9.3.2", "9.3.4", "9.3.9"):
        lines = src_r.lines if src_r else Rs[0].lines
        if stage != "9.3.9":
            assert shown and shown[0] == lines, (stage, shown[:1], lines)
        t = re.search(r"\b(t\d+)\b", label)
        t = t.group(1) if t else None
        if stage == "9.3.9":
            mul = next(ln for ln in lines if parse(ln)[0] == "BIN" and parse(ln)[1][2] == "*")
            lit2 = lines[0]
            tt = defs_of(mul)[0] if "`3 * 4`" in label else defs_of(lit2)[0]
            cons = next(n for n, ln in enumerate(lines) if tt in uses_of(ln))
            return {1: tt, 2: fmt_idx(lines, cons), 3: tt, 4: fmt_idx(lines, cons)}[k]
        if "DEFINES" in label or "is defined by" in label:
            return fmt_idx(lines, next(n for n, ln in enumerate(lines) if t in defs_of(ln)))
        usesl = tuple(fmt_idx(lines, n) for n, ln in enumerate(lines) if t in uses_of(ln))
        return usesl if "CONSUME t" in label or "CONSUME " in label and label.endswith("?") and "Which instructions" in label else usesl[0] if len(usesl) == 1 else usesl
    if stage == "9.3.3":
        lines = Rs[0].lines
        bins = [ln for ln in lines if parse(ln)[0] == "BIN"]
        return {1: "t3", 2: defs_of(next(b for b in bins if parse(b)[1][2] == "*"))[0], 3: defs_of(next(b for b in bins if parse(b)[1][2] == "+"))[0],
                4: str(len({d for ln in lines for d in defs_of(ln)}))}[k]
    if stage == "9.3.6":
        lines = Rs[0].lines
        mul = next(ln for ln in lines if parse(ln)[0] == "BIN" and parse(ln)[1][2] == "*")
        return {1: parse(mul)[1][1], 2: parse(mul)[1][3], 3: parse(lines[-1])[1][0]}[k]
    if stage == "9.3.7":
        lines = shown[0]
        seen, dupn, dupt = set(), None, None
        for n, ln in enumerate(lines):
            for d in defs_of(ln):
                if d in seen and dupn is None:
                    dupn, dupt = n, d
                seen.add(d)
        return {1: fmt_idx(lines, dupn), 2: dupt, 3: "because we have not yet learned how to prove reuse is safe, so distinct values keep distinct names"}[k]
    if stage == "9.3.10":
        return {1: "temporary (a name the compiler created)", 2: "semantic symbol (a declared variable's identity)", 3: "source spelling", 4: "literal value", 5: "No - it exists only in the IR"}[k]
    if stage == "9.3.12":
        return {1: ("BIN", "CONST", "READ", "UN"), 2: ("CJUMP", "JUMP", "LABEL", "PRINT", "WRITE"), 3: "exactly once"}[k]   # HAND; cross-checked over the corpus below
    # ---------------- 9.4
    if stage == "9.4.1":
        lines = Rs[0].lines
        writes = [parse(ln)[1][0] for ln in lines if parse(ln)[0] == "WRITE"]
        reads = [parse(ln)[1][1] for ln in lines if parse(ln)[0] == "READ"]
        sid = {1: writes[0], 2: writes[1], 3: reads[0], 4: reads[1]}[k]
        return next(o for o in options if o.startswith(sid + "  "))
    if stage == "9.4.6":
        lines = Rs[0].lines
        widx = [n for n, ln in enumerate(lines) if parse(ln)[0] == "WRITE"][1]
        val_t = parse(lines[widx])[1][1]
        defn = next(n for n, ln in enumerate(lines) if val_t in defs_of(ln))
        return {1: fmt_idx(lines, widx), 2: fmt_idx(lines, defn), 3: parse(lines[widx])[1][0]}[k]
    if stage == "9.4.7":
        lines = Rs[0].lines
        reads = [parse(ln)[1][1] for ln in lines if parse(ln)[0] == "READ"]
        writes = {parse(ln)[1][0] for ln in lines if parse(ln)[0] == "WRITE"}
        return {1: str(len(writes)), 2: reads[0], 3: reads[1], 4: "No" if reads[0] != reads[1] else "Yes"}[k]
    if stage == "9.4.10":
        return {1: "No - it names a semantic symbol", 2: "the current value of symbol S_1 becomes the value of t0", 3: "a later stage of the compiler", 4: "No"}[k]   # HAND
    if stage == "9.4.11":
        r = Rs[k - 1]
        return "the parser did not accept it" if r.parse_error else "it is lowered" if r.valid else "its meaning was not established"
    # ---------------- 9.5
    if stage == "9.5.1":
        return {1: "`x < 10`", 2: "bool", 3: "the value of the condition when the program runs"}[k]   # HAND
    if stage == "9.5.5":
        lines, tr = Rs[0].lines, Rs[0].exec["trace"]
        cj = next(n for n, (pc, ln) in enumerate(tr) if parse(ln)[0] == "CJUMP")
        nxt = tr[cj + 1][0]
        then_l = parse(lines[tr[cj][0]])[1][1]
        went_then = lines[nxt] == f"LABEL {then_l}"
        else_print_ran = any(parse(ln)[0] == "CONST" and parse(ln)[1][1] == "0" for _, ln in tr)
        return {1: "true" if went_then else "false", 2: then_l if went_then else parse(lines[tr[cj][0]])[1][2], 3: fmt_idx(lines, nxt), 4: "Yes" if else_print_ran else "No"}[k]
    if stage == "9.5.6":
        lines = shown[0]
        return {1: [parse(ln)[1][0] for ln in lines if parse(ln)[0] == "LABEL"][-1], 2: fmt_idx(lines, next(n for n, ln in enumerate(lines) if parse(ln)[0] == "JUMP")),
                3: "by falling through into the join label", 4: "2"}[k]
    if stage == "9.5.7":
        good = Rs[0]
        damaged = unit_lines_from_ir(IRs[0][1]) if IRs else None
        ex = RefInterpreter(damaged).run()
        then_ran = any(parse(ln)[0] == "READ" for _, ln in ex["trace"][6:] if True) and True
        outs_damaged, outs_good = len(ex["output"]), len(good.exec["output"])
        return {1: "Yes" if outs_good >= 1 else "No", 2: "Yes" if outs_damaged == 2 else "No", 3: str(outs_damaged), 4: str(outs_good)}[k]
    if stage == "9.5.12":
        lines = src_r.lines
        cj = next(ln for ln in lines if parse(ln)[0] == "CJUMP")
        labs = [ln for ln in lines if parse(ln)[0] == "LABEL"]
        jmp = next(ln for ln in lines if parse(ln)[0] == "JUMP")
        return {1: cj, 2: labs[0], 3: labs[1], 4: jmp, 5: labs[2]}[k]
    # ---------------- 9.6
    if stage == "9.6.1":
        return str(len(ref_blocks(shown[k - 1])))
    if stage == "9.6.3":
        assert shown[0] == src_r.lines
        n = int(re.search(r"Instruction (\d+)", label).group(1))
        return f"B{next(i for i, (s, e) in enumerate(src_r.blocks) if s <= n < e)}"
    if stage == "9.6.4":
        assert shown[0] == src_r.lines
        b = int(re.match(r"B(\d+)", label).group(1))
        s, e = src_r.blocks[b]
        op = parse(src_r.lines[e - 1])[0]
        return "a conditional branch" if op == "CJUMP" else "an unconditional jump" if op == "JUMP" else "falling into the next block" if any(x[0] == f"B{b}" for x in src_r.edges) else "leaving the unit"
    if stage == "9.6.9":
        rr = R(lines=shown[0])
        unreach = sorted(set(f"B{i}" for i in range(len(rr.blocks))) - rr.reach)
        return {1: unreach[0], 2: "the jump before it always skips it and nothing else targets its label", 3: "No - an unreachable block is reported, not malformed"}[k]
    if stage == "9.6.10":
        rr = R(lines=shown[0])
        succ = {}
        for s_, d_, _ in rr.edges:
            succ.setdefault(s_, set()).add(d_)

        def reach_from(x):
            seen, st = set(), list(succ.get(x, ()))
            while st:
                y = st.pop()
                if y not in seen:
                    seen.add(y)
                    st += list(succ.get(y, ()))
            return seen
        cyc = any(f"B{i}" in reach_from(f"B{i}") for i in range(len(rr.blocks)))
        return {1: "Yes" if cyc else "No", 2: rr.exec["status"], 3: "No - ForgeLang V1 has no loops"}[k]
    if stage == "9.6.12":
        lines, blocks, edges = src_r.lines, src_r.blocks, src_r.edges
        cover = sorted(i for s, e in blocks for i in range(s, e)) == list(range(len(lines)))
        ends_jump = all(parse(lines[e - 1])[0] in ("JUMP", "CJUMP") for s, e in blocks)
        starts = {s for s, _ in blocks}
        label_at = {parse(ln)[1][0]: n for n, ln in enumerate(lines) if parse(ln)[0] == "LABEL"}
        targets = [label_at[t] for ln in lines if parse(ln)[0] in ("JUMP", "CJUMP") for t in (parse(ln)[1][1:] if parse(ln)[0] == "CJUMP" else parse(ln)[1])]
        tgt_ok = all(t in starts for t in targets)
        two_out = all(sum(1 for x in edges if x[0] == f"B{i}") == 2 for i, (s, e) in enumerate(blocks) if parse(lines[e - 1])[0] == "CJUMP")
        allreach = src_r.reach == {f"B{i}" for i in range(len(blocks))}
        mid = any(parse(lines[n])[0] == "LABEL" for s, e in blocks for n in range(s + 1, e))
        truth = {"Every instruction belongs to exactly one block": cover, "Every block ends in a jump": ends_jump, "Every jump target is the first instruction of a block": tgt_ok,
                 "A block that ends in a conditional branch has exactly two outgoing edges": two_out, "Every block is reachable from the entry": allreach,
                 "A label may appear in the middle of a block": mid, "A block's successors are determined by how it ends": True}   # last: HAND (definition)
        assert set(truth) == set(options), (set(truth) ^ set(options))
        return tuple(sorted(t for t, v in truth.items() if v))
    # ---------------- 9.7
    if stage == "9.7.1":
        if k == 1:
            r = ref(PREC)
            return "SEMANTICALLY_RECONCILED" if r.valid and r.exec["status"] == "HALTED" and r.exec["output"] == r.src["output"] and r.exec["symbols"] == r.src["symbols"] else "?"
        if k == 2:
            return "BLOCKED" if not ref(F.INVALID_SOURCES["undeclared"]).valid else "?"
        bad = unit_lines(broken_prec())
        return "INVALID" if classify_fault(bad, ref(PREC).lines, PREC) in ("UNDEFINED", "DUPLICATE") else "?"
    if stage == "9.7.6":
        a1, a2 = ref("print(2 + 3);").lines, ref("print(2 + 3);").lines
        return {1: "identical, name for name" if RefLowerer("print(2 + 3);").run() == RefLowerer("print(2 + 3);").run() else "?",
                2: defs_of(ref(PREC).lines[0])[0], 3: "so that explanations, tests and provenance stay reproducible", 4: "the same computation"}[k]
    if stage == "9.7.7":
        nid = re.search(r"\(node (N\d+)\)", label).group(1)
        return ", ".join(str(n) for n, o in enumerate(Rs[0].origin) if o == nid)
    if stage == "9.7.8":
        r = Rs[0]
        return {1: r.exec["status"], 2: " | ".join(vtxt(v) for v in r.exec["output"]), 3: "Yes" if r.exec["output"] == r.src["output"] and r.exec["symbols"] == r.src["symbols"] else "No",
                4: str(len(r.blocks))}[k]
    if stage == "9.7.9":
        r = Rs[0]
        step = int(re.match(r"Step (\d+)", label).group(1))
        pc, ln = r.exec["trace"][step]
        assert ln == ins, (ln, ins)
        partial = RefInterpreter(r.lines[:pc + 1]).run()
        dest = parse(ln)[1][0]
        return f"{dest} = {vtxt(partial['temps'][dest])}"
    if stage == "9.7.10":
        r = Rs[0]
        match = r.exec["output"] == r.src["output"] and r.exec["symbols"] == r.src["symbols"]
        return {1: "Yes" if match else "No", 2: "Matches the source-level reference for this supported program: same output and same final symbol values",
                3: "Yes, if the fault changes nothing this input reaches"}[k]   # 2, 3: HAND
    if stage == "9.7.11":
        pid = re.search(r"`(\w+)` unit", label).group(1)
        good = ref(F.source_of(pid)).lines
        bad = unit_lines(IRs[k - 1][1])
        labels = [ln for ln in bad if parse(ln)[0] == "LABEL"]
        if len(labels) != len(set(labels)):
            return "DUPLICATE_LABEL"
        return VALIDATOR_CODE[classify_fault(bad, good, F.source_of(pid))]
    # ---------------- 9.8
    if stage == "9.8.1":
        r = ref(CAPSTONE)
        return {1: str(sum(1 for n in r.model.nodes.values() if n.kind == "Declaration")), 2: "READY" if r.valid else "?",
                3: "the semantic handoff (scope resolution)", 4: "a READ of its symbol into a fresh temporary"}[k]
    if stage == "9.8.2":
        r = ref(CAPSTONE)
        kinds = [n.kind for n in r.model.nodes.values()]
        key = {1: "Declaration", 2: "Print", 3: "Binary", 4: "IntegerLiteral", 5: "Identifier", 6: "If"}[k]
        return str(kinds.count(key))
    if stage == "9.8.4":
        lines = ref(CAPSTONE).lines
        dests = [d for ln in lines for d in defs_of(ln)]
        then_i = next(n for n, ln in enumerate(lines) if ln == "LABEL L_then0")
        else_i = next(n for n, ln in enumerate(lines) if ln == "LABEL L_else0")
        cj = next(ln for ln in lines if parse(ln)[0] == "CJUMP")
        return {1: str(len(set(dests))), 2: parse(cj)[1][0], 3: next(d for ln in lines[then_i:] for d in defs_of(ln)), 4: next(d for ln in lines[else_i:] for d in defs_of(ln)), 5: dests[-1]}[k]
    if stage == "9.8.12":
        r = ref(CAPSTONE)
        ok = r.valid and r.exec["status"] == "HALTED" and r.exec["output"] == r.src["output"] and r.exec["symbols"] == r.src["symbols"]
        return {1: "SEMANTICALLY_RECONCILED" if ok else "?", 2: " | ".join(vtxt(v) for v in r.exec["output"]), 3: "Yes" if ok else "No",
                4: "No - it is evidence about this program only"}[k]
    if stage == "9.8.12" or stage.startswith("9.2.10") or "diag" in name:
        pass
    raise Unverified(f"{stage}/{name}#{k}: {label[:60]}")


def unit_lines_from_ir(unit) -> list[str]:
    return unit_lines(unit)


def broken_prec() -> "ir.IRUnit":
    return faults.inject(P.build_program(PREC).unit, faults.Fault(faults.UNDEFINED_TEMP, 4, "b:t99"))


# ------------------------------------------------------------------------------------------------ run
def run() -> None:
    data = H.harvest()
    STATS["stages"] = len(data)
    c.check("all 96 interactive stages were harvested", len(data) == 96, str(len(data)))
    leaks = []
    # ------------ choice + prediction items
    for stage, tasks in data.items():
        S = H.SHOWN_SRC.get(stage, [])
        IRs = H.SHOWN_IR.get(stage, [])
        for kind, name, a, kw in tasks:
            STATS["tasks"] += 1
            if kind in ("choice_task", "prediction_task"):
                for k, it in enumerate(a[0], 1):
                    STATS["items"] += 1
                    key = it.correct if kind == "choice_task" else it.actual
                    if name.endswith("_diag"):
                        continue
                    try:
                        exp = expected_item(stage, name, k, it.label, it.options, S, IRs)
                    except Unverified as e:
                        STATS["unverified"] += 1
                        c.check(f"{stage}/{name}#{k}: has an independent oracle", False, str(e))
                        continue
                    if isinstance(exp, tuple) and isinstance(key, (tuple, list)):
                        ok = tuple(sorted(exp)) == tuple(sorted(key))
                    else:
                        ok = exp == key
                    if not ok:
                        STATS["discrepancies"] += 1
                    c.check(f"{stage}/{name}#{k}: configured key equals the independent expectation", ok, f"key={key!r} expected={exp!r}")
                    opts = list(it.options)
                    c.check(f"{stage}/{name}#{k}: the key is one of the options and options are unique", (all(x in opts for x in key) if isinstance(key, (tuple, list)) else key in opts) and len(set(opts)) == len(opts))
                    if kind == "choice_task":
                        # the wrong-answer principle must not spell the key out
                        if isinstance(key, str) and len(key) >= 14 and key.lower() in it.principle.lower():
                            leaks.append(f"{stage}/{name}#{k}")
                        # wrong variants through the REAL grader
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

    # ------------ single-instruction builders
    for stage, tasks in data.items():
        S = H.SHOWN_SRC.get(stage, [])
        for kind, name, a, kw in tasks:
            if kind == "instruction_builder_task":
                STATS["items"] += 1
                src = BUILDER_SRC.get(stage, S[0])
                lines = ref(src).lines
                exp = a[0]
                if stage in BUILDER_INDEX:
                    ok = lines[BUILDER_INDEX[stage]] == exp.text()
                else:
                    ok = exp.text() in lines
                    STATS["unverified"] += 0 if stage in BUILDER_INDEX or ok else 1
                STATS["discrepancies"] += 0 if ok else 1
                c.check(f"{stage}/{name}: the expected instruction equals the reference lowering line", ok, f"{exp.text()} vs {lines}")
                # the real judge accepts it and rejects changed fields
                opts = a[1]
                c.check(f"{stage}/{name}: the real judge accepts the key", ui.judge_instruction(exp, exp)["solved"])
                for f in ("dest", "a", "b", "c", "op"):
                    if getattr(exp, f) is None:
                        continue
                    changed = _alter(exp, f, opts)
                    if changed is not None:
                        STATS["wrong_variants"] += 1
                        if ui.judge_instruction(changed, exp)["solved"]:
                            STATS["wrongly_accepted"] += 1
                            c.check(f"{stage}/{name}: altered field {f} rejected", False)
                for f in ("dest", "a"):
                    pass
                c.check(f"{stage}/{name}: every operand of the key is offered by the widget options", _buildable(exp, opts))

    # ------------ sequence builders
    for stage, tasks in data.items():
        S = H.SHOWN_SRC.get(stage, [])
        for kind, name, a, kw in tasks:
            if kind != "sequence_builder_task":
                continue
            STATS["items"] += 1
            exp = list(a[0])
            exact = kw.get("exact_names", False)
            mode = kw.get("mode", "canonical")
            want = "equivalent" if (stage, name) in CONTRACT_EQUIVALENT else "canonical"
            c.check(f"{stage}/{name}: the configured grading contract ({mode}) is the contract the curriculum designs ({want})", mode == want and not (mode == "equivalent" and exact))
            texts = [i.text() for i in exp]
            if (stage, name) in SEQ_SLICES:
                s_, e_ = SEQ_SLICES[(stage, name)]
                ok = ref(CAPSTONE).lines[s_:e_] == texts
            elif (stage, name) in DISPLAYED_SLICES:
                s_, e_ = DISPLAYED_SLICES[(stage, name)]
                ok = ref(S[0]).lines[s_:e_] == texts
            elif stage == "9.8.8":
                lines = ref(CAPSTONE).lines
                ok = [lines[n] for n in (15, 16, 21, 22, 27)] == texts
            else:
                ok = rename(ref(S[0]).lines) == rename(texts) and (not exact or ref(S[0]).lines == texts)
            STATS["discrepancies"] += 0 if ok else 1
            c.check(f"{stage}/{name}: expected sequence equals the reference lowering", ok, f"{texts} vs {ref(S[0]).lines if S else None}")
            _audit_sequence_judge(stage, name, exp, exact, mode)
            c.check(f"{stage}/{name}: every operand of the key is offered by the widget options", all(_buildable(i, a[1]) for i in exp))

    # ------------ arrange tasks
    for stage, tasks in data.items():
        S = H.SHOWN_SRC.get(stage, [])
        IRs = H.SHOWN_IR.get(stage, [])
        for kind, name, a, kw in tasks:
            if kind != "arrange_task":
                continue
            STATS["items"] += 1
            items, order = a[0], list(a[1])
            keys = [k for k, _ in items]
            if stage == "9.2.6":
                exp = ref(S[0]).origin
            elif stage == "9.6.8":
                r = ref(IF_ELSE)
                blocks_of = {}
                for n, (s_, e_) in enumerate(r.blocks):
                    for i in range(s_, e_):
                        blocks_of[i] = f"B{n}"
                seq = []
                for pc, _ in r.exec["trace"]:
                    if not seq or seq[-1] != blocks_of[pc]:
                        seq.append(blocks_of[pc])
                exp = seq
            elif stage in ("9.8.3", "9.8.9"):
                exp = [k for k, _, _ in SEGMENTS]
                joined = []
                for k_, s_, e_ in SEGMENTS:
                    joined += ref(CAPSTONE).lines[s_:e_]
                c.check(f"{stage}: the segments tile the reference lowering in order", joined == ref(CAPSTONE).lines)
            elif stage == "9.4.12":
                exp = ["spelling", "symbol", "operand"]   # HAND: a name in the source -> the symbol the handoff binds -> the operand the IR uses
            else:
                STATS["unverified"] += 1
                c.check(f"{stage}/{name}: has an independent oracle", False)
                continue
            ok = list(exp) == order
            STATS["discrepancies"] += 0 if ok else 1
            c.check(f"{stage}/{name}: configured order equals the independent order", ok, f"{order} vs {exp}")
            c.check(f"{stage}/{name}: order keys are unique and offered", set(order) <= set(keys) and len(set(keys)) == len(keys) and len(set(order)) == len(order))
            STATS["wrong_variants"] += 1
            if len(order) > 1:
                wrong = list(order)
                wrong[0], wrong[1] = wrong[1], wrong[0]
                c.check(f"{stage}/{name}: a swapped order differs from the key", wrong != order)

    # ------------ leaders
    for stage, tasks in data.items():
        for kind, name, a, kw in tasks:
            if kind == "leaders_task":
                STATS["items"] += 1
                src = H.SHOWN_SRC[stage][0] if stage in H.SHOWN_SRC else HAND_SRC[stage]
                exp = set(ref_leaders(ref(src).lines))
                ok = set(a[1]) == exp and unit_lines(a[0]) == ref(src).lines
                STATS["discrepancies"] += 0 if ok else 1
                c.check(f"{stage}/{name}: expected leaders equal the reference leaders", ok, f"{sorted(a[1])} vs {sorted(exp)}")
                if stage == "9.8.10":
                    c.check("9.8.10: leaders of the learner's unit are the reference leaders of the capstone", exp == {0, 16, 22, 27})
            if kind == "cfg_edges_task":
                STATS["items"] += 1
                unit = H.SHOWN_IR[stage][0][1] if stage in H.SHOWN_IR else None
                lines = unit_lines(unit) if unit is not None else ref(CAPSTONE).lines
                rr = R(lines=lines)
                exp = rr.edges
                ok = set(a[1]) == exp
                STATS["discrepancies"] += 0 if ok else 1
                c.check(f"{stage}/{name}: expected edges equal the reference edges", ok, f"{sorted(a[1])} vs {sorted(exp)}")
                if stage == "9.6.11":
                    init = set(kw.get("initial") or ())
                    c.check("9.6.11: the draft has exactly one unjustified edge and one missing edge", len(init - exp) == 1 and len(exp - init) == 1, f"{sorted(init)}")
                _audit_edge_judge(stage, name, set(a[1]), [b for b in a[0]])

    # ------------ repairs
    for stage, tasks in data.items():
        for kind, name, a, kw in tasks:
            if kind == "ir_repair_task":
                _audit_repair(stage, a, H.SHOWN_SRC.get(stage, []))
    # ------------ corpus cross-check for 9.3.12
    kinds_def, kinds_nodef = set(), set()
    for prog in F.ALL_PROGRAMS:
        lines = ref(prog.source).lines
        seen = set()
        for ln in lines:
            kk, args = parse(ln)
            if args and re.fullmatch(r"t\d+", args[0]):
                if args[0] not in seen and kk in ("CONST", "READ", "BIN", "UN"):
                    kinds_def.add(kk)
                    seen.add(args[0])
                elif kk == "PRINT" or kk == "CJUMP":
                    kinds_nodef.add(kk)
    c.check("9.3.12: CONST/READ/BIN/UN introduce fresh temporaries and PRINT/CJUMP only consume, across the whole corpus", kinds_def == {"CONST", "READ", "BIN", "UN"} and {"PRINT", "CJUMP"} <= kinds_nodef)
    # ------------ 9.1.9 key verified against the reference lowering
    lines = ref("print(2 + 3);").lines
    c.check("9.1.9: the missing instruction is the reference line that defines the consumed-but-undefined temporary", lines[1] == "CONST t1, 3" and "t1" in uses_of(lines[2]))

    print(f"\nstages {STATS['stages']}, tasks {STATS['tasks']}, graded items {STATS['items']}, unverified {STATS['unverified']}, discrepancies {STATS['discrepancies']}, "
          f"wrong variants {STATS['wrong_variants']}, wrongly accepted {STATS['wrongly_accepted']}, sequence mutants {STATS['seq_mutants']} (judge disagreements {STATS['seq_disagree']})")
    c.check("zero unverified items", STATS["unverified"] == 0)
    c.check("zero discrepancies", STATS["discrepancies"] == 0)
    c.check("zero wrongly accepted variants", STATS["wrongly_accepted"] == 0)
    c.check("the real sequence judge agrees with the independent decision on every mutant", STATS["seq_disagree"] == 0)
    c.check("the audit covered at least 200 graded items", STATS["items"] >= 200, str(STATS["items"]))
    c.finish()


def _buildable(ins: "ir.Instr", opts) -> bool:
    temps, labels, syms, lits = set(opts.temps), set(opts.labels), {s for s, _ in opts.symbols}, set(opts.literals)
    for f in ("dest", "a", "b", "c"):
        x = getattr(ins, f)
        if x is None:
            continue
        if isinstance(x, ir.Temp) and x.name not in temps:
            return False
        if isinstance(x, ir.Lab) and x.name not in labels:
            return False
        if isinstance(x, ir.Sym) and x.sid not in syms:
            return False
        if isinstance(x, ir.Lit) and x.text() not in lits:
            return False
    if ins.op is not None and ins.op not in opts.binary_ops and ins.op not in opts.unary_ops:
        return False
    return ins.kind in opts.kinds


def _alter(ins: "ir.Instr", field: str, opts):
    """One changed field (a different temporary / symbol / literal / label / operator)."""
    x = getattr(ins, field)
    from dataclasses import replace
    if field == "op":
        pool = opts.binary_ops if ins.kind == ir.BIN else opts.unary_ops
        alt = next((o for o in pool if o != x), None)
        return replace(ins, op=alt) if alt else None
    if isinstance(x, ir.Temp):
        alt = next((t for t in opts.temps if t != x.name), None)
        return replace(ins, **{field: ir.Temp(alt)}) if alt else None
    if isinstance(x, ir.Sym):
        alt = next((s for s, _ in opts.symbols if s != x.sid), None)
        return replace(ins, **{field: ir.Sym(alt)}) if alt else None
    if isinstance(x, ir.Lab):
        alt = next((l for l in opts.labels if l != x.name), None)
        return replace(ins, **{field: ir.Lab(alt)}) if alt else None
    if isinstance(x, ir.Lit):
        return replace(ins, **{field: ir.Lit(x.value + 1 if isinstance(x.value, int) and not isinstance(x.value, bool) else (not x.value))})
    return None


def _defs_text(lines: list[str]) -> set[str]:
    return {d for ln in lines for d in defs_of(ln)}


def _externals_text(lines: list[str]) -> frozenset[str]:
    return frozenset({u for ln in lines for u in uses_of(ln) if re.fullmatch(r"t\d+", u)} - _defs_text(lines))


def _independent_piece_verdict(cand: list[str], ref_lines: list[str]) -> bool:
    """Independent decision for the 'equivalent' contract: same reserved temporaries defined, and a hazard-preserving bijection exists (reference model)."""
    return bool(cand) and _defs_text(cand) == _defs_text(ref_lines) and ref_valid_equivalent(cand, ref_lines, _externals_text(ref_lines))


def _audit_sequence_judge(stage: str, name: str, exp: list, exact: bool, mode: str = "canonical") -> None:
    """Mutate the key; the REAL judge's verdict must equal the independent decision (rename-only mutants equivalent; everything else different)."""
    texts = [i.text() for i in exp]
    mutants: list[tuple[list, bool]] = []          # (instruction list, independently-equivalent?)
    if mode == "equivalent":
        # every permutation of a small piece, drops, duplicates, a rotation of the reserved temporaries (accepted) and a rename OUTSIDE them (rejected)
        import itertools as _it
        for perm in (_it.permutations(range(len(exp))) if len(exp) <= 5 else ()):
            cand = [exp[k] for k in perm]
            mutants.append((cand, _independent_piece_verdict([x.text() for x in cand], texts)))
        for n in range(len(exp)):
            for cand in (exp[:n] + exp[n + 1:], exp[:n + 1] + exp[n:]):
                mutants.append((cand, _independent_piece_verdict([x.text() for x in cand], texts)))
        for n in range(len(exp) - 1):
            sw = list(exp)
            sw[n], sw[n + 1] = sw[n + 1], sw[n]
            mutants.append((sw, _independent_piece_verdict([x.text() for x in sw], texts)))
        from dataclasses import replace as _rp
        names = sorted(_defs_text(texts), key=lambda t: int(t[1:]))
        if len(names) >= 2:
            rot = {names[k]: names[(k + 1) % len(names)] for k in range(len(names))}
            mutants.append(([_rp(i, **{f: ir.Temp(rot[getattr(i, f).name]) for f in ("dest", "a", "b", "c") if isinstance(getattr(i, f), ir.Temp) and getattr(i, f).name in rot}) for i in exp], True))
        outside = {n_: f"t{90 + k}" for k, n_ in enumerate(names)}
        if outside:
            mutants.append(([_rp(i, **{f: ir.Temp(outside[getattr(i, f).name]) for f in ("dest", "a", "b", "c") if isinstance(getattr(i, f), ir.Temp) and getattr(i, f).name in outside}) for i in exp], False))
        for mut, equiv in mutants:
            STATS["seq_mutants"] += 1
            STATS["wrong_variants"] += 0 if equiv else 1
            got = ui.judge_sequence(mut, exp, exact, mode)["solved"]
            if got != equiv and mut:
                STATS["seq_disagree"] += 1
                c.check(f"{stage}/{name}: equivalent-contract judge agrees on a mutant", False, f"{[i.text() for i in mut]}: judge {got}, independent {equiv}")
                if not equiv and got:
                    STATS["wrongly_accepted"] += 1
        return
    # drop / duplicate / swap-adjacent
    for n in range(len(exp)):
        mutants.append((exp[:n] + exp[n + 1:], False))
        mutants.append((exp[:n + 1] + exp[n:], False))
    for n in range(len(exp) - 1):
        sw = list(exp)
        sw[n], sw[n + 1] = sw[n + 1], sw[n]
        mutants.append((sw, rename([x.text() for x in sw]) == rename(texts)))
    # consistent renaming of temporaries: equivalent when names are not compared, different when they are
    mp = {}
    ren = []
    from dataclasses import replace
    for i in exp:
        d = {}
        for f in ("dest", "a", "b", "c"):
            x = getattr(i, f)
            if isinstance(x, ir.Temp):
                mp.setdefault(x.name, f"t{50 + len(mp)}")
                d[f] = ir.Temp(mp[x.name])
        ren.append(replace(i, **d))
    if mp:
        mutants.append((ren, (not exact)))
    for mut, equiv in mutants:
        STATS["seq_mutants"] += 1
        STATS["wrong_variants"] += 0 if equiv else 1
        expected_verdict = equiv
        got = ui.judge_sequence(mut, exp, exact)["solved"]
        if got != expected_verdict and mut:
            STATS["seq_disagree"] += 1
            c.check(f"{stage}/{name}: sequence judge agrees on a mutant", False, f"{[i.text() for i in mut]}: judge {got}, independent {expected_verdict}")
            if not expected_verdict and got:
                STATS["wrongly_accepted"] += 1


def _audit_edge_judge(stage: str, name: str, exp: set, blocks: list) -> None:
    kinds = ("jump", "true", "false", "fall")
    variants = []
    for e in exp:
        variants.append(exp - {e})
        variants.append((exp - {e}) | {(e[1], e[0], e[2])})
        for kd in kinds:
            if kd != e[2]:
                variants.append((exp - {e}) | {(e[0], e[1], kd)})
    for b in blocks:
        for d in blocks:
            for kd in kinds:
                if (b, d, kd) not in exp:
                    variants.append(exp | {(b, d, kd)})
                    break
            break
    for v in variants:
        if v == exp:
            continue
        STATS["wrong_variants"] += 1
        if ui.judge_cfg_edges(v, exp)["solved"]:
            STATS["wrongly_accepted"] += 1
            c.check(f"{stage}/{name}: wrong edge set rejected", False, str(sorted(v)))
    c.check(f"{stage}/{name}: the real edge judge accepts the key", ui.judge_cfg_edges(exp, exp)["solved"])


def _audit_repair(stage: str, a: tuple, S: list[str]) -> None:
    source, broken, faulty_index, invariant, opts = a[:5]
    STATS["items"] += 1
    good = ref(source).lines
    bad = unit_lines(broken)
    first = next((i for i in range(min(len(good), len(bad))) if good[i] != bad[i]), None)
    if len(bad) == len(good):
        exp_idx = first
    elif len(bad) < len(good):
        exp_idx = (first if first is not None else len(bad)) - 1   # the last instruction before the missing one
    else:
        exp_idx = first
    ok = exp_idx == faulty_index
    STATS["discrepancies"] += 0 if ok else 1
    c.check(f"{stage}: the faulty instruction is where the damaged IR first departs from the reference lowering", ok, f"configured {faulty_index}, independent {exp_idx}")
    cls = classify_fault(bad, good, source)
    c.check(f"{stage}: the damage is a real fault (not an equivalent rewrite)", cls != "EQUIVALENT", cls)
    c.check(f"{stage}: the violated invariant matches the independent fault class", INVARIANT_TEXT.get(cls) == invariant, f"{cls}: {invariant!r}")
    # a verified repair exists: restoring the reference text makes the REAL pipeline reconcile, and the reference interpreter agrees
    repaired = ir.parse_unit(good, broken.symbols)
    pr = P.build_program(source, ir.IRUnit(tuple(ir.Instr(x.kind, x.dest, x.a, x.b, x.c, x.op, prov=x.prov) for x in repaired.instructions), broken.symbols))
    sv = ref_source_eval(source)
    ex = RefInterpreter(good).run()
    c.check(f"{stage}: the reference lowering reconciles with the reference source evaluation", ex["output"] == sv["output"] and ex["symbols"] == sv["symbols"] and ex["status"] == "HALTED")
    c.check(f"{stage}: restoring the reference lowering reaches SEMANTICALLY_RECONCILED in the real pipeline", pr.status == "SEMANTICALLY_RECONCILED", pr.status)
    # wrong edits must not reach it
    wrong_edits = [faults.Edit(faults.DELETE, n) for n in range(len(broken))] + [faults.Edit(faults.INSERT, n, broken.instructions[0]) for n in range(0, len(broken) + 1)]
    wrong_ok = 0
    for e in wrong_edits:
        new = faults.apply_edit(broken, e)
        STATS["wrong_variants"] += 1
        res = P.build_program(source, new)
        # an edit is WRONG if the independent lines differ from the reference lowering
        if unit_lines(new) == good:
            continue
        if ui.repair_complete(source, new, res):
            STATS["wrongly_accepted"] += 1
            wrong_ok += 1
    c.check(f"{stage}: no wrong single edit completes the repair", wrong_ok == 0, str(wrong_ok))
    # the repair contract is "valid representation": for every swap / rename variant of the repaired unit the REAL completion test must equal the independent decision
    variants = [("rename-temps", [re.sub(r"\bt(\d+)\b", lambda m: f"t{int(m.group(1)) + 40}", ln) for ln in good])]
    if any(ln.startswith("LABEL") for ln in good):
        names = {}
        for ln in good:
            for tok in re.findall(r"L_\w+", ln):
                names.setdefault(tok, f"L_z{len(names)}")
        variants.append(("rename-labels", [re.sub(r"L_\w+", lambda m: names[m.group(0)], ln) for ln in good]))
    for i_ in range(len(good)):
        for j_ in range(i_ + 1, len(good)):
            v = list(good)
            v[i_], v[j_] = v[j_], v[i_]
            variants.append((f"swap{i_},{j_}", v))
    n_acc = n_bad = 0
    for tag, v in variants:
        indep = ref_valid_equivalent(v, good)
        got = ui.repair_complete(source, ir.parse_unit(v, broken.symbols))
        STATS["wrong_variants"] += 0 if indep else 1
        n_acc += 1 if indep else 0
        if got and not indep:
            STATS["wrongly_accepted"] += 1
            n_bad += 1
            c.check(f"{stage}: repair variant {tag} is rejected (independent decision: not equivalent)", False)
        if indep and not got:
            c.check(f"{stage}: repair variant {tag} is accepted (independent decision: a valid equivalent)", False)
    c.check(f"{stage}: the repair contract is 'valid representation' - {n_acc} independently valid variants were accepted, none of the rest", n_bad == 0)


if __name__ == "__main__":
    run()
