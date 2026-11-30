"""Arc 9 INDEPENDENT ORACLE tests.

Production (lowering, blocks, CFG, validator, interpreter, source evaluator) is compared with the separately written reference
model (`cc_arc9_reference_model_tests`) on:
  A. hand-authored expected ForgeIR for many small programs;
  B. every fixture: canonical text, provenance, blocks, edges, reachability, execution, source evaluation;
  C. a deterministic, type-aware GENERATED corpus (200+ valid programs), including run-time faults;
  D. normalization rules (what a rename may and may not hide);
  E. determinism / no shared counters; bounded execution;
  F. mutation tests: the validator and the reconciliation are not vacuous.

Run via:
    python -m components.compiler_construction.cc_arc9_oracle_tests
"""

from __future__ import annotations

import random

from components.compiler_construction import cc_arc9_cfg_model as cfgm
from components.compiler_construction import cc_arc9_faults as faults
from components.compiler_construction import cc_arc9_fixtures as F
from components.compiler_construction import cc_arc9_interpreter as interp
from components.compiler_construction import cc_arc9_ir_model as ir
from components.compiler_construction import cc_arc9_lowering as lo
from components.compiler_construction import cc_arc9_profile as P
from components.compiler_construction import cc_arc9_source_eval as se
from components.compiler_construction import cc_arc9_validator as va
from components.compiler_construction.cc_arc7_test_kit import Checker
from components.compiler_construction.cc_arc9_reference_model_tests import (RefInterpreter, RefLowerer, ref_blocks, ref_edges, ref_leaders, ref_reachable,
                                                                           ref_source_eval)

c = Checker("arc9 oracle")
NL = chr(10)


def S(*lines):
    return NL.join(lines)


def prod_lines(src):
    r = lo.lower_source(src)
    return list(r.unit.texts()) if r.lowered else None


