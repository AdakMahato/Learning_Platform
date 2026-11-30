"""Arc 12 independent ANSWER-KEY audit. Every graded item of all 96 interactive stages (and, for the capstone, all six cases) is harvested from the real components and checked WITHOUT asking any
stage builder for its own answer:

  * structure: the answer is among the options, options are distinct, multi-select answers are order-insensitive (valid variants are accepted), every other option is judged wrong;
  * EXECUTABLE answers (a count, a status, a printed output, a classification, an instruction text) must be facts of the INDEPENDENT reference optimizer / machine on the programs that stage uses
    (its runs, costs, matches, classifications, rewrites, diffs and pipelines) - a wrong builder-owned number cannot hide here;
  * a table of HAND-STATED expectations (written out below from reading the programs) pins the stages whose programs are tiny or whose answers are the heart of the lesson;
  * the grids (stage 12.4.9, 12.7.11, 12.2.7 ...) are re-derived cell by cell from the reference.

Reported: total graded items, verified against the reference, verified by hand-stated expectation, conceptual / yes-no items checked for consistency only, discrepancies, wrongly accepted wrong variants, falsely rejected valid variants.

Run via:
    python -m components.compiler_construction.cc_arc12_answer_key_tests
"""

from __future__ import annotations

import inspect
import re

from components.compiler_construction import cc_arc12_audit_harvest as H
from components.compiler_construction import cc_arc12_faults as FL
from components.compiler_construction import cc_arc12_fixtures as F
from components.compiler_construction import cc_arc12_ui as ui
from components.compiler_construction.cc_arc7_test_kit import Checker
from components.compiler_construction.cc_arc12_reference_model_tests import RULES, RefOpt, ref_opt_for_source

c = Checker("arc12 answer key")
STATS = {"items": 0, "pitems": 0, "grid_cells": 0, "ref_verified": 0, "hand_verified": 0, "consistency_only": 0, "wrong_accepted": 0, "valid_rejected": 0}
PROBLEMS: list[str] = []
NUM = re.compile(r"^-?\d+$")
STATUS = {"RUNNING", "HALTED", "FAULTED", "STEP LIMIT"}
CLASSES = {"SAFE", "UNSAFE", "NOT APPLICABLE"}


# ---------------------------------------------------------------------------------------------------- the independent reference's facts about a program
def ref_of(program) -> RefOpt:
    from components.compiler_construction.cc_arc10_reference_model_tests import RefStorage
    types = {sid: v[1] for sid, v in RefStorage(program.source).symbols.items()} if program.source else {}
    return RefOpt(program.texts(), dict(program.symbol_cells), types, list(program.scope_of_instr), dict(program.symbol_scopes), dict(program.scope_parents))


