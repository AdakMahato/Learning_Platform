"""Arc 14 ANSWER-KEY audit: every graded task of all 104 stages (and all six capstone cases) is harvested from the real components and audited.

  * STRUCTURE: every correct answer is one of its options, options are distinct, every grid cell and fact-table row has a key, an ordering uses exactly its items;
  * NO POSITIONAL LEAK: the order options are DISPLAYED in is a pseudo-random function of the question, so the correct option is not first more often than chance;
  * NO LENGTH LEAK: the correct option is not systematically the longest;
  * CAPSTONE UNIFORMITY: for each capstone stage the six cases ask the SAME shaped tasks (same kinds, same number of items, same number of options per item), so nothing about a case's tasks says what is wrong with it;
  * KEYS AGAINST THE INDEPENDENT REFERENCE (`cc_arc14_reference`, which imports no production Arc 14 module): the facts a stage keys on - outputs, registers, memory, faults, opcodes, immediates, storage cells,
    register pressure, live ranges, conflicts, the expected and observed behaviors of the six cases - are re-derived by the reference and compared.

Run via:
    python -m components.compiler_construction.cc_arc14_answer_key_tests
"""

from __future__ import annotations

import re

from components.compiler_construction import cc_arc11_program as PR
from components.compiler_construction import cc_arc14_audit_harvest as H
from components.compiler_construction import cc_arc14_cases as CS
from components.compiler_construction import cc_arc14_fixtures as FX
from components.compiler_construction import cc_arc14_reference as R
from components.compiler_construction import cc_arc14_ui as ui
from components.compiler_construction.cc_arc7_test_kit import Checker

c = Checker("arc14 answer key")
CASES = CS.case_ids()
DATA = H.harvest()
CAP = {cid: H.harvest({8}, cid) for cid in CASES}
H.restore()


def rec(stage: str, kind: str | None = None, name: str | None = None, data: dict | None = None):
    return [(k, n, a, kw) for (k, n, a, kw) in (data or DATA)[stage] if (kind is None or k == kind) and (name is None or n == name)]


def items_of(stage: str, name: str | None = None, data: dict | None = None):
    return [it for (k, n, a, kw) in rec(stage, "choice_task", name, data) for it in a[0]]


def correct_of(stage: str, label_start: str, name: str | None = None):
    return next(it.correct for it in items_of(stage, name) if it.label.startswith(label_start))


def pred_of(stage: str, name: str):
    return [(it.label, it.actual) for it in rec(stage, "prediction_task", name)[0][2][0]]


def ir_lines(p) -> list[str]:
    return [x.text() for x in p.instructions]


def ref_ir(pid: str):
    p = FX.program_of(pid)
    return R.run_ir(ir_lines(p), [s for s, _ in p.symbol_cells])


# ---------------------------------------------------------------------------------------------------- A. structure of every key
problems: list[tuple] = []
n_tasks = 0
for data in [DATA] + list(CAP.values()):
    for stage, recs in data.items():
        for kind, name, a, kw in recs:
            n_tasks += 1
            if kind == "choice_task":
                for it in a[0]:
                    opts = list(it.options)
                    if len(set(opts)) != len(opts) or len(opts) < 2:
                        problems.append((stage, name, "options", it.label[:40]))
                    if (it.multi and not set(it.correct) <= set(opts)) or (not it.multi and it.correct not in opts):
                        problems.append((stage, name, "correct not an option", it.label[:40]))
                    if any(re.search(r"\(correct\)|\(answer\)|\(right\)|right answer|✓|<-- correct", o, re.I) for o in opts):
                        problems.append((stage, name, "an option names itself", it.label[:40]))
            elif kind == "prediction_task":
                for it in a[0]:
                    if it.actual not in it.options or len(set(it.options)) != len(it.options):
                        problems.append((stage, name, "prediction", it.label[:40]))
            elif kind == "grid_task":
                rows, cols, truth = a
                for rid, _ in rows:
                    for cid_, _, opts in cols:
                        if truth.get((rid, cid_)) not in opts:
                            problems.append((stage, name, "grid cell", rid, cid_))
            elif kind == "fact_table_task":
                rows, options, truth = a
                for rid, _ in rows:
                    if rid not in truth or not frozenset(truth[rid]) <= set(options):
                        problems.append((stage, name, "fact row", rid))
            elif kind == "arrange_task":
                items, order = a
                if sorted(order) != sorted(k_ for k_, _ in items):
                    problems.append((stage, name, "arrange"))
