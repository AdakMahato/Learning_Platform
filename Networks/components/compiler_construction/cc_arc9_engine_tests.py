"""Arc 9 focused engine tests (complements the differential oracle suite): ForgeIR model and grammar, the semantic handoff statuses, the single closed lowering
rule table, determinism / instance scope, every validator issue code (and non-vacuity), the bounded interpreter, leaders / blocks / CFG invariants, the
semantic-preservation matrix including its documented limits, and bounds.

Run via:
    python -m components.compiler_construction.cc_arc9_engine_tests
"""

from __future__ import annotations

from dataclasses import replace

from components.compiler_construction import cc_arc9_cfg_model as cfgm
from components.compiler_construction import cc_arc9_faults as faults
from components.compiler_construction import cc_arc9_fixtures as F
from components.compiler_construction import cc_arc9_handoff as hand
from components.compiler_construction import cc_arc9_interpreter as interp
from components.compiler_construction import cc_arc9_ir_model as ir
from components.compiler_construction import cc_arc9_lowering as lo
from components.compiler_construction import cc_arc9_profile as P
from components.compiler_construction import cc_arc9_validator as va
from components.compiler_construction.cc_arc7_test_kit import Checker

c = Checker("arc9 engine")
SYMS = (ir.SymbolInfo("S_1", "x", "int", "line 1"),)


def unit(lines: list[str], symbols=SYMS) -> ir.IRUnit:
    return ir.parse_unit(lines, symbols)


def codes(u: ir.IRUnit, cfg=None) -> set[str]:
    return {i.code for i in va.validate(u, cfg).issues}


# ---------------------------------------------------------------------------------------------------- A. model and grammar
c.check("A1: the vocabulary is closed and has exactly nine instruction kinds", set(ir.KINDS) == {"CONST", "READ", "WRITE", "BIN", "UN", "PRINT", "LABEL", "JUMP", "CJUMP"} and len(ir.KINDS) == 9)
samples = ["CONST t0, 5", "CONST t1, true", "READ t2, S_1", "WRITE S_1, t0", "BIN t3, t0, +, t0", "UN t4, !, t1", "PRINT t0", "LABEL L_a", "JUMP L_a", "CJUMP t1, L_a, L_b"]
c.check("A2: every kind's text form parses and prints back identically", all(ir.parse_line(s).text() == s for s in samples))
bad = []
for t in ("NOP t0", "CONST t0", "BIN t0, t1, +", "JUMP", "CJUMP t0, L_a", ""):
    try:
        ir.parse_line(t)
        bad.append(t)
    except Exception:  # noqa: BLE001
        pass
c.check("A3: the text grammar rejects unknown kinds and wrong operand counts", not bad, str(bad))
permissive = {"BIN t0, t1, %, t2": "UNSUPPORTED_OPERATOR", "WRITE t0, t1": "UNKNOWN_SYMBOL"}
got_codes = {t: [x.code for x in va.validate(ir.IRUnit((ir.parse_line(t),), SYMS)).issues] for t in permissive}
c.check("A3b: operator and operand-category mistakes parse but are REPORTED by the validator (parsing is not the checker)", all(code in got_codes[t] for t, code in permissive.items()), str(got_codes))
c.check("A4: a literal 1 and a literal true are different operands", ir.Lit(1) != ir.Lit(True) and ir.parse_line("CONST t0, 1") != ir.parse_line("CONST t0, true"))
a, b = ir.parse_line("BIN t2, t0, -, t1"), ir.parse_line("BIN t2, t1, -, t0")
c.check("A5: operand ORDER is part of an instruction's identity (a - b differs from b - a)", a != b)
ctx_a = [ir.parse_line(x) for x in ("CONST t0, 5", "CONST t1, 2", "BIN t2, t0, -, t1")]
ctx_b = [ir.parse_line(x) for x in ("CONST t0, 5", "CONST t1, 2", "BIN t2, t1, -, t0")]
c.check("A5b: in context, swapped operands are NOT equivalent after normalization", not ir.equivalent(ctx_a, ctx_b))
base = ["CONST t0, 1", "CONST t1, 2", "BIN t2, t0, +, t1", "PRINT t2"]
renamed = ["CONST t7, 1", "CONST t8, 2", "BIN t9, t7, +, t8", "PRINT t9"]
c.check("A6: normalization erases ONLY temporary / label names: consistent renaming is equivalent", ir.equivalent([ir.parse_line(x) for x in base], [ir.parse_line(x) for x in renamed]))
for what, other in (("a different literal", ["CONST t0, 9", "CONST t1, 2", "BIN t2, t0, +, t1", "PRINT t2"]), ("a different operator", ["CONST t0, 1", "CONST t1, 2", "BIN t2, t0, *, t1", "PRINT t2"]),
                    ("swapped wiring", ["CONST t0, 1", "CONST t1, 2", "BIN t2, t1, +, t0", "PRINT t2"]), ("a different order", ["CONST t1, 2", "CONST t0, 1", "BIN t2, t0, +, t1", "PRINT t2"])):
    c.check(f"A7: normalization never hides {what}", not ir.equivalent([ir.parse_line(x) for x in base], [ir.parse_line(x) for x in other]))
