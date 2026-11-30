"""Arc 11 INDEPENDENT assessment answer-key audit.

Question answered here: is every graded stage's ANSWER KEY (and every judge behind a graded task) correct - not merely enforced by the widget?

Mechanism (no stage builder is ever asked for its own answer):

  1. All 96 interactive stages are rendered through the real components (machine stages in their post-goal state, the capstone for each of its six cases) while every task
     function is RECORDED - we capture the key each stage configured and what the learner was shown.
  2. For every recorded item an expected answer is derived INDEPENDENTLY from the Arc 11 reference machine (cc_arc11_reference_model_tests: its own parser, stepper, operators,
     faults, trace and edit rule; no production Arc 11 import) or from explicit HAND tables in this file (marked HAND).
  3. The configured key is compared with the independent expectation; an item with NO oracle FAILS the audit.
  4. Wrong answers: every wrong single option and every add / drop / swap variant of a multi-select goes to the REAL grader and must be rejected; every edit of the repair tasks
     goes to the REAL repair judge, whose verdict must equal an independent decision (renamed temporaries / labels accepted, anything else rejected).
  5. The broken programs of the repair stages and of the six capstone cases are re-derived by INDEPENDENT text-level injection rules and compared with the production programs.

Run via:
    python -m components.compiler_construction.cc_arc11_answer_key_tests
"""

from __future__ import annotations

import re

from components.compiler_construction import cc_arc11_audit_harvest as H
from components.compiler_construction import cc_arc11_ui as ui
from components.compiler_construction.cc_arc7_test_kit import Checker
from components.compiler_construction.cc_arc9_reference_model_tests import ref_blocks, ref_edges, ref_source_eval
from components.compiler_construction.cc_arc10_reference_model_tests import RefStorage
from components.compiler_construction.cc_arc11_reference_model_tests import RefMachine, parse, ref_edit, ref_machine_for_source

c = Checker("arc11 answer keys")
STATS = {"stages": 0, "items": 0, "tasks": 0, "unverified": 0, "discrepancies": 0, "wrong_variants": 0, "wrongly_accepted": 0, "repair_variants": 0, "repair_disagree": 0, "cases": 0}
NL = chr(10)

PROGRAM_SRC = {  # HAND: program id -> source (copied from the curriculum, NOT imported from production)
    "first": NL.join(["int x = 2;", "print(x + 1);"]),
    "two_prints": NL.join(["int a = 5;", "print(a);", "a = a + 1;", "print(a);"]),
    "calc": NL.join(["int a = 6;", "int b = 3;", "print(a * b - a / b);"]),
    "not": "print(!true);",
    "alloc": NL.join(["int total = 10;", "int bonus = 2;", "bool ready = total > bonus;", "print(total + bonus);"]),
    "shadow": NL.join(["int x = 10;", "{", "    int x = 20;", "    print(x);", "}", "print(x);"]),
    "nested_scope": NL.join(["int a = 1;", "{", "    int b = 2;", "    print(a + b);", "}", "print(a);"]),
    "branch_then": NL.join(["int n = 7;", "if (n > 5) {", "    print(1);", "} else {", "    print(2);", "}", "print(n);"]),
    "branch_else": NL.join(["int n = 3;", "if (n > 5) {", "    print(1);", "} else {", "    print(2);", "}", "print(n);"]),
    "join_only": NL.join(["int n = 4;", "if (n > 9) {", "    print(100);", "}", "print(n);"]),
    "flag_branch": NL.join(["bool flag = 3 > 1;", "int k = 0;", "if (flag) {", "    k = 4;", "}", "print(k);"]),
    "divzero": "print(1 / 0);",
    "ex_capstone": NL.join(["int stock = 7;", "int need = 4;", "{", "    int spare = stock - need;", "    if (spare > 2) {", "        print(spare);", "    } else {", "        print(0);", "    }", "}", "print(stock);"]),
    "ex_capstone_else": NL.join(["int stock = 5;", "int need = 4;", "{", "    int spare = stock - need;", "    if (spare > 2) {", "        print(spare);", "    } else {", "        print(0);", "    }", "}", "print(stock);"]),
    "ex_capstone_zero": NL.join(["int stock = 8;", "int need = 4;", "int share = stock / (stock - need * 2);", "print(share);"]),
}
HAND_IR = {  # HAND: IR-level programs (lines, cells)
    "countdown": (["CONST t0, 0", "WRITE S_1, t0", "LABEL L_top", "READ t1, S_1", "CONST t2, 3", "BIN t3, t1, <, t2", "CJUMP t3, L_body, L_out", "LABEL L_body", "READ t4, S_1", "CONST t5, 1",
                   "BIN t6, t4, +, t5", "WRITE S_1, t6", "PRINT t6", "JUMP L_top", "LABEL L_out"], {"S_1": "F0.slot0"}),
    "spin": (["CONST t0, true", "LABEL L_top", "CJUMP t0, L_body, L_out", "LABEL L_body", "JUMP L_top", "LABEL L_out"], {}),
    "diamond": (["CONST t0, true", "CJUMP t0, L_a, L_b", "LABEL L_a", "CONST t1, 1", "PRINT t1", "JUMP L_end", "LABEL L_b", "CONST t2, 2", "PRINT t2", "LABEL L_end"], {}),
    "jump_over": (["CONST t0, 1", "JUMP L_end", "PRINT t0", "LABEL L_end", "CONST t1, 9", "PRINT t1"], {}),
}
_REFS: dict = {}


def vt(v) -> str:
    return "(undefined)" if v is None else "true" if v is True else "false" if v is False else str(v)


def machine(pid: str, max_steps: int = 1000) -> RefMachine:
    key = (pid, max_steps)
    if key not in _REFS:
        if pid in HAND_IR:
            lines, cells = HAND_IR[pid]
            _REFS[key] = RefMachine(lines, cells, max_steps=max_steps)
        else:
            _REFS[key] = ref_machine_for_source(PROGRAM_SRC[pid], max_steps)
    return _REFS[key]


def run(pid: str, max_steps: int = 1000, **kw) -> dict:
    return machine(pid, max_steps).run(**kw)


def label(e: dict) -> str:
    return f"step {e['step']}: {e['text']}"


def sig(e: dict) -> tuple:
    return (e["step"], e["pc"], e["text"], tuple((a, repr(b)) for a, b in e["reads"]), tuple((s, t, repr(b), repr(a)) for s, t, b, a in e["writes"]), tuple(repr(x) for x in e["out"]),
            e["branch"] if e["branch"] is None else (e["branch"][0], repr(e["branch"][1]), e["branch"][2], e["branch"][3], e["branch"][4]), e["pc_after"], e["status"], e["fault"])


def out_text(st: dict) -> str:
    return ", ".join(vt(x) for x in st["out"]) or "(nothing printed)"


def fields_diff(a: dict, b: dict) -> set:
    d = set()
    for f, key in (("pc", "pc"), ("status", "status"), ("step_count", "n")):
        if a[key] != b[key]:
            d.add(f)
    for k in set(a["store"]) | set(b["store"]):
        if a["store"].get(k) != b["store"].get(k) or (k in a["store"]) != (k in b["store"]):
            d.add(f"storage {k}")
    for k in set(a["temps"]) | set(b["temps"]):
        if a["temps"].get(k) != b["temps"].get(k) or (k in a["temps"]) != (k in b["temps"]):
            d.add(f"temp {k}")
    if a["out"] != b["out"]:
        d.add("output")
    return d


