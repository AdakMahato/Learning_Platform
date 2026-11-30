"""Arc 9 representation-equivalence tests.

PRODUCTION lowering is single and canonical; LEARNER grading accepts the canonical output OR a genuinely valid equivalent representation where the task does not
require canonical reconstruction. This file tests the equivalence layer itself (cc_arc9_equivalence) against an INDEPENDENT hazard-pair / bijection-search
implementation in the reference model (cc_arc9_reference_model_tests.ref_valid_equivalent) and against the reference interpreter (soundness: whatever is accepted
behaves identically).

  A  thirteen named categories (accepted / rejected), production AND reference must agree with the hand-stated verdict
  B  exhaustive differential: every permutation of every window of independent-looking instructions, plus a grid of single-instruction mutations
  C  soundness: every accepted variant has the same observable behaviour under the REFERENCE interpreter
  D  piece judging (capstone pieces), provenance matching, repair completion, wording, no-leak feedback

Run via:
    python -m components.compiler_construction.cc_arc9_equivalence_tests
"""

from __future__ import annotations

import itertools

from streamlit.testing.v1 import AppTest

from components.compiler_construction import cc_arc9_equivalence as eqv
from components.compiler_construction import cc_arc9_faults as faults
from components.compiler_construction import cc_arc9_fixtures as F
from components.compiler_construction import cc_arc9_ir_model as ir
from components.compiler_construction import cc_arc9_profile as P
from components.compiler_construction import cc_arc9_ui as ui
from components.compiler_construction import cc_arc9_validator as va
from components.compiler_construction.cc_arc7_test_kit import Checker
from components.compiler_construction.cc_arc9_reference_model_tests import RefInterpreter, RefLowerer, ref_valid_equivalent

c = Checker("arc9 equivalence")
STATS = {"variants": 0, "accepted": 0, "rejected": 0, "disagree": 0, "unsound": 0, "false_reject": 0}


def lines_of(pid: str) -> list[str]:
    return RefLowerer(F.source_of(pid)).run()


def unit_of(lines: list[str], pid: str) -> ir.IRUnit:
    return ir.parse_unit(lines, P.build_program(F.source_of(pid)).unit.symbols)


def verdicts(cand: list[str], ref: list[str], pid: str) -> tuple[bool, bool]:
    return eqv.valid_equivalent(unit_of(cand, pid), unit_of(ref, pid)), ref_valid_equivalent(cand, ref)


def check(name: str, cand: list[str], ref: list[str], pid: str, expect: bool) -> None:
    prod, rf = verdicts(cand, ref, pid)
    STATS["variants"] += 1
    STATS["accepted" if prod else "rejected"] += 1
    c.check(f"{name}: production verdict is {'accept' if expect else 'reject'}", prod == expect, f"production {prod}")
    c.check(f"{name}: the independent reference agrees", rf == expect, f"reference {rf}")


def swap(lines: list[str], a: int, b: int) -> list[str]:
    out = list(lines)
    out[a], out[b] = out[b], out[a]
    return out


def rn_temps(lines: list[str], shift: int = 40) -> list[str]:
    import re
    return [re.sub(r"\bt(\d+)\b", lambda m: f"t{int(m.group(1)) + shift}", ln) for ln in lines]


def rn_labels(lines: list[str]) -> list[str]:
    import re
    names = {}
    for ln in lines:
        for tok in re.findall(r"L_\w+", ln):
            names.setdefault(tok, f"L_q{len(names)}")
    out = []
    for ln in lines:
        for k, v in names.items():
            ln = ln.replace(k, v)
        out.append(ln)
    return out


# ---------------------------------------------------------------------------------------------------- A. the thirteen categories
cap = lines_of("capstone")
prec = lines_of("prec")
assign = lines_of("assign")
multi = lines_of("multi_print")
ifelse = lines_of("if_else")
divp = RefLowerer("int a = 4;\nint b = 0;\nprint(a);\nprint(a / b);").run()