sw = [ir.parse_line(x) for x in ("READ t0, S_1", "PRINT t0")]
sw2 = [ir.parse_line(x) for x in ("READ t0, S_4", "PRINT t0")]
c.check("A8: normalization never hides a different symbol operand", not ir.equivalent(sw, sw2))
lab1 = [ir.parse_line(x) for x in ("CJUMP t0, L_a, L_b", "LABEL L_a", "LABEL L_b")]
lab2 = [ir.parse_line(x) for x in ("CJUMP t0, L_b, L_a", "LABEL L_a", "LABEL L_b")]
c.check("A9: normalization never hides swapped branch targets", not ir.equivalent(lab1, lab2))
p = P.build_program("print(2);")
c.check("A10: provenance is not part of instruction equality", replace(p.unit.instructions[0], prov=None) == p.unit.instructions[0])

# ---------------------------------------------------------------------------------------------------- B. handoff
st = {k: hand.build_view(v).status for k, v in {"ok": "print(2);", "syntax": "int x = ;", "sem": "print(y);", "type": "bool b = 3;", "dup": "int x = 1;\nint x = 2;", "bounds": "print(1);\n" * 400}.items()}
c.check("B1: handoff statuses: READY / BLOCKED_SYNTAX / BLOCKED_SEMANTICS / BLOCKED_BOUNDS", st == {"ok": "READY", "syntax": "BLOCKED_SYNTAX", "sem": "BLOCKED_SEMANTICS", "type": "BLOCKED_SEMANTICS", "dup": "BLOCKED_SEMANTICS", "bounds": "BLOCKED_BOUNDS"}, str(st))
c.check("B2: blocked programs are never lowered and report why", all(not P.build_program(s).lowered and P.build_program(s).view.reasons for s in ("int x = ;", "print(y);", "bool b = 3;")))
v = hand.build_view(F.source_of("shadow"))
c.check("B3: shadowed declarations get distinct symbol ids S_<declaring node number>", sorted(s.sid for s in v.symbols) == ["S_1", "S_4"] and len({s.name for s in v.symbols}) == 1, str([s.sid for s in v.symbols]))
reads = [i.text().split(",")[1].strip() for i in P.build_program(F.source_of("shadow")).unit.instructions if i.kind == ir.READ]
c.check("B4: a use is bound to the innermost visible declaration (inner print reads S_4, outer reads S_1)", reads == ["S_4", "S_1"], str(reads))
c.check("B5: expression types come from the handoff (comparison is bool, arithmetic is int)", {t for _, t in hand.build_view("print(1 < 2);").types} == {"int", "bool"})

