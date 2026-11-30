"""Arc 14 MUTATION battery: 22 families of plausible backend mistakes, each INJECTED and each KILLED by its own dedicated assertion.

A mutant is a private copy of one production module with one line changed (compiled under a private name, never installed over the real module), or one of the production generator's deliberate defect flags. Each family
has a hand-chosen program and an expected result written from the contract / the independent reference; the mutant must give a different one (or fail loudly). A family that survives is a hole in the test suite.

  MACHINE (8)        1 SUB reads its operands in the wrong order      2 DIV floors instead of truncating toward zero   3 DIV by zero is not checked      4 BRZ branches on nonzero
                     5 CMPLE behaves as CMPLT                         6 AND behaves as OR                              7 an unwritten location reads as 0   8 the DIV-by-zero fault is reported under another category
  LOWERING (11)      9 non-commutative operands swapped      10 branch sense inverted      11 a branch goes to the wrong label      12 variables looked up by spelling      13 a spilled value is not reloaded
                     14 a spill is not stored      15 the spill victim is the NEAREST next use      16 a live-out value is not materialized      17 CMPLT lowered as CMPLE      18 storage slot off by one      19 && lowered as OR
  EQUIVALENCE (2)    20 only the output is compared      21 final status and fault are ignored
  STALENESS (1)      22 the allocator accepts an analysis computed for a different IR

Run via:
    python -m components.compiler_construction.cc_arc14_mutation_tests
"""

from __future__ import annotations

import os
import sys
import types
from dataclasses import replace

from components.compiler_construction import cc_arc11_program as PR
from components.compiler_construction import cc_arc13_decisions as D13
from components.compiler_construction import cc_arc14_codegen as CG
from components.compiler_construction import cc_arc14_equivalence as EQ
from components.compiler_construction import cc_arc14_fixtures as FX
from components.compiler_construction import cc_arc14_isa as ISA
from components.compiler_construction import cc_arc14_machine as MC
from components.compiler_construction import cc_arc14_reference as R
from components.compiler_construction import cc_arc14_regalloc as RA
from components.compiler_construction.cc_arc7_test_kit import Checker

c = Checker("arc14 mutation")
HERE = os.path.dirname(os.path.abspath(__file__))
_n = 0


def mutant(module: str, old: str, new: str) -> types.ModuleType:
    """A private copy of `module` with exactly one occurrence of `old` replaced by `new`. The real module is untouched."""
    global _n
    path = os.path.join(HERE, module + ".py")
    with open(path, encoding="utf-8", newline=None) as f:
        src = f.read()
    assert src.count(old) == 1, f"mutation anchor must occur exactly once in {module}: {old[:60]!r} occurs {src.count(old)} times"
    _n += 1
    mod = types.ModuleType(f"{module}__mutant{_n}")
    mod.__file__ = path
    sys.modules[mod.__name__] = mod
    exec(compile(src.replace(old, new), path, "exec"), mod.__dict__)               # noqa: S102 - test-only: a private mutant copy of one module
    return mod


def killed(fn) -> bool:
    """True if the dedicated assertion `fn()` is violated by the mutant (returns False) or the mutant fails loudly (raises)."""
    try:
        return not fn()
    except Exception:                                             # noqa: BLE001 - a loud failure is a kill
        return True


def prints(mod, *lines, **kw):
    r = mod.execute([ISA.parse_line(x) for x in lines], **kw)
    return [str(o) for o in r.output], r


# the real machine passes every dedicated assertion (so a kill really is caused by the mutation)
def a1(m): return prints(m, "LI R0, 7", "LI R1, 2", "SUB R2, R0, R1", "PRINT R2 ;int", "HALT")[0] == ["5"]
def a2(m): return prints(m, "LI R0, -7", "LI R1, 2", "DIV R2, R0, R1", "PRINT R2 ;int", "HALT")[0] == ["-3"]
def a3(m): return (lambda r: r.final.fault is not None and r.final.fault.code == "DIVIDE_BY_ZERO" and not r.output)(prints(m, "LI R0, 5", "LI R1, 0", "DIV R2, R0, R1", "PRINT R2 ;int", "HALT")[1])
def a4(m): return prints(m, "LI R0, 0", "BRZ R0, L", "LI R1, 1", "PRINT R1 ;int", "L:", "LI R1, 2", "PRINT R1 ;int", "HALT")[0] == ["2"] and prints(m, "LI R0, 1", "BRZ R0, L", "LI R1, 1", "PRINT R1 ;int", "L:", "LI R1, 2", "PRINT R1 ;int", "HALT")[0] == ["1", "2"]
def a5(m): return prints(m, "LI R0, 3", "LI R1, 3", "CMPLE R2, R0, R1", "PRINT R2 ;int", "HALT")[0] == ["1"]
def a6(m): return prints(m, "LI R0, 1", "LI R1, 0", "AND R2, R0, R1", "PRINT R2 ;bool", "HALT")[0] == ["false"]
def a7(m): return prints(m, "LOAD R0, F0.slot0", "PRINT R0 ;int", "HALT")[1].final.fault.code == "UNINITIALIZED_STORAGE"
def a8(m): return m.SHARED_FAULTS[m.DIVIDE_BY_ZERO] == R.run_ir(["CONST t0, 1", "CONST t1, 0", "BIN t2, t0, /, t1"], [])[3]