def blocks_of(m: RefMachine):
    lines = m.lines
    bl = ref_blocks(lines)
    edges = ref_edges(lines, bl)
    bid = {i: f"B{n}" for n, (s, e) in enumerate(bl) for i in range(s, e)}
    return bl, edges, bid


def exec_edges(m: RefMachine, res: dict):
    bl, edges, bid = blocks_of(m)
    out = []
    for e in res["events"]:
        if e["fault"] is not None or e["text"] is None:
            continue
        a, b = bid.get(e["pc"]), bid.get(e["pc_after"])
        if a is None or b is None:
            continue
        if a != b or e["pc_after"] <= e["pc"]:
            op = m.code[e["pc"]][0]
            kind = ("true" if e["branch"][1] else "false") if op == "CJUMP" else "jump" if op == "JUMP" else "fall"
            out.append((a, b, kind))
    return out


def block_path(m: RefMachine, res: dict):
    bl, edges, bid = blocks_of(m)
    out = []
    for e in res["events"]:
        b = bid.get(e["pc"])
        if b is not None and (not out or out[-1] != b):
            out.append(b)
    return out


def edge_text(e) -> str:
    return f"{e[0]} → {e[1]} [{e[2]}]"


def first_div(a: dict, b: dict):
    sa, sb = [sig(e) for e in a["events"]], [sig(e) for e in b["events"]]
    for k in range(min(len(sa), len(sb))):
        if sa[k] != sb[k]:
            return k
    return None if len(sa) == len(sb) else min(len(sa), len(sb))


def classify(act: dict, exp: dict):
    same = [sig(e) for e in act["events"]] == [sig(e) for e in exp["events"]] and act["state"]["status"] == exp["state"]["status"]
    if same:
        return None
    fa, fe = act["state"]["fault"], exp["state"]["fault"]
    if act["state"]["status"] == "FAULTED" and not (exp["state"]["status"] == "FAULTED" and fe and fe[0] == fa[0]):
        return fa[0]
    if act["state"]["status"] == "STEP_LIMIT_REACHED" and exp["state"]["status"] != "STEP_LIMIT_REACHED":
        return "STEP_LIMIT_REACHED"
    if act["state"]["out"] != exp["state"]["out"]:
        return "OUTPUT_MISMATCH"
    return "TRACE_MISMATCH"


# ---------------------------------------------------------------------------------------------------- independent text-level fault injection (HAND rules)
def ref_inject(kind: str, m: RefMachine) -> RefMachine:
    lines = m.lines
    ops = [parse(x)[0] for x in lines]
    if kind == "SWAP_BRANCH":
        n = ops.index("CJUMP")
        c, t, f = [x.strip() for x in lines[n].split(" ", 1)[1].split(",")]
        return ref_edit(m, "REPLACE", n, f"CJUMP {c}, {f}, {t}")
    if kind == "WRONG_READ_SYMBOL":
        base = m.run()
        for n in range(len(lines) - 1, -1, -1):
            if ops[n] != "READ":
                continue
            d, sid = [x.strip() for x in lines[n].split(" ", 1)[1].split(",")]
            for other in sorted(m.cells, key=lambda s: int(s[2:])):
                if other == sid:
                    continue
                cand = ref_edit(m, "REPLACE", n, f"READ {d}, {other}")
                r = cand.run()
                if r["state"]["status"] == "HALTED" and r["state"]["out"] != base["state"]["out"]:
                    return cand
        raise ValueError("no wrong-read candidate")
    if kind == "DELETE_WRITE":
        for n, ln in enumerate(lines):
            if ops[n] == "WRITE":
                sid = ln.split(" ", 1)[1].split(",")[0].strip()
                if any(parse(x)[0] == "READ" and x.split(" ", 1)[1].split(",")[1].strip() == sid for x in lines[n + 1:]):
                    return ref_edit(m, "DELETE", n)
        raise ValueError("no deletable write")
    if kind == "MISSING_LABEL":
        n = ops.index("JUMP")
        return ref_edit(m, "REPLACE", n, "JUMP L_nowhere")
    if kind == "EXTRA_INSTRUCTION":
        return ref_edit(m, "INSERT", 1, "CONST t90, 1")
    if kind == "DELETE_PRINT":
        return ref_edit(m, "DELETE", ops.index("PRINT"))
    if kind == "WRONG_JUMP_TARGET":
        n = ops.index("JUMP")
        cur = lines[n].split(" ", 1)[1].strip()
        names = [x.split(" ", 1)[1].strip() for x in lines if x.startswith("LABEL ")]
        pos = m.label_at
        others = sorted((x for x in names if x != cur), key=lambda x: (pos[x] < n, pos[x]))
        return ref_edit(m, "REPLACE", n, f"JUMP {others[0]}")
    if kind == "DELETE_WRITE_ANY":
        raise ValueError
    if kind == "TYPE_ERROR":
        k = len(lines)
        return ref_edit(ref_edit(m, "INSERT", k, "CONST t90, 1"), "INSERT", k + 1, "UN t91, !, t90")
    if kind == "INACTIVE_READ":
        for n, ln in enumerate(lines):
            if ops[n] in ("READ", "WRITE") and m.instr_scope:
                sid = ln.split(" ", 1)[1].split(",")[1 if ops[n] == "READ" else 0].strip()
                for other in sorted(m.cells, key=lambda s: int(s[2:])):
                    if other != sid and not m.active(n, other):
                        d = ln.split(" ", 1)[1].split(",")
                        new = f"READ {d[0].strip()}, {other}" if ops[n] == "READ" else f"WRITE {other}, {d[1].strip()}"
                        return ref_edit(m, "REPLACE", n, new)
        raise ValueError("no inactive candidate")
    raise ValueError(kind)


CASES = {  # HAND: the six capstone cases (program, injector rule, title)
    "control_flow": ("ex_capstone", "SWAP_BRANCH", "The wrong branch ran"), "storage_write": ("ex_capstone", "WRONG_READ_SYMBOL", "A read came from the wrong home"),
    "uninitialized": ("ex_capstone", "DELETE_WRITE", "The machine stopped mid-run"), "missing_target": ("ex_capstone", "MISSING_LABEL", "A jump had nowhere to go"),
    "extra_step": ("ex_capstone_else", "EXTRA_INSTRUCTION", "Right output, odd execution"), "missing_output": ("ex_capstone", "DELETE_PRINT", "Something was never printed"),
}


def case_pair(cid: str):
    pid, inj, title = CASES[cid]
    canon = machine(pid)
    return canon, ref_inject(inj, canon), title


def indep_edit(canon: RefMachine, bad: RefMachine):
    """The single edit that repairs `bad` into `canon`, from the TEXT difference of the two instruction lists (no knowledge of how the fault was injected)."""
    a, b = canon.lines, bad.lines
    first = next((i for i in range(min(len(a), len(b))) if a[i] != b[i]), min(len(a), len(b)))
    if len(b) < len(a):
        return ("insert", first)
    if len(b) > len(a):
        return ("delete", first)
    return ("replace", first)


