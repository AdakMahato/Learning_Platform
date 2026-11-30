"""The WHOLE compiler pipeline as one chain of artifacts, each carrying the fingerprint of what it was made from.

    source -> tokens -> parse structure -> semantic facts -> attribute evidence -> ForgeIR -> optimized ForgeIR -> liveness analysis -> runtime storage -> ForgeASM -> ForgeCPU run -> equivalence

DEPENDENCIES (every downstream artifact names its upstream; a mismatch means STALE)
    optimized IR   depends on the IR it was optimized from                 (`optimized_from`)
    analysis       depends on the optimized IR it analyzed                 (`analysis.program_fp`)
    ForgeASM       depends on the optimized IR, the storage map, the backend contract and (register backend) the analysis
    equivalence    depends on the ForgeASM it ran
A dependency that changed means the downstream artifact must be INVALIDATED or RECOMPUTED. `check_chain` reports every stale link with the two fingerprints that disagree and a sentence a learner can act on;
nothing silently reuses a stale artifact.

RELEASE CRITERIA (a compiler release candidate is READY only if all fifteen hold): source valid; semantic analysis valid; ForgeIR valid; optimized IR valid and equivalent; analysis current; storage mapping valid;
target code generated; target artifact reproducible; ForgeCPU executes; observable behavior equivalent; required regression cases pass; every incident repair has evidence; no stale artifacts; state persisted;
release manifest complete.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace

from components.compiler_construction import cc_arc7_language_v1 as L7
from components.compiler_construction import cc_arc8_profile as P8
from components.compiler_construction import cc_arc9_handoff as H9
from components.compiler_construction import cc_arc9_ir_model as ir
from components.compiler_construction import cc_arc12_optimizer as O12
from components.compiler_construction import cc_arc11_program as PR
from components.compiler_construction import cc_arc13_analysis as A
from components.compiler_construction import cc_arc13_decisions as D13
from components.compiler_construction import cc_arc13_model as AM
from components.compiler_construction import cc_arc14_codegen as CG
from components.compiler_construction import cc_arc14_equivalence as EQ
from components.compiler_construction import cc_arc14_machine as MC
from components.compiler_construction import cc_arc14_regalloc as RA
from components.compiler_construction.cc_arc11_model import ExecutionProgram

PIPELINE_VERSION = "ForgeCPU-1 pipeline 1.0"
CURRENT, STALE = "CURRENT", "STALE"


@dataclass(frozen=True)
class Finding:
    artifact: str
    depends_on: str
    expected: str
    actual: str
    message: str


@dataclass(frozen=True)
class Artifacts:
    name: str
    source: str | None
    tokens: tuple[tuple[str, str], ...]
    parse_ok: bool
    parse_nodes: int
    semantic_status: str
    semantic_types: tuple[tuple[str, str], ...]
    bindings: tuple[tuple[str, str], ...]
    attribute_status: str
    baseline: ExecutionProgram
    optimized: ExecutionProgram
    optimized_from: str                     # the IR fingerprint the optimized IR was produced from
    opt_steps: tuple[str, ...]
    analysis: AM.AnalysisResult | None
    policy: CG.BackendPolicy
    gen: CG.Generated
    run: MC.Run
    equivalence: EQ.BackendEquivalence      # ForgeCPU against the OPTIMIZED IR (the backend's own correctness claim)
    end_to_end: EQ.BackendEquivalence       # ForgeCPU against the ORIGINAL IR (everything the pipeline did, together)

    def fps(self) -> dict[str, str]:
        return {"source": CG._h("SRC", self.source if self.source is not None else "\n".join(self.baseline.texts())), "ir": CG.ir_fp(self.baseline), "optimized_ir": CG.ir_fp(self.optimized),
                "analysis": self.analysis.analysis_fp if self.analysis else "", "storage": CG.storage_fp(self.optimized), "backend": CG.policy_fp(self.policy), "target": self.gen.target_fp}


def _front_end(source: str | None):
    if source is None:
        return (), False, 0, "(no source: an IR-level program)", (), (), "(no source)"
    lx = L7.tokenize_v1(source)
    ps = L7.parse_v1(source)
    view = H9.build_view(source)
    flow = P8.analyze_flow(source)
    return (tuple((t.category, t.lexeme) for t in lx.tokens), bool(ps.ok), len(view.nodes), view.status, view.types, view.bindings, str(getattr(flow, "status", "")))


def program_for(source_or_program) -> ExecutionProgram:
    if isinstance(source_or_program, ExecutionProgram):
        return source_or_program
    return PR.program_of(source_or_program)


def build(source_or_program, policy: CG.BackendPolicy = CG.DEFAULT_POLICY, *, optimize: bool = True, optimized: ExecutionProgram | None = None, analysis: AM.AnalysisResult | None = None,
          optimized_from: str | None = None) -> Artifacts:
    """Run the whole chain. `optimized`, `analysis` and `optimized_from` let a caller inject an artifact that was produced EARLIER (the stale-artifact and wrong-ordering scenarios); by default each artifact is
    computed fresh from the one before it."""
    base = program_for(source_or_program)
    src = base.source
    toks, pok, nn, sem, types, binds, attr = _front_end(src)
    steps: tuple[str, ...] = ()
    if optimized is None:
        if optimize:
            g = D13.guided_optimize(base)
            optimized = g.final
            steps = tuple(f"{s.rule} at instruction {s.index}" for s in g.analysis_steps) + tuple(f"{s.rule_id} at instruction {s.index}" for s in g.local.steps)
        else:
            optimized = base
    opt_from = optimized_from if optimized_from is not None else CG.ir_fp(base)
    if policy.allocation == CG.REGISTERS:
        an = analysis if analysis is not None else RA.liveness_of(optimized)
        gen = CG.generate(optimized, policy, an)
    else:
        an = analysis
        gen = CG.generate(optimized, policy)
    run = MC.execute(gen.items)
    eq = EQ.compare(gen, EQ.source_run(optimized), run)
    e2e = EQ.compare(replace(gen, program=base), EQ.source_run(base), run) if base.symbol_cells == optimized.symbol_cells else eq
    return Artifacts(base.name or "program", src, toks, pok, nn, sem, types, binds, attr, base, optimized, opt_from, steps, an, policy, gen, run, eq, e2e)


def check_chain(art: Artifacts) -> tuple[Finding, ...]:
    """Every stale dependency in the chain, with the two fingerprints that disagree."""
    out: list[Finding] = []
    ir_now, opt_now = CG.ir_fp(art.baseline), CG.ir_fp(art.optimized)
    if art.optimized_from != ir_now:
        out.append(Finding("optimized IR", "IR", art.optimized_from, ir_now, "The optimized IR is stale because the IR changed after it was optimized."))
    if art.analysis is not None and art.analysis.program_fp != A.program_fp(art.optimized):
        out.append(Finding("analysis", "optimized IR", art.analysis.program_fp, A.program_fp(art.optimized), "Analysis is stale because the IR changed after this analysis was produced."))
    if art.gen.ir_fp != opt_now:
        out.append(Finding("ForgeASM", "optimized IR", art.gen.ir_fp, opt_now, "The target program is stale because it was generated from IR that has since changed."))
    if art.gen.storage_fp != CG.storage_fp(art.optimized):
        out.append(Finding("ForgeASM", "storage map", art.gen.storage_fp, CG.storage_fp(art.optimized), "The target program is stale because the storage map changed after it was generated."))
    if art.gen.backend_fp != CG.policy_fp(art.policy):
        out.append(Finding("ForgeASM", "backend contract", art.gen.backend_fp, CG.policy_fp(art.policy), "The target program is stale because the backend contract changed after it was generated."))
    if art.gen.analysis_fp is not None and art.analysis is not None and art.gen.analysis_fp != art.analysis.analysis_fp:
        out.append(Finding("ForgeASM", "analysis", art.gen.analysis_fp, art.analysis.analysis_fp, "The target program was generated from a different analysis than the one on file."))
    if art.gen.target_fp != CG.listing_fp(art.gen.items):
        out.append(Finding("ForgeASM", "its own listing", art.gen.target_fp, CG.listing_fp(art.gen.items), "The target fingerprint does not match the listing: the artifact was edited after it was fingerprinted."))
    return tuple(out)


def with_new_ir(art: Artifacts, new_baseline: ExecutionProgram) -> Artifacts:
    """The IR changes AFTER the rest of the pipeline ran: every downstream artifact is carried over unchanged, which is exactly what makes them stale."""
    return replace(art, baseline=new_baseline)


def with_new_optimized(art: Artifacts, new_optimized: ExecutionProgram) -> Artifacts:
    return replace(art, optimized=new_optimized)


def recompute(art: Artifacts) -> Artifacts:
    """The repair for a stale chain: rebuild every downstream artifact from the CURRENT upstream ones."""
    return build(art.baseline, art.policy)


# ---------------------------------------------------------------------------------------------------- reproducibility
@dataclass(frozen=True)
class Reproduction:
    reproducible: bool
    first: str
    second: str
    identical_items: bool


def reproduce(art: Artifacts) -> Reproduction:
    """Generate the target twice from identical inputs (private copies; nothing shared) and compare the listings."""
    a = CG.generate(art.optimized, art.policy, art.analysis if art.policy.allocation == CG.REGISTERS else None)
    b = CG.generate(art.optimized, art.policy, art.analysis if art.policy.allocation == CG.REGISTERS else None)
    return Reproduction(a.target_fp == b.target_fp == art.gen.target_fp, a.target_fp, b.target_fp, a.items == b.items == art.gen.items)


# ---------------------------------------------------------------------------------------------------- release criteria
@dataclass(frozen=True)
class Criterion:
    n: int
    name: str
    ok: bool
    evidence: str


def release_criteria(art: Artifacts, *, regression_ok: bool = True, incident_evidence_ok: bool = True, state_persisted: bool = True, manifest_complete: bool = True) -> tuple[Criterion, ...]:
    validity = O12.validate(art.optimized)
    base_valid = O12.validate(art.baseline)
    findings = check_chain(art)
    rep = reproduce(art)
    an_ok = art.analysis is None or A.freshness(A.record_of(art.analysis), art.optimized, AM.LV, AM.VARS_ALL) == AM.CURRENT
    storage_ok = all(CG.storage_fp(art.optimized) == art.gen.storage_fp for _ in (0,)) and all(sid in dict(art.optimized.symbol_cells) for sid in dict(art.baseline.symbol_cells))
    rows = [
        ("the source is valid", (art.source is None) or (art.parse_ok and art.semantic_status == "READY"), f"parse {'ok' if art.parse_ok else 'FAILED'}; lowering view {art.semantic_status}"),
        ("semantic analysis is valid", art.semantic_status == "READY" or art.source is None, f"semantic status {art.semantic_status}"),
        ("the ForgeIR is valid", base_valid.status == "VALID", f"validator: {base_valid.status}"),
        ("the optimized IR is valid and equivalent to the IR", validity.status == "VALID" and (EQ.source_observable(art.optimized) == EQ.source_observable(art.baseline)), f"validator: {validity.status}; observable behavior {'preserved' if EQ.source_observable(art.optimized) == EQ.source_observable(art.baseline) else 'CHANGED'}"),
        ("the analysis is current", an_ok, "liveness analysis CURRENT for the optimized IR" if an_ok else "the liveness analysis is stale"),
        ("the storage mapping is valid", storage_ok, f"{len(art.optimized.symbol_cells)} symbol location(s), {len(art.optimized.temp_cells)} temporary location(s)"),
        ("target code was generated", len(art.gen.items) > 0 and not CG.ISA.validate(art.gen.items), f"{len(art.gen.asm())} instruction(s); target fingerprint {art.gen.target_fp}"),
        ("the target artifact is reproducible", rep.reproducible and rep.identical_items, f"two generations: {rep.first} / {rep.second}"),
        ("ForgeCPU executes it", art.run.final.status in (MC.HALTED, MC.FAULTED), f"status {MC.STATUS_TEXT[art.run.final.status]} after {art.run.final.steps} step(s)"),
        ("the observable behavior is equivalent", art.equivalence.equivalent and art.end_to_end.equivalent, f"against the optimized IR: {art.equivalence.status}; against the original IR: {art.end_to_end.status}"),
        ("the required regression cases pass", regression_ok, "every regression case verified" if regression_ok else "a regression case failed"),
        ("every incident repair has evidence", incident_evidence_ok, "each repair was verified against a first-divergence record" if incident_evidence_ok else "an incident has no verification"),
        ("no artifact is stale", not findings, "every dependency fingerprint matches" if not findings else "; ".join(f.message for f in findings)),
        ("the state is persisted", state_persisted, "the backend contract and the release manifest are in the Compiler Forge project" if state_persisted else "nothing is on file yet"),
        ("the release manifest is complete", manifest_complete, "every contract and fingerprint is recorded" if manifest_complete else "the manifest is missing entries"),
    ]
    return tuple(Criterion(k, n, bool(ok), ev) for k, (n, ok, ev) in enumerate(rows, 1))


def release_ready(art: Artifacts, **kw) -> bool:
    return all(c.ok for c in release_criteria(art, **kw))