ASSERTS = {1: a1, 2: a2, 3: a3, 4: a4, 5: a5, 6: a6, 7: a7, 8: a8}
c.check("pre: the REAL machine satisfies all eight dedicated machine assertions (a kill below is caused by the mutation, not by a bad assertion)", all(f(MC) for f in ASSERTS.values()), str({k: f(MC) for k, f in ASSERTS.items()}))

MACH = "cc_arc14_machine"
MUT = {
    1: ('a + b if o == "ADD" else a - b if o == "SUB"', 'a + b if o == "ADD" else b - a if o == "SUB"'),
    2: ("    q = abs(a) // abs(b)\n    return q if (a >= 0) == (b >= 0) else -q", "    return a // b"),
    3: ('if o == "DIV" and b == 0:', "if False:"),
    4: ("        if vals[ins.ra] == 0:\n            nxt, branch = labels[ins.label], \"taken\"", "        if vals[ins.ra] != 0:\n            nxt, branch = labels[ins.label], \"taken\""),
    5: ('"CMPLE": a <= b', '"CMPLE": a < b'),
    6: ('(a != 0 and b != 0) if o == "AND"', '(a != 0 or b != 0) if o == "AND"'),
    7: ("        if ins.loc not in m:\n            return fault(UNINITIALIZED_STORAGE, f\"{ins.loc} was read before anything wrote it\", reads)", "        m.setdefault(ins.loc, 0)"),
    8: ('SHARED_FAULTS = {DIVIDE_BY_ZERO: "DIVIDE_BY_ZERO"', 'SHARED_FAULTS = {DIVIDE_BY_ZERO: "ARITHMETIC_FAULT"'),
}
NAMES = {1: "SUB reads its operands in the wrong order", 2: "DIV floors instead of truncating toward zero", 3: "DIV by zero is not checked", 4: "BRZ branches on nonzero", 5: "CMPLE behaves as CMPLT", 6: "AND behaves as OR",
         7: "an unwritten location reads as 0", 8: "the DIV-by-zero fault is reported under another category"}
for k in range(1, 9):
    m = mutant(MACH, *MUT[k])
    c.check(f"M{k}: mutant {k} ({NAMES[k]}) is KILLED by its dedicated assertion", killed(lambda m=m, k=k: ASSERTS[k](m)), "")

# ---------------------------------------------------------------------------------------------------- LOWERING: the production generator's deliberate defects, each judged by the REFERENCE
def ref_ok(p, pol) -> bool:
    lines, syms = [x.text() for x in p.instructions], [s for s, _ in p.symbol_cells]
    st, out, sy, f = R.run_ir(lines, syms)
    g = CG.generate(p, pol)
    st2, out2, mem, f2 = R.run_asm([it.text() for it in g.items])
    ty = R.static_types(lines, syms)
    sy2 = {s: (None if cell not in mem else R.show(mem[cell], ty.get(s, "int"))) for s, cell in p.symbol_cells}
    return (st, out, sy, f) == (st2, out2, sy2, f2)


def P(pid):
    return FX.program_of(pid)


LOWER = (
    (9, CG.D_SWAP_NONCOMMUTATIVE, "a14_order", "non-commutative operands are swapped"),
    (10, CG.D_INVERT_BRANCH, "a14_two_paths", "the branch sense is inverted"),
    (11, CG.D_WRONG_LABEL, "a14_two_paths_low", "a branch goes to the wrong label"),
    (12, CG.D_NAME_COLLAPSE, "a14_shadow", "variables are looked up by spelling"),
    (13, CG.D_MISSING_RELOAD, "a14_pressure7", "a spilled value is not reloaded"),
    (14, CG.D_MISSING_SPILL, "a14_pressure8", "a spill is not stored"),
    (17, CG.D_WRONG_COMPARE, "a14_equal_compare", "CMPLT is lowered as CMPLE"),
    (18, CG.D_WRONG_SLOT, "a14_sum", "the storage slot is off by one"),
    (19, CG.D_WRONG_BOOL, "a14_bool", "&& is lowered as OR"),
)
c.check("pre2: with NO defect the generator agrees with the reference on every program used below (so a kill is caused by the defect)", all(ref_ok(P(pid), CG.DEFAULT_POLICY) and ref_ok(P(pid), CG.MEMORY_POLICY) for _, _, pid, _ in LOWER), "")
for k, defect, pid, name in LOWER:
    pols = (CG.BackendPolicy(defects=(defect,)), CG.BackendPolicy(allocation=CG.MEMORY, defects=(defect,)), CG.BackendPolicy(defects=(defect,), branch_shape=CG.BRANCH_TRUE))
    c.check(f"M{k}: mutant {k} ({name}; flag {defect}) is KILLED on {pid}: the reference says the generated code is wrong under at least one backend", any(not ref_ok(P(pid), pol) for pol in pols), "")