check("A1 canonical output", cap, cap, "capstone", True)
check("A2 label-renamed", rn_labels(cap), cap, "capstone", True)
check("A3 temporary-renamed (all defined temporaries)", rn_temps(cap), cap, "capstone", True)
check("A3b temporary-permuted (two names exchanged consistently)", [ln.replace("t0", "tX").replace("t1", "t0").replace("tX", "t1") for ln in prec], prec, "prec", True)
check("A4a harmless reorder: two independent constants", swap(prec, 0, 1), prec, "prec", True)
check("A4b harmless reorder: the two independent declarations of the capstone", cap[:0] + [cap[2], cap[3], cap[0], cap[1]] + cap[4:], cap, "capstone", True)
check("A4c harmless reorder: two reads of different symbols feeding one operation", cap[:17] + [cap[18], cap[17]] + cap[19:], cap, "capstone", True)
check("A5a dependency-breaking: an operation before its operand is defined", swap(prec, 2, 3), prec, "prec", False)
check("A5b dependency-breaking: a READ moved across a WRITE of the same symbol", swap(assign, 1, 2), assign, "assign", False)
check("A5c dependency-breaking: a WRITE moved above the value it stores", swap(assign, 4, 5), assign, "assign", False)
check("A5d dependency-breaking: a use before its definition across the whole unit", [cap[4]] + cap[:4] + cap[5:], cap, "capstone", False)
sym_bad = list(cap)
sym_bad[17] = "READ t12, S_1"
check("A6 symbol-changing mutation", sym_bad, cap, "capstone", False)
check("A7a observable print-order mutation: two prints exchanged", swap(multi, 1, 5), multi, "multi_print", False)
moved = divp[:5] + divp[6:9] + [divp[5], divp[9]]
check("A7b observable order: a print moved across a faulting division", moved, divp, "multi_print", False)
tgt = list(cap)
tgt[15] = "CJUMP t11, L_else0, L_then0"
check("A8 branch-target mutation (targets exchanged)", tgt, cap, "capstone", False)
check("A9a CFG mutation: the join jump removed (and one instruction elsewhere duplicated to keep the length)", cap[:21] + [cap[20]] + cap[22:], cap, "capstone", False)
check("A9b CFG mutation: a label moved to a different position", swap(cap, 16, 17), cap, "capstone", False)
check("A9c CFG mutation: the end label placed before the else body", cap[:22] + [cap[27]] + cap[23:27] + [cap[22]], cap, "capstone", False)
undef = list(cap)
undef[14] = "BIN t11, t7, ||, t99"
check("A10 undefined-temporary mutation", undef, cap, "capstone", False)
check("A11 missing instruction", cap[:5] + cap[6:], cap, "capstone", False)
check("A12 duplicated instruction", cap[:5] + [cap[5]] + cap[5:-1], cap, "capstone", False)
wrong_op = list(cap)
wrong_op[6] = "BIN t4, t3, *, t2"
check("A13a wrong operand (operands exchanged)", wrong_op, cap, "capstone", False)
wrong_lit = list(cap)
wrong_lit[5] = "CONST t3, 3"
check("A13b wrong operand (different literal)", wrong_lit, cap, "capstone", False)
wrong_oper = list(cap)
wrong_oper[19] = "BIN t14, t12, -, t13"
check("A13c wrong operator", wrong_oper, cap, "capstone", False)
check("A14 an empty candidate for a non-empty reference", [], cap, "capstone", False)
dup_def = list(prec)
dup_def[1] = "CONST t0, 3"
check("A15 duplicate temporary definition", dup_def, prec, "prec", False)
bad_label = list(ifelse)
bad_label[9] = "JUMP L_nowhere"
check("A16 jump to an undefined label", bad_label, ifelse, "if_else", False)
c.check("A17 identical Lit(1) vs Lit(true) are not confused", not eqv.valid_equivalent(ir.parse_unit(["CONST t0, 1", "PRINT t0"]), ir.parse_unit(["CONST t0, true", "PRINT t0"])))

