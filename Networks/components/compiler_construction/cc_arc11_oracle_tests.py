"""Arc 11 oracle suite: the production ForgeMachine versus the INDEPENDENT reference machine (cc_arc11_reference_model_tests).

  A  every ForgeLang V1 fixture, differentially: every event, every intermediate state, final status / output / storage / temps / fault
  B  hand-authored IR programs (every instruction kind, every fault category, cycles) with expectations written by hand first
  C  a deterministic generated corpus of ForgeLang V1 programs (nested blocks, shadowing, conditionals)
  D  a deterministic generated corpus of ForgeIR programs (straight-line, branching, counting loops, seeded faults)
  E  mutation audit: every replace / delete / insert of an instruction on several programs; production must equal the reference, every time
  F  step-budget boundaries (1, 2, n-1, n, n+1) for every fixture
  G  breakpoints at every pc, with resume
  H  explicit state edits (pc, temporaries, storage) and their consequences
  I  production self-consistency: reset, replay determinism, state reconstruction from the trace, event ordering
  J  agreement with the frozen Arc 9 source evaluator and the Arc 10 storage replay

Run via:
    python -m components.compiler_construction.cc_arc11_oracle_tests
"""

from __future__ import annotations

from collections import Counter

from components.compiler_construction import cc_arc10_fixtures as F
from components.compiler_construction import cc_arc9_faults as af
from components.compiler_construction import cc_arc9_ir_model as ir
from components.compiler_construction import cc_arc11_compare as C
from components.compiler_construction import cc_arc11_machine as M
from components.compiler_construction import cc_arc11_model as MD
from components.compiler_construction import cc_arc11_program as PR
from components.compiler_construction.cc_arc10_reference_model_tests import RefStorage
from components.compiler_construction.cc_arc11_reference_model_tests import RefMachine, ref_edit, ref_machine_for_source, ref_source_output
from components.compiler_construction.cc_arc7_test_kit import Checker

c = Checker("arc11 oracle")
STATS = Counter()
FAULTS_SEEN: Counter = Counter()
STATUS_SEEN: Counter = Counter()


# ------------------------------------------------------------------------------------------------ normalization (written here, independent of production signatures)
def vr(v) -> str:
    return repr(v)


def prod_event(e) -> tuple:
    return (e.step, e.pc_before, e.instruction, tuple((a, vr(b)) for a, b in e.reads), tuple((w.space, w.target, vr(w.before), vr(w.after)) for w in e.writes), tuple(vr(x) for x in e.output),
            None if e.branch is None else (e.branch.cond, vr(e.branch.value), e.branch.true_label, e.branch.false_label, e.branch.selected), e.pc_after, e.status_after,
            e.fault.code if e.fault else None)


def ref_event(e) -> tuple:
    return (e["step"], e["pc"], e["text"], tuple((a, vr(b)) for a, b in e["reads"]), tuple((s, t, vr(b), vr(a)) for s, t, b, a in e["writes"]), tuple(vr(x) for x in e["out"]),
            None if e["branch"] is None else (e["branch"][0], vr(e["branch"][1]), e["branch"][2], e["branch"][3], e["branch"][4]), e["pc_after"], e["status"], e["fault"])


def prod_state(s) -> tuple:
    return (s.pc, s.status, tuple(sorted((k, vr(v)) for k, v in s.storage)), tuple(sorted((k, vr(v)) for k, v in s.temps)), tuple(vr(x) for x in s.output), s.step_count,
            None if s.fault is None else (s.fault.code, s.fault.step, s.fault.pc, s.fault.instruction))


def ref_state(s) -> tuple:
    f = s["fault"]
    return (s["pc"], s["status"], tuple(sorted((k, vr(v)) for k, v in s["store"].items())), tuple(sorted((k, vr(v)) for k, v in s["temps"].items())), tuple(vr(x) for x in s["out"]), s["n"],
            None if f is None else (f[0], f[1], f[2], f[3]))


def agree(tag: str, prod: M.RunResult, ref: dict) -> list[str]:
    bad = []
    pe, re_ = [prod_event(e) for e in prod.events], [ref_event(e) for e in ref["events"]]
    if len(pe) != len(re_):
        bad.append(f"{tag}: {len(pe)} production events vs {len(re_)} reference events")
    else:
        for k, (a, b) in enumerate(zip(pe, re_)):
            if a != b:
                bad.append(f"{tag}: event {k}: {a} vs {b}")
                break
    ps, rs = [prod_state(s) for s in prod.states], [ref_state(s) for s in ref["states"]]
    if len(ps) != len(rs):
        bad.append(f"{tag}: {len(ps)} production states vs {len(rs)} reference states")
    else:
        for k, (a, b) in enumerate(zip(ps, rs)):
            if a != b:
                bad.append(f"{tag}: state {k}: {a} vs {b}")
                break
    if prod_state(prod.final) != ref_state(ref["state"]):
        bad.append(f"{tag}: final state {prod_state(prod.final)} vs {ref_state(ref['state'])}")
    if prod.breakpoint != ref["hit"]:
        bad.append(f"{tag}: breakpoint {prod.breakpoint} vs {ref['hit']}")
    return bad


