"""Arc 9's single analysis entry point.

    source --(Arc 8 handoff)--> LoweringView --(lowering)--> ForgeIR --(blocks)--> CFG
                                                 |                     \\
                                          validator              interpreter ---- compare ---- source-level evaluator

`build_program(source, unit=None)` is the ONE function missions, visuals and the Sandbox call. With `unit=None` it judges the
engine's canonical lowering; with a learner's `IRUnit` it judges THAT unit through the same validator, block builder, CFG
builder and interpreter, so a learner's draft and the canonical IR are examined by identical machinery.

Results are pure and cached by (source, unit): a changed source or a changed instruction can never return stale artifacts.
The VERIFICATION LADDER is explicit, in order, and never collapsed into one boolean:

    SEMANTIC_READY -> IR_PRESENT -> IR_VALID -> CFG_VALID -> EXECUTION_VERIFIED -> SEMANTICALLY_RECONCILED

`IR_READY` is NOT computed here: it is the status the Forge records only after the capstone review has actually verified a
learner's own work.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from functools import lru_cache

from components.compiler_construction import cc_arc9_cfg_model as cfgm
from components.compiler_construction import cc_arc9_handoff as hand
from components.compiler_construction import cc_arc9_interpreter as interp
from components.compiler_construction import cc_arc9_ir_model as ir
from components.compiler_construction import cc_arc9_lowering as lo
from components.compiler_construction import cc_arc9_semantics as sem
from components.compiler_construction import cc_arc9_source_eval as se
from components.compiler_construction import cc_arc9_validator as va

LADDER = ("SEMANTIC_READY", "IR_PRESENT", "IR_VALID", "CFG_VALID", "EXECUTION_VERIFIED", "SEMANTICALLY_RECONCILED")
STATUS_BLOCKED = "BLOCKED"
STATUS_INVALID = "INVALID"
MAX_SOURCE_CHARS = 1500
MAX_INSTRUCTIONS = 400


@dataclass(frozen=True)
class Reconciliation:
    comparable: bool
    match: bool
    output_match: bool
    symbols_match: bool
    source_output: tuple[str, ...]
    ir_output: tuple[str, ...]
    source_symbols: tuple[tuple[str, str], ...]
    ir_symbols: tuple[tuple[str, str], ...]
    detail: str

    SCOPE = "Matches the source-level reference for this supported program: same ordered output and same final value of every symbol."

    def statement(self) -> str:
        if not self.comparable:
            return "Not comparable: " + self.detail
        return self.SCOPE if self.match else "MISMATCH: " + self.detail


@dataclass(frozen=True)
class IRProgram:
    source: str
    view: hand.LoweringView
    lowering: lo.LoweringResult
    unit: ir.IRUnit | None                     # the unit being judged (canonical, or a learner's draft)
    canonical: bool
    cfg: cfgm.CFG | None
    report: va.Report | None
    execution: interp.ExecResult | None
    source_outcome: se.Outcome | None
    reconciliation: Reconciliation | None
    ladder: tuple[tuple[str, bool], ...]
    status: str
    fingerprint: str

    @property
    def lowered(self) -> bool:
        return self.unit is not None

    def climbed(self) -> int:
        n = 0
        for _, ok in self.ladder:
            if not ok:
                break
            n += 1
        return n


def fingerprint(source: str, unit: ir.IRUnit | None) -> str:
    h = hashlib.sha1(source.encode("utf-8"))
    if unit is not None:
        for i in unit.instructions:
            h.update(("|" + i.text()).encode("utf-8"))
    return h.hexdigest()[:12]


def _recon(view: hand.LoweringView, source_outcome: se.Outcome, ex: interp.ExecResult) -> Reconciliation:
    if source_outcome.status == "NOT_EVALUATED":
        return Reconciliation(False, False, False, False, (), (), (), (), "the source was not evaluated (" + source_outcome.message + ")")
    so, io = source_outcome.output_text(), ex.output_text()
    ss = tuple((k, sem.value_text(v)) for k, v in source_outcome.symbols)
    isy = tuple((k, sem.value_text(v)) for k, v in ex.symbols)
    if source_outcome.status == se.ERROR or ex.status in (interp.ERROR, interp.LIMIT_REACHED):
        both_fault = source_outcome.status == se.ERROR and ex.status == interp.ERROR and source_outcome.fault == ex.fault
        detail = (f"source {source_outcome.status}" + (f" ({source_outcome.fault})" if source_outcome.fault else "") + f"; IR {ex.status}" + (f" ({ex.fault})" if ex.fault else ""))
        return Reconciliation(True, both_fault and so == io, so == io, ss == isy, so, io, ss, isy, detail if not both_fault else "both models fault identically")
    out_ok, sym_ok = so == io, ss == isy
    bits = []
    if not out_ok:
        bits.append(f"output differs (source {list(so)} vs IR {list(io)})")
    if not sym_ok:
        bits.append("final symbol values differ")
    return Reconciliation(True, out_ok and sym_ok, out_ok, sym_ok, so, io, ss, isy, "; ".join(bits))


@lru_cache(maxsize=512)
def build_program(source: str, unit: ir.IRUnit | None = None, max_steps: int = interp.DEFAULT_MAX_STEPS) -> IRProgram:
    view = hand.build_view(source) if len(source) <= MAX_SOURCE_CHARS else hand.LoweringView(source, hand.BLOCKED_BOUNDS, (f"source exceeds {MAX_SOURCE_CHARS} characters",))
    lowering = lo.lower_view(view)
    canonical = unit is None
    judged = lowering.unit if canonical else unit
    ladder = [("SEMANTIC_READY", view.ready)]
    if judged is None or len(judged) > MAX_INSTRUCTIONS:
        ladder += [(n, False) for n in LADDER[1:]]
        status = STATUS_BLOCKED if not view.ready else STATUS_INVALID
        return IRProgram(source, view, lowering, None if judged is None else judged, canonical, None, None, None, None, None, tuple(ladder), status, fingerprint(source, judged))
    blocks = cfgm.build_blocks(judged)
    cfg = cfgm.build_cfg(judged, blocks)
    report = va.validate(judged, cfg)
    cfg_ok = not [i for i in report.issues if i.code in _CFG_CODES]
    ir_ok = not [i for i in report.issues if i.code not in _CFG_CODES]
    ex = interp.execute(judged, max_steps, cfg.block_of)
    src_out = se.evaluate_view(view)
    recon = _recon(view, src_out, ex) if view.ready else None
    ladder += [("IR_PRESENT", True), ("IR_VALID", ir_ok), ("CFG_VALID", cfg_ok),
               ("EXECUTION_VERIFIED", report.valid and ex.status == interp.HALTED), ("SEMANTICALLY_RECONCILED", bool(report.valid and recon and recon.match))]
    # the ladder is cumulative: a later rung is only true if every earlier rung is
    cum, ok = [], True
    for name, v in ladder:
        ok = ok and v
        cum.append((name, ok))
    if not view.ready:
        status = STATUS_BLOCKED
    elif not report.valid:
        status = STATUS_INVALID
    else:
        status = [n for n, v in cum if v][-1]
    return IRProgram(source, view, lowering, judged, canonical, cfg, report, ex, src_out, recon, tuple(cum), status, fingerprint(source, judged))


_CFG_CODES = {"BLOCK_RANGE", "UNCOVERED_INSTRUCTION", "OVERLAPPING_BLOCKS", "NO_ENTRY", "BLOCK_ORDER", "TERMINATOR_NOT_LAST", "LABEL_MID_BLOCK", "UNRESOLVED_TARGET",
              "UNJUSTIFIED_EDGE", "MISSING_EDGE", "DANGLING_EDGE"}


@dataclass(frozen=True)
class UnitAnalysis:
    unit: ir.IRUnit
    cfg: cfgm.CFG
    report: va.Report
    execution: interp.ExecResult


@lru_cache(maxsize=256)
def analyze_unit(unit: ir.IRUnit, max_steps: int = interp.DEFAULT_MAX_STEPS) -> UnitAnalysis:
    """Judge a source-less ForgeIR unit (abstract transfer examples, Sandbox drafts)."""
    cfg = cfgm.build_cfg(unit)
    return UnitAnalysis(unit, cfg, va.validate(unit, cfg), interp.execute(unit, max_steps, cfg.block_of))


def compact_summary(prog: IRProgram) -> dict:
    """What persistence may store: counts and statuses, never the IR text, the trace or the graph."""
    out = {"status": prog.status, "semantic_ready": prog.view.ready, "fingerprint": prog.fingerprint}
    if prog.unit is not None and prog.cfg is not None:
        out.update({"instructions": len(prog.unit), "blocks": len(prog.cfg.blocks), "edges": len(prog.cfg.edges), "valid": bool(prog.report and prog.report.valid),
                    "reconciled": bool(prog.reconciliation and prog.reconciliation.match), "ladder": prog.climbed()})
    return out