# ---------------------------------------------------------------------------------------------------- B/C. exhaustive differential + soundness against the reference interpreter
def behaviour(lines: list[str]) -> tuple:
    r = RefInterpreter(lines).run()
    return (r["status"], tuple(r["output"]), tuple(r["symbols"].items()))


def exercise(pid: str, lines: list[str], windows: bool = True) -> None:
    base = behaviour(lines)
    variants: list[tuple[str, list[str]]] = []
    n = len(lines)
    if windows:
        # every permutation of every window of up to 5 consecutive instructions that contains no barrier
        for start in range(n):
            for width in range(2, 6):
                seg = lines[start:start + width]
                if len(seg) < width or any(ln.split()[0] in ("LABEL", "JUMP", "CJUMP") for ln in seg):
                    continue
                for perm in itertools.permutations(range(width)):
                    if perm == tuple(range(width)):
                        continue
                    variants.append((f"perm@{start}:{perm}", lines[:start] + [seg[k] for k in perm] + lines[start + width:]))
    for i in range(n):
        variants.append((f"drop{i}", lines[:i] + lines[i + 1:]))
        variants.append((f"dup{i}", lines[:i + 1] + lines[i:]))
        for j in range(i + 1, min(n, i + 4)):
            variants.append((f"swap{i},{j}", swap(lines, i, j)))
    for tag, cand in variants:
        prod = eqv.valid_equivalent(unit_of(cand, pid), unit_of(lines, pid))
        rf = ref_valid_equivalent(cand, lines)
        STATS["variants"] += 1
        STATS["accepted" if prod else "rejected"] += 1
        if prod != rf:
            STATS["disagree"] += 1
            c.check(f"B {pid} {tag}: production and reference agree", False, f"production {prod}, reference {rf}")
        if prod and behaviour(cand) != base:
            STATS["unsound"] += 1
            c.check(f"C {pid} {tag}: an accepted variant behaves identically under the reference interpreter", False)
        if not prod and cand != lines and behaviour(cand) == base and rf is False:
            pass


for pid in ("prec", "assign", "multi_print", "shadow", "if_else", "two_vars", "mixed", "divzero"):
    exercise(pid, lines_of(pid))
exercise("capstone", cap, windows=False)
c.check("B1: production and the independent reference agree on every variant", STATS["disagree"] == 0, str(STATS["disagree"]))
c.check("C1: every accepted variant behaves identically under the reference interpreter (soundness)", STATS["unsound"] == 0, str(STATS["unsound"]))
c.check("B2: the grid is meaningful: thousands of variants, with both accepted and rejected ones", STATS["variants"] > 3000 and STATS["accepted"] > 100 and STATS["rejected"] > 1000, str(STATS))

# ---------------------------------------------------------------------------------------------------- D. pieces, provenance, repairs, wording
canon = P.build_program(F.source_of("capstone")).unit
ci = canon.instructions
piece_a = [ci[n] for n in (0, 1, 2, 3)]
a_swapped = [ci[2], ci[3], ci[0], ci[1]]
c.check("D1: a piece accepts its independent declarations in the other order", ui.judge_sequence(a_swapped, piece_a, mode="equivalent")["solved"])
c.check("D2: ... and rejects them in the canonical-only judge (names normalized, order not)", not ui.judge_sequence(a_swapped, piece_a, mode="canonical")["solved"])
renamed = [ir.parse_line(x) for x in ("CONST t5, 12", "WRITE S_1, t5", "CONST t6, 5", "WRITE S_4, t6")]
c.check("D3: a piece that renames its temporaries OUTSIDE the reserved set is rejected (assembled pieces must never collide)", not ui.judge_sequence(renamed, piece_a, mode="equivalent")["solved"])
c.check("D4: a piece may use the reserved temporaries in a different assignment", ui.judge_sequence([ir.parse_line(x) for x in ("CONST t1, 12", "WRITE S_1, t1", "CONST t0, 5", "WRITE S_4, t0")], piece_a, mode="equivalent")["solved"])
c.check("D5: a piece with a wrong symbol is rejected", not ui.judge_sequence([ir.parse_line(x) for x in ("CONST t0, 12", "WRITE S_4, t0", "CONST t1, 5", "WRITE S_1, t1")], piece_a, mode="equivalent")["solved"])
piece_b = [ci[n] for n in (17, 18, 19, 20)]
c.check("D6: the two operand reads of a body may be reordered, the operation's operand order may not", ui.judge_sequence([piece_b[1], piece_b[0], piece_b[2], piece_b[3]], piece_b, mode="equivalent")["solved"]
        and not ui.judge_sequence([piece_b[0], piece_b[1], ir.parse_line("BIN t14, t13, +, t12"), piece_b[3]], piece_b, mode="equivalent")["solved"])