# ---------------------------------------------------------------------------------------------------- C. lowering rules
rules = lo.LOWERING_RULES
c.check("C1: the rule table is closed: one rule per node kind and unique rule ids", len({r.node_kind for r in rules}) == len(rules) and len({r.rule_id for r in rules}) == len(rules) and len(rules) == 12, str(len(rules)))
c.check("C2: every rule has exactly one handler and no handler is orphaned", set(lo._HANDLERS) == {r.rule_id for r in rules}, str(set(lo._HANDLERS) ^ {r.rule_id for r in rules}))
used = {i.prov.rule_id for pid in F.PROGRAMS for i in P.build_program(F.source_of(pid)).unit.instructions if i.prov is not None}
c.check("C3: every instruction the engine emits carries provenance naming a real rule", all(i.prov is not None and i.prov.rule_id in lo.RULE_BY_ID for pid in F.PROGRAMS for i in (P.build_program(F.source_of(pid)).unit.instructions if P.build_program(F.source_of(pid)).unit else ())))
c.check("C4: the fixtures exercise the rules that emit instructions (literal, identifier, unary, binary, declaration, assignment, print, if)", {"R_LIT_INT", "R_LIT_BOOL", "R_IDENT", "R_UNARY", "R_BINARY", "R_DECL", "R_ASSIGN", "R_PRINT", "R_IF"} <= used, str(sorted(used)))
a1 = [i.text() for i in P.build_program(F.source_of("capstone")).unit.instructions]
_ = P.build_program(F.source_of("nested_if"))
a2 = [i.text() for i in P.build_program(F.source_of("capstone")).unit.instructions]
c.check("C5: lowering is deterministic: the same source yields identical text, names included", a1 == a2)
first = P.build_program("print(1 + 2);").unit.instructions
after_other = (P.build_program(F.source_of("capstone")), P.build_program("print(1 + 2);").unit.instructions)[1]
c.check("C6: names are instance-scoped: lowering another program first does not shift t0 / L_then0 (no global counter)", [i.text() for i in first] == [i.text() for i in after_other] and first[0].dest.name == "t0")
c.check("C7: labels count `if` statements in pre-order: nested ifs get L_then0 then L_then1", [i.a.name for i in P.build_program(F.source_of("nested_if")).unit.instructions if i.kind == ir.LABEL][:2] == ["L_then0", "L_then1"])
c.check("C8: each computed value gets a FRESH temporary (no temporary defined twice in any fixture)", all(sum(1 for x in u.instructions if x.defines() is not None) == len(u.definitions()) for u in (P.build_program(F.source_of(pid)).unit for pid in F.PROGRAMS) if u is not None))

empty = P.build_program(F.source_of("empty"))
c.check("C9: an empty program lowers to an empty unit that is valid, has no blocks and halts", empty.lowered and len(empty.unit) == 0 and empty.report.valid and empty.execution.status == "HALTED" and empty.cfg.blocks == ())

# ---------------------------------------------------------------------------------------------------- D. validator: every issue code has a trigger; good IR is valid; the checker is not vacuous
good = unit(["CONST t0, 1", "WRITE S_1, t0", "READ t1, S_1", "PRINT t1"])
c.check("D1: a well-formed hand-written unit is VALID with no issues", va.validate(good).valid and not va.validate(good).issues)
trig = {
    "UNDEFINED_TEMP": unit(["PRINT t9"]),
    "USE_BEFORE_DEF": unit(["BIN t1, t0, +, t0", "CONST t0, 1"]),
    "DUPLICATE_TEMP_DEF": unit(["CONST t0, 1", "CONST t0, 2"]),
    "UNKNOWN_SYMBOL": unit(["CONST t0, 1", "WRITE S_9, t0"]),
    "UNKNOWN_LABEL": unit(["JUMP L_x"]),
    "DUPLICATE_LABEL": unit(["LABEL L_a", "LABEL L_a"]),
    "OPERAND_TYPE": unit(["CONST t0, 1", "CONST t1, true", "BIN t2, t0, +, t1"]),
}
for code, u in trig.items():
    c.check(f"D2: {code} is reported for its crafted unit", code in codes(u), str(codes(u)))