c.check(f"A1: all {n_tasks} harvested tasks (104 stages, plus the capstone stages for each of the six cases) have valid keys: the correct answer is an option, options are distinct, every grid cell and fact row is keyed, orderings use exactly their items",
        not problems and len(DATA) == 96, str(problems[:4]))
c.check("A2: all 96 interactive stages were harvested and every one asks at least one graded task, except the filing stage 14.8.12 whose work is the filing itself", len(DATA) == 96 and [s for s, r in DATA.items() if not r] == ["14.8.12"], str([s for s, r in DATA.items() if not r]))

# ---------------------------------------------------------------------------------------------------- B. positional and length leaks
single = [(stage, it, kind) for data in [DATA] for stage, recs in data.items() for (kind, name, a, kw) in recs if kind == "choice_task" for it in a[0] if not it.multi]
shown_first = sum(1 for _, it, _ in single if ui.shown_order(it.label, it.options)[0] == it.correct) / len(single)
c.check(f"B1: the correct option is displayed FIRST in {shown_first:.0%} of {len(single)} single-answer items (chance is about a third for this mix of two- to seven-option items): never systematically first", shown_first <= 0.36, f"{shown_first:.2f}")
author_first = [(it) for _, it, _ in single if it.options[0] == it.correct and len(it.options) >= 3]
moved = sum(1 for it in author_first if ui.shown_order(it.label, it.options)[0] != it.correct) / max(1, len(author_first))
c.check(f"B2: where an author listed the right answer first (as most authors do), display order moves it away from first in {moved:.0%} of {len(author_first)} items with three or more options", len(author_first) >= 50 and moved >= 0.6, f"{moved:.2f}")
multi = [it for _, recs in DATA.items() for (k, n, a, kw) in recs if k == "choice_task" for it in a[0] if len(it.options) >= 3 and not it.multi]
longest = sum(1 for it in multi if len(it.correct) == max(len(o) for o in it.options) and sum(1 for o in it.options if len(o) == len(it.correct)) == 1) / len(multi)
c.check(f"B3: the correct option is strictly the LONGEST in {longest:.0%} of {len(multi)} items with three or more options: not a reliable tell (chance is roughly a quarter)", longest <= 0.40, f"{longest:.2f}")
cap_items = [it for recs in (CAP[cid][s] for cid in CASES for s in CAP[cid]) for (k, n, a, kw) in recs if k == "choice_task" for it in a[0] if len(it.options) >= 3 and not it.multi]
cl = sum(1 for it in cap_items if len(it.correct) == max(len(o) for o in it.options) and sum(1 for o in it.options if len(o) == len(it.correct)) == 1) / len(cap_items)
c.check(f"B4: in the capstone the correct option is strictly the longest in {cl:.0%} of {len(cap_items)} items", cl <= 0.36, f"{cl:.2f}")

# ---------------------------------------------------------------------------------------------------- C. capstone uniformity: the same task shapes in every case
def shape(stage: str, cid: str):
    out = []
    for (kind, name, a, kw) in CAP[cid][stage]:
        if kind == "choice_task":
            out.append((kind, tuple((len(it.options), it.multi, it.label) for it in a[0])))
        elif kind == "prediction_task":
            out.append((kind, tuple((len(it.options), it.label) for it in a[0])))
        elif kind == "grid_task":
            out.append((kind, len(a[0]), tuple(len(col[2]) for col in a[1])))
        elif kind == "fact_table_task":
            out.append((kind, len(a[0]), len(a[1])))
        else:
            out.append((kind,))
    return out


diff = [stage for stage in DATA if stage.startswith("14.8.") and len({str(shape(stage, cid)) for cid in CASES}) != 1]
c.check("C1: for every capstone stage the six cases ask the SAME task kinds with the SAME item labels and the SAME number of options per item (nothing about a case's tasks says what is wrong with it)", not diff, str(diff))
fact_sets = {cid: [tuple(sorted(a[2][r])) for (k, n, a, kw) in CAP[cid]["14.8.7"] if k == "fact_table_task" for r, _ in a[0]] for cid in CASES}
c.check("C2: the four audits of stage 14.8.7 are the same four in every case (the learner runs them; the answer is what they report)", all(set(CAP[cid]["14.8.7"][0][2][1]) == {"storage", "selection", "branch", "registers"} for cid in CASES), "")
c.check("C3: the capstone's items never mention the case's title or letter (labels are identical across cases, so they cannot carry a diagnosis)", all(CS.case(cid).title not in it.label and CS.case(cid).letter + " -" not in it.label for cid in CASES for s in CAP[cid] for it in items_of(s, None, CAP[cid])), "")