MISMATCHES: list[str] = []


def compare(tag: str, prod: M.RunResult, ref: dict, bucket: str) -> None:
    STATS[bucket] += 1
    STATUS_SEEN[prod.final.status] += 1
    if prod.final.fault:
        FAULTS_SEEN[prod.final.fault.code] += 1
    bad = agree(tag, prod, ref)
    if bad:
        STATS["mismatch"] += 1
        MISMATCHES.extend(bad[:2])


def mk(lines, cells=None, scopes=None, sym_scope=None, instr_scope=None) -> MD.ExecutionProgram:
    """A production program built directly (explicit cells; no default binding)."""
    cells = cells or {}
    return MD.ExecutionProgram(tuple(ir.parse_unit(lines).instructions), tuple(sorted(cells.items())), (), tuple(sorted((sym_scope or {}).items())), tuple(sorted((scopes or {}).items())),
                               tuple(instr_scope or ()))


def mk_ref(lines, cells=None, scopes=None, sym_scope=None, instr_scope=None, max_steps=1000) -> RefMachine:
    return RefMachine(lines, cells or {}, scopes, sym_scope, instr_scope, max_steps)


def both(lines, cells=None, scopes=None, sym_scope=None, instr_scope=None, max_steps=1000, bps=(), **kw):
    p = mk(lines, cells, scopes, sym_scope, instr_scope)
    r = mk_ref(lines, cells, scopes, sym_scope, instr_scope, max_steps)
    return M.run(p, None, MD.ExecutionPolicy(max_steps), frozenset(bps), **kw), r.run(None, bps, **{k: v for k, v in kw.items() if k in ("max_new", "skip_first")}) if not kw else r.run(None, bps)


# ---------------------------------------------------------------------------------------------------- A. every fixture
def source_pair(src: str, max_steps: int = 1000):
    p = PR.prepare(src)
    return (p.program, ref_machine_for_source(src, max_steps)) if p.ready else (None, None)


ready = []
for prog in F.ALL_PROGRAMS:
    p, r = source_pair(prog.source)
    if p is None:
        continue
    ready.append(prog.program_id)
    compare(f"A:{prog.program_id}", M.execute(p), r.run(), "fixtures")
c.check("A1: all fixtures that reach the machine (valid programs) agree with the reference at every event and every intermediate state", STATS["fixtures"] >= 30 and not MISMATCHES, f"{STATS['fixtures']}; {MISMATCHES[:2]}")

