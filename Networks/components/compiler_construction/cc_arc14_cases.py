"""The six Compiler Rescue cases: a build that misbehaves, a hidden defect somewhere in the pipeline, and the evidence a learner can gather to find it.

NOTHING learner-facing here names the defect: titles and blurbs are neutral, and every case offers the same investigation tools (the same probes, the same hypotheses, the same repair actions). What differs between
cases is only what the real artifacts say when probed. The defect itself is a CONFIGURATION of the pipeline (`Config`): which deliberate generator faults are on, whether the allocator reuses an analysis that no
longer matches the IR, whether the optimizer made an unsafe rewrite. A repair changes the configuration; the build is then recomputed, never faked.

REPAIR. A repair is a (boundary, mode) pair. Mode `fix` corrects the named boundary's rule; it removes the defect only when that boundary is where the defect lives. Mode `patch` edits the target LISTING of this one
program by hand: it can make this program's output right while leaving the defective rule in place, which the regression corpus then exposes.

REGRESSION. After a repair, every program in the case's corpus is rebuilt with the repaired configuration and compared for observable equivalence. A repair that fixes one program but not the corpus is not accepted.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from functools import lru_cache

from components.compiler_construction import cc_arc9_ir_model as ir
from components.compiler_construction import cc_arc11_program as PR
from components.compiler_construction import cc_arc13_decisions as D13
from components.compiler_construction import cc_arc14_audit as AU
from components.compiler_construction import cc_arc14_codegen as CG
from components.compiler_construction import cc_arc14_equivalence as EQ
from components.compiler_construction import cc_arc14_fixtures as FX
from components.compiler_construction import cc_arc14_machine as MC
from components.compiler_construction import cc_arc14_pipeline as PL
from components.compiler_construction import cc_arc14_regalloc as RA
from components.compiler_construction.cc_arc11_model import ExecutionProgram

CASE_VERSION = "ForgeCPU-1 rescue cases 1.0"

# the boundaries a hypothesis can name (the SAME list for every case) and what each one is
OPTIMIZER, ANALYSIS, STORAGE, SELECTION, BRANCH, REGISTERS, MACHINE = "optimizer", "analysis", "storage", "selection", "branch", "registers", "machine"
BOUNDARIES = (OPTIMIZER, ANALYSIS, STORAGE, SELECTION, BRANCH, REGISTERS, MACHINE)
BOUNDARY_TITLES = {OPTIMIZER: "The optimizer's rewrite of the IR", ANALYSIS: "The analysis the allocator consumed", STORAGE: "The storage map used by the lowering", SELECTION: "Instruction selection",
                   BRANCH: "Branch lowering", REGISTERS: "Register allocation and spilling", MACHINE: "The target machine"}
FIX, PATCH = "fix", "patch"
REPAIR_MODES = {FIX: "Correct the rule at that boundary and rebuild", PATCH: "Edit this program's target listing by hand"}
# which probe is the evidence for which boundary
PROBE_OF = {OPTIMIZER: AU.OPTIMIZER, ANALYSIS: AU.FRESHNESS, STORAGE: AU.STORAGE, SELECTION: AU.SELECTION, BRANCH: AU.BRANCH, REGISTERS: AU.REGISTERS, MACHINE: AU.MACHINE}

# the case status model
OPEN, EXPECTED, EVIDENCE, LOCATED, HYPOTHESIS, REPAIRED, VERIFIED, REGRESSED, RESOLVED = (
    "OPEN", "EXPECTED-BEHAVIOR-ESTABLISHED", "EVIDENCE-GATHERED", "FIRST-DIVERGENCE-LOCATED", "REPAIR-HYPOTHESIS-RECORDED", "REPAIR-APPLIED", "VERIFIED", "REGRESSION-VERIFIED", "RESOLVED")
STATUS_ORDER = (OPEN, EXPECTED, EVIDENCE, LOCATED, HYPOTHESIS, REPAIRED, VERIFIED, REGRESSED, RESOLVED)


@dataclass(frozen=True)
class Config:
    """The pipeline configuration a case runs under."""
    defects: tuple[str, ...] = ()
    stale_analysis: bool = False          # the allocator reuses an analysis computed before the IR was optimized
    unsafe_optimizer: bool = False        # the optimizer applied an unsafe rewrite
    patched: bool = False                 # the target listing of the case program was edited by hand (the generator is unchanged)

    @property
    def faithful(self) -> bool:
        return not (self.defects or self.stale_analysis or self.unsafe_optimizer)


@dataclass(frozen=True)
class Case:
    cid: str
    letter: str
    title: str                            # neutral
    blurb: str                            # neutral
    pid: str
    optimize: bool
    config: Config                        # HIDDEN: the defect
    layer: str                            # HIDDEN: the boundary the defect lives at
    family: str                           # HIDDEN: its mutation family
    corpus: tuple[str, ...]


CASES = (
    Case("CASE-A", "A", "The Calculated Result", "Reported by a tester: the build's behavior does not match what the program should do.", "a14_calc", False, Config(defects=(CG.D_SWAP_NONCOMMUTATIVE,)), SELECTION, "operand-order", ("a14_sum", "a14_order", "a14_calc", "a14_compare", "a14_bool")),
    Case("CASE-B", "B", "The Two Paths", "Reported by a nightly check: the build's behavior does not match what the program should do.", "a14_two_paths", False, Config(defects=(CG.D_INVERT_BRANCH,)), BRANCH, "branch-sense", ("a14_sum", "a14_two_paths", "a14_two_paths_low", "a14_nested", "a14_final")),
    Case("CASE-C", "C", "The Crowded Block", "Reported by a user: the build's behavior does not match what the program should do.", "a14_crowded", False, Config(defects=(CG.D_MISSING_RELOAD,)), REGISTERS, "missing-reload", ("a14_sum", "a14_calc", "a14_pressure7", "a14_pressure8", "a14_crowded")),
    Case("CASE-D", "D", "The Stored Value", "Reported by a code reviewer: the build's behavior does not match what the program should do.", "a14_shadow_calc", False, Config(defects=(CG.D_NAME_COLLAPSE,)), STORAGE, "storage-identity", ("a14_sum", "a14_order", "a14_two_paths", "a14_shadow", "a14_shadow_calc")),
    Case("CASE-E", "E", "The Long Chain", "Reported by a continuous-integration run: the build's behavior does not match what the program should do.", "a14_chain", True, Config(stale_analysis=True), ANALYSIS, "stale-analysis", ("a14_sum", "a14_calc", "a14_chain", "a14_final", "a14_pressure7")),
    Case("CASE-F", "F", "The Final Build", "Reported by a release manager: the build's behavior does not match what the program should do.", "a14_overwrite", True, Config(unsafe_optimizer=True), OPTIMIZER, "unsafe-rewrite", ("a14_sum", "a14_order", "a14_chain", "a14_nested", "a14_overwrite")),
)
# Practice cases for Mission 14.6 (the method, walked on a small known defect): same machinery, different programs from the six rescue cases, never counted among them.
PRACTICE = (
    Case("PRACTICE-1", "P1", "Practice Build 1", "Reported by a tester: the build's behavior does not match what the program should do.", "a14_order", False, Config(defects=(CG.D_SWAP_NONCOMMUTATIVE,)), SELECTION, "operand-order", ("a14_sum", "a14_order", "a14_calc", "a14_compare")),
    Case("PRACTICE-2", "P2", "Practice Build 2", "Reported by a nightly check: the build's behavior does not match what the program should do.", "a14_two_paths_low", False, Config(defects=(CG.D_INVERT_BRANCH,)), BRANCH, "branch-sense", ("a14_sum", "a14_two_paths_low", "a14_if_only", "a14_nested")),
    Case("PRACTICE-3", "P3", "Practice Build 3", "Reported by a code reviewer: the build's behavior does not match what the program should do.", "a14_shadow", False, Config(defects=(CG.D_NAME_COLLAPSE,)), STORAGE, "storage-identity", ("a14_sum", "a14_order", "a14_shadow", "a14_shadow_calc")),
)
BY_CID = {c.cid: c for c in CASES + PRACTICE}
BY_LETTER = {c.letter: c for c in CASES + PRACTICE}
PRACTICE_IDS = tuple(c.cid for c in PRACTICE)


def case_ids() -> tuple[str, ...]:
    return tuple(c.cid for c in CASES)


def case(cid: str) -> Case:
    if cid in BY_CID:
        return BY_CID[cid]
    if cid in BY_LETTER:
        return BY_LETTER[cid]
    raise KeyError(f"unknown rescue case {cid!r}; expected one of {case_ids()}")


# ---------------------------------------------------------------------------------------------------- building a program under a configuration
def unsafe_propagation(program: ExecutionProgram) -> ExecutionProgram:
    """An UNSAFE constant propagation: the last READ of a variable that is written more than once is replaced by the constant its FIRST write stored, as if the variable never changed. A program with no such variable
    is returned unchanged."""
    ins = list(program.instructions)
    writes: dict[str, list[int]] = {}
    for k, x in enumerate(ins):
        if x.kind == ir.WRITE:
            writes.setdefault(x.a.sid, []).append(k)
    const_of = {x.dest.name: x.a.value for x in ins if x.kind == ir.CONST}
    for sid, ws in sorted(writes.items()):
        if len(ws) < 2:
            continue
        first = ins[ws[0]]
        if first.b.name not in const_of:
            continue
        reads = [k for k, x in enumerate(ins) if x.kind == ir.READ and x.a.sid == sid and k > ws[1]]
        if not reads:
            continue
        k = reads[-1]
        ins[k] = ir.const(ins[k].dest.name, const_of[first.b.name], ins[k].prov)
        return PR.with_instructions(program, tuple(ins))
    return program


def build(pid: str, config: Config, optimize: bool) -> PL.Artifacts:
    """The pipeline for one fixture under one configuration (always recomputed from the program and the configuration)."""
    base = FX.program_of(pid)
    policy = CG.BackendPolicy(defects=config.defects, allow_stale=config.stale_analysis)
    optimized = None
    if config.unsafe_optimizer:
        optimized = unsafe_propagation(base)
    elif optimize:
        optimized = D13.guided_optimize(base).final
    elif not optimize:
        optimized = base
    analysis = RA.liveness_of(base) if config.stale_analysis else None
    return PL.build(base, policy, optimize=optimize, optimized=optimized, analysis=analysis, optimized_from=CG.ir_fp(base))


@lru_cache(maxsize=None)
def faulty(cid: str) -> PL.Artifacts:
    c = case(cid)
    return build(c.pid, c.config, c.optimize)


@lru_cache(maxsize=None)
def faithful(cid: str) -> PL.Artifacts:
    c = case(cid)
    return build(c.pid, Config(), c.optimize)


# ---------------------------------------------------------------------------------------------------- the evidence a learner gathers
def expected_observable(cid: str):
    """What the program SHOULD do: the ForgeIR run of the program the source produced (the IR before any optimization)."""
    return EQ.source_observable(faulty(cid).baseline)


def observed_observable(cid: str):
    a = faulty(cid)
    return EQ.target_observable(a.gen, a.run)


def symptom(cid: str) -> str:
    a = faulty(cid)
    eq = a.equivalence if a.equivalence.status != EQ.EQUIVALENT else a.end_to_end
    return eq.why


def probe_report(cid: str, probe: str) -> AU.ProbeReport:
    a = faulty(cid)
    return AU.run_probe(probe, a.gen, a)


def divergence(cid: str):
    a = faulty(cid)
    if a.equivalence.status == EQ.DIFFERENT:
        return a.equivalence.divergence
    if a.end_to_end.status == EQ.DIFFERENT:
        return a.end_to_end.divergence
    return None


def failing_probes(cid: str) -> tuple[str, ...]:
    return tuple(p for p in AU.PROBES if not probe_report(cid, p).passed)


# ---------------------------------------------------------------------------------------------------- repair and verification
@dataclass(frozen=True)
class Repair:
    boundary: str
    mode: str


def apply_repair(cid: str, repair: Repair, config: Config | None = None) -> Config:
    """The configuration after the repair. `fix` at the boundary where the defect lives removes it; `fix` anywhere else changes nothing; `patch` leaves the defect in place and marks the listing as hand-edited."""
    c = case(cid)
    cfg = config or c.config
    if repair.boundary not in BOUNDARIES or repair.mode not in REPAIR_MODES:
        raise KeyError(f"unknown repair {repair!r}; expected a boundary in {BOUNDARIES} and a mode in {tuple(REPAIR_MODES)}")
    if repair.mode == PATCH:
        return replace(cfg, patched=True)
    if repair.boundary != c.layer:
        return cfg
    return Config()


@dataclass(frozen=True)
class Verification:
    """The verification of ONE target listing: it is CURRENT only while that listing is the one on file."""
    cid: str
    target_fp: str
    status: str                        # EQUIVALENT | DIFFERENT | UNDETERMINED
    why: str
    patched: bool

    def current(self, art: PL.Artifacts) -> bool:
        return self.target_fp == art.gen.target_fp


def repaired_artifacts(cid: str, cfg: Config) -> PL.Artifacts:
    c = case(cid)
    if cfg.patched:
        # a hand patch: the generator keeps its defect, but THIS program's target listing is replaced by a correct one
        bad = build(c.pid, replace(cfg, patched=False), c.optimize)
        good = faithful(cid)
        gen = replace(bad.gen, items=good.gen.items, prov=good.gen.prov, target_fp=good.gen.target_fp)
        run = MC.execute(gen.items)
        eq = EQ.compare(gen, EQ.source_run(bad.optimized), run)
        e2e = EQ.compare(replace(gen, program=bad.baseline), EQ.source_run(bad.baseline), run)
        return replace(bad, gen=gen, run=run, equivalence=eq, end_to_end=e2e)
    return build(c.pid, cfg, c.optimize)


def verify(cid: str, cfg: Config) -> Verification:
    art = repaired_artifacts(cid, cfg)
    eq = art.end_to_end
    return Verification(cid, art.gen.target_fp, eq.status, eq.why or "the observable behavior matches", cfg.patched)


@dataclass(frozen=True)
class RegressionRow:
    pid: str
    title: str
    status: str
    why: str


@dataclass(frozen=True)
class Regression:
    cid: str
    rows: tuple[RegressionRow, ...]

    @property
    def passed(self) -> int:
        return sum(1 for r in self.rows if r.status == EQ.EQUIVALENT)

    @property
    def ok(self) -> bool:
        return self.passed == len(self.rows)


def regression(cid: str, cfg: Config) -> Regression:
    """Every corpus program rebuilt under the configuration (the GENERATOR's configuration: a hand patch to one listing does not change what the generator does to the others)."""
    c = case(cid)
    gen_cfg = replace(cfg, patched=False)
    rows = []
    for pid in c.corpus:
        art = build(pid, gen_cfg, c.optimize)
        eq = art.end_to_end
        rows.append(RegressionRow(pid, FX.BY_ID[pid].title, eq.status, eq.why))
    return Regression(cid, tuple(rows))


def regression_before(cid: str) -> Regression:
    return regression(cid, case(cid).config)


# ---------------------------------------------------------------------------------------------------- the incident record
@dataclass(frozen=True)
class IncidentEntry:
    cid: str
    title: str
    symptom: str
    first_divergence: str
    boundary: str
    repair: str
    verification_fp: str
    regression: str
    status: str


def _effect_text(e) -> str:
    if e is None:
        return "nothing"
    if e.kind == "write":
        return f"a write of {e.value} to {e.where}"
    if e.kind == "print":
        return f"the output {e.value}"
    if e.kind == "fault":
        return f"the fault {e.value}"
    return f"the run ending {e.value}"


def first_divergence_text(div) -> str:
    if div is None:
        return "no divergence: the behaviors are equivalent"
    return f"the IR run has {_effect_text(div.source)}; the ForgeCPU run has {_effect_text(div.target)} (target step {div.target_step}, instruction {div.target_text!r})"


def incident_entry(cid: str, repair: Repair, cfg: Config) -> IncidentEntry:
    c = case(cid)
    v = verify(cid, cfg)
    reg = regression(cid, cfg)
    return IncidentEntry(cid, c.title, symptom(cid), first_divergence_text(divergence(cid)), BOUNDARY_TITLES[repair.boundary],
                         f"{REPAIR_MODES[repair.mode]} - {BOUNDARY_TITLES[repair.boundary]}", v.target_fp,
                         f"{reg.passed} of {len(reg.rows)} corpus programs equivalent", RESOLVED if (v.status == EQ.EQUIVALENT and reg.ok and cfg.faithful) else REPAIRED)