# =========================================================================================================== A. hand-authored lowering
HAND = {
    "print(2);": ["CONST t0, 2", "PRINT t0"],
    "print(true);": ["CONST t0, true", "PRINT t0"],
    "print(2 + 3);": ["CONST t0, 2", "CONST t1, 3", "BIN t2, t0, +, t1", "PRINT t2"],
    "print(2 + 3 * 4);": ["CONST t0, 2", "CONST t1, 3", "CONST t2, 4", "BIN t3, t1, *, t2", "BIN t4, t0, +, t3", "PRINT t4"],
    "print((2 + 3) * 4);": ["CONST t0, 2", "CONST t1, 3", "BIN t2, t0, +, t1", "CONST t3, 4", "BIN t4, t2, *, t3", "PRINT t4"],
    "print(1 - 2 - 3);": ["CONST t0, 1", "CONST t1, 2", "BIN t2, t0, -, t1", "CONST t3, 3", "BIN t4, t2, -, t3", "PRINT t4"],
    "print(!true);": ["CONST t0, true", "UN t1, !, t0", "PRINT t1"],
    "print(3 < 5);": ["CONST t0, 3", "CONST t1, 5", "BIN t2, t0, <, t1", "PRINT t2"],
    "print(true && false || true);": ["CONST t0, true", "CONST t1, false", "BIN t2, t0, &&, t1", "CONST t3, true", "BIN t4, t2, ||, t3", "PRINT t4"],
    "print(7 / 2);": ["CONST t0, 7", "CONST t1, 2", "BIN t2, t0, /, t1", "PRINT t2"],
    S("int x = 3;", "print(x);"): ["CONST t0, 3", "WRITE S_1, t0", "READ t1, S_1", "PRINT t1"],
    S("int x = 3;", "int y = 4;", "print(x + y);"): ["CONST t0, 3", "WRITE S_1, t0", "CONST t1, 4", "WRITE S_3, t1", "READ t2, S_1", "READ t3, S_3", "BIN t4, t2, +, t3", "PRINT t4"],
    S("int x = 3;", "x = x + 1;", "print(x);"): ["CONST t0, 3", "WRITE S_1, t0", "READ t1, S_1", "CONST t2, 1", "BIN t3, t1, +, t2", "WRITE S_1, t3", "READ t4, S_1", "PRINT t4"],
    S("bool b = true;", "print(b);"): ["CONST t0, true", "WRITE S_1, t0", "READ t1, S_1", "PRINT t1"],
    S("int x = 10;", "{", "    int x = 20;", "    print(x);", "}", "print(x);"):
        ["CONST t0, 10", "WRITE S_1, t0", "CONST t1, 20", "WRITE S_4, t1", "READ t2, S_4", "PRINT t2", "READ t3, S_1", "PRINT t3"],
    S("int x = 5;", "if (x > 3) {", "    print(x);", "}"):
        ["CONST t0, 5", "WRITE S_1, t0", "READ t1, S_1", "CONST t2, 3", "BIN t3, t1, >, t2", "CJUMP t3, L_then0, L_end0", "LABEL L_then0", "READ t4, S_1", "PRINT t4", "LABEL L_end0"],
    S("int x = 5;", "", "if (x < 10) {", "    print(x);", "} else {", "    print(0);", "}"):
        ["CONST t0, 5", "WRITE S_1, t0", "READ t1, S_1", "CONST t2, 10", "BIN t3, t1, <, t2", "CJUMP t3, L_then0, L_else0", "LABEL L_then0", "READ t4, S_1", "PRINT t4",
         "JUMP L_end0", "LABEL L_else0", "CONST t5, 0", "PRINT t5", "LABEL L_end0"],
    S("if (true) {", "    if (false) {", "        print(1);", "    }", "}"):
        ["CONST t0, true", "CJUMP t0, L_then0, L_end0", "LABEL L_then0", "CONST t1, false", "CJUMP t1, L_then1, L_end1", "LABEL L_then1", "CONST t2, 1", "PRINT t2", "LABEL L_end1", "LABEL L_end0"],
    S("if (true) {", "    print(1);", "} else {", "    if (false) {", "        print(2);", "    } else {", "        print(3);", "    }", "}"):
        ["CONST t0, true", "CJUMP t0, L_then0, L_else0", "LABEL L_then0", "CONST t1, 1", "PRINT t1", "JUMP L_end0", "LABEL L_else0", "CONST t2, false",
         "CJUMP t2, L_then1, L_else1", "LABEL L_then1", "CONST t3, 2", "PRINT t3", "JUMP L_end1", "LABEL L_else1", "CONST t4, 3", "PRINT t4", "LABEL L_end1", "LABEL L_end0"],
    "print(2 * (3 + 4));": ["CONST t0, 2", "CONST t1, 3", "CONST t2, 4", "BIN t3, t1, +, t2", "BIN t4, t0, *, t3", "PRINT t4"],
    "print(10 - 4 / 2);": ["CONST t0, 10", "CONST t1, 4", "CONST t2, 2", "BIN t3, t1, /, t2", "BIN t4, t0, -, t3", "PRINT t4"],
    "print(2 <= 3);": ["CONST t0, 2", "CONST t1, 3", "BIN t2, t0, <=, t1", "PRINT t2"],
    "print(4 >= 4);": ["CONST t0, 4", "CONST t1, 4", "BIN t2, t0, >=, t1", "PRINT t2"],
    "print(1 == 1);": ["CONST t0, 1", "CONST t1, 1", "BIN t2, t0, ==, t1", "PRINT t2"],
    "print(1 != 2);": ["CONST t0, 1", "CONST t1, 2", "BIN t2, t0, !=, t1", "PRINT t2"],
    "print(!(1 < 2));": ["CONST t0, 1", "CONST t1, 2", "BIN t2, t0, <, t1", "UN t3, !, t2", "PRINT t3"],
    "print(1 + 2 + 3);": ["CONST t0, 1", "CONST t1, 2", "BIN t2, t0, +, t1", "CONST t3, 3", "BIN t4, t2, +, t3", "PRINT t4"],
    "print(2 * 3 + 4 * 5);": ["CONST t0, 2", "CONST t1, 3", "BIN t2, t0, *, t1", "CONST t3, 4", "CONST t4, 5", "BIN t5, t3, *, t4", "BIN t6, t2, +, t5", "PRINT t6"],
    "print(true || false);": ["CONST t0, true", "CONST t1, false", "BIN t2, t0, ||, t1", "PRINT t2"],
    S("bool ok = 1 < 2;", "print(ok);"): ["CONST t0, 1", "CONST t1, 2", "BIN t2, t0, <, t1", "WRITE S_1, t2", "READ t3, S_1", "PRINT t3"],
    S("int a = 1;", "int b = a;", "b = a + b;", "print(b);"):
        ["CONST t0, 1", "WRITE S_1, t0", "READ t1, S_1", "WRITE S_3, t1", "READ t2, S_1", "READ t3, S_3", "BIN t4, t2, +, t3", "WRITE S_3, t4", "READ t5, S_3", "PRINT t5"],
    S("int x = 1;", "{", "    x = x + 1;", "}", "print(x);"): ["CONST t0, 1", "WRITE S_1, t0", "READ t1, S_1", "CONST t2, 1", "BIN t3, t1, +, t2", "WRITE S_1, t3", "READ t4, S_1", "PRINT t4"],
    S("int r = 0;", "int n = 4;", "if (n > 2) {", "    r = n * 2;", "} else {", "    r = 0;", "}"):
        ["CONST t0, 0", "WRITE S_1, t0", "CONST t1, 4", "WRITE S_3, t1", "READ t2, S_3", "CONST t3, 2", "BIN t4, t2, >, t3", "CJUMP t4, L_then0, L_else0", "LABEL L_then0",
         "READ t5, S_3", "CONST t6, 2", "BIN t7, t5, *, t6", "WRITE S_1, t7", "JUMP L_end0", "LABEL L_else0", "CONST t8, 0", "WRITE S_1, t8", "LABEL L_end0"],
    S("bool b = true;", "if (b) {", "    print(1);", "}"): ["CONST t0, true", "WRITE S_1, t0", "READ t1, S_1", "CJUMP t1, L_then0, L_end0", "LABEL L_then0", "CONST t2, 1", "PRINT t2", "LABEL L_end0"],
    S("int x = 1;", "if (x == 1) {", "    print(1);", "}", "if (x != 1) {", "    print(2);", "}"):
        ["CONST t0, 1", "WRITE S_1, t0", "READ t1, S_1", "CONST t2, 1", "BIN t3, t1, ==, t2", "CJUMP t3, L_then0, L_end0", "LABEL L_then0", "CONST t4, 1", "PRINT t4", "LABEL L_end0",
         "READ t5, S_1", "CONST t6, 1", "BIN t7, t5, !=, t6", "CJUMP t7, L_then1, L_end1", "LABEL L_then1", "CONST t8, 2", "PRINT t8", "LABEL L_end1"],
    S("int x = 7;", "print(x / 2);"): ["CONST t0, 7", "WRITE S_1, t0", "READ t1, S_1", "CONST t2, 2", "BIN t3, t1, /, t2", "PRINT t3"],
    S("int x = 1;", "int y = 2;", "print(y - x);"): ["CONST t0, 1", "WRITE S_1, t0", "CONST t1, 2", "WRITE S_3, t1", "READ t2, S_3", "READ t3, S_1", "BIN t4, t2, -, t3", "PRINT t4"],
    "": [],
    S("print(1);", "print(2);"): ["CONST t0, 1", "PRINT t0", "CONST t1, 2", "PRINT t1"],
    S("{", "}"): [],
    S("int a = 1;", "{", "    {", "        a = 2;", "    }", "}"): ["CONST t0, 1", "WRITE S_1, t0", "CONST t1, 2", "WRITE S_1, t1"],
}
for src, want in HAND.items():
    got = prod_lines(src)
    c.check(f"A: hand-authored lowering of {src[:38]!r}: exact text", got == want, f"{got} != {want}")
    lw = RefLowerer(src)
    c.check(f"A: the reference lowerer agrees with the hand-authored text for {src[:38]!r}", lw.run() == want)
    if got is not None:
        u = lo.lower_source(src).unit
        kinds = [i.kind for i in u.instructions]
        c.check(f"A: shape invariants of {src[:30]!r}: every computed value has one defining instruction; temporaries are t0..t{len(u.definitions()) - 1} in order",
                len(u.definitions()) == sum(1 for i in u.instructions if i.defines() is not None) and list(u.definitions()) == [f"t{n}" for n in range(len(u.definitions()))] and kinds == [ln.split(" ")[0] for ln in want])

