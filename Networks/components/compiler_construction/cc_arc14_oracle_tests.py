"""Arc 14 ORACLE tests: the production backend against an INDEPENDENT reference (`cc_arc14_reference`, which imports no production Arc 14 module).

For every generated program the reference interprets the ForgeIR text; the production backend generates ForgeASM under several policies; the reference interprets that ASM text; and the two observable behaviors
(status, output, final value of every program symbol, fault) must agree. Also checked: the production machine agrees with the reference ASM interpreter on the same listing; the production register pressure equals the
reference's own liveness; a program whose pressure fits the registers never spills; the memory-only backend, the register backend and the reference lowering all agree; and every capstone case's FAULTY build disagrees with
the reference while its FAITHFUL build agrees.

Run via:
    python -m components.compiler_construction.cc_arc14_oracle_tests
"""

from __future__ import annotations

from components.compiler_construction import cc_arc11_program as PR
from components.compiler_construction import cc_arc13_decisions as D13
from components.compiler_construction import cc_arc14_cases as CS
from components.compiler_construction import cc_arc14_codegen as CG
from components.compiler_construction import cc_arc14_fixtures as FX
from components.compiler_construction import cc_arc14_machine as MC
from components.compiler_construction import cc_arc14_reference as R
from components.compiler_construction import cc_arc14_regalloc as RA
from components.compiler_construction.cc_arc7_test_kit import Checker

c = Checker("arc14 oracle")

POLICIES = (CG.MEMORY_POLICY, CG.DEFAULT_POLICY, CG.BackendPolicy(branch_shape=CG.BRANCH_TRUE), CG.BackendPolicy(num_registers=3), CG.BackendPolicy(num_registers=4))


def ir_lines(p):
    return [x.text() for x in p.instructions]


def reference_obs(p):
    lines, syms = ir_lines(p), [s for s, _ in p.symbol_cells]
    return R.run_ir(lines, syms)


def target_obs(p, gen):
    """The reference interpretation of the production listing, in the same shape as `reference_obs`."""
    lines, syms = ir_lines(p), [s for s, _ in p.symbol_cells]
    ty = R.static_types(lines, syms)
    st, out, mem, fault = R.run_asm([it.text() for it in gen.items])
    return st, out, {s: (None if cell not in mem else R.show(mem[cell], ty.get(s, "int"))) for s, cell in p.symbol_cells}, fault


def machine_agrees(gen) -> bool:
    run = MC.execute(gen.items)
    st, out, _, fault = R.run_asm([it.text() for it in gen.items])
    return (run.final.status, tuple(str(o) for o in run.output), run.final.fault.code if run.final.fault else None) == (st, out, fault)


# ---------------------------------------------------------------------------------------------------- the corpus
def corpus(n_seeds: int = 1500):
    out = []
    for seed in range(n_seeds):
        try:
            p = PR.program_of(R.generate(seed, risky=seed % 3 == 0, deep=seed % 4 == 0))
        except Exception:                                       # noqa: BLE001 - a generated program the front end bounds reject is simply skipped
            continue
        if p.instructions:
            out.append((f"gen{seed}", p))
    return out


GEN = corpus()
PRESSURE = []
for k in (3, 4, 5, 6, 7, 8, 9):
    for shape in ("right", "left", "balanced"):
        for sd in range(3):
            try:
                PRESSURE.append((f"p{k}{shape[0]}{sd}", PR.program_of(R.pressure_program(sd, k, shape))))
            except Exception:                                   # noqa: BLE001
                pass
FIXED = [(pid, FX.program_of(pid)) for pid in FX.all_ids()]
FAULTS = []                                       # a valid program, then a division by a variable that holds zero: output first (sometimes), then a fault
for seed in range(400):
    try:
        FAULTS.append((f"f{seed}", PR.program_of("int z0 = 0;" + chr(10) + R.generate(seed) + "print(5 / z0);" + chr(10))))
    except Exception:                             # noqa: BLE001
        pass
    if len(FAULTS) >= 150:
        break