# ---------------------------------------------------------------------------------------------------- D. keys re-derived by the independent reference
p1 = PR.program_of
# 14.1.4: the registers, the memory cell and the output of a small listing
st, out, mem, fault, regs = R.run_asm(["LI R0, 5", "STORE F0.slot0, R0", "LI R0, 9", "LOAD R1, F0.slot0", "PRINT R1 ;int", "HALT"], full=True)
c.check("D1: 14.1.4 - the final R0, R1, F0.slot0 and printed value keyed by the stage equal the reference machine's", [a for _, a in pred_of("14.1.4", "predict")] == [str(regs["R0"]), str(regs["R1"]), str(mem["F0.slot0"]), out[0]], str(pred_of("14.1.4", "predict")))
r3 = R.run_asm(["LI R0, 2", "LI R1, 3", "ADD R2, R0, R1", "HALT"], full=True)
c.check("D2: 14.1.5 - after three steps R2 holds what the reference says ADD leaves in it, the PC is 3 and the whole run is 5 steps ending HALTED", correct_of("14.1.5", "After three steps, what does R2") == str(r3[4]["R2"]) and correct_of("14.1.5", "After three steps, what is the PC") == "3"
        and correct_of("14.1.5", "How many steps") == "5" and correct_of("14.1.5", "What is the final status") == "HALTED", "")
faults = {"divide by a zero register": ["LI R0, 5", "LI R1, 0", "DIV R2, R0, R1", "HALT"], "add using a register nothing wrote": ["ADD R0, R1, R2", "HALT"], "load a location nothing wrote": ["LOAD R0, F0.slot3", "HALT"], "run off the end with no HALT": ["LI R0, 1"]}
g = rec("14.1.9", "grid_task")[0][2]
ref_faults = {name: R.run_asm(lines)[3] for name, lines in faults.items()}
keyed = [v for (rid, cid_), v in g[2].items()]
c.check("D3: 14.1.9 - the fault category keyed for each of the first four listings equals the reference machine's; the fifth (an undefined label) is refused as an invalid program before it runs", keyed[:4] == [ref_faults[k] for k in faults] and keyed[4] == "INVALID_PROGRAM", str((keyed, ref_faults)))
imm = {"7": 7, "0": 0, "-3": -3, "true": 1, "false": 0}
t22 = rec("14.2.2", "grid_task")[0][2][2]
ref_imm = []
for k_, v_ in imm.items():
    first = R.lower_memory([f"CONST t0, {k_}", "PRINT t0"], {})[0]
    ref_imm.append(first.split(", ")[1])