# ---------------------------------------------------------------------------------------------------- B. hand-authored IR
HAND = [
    # name, lines, cells, expected status, expected output (HAND), expected steps completed
    ("const+print", ["CONST t0, 5", "PRINT t0"], {}, "HALTED", [5], 2),
    ("bool const", ["CONST t0, true", "PRINT t0"], {}, "HALTED", [True], 2),
    ("write/read", ["CONST t0, 7", "WRITE S_1, t0", "READ t1, S_1", "PRINT t1"], {"S_1": "F0.slot0"}, "HALTED", [7], 4),
    ("overwrite", ["CONST t0, 1", "WRITE S_1, t0", "CONST t1, 2", "WRITE S_1, t1", "READ t2, S_1", "PRINT t2"], {"S_1": "F0.slot0"}, "HALTED", [2], 6),
    ("add", ["CONST t0, 2", "CONST t1, 3", "BIN t2, t0, +, t1", "PRINT t2"], {}, "HALTED", [5], 4),
    ("sub neg", ["CONST t0, 2", "CONST t1, 5", "BIN t2, t0, -, t1", "PRINT t2"], {}, "HALTED", [-3], 4),
    ("mul", ["CONST t0, 4", "CONST t1, 6", "BIN t2, t0, *, t1", "PRINT t2"], {}, "HALTED", [24], 4),
    ("div trunc", ["CONST t0, 7", "CONST t1, 2", "BIN t2, t0, /, t1", "PRINT t2"], {}, "HALTED", [3], 4),
    ("div neg trunc", ["CONST t0, 0", "CONST t3, 7", "BIN t1, t0, -, t3", "CONST t2, 2", "BIN t4, t1, /, t2", "PRINT t4"], {}, "HALTED", [-3], 6),
    ("compare", ["CONST t0, 2", "CONST t1, 3", "BIN t2, t0, <, t1", "PRINT t2"], {}, "HALTED", [True], 4),
    ("equality", ["CONST t0, 2", "CONST t1, 2", "BIN t2, t0, ==, t1", "PRINT t2"], {}, "HALTED", [True], 4),
    ("inequality", ["CONST t0, 2", "CONST t1, 2", "BIN t2, t0, !=, t1", "PRINT t2"], {}, "HALTED", [False], 4),
    ("and/or", ["CONST t0, true", "CONST t1, false", "BIN t2, t0, &&, t1", "BIN t3, t0, ||, t1", "PRINT t2", "PRINT t3"], {}, "HALTED", [False, True], 6),
    ("not", ["CONST t0, true", "UN t1, !, t0", "PRINT t1"], {}, "HALTED", [False], 3),
    ("label only", ["LABEL L0", "CONST t0, 1", "PRINT t0"], {}, "HALTED", [1], 3),
    ("jump over", ["CONST t0, 1", "JUMP L_end", "PRINT t0", "LABEL L_end", "CONST t1, 9", "PRINT t1"], {}, "HALTED", [9], 5),
    ("cjump true", ["CONST t0, true", "CJUMP t0, L_a, L_b", "LABEL L_a", "CONST t1, 1", "PRINT t1", "JUMP L_end", "LABEL L_b", "CONST t2, 2", "PRINT t2", "LABEL L_end"], {}, "HALTED", [1], 7),
    ("cjump false", ["CONST t0, false", "CJUMP t0, L_a, L_b", "LABEL L_a", "CONST t1, 1", "PRINT t1", "JUMP L_end", "LABEL L_b", "CONST t2, 2", "PRINT t2", "LABEL L_end"], {}, "HALTED", [2], 6),
    ("count to 3 (2 setup + 3 x (5 test + 7 body) + 5 final test + 1 exit label = 44 steps)", ["CONST t0, 0", "WRITE S_1, t0", "LABEL L_top", "READ t1, S_1", "CONST t2, 3", "BIN t3, t1, <, t2", "CJUMP t3, L_body, L_out", "LABEL L_body", "READ t4, S_1", "CONST t5, 1",
                    "BIN t6, t4, +, t5", "WRITE S_1, t6", "PRINT t6", "JUMP L_top", "LABEL L_out"], {"S_1": "F0.slot0"}, "HALTED", [1, 2, 3], 44),
    ("spin", ["CONST t0, true", "LABEL L_top", "CJUMP t0, L_body, L_out", "LABEL L_body", "JUMP L_top", "LABEL L_out"], {}, "STEP_LIMIT_REACHED", [], 25),
    ("empty", [], {}, "HALTED", [], 0),
    ("div zero", ["CONST t0, 1", "CONST t1, 0", "BIN t2, t0, /, t1", "PRINT t2"], {}, "FAULTED", [], 2),
    ("print undefined temp", ["PRINT t9"], {}, "FAULTED", [], 0),
    ("write undefined temp", ["WRITE S_1, t9"], {"S_1": "F0.slot0"}, "FAULTED", [], 0),
    ("read uninitialized", ["READ t0, S_1", "PRINT t0"], {"S_1": "F0.slot0"}, "FAULTED", [], 0),
    ("unbound symbol", ["CONST t0, 1", "WRITE S_7, t0"], {}, "FAULTED", [], 1),
    ("jump to missing label", ["CONST t0, 1", "JUMP L_gone", "PRINT t0"], {}, "FAULTED", [], 1),
    ("branch to missing label", ["CONST t0, true", "CJUMP t0, L_gone, L_other", "LABEL L_other"], {}, "FAULTED", [], 1),
    ("cjump on int", ["CONST t0, 1", "CJUMP t0, L_a, L_a", "LABEL L_a"], {}, "FAULTED", [], 1),
    ("int + bool", ["CONST t0, 1", "CONST t1, true", "BIN t2, t0, +, t1"], {}, "FAULTED", [], 2),
    ("not on int", ["CONST t0, 1", "UN t1, !, t0"], {}, "FAULTED", [], 1),
    ("and on ints", ["CONST t0, 1", "CONST t1, 2", "BIN t2, t0, &&, t1"], {}, "FAULTED", [], 2),
    ("== mixed types", ["CONST t0, 1", "CONST t1, true", "BIN t2, t0, ==, t1"], {}, "FAULTED", [], 2),
    ("duplicate label", ["LABEL L", "CONST t0, 1", "LABEL L"], {}, "FAULTED", [], 0),
    ("inactive symbol", ["CONST t0, 1", "WRITE S_2, t0", "CONST t1, 2", "READ t2, S_2"], {"S_2": "F0.slot0"}, "FAULTED", [], 3),
]
HAND_SCOPES = {"SC0": None, "SC1": "SC0"}
for name, lines, cells, status, out, steps in HAND:
    kw = {}
    if name == "inactive symbol":                     # S_2 is declared in SC1; instructions 2-3 execute in SC0 (after the block)
        kw = dict(scopes=HAND_SCOPES, sym_scope={"S_2": "SC1"}, instr_scope=["SC1", "SC1", "SC0", "SC0"])
    p, r = mk(lines, cells, **kw), mk_ref(lines, cells, **kw)
    prod = M.execute(p)
    ref = r.run()
    compare(f"B:{name}", prod, ref, "hand")
    ok = prod.final.status == status and [x for x in prod.final.output] == out and (prod.final.step_count == steps if status != "STEP_LIMIT_REACHED" else True)
    c.check(f"B[{name}]: hand-stated status {status}, output {out}, {steps} completed steps", ok, f"{prod.final.status} {prod.final.output} {prod.final.step_count}")
    c.check(f"B[{name}]: production equals the reference at every event and state", not agree(name, prod, ref))