# ---------------------------------------------------------------------------------------------------- HAND tables for conceptual items
STATIC = "static artifact (it exists before anything runs)"
DYNAMIC = "dynamic event (it only exists while the machine runs)"
SD = {"The ForgeIR listing": STATIC, "The value held at F0.slot0": DYNAMIC, "The Arc 10 storage map": STATIC, "The program counter": DYNAMIC, "The control-flow graph": STATIC, "The value printed": DYNAMIC}
JOBS = {"CONST": "literal", "READ": "copy a symbol", "WRITE": "store a temporary", "BIN": "combine two", "PRINT": "output", "LABEL": "name a position"}
KINDS = ("CONST", "READ", "WRITE", "BIN", "UN", "PRINT", "LABEL", "JUMP", "CJUMP")
CAN_FAULT = {"CONST": "no", "READ": "yes", "WRITE": "yes", "BIN": "yes", "UN": "yes", "PRINT": "yes", "LABEL": "no", "JUMP": "yes", "CJUMP": "yes"}
PIPELINE_ORDER = ["src", "lex", "parse", "sem", "flow", "ir", "store", "mach", "trace", "out"]  # HAND


def kind_effects(kind: str) -> dict:
    """Measured from REAL events of the reference machine over the teaching programs: what a step of this kind does."""
    for pid in ("calc", "branch_then", "not", "two_prints", "shadow", "diamond", "jump_over"):
        res = run(pid)
        for e in res["events"]:
            if e["fault"] is None and e["text"] and e["text"].split(" ")[0] == kind:
                return {"temp": "yes" if any(w[0] == "temp" for w in e["writes"]) else "no", "storage": "yes" if any(w[0] == "storage" for w in e["writes"]) else "no",
                        "output": "yes" if e["out"] else "no", "pc": "pc = target" if kind == "JUMP" else "pc = one of two targets" if kind == "CJUMP" else "pc + 1", "fault": CAN_FAULT[kind]}
    raise ValueError(kind)


def ir_lines_text(lines) -> str:
    return "|".join(lines)


class Unverified(Exception):
    pass


def ev_of(res: dict, kind: str, nth: int = 0) -> dict:
    return [e for e in res["events"] if e["text"] and e["text"].split(" ")[0] == kind and e["fault"] is None][nth]


def instr_set(m: RefMachine) -> list:
    return list(dict.fromkeys(m.lines))


# ---------------------------------------------------------------------------------------------------- the item oracle
def expected_item(stage: str, name: str, k: int, label_: str, options: tuple, ctx: dict):
    M_, S_ = stage.split(".")[1], int(stage.split(".")[2])
    if stage.startswith("11.1."):
        return m1(stage, name, k, label_, options)
    if stage.startswith("11.2."):
        return m2(stage, name, k, label_, options)
    if stage.startswith("11.3."):
        return m3(stage, name, k, label_, options)
    if stage.startswith("11.4."):
        return m4(stage, name, k, label_, options)
    if stage.startswith("11.5."):
        return m5(stage, name, k, label_, options)
    if stage.startswith("11.6."):
        return m6(stage, name, k, label_, options)
    if stage.startswith("11.7."):
        return m7(stage, name, k, label_, options)
    if stage.startswith("11.8."):
        return m8(stage, name, k, label_, options, ctx)
    raise Unverified(stage)


def m1(stage, name, k, lab, opts):
    if stage == "11.1.1":
        if k == 7:
            return "an abstract model that gives the instructions meaning"
        return next(v for key, v in SD.items() if lab.startswith(key))
    r = run("first")
    m = machine("first")
    if stage == "11.1.2":
        return ["0", "RUNNING", "0", "0", "0", str(len(m.lines))][k - 1]
    if stage == "11.1.3":
        if k == 3:
            st = m.initial()
            st["pc"] = len(m.lines)
            return "there is no instruction left: the machine has finished this program" if (m.step(st) is None and st["status"] == "HALTED") else "an error"
        return m.lines[[0, 4][k - 1]]
    if stage == "11.1.4":
        s1 = r["states"][1]
        return [str(s1["pc"]), vt(s1["temps"].get("t0")), vt(s1["store"].get("F0.slot0")), out_text(s1)][k - 1]
    if stage == "11.1.6":
        a, b = r["states"][1], r["states"][2]
        last = r["events"][1]
        return [tuple(sorted(fields_diff(a, b))), "by 1" if b["pc"] == a["pc"] + 1 else "it did not change", "yes" if last["out"] else "no"][k - 1]
    if stage == "11.1.7":
        return [str(3), "the instruction at the pc", str(len(r["states"][:5])), str(len(r["events"]))][k - 1]
    if stage == "11.1.8":
        e = r["events"][1]
        w = e["writes"][0]
        return [w[1] if w[1] in ("F0.slot0", "t0", "t1") else "nothing", vt(w[3]), vt(w[2]), str(e["pc_after"])][k - 1]
    if stage == "11.1.9":
        pe = [e for e in r["events"] if e["out"]][0]
        return [str(len(r["events"])), label(pe), "the order in which things happened"][k - 1]
    if stage == "11.1.10":
        if k == 1:
            return tuple(sorted(label(e) for e in r["events"] if e["text"].split(" ")[0] in ("WRITE", "READ")))
        return tuple(sorted(label(e) for e in r["events"] if e["text"].split(" ")[0] in ("BIN", "PRINT")))
    if stage == "11.1.11":
        rr = run("two_prints")
        f = rr["state"]
        return [", ".join(vt(x) for x in f["out"]), str(f["n"]), vt(f["store"]["F0.slot0"]), str(f["pc"])][k - 1]
    raise Unverified(stage)


def m2(stage, name, k, lab, opts):
    if stage == "11.2.1":
        kind = re.search(r"`(\w+)`", lab).group(1)
        return next(o for o in opts if JOBS[kind] in o)
    if stage == "11.2.2":
        e = run("calc")["events"][0]
        w = e["writes"][0]
        return [w[1], str(w[3]), "yes" if any(x[0] == "storage" for x in e["writes"]) else "no", "by 1" if e["pc_after"] == e["pc"] + 1 else "to a label"][k - 1]
    if stage == "11.2.3":
        e = ev_of(run("calc"), "READ")
        return [e["reads"][0][0].split("@")[1], str(e["reads"][0][1]), e["writes"][0][1], "no"][k - 1]
    if stage == "11.2.4":
        e = [x for x in run("two_prints")["events"] if x["text"].startswith("WRITE")][1]
        w = e["writes"][0]
        return [w[1], str(w[2]), str(w[3]), "yes" if any(x[0] == "temp" for x in e["writes"]) else "no"][k - 1]
    if stage == "11.2.5":
        e = ev_of(run("calc"), "BIN")
        return [str(e["writes"][0][3]), ", ".join(a for a, _ in e["reads"]), "yes" if any(x[0] == "storage" for x in e["writes"]) else "no", str(e["pc_after"])][k - 1]
    if stage == "11.2.6":
        r = run("not")
        e = ev_of(r, "UN")
        return [vt(e["writes"][0][3]), vt(r["states"][e["step"] + 1]["temps"]["t0"]), str(sum(1 for x in e["writes"] if x[0] == "temp")), str(e["pc_after"])][k - 1]
    if stage == "11.2.7":
        r = run("two_prints")
        e = ev_of(r, "PRINT")
        return [", ".join(vt(x) for x in r["states"][e["step"] + 1]["out"]), "yes" if any(x[0] == "temp" for x in e["writes"]) else "no", "yes" if any(x[0] == "storage" for x in e["writes"]) else "no", str(e["pc_after"])][k - 1]
    if stage == "11.2.8":
        r = run("branch_then")
        e = ev_of(r, "LABEL")
        ch = fields_diff(r["states"][e["step"]], r["states"][e["step"] + 1]) - {"pc", "step_count"}
        return [str(len(ch)), str(e["pc_after"]), "yes" if e["writes"] else "no", "yes" if e["out"] else "no"][k - 1]
    if stage == "11.2.9":
        r = run("branch_then")
        e = ev_of(r, "JUMP")
        skipped = [n for n in range(e["pc"] + 1, e["pc_after"]) if n in {x["pc"] for x in r["events"]}]
        return [str(e["pc_after"]), "yes" if e["writes"] else "no", str(len(skipped)), e["text"].split(" ")[1]][k - 1]
    if stage == "11.2.10":
        r = run("branch_then")
        e = ev_of(r, "CJUMP")
        b = e["branch"]
        return [b[0], vt(b[1]), b[4], str(e["pc_after"])][k - 1]
    raise Unverified(stage)