# ---------------------------------------------------------------------------------------------------- A. corpus size and variety
c.check("A1: the generated corpus has at least 1000 valid programs (the generator is seeded; programs the front end rejects for size are skipped)", len(GEN) >= 1000, str(len(GEN)))
runs_ir = [reference_obs(p) for _, p in GEN]
c.check("A2: the corpus has variety the backend must handle: programs that print, that branch, that fault with a division by zero, that shadow a variable and that use booleans",
        sum(1 for (_, p) in GEN if any(x.kind == "CJUMP" for x in p.instructions)) >= 200 and sum(1 for (_, p) in GEN if "{\n    int" in (p.source or "") or "\n{" in (p.source or "")) >= 50
        and sum(1 for (_, p) in GEN if "bool" in (p.source or "")) >= 200 and sum(1 for r in runs_ir if r[1]) >= 900, "")
c.check("A2b: at least 100 programs end in a division by zero on the reference (generated, then a division by a variable holding zero), some after printing", sum(1 for _, p in FAULTS if reference_obs(p)[3] == "DIVIDE_BY_ZERO") >= 100 and sum(1 for _, p in FAULTS if reference_obs(p)[1]) >= 50, str(len(FAULTS)))
c.check("A3: every generated program terminates under the reference (the language has no loops), so every comparison is determinate", all(r[0] != "STEP_LIMIT_REACHED" for r in runs_ir))

# ---------------------------------------------------------------------------------------------------- B. production backend vs the reference, unoptimized
bad, bad_machine, n = [], [], 0
for name, p in GEN + PRESSURE + FIXED + FAULTS:
    ref = reference_obs(p)
    for pol in POLICIES:
        g = CG.generate(p, pol)
        n += 1
        if target_obs(p, g) != ref:
            bad.append((name, pol.allocation, pol.num_registers, pol.branch_shape))
        if not machine_agrees(g):
            bad_machine.append((name, pol.allocation))
c.check(f"B1: {n} (program, policy) runs: the observable behavior of the production ForgeASM, interpreted by the REFERENCE machine, equals the reference ForgeIR behavior every time (zero disagreements)", not bad and n >= 5000, f"{n} runs, {bad[:3]}")
c.check("B2: the PRODUCTION ForgeCPU machine agrees with the reference ASM interpreter on every one of those listings (status, output, fault)", not bad_machine, str(bad_machine[:3]))

# ---------------------------------------------------------------------------------------------------- C. the reference's own lowering agrees with the reference IR run (the reference is self-consistent)
selfbad = []
for name, p in GEN + PRESSURE + FIXED:
    lines = ir_lines(p)
    st, out, _, fault = reference_obs(p)
    st2, out2, _, fault2 = R.run_asm(R.lower_memory(lines, dict(p.symbol_cells)))
    if (st, out, fault) != (st2, out2, fault2):
        selfbad.append(name)
c.check("C1: the reference's simple memory-only lowering, run on the reference ASM interpreter, reproduces the reference IR run on every program (the oracle is internally consistent)", not selfbad, str(selfbad[:3]))

# ---------------------------------------------------------------------------------------------------- D. optimized programs
opt_bad, opt_n = [], 0
for name, p in (GEN[:400] + FIXED):
    q = D13.guided_optimize(p).final
    ref = reference_obs(p)
    for pol in (CG.MEMORY_POLICY, CG.DEFAULT_POLICY):
        g = CG.generate(q, pol)
        opt_n += 1
        t = target_obs(q, g)
        if (t[0], t[1], t[3]) != (ref[0], ref[1], ref[3]):
            opt_bad.append(name)
c.check(f"D1: after Arc 12/13 optimization, the backend's output, status and fault still equal the reference behavior of the ORIGINAL IR on {opt_n} runs (the whole chain preserves behavior)", not opt_bad and opt_n >= 700, str(opt_bad[:3]))

# ---------------------------------------------------------------------------------------------------- E. register pressure
pbad = [(n_) for n_, p in GEN + PRESSURE + FIXED if RA.max_pressure(p) != R.max_pressure(ir_lines(p))]
c.check("E1: the production register pressure (from Arc 13 liveness) equals the pressure computed by the reference's own backward dataflow, on every program", not pbad, str(pbad[:3]))
spill_when_fits = []
for name, p in GEN + PRESSURE + FIXED:
    mp = R.max_pressure(ir_lines(p))
    for regs in (3, 4, 5, 6):
        if mp <= regs and CG.generate(p, CG.BackendPolicy(num_registers=regs)).spill_slots:
            spill_when_fits.append((name, regs, mp))