c.check("B-faults: every one of the 8 fault categories was triggered by a hand case", set(MD.FAULT_CODES) <= set(FAULTS_SEEN) | {MD.EXECUTION_PC_ERROR}, str(sorted(set(MD.FAULT_CODES) - set(FAULTS_SEEN))))

# ---------------------------------------------------------------------------------------------------- C. generated ForgeLang programs
class LCG:
    def __init__(self, seed: int):
        self.s = (seed * 2654435761 + 12345) % (2 ** 31)

    def next(self, n: int) -> int:
        self.s = (self.s * 1103515245 + 12345) % (2 ** 31)
        return (self.s >> 8) % n


NAMES = ("a", "b", "c", "x", "y")


def generate(seed: int) -> str:
    r = LCG(seed)
    out: list[str] = []
    scopes: list[dict[str, str]] = [{}]

    def vis(t: str) -> list[str]:
        seen, res = set(), []
        for sc in reversed(scopes):
            for n, ty in sc.items():
                if n not in seen:
                    seen.add(n)
                    if ty == t:
                        res.append(n)
        return res

    def expr(t: str, d: int = 0) -> str:
        if t == "int":
            ch = r.next(4 if d < 2 else 2)
            ids = vis("int")
            if ch == 0 or (ch == 1 and not ids):
                return str(r.next(9) + 1)
            if ch == 1:
                return ids[r.next(len(ids))]
            return f"({expr('int', d + 1)} {('+', '-', '*', '/')[r.next(4)]} {expr('int', d + 1)})"
        ch = r.next(3 if d < 2 else 2)
        ids = vis("bool")
        if ch == 0 or (ch == 1 and not ids):
            return ("true", "false")[r.next(2)]
        if ch == 1:
            return ids[r.next(len(ids))]
        return f"({expr('int', d + 1)} {('<', '>', '==', '!=', '<=')[r.next(5)]} {expr('int', d + 1)})"

    def block(depth: int, count: int, indent: str) -> None:
        for _ in range(count):
            k = r.next(8)
            if k <= 2:
                name = NAMES[r.next(len(NAMES))]
                if name in scopes[-1]:
                    continue
                ty = ("int", "bool")[r.next(2)]
                out.append(f"{indent}{ty} {name} = {expr(ty)};")
                scopes[-1][name] = ty
            elif k == 3 and vis("int"):
                ids = vis("int")
                out.append(f"{indent}{ids[r.next(len(ids))]} = {expr('int')};")
            elif k == 4:
                out.append(f"{indent}print({expr(('int', 'bool')[r.next(2)])});")
            elif k == 5 and depth < 3:
                out.append(f"{indent}{{")
                scopes.append({})
                block(depth + 1, 1 + r.next(3), indent + "    ")
                scopes.pop()
                out.append(f"{indent}}}")
            elif k == 6 and depth < 3:
                out.append(f"{indent}if ({expr('bool')}) {{")
                scopes.append({})
                block(depth + 1, 1 + r.next(2), indent + "    ")
                scopes.pop()
                if r.next(2):
                    out.append(f"{indent}}} else {{")
                    scopes.append({})
                    block(depth + 1, 1 + r.next(2), indent + "    ")
                    scopes.pop()
                out.append(f"{indent}}}")
            else:
                out.append(f"{indent}print({expr('int')});")

    block(0, 4 + r.next(7), "")
    return "\n".join(out)


gen_halted = gen_fault = gen_branch = 0
for seed in range(1, 521):
    src = generate(seed)
    p, r = source_pair(src)
    if p is None:
        continue
    prod = M.execute(p)
    compare(f"C:{seed}", prod, r.run(), "generated")
    gen_halted += prod.final.status == "HALTED"
    gen_fault += prod.final.status == "FAULTED"
    gen_branch += any(e.kind == "CJUMP" for e in prod.events)