# =========================================================================================================== B. every fixture vs the reference
RULE_OF_KIND = {"Declaration": "R_DECL", "Assignment": "R_ASSIGN", "Print": "R_PRINT", "If": "R_IF", "IntegerLiteral": "R_LIT_INT", "BooleanLiteral": "R_LIT_BOOL",
                "Identifier": "R_IDENT", "Unary": "R_UNARY", "Binary": "R_BINARY"}


def check_program(tag, src):
    prog = P.build_program(src)
    lw = RefLowerer(src)
    ref = lw.run()
    ok = {}
    ok["text"] = list(prog.unit.texts()) == ref
    # provenance: node ids and rules agree with the reference's record of which node emitted each line
    prov_ok = len(prog.unit) == len(ref)
    sym_ok = True
    for n, ins in enumerate(prog.unit.instructions):
        p = ins.prov
        nk = lw.m.kind(lw.origin[n])
        if p is None or p.source_node_id != lw.origin[n] or p.rule_id != RULE_OF_KIND[nk]:
            prov_ok = False
        if ins.kind in (ir.READ, ir.WRITE) and (p is None or p.symbol_id != ins.a.sid):
            sym_ok = False
        if ins.kind in (ir.CONST, ir.READ, ir.BIN, ir.UN) and (p is None or p.temp != ins.dest.name):
            prov_ok = False
        if p is not None and p.span is not None:
            text = src[p.span[0]:p.span[1]]
            if nk == "IntegerLiteral" and text != str(lw.m.nodes[lw.origin[n]].intr["value"]):
                prov_ok = False
            if nk == "Identifier" and text != lw.m.nodes[lw.origin[n]].intr["name"]:
                prov_ok = False
    ok["provenance"] = prov_ok
    ok["symbol identity"] = sym_ok
    bl = ref_blocks(ref)
    ok["blocks"] = [(b.start, b.end) for b in prog.cfg.blocks] == bl and sorted(cfgm.find_leaders(prog.unit)) == ref_leaders(ref)
    ok["edges"] = prog.cfg.edge_set() == ref_edges(ref, bl)
    ok["reachability"] = set(prog.cfg.reachable) == ref_reachable(bl, ref_edges(ref, bl))
    ex_ref = RefInterpreter(ref).run()
    ex = prog.execution
    ok["execution"] = (ex.status == ex_ref["status"] or (ex.status == interp.ERROR and ex_ref["status"] == "ERROR")) and list(ex.output) == ex_ref["output"] \
        and dict(ex.symbols) == ex_ref["symbols"]
    ok["trace length"] = len(ex.steps) >= ex_ref["steps"] and ([s.pc for s in ex.steps[:ex_ref["steps"]]] == [pc for pc, _ in ex_ref["trace"]])
    so_ref = ref_source_eval(src)
    sp = se.evaluate_source(src)
    ok["source evaluation"] = (sp.status == so_ref["status"]) and list(sp.output) == so_ref["output"] and dict(sp.symbols) == so_ref["symbols"]
    expected_match = (so_ref["status"] == "OK" and ex_ref["status"] == "HALTED" and so_ref["output"] == ex_ref["output"] and so_ref["symbols"] == ex_ref["symbols"]) or (so_ref["status"] == "ERROR" and ex_ref["status"] == "ERROR")
    ok["preservation"] = prog.reconciliation.match == expected_match
    ok["valid"] = prog.report.valid
    for name, v in ok.items():
        c.check(f"B[{tag}]: {name} agrees with the independent reference", v)