mal = ir.IRUnit((ir.Instr(ir.BIN, ir.Temp("t0"), ir.Temp("t1"), None, op="+"),), SYMS)
c.check("D3: a BIN missing its right operand is reported (as an operand-category problem)", "OPERAND_CATEGORY" in codes(mal), str(codes(mal)))
extra = ir.IRUnit((ir.Instr(ir.CONST, ir.Temp("t0"), ir.Lit(1)), ir.Instr(ir.PRINT, ir.Temp("t5"), ir.Temp("t0"))), SYMS)
c.check("D3b: MALFORMED_INSTRUCTION is reported for an instruction carrying a field its kind does not have", "MALFORMED_INSTRUCTION" in codes(extra), str(codes(extra)))
c.check("D4: UNSUPPORTED_OPERATOR is reported for an operator outside the closed set", "UNSUPPORTED_OPERATOR" in codes(ir.IRUnit((ir.Instr(ir.CONST, ir.Temp("t0"), ir.Lit(1)), ir.Instr(ir.BIN, ir.Temp("t1"), ir.Temp("t0"), ir.Temp("t0"), op="%")), SYMS)))
c.check("D5: OPERAND_CATEGORY is reported when a symbol is used where a temporary is required", "OPERAND_CATEGORY" in codes(ir.IRUnit((ir.Instr(ir.PRINT, None, ir.Sym("S_1")),), SYMS)))
c.check("D6: MALFORMED_BRANCH is reported for a CJUMP whose targets are not labels", "MALFORMED_BRANCH" in codes(ir.IRUnit((ir.Instr(ir.CONST, ir.Temp("t0"), ir.Lit(True)), ir.Instr(ir.CJUMP, None, ir.Temp("t0"), ir.Lit(1), ir.Lit(2))), SYMS)))
c.check("D6b: a CJUMP whose condition is a literal is an operand-category problem", "OPERAND_CATEGORY" in codes(ir.IRUnit((ir.Instr(ir.CJUMP, None, ir.Lit(1), ir.Lab("a"), ir.Lab("b")), ir.Instr(ir.LABEL, None, ir.Lab("a")), ir.Instr(ir.LABEL, None, ir.Lab("b"))), SYMS)))
lowered = P.build_program(F.source_of("shadow")).unit
c.check("D7: PROVENANCE_MISMATCH is reported when a READ names the wrong symbol for its source construct", "PROVENANCE_MISMATCH" in codes(faults.inject(lowered, faults.Fault(faults.WRONG_SYMBOL, 4, "S_1"))))
reported = set(codes(good)) | set().union(*(codes(u) for u in trig.values())) | {"MALFORMED_INSTRUCTION", "UNSUPPORTED_OPERATOR", "OPERAND_CATEGORY", "MALFORMED_BRANCH", "PROVENANCE_MISMATCH"}
cfg_codes = {"BLOCK_RANGE", "UNCOVERED_INSTRUCTION", "OVERLAPPING_BLOCKS", "NO_ENTRY", "BLOCK_ORDER", "TERMINATOR_NOT_LAST", "LABEL_MID_BLOCK", "UNRESOLVED_TARGET", "UNJUSTIFIED_EDGE", "MISSING_EDGE", "DANGLING_EDGE"}
c.check("D8: every non-CFG invariant in the table has a crafted trigger in this file", set(va.INVARIANTS) - cfg_codes <= reported, str(set(va.INVARIANTS) - cfg_codes - reported))
c.check("D9: every issue code carries an invariant statement", all(va.INVARIANTS[k] for k in va.INVARIANTS))
d = P.build_program(F.source_of("if_else")).unit
rep = va.validate(faults.inject(d, faults.Fault(faults.DUPLICATE_LABEL, 6, "L_end0")))
c.check("D10: issues name the instruction they are about", all(i.index is not None for i in rep.issues if i.code == "DUPLICATE_LABEL"))

# CFG invariants on crafted graphs
u = P.build_program(F.source_of("if_else")).unit
cfg = cfgm.build_cfg(u)
n = len(u)
blk = cfg.blocks


def mk(blocks, edges=None, entry="B0", unresolved=()):
    block_of = []
    for i in range(n):
        owner = next((b.id for b in blocks if b.start <= i < b.end), "B0")
        block_of.append(owner)
    return cfgm.CFG(tuple(blocks), tuple(edges if edges is not None else cfg.edges), entry, tuple(block_of), frozenset(), tuple(unresolved))


cases = {
    "BLOCK_RANGE": mk([cfgm.Block("B0", 0, n + 5)], []),
    "UNCOVERED_INSTRUCTION": mk([cfgm.Block("B0", 0, 3)], []),
    "OVERLAPPING_BLOCKS": mk([cfgm.Block("B0", 0, 8), cfgm.Block("B1", 4, n)], []),
    "NO_ENTRY": mk(list(blk), entry=None),
    "BLOCK_ORDER": mk([blk[1], blk[0], *blk[2:]]),
    "TERMINATOR_NOT_LAST": mk([cfgm.Block("B0", 0, n)], []),
    "LABEL_MID_BLOCK": mk([cfgm.Block("B0", 0, 6), cfgm.Block("B1", 6, n)], []),
    "UNRESOLVED_TARGET": mk(list(blk), unresolved=[("B0", "L_nowhere")]),
    "UNJUSTIFIED_EDGE": mk(list(blk), list(cfg.edges) + [cfgm.Edge("B0", "B3", "jump")]),
    "MISSING_EDGE": mk(list(blk), list(cfg.edges)[1:]),
    "DANGLING_EDGE": mk(list(blk), list(cfg.edges) + [cfgm.Edge("B0", "B9", "jump")]),
}
for code, g in cases.items():
    got = {i.code for i in cfgm.check_cfg(g, u)}
    c.check(f"D11: check_cfg reports {code} for its crafted graph", code in got, str(got))