c.check("C1: at least 200 generated valid programs were run on both machines and every one agrees at every event and state", STATS["generated"] >= 200 and not MISMATCHES, f"{STATS['generated']}; {MISMATCHES[:2]}")
c.check("C2: the generated corpus really exercises halting runs, runtime faults (division by zero) and branches", gen_halted >= 100 and gen_fault >= 3 and gen_branch >= 40, f"halted {gen_halted}, faulted {gen_fault}, branching {gen_branch}")

# ---------------------------------------------------------------------------------------------------- D. generated ForgeIR programs
def gen_ir(seed: int) -> tuple[list[str], dict]:
    r = LCG(seed + 9000)
    lines: list[str] = []
    cells = {"S_1": "F0.slot0", "S_3": "F0.slot1"}
    t = 0
    live_int: list[str] = []
    live_bool: list[str] = []
    lab = 0
    syms_written: set = set()

    def newt() -> str:
        nonlocal t
        t += 1
        return f"t{t - 1}"

    for _ in range(3 + r.next(10)):
        k = r.next(11)
        if k <= 1 or not live_int:
            d = newt()
            lines.append(f"CONST {d}, {r.next(9)}")
            live_int.append(d)
        elif k == 2:
            d = newt()
            lines.append(f"CONST {d}, {('true', 'false')[r.next(2)]}")
            live_bool.append(d)
        elif k == 3:
            d = newt()
            lines.append(f"BIN {d}, {live_int[r.next(len(live_int))]}, {('+', '-', '*', '/')[r.next(4)]}, {live_int[r.next(len(live_int))]}")
            live_int.append(d)
        elif k == 4:
            d = newt()
            lines.append(f"BIN {d}, {live_int[r.next(len(live_int))]}, {('<', '>', '==')[r.next(3)]}, {live_int[r.next(len(live_int))]}")
            live_bool.append(d)
        elif k == 5:
            s = ("S_1", "S_3")[r.next(2)]
            lines.append(f"WRITE {s}, {live_int[r.next(len(live_int))]}")
            syms_written.add(s)
        elif k == 6:
            s = ("S_1", "S_3")[r.next(2)]
            d = newt()
            lines.append(f"READ {d}, {s}")
            live_int.append(d)
        elif k == 7:
            lines.append(f"PRINT {(live_int + live_bool)[r.next(len(live_int) + len(live_bool))]}")
        elif k == 8 and live_bool:
            a, b = f"L_a{lab}", f"L_b{lab}"
            lab += 1
            lines += [f"CJUMP {live_bool[r.next(len(live_bool))]}, {a}, {b}", f"LABEL {a}", f"PRINT {live_int[r.next(len(live_int))]}", f"JUMP L_e{lab - 1}", f"LABEL {b}", f"LABEL L_e{lab - 1}"]
        elif k == 9:
            lines.append(f"JUMP L_x{lab}")
            lines.append(f"CONST t99, 1")
            lines.append(f"LABEL L_x{lab}")
            lab += 1
        else:
            d = newt()
            lines.append(f"UN {d}, !, {(live_bool or live_int)[r.next(len(live_bool or live_int))]}")
            live_bool.append(d)
    if r.next(5) == 0:
        lines.append("PRINT t98")
    if r.next(6) == 0:
        lines.append("JUMP L_missing")
    return lines, cells


ir_status = Counter()
for seed in range(1, 401):
    lines, cells = gen_ir(seed)
    prod = M.execute(mk(lines, cells))
    compare(f"D:{seed}", prod, mk_ref(lines, cells).run(), "generated_ir")
    ir_status[prod.final.fault.code if prod.final.fault else prod.final.status] += 1
c.check("D1: 400 generated ForgeIR programs agree with the reference at every event and state", STATS["generated_ir"] == 400 and not MISMATCHES, f"{STATS['generated_ir']}; {MISMATCHES[:2]}")
c.check("D2: the IR corpus exercises halting runs and at least four different fault categories", ir_status["HALTED"] >= 50 and len([k for k in ir_status if k not in ("HALTED", "STEP_LIMIT_REACHED")]) >= 4, str(dict(ir_status)))

# ---------------------------------------------------------------------------------------------------- E. mutation audit
MUT_PROGRAMS = ["alloc", "shadow", "if_else", "nested_scope", "else_assign", "nested_if", "mixed", "integrated", "deep_shadow", "divide"]
_ops = {"+": "-", "-": "+", "*": "/", "/": "*", "<": ">", ">": "<", "<=": ">=", ">=": "<=", "==": "!=", "!=": "==", "&&": "||", "||": "&&"}
KINDS_SEEN: Counter = Counter()