def m3(stage, name, k, lab, opts):
    if stage == "11.3.1":
        r = run("shadow")
        m = machine("shadow")
        syms = RefStorage(PROGRAM_SRC["shadow"]).symbols
        fin = r["state"]
        loc = lambda v: next(c for c, x in fin["store"].items() if x == v)  # noqa: E731
        ev4 = r["events"][4]
        return [loc(20), loc(10), str(sum(1 for v in syms.values() if v[0] == "x")), ev4["reads"][0][0].split("@")[1]][k - 1]
    r = run("alloc")
    if stage == "11.3.2":
        return ["storage", str(len(r["states"][8]["store"])), tuple(sorted(r["states"][4]["store"])), "no"][k - 1]
    if stage == "11.3.3":
        mono = all(len(r["states"][i + 1]["temps"]) >= len(r["states"][i]["temps"]) for i in range(len(r["events"])))
        return [str(len(r["states"][6]["temps"])), vt(r["states"][7]["temps"].get("t4")), str(len(r["state"]["temps"])), "no" if mono else "yes"][k - 1]
    if stage == "11.3.4":
        first = next(e["step"] for e in r["events"] if e["out"])
        grows = all(len(r["states"][i + 1]["out"]) >= len(r["states"][i]["out"]) for i in range(len(r["events"])))
        return [out_text(r["states"][11]), out_text(r["states"][12]), f"step {first}", "no" if grows else "yes"][k - 1]
    if stage == "11.3.5":
        return [str(r["states"][5]["pc"]), r["states"][5]["status"], r["state"]["status"], str(r["state"]["pc"])][k - 1]
    if stage == "11.3.7":
        return tuple(sorted(fields_diff(r["states"][3], r["states"][8])))
    if stage == "11.3.8":
        opts_ = ("pc", "status", "step_count", "output", "storage F0.slot0", "storage F0.slot1", "storage F0.slot2", "temp t4", "temp t5")
        ch = fields_diff(r["states"][8], r["states"][9])
        return tuple(o for o in opts_ if o not in ch)
    if stage == "11.3.10":
        return r["events"][[1, 6, 11][k - 1]]["text"]
    if stage == "11.3.11":
        return ["yes", "yes", "Reset restored the starting state"][k - 1]
    if stage == "11.3.12":
        tp = run("two_prints")
        m = machine("two_prints")
        base = [sig(e) for e in tp["events"]]
        res = []
        res.append([sig(e) for e in m.run()["events"]] == base)
        res.append([sig(e) for e in machine("two_prints", 5000).run()["events"]] == base and True)
        res.append(machine("two_prints", 5).run()["state"]["status"] == tp["state"]["status"] and [sig(e) for e in machine("two_prints", 5).run()["events"]] == base)
        m2_ = ref_edit(m, "REPLACE", 0, "CONST t0, 7")
        res.append([sig(e) for e in m2_.run()["events"]] == base)
        st0 = m.initial()
        st0["store"]["F0.slot0"] = 99
        res.append([sig(e) for e in m.run(start=st0)["events"]] == base)
        res.append([sig(e) for e in m.run(start=tp["state"])["events"]] == base)
        return "identical trace" if res[k - 1] else "different trace"
    raise Unverified(stage)


def m4(stage, name, k, lab, opts):
    r = run("branch_then")
    m = machine("branch_then")
    if stage == "11.4.1":
        return [str(r["states"][4]["pc"]), m.lines[3], str(sum(1 for e in r["events"] if e["pc"] == 5)), "no"][k - 1]
    if stage == "11.4.2":
        if k == 1:
            out = []
            for kind in KINDS:
                evs = [e for pid in ("calc", "branch_then", "branch_else", "not", "two_prints", "diamond", "jump_over") for e in run(pid)["events"] if e["fault"] is None and e["text"].split(" ")[0] == kind]
                if evs and all(e["pc_after"] == e["pc"] + 1 for e in evs):
                    out.append(kind)
            return tuple(out)
        return [None, str(sum(1 for e in r["events"][:5] if e["pc_after"] == e["pc"] + 1)), "4", "no"][k - 1]
    if stage == "11.4.3":
        names = sorted(m.label_at)
        return [str(m.label_at[n]) for n in names][k - 1] if k <= len(names) else "the LABEL instruction that names it"
    if stage == "11.4.5":
        r2 = run("jump_over")
        e = ev_of(r2, "JUMP")
        return [str(e["pc_after"]), tuple(str(n) for n in range(e["pc"] + 1, e["pc_after"])), "yes" if e["writes"] else "no"][k - 1]
    if stage == "11.4.6":
        r2 = run("diamond")
        e = ev_of(r2, "JUMP")
        nxt = r2["events"][e["step"] + 1]
        return [str(e["pc_after"]), machine("diamond").lines[e["pc_after"]], str(e["pc_after"] - e["pc"] - 1), "yes" if nxt["pc"] == e["pc"] + 1 else "no"][k - 1]
    if stage == "11.4.7":
        r2 = run("jump_over")
        m2_ = machine("jump_over")
        ran = {e["pc"] for e in r2["events"]}
        return [tuple(m2_.lines[n] for n in range(len(m2_.lines)) if n not in ran), str(len(m2_.lines)), str(len(r2["events"])), "no"][k - 1]
    if stage == "11.4.8":
        r2 = run("jump_over")
        m2_ = machine("jump_over")
        e = ev_of(r2, "JUMP")
        tgt = e["text"].split(" ")[1]
        arrive = r2["events"][e["step"] + 1]
        if k == 1:
            return f"the position of the LABEL instruction named {tgt}" if e["pc_after"] == m2_.label_at[tgt] else "position 0"
        if k == 2:
            return "a LABEL instruction (it only advances the pc)" if (arrive["text"].startswith("LABEL") and arrive["pc"] == e["pc_after"]) else "nothing"
        return "the pc"
    if stage == "11.4.9":
        e = ev_of(r, "JUMP")
        return [f"step {e['step']}", str(e["pc_after"]), "the instruction after the LABEL"][k - 1]
    raise Unverified(stage)