for p in F.ALL_PROGRAMS:
    check_program(p.program_id, p.source)
check_program("capstone", F.CAPSTONE)

# invalid sources are BLOCKED, never lowered
for k, s in F.INVALID_SOURCES.items():
    r = lo.lower_source(s)
    c.check(f"B[invalid:{k}]: lowering is BLOCKED (no IR is invented) and the reference model also refuses it", r.status == lo.BLOCKED and r.unit is None and RefLowerer(s).run() == [] if k != "syntax" else r.status == lo.BLOCKED)

# abstract IR examples: blocks / edges / reachability / execution from the reference
for name in F.IR_EXAMPLES:
    lines = list(F.IR_EXAMPLES[name][1])
    a = P.analyze_unit(F.ir_example(name))
    bl = ref_blocks(lines)
    c.check(f"B[ir:{name}]: blocks, edges and reachability equal the reference", [(b.start, b.end) for b in a.cfg.blocks] == bl and a.cfg.edge_set() == ref_edges(lines, bl)
            and set(a.cfg.reachable) == ref_reachable(bl, ref_edges(lines, bl)))
    r = RefInterpreter(lines).run()
    c.check(f"B[ir:{name}]: execution equals the reference (status {r['status']}, output {r['output']})", a.execution.status == r["status"] and list(a.execution.output) == r["output"])