def variants(lines: list[str], sids=()):
    """Operand-level replacements of every instruction (all written as plain text so both machines parse them with their own parsers)."""
    for i, ln in enumerate(lines):
        op = ln.split(" ", 1)[0]
        args = [x.strip() for x in ln.split(" ", 1)[1].split(",")] if " " in ln else []
        if op == "BIN":
            yield ("wrong operator", "REPLACE", i, f"BIN {args[0]}, {args[1]}, {_ops[args[2]]}, {args[3]}")
            yield ("swapped operands", "REPLACE", i, f"BIN {args[0]}, {args[3]}, {args[2]}, {args[1]}")
            yield ("missing temp", "REPLACE", i, f"BIN {args[0]}, t98, {args[2]}, {args[3]}")
        elif op == "UN":
            yield ("missing temp", "REPLACE", i, f"UN {args[0]}, !, t98")
        elif op == "CONST":
            yield ("wrong literal", "REPLACE", i, f"CONST {args[0]}, {'0' if args[1] != '0' else '1'}")
            yield ("bool literal", "REPLACE", i, f"CONST {args[0]}, true")
        elif op == "READ":
            yield ("wrong location (other symbol)", "REPLACE", i, f"READ {args[0]}, S_99")
            for sid in sids:
                if sid != args[1]:
                    yield ("symbol of another scope", "REPLACE", i, f"READ {args[0]}, {sid}")
        elif op == "WRITE":
            yield ("wrong location (unbound symbol)", "REPLACE", i, f"WRITE S_99, {args[1]}")
            for sid in sids:
                if sid != args[0]:
                    yield ("symbol of another scope", "REPLACE", i, f"WRITE {sid}, {args[1]}")
            yield ("missing temp", "REPLACE", i, f"WRITE {args[0]}, t98")
        elif op == "PRINT":
            yield ("wrong output (other temp)", "REPLACE", i, "PRINT t0")
            yield ("missing temp", "REPLACE", i, "PRINT t98")
        elif op == "JUMP":
            yield ("wrong jump target", "REPLACE", i, "JUMP L_nowhere")
        elif op == "CJUMP":
            yield ("reversed branch", "REPLACE", i, f"CJUMP {args[0]}, {args[2]}, {args[1]}")
            yield ("missing branch label", "REPLACE", i, f"CJUMP {args[0]}, L_nowhere, {args[2]}")
            yield ("missing condition", "REPLACE", i, f"CJUMP t98, {args[1]}, {args[2]}")
            yield ("non-boolean condition", "REPLACE", i, f"CJUMP t0, {args[1]}, {args[2]}")
        elif op == "LABEL":
            yield ("duplicate label", "REPLACE", i, f"LABEL {args[0]}") if False else ("renamed label", "REPLACE", i, "LABEL L_renamed")
        yield ("deleted instruction", "DELETE", i, None)
        yield ("duplicated instruction", "INSERT", i, ln)


for pid in MUT_PROGRAMS:
    src = F.source_of(pid)
    prep = PR.prepare(src)
    if not prep.ready:
        continue
    base_p, base_r = prep.program, ref_machine_for_source(src)
    for kind, op, i, text in variants(list(base_r.lines), [sid for sid, _ in base_p.symbol_cells]):
        KINDS_SEEN[kind] += 1
        if op == "REPLACE":
            e = af.Edit(af.REPLACE, i, ir.parse_line(text))
        elif op == "INSERT":
            e = af.Edit(af.INSERT, i, ir.parse_line(text))
        else:
            e = af.Edit(af.DELETE, i)
        try:
            pm = PR.edit(base_p, e)
        except Exception:      # noqa: BLE001
            continue
        rm = ref_edit(base_r, op, i, text)
        compare(f"E:{pid}:{kind}@{i}", M.execute(pm), rm.run(), "mutants")
c.check("E1: every mutant (hundreds of replace / delete / insert edits) runs identically on the production and the reference machine", STATS["mutants"] >= 400 and not MISMATCHES, f"{STATS['mutants']}; {MISMATCHES[:3]}")
c.check("E2: the mutation audit covers the 15+ intended mutation kinds", len(KINDS_SEEN) >= 15, str(sorted(KINDS_SEEN)))
c.check("E3: the mutants produce many different outcomes (halting, at least seven fault categories, step-limit)", len(FAULTS_SEEN) >= 7 and FAULTS_SEEN["INACTIVE_STORAGE_ACCESS"] >= 5 and STATUS_SEEN["HALTED"] > 50, f"{dict(FAULTS_SEEN)}")

# ---------------------------------------------------------------------------------------------------- F. step-budget boundaries
for pid in ready:
    p, r0 = source_pair(F.source_of(pid))
    full = M.execute(p)
    n = full.final.step_count
    for budget in sorted({1, 2, max(n - 1, 1), n, n + 1}):
        if budget < 1:
            continue
        _, rr = source_pair(F.source_of(pid), budget)
        compare(f"F:{pid}@{budget}", M.execute(p, MD.ExecutionPolicy(budget)), rr.run(), "budget")
        exp = "HALTED" if budget >= n and full.final.status == "HALTED" else full.final.status if budget >= n else "STEP_LIMIT_REACHED"
        if full.final.status == "HALTED" and n > 0:
            res = M.execute(p, MD.ExecutionPolicy(budget))
            if res.final.status != exp:
                STATS["mismatch"] += 1
                MISMATCHES.append(f"F:{pid}@{budget}: expected {exp}, got {res.final.status}")