piece_e = [ci[n] for n in (15, 16, 21, 22, 27)]
c.check("D7: the control skeleton keeps its order (barriers never move)", ui.judge_sequence(piece_e, piece_e, mode="equivalent")["solved"] and not ui.judge_sequence(swap(piece_e, 1, 2), piece_e, mode="equivalent")["solved"])
c.check("D8: an empty piece is never accepted", not ui.judge_sequence([], piece_a, mode="equivalent")["solved"])

reordered = list(ci[:])
reordered[0], reordered[1], reordered[2], reordered[3] = ci[2], ci[3], ci[0], ci[1]
matched = eqv.match_provenance(reordered, canon)
c.check("D9: provenance follows the STRUCTURAL match: reordered instructions keep the provenance of their counterparts", matched is not None and all(m.prov == ci[n].prov or m.prov.rule_id == ci[n].prov.rule_id for m, n in zip(matched, (2, 3, 0, 1) + tuple(range(4, 28)))))
unit_m = ir.IRUnit(tuple(matched), canon.symbols)
c.check("D10: a reordered unit with matched provenance passes the validator and reconciles with the source", va.validate(unit_m).valid and P.build_program(F.source_of("capstone"), unit_m).status == "SEMANTICALLY_RECONCILED")
c.check("D11: a renamed-temporary unit with matched provenance passes the validator (no false PROVENANCE_MISMATCH)", va.validate(ir.IRUnit(tuple(eqv.match_provenance(unit_of(rn_temps(cap), "capstone"), canon)), canon.symbols)).valid)
c.check("D12: provenance is never invented for a non-equivalent unit", eqv.match_provenance(unit_of(sym_bad, "capstone"), canon) is None)

src = F.source_of("if_else")
cu = P.build_program(src).unit
c.check("D13: repair_complete accepts the canonical unit", ui.repair_complete(src, cu))
c.check("D14: ... a temporary-renamed unit", ui.repair_complete(src, unit_of(rn_temps(ifelse), "if_else")))
c.check("D15: ... a label-renamed unit", ui.repair_complete(src, unit_of(rn_labels(ifelse), "if_else")))
two = P.build_program(F.source_of("prec")).unit
c.check("D16: ... a unit whose two independent constants were exchanged", ui.repair_complete(F.source_of("prec"), unit_of(swap(prec, 0, 1), "prec")))
c.check("D17: repair_complete rejects the unit with the faulty CJUMP deleted (valid, same output on this input, NOT equivalent)", not ui.repair_complete(src, faults.apply_edit(faults.inject(cu, faults.Fault(faults.SWAPPED_BRANCH_TARGETS, 5)), faults.Edit(faults.DELETE, 5))))
c.check("D18: ... swapped branch targets", not ui.repair_complete(src, faults.inject(cu, faults.Fault(faults.SWAPPED_BRANCH_TARGETS, 5))))
c.check("D19: ... a wrong symbol", not ui.repair_complete(F.source_of("shadow"), faults.inject(P.build_program(F.source_of("shadow")).unit, faults.Fault(faults.WRONG_SYMBOL, 4, "S_1"))))
c.check("D20: ... a dependent reorder that still prints the same thing on this input", not ui.repair_complete(F.source_of("assign"), unit_of(swap(assign, 1, 2), "assign")))