# 15: the wrong spill victim keeps the behavior but costs more: it spills a value that is needed sooner
good15 = CG.generate(P("a14_pressure8"), CG.DEFAULT_POLICY)
bad15 = CG.generate(P("a14_pressure8"), CG.BackendPolicy(defects=(CG.D_WRONG_SPILL_VICTIM,)))
sp = [e for e in bad15.events if e.kind == "spill"]
c.check("M15: mutant 15 (the spill victim is the NEAREST next use; flag SPILL_A_LIVE_OPERAND) is KILLED by the victim rule: some spill picks a value that is NOT the farthest next use, and the program needs more spills than the faithful allocation (3 versus 2)",
        any(dict(e.candidates)[e.value] != max(d for _, d in e.candidates) for e in sp) and bad15.spill_slots > good15.spill_slots and ref_ok(P("a14_pressure8"), CG.BackendPolicy(defects=(CG.D_WRONG_SPILL_VICTIM,))), f"{bad15.spill_slots} vs {good15.spill_slots}")
# 16: a value live out of a block must be materialized
HAND = PR.from_lines(["CONST t0, 5", "JUMP L1", "LABEL L1", "PRINT t0"])
c.check("M16: mutant 16 (a live-out value is not materialized; flag MISSING_CANONICAL_STORE) is KILLED: the next block loads a location nothing wrote and the machine FAULTS where the IR prints 5", ref_ok(HAND, CG.DEFAULT_POLICY) and not ref_ok(HAND, CG.BackendPolicy(defects=(CG.D_MISSING_STORE,))), "")
c.check("M-all: every one of the eleven lowering defect flags the contract defines is covered by a family above", {d for _, d, _, _ in LOWER} | {CG.D_WRONG_SPILL_VICTIM, CG.D_MISSING_STORE} == set(CG.DEFECTS) and len(CG.DEFECTS) == 11, "")

# ---------------------------------------------------------------------------------------------------- EQUIVALENCE
EQM = "cc_arc14_equivalence"
gs = CG.generate(P("a14_sum"), CG.DEFAULT_POLICY)
nohalt = replace(gs, items=gs.items[:-1])                         # same output, but never halts
extra = replace(gs, items=gs.items[:-1] + (ISA.li("R0", 99), ISA.store("F0.slot0", "R0"), ISA.halt()))      # same output, different final state
m20 = mutant(EQM, "    field, why = EQ12._first_difference(so, to)", "    field, why = (\"output\", \"outputs differ\") if so.output != to.output else (None, \"\")")
m21 = mutant(EQM, "    field, why = EQ12._first_difference(so, to)", "    field, why = EQ12._first_difference(so, MD12.Observable(so.status, to.output, to.symbols, so.fault))")
c.check("pre3: the REAL comparison reports DIFFERENT for a same-output listing that never HALTs and for one that leaves a different final value", EQ.compare(nohalt).status == EQ.DIFFERENT and EQ.compare(extra).status == EQ.DIFFERENT, "")
c.check("M20: mutant 20 (only the output is compared) is KILLED: it calls the extra-final-store listing EQUIVALENT although the program variable ends with a different value", killed(lambda: m20.compare(extra).status == EQ.DIFFERENT), "")
c.check("M21: mutant 21 (final status and fault are ignored) is KILLED: it calls the listing that runs off the end without HALT EQUIVALENT", killed(lambda: m21.compare(nohalt).status == EQ.DIFFERENT), "")

# ---------------------------------------------------------------------------------------------------- STALENESS
opt = D13.guided_optimize(P("a14_chain")).final
old = RA.liveness_of(P("a14_chain"))
try:
    CG.generate(opt, CG.DEFAULT_POLICY, old)
    real_refuses = False
except CG.StaleArtifactError:
    real_refuses = True
m22 = mutant("cc_arc14_regalloc", "if fr != AM.CURRENT and not policy.allow_stale:", "if False:")
c.check("pre4: the REAL allocator refuses an analysis computed for a different IR", real_refuses, "")
def _raises(fn) -> bool:
    try:
        fn()
    except CG.StaleArtifactError:
        return True
    return False


c.check("M22: mutant 22 (the allocator accepts an analysis computed for a different IR) is KILLED: it generates code from the stale analysis instead of raising a StaleArtifactError", not _raises(lambda: m22.generate_registers(opt, CG.DEFAULT_POLICY, old)), "")

covered = set(range(1, 9)) | {k for k, _, _, _ in LOWER} | {15, 16} | {20, 21} | {22}
c.check("M-count: exactly the 22 mutation families 1..22 are covered, each with its own assertion (8 machine, 11 lowering, 2 equivalence, 1 staleness)", covered == set(range(1, 23)), str(sorted(set(range(1, 23)) - covered)))

c.finish()