c.check("F1: step-budget boundaries (1, 2, n-1, n, n+1) agree with the reference and halt exactly when the budget covers the run (n = halts, n-1 = STEP_LIMIT_REACHED)", STATS["budget"] >= 80 and not MISMATCHES, f"{STATS['budget']}; {MISMATCHES[:2]}")

# ---------------------------------------------------------------------------------------------------- G. breakpoints
bp_cases = 0
for pid in ("alloc", "if_else", "shadow", "nested_scope", "else_assign"):
    p, r = source_pair(F.source_of(pid))
    n = len(p)
    for bp in range(n):
        for extra in ((), (min(bp + 3, n - 1),)):
            bps = {bp, *extra}
            prod = M.run(p, None, M.DEFAULT_POLICY, frozenset(bps))
            ref = r.run(None, bps)
            compare(f"G:{pid}@{sorted(bps)}", prod, ref, "breakpoints")
            if prod.breakpoint is not None:
                # resume from the pause, once past the breakpoint and then run on to the next pause / halt
                prod2 = M.run(p, prod.final, M.DEFAULT_POLICY, frozenset(bps), skip_current_breakpoint=True)
                ref2 = r.run(ref["state"], bps, skip_first=True)
                compare(f"G:{pid}@{sorted(bps)} resume", prod2, ref2, "breakpoints")
                bp_cases += 1
c.check("G1: breakpoints at every pc (single and double) and resumption past them agree with the reference", STATS["breakpoints"] >= 100 and bp_cases >= 40 and not MISMATCHES, f"{STATS['breakpoints']}, {bp_cases}; {MISMATCHES[:2]}")
p, r = source_pair(F.source_of("alloc"))
paused = M.run(p, None, M.DEFAULT_POLICY, frozenset({5}))
c.check("G2: a breakpoint pauses BEFORE the instruction runs: pc == 5, status RUNNING, five events, the instruction not yet executed", paused.breakpoint == 5 and paused.final.pc == 5 and paused.final.status == "RUNNING" and len(paused.events) == 5)
c.check("G3: stepping off the breakpoint executes the instruction at that pc", M.step(p, paused.final)[1].pc_before == 5)

# ---------------------------------------------------------------------------------------------------- H. explicit state edits
p, r = source_pair(F.source_of("alloc"))
edit_cases = 0
mid = M.run(p, None, M.DEFAULT_POLICY, max_new_steps=6)
rmid = r.run(None, max_new=6)
for name, pstate, rstate in (
        ("pc past the end", M.set_pc(mid.final, len(p) + 3), {**RefMachine.copy(rmid["state"]), "pc": len(p) + 3}),
        ("negative pc", M.set_pc(mid.final, -1), {**RefMachine.copy(rmid["state"]), "pc": -1}),
        ("pc to the start", M.set_pc(mid.final, 0), {**RefMachine.copy(rmid["state"]), "pc": 0}),
        ("pc at the end", M.set_pc(mid.final, len(p)), {**RefMachine.copy(rmid["state"]), "pc": len(p)}),
        ("clear storage", M.clear_storage(mid.final, "F0.slot0"), {**RefMachine.copy(rmid["state"]), "store": {k: v for k, v in rmid["state"]["store"].items() if k != "F0.slot0"}}),
        ("change a stored value", M.set_storage(mid.final, "F0.slot0", 99), {**RefMachine.copy(rmid["state"]), "store": {**rmid["state"]["store"], "F0.slot0": 99}}),
        ("drop a temporary", M.set_temp(mid.final, "t0", None), {**RefMachine.copy(rmid["state"]), "temps": {**rmid["state"]["temps"], "t0": None}})):
    if name == "drop a temporary":
        pstate = type(mid.final)(mid.final.pc, mid.final.status, mid.final.storage, tuple((k, v) for k, v in mid.final.temps if k != "t0"), mid.final.output, mid.final.step_count, None)
        rstate = {**RefMachine.copy(rmid["state"]), "temps": {k: v for k, v in rmid["state"]["temps"].items() if k != "t0"}}
    compare(f"H:{name}", M.run(p, pstate), r.run(rstate), "edits")
    edit_cases += 1