# wording: the contract is stated for every task kind, and no stage claims 'multiple answers' while grading canonically
def _app_seq() -> None:
    import streamlit as st
    from components.compiler_construction import cc_arc9_m2_expressions as m2
    from components.compiler_construction import cc_arc9_m8_capstone as m8
    m2.render({"mode": "precedence_lowering", "instance_id": "W_0"})
    m8.render({"mode": "build_declarations", "instance_id": "W_1"})


at = AppTest.from_function(_app_seq, default_timeout=60)
at.run()
caps = [x.value for x in at.caption]
c.check("D21: a canonical stage says it requires the CANONICAL sequence", not at.exception and any(x.startswith("Contract - CANONICAL") for x in caps), str(at.exception))
c.check("D22: a representation stage says a VALID representation is accepted and names the reserved temporaries", any(x.startswith("Contract - VALID REPRESENTATION") and "t0, t1, t2, t3" in x or (x.startswith("Contract - VALID REPRESENTATION") and "reserved" in x) for x in caps))
c.check("D23: the canonical contract does not claim several answers are valid; the representation contract does not claim only one", all("canonical" in x.lower() and "equivalent" not in x.lower() for x in caps if x.startswith("Contract - CANONICAL")) and all("equivalent" in x.lower() for x in caps if x.startswith("Contract - VALID")))

# feedback never names the accepted alternative
def _leak_app() -> None:
    from components.compiler_construction import cc_arc9_m8_capstone as m8
    m8.render({"mode": "build_declarations", "instance_id": "L_0"})


la = AppTest.from_function(_leak_app, default_timeout=60)
la.run()
la.selectbox(key="L_0_a9_A_kind_0").select("PRINT").run()
la.selectbox(key="L_0_a9_A_a_0").select("t0")
la.button(key="L_0_a9_A_append").click().run()
la.button(key="L_0_a9_A_check").click().run()
text = " ".join(x.value for x in la.caption)
c.check("D24: feedback on a wrong piece explains the PRINCIPLE (dependency / observable behaviour) and names no instruction to swap or add", "neither depends on the other" in text and not any(w in text for w in ("Swap instruction", "swap instruction", "CONST t0, 12", "WRITE S_1")), text[-200:])
c.check("D25: the wrong piece is not accepted", la.session_state["cc_arc9_state"]["L_0"]["A"]["solved"] is False)
# ---------------------------------------------------------------------------------------------------- E. through the REAL widgets (AppTest)
def _field(at, inst, name, suffix, part, value):
    at.selectbox(key=f"{inst}_a9_{name}_{part}{suffix}").select(value)


def _fill(at, inst, name, suffix, kind, **f):
    at.selectbox(key=f"{inst}_a9_{name}_kind{suffix}").select(kind).run()
    for part, value in f.items():
        _field(at, inst, name, suffix, part, value)
    at.run()


def _repair_app() -> None:
    import streamlit as st
    from components.compiler_construction import cc_arc9_m3_temporaries as m3
    from components.compiler_construction import cc_arc9_m4_symbols as m4
    from components.compiler_construction import cc_arc9_m5_control as m5
    {"reuse": m3, "symbol": m4, "branch": m5}[st.session_state["_which"]].render({"mode": st.session_state["_mode"], "instance_id": "R_0"})


def _diagnose(at, inst, instr_text: str, invariant: str) -> None:
    at.selectbox(key=f"{inst}_a9_fix_diag_item1").select(instr_text)
    at.selectbox(key=f"{inst}_a9_fix_diag_item2").select(invariant)
    at.button(key=f"{inst}_a9_fix_diag_check").click().run()