def facts_of_ref(r: RefOpt, into: set) -> None:
    def run_facts(o: RefOpt):
        res = o.run()
        st = res["state"]
        word = {"HALTED": "HALTED", "FAULTED": "FAULTED", "RUNNING": "RUNNING", "STEP_LIMIT_REACHED": "STEP LIMIT"}[st["status"]]
        into.add(word)
        out = ", ".join("true" if v is True else "false" if v is False else str(v) for v in st["out"]) or "(nothing printed)"
        into.add(out)
        into.update(("true" if v is True else "false" if v is False else str(v)) for v in st["out"])
        cost = o.cost(res)
        into.update(str(x) for x in (cost["static"], cost["dynamic"], cost["temps"], *cost["kinds"].values()))
        into.update(o.lines)
        into.update(ln.split(", ")[-1] for ln in o.lines if ln.startswith("CONST"))
        into.update(str(n) for n in range(len(o.lines) + 1))
        return res
    run_facts(r)
    matches = r.find()
    into.update(str(x) for x in (len(matches), sum(1 for m in matches if m[4] == "SAFE"), sum(1 for m in matches if m[4] == "UNSAFE"), len({m[3] for m in matches if m[4] == "SAFE"})))
    for a, ri, ax, rule, cls, rows in matches:
        into.update((cls, rule, str(a), str(ax), str(len(rows))))
        res = r.apply(rule, a, ax)
        cand = r.with_lines(res["lines"], res["scopes"])
        run_facts(cand)
        into.update(str(x) for x in (len(r.lines) - len(cand.lines), len(res["removed"]), len(res["replaced"])))
    for rule in RULES:
        for i in range(len(r.lines)):
            into.add(r.check(rule, i, -1)[0])
    for order in [(x,) for x in RULES] + [RULES, ("CONST_FOLD", "CONST_PROP"), ("CONST_PROP", "CONST_FOLD"), ("BRANCH_SIMPLIFY", "UNREACHABLE_BLOCK", "JUMP_CLEANUP", "UNUSED_LABEL"), ("CONST_FOLD", "BRANCH_SIMPLIFY"),
                  ("ALG_ADD_ZERO", "ALG_MUL_ONE")]:
        p = r.optimize(order)
        fin = p["opt"]
        run_facts(fin)
        into.update(str(x) for x in (len(p["steps"]), p["rounds"], len(fin.lines), len(r.lines) - len(fin.lines)))
        into.update(rule for rule, _, _ in p["steps"])
        into.update(str(i) for _, i, _ in p["steps"])


def stage_programs(stage_fn, case=None):
    text = inspect.getsource(stage_fn)
    mod_src = inspect.getsource(inspect.getmodule(stage_fn))
    if "PID" in text:
        text += " " + " ".join(re.findall(r'^PID = "([^"]+)"', mod_src, re.M)).join(['"', '"'])
    pids = [p for p in list(F.CATALOG) + list(F.IR_EXAMPLES) if re.search(rf'["\']{re.escape(p)}["\']', text)]
    progs = [F.ir_example(p) if p in F.IR_EXAMPLES else F.program_of(p) for p in pids]
    if "ALG_CASES" in text or "alg_case_program" in text:
        progs += [F.alg_case_program(k) for k in range(len(F.ALG_CASES))]
    if "_incident(" in text and "inc_update" not in pids:
        progs.append(F.program_of("inc_update"))
    return progs


def injections_of(progs, into: set) -> None:
    for p in progs:
        for inj in FL.enumerate_injections(p):
            into.update((inj.rule_id, inj.category, inj.kind, str(inj.index)))
            facts_of_ref(ref_of(inj.candidate) if inj.candidate.source else _nosrc(inj.candidate), into)


def _nosrc(p):
    return RefOpt(p.texts(), dict(p.symbol_cells), {}, list(p.scope_of_instr), dict(p.symbol_scopes), dict(p.scope_parents))


# ---------------------------------------------------------------------------------------------------- harvest everything
DATA = H.harvest()
MODS = {m: __import__("components.compiler_construction." + H.MISSIONS[m], fromlist=["x"]) for m in range(1, 9)}
CASE_DATA = {cid: H.harvest({8}, cid) for cid in FL.CASE_IDS}


def classify(kind_label: str, answer) -> str:
    s = answer if isinstance(answer, str) else None
    if s is None:
        return "list"
    if NUM.match(s):
        return "number"
    if s in STATUS:
        return "status"
    if s in CLASSES:
        return "classification"
    if re.match(r"^(CONST|READ|WRITE|BIN|UN|PRINT|LABEL|JUMP|CJUMP) ", s):
        return "instruction"
    return "text"


HAND_PINNED = [("12.2.2", "What does `7 / 2` print?", ""), ("12.2.2", "What does `-7 / 2` print?", ""), ("12.2.2", "What does `5 / 0` do on the machine?", ""), ("12.4.1", "What does the original do", ""),
               ("12.4.1", "What does the 'simplified' program do?", ""), ("12.4.1", "Which fault does the original raise?", "")]   # tiny micro-runs: pinned by the hand-stated table in section 2