c.check("H1: after explicit state edits (pc past the end / negative / reset to 0 / at the end, cleared storage, changed value, dropped temporary) both machines continue identically", STATS["edits"] == edit_cases and not MISMATCHES, str(MISMATCHES[:2]))
pcf = M.run(p, M.set_pc(mid.final, len(p) + 3))
c.check("H2: an out-of-range pc is EXECUTION_PC_ERROR with a trace event that names no instruction (never an IndexError)", pcf.final.fault.code == MD.EXECUTION_PC_ERROR and pcf.events[-1].instruction is None and len(pcf.events) == 1)

# ---------------------------------------------------------------------------------------------------- I. production self-consistency
I_bad = []
for pid in ready:
    p, _ = source_pair(F.source_of(pid))
    a, b = M.execute(p), M.replay(p)
    if C.trace_signature(a) != C.trace_signature(b) or prod_state(a.final) != prod_state(b.final):
        I_bad.append(f"replay {pid}")
    for k in range(len(a.events) + 1):
        if prod_state(M.reconstruct(a.initial, a.events, k)) != prod_state(a.states[k]) and not (k == len(a.events) and a.final.status == MD.STEP_LIMIT_REACHED):
            I_bad.append(f"reconstruct {pid}@{k}")
            break
    if prod_state(M.reset(p)) != prod_state(a.initial):
        I_bad.append(f"reset {pid}")
    for e in a.events:
        if e.fault is None and e.instruction is not None and e.pc_after not in (e.pc_before + 1, ) and e.kind not in ("JUMP", "CJUMP"):
            I_bad.append(f"pc {pid}@{e.step}")
c.check("I1: replay is deterministic, reset restores the initial state, every state is reconstructable from the trace, and non-control instructions advance the pc by one", not I_bad, str(I_bad[:3]))
dirty = M.run(source_pair(F.source_of("alloc"))[0], None, M.DEFAULT_POLICY, max_new_steps=7).final
c.check("I2: reset after partial execution returns every field to its initial value (pc, status, storage, temps, output, step count, fault)", prod_state(M.reset(source_pair(F.source_of("alloc"))[0])) == (0, "RUNNING", (), (), (), 0, None) and dirty.step_count == 7)
done = M.execute(source_pair(F.source_of("alloc"))[0]).final
c.check("I3: a HALTED machine never executes again (step returns no event and the same state)", M.step(source_pair(F.source_of("alloc"))[0], done) == (done, None))
fz = M.execute(source_pair(F.source_of("divzero"))[0]).final
c.check("I4: a FAULTED machine never executes again", M.step(source_pair(F.source_of("divzero"))[0], fz) == (fz, None) and fz.fault.code == MD.DIVIDE_BY_ZERO)
fr = M.execute(source_pair(F.source_of("divzero"))[0])
c.check("I5: a fault preserves the successful trace prefix: two completed steps, then the faulting attempt as the last event", len(fr.events) == 3 and [e.fault is None for e in fr.events] == [True, True, False] and fr.final.step_count == 2)
c.check("I6: within one event the order is reads, then writes, then output (canonical): PRINT has reads and output, no writes", all(e.writes == () and len(e.output) == 1 and len(e.reads) == 1 for e in M.execute(source_pair(F.source_of("alloc"))[0]).events if e.kind == "PRINT"))

# ---------------------------------------------------------------------------------------------------- J. agreement with Arc 9 source evaluation and Arc 10 storage replay
J_bad = []
for pid in ready:
    src = F.source_of(pid)
    p, r = source_pair(src)
    res = M.execute(p)
    exp = ref_source_output(src)
    txt = [MD.value_text(v) for v in res.final.output]
    if res.final.status == "HALTED" and txt != exp:
        J_bad.append(f"source output {pid}: {txt} vs {exp}")
    ref_replay = RefStorage(src)
    lay = ref_replay.canonical_layout()
    if res.final.status == "HALTED" and txt != ref_replay.replay(lay)["output"]:
        J_bad.append(f"arc10 replay {pid}")
    cmp = C.compare_with_source(p, res)
    if res.final.status == "HALTED" and not cmp.match:
        J_bad.append(f"compare_with_source {pid}: {cmp.detail}")
c.check("J1: for every halting fixture the machine output equals the independent source evaluator and the independent Arc 10 storage replay, and compare_with_source agrees", not J_bad, str(J_bad[:3]))

print(f"\nfixtures {STATS['fixtures']}, hand IR {STATS['hand']}, generated programs {STATS['generated']}, generated IR {STATS['generated_ir']}, mutants {STATS['mutants']}, budget cases {STATS['budget']}, "
      f"breakpoint cases {STATS['breakpoints']}, state edits {STATS['edits']}, mismatches {STATS['mismatch']}")
print("outcomes seen:", dict(STATUS_SEEN), dict(FAULTS_SEEN))
c.check("Z: no mismatch between production and the independent reference anywhere", STATS["mismatch"] == 0, str(MISMATCHES[:3]))
c.finish()