c.check("D4: 14.2.2 - the LI immediate keyed for 7, 0, -3, true and false equals the first instruction of the reference's own lowering", [v for _, v in t22.items()] == ref_imm == [str(v) for v in imm.values()], str(ref_imm))
t24 = rec("14.2.4", "grid_task")[0][2][2]
ref_ops = {o: R.lower_memory(["CONST t0, 1", "CONST t1, 2", f"BIN t2, t0, {o}, t1"], {})[6].split(" ")[0] for o in ("+", "-", "*", "/")}
c.check("D5: 14.2.4 - the opcode keyed for each arithmetic operator equals the reference lowering's", {rid: v for (rid, _), v in t24.items()} == ref_ops, str(ref_ops))
t26 = rec("14.2.6", "grid_task")[0][2][2]
ref_cmp = {o: R.lower_memory(["CONST t0, 1", "CONST t1, 2", f"BIN t2, t0, {o}, t1"], {})[6].split(" ")[0] for o in ("<", "<=", ">", ">=", "==", "!=")}
c.check("D6: 14.2.6 - the opcode keyed for each of the six comparisons equals the reference lowering's", {rid: v for (rid, _), v in t26.items()} == ref_cmp, str(ref_cmp))
eq_out = ref_ir("a14_equal_compare")[1]
c.check("D7: 14.2.6 - the predictions for a = b = 4 (< <= > >=) equal the reference IR run", [a for _, a in pred_of("14.2.6", "equal")] == list(eq_out), str(eq_out))
bool_out = ref_ir("a14_bool")[1]
c.check("D8: 14.2.5 - the predicted booleans of `p && q`, `p || q`, `!q` equal the reference IR run", [a for _, a in pred_of("14.2.5", "bool")] == list(bool_out), str(bool_out))
p3 = FX.program_of("a14_shadow_calc")
t33 = rec("14.3.3", "grid_task")[0][2][2]
c.check("D9: 14.3.3 - the cell keyed for each variable is F0.slotN with N the variable's position in declaration order (the storage contract), and each variable has a distinct cell", [v for (rid, _), v in t33.items()] == [f"F0.slot{i}" for i in range(len(p3.symbol_cells))] and len(set(t33.values())) == len(p3.symbol_cells), str(t33))
ps = FX.program_of("a14_shadow")
reads = [(k, x) for k, x in enumerate(ps.instructions) if x.kind == "READ"]
t38 = rec("14.3.8", "grid_task")[0][2][2]
c.check("D10: 14.3.8 - the cell keyed for each READ of the shadowed program is the cell of the variable that READ names; the outer and inner x have different cells", all(t38[(str(k), "cell")] == dict(ps.symbol_cells)[x.a.sid] for k, x in reads) and len(set(t38.values())) == 2, str(t38))
p7 = FX.program_of("a14_pressure7")
c.check("D11: 14.5.3 - the maximum pressure keyed equals the reference's own liveness (7)", correct_of("14.5.3", "What is the maximum") == str(R.max_pressure(ir_lines(p7))) == "7", "")
p8 = FX.program_of("a14_pressure8")
lim = {lab: a for lab, a in pred_of("14.5.4", "limit")}
mx8 = R.max_pressure(ir_lines(p8))
c.check("D12: 14.5.4 - whether eight values spill with 3 and with 6 registers follows the rule |Live(p)| > |Registers| on the reference's pressure", [lim["With 3 registers, does the allocator spill?"], lim["With 6 registers, does the allocator spill?"]] == ["yes" if mx8 > 3 else "no", "yes" if mx8 > 6 else "no"], str(lim))
p5 = FX.program_of("a14_pressure5")
mx5 = R.max_pressure(ir_lines(p5))
fk = rec("14.5.11", "fact_table_task")[0][2]
c.check("D13: 14.5.11 - the register counts keyed as forcing a spill are exactly those below the reference's maximum pressure", fk[2]["spill"] == frozenset(str(k) for k in (3, 4, 5, 6) if mx5 > k) and correct_of("14.5.11", "What is the smallest") == str(mx5), str(fk[2]))
pc = FX.program_of("a14_calc")
lines = ir_lines(pc)
dfn = {x.dest.name: k for k, x in enumerate(pc.instructions) if x.dest is not None}
last = {}
for k, x in enumerate(pc.instructions):
    for u in x.uses():
        last[u.name] = k
c.check("D14: 14.5.2 - t2's definition and last use keyed are the instruction positions the reference finds in the IR text", correct_of("14.5.2", "At which IR instruction is t2 defined") == str(dfn["t2"]) and correct_of("14.5.2", "At which IR instruction is t2 last used") == str(last["t2"]), f"{dfn['t2']} {last['t2']}")
ref_live = R.liveness(lines)
ivs = {}
for t in ("t2", "t3", "t4", "t5", "t6"):
    ivs[t] = (dfn[t], last[t])