c.check("B[ir:cycle]: the cyclic transfer example is cut off by the step bound, never looped", P.analyze_unit(F.ir_example("cycle")).execution.status == interp.LIMIT_REACHED)
c.check("B[ir:unreachable]: the unreachable block is computed from the edges: exactly B1", P.analyze_unit(F.ir_example("unreachable")).cfg.unreachable == ("B1",))

# =========================================================================================================== C. generated corpus
rnd = random.Random(909)
NAMES = "abcde"


class Gen:
    def __init__(self):
        self.scopes = [{}]

    def vis(self):
        out = {}
        for sc in self.scopes:
            out.update(sc)
        return out

    def gint(self, d):
        r = rnd.random()
        ints = [n for n, t in self.vis().items() if t == "int"]
        if d >= 2 or r < 0.35:
            return rnd.choice([str(rnd.randint(0, 9))] * 2 + ints) if ints else str(rnd.randint(0, 9))
        op = rnd.choice("+-*/")
        right = self.gint(d + 1)
        if op == "/":
            right = "0" if rnd.random() < 0.12 else str(rnd.randint(1, 4))
        e = f"{self.gint(d + 1)} {op} {right}"
        return f"({e})" if rnd.random() < 0.4 else e

    def gbool(self, d):
        r = rnd.random()
        bools = [n for n, t in self.vis().items() if t == "bool"]
        if d >= 2 or r < 0.25:
            return rnd.choice(["true", "false"] + bools)
        if r < 0.35:
            return "!" + self.gbool(d + 1)
        if r < 0.65:
            return f"{self.gint(d + 1)} {rnd.choice(['<', '<=', '>', '>=', '==', '!='])} {self.gint(d + 1)}"
        if r < 0.75:
            return f"{self.gbool(d + 1)} {rnd.choice(['==', '!='])} {self.gbool(d + 1)}"
        e = f"{self.gbool(d + 1)} {rnd.choice(['&&', '||'])} {self.gbool(d + 1)}"
        return f"({e})" if rnd.random() < 0.4 else e

    def block(self, depth, n):
        lines = []
        for _ in range(n):
            r = rnd.random()
            vis = self.vis()
            if r < 0.35:
                free = [x for x in NAMES if x not in self.scopes[-1]]
                if not free:
                    continue
                name, t = rnd.choice(free), rnd.choice(["int", "bool"])
                init = self.gint(0) if t == "int" else self.gbool(0)
                lines.append(f"{t} {name} = {init};")
                self.scopes[-1][name] = t
            elif r < 0.5 and vis:
                name = rnd.choice(sorted(vis))
                lines.append(f"{name} = {self.gint(0) if vis[name] == 'int' else self.gbool(0)};")
            elif r < 0.7:
                lines.append(f"print({self.gint(0) if rnd.random() < 0.5 else self.gbool(0)});")
            elif r < 0.85 and depth < 2:
                cond = self.gbool(0)
                self.scopes.append({})
                th = self.block(depth + 1, rnd.randint(1, 2))
                self.scopes.pop()
                txt = f"if ({cond}) {{ " + " ".join(th) + " }"
                if rnd.random() < 0.5:
                    self.scopes.append({})
                    el = self.block(depth + 1, rnd.randint(1, 2))
                    self.scopes.pop()
                    txt += " else { " + " ".join(el) + " }"
                lines.append(txt)
            elif depth < 2:
                self.scopes.append({})
                inner = self.block(depth + 1, rnd.randint(1, 2))
                self.scopes.pop()
                lines.append("{ " + " ".join(inner) + " }")
        return lines