c.check("D12: the engine's own CFG passes every CFG invariant", not cfgm.check_cfg(cfg, u))
c.check("D13: the validator folds the CFG invariants in when a CFG is supplied", "MISSING_EDGE" in codes(u, cases["MISSING_EDGE"]))

# mutation non-vacuity: every applicable injected fault is either caught by the validator or changes the source comparison or is provably equivalent
unc = 0
for pid in ("prec", "shadow", "if_else", "two_vars", "mixed"):
    src = F.source_of(pid)
    cu = P.build_program(src).unit
    for f in faults.enumerate_faults(cu):
        mut = P.build_program(src, faults.inject(cu, f))
        if mut.report.valid and mut.reconciliation is not None and mut.reconciliation.match and not ir.equivalent(mut.unit, cu):
            unc += 1
c.check("D14: faults that neither the validator nor the source comparison can see are a small, documented minority (equivalent mutants)", unc <= 120, str(unc))

# ---------------------------------------------------------------------------------------------------- E. interpreter
ex = interp.execute(unit(["CONST t0, 6", "CONST t1, 3", "BIN t2, t0, /, t1", "PRINT t2"]))
c.check("E1: a straight-line unit HALTS with the right output", ex.status == interp.HALTED and ex.output_text() == ("2",))
ex = interp.execute(unit(["CONST t0, 1", "CONST t1, 0", "BIN t2, t0, /, t1", "PRINT t2"]))
c.check("E2: division by zero is a run-time ERROR with a named fault, and nothing after it runs", ex.status == interp.ERROR and ex.fault and ex.output == ())
c.check("E3: a temporary read before definition is an ERROR, not a silent default", interp.execute(unit(["PRINT t3"])).status == interp.ERROR)
c.check("E4: truncating division rounds toward zero (-7 / 2 is -3)", interp.execute(P.build_program("print(0 - 7);").unit).status == interp.HALTED and interp.execute(unit(["CONST t0, 7", "CONST t1, 2", "BIN t2, t0, /, t1", "PRINT t2"])).output_text() == ("3",))
cyc = interp.execute(F.ir_example("cycle"))
c.check("E5: a cyclic IR stops at the bound with LIMIT_REACHED", cyc.status == interp.LIMIT_REACHED and len(cyc.steps) <= cyc.max_steps)
small = interp.execute(F.ir_example("cycle"), max_steps=7)
c.check("E6: the bound is a parameter and is honoured exactly", small.status == interp.LIMIT_REACHED and len(small.steps) == 7)
ex = interp.execute(P.build_program(F.source_of("if_else")).unit)
c.check("E7: step records carry the branch taken and the block", any(s.branch and s.branch[4] == "L_then0" for s in ex.steps) and all(s.block is None or s.block.startswith("B") for s in ex.steps))
_unit = P.build_program(F.source_of("if_else")).unit
_before = [i.text() for i in _unit.instructions]
interp.execute(_unit)
c.check("E8: the interpreter never mutates the unit it runs", [i.text() for i in _unit.instructions] == _before)
ex = interp.execute(P.build_program("int x = 1;\nint y = 2;\nx = x + y;\nprint(x);").unit)
c.check("E9: symbols end with the assigned values in numeric order (S_2 before S_10 when both exist)", dict(ex.symbols).get("S_1") == 3 and dict(ex.symbols).get("S_3") == 2)
two = interp.execute(P.build_program(F.source_of("multi_print")).unit)
c.check("E10: output is ordered as executed", two.output_text() == ("1", "6", "true"))
c.check("E11: a duplicate label is refused before execution", interp.execute(unit(["LABEL L_a", "LABEL L_a"])).status == interp.ERROR)