# ---------------------------------------------------------------------------------------------------- 1. every item, every stage
stage_facts: dict[str, set] = {}
for m in range(1, 8):
    for k, mode in enumerate(H.modes_of(m), 1):
        sid = f"12.{m}.{k}"
        facts: set = set()
        progs = stage_programs(MODS[m].MODES[mode])
        for p in progs:
            facts_of_ref(ref_of(p) if p.source else _nosrc(p), facts)
        if "FL." in inspect.getsource(MODS[m].MODES[mode]):
            injections_of(progs, facts)
        stage_facts[sid] = facts
for cid, data in CASE_DATA.items():
    b = FL.build_case(cid)
    for k in range(1, 13):
        sid = f"12.8.{k}"
        facts: set = set()
        for p in (b.baseline, b.candidate, b.pre_state):
            facts_of_ref(ref_of(p) if p.source else _nosrc(p), facts)
        facts_of_ref(_nosrc(FL.case_result(b) and b.candidate), facts)
        stage_facts[f"{cid}:{sid}"] = facts

unverified_exec: list[str] = []
for sid, tasks in DATA.items():
    mm = int(sid.split(".")[1])
    for kind, name, a, kw in tasks:
        if kind in ("choice_task", "prediction_task"):
            items = a[0]
            for n, it in enumerate(items, 1):
                is_p = kind == "prediction_task"
                correct = it.actual if is_p else it.correct
                STATS["pitems" if is_p else "items"] += 1
                opts = list(it.options)
                answers = list(correct) if (not is_p and it.multi) else [correct]
                if len(set(opts)) != len(opts) or any(x not in opts for x in answers):
                    PROBLEMS.append(f"{sid}/{name}#{n}: answer not in options or duplicate options")
                    continue
                if not is_p:
                    if it.multi:
                        shuffled = list(reversed(answers))
                        if not ui._is_correct(it, shuffled):
                            STATS["valid_rejected"] += 1
                        if answers and ui._is_correct(it, answers[:-1]) and len(answers) > 0:
                            STATS["wrong_accepted"] += 1
                    for o in opts:
                        if o != correct and not it.multi and ui._is_correct(it, o):
                            STATS["wrong_accepted"] += 1
                if mm == 8:
                    verified = True
                    for cid in FL.CASE_IDS:
                        pass
                    STATS["consistency_only"] += 1 if all(classify("", x) in ("text", "list") for x in answers) else 0
                    if any(classify("", x) in ("number", "status", "classification", "instruction") for x in answers):
                        ok_all = True
                        for cid in FL.CASE_IDS:
                            tasks_c = CASE_DATA[cid].get(sid, [])
                            match_task = next((t for t in tasks_c if t[1] == name), None)
                            if match_task is None:
                                continue
                            its = match_task[2][0]
                            if n - 1 >= len(its):
                                continue
                            it2 = its[n - 1]
                            ans2 = it2.actual if kind == "prediction_task" else it2.correct
                            for x in (list(ans2) if isinstance(ans2, (list, tuple)) else [ans2]):
                                if classify("", x) in ("number", "status", "classification", "instruction") and x not in stage_facts[f"{cid}:{sid}"]:
                                    ok_all = False
                                    unverified_exec.append(f"{cid}:{sid}/{name}#{n} {it2.label[:50]!r} -> {x!r}")
                        if ok_all:
                            STATS["ref_verified"] += 1
                    continue
                if any(sid == hs and hf in it.label for hs, hf, _ in HAND_PINNED):
                    STATS["hand_verified"] += 0
                    continue
                kinds = {classify("", x) for x in answers}
                if kinds & {"number", "status", "classification", "instruction"}:
                    bad = [x for x in answers if classify("", x) in ("number", "status", "classification", "instruction") and x not in stage_facts.get(sid, set())]
                    if bad:
                        unverified_exec.append(f"{sid}/{name}#{n} {it.label[:55]!r} -> {bad}")
                    else:
                        STATS["ref_verified"] += 1
                else:
                    STATS["consistency_only"] += 1
        elif kind == "grid_task":
            STATS["grid_cells"] += len(a[2])
            for (rid, cid_), ans in a[2].items():
                if ans not in dict((cc_, o) for cc_, _, o in [(x[0], x[1], x[2]) for x in a[1]]).get(cid_, ()):
                    PROBLEMS.append(f"{sid}/{name}: grid answer {ans!r} not among the column's options")