corpus, rejected = [], 0
for _ in range(400):
    g = Gen()
    src = NL.join(g.block(0, rnd.randint(2, 5)))
    if not src or len(src) > 1200:
        continue
    if not P.build_program(src).view.ready:
        rejected += 1
        continue
    corpus.append(src)
corpus = corpus[:260]
fails = []
n_err = n_branch = n_shadow = 0
for src in corpus:
    prog = P.build_program(src)
    lw = RefLowerer(src)
    ref = lw.run()
    bl = ref_blocks(ref)
    ex_ref = RefInterpreter(ref).run()
    so_ref = ref_source_eval(src)
    problems = []
    if list(prog.unit.texts()) != ref:
        problems.append("lowered text differs")
    if [(b.start, b.end) for b in prog.cfg.blocks] != bl or prog.cfg.edge_set() != ref_edges(ref, bl) or set(prog.cfg.reachable) != ref_reachable(bl, ref_edges(ref, bl)):
        problems.append("blocks/CFG differ")
    ex = prog.execution
    if list(ex.output) != ex_ref["output"] or dict(ex.symbols) != ex_ref["symbols"] or (ex.status == interp.ERROR) != (ex_ref["status"] == "ERROR"):
        problems.append("execution differs")
    if list(prog.source_outcome.output) != so_ref["output"] or dict(prog.source_outcome.symbols) != so_ref["symbols"]:
        problems.append("source evaluation differs")
    if not prog.report.valid:
        problems.append("canonical IR is INVALID: " + str(prog.report.codes()))
    if not prog.reconciliation.match:
        problems.append("source/IR reconciliation fails: " + prog.reconciliation.detail)
    if ex.status == interp.ERROR:
        n_err += 1
    n_branch += any(i.kind == ir.CJUMP for i in prog.unit.instructions)
    n_shadow += len({s.name for s in prog.unit.symbols}) < len(prog.unit.symbols)
    if problems:
        fails.append((src, problems))
c.check(f"C1: {len(corpus)} generated valid programs ({n_branch} with branches, {n_shadow} with shadowed names, {n_err} with run-time faults): lowering, blocks, CFG, reachability, execution, source evaluation and source/IR reconciliation all agree with the independent reference",
        len(corpus) >= 200 and not fails, f"{len(corpus)} programs; first failure: {fails[:1]}")
c.check("C2: the corpus exercises branching, shadowing and run-time faults (not only straight-line code)", n_branch >= 40 and n_shadow >= 10 and n_err >= 3, f"{n_branch}/{n_shadow}/{n_err}")