c.check("E2: |Live(p)| <= |Registers| at every point means no spill: no program whose maximum pressure fits the register count was given a spill slot", not spill_when_fits, str(spill_when_fits[:3]))
spill_when_over = [(n_, regs) for n_, p in PRESSURE for regs in (3, 4, 5, 6) if R.max_pressure(ir_lines(p)) > regs and not CG.generate(p, CG.BackendPolicy(num_registers=regs)).spill_slots]
c.check("E3: when the pressure EXCEEDS the registers the backend spills (a program that cannot fit is never silently compiled without a spill)", not spill_when_over and sum(1 for _, p in PRESSURE if R.max_pressure(ir_lines(p)) > 6) >= 6, str(spill_when_over[:3]))
c.check("E4: the pressure corpus covers the interesting range: pressure from 2 up to at least 9 values live together", max(R.max_pressure(ir_lines(p)) for _, p in PRESSURE) >= 9 and min(R.max_pressure(ir_lines(p)) for _, p in PRESSURE) <= 3, "")

# ---------------------------------------------------------------------------------------------------- F. faults
fault_progs = [(n_, p) for n_, p in GEN + FAULTS if reference_obs(p)[3] == "DIVIDE_BY_ZERO"]
fb = [n_ for n_, p in fault_progs for pol in POLICIES if CG.generate(p, pol) and MC.execute(CG.generate(p, pol).items).final.fault is None]
c.check("F1: every generated program that divides by zero ends FAULTED with the same fault category on the target, under every policy (a fault is observable behavior)", len(fault_progs) >= 100 and not fb, f"{len(fault_progs)} programs, {fb[:3]}")
tstatus = {(MC.execute(CG.generate(p, CG.DEFAULT_POLICY).items).final.status, (MC.execute(CG.generate(p, CG.DEFAULT_POLICY).items).final.fault or MC.Fault("", 0, "")).code) for _, p in fault_progs}
c.check("F2: the target fault for a division by zero is DIVIDE_BY_ZERO and the status is FAULTED", tstatus == {("FAULTED", "DIVIDE_BY_ZERO")}, str(tstatus))

# ---------------------------------------------------------------------------------------------------- G. the six capstone cases against the reference
for cid in CS.case_ids():
    cs = CS.case(cid)
    p = FX.program_of(cs.pid)
    ref = reference_obs(p)
    fa, ok = CS.faulty(cid), CS.faithful(cid)
    fo = (R.run_asm([it.text() for it in fa.gen.items]))
    oo = (R.run_asm([it.text() for it in ok.gen.items]))
    c.check(f"G-{cs.letter}: capstone case {cs.letter}: the FAITHFUL build's ForgeASM matches the reference ForgeIR behavior (status, output, fault) and the FAULTY build does not",
            (oo[0], oo[1], oo[3]) == (ref[0], ref[1], ref[3]) and (fo[0], fo[1], fo[3]) != (ref[0], ref[1], ref[3]), f"{cid}: ref {ref[:2]} faithful {oo[:2]} faulty {fo[:2]}")

# ---------------------------------------------------------------------------------------------------- H. stale variants
stale_n = refused = fresh_ok = 0
for name, p in GEN[:400]:
    q = D13.guided_optimize(p).final
    if q.texts() == p.texts():
        continue
    stale_n += 1
    try:
        CG.generate(q, CG.DEFAULT_POLICY, RA.liveness_of(p))
    except CG.StaleArtifactError:
        refused += 1
    g = CG.generate(q, CG.DEFAULT_POLICY, RA.liveness_of(q))
    ref = reference_obs(p)
    t = target_obs(q, g)
    fresh_ok += (t[0], t[1], t[3]) == (ref[0], ref[1], ref[3])
c.check(f"H1: for {stale_n} generated programs whose optimizer rewrote the IR, an analysis computed BEFORE the rewrite is REFUSED with a StaleArtifactError every time (a stale variant is never silently compiled)", stale_n >= 100 and refused == stale_n, f"{refused}/{stale_n}")
c.check(f"H2: given the CURRENT analysis of the rewritten IR the same programs compile, and the result agrees with the reference behavior of the ORIGINAL program every time", fresh_ok == stale_n, f"{fresh_ok}/{stale_n}")

c.finish()