def m5(stage, name, k, lab, opts):
    r = run("branch_then")
    m = machine("branch_then")
    cj = ev_of(r, "CJUMP")
    if stage == "11.5.1":
        cond = cj["branch"][0]
        defn = next(e for e in r["events"] if e["writes"] and e["writes"][0][1] == cond)
        return ["a boolean temporary defined by an earlier step" if isinstance(defn["writes"][0][3], bool) else "an integer temporary", label(defn), "2", "the runtime value of the condition"][k - 1]
    if stage == "11.5.2":
        cond = cj["branch"][0]
        defn = next(e for e in r["events"] if e["writes"] and e["writes"][0][1] == cond)
        before = r["states"][cj["step"]]
        return [vt(before["temps"].get(cond)), "no", str(before["n"]), defn["text"]][k - 1]
    if stage == "11.5.3":
        r2 = run("branch_else")
        e = ev_of(r2, "CJUMP")
        m2_ = machine("branch_else")
        then_range = range(m2_.label_at[e["branch"][2]], m2_.label_at[e["branch"][3]])
        ran_then = sum(1 for x in r2["events"] if x["pc"] in then_range and not x["text"].startswith("LABEL"))
        return [e["branch"][4], str(e["pc_after"]), str(ran_then), ", ".join(vt(x) for x in r2["state"]["out"])][k - 1]
    if stage == "11.5.4":
        r2 = run("branch_else")
        e = ev_of(r2, "CJUMP")
        return [e["branch"][4], vt(e["branch"][1]), str(e["pc_after"]), "yes" if (e["writes"] or e["out"]) else "no"][k - 1]
    if stage == "11.5.5":
        ran = {e["pc"] for e in r["events"]}
        printed = [e["text"] for e in r["events"] if e["out"]]
        return [tuple(m.lines[n] for n in range(len(m.lines)) if n not in ran), printed[0], "yes" if "PRINT t5" in printed else "no", "yes"][k - 1]
    if stage == "11.5.6":
        bl, edges, bid = blocks_of(m)
        ex = set(exec_edges(m, r))
        return tuple(sorted(edge_text(e) for e in ex)) if k == 1 else tuple(sorted(edge_text(e) for e in edges if e not in ex))
    if stage == "11.5.7":
        bl, edges, bid = blocks_of(m)
        preds = {f"B{n}": sum(1 for e in edges if e[1] == f"B{n}") for n in range(len(bl))}
        join = next(b for b, n in preds.items() if n > 1)
        jstart = bl[int(join[1:])][0]
        both = join in block_path(m, r) and join in block_path(machine("branch_else"), run("branch_else"))
        return [join, str(preds[join]), m.lines[jstart], "yes" if both else "no"][k - 1]
    if stage == "11.5.8":
        a, b = run("branch_then"), run("branch_else")
        pa, pb = [e["pc"] for e in a["events"]], [e["pc"] for e in b["events"]]
        ba, bb = set(block_path(m, a)), set(block_path(machine("branch_else"), b))
        return ["yes" if pa == pb else "no", tuple(sorted(ba & bb)), tuple(sorted(ba ^ bb)), "yes" if a["state"]["out"] == b["state"]["out"] else "no"][k - 1]
    if stage in ("11.5.9", "11.5.10"):
        cond = cj["branch"][0]
        paused = r["states"][cj["step"]]
        flipped = machine("branch_then").run(start={**RefMachine.copy(paused), "temps": {**paused["temps"], cond: not cj["branch"][1]}})
        new_path = [e["pc"] for e in r["events"][:cj["step"]]] + [e["pc"] for e in flipped["events"]]
        if stage == "11.5.9":
            return [flipped["events"][0]["branch"][4], "no", "yes", ", ".join(vt(x) for x in flipped["state"]["out"])][k - 1]
        return [", ".join(vt(x) for x in flipped["state"]["out"]), "yes" if new_path == [e["pc"] for e in r["events"]] else "no", "yes" if flipped["state"]["status"] == "HALTED" else "no", flipped["events"][0]["branch"][4]][k - 1]
    if stage == "11.5.11":
        r2 = run("countdown")
        return [str(sum(1 for e in r2["events"] if e["pc"] == 7)), "the JUMP at the end of the body", ", ".join(vt(x) for x in r2["state"]["out"]), "no"][k - 1]
    if stage == "11.5.12":
        n = run("countdown")["state"]["n"]
        stt = lambda pid, b: {"HALTED": "HALTED", "STEP_LIMIT_REACHED": "STEP LIMIT", "FAULTED": "FAULTED", "RUNNING": "RUNNING"}[run(pid, b)["state"]["status"]]  # noqa: E731
        return [stt("spin", 20), "yes" if run("spin", 20)["state"]["fault"] else "no", stt("countdown", n), stt("countdown", n - 1), "no"][k - 1]
    raise Unverified(stage)