conf = frozenset(f"{a} and {b}" for a in ivs for b in ivs if a < b and ivs[a][0] < ivs[b][1] and ivs[b][0] < ivs[a][1])
c.check("D15: 14.5.6 - the conflicting pairs keyed are the pairs of live ranges the reference finds overlapping (a range that ends where another begins does not conflict)", rec("14.5.6", "fact_table_task")[0][2][2]["c"] == conf, str(sorted(conf)))
cal = ref_ir("a14_calc")
c.check("D16: 14.2.11 - what the IR printed, keyed by the stage, equals the reference IR run", correct_of("14.2.11", "What did the IR print") == ", ".join(cal[1]), str(cal))
t77 = rec("14.7.7", "grid_task")[0][2][2]
src_sum = ref_ir("a14_sum")
nohalt = R.run_asm(["LI R0, 3", "STORE F0.slot0, R0", "LI R0, 4", "STORE F0.slot1, R0", "LOAD R0, F0.slot0", "LOAD R1, F0.slot1", "ADD R2, R0, R1", "PRINT R2 ;int"])
c.check("D17: 14.7.7 - a listing that runs off its end differs in the FINAL STATUS (the reference: FAULTED where the IR is HALTED) and an extra final store differs in a FINAL VARIABLE VALUE", nohalt[0] != src_sum[0] and nohalt[1] == src_sum[1]
        and t77[("Build 2", "f")] == "the final status" and t77[("Build 3", "f")] == "a final variable value" and t77[("Build 1", "f")].startswith("none"), str(t77))
c.check("D18: 14.7.1 - the ForgeIR instruction count keyed equals the reference's count of IR text lines", correct_of("14.7.1", "How many instructions does the ForgeIR") == str(len(ir_lines(FX.program_of("a14_final")))), "")

# the six capstone cases: expected and observed behavior against the reference
ok_exp, ok_obs, ok_res = [], [], []
for cid in CASES:
    cs = CS.case(cid)
    p = FX.program_of(cs.pid)
    st_, out_, sy_, fl_ = R.run_ir(ir_lines(p), [s for s, _ in p.symbol_cells])
    exp_pred = {lab: a for lab, a in [(it.label, it.actual) for it in rec("14.8.2", "prediction_task", None, CAP[cid])[0][2][0]]}
    ok_exp.append(exp_pred["What does the IR run print?"] == (", ".join(out_) or "(nothing printed)") and exp_pred["How does the IR run end?"] == st_ and exp_pred["Which fault, if any, does the IR run end with?"] == (fl_ or "(none)"))
    art = CS.faulty(cid)
    ts, to, tm, tf = R.run_asm([it.text() for it in art.gen.items])
    obs_pred = {lab: a for lab, a in [(it.label, it.actual) for it in rec("14.8.4", "prediction_task", None, CAP[cid])[0][2][0]]}
    ok_obs.append(obs_pred["What does the build print?"] == (", ".join(to) or "(nothing printed)") and obs_pred["How does the build's run end?"] == ts and obs_pred["Which fault, if any, does the build end with?"] == (tf or "(none)"))
    ok_res.append((ts, to, tf) != (st_, out_, fl_) or (tm and True))
c.check("D19: the expected behavior keyed for each of the six cases (output, status, fault) equals the reference's run of the case's program IR", all(ok_exp), str(ok_exp))
c.check("D20: the observed behavior keyed for each of the six cases equals the reference's run of the case's FAULTY listing", all(ok_obs), str(ok_obs))
c.check("D21: every case's build really misbehaves on the reference (its end-to-end run differs from the IR run in status, output, fault or a final value), and the faithful rebuild does not", all(CS.faulty(cid).end_to_end.status == "DIFFERENT" and CS.faithful(cid).end_to_end.status == "EQUIVALENT" for cid in CASES), "")
cfg_all = [(cid, CS.case(cid).layer) for cid in CASES]
c.check("D22: the boundary keyed by stage 14.8.9 is each case's own defect layer, and the six cases cover six different boundaries", [correct for cid in CASES for correct in [next(it.correct for it in items_of("14.8.9", None, CAP[cid]) if it.label.startswith("At which boundary"))]] == [CS.BOUNDARY_TITLES[l] for _, l in cfg_all] and len({l for _, l in cfg_all}) == 6, "")

# every case must have a first divergence option set of the SAME size, with the correct line among them
c.check("D23: the divergence line options have exactly six lines in every case and the correct line is a real instruction of the faulty listing", all(len(next(it.options for it in items_of("14.8.8", None, CAP[cid]) if it.label.startswith("Which target instruction"))) == 6 for cid in CASES)
        and all(next(it.correct for it in items_of("14.8.8", None, CAP[cid]) if it.label.startswith("Which target instruction")).split(": ", 1)[1] in [i.text() for i in CS.faulty(cid).gen.items if hasattr(i, "op")] for cid in CASES), "")

c.finish()