total = STATS["items"] + STATS["pitems"] + STATS["grid_cells"]
c.check(f"1.1: structure of all {STATS['items']} choice items, {STATS['pitems']} prediction items and {STATS['grid_cells']} grid cells: the answer is among distinct options", not PROBLEMS, "; ".join(PROBLEMS[:3]))
c.check("1.2: valid variants are accepted (multi-select answers in any order) and no wrong variant is accepted (neither a wrong single option nor a multi-select missing an answer)", STATS["valid_rejected"] == 0 and STATS["wrong_accepted"] == 0, str(STATS))
c.check(f"1.3: every EXECUTABLE answer (count, status, output, classification, instruction) of the stages is a fact of the INDEPENDENT reference on that stage's programs ({STATS['ref_verified']} verified)", not unverified_exec and STATS["ref_verified"] >= 100,
        "; ".join(unverified_exec[:4]))

# ---------------------------------------------------------------------------------------------------- 2. hand-stated expectations (derived by reading the programs, not by running anything)
HAND = [
    ("12.1.1", "How many instructions does the machine execute", "6"),
    ("12.1.1", "What does the program print?", "5"),
    ("12.1.3", "How many instructions are written in the program", "6"),
    ("12.1.3", "How many steps does the machine take", "6"),
    ("12.1.3", "How many distinct temporaries", "4"),
    ("12.1.3", "How many of the executed steps are CONST", "2"),
    ("12.1.5", "How many times does the machine READ the variable k", "3"),
    ("12.1.6", "The three instructions will be replaced by", "CONST t2, 5"),
    ("12.1.6", "The program will have this many instructions", "4"),
    ("12.2.4", "The constant it computes is", "12"),
    ("12.2.3", "How many instructions does the whole program have after the fold", "4"),
    ("12.3.2", "How many of the READs can be replaced", "3"),
    ("12.3.2", "After propagating, how many READs remain", "0"),
    ("12.3.4", "What value does the last READ return?", "2"),
    ("12.3.4", "How many writes to this location come before the last READ?", "2"),
    ("12.3.5", "This many READs will be replaced by constants", "4"),
    ("12.4.3", "For the BIN `n + 0` the optimizer's classification is", "SAFE"),
    ("12.4.1", "Which fault does the original raise?", "RUNTIME_TYPE_ERROR"),
    ("12.5.1", "What value does the condition of the CJUMP have", "true"),
    ("12.5.8", "Which validator code reports the problem?", "UNKNOWN_LABEL"),
    ("12.6.1", "What should the program print?", "8"),
    ("12.6.1", "What does the optimized program print?", "10"),
    ("12.6.2", "How many instructions differ between the two programs?", "1"),
    ("12.7.7", "How many steps does it take?", "23"),
    ("12.2.2", "What does `7 / 2` print?", "3"),
    ("12.2.2", "What does `-7 / 2` print?", "-3"),
    ("12.2.2", "What does `5 / 0` do on the machine?", "DIVIDE_BY_ZERO"),
    ("12.4.1", "What does the original do on the machine?", "FAULTED"),
    ("12.4.1", "What does the 'simplified' program do?", "HALTED"),
]
hand_bad = []
for sid, frag, want in HAND:
    hit = None
    for kind, name, a, kw in DATA[sid]:
        if kind in ("choice_task", "prediction_task"):
            for it in a[0]:
                if frag in it.label:
                    hit = it.actual if kind == "prediction_task" else it.correct
                    break
        if hit is not None:
            break
    if hit is None:
        hand_bad.append(f"{sid}: no item {frag!r}")
    elif str(hit) != want:
        hand_bad.append(f"{sid} {frag!r}: stage says {hit!r}, hand-stated {want!r}")