def _repair_start(which: str, mode: str):
    at = AppTest.from_function(_repair_app, default_timeout=90)
    at.session_state["_which"], at.session_state["_mode"] = which, mode
    at.run()
    return at


def _apply(at, inst, v, edit, position, kind=None, **f):
    at.selectbox(key=f"{inst}_a9_fix_op_{v}").select(edit).run()
    at.selectbox(key=f"{inst}_a9_fix_at_{v}").select(position)
    if kind:
        _fill(at, inst, "fix", f"_v{v}", kind, **f)
    at.button(key=f"{inst}_a9_fix_apply").click().run()


def _solved(at, inst) -> bool:
    return at.session_state["cc_arc9_state"][inst]["fix"]["solved"]


# E1 valid equivalent repair (temporary RENAMED, two edits): the reused temporary is repaired by giving the second constant a different fresh name everywhere
at = _repair_start("reuse", "repair_reuse")
dup_inv = va.INVARIANTS["DUPLICATE_TEMP_DEF"]
_diagnose(at, "R_0", "2: CONST t1, 4", dup_inv)
fresh = "t5"          # a reserved spare temporary the edit menu offers (the canonical lowering uses t0..t4)
_apply(at, "R_0", 1, faults.REPLACE, "2: CONST t1, 4", ir.CONST, dest=fresh, a="4")
c.check("E1a: after ONE edit (the constant renamed but its consumer not yet rewired) the repair is not complete", not _solved(at, "R_0"))
_apply(at, "R_0", 2, faults.REPLACE, "3: BIN t3, t1, *, t2", ir.BIN, dest="t3", a="t1", op="*", b=fresh)
c.check("E1b: after the consumer is rewired the unit is a temporary-renamed equivalent of the canonical lowering and the repair COMPLETES", _solved(at, "R_0"), str(fresh))

# E2 the canonical repair also completes
at = _repair_start("reuse", "repair_reuse")
_diagnose(at, "R_0", "2: CONST t1, 4", dup_inv)
_apply(at, "R_0", 1, faults.REPLACE, "2: CONST t1, 4", ir.CONST, dest="t2", a="4")
c.check("E2: the canonical repair completes", _solved(at, "R_0"))

# E3 an equivalent-LOOKING repair that is not valid: deleting the faulty branch prints the same thing on this input, but the repair is NOT complete
at = _repair_start("branch", "swapped_targets")
_diagnose(at, "R_0", "5: CJUMP t3, L_else0, L_then0", ui.SEMANTIC_DRIFT_INVARIANT)
_apply(at, "R_0", 1, faults.DELETE, "5: CJUMP t3, L_else0, L_then0")
txt = " ".join(x.value for x in at.caption)
c.check("E3a: deleting the faulty CJUMP reconciles on this input ...", "SEMANTICALLY_RECONCILED" in txt or "MATCH" in txt, txt[-200:])
c.check("E3b: ... but the repair is NOT complete, and the page says matching output does not prove the repair", not _solved(at, "R_0") and "does not prove the repair" in txt)

# E4 wrong symbol: re-writing the READ with the same wrong symbol does not complete; the right symbol does
at = _repair_start("symbol", "wrong_symbol_fault")
_diagnose(at, "R_0", "4: READ t2, S_1", va.INVARIANTS["PROVENANCE_MISMATCH"])
_apply(at, "R_0", 1, faults.REPLACE, "4: READ t2, S_1", ir.READ, dest="t2", a="S_1  (x)")
c.check("E4a: replacing the faulty READ with the same wrong symbol does not complete the repair", not _solved(at, "R_0"))
_apply(at, "R_0", 2, faults.REPLACE, "4: READ t2, S_1", ir.READ, dest="t2", a="S_4  (x)")
c.check("E4b: the right symbol completes it", _solved(at, "R_0"))

print(f"variants {STATS['variants']} (accepted {STATS['accepted']}, rejected {STATS['rejected']}); production/reference disagreements {STATS['disagree']}; unsound acceptances {STATS['unsound']}")
c.finish()