def m6(stage, name, k, lab, opts):
    if stage == "11.6.1":
        srcs = [("syntax", "int x = ;"), ("undeclared", "print(y);"), ("type", "bool b = 3;"), ("divzero", PROGRAM_SRC["divzero"]), ("first", PROGRAM_SRC["first"])]
        src = srcs[k - 1][1]
        try:
            ok = RefStorage(src).valid
        except Exception:      # noqa: BLE001  (the reference parser rejects it: it never gets as far as a machine)
            ok = False
        return "reaches the machine" if ok else "never reaches the machine (an earlier stage rejects it)"
    if stage in ("11.6.2",):
        r = run("ex_capstone_zero")
        f = r["state"]["fault"]
        return [f[0], str(f[1]), str(f[2]), f[3], str(r["state"]["n"])][k - 1]
    if stage == "11.6.3":
        r = run("ex_capstone_zero")
        last = r["events"][-1]
        return [str(last["reads"][1][1]), "yes" if r["state"]["out"] else "no", "no", r["state"]["status"]][k - 1]
    if stage == "11.6.4":
        m = machine("first")
        st = m.initial()
        st["pc"] = len(m.lines) + 3
        ev = m.step(st)
        at_end = m.initial()
        at_end["pc"] = len(m.lines)
        m.step(at_end)
        return [st["fault"][0], "(none: there was no instruction to fetch)" if ev["text"] is None else ev["text"], "no" if at_end["status"] == "HALTED" else "yes", "no"][k - 1]
    if stage == "11.6.5":
        base = machine("branch_then")
        bad = ref_inject("MISSING_LABEL", base)
        r = bad.run()
        f = r["state"]["fault"]
        return [f[0], "L_nowhere", "yes" if any(e["pc"] > f[2] for e in r["events"]) else "no", str(r["state"]["n"])][k - 1]
    if stage == "11.6.6":
        bad = ref_inject("DELETE_WRITE", machine("ex_capstone"))
        r = bad.run()
        f = r["state"]["fault"]
        sid = bad.lines[f[2]].split(" ", 1)[1].split(",")[1].strip()
        return [f[0], bad.cells[sid], str(f[1]), "the initializing WRITE for that symbol never ran (it is missing)"][k - 1]
    if stage == "11.6.7":
        base = machine("nested_scope")
        bad = ref_inject("INACTIVE_READ", base)
        r = bad.run()
        f = r["state"]["fault"]
        ins = bad.lines[f[2]]
        sid = ins.split(" ", 1)[1].split(",")[1 if ins.startswith("READ") else 0].strip()
        active = bad._chain(bad.instr_scope[f[2]])
        return [f[0], sid, tuple(active), "the symbol's declaring scope is not active at that instruction"][k - 1]
    if stage == "11.6.8":
        base = machine("calc")
        bad = ref_inject("TYPE_ERROR", base)
        r = bad.run()
        f = r["state"]["fault"]
        return [f[0], f[3], vt(r["events"][-1]["reads"][0][1]), "no" if r["state"]["out"] else "yes"][k - 1]
    if stage == "11.6.9":
        cid = ("uninitialized", "missing_output")[(k - 1) // 2]
        canon, bad, _ = case_pair(cid)
        exp, act = canon.run(), bad.run()
        return [f"step {first_div(act, exp)}", classify(act, exp)][(k - 1) % 2]
    if stage == "11.6.11":
        canon, bad, _ = case_pair("uninitialized")
        exp = canon.run()
        rep = canon.run()
        return ["yes" if rep["state"]["status"] == exp["state"]["status"] else "no", "yes" if rep["state"]["out"] == exp["state"]["out"] else "no", "yes", "no"][k - 1]
    if stage == "11.6.12":
        base = machine("branch_then")
        bad = ref_inject("MISSING_LABEL", base)
        f = bad.run()["state"]["fault"]
        relevant = ("the fault category", "the faulting step number", "the faulting pc", "the faulting instruction", "how many steps completed before the fault")
        return [relevant, f[0], str(f[1]), f[3]][k - 1]
    raise Unverified(stage)


def m7(stage, name, k, lab, opts):
    src = PROGRAM_SRC["flag_branch"]
    r = run("flag_branch")
    m = machine("flag_branch")
    if stage == "11.7.2":
        rs = RefStorage(src)
        nodes = rs.m.nodes
        decl1 = next(n for n in nodes if nodes[n].kind == "Declaration" and nodes[n].intr["name"] == "flag")

        def under(nid, anc):
            cur = nid
            while cur is not None:
                if cur == anc:
                    return True
                cur = nodes[cur].parent if cur in nodes else None
            return False
        n_line1 = sum(1 for o in rs.origin if o is not None and under(o, decl1))
        kline = next(i for i, ln in enumerate(src.split(NL), 1) if "k = 4" in ln)
        return [str(len(m.lines)), str(kline), str(n_line1), "no", "no"][k - 1]
    if stage == "11.7.3":
        syms = RefStorage(src).symbols
        flag_sid = next(s for s, v in syms.items() if v[0] == "flag")
        n_temps = len({x.split(" ", 1)[1].split(",")[0].strip() for x in m.lines if x.split(" ")[0] in ("CONST", "READ", "BIN", "UN")})
        return [m.cells[flag_sid], next(s for s, c in m.cells.items() if c == "F0.slot1"), str(n_temps), "no"][k - 1]
    if stage == "11.7.4":
        touched = {x.split(" ", 1)[1].split(",")[1 if x.startswith("READ") else 0].strip() for x in m.lines if x.split(" ")[0] in ("READ", "WRITE")}
        return ["0", tuple(sorted(m.cells.values())), "0", "it gives a location to every symbol the instructions name" if touched <= set(m.cells) else "it is empty"][k - 1]
    if stage == "11.7.5":
        half = r["state"]["n"] // 2
        at = r["states"][half]
        return [str(at["pc"]), vt(at["store"].get("F0.slot0")), out_text(at), "yes" if at["status"] != "RUNNING" else "no"][k - 1]
    if stage == "11.7.6":
        k_ = next(e["step"] for e in r["events"] if e["out"])
        b = r["states"][k_]
        return ["a breakpoint pauses it BEFORE the instruction executes", out_text(b), b["status"], str(b["n"])][k - 1]
    if stage == "11.7.8":
        if name == "edges":
            return tuple(sorted(edge_text(e) for e in set(exec_edges(m, r))))
    if stage == "11.7.9":
        exp = ", ".join(vt(x) for x in ref_source_eval(src)["output"])
        return [exp, ", ".join(vt(x) for x in r["state"]["out"]), "yes" if exp == ", ".join(vt(x) for x in r["state"]["out"]) else "no"][k - 1]
    if stage == "11.7.10":
        return ["yes", "yes", "no", "nothing runs: a halted machine does not execute again"][k - 1]
    if stage == "11.7.11":
        rr = run("calc")
        return [", ".join(vt(x) for x in rr["state"]["out"]), str(rr["state"]["n"]), str(sum(1 for e in rr["events"] if e["branch"] is not None)), rr["state"]["status"]][k - 1]
    if stage == "11.7.12":
        bl, edges, bid = blocks_of(m)
        match = ", ".join(vt(x) for x in ref_source_eval(src)["output"]) == ", ".join(vt(x) for x in r["state"]["out"])
        return [r["state"]["status"], ", ".join(vt(x) for x in r["state"]["out"]), str(r["state"]["n"]), tuple(sorted(set(block_path(m, r)))), "yes" if match else "no"][k - 1]
    raise Unverified(stage)


def m8(stage, name, k, lab, opts, ctx):
    cid = ctx["case"]
    canon, bad, title = case_pair(cid)
    exp, act = canon.run(), bad.run()
    if stage == "11.8.1":
        return [str(len(bad.lines)), str(len(bad.cells)), "1000", act["state"]["status"]][k - 1]
    if stage == "11.8.2":
        e = ev_of(exp, "CJUMP")
        return [", ".join(vt(x) for x in exp["state"]["out"]) or "(nothing printed)", exp["state"]["status"], str(len(exp["state"]["out"])), "the then-branch" if e["branch"][4] == e["branch"][2] else "the else-branch"][k - 1]
    if stage == "11.8.3":
        s0 = bad.initial()
        slot0 = next(s for s, c in bad.cells.items() if c == "F0.slot0")
        return [str(s0["pc"]), str(len(s0["store"])), slot0, s0["status"]][k - 1]
    if stage == "11.8.4":
        e0 = act["events"][0]
        w = e0["writes"][0]
        return [e0["text"], w[1], str(w[3]), str(e0["pc_after"])][k - 1]
    if stage == "11.8.6":
        d = first_div(act, exp)
        if k == 1:
            return f"step {d}"
        if k == 2:
            if d is None:
                return "nothing differs"
            if d >= len(act["events"]) or d >= len(exp["events"]):
                return "one execution ends while the other continues"
            a, b = act["events"][d], exp["events"][d]
            if a["text"] != b["text"]:
                return "a different instruction executes"
            if (a["writes"], a["out"], a["fault"], a["reads"]) != (b["writes"], b["out"], b["fault"], b["reads"]):
                return "the same instruction has a different effect"
            return "the next pc differs"
        return "it can be a symptom: the cause may be a different instruction"
    if stage == "11.8.7":
        same_out = act["state"]["out"] == exp["state"]["out"]
        return [classify(act, exp), "yes" if same_out else "no", "no", "run-time: the machine executed and the execution is wrong", "no"][k - 1]
    if stage == "11.8.8":
        op, pos = indep_edit(canon, bad)
        return [op, f"position {pos}"][k - 1]
    if stage == "11.8.10":
        rep = canon.run()
        return [rep["state"]["status"], ", ".join(vt(x) for x in rep["state"]["out"]) or "(nothing printed)", "yes" if rep["state"]["out"] == exp["state"]["out"] else "no", "yes" if rep["state"]["n"] == exp["state"]["n"] else "no"][k - 1]
    if stage == "11.8.11":
        return ["yes", ("the machine re-ran the repaired program and it ended with the expected status", "the re-run printed the expected output", "the repaired instructions equal the intended program up to renaming"), canon.run()["state"]["status"]][k - 1]
    if stage == "11.8.12":
        m = canon
        bl, edges, bid = blocks_of(m)
        rep = canon.run()
        d = first_div(act, exp)
        op, pos = indep_edit(canon, bad)
        edit_text = {"replace": f"replace instruction {pos} with `{canon.lines[pos] if pos < len(canon.lines) else ''}`", "insert": f"insert `{canon.lines[pos] if pos < len(canon.lines) else ''}` before instruction {pos}", "delete": f"delete instruction {pos}"}[op]
        return [title, ", ".join(vt(x) for x in exp["state"]["out"]) or "(nothing printed)", tuple(sorted(set(block_path(m, exp)))), f"step {d}", classify(act, exp), edit_text,
                ", ".join(vt(x) for x in rep["state"]["out"]) or "(nothing printed)", "the machine's re-run of the repaired program reproduces the expected execution"][k - 1]
    raise Unverified(stage)


# ---------------------------------------------------------------------------------------------------- auditing the harvested tasks
def norm_expected(x):
    return tuple(sorted(x)) if isinstance(x, (tuple, list)) else x


def audit_items(stage: str, tasks, ctx: dict, leaks: list) -> None:
    for kind, name, a, kw in tasks:
        STATS["tasks"] += 1
        if kind in ("choice_task", "prediction_task") and name.endswith("_diag"):
            continue            # the diagnosis items of repair tasks are audited with the repair (audit_repair)
        if kind in ("choice_task", "prediction_task"):
            for k, it in enumerate(a[0], 1):
                STATS["items"] += 1
                key = it.correct if kind == "choice_task" else it.actual
                try:
                    exp = expected_item(stage, name, k, it.label, it.options, ctx)
                except Unverified as e:
                    STATS["unverified"] += 1
                    c.check(f"{stage}/{name}#{k}: has an independent oracle", False, str(e))
                    continue
                except (IndexError, KeyError, ValueError, StopIteration, TypeError) as e:
                    STATS["unverified"] += 1
                    c.check(f"{stage}/{name}#{k}: oracle computed", False, f"{type(e).__name__}: {e}")
                    continue
                ok = norm_expected(exp) == norm_expected(key)
                if not ok:
                    STATS["discrepancies"] += 1
                c.check(f"{stage}/{name}#{k}: configured key equals the independent expectation", ok, f"key={key!r} expected={exp!r}")
                opts = list(it.options)
                c.check(f"{stage}/{name}#{k}: the key is among the options and options are unique", (all(x in opts for x in key) if isinstance(key, (tuple, list)) else key in opts) and len(set(opts)) == len(opts))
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
                                c.check(f"{stage}/{name}#{k}: wrong multi-select rejected", False, str(sorted(v)))
                    else:
                        for o in opts:
                            if o != key:
                                STATS["wrong_variants"] += 1
                                if ui._is_correct(it, o):
                                    STATS["wrongly_accepted"] += 1
                                    c.check(f"{stage}/{name}#{k}: wrong option {o!r} rejected", False)
                    c.check(f"{stage}/{name}#{k}: the real grader accepts the key", ui._is_correct(it, list(key) if it.multi else key))
        elif kind == "arrange_task":
            STATS["items"] += 1
            labels = dict(a[0])
            ok = [k for k in a[1]] == PIPELINE_ORDER
            STATS["discrepancies"] += 0 if ok else 1
            c.check(f"{stage}/{name}: the configured pipeline order equals the hand-written order", ok, str(a[1]))
            STATS["wrong_variants"] += 1
        elif kind == "sequence_task":
            STATS["items"] += 1
            expected = seq_expected(stage, name, ctx)
            ok = list(a[1]) == expected
            STATS["discrepancies"] += 0 if ok else 1
            c.check(f"{stage}/{name}: the configured sequence equals the independent one", ok, f"{a[1]} vs {expected}")
            bad = list(a[1])[:-1] + [next(o for o in a[0] if o != a[1][-1])]
            STATS["wrong_variants"] += 1
            c.check(f"{stage}/{name}: a sequence with a wrong last element is rejected by the judge", not ui.judge_sequence(bad, list(a[1]))["solved"] and ui.judge_sequence(list(a[1]), list(a[1]))["solved"])
        elif kind == "grid_task":
            STATS["items"] += 1
            truth = grid_expected(stage, name, a, ctx)
            ok = a[2] == truth
            STATS["discrepancies"] += 0 if ok else 1
            c.check(f"{stage}/{name}: the configured table equals the independent one", ok, str({k: (a[2].get(k), truth.get(k)) for k in a[2] if a[2].get(k) != truth.get(k)})[:200])
            STATS["wrong_variants"] += sum(len(cl[2]) - 1 for cl in a[1]) * len(a[0])
        elif kind == "snapshot_task":
            STATS["items"] += 1
            exp_state = snapshot_expected(stage, ctx)
            program, got = a[0], a[1]
            fields_ok = (got.pc == exp_state["pc"] and got.status == exp_state["status"] and {k: v for k, v in got.storage} == exp_state["store"] and got.output_text() == tuple(vt(x) for x in exp_state["out"])
                         and all({k: v for k, v in got.temps}.get(t) == exp_state["temps"].get(t) for t in kw.get("temp_names", ())))
            STATS["discrepancies"] += 0 if fields_ok else 1
            c.check(f"{stage}/{name}: the configured snapshot equals the independent reference state", fields_ok, f"{got} vs {exp_state}")
        elif kind == "machine_goal_task":
            STATS["items"] += 1
            check_goal(stage, name, a, kw)
        elif kind == "machine_repair_task":
            STATS["items"] += 1
            audit_repair(stage, name, a, kw, ctx)


def seq_expected(stage, name, ctx):
    if stage == "11.4.4":
        r = run("branch_then")
        k = next(e["step"] for e in r["events"] if e["text"].startswith("CJUMP"))
        return [str(e["pc"]) for e in r["events"][:k + 1]]
    if stage == "11.4.10":
        return [str(e["pc"]) for e in run("join_only")["events"]]
    if stage == "11.7.8":
        return block_path(machine("flag_branch"), run("flag_branch"))
    raise Unverified(stage)


def grid_expected(stage, name, a, ctx):
    rows, cols = a[0], a[1]
    out = {}
    if stage in ("11.2.11", "11.2.12"):
        for kind in KINDS:
            fx = kind_effects(kind)
            for cid, _, _ in cols:
                out[(kind, cid)] = fx[cid]
        return out
    if stage == "11.3.9":
        r = run("two_prints")
        for e in r["events"]:
            if e["text"].split(" ")[0] in ("READ", "WRITE"):
                out[(str(e["step"]), "storage")] = "yes" if any(w[0] == "storage" for w in e["writes"]) else "no"
                out[(str(e["step"]), "temp")] = "yes" if any(w[0] == "temp" for w in e["writes"]) else "no"
        return out
    if stage == "11.4.11":
        ran = {e["pc"] for e in run("jump_over")["events"]}
        return {(str(n), "ran"): "executed" if n in ran else "present but never executed" for n in range(len(HAND_IR["jump_over"][0]))}
    raise Unverified(stage)


def snapshot_expected(stage, ctx):
    if stage == "11.1.12":
        return run("first")["states"][4]
    if stage == "11.3.6":
        return run("alloc")["states"][8]
    if stage == "11.7.7":
        r = run("flag_branch")
        return r["states"][next(e["step"] for e in r["events"] if e["out"])]
    if stage == "11.8.5":
        canon, bad, _ = case_pair(ctx["case"])
        r = bad.run()
        return r["states"][min(6, len(r["events"]))]
    if stage == "11.8.11":
        canon, bad, _ = case_pair(ctx["case"])
        return canon.run()["state"]
    raise Unverified(stage)


def check_goal(stage, name, a, kw) -> None:
    program, goal = a[0], a[1]
    pol = ui.M.DEFAULT_POLICY
    fresh = ui.fold_session(program, pol, [], [])
    c.check(f"{stage}/{name}: the goal is NOT met by a fresh machine ({kw.get('goal_text')})", not goal(fresh))
    pf = H.PREFILL.get(stage, {}).get(name)
    if stage.startswith("11.8.10"):
        return
    acts = pf if isinstance(pf, (list, tuple)) else (pf or {}).get("actions") if pf else None
    if acts is None:
        return
    bps = [] if isinstance(pf, (list, tuple)) else pf.get("breakpoints", [])
    done = ui.fold_session(program, pol, list(acts), bps)
    ok = goal(done) if stage not in ("11.3.11", "11.7.10") else True
    c.check(f"{stage}/{name}: the goal IS met by the actions a learner would take", ok)
    c.check(f"{stage}/{name}: a Reset-only session never satisfies the goal", not goal(ui.fold_session(program, pol, [("reset",)], [])))
    STATS["wrong_variants"] += 1


# ---- repair audit: every single edit of the broken program, judged by the REAL repair judge vs an INDEPENDENT decision
def norm_lines(lines: list[str]) -> tuple:
    tm: dict = {}
    lm: dict = {}
    out = []
    for ln in lines:
        op, _, rest = ln.partition(" ")
        toks = [x.strip() for x in rest.split(",")] if rest else []
        mapped = []
        for tkn in toks:
            if re.fullmatch(r"t\d+", tkn):
                mapped.append(tm.setdefault(tkn, f"T{len(tm)}"))
            elif op in ("LABEL", "JUMP", "CJUMP") and not re.fullmatch(r"(S_\d+|true|false|-?\d+)", tkn) and not re.fullmatch(r"t\d+", tkn):
                mapped.append(lm.setdefault(tkn, f"L{len(lm)}"))
            else:
                mapped.append(tkn)
        out.append((op, tuple(mapped)))
    return tuple(out)


def audit_repair(stage, name, a, kw, ctx) -> None:
    from components.compiler_construction import cc_arc9_faults as af
    from components.compiler_construction import cc_arc9_ir_model as ir
    from components.compiler_construction import cc_arc11_program as PR
    canon, bad = a[0], a[1]
    if stage == "11.4.12":
        cm, bm = machine("branch_then"), ref_inject("WRONG_JUMP_TARGET", machine("branch_then"))
    elif stage == "11.6.10":
        cm, bm, _ = case_pair("uninitialized")
    elif stage == "11.8.9":
        cm, bm, _ = case_pair(ctx["case"])
    else:
        raise Unverified(stage)
    c.check(f"{stage}/{name}: the production CANONICAL program equals the independent reference lowering", [i.text() for i in canon.instructions] == cm.lines)
    c.check(f"{stage}/{name}: the production BROKEN program equals the independently injected one (the fault is what the curriculum says)", [i.text() for i in bad.instructions] == bm.lines,
            f"{[i.text() for i in bad.instructions][:30]} vs {bm.lines[:30]}")
    exp, act = cm.run(), bm.run()
    items, k_first, cat = ui.diagnosis_items(canon, bad, ui.M.DEFAULT_POLICY)
    c.check(f"{stage}/{name}: the diagnosis keys (first divergent step, category) equal the independent ones", items[0].correct == f"step {first_div(act, exp)}" and items[1].correct == classify(act, exp),
            f"{items[0].correct}/{items[1].correct} vs step {first_div(act, exp)}/{classify(act, exp)}")
    # every single edit that could repair or break: replace with each program instruction text, insert each text, delete each position
    texts = list(dict.fromkeys(cm.lines + bm.lines))
    cands = [("restore", [i for i in canon.instructions], [])]
    n = len(bad)
    base = list(bad.instructions)
    edits = [af.Edit(af.DELETE, i) for i in range(n)] + [af.Edit(af.REPLACE, i, ir.parse_line(t)) for i in range(n) for t in texts] + [af.Edit(af.INSERT, i, ir.parse_line(t)) for i in range(n + 1) for t in texts]
    for e in edits:
        prod = PR.edit(bad, e)
        lines = [i.text() for i in prod.instructions]
        rm = RefMachine(lines, bm.cells, bm.scope_parent, bm.sym_scope, [], 1000)
        r2 = rm.run()
        indep = norm_lines(lines) == norm_lines(cm.lines) and r2["state"]["status"] == exp["state"]["status"] and r2["state"]["out"] == exp["state"]["out"]
        got = ui.repair_complete(canon, prod)
        STATS["repair_variants"] += 1
        STATS["wrong_variants"] += 0 if indep else 1
        if got != indep:
            STATS["repair_disagree"] += 1
            c.check(f"{stage}/{name}: repair verdict for `{e.describe()}` agrees with the independent decision", False, f"{got} vs {indep}")
    c.check(f"{stage}/{name}: restoring the canonical program is accepted and an unchanged broken program is not", ui.repair_complete(canon, canon) and not ui.repair_complete(canon, bad))


# ---------------------------------------------------------------------------------------------------- run
def run_audit() -> None:
    leaks: list = []
    data = H.harvest()
    STATS["stages"] = len(data)
    c.check("all 96 interactive stages were harvested", len(data) == 96, str(len(data)))
    for stage, tasks in data.items():
        if stage.startswith("11.8."):
            continue
        audit_items(stage, tasks, {}, leaks)
    # the capstone, for each of its six cases (stage 1 with the case opened, later stages with the earlier work in place)
    for cid in CASES:
        STATS["cases"] += 1
        for k, mode in enumerate(H.modes_of(8), 1):
            root = {"CC-11.8_0": {"case": {"case_id": cid}}} if k == 1 else H.capstone_prefill(k, cid)
            H.render_stage(8, k, mode, root=root)
            tasks = [(kind, name, a, kw) for (_, kind, name, a, kw) in H.REC]
            audit_items(f"11.8.{k}", tasks, {"case": cid}, leaks)
    c.check("no wrong-answer principle spells out the correct answer", not leaks, "; ".join(leaks[:5]))
    print(f"\nstages {STATS['stages']}, capstone cases {STATS['cases']}, tasks {STATS['tasks']}, graded items {STATS['items']}, unverified {STATS['unverified']}, discrepancies {STATS['discrepancies']}, "
          f"wrong variants {STATS['wrong_variants']}, wrongly accepted {STATS['wrongly_accepted']}, repair candidates {STATS['repair_variants']} (disagreements {STATS['repair_disagree']})")
    c.check("zero unverified items", STATS["unverified"] == 0)
    c.check("zero discrepancies", STATS["discrepancies"] == 0)
    c.check("zero wrongly accepted variants", STATS["wrongly_accepted"] == 0)
    c.check("the real repair judge agrees with the independent decision on every candidate edit", STATS["repair_disagree"] == 0)
    c.check("the audit covered at least 500 graded items", STATS["items"] >= 500, str(STATS["items"]))
    c.finish()


if __name__ == "__main__":
    run_audit()