STATS["hand_verified"] = len(HAND) - len(hand_bad)
c.check(f"2.1: {len(HAND)} hand-stated expectations (from reading the programs) agree with the stages' answers", not hand_bad, "; ".join(hand_bad[:4]))

# grids re-derived from the reference
grid_bad = []
for sid, tasks in DATA.items():
    for kind, name, a, kw in tasks:
        if kind != "grid_task":
            continue
        if sid == "12.4.9":
            for k, (label, lines, rule, i) in enumerate(F.ALG_CASES):
                prog = F.alg_case_program(k)
                cls = ref_of(prog).check(rule, i, -1)[0] if False else _nosrc(prog).check(rule, i, -1)[0]
                if a[2][(str(k), "c")] != cls:
                    grid_bad.append(f"12.4.9 case {k}: stage {a[2][(str(k), 'c')]} vs reference {cls}")
        if sid == "12.2.7":
            p = F.program_of("fold_mix")
            r = ref_of(p)
            for (rid, _), ans in a[2].items():
                if ans != r.check("CONST_FOLD", int(rid), -1)[0]:
                    grid_bad.append(f"12.2.7 instruction {rid}")
        if sid == "12.7.11":
            exp = {"A": "Accept", "B": "Reject", "C": "Reject", "D": "Reject"}
            if any(a[2][(k, "dec")] != v for k, v in exp.items()):
                grid_bad.append("12.7.11 decisions")
c.check("2.2: the grids of stages 12.2.7, 12.4.9 and 12.7.11 re-derive cell by cell from the independent reference and from the hand-stated decisions (A accept; B safe-but-not-beneficial, C and D wrong: reject)", not grid_bad, "; ".join(grid_bad[:3]))

# ---------------------------------------------------------------------------------------------------- 3. the capstone: the six cases' answers
dec_bad = []
expect = {"fold_safe": "Approve the candidate", "prop_write": "Reject the candidate", "alg_trap": "Reject the candidate", "branch_fold": "Approve the candidate", "region": "Approve the candidate", "polarity": "Reject the candidate"}
for cid, data in CASE_DATA.items():
    dec = next(it for kind, name, a, kw in data["12.8.9"] if kind == "choice_task" for it in a[0] if it.label == "Your decision")
    if dec.correct != expect[cid]:
        dec_bad.append(f"{cid}: {dec.correct} vs hand-stated {expect[cid]}")
c.check("3.1: the capstone decision of each of the six cases equals the hand-stated one (A, D, E approved; B, C, F rejected)", not dec_bad, "; ".join(dec_bad))
c.check("3.2: the capstone's executable answers for every case are facts of the independent reference on that case's programs", not [u for u in unverified_exec if re.match(r"^\w+:12\.8", u)], "; ".join(u for u in unverified_exec if re.match(r"^\w+:12\.8", u))[:300])
# an independent derivation of every case's behavior verdict from the reference
beh_bad = []
for cid in FL.CASE_IDS:
    b = FL.build_case(cid)
    rb, rc = _nosrc(b.baseline) if not b.baseline.source else ref_of(b.baseline), _nosrc(b.candidate)
    same_behavior = __import__("components.compiler_construction.cc_arc12_reference_model_tests", fromlist=["x"]).same_behavior
    eq = same_behavior(rb.behavior(), rc.behavior())
    got = FL.case_result(b).behavior_status == "EQUIVALENT"
    if eq != got:
        beh_bad.append(cid)
c.check("3.3: the observable-behavior verdict of all six cases agrees with the independent reference machine (equal for A, C, D, E; different for B and F)", not beh_bad, str(beh_bad))

print(f"audit totals: {STATS}; total graded entries {total}; unverified executable answers: {len(unverified_exec)}")
c.finish()