# =========================================================================================================== D. normalization
base = lo.lower_source(F.source_of("prec")).unit
renamed = ir.parse_unit(["CONST a, 2", "CONST b, 3", "CONST c, 4", "BIN d, b, *, c", "BIN e, a, +, d", "PRINT e"])
c.check("D1: renaming every temporary consistently is equivalent (cosmetic)", ir.equivalent(base, renamed))
c.check("D2: swapping the operands of BIN is NOT equivalent", not ir.equivalent(base, ir.parse_unit(["CONST t0, 2", "CONST t1, 3", "CONST t2, 4", "BIN t3, t2, *, t1", "BIN t4, t0, +, t3", "PRINT t4"])))
c.check("D3: changing an operator is NOT equivalent", not ir.equivalent(base, ir.parse_unit(["CONST t0, 2", "CONST t1, 3", "CONST t2, 4", "BIN t3, t1, +, t2", "BIN t4, t0, +, t3", "PRINT t4"])))
c.check("D4: reordering instructions is NOT treated as equivalent", not ir.equivalent(base, ir.parse_unit(["CONST t0, 3", "CONST t1, 2", "CONST t2, 4", "BIN t3, t0, *, t2", "BIN t4, t1, +, t3", "PRINT t4"])))
c.check("D5: dropping an instruction is NOT equivalent", not ir.equivalent(base, ir.parse_unit(["CONST t0, 2", "CONST t1, 3", "BIN t3, t1, *, t1", "BIN t4, t0, +, t3", "PRINT t4"])))
sh = lo.lower_source(F.source_of("shadow")).unit
swapped_sym = ir.IRUnit(tuple(ir.Instr(i.kind, i.dest, ir.Sym("S_1") if i.kind == ir.READ and i.a.sid == "S_4" else i.a, i.b, i.c, i.op) for i in sh.instructions), sh.symbols)
c.check("D6: changing a symbol identity is NOT equivalent (the spelling is the same, the identity differs)", not ir.equivalent(sh, swapped_sym))
de = lo.lower_source(F.source_of("if_else")).unit
lab_renamed = ir.IRUnit(tuple(ir.parse_line(i.text().replace("L_then0", "A").replace("L_else0", "B").replace("L_end0", "C")) if i.kind in (ir.LABEL, ir.JUMP, ir.CJUMP) else i for i in de.instructions), de.symbols)
c.check("D7: renaming labels consistently is equivalent", ir.equivalent(de, lab_renamed))
wrong_target = ir.IRUnit(tuple(ir.parse_line(i.text().replace("L_else0", "L_end0")) if i.kind == ir.JUMP or i.kind == ir.CJUMP else i for i in de.instructions), de.symbols)
c.check("D8: changing a branch target is NOT equivalent", not ir.equivalent(de, wrong_target))
c.check("D9: the literal 1 and the literal true are different literals", ir.Lit(1) != ir.Lit(True) and not ir.equivalent([ir.const("t0", 1)], [ir.const("t0", True)]))
c.check("D10: provenance never decides equivalence", ir.equivalent(base, ir.IRUnit(tuple(i.with_prov(None) for i in base.instructions))))

# =========================================================================================================== E. determinism, bounds, runtime faults
a1, a2 = prod_lines(F.CAPSTONE), prod_lines(F.CAPSTONE)
_ = prod_lines(F.source_of("nested_if"))
lo.lower_source.cache_clear()
a3 = prod_lines(F.CAPSTONE)
c.check("E1: lowering is deterministic across reruns, other lowerings in between, and a cleared cache (no shared counters)", a1 == a2 == a3)
c.check("E2: every lowering restarts at t0 (temporaries are instance-scoped, not process-global)", all(prod_lines(F.source_of(p))[0].startswith(("CONST t0", "READ t0")) for p in ("prec", "two_vars", "if_else", "capstone") if prod_lines(F.source_of(p)) and "t0" in prod_lines(F.source_of(p))[0]))
pol = lo.LoweringPolicy(temp_prefix="v", label_prefix="B_")
alt = lo.lower_source(F.source_of("if_else"), pol).unit
c.check("E3: the allocation policy is explicit data: a different prefix renames everything consistently and stays equivalent", ir.equivalent(alt, lo.lower_source(F.source_of("if_else")).unit) and alt.texts()[0].startswith("CONST v0"))
dz = P.build_program(F.source_of("divzero"))
c.check("E4: a run-time fault is an explicit ERROR with a code in BOTH models, and they agree", dz.execution.status == interp.ERROR and dz.execution.fault == "DIVISION_BY_ZERO" and dz.source_outcome.fault == "DIVISION_BY_ZERO" and dz.reconciliation.match)
c.check("E5: a cyclic IR example stops at the configured bound with an explanation", (lambda r: r.status == interp.LIMIT_REACHED and len(r.steps) == 50 and "bounded" in r.message)(interp.execute(F.ir_example("cycle"), max_steps=50)))
c.check("E6: the IR-level interpreter executes an undefined temporary as a clean ERROR, never a crash", interp.execute(ir.parse_unit(["PRINT t9"])).fault == "UNDEFINED_TEMP")
c.check("E7: reading a symbol before any value was stored is a clean ERROR", interp.execute(ir.parse_unit(["READ t0, S_1", "PRINT t0"])).fault == "UNINITIALIZED_SYMBOL")
c.check("E8: a malformed instruction (a label where a temporary belongs) is a clean ERROR, never a crash",
        (lambda r: r.status == interp.ERROR and r.fault == "BAD_OPERAND")(interp.execute(ir.IRUnit((ir.Instr(ir.PRINT, None, ir.Lab("L")),)))))