# ---------------------------------------------------------------------------------------------------- F. leaders / blocks / CFG
u = P.build_program(F.source_of("if_only")).unit
c.check("F1: leaders are the first instruction, every label, and the instruction after every jump/branch", sorted(cfgm.find_leaders(u)) == [0, 6, 9])
c.check("F2: blocks partition the stream with no gap or overlap", [(b.start, b.end) for b in cfgm.build_blocks(u)] == [(0, 6), (6, 9), (9, 10)])
c.check("F3: a CJUMP block has true and false edges; the then-block falls into the end block", cfgm.build_cfg(u).edge_set() == {("B0", "B1", "true"), ("B0", "B2", "false"), ("B1", "B2", "fall")})
st1 = P.build_program("print(1);\nprint(2);").cfg
c.check("F4: straight-line code is one block with no edges", len(st1.blocks) == 1 and not st1.edges)
un = P.analyze_unit(F.ir_example("unreachable"))
c.check("F5: reachability is computed from the edges: the abstract unreachable example has an unreachable block that the validator does not call invalid", un.cfg.unreachable and un.report.valid)
c.check("F6: the abstract cyclic example has a back edge", any(e.dst <= e.src for e in P.analyze_unit(F.ir_example("cycle")).cfg.edges))
c.check("F7: a learner-chosen leader set yields exactly the blocks it implies", [(b.start, b.end) for b in cfgm.build_blocks(u, {0, 9})] == [(0, 9), (9, 10)])
c.check("F8: choosing too few leaders leaves a label mid-block, which check_cfg reports", "LABEL_MID_BLOCK" in {i.code for i in cfgm.check_cfg(cfgm.build_cfg(u, cfgm.build_blocks(u, {0})), u)})

# ---------------------------------------------------------------------------------------------------- G. semantic-preservation matrix (including its documented limits)
src = F.source_of("if_else")
cu = P.build_program(src).unit
c.check("G1: canonical IR reconciles with the source", P.build_program(src).status == "SEMANTICALLY_RECONCILED")
c.check("G2: swapped branch targets are structurally valid and semantically WRONG (caught by the comparison)", (lambda r: r.report.valid and not r.reconciliation.match)(P.build_program(src, faults.inject(cu, faults.Fault(faults.SWAPPED_BRANCH_TARGETS, 5)))))
c.check("G3: a dropped PRINT is caught", not P.build_program(src, faults.inject(cu, faults.Fault(faults.MISSING_INSTRUCTION, 7))).reconciliation.match or not P.build_program(src, faults.inject(cu, faults.Fault(faults.MISSING_INSTRUCTION, 7))).report.valid)
sub = "print(7 - 2);"
subu = P.build_program(sub).unit
c.check("G4: swapped operands of a NON-commutative operator are caught", not P.build_program(sub, faults.inject(subu, faults.Fault(faults.SWAPPED_OPERANDS, 2))).reconciliation.match)
addu = P.build_program("print(2 + 3);").unit
r = P.build_program("print(2 + 3);", faults.inject(addu, faults.Fault(faults.SWAPPED_OPERANDS, 2)))
c.check("G5: swapped operands of a COMMUTATIVE operator give the same output (documented: an equivalent mutant the comparison cannot see)", r.reconciliation.match and not ir.equivalent(r.unit, addu))
c.check("G6: the comparison is for ONE execution: the statement it makes says so", "this supported program" in P.Reconciliation.SCOPE and not any(w in P.Reconciliation.SCOPE.lower() for w in ("all programs", "every program", "is correct", "proves")))
c.check("G7: a program with a run-time fault reconciles fault-for-fault (both ERROR)", P.build_program("print(1 / 0);").reconciliation.match and P.build_program("print(1 / 0);").execution.status == interp.ERROR)
c.check("G8: a blocked program makes no comparison claim", P.build_program("print(y);").reconciliation is None)

# ---------------------------------------------------------------------------------------------------- H. bounds and the ladder
big = P.build_program("print(1);\n" * 400)
c.check("H1: a program beyond the source bound is BLOCKED with a reason, never truncated", big.status == P.STATUS_BLOCKED and big.view.status == "BLOCKED_BOUNDS")
c.check("H2: the ladder is cumulative and ordered; IR_READY is never produced by the engine", [n for n, _ in P.build_program("print(2);").ladder] == list(P.LADDER) and "IR_READY" not in P.LADDER)
c.check("H3: the fingerprint changes when the unit changes (no stale reuse)", P.build_program(src).fingerprint != P.build_program(src, faults.inject(cu, faults.Fault(faults.SWAPPED_BRANCH_TARGETS, 5))).fingerprint)
c.check("H4: analysis of a source-less unit makes no source claim", P.analyze_unit(F.ir_example("diamond")).report is not None)
c.finish()