c.check("E9: unbounded-looking input is bounded: the step limit default is 1000 and is honoured", interp.DEFAULT_MAX_STEPS == 1000 and len(interp.execute(F.ir_example("cycle")).steps) == 1000)

# =========================================================================================================== F. mutation tests
SRCS = ["prec", "two_vars", "shadow", "if_else", "nested_if", "integrated", "mixed", "else_assign", "capstone"]
STRUCTURAL = {faults.UNDEFINED_TEMP, faults.DUPLICATE_LABEL, faults.MISSING_LABEL}
total = caught_v = caught_s = equiv = false_accept = 0
structural_missed = []
by_kind: dict[str, list[int]] = {}
for pid in SRCS:
    src = F.source_of(pid)
    base_prog = P.build_program(src)
    for f in faults.enumerate_faults(base_prog.unit):
        mutated = faults.inject(base_prog.unit, f)
        q = P.build_program(src, mutated)
        lines = mutated.texts()
        ref_out = RefInterpreter(list(lines)).run()
        so = ref_source_eval(src)
        behaves_same = ref_out["status"] == "HALTED" and ref_out["output"] == so["output"] and ref_out["symbols"] == so["symbols"] if so["status"] == "OK" else ref_out["status"] == "ERROR"
        total += 1
        slot = by_kind.setdefault(f.kind, [0, 0, 0, 0])
        slot[0] += 1
        if not q.report.valid:
            caught_v += 1
            slot[1] += 1
        elif not q.reconciliation.match:
            caught_s += 1
            slot[2] += 1
        else:
            equiv += 1
            slot[3] += 1
            if not behaves_same:
                false_accept += 1
        if f.kind in STRUCTURAL and q.report.valid:
            structural_missed.append((pid, f.describe()))
c.check(f"F1: {total} seeded faults over {len(SRCS)} programs: the validator flags {caught_v}, the source/IR reconciliation flags {caught_s} more, and {equiv} are equivalent mutants that do not change behaviour on these programs", total >= 500 and caught_v >= 300, f"{total}/{caught_v}/{caught_s}/{equiv}")
c.check("F2: NO behaviour-changing fault is ever accepted (validator valid AND reconciliation matching) - checked against the independent interpreter and source evaluator", false_accept == 0, str(false_accept))
c.check("F3: every structural fault (undefined temporary, duplicate label, missing label) is flagged by the validator - 100%", not structural_missed, str(structural_missed[:3]))
c.check("F4: each fault kind is detected by the validator or the reconciliation at least once (no vacuous mutation)", all(v[1] + v[2] > 0 for v in by_kind.values()), str({k: v for k, v in by_kind.items() if v[1] + v[2] == 0}))
cap = P.build_program(F.CAPSTONE)
cf = cfgm.edges_from_terminators(cap.unit)
bad_edge_sets = faults.cfg_fault_fake_edge(cf, [b.id for b in cap.cfg.blocks]) + faults.cfg_fault_missing_edge(cf)
none_accepted = all(cfgm.check_cfg(cfgm.CFG(cap.cfg.blocks, tuple(cfgm.Edge(*e) for e in sorted(es)), cap.cfg.entry, cap.cfg.block_of, cap.cfg.reachable, ()), cap.unit) for es in bad_edge_sets)
c.check(f"F5: all {len(bad_edge_sets)} fake-edge and missing-edge variants of the capstone CFG violate an invariant; the true edge set violates none",
        none_accepted and not cfgm.check_cfg(cap.cfg, cap.unit))
c.finish()
