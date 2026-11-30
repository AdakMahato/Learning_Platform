"""Shared scaffolding for Arc 13's eight mission components (same contract as Arcs 7-12).

`component(namespace, modes)` turns a `{mode: function(ctx)}` table into the `(render, is_complete)` pair the visualization registry expects. The helpers derive every option and every answer key
from the REAL analysis engine (definitions, uses, reaching definitions, liveness, the worklist solver), the Arc 12 evaluation and the Arc 11 machine: a stage never authors a fact, a set, a step or a
verdict. Conceptual yes/no items are hand-stated and are marked as such by the audits.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

import streamlit as st

from components.compiler_construction import cc_arc13_analysis as A
from components.compiler_construction import cc_arc13_defuse as DU
from components.compiler_construction import cc_arc13_faults as FL
from components.compiler_construction import cc_arc13_fixtures as F
from components.compiler_construction import cc_arc13_model as MD
from components.compiler_construction import cc_arc13_ui as ui
from components.compiler_construction import cc_arc13_visuals as V
from components.compiler_construction.cc_arc11_model import ExecutionProgram

SCOPE_NOTE = ("Program analysis here works on the course's abstract ForgeIR and its control-flow graph. Its facts are STATIC: they describe what MAY happen on some execution, not the values of one run, "
              "and they are about program values (definitions and uses), not runtime storage locations.")
YES, NO = "yes", "no"
RD, LV = MD.RD, MD.LV
EMPTY = MD.BOUNDARY_EMPTY


@dataclass
class Ctx:
    inst: str
    config: dict[str, Any]
    namespace: str

    def prog(self, pid: str) -> ExecutionProgram:
        return F.program_of(pid)

    def header(self, icon: str, title: str, blurb: str = "") -> None:
        st.markdown(f"#### {icon} {title}")
        if blurb:
            st.markdown(blurb)

    def complete_if(self, condition: bool, text: str) -> None:
        if condition:
            ui.mark_done(self.inst, self.namespace)
        ui.done_caption(self.inst, self.namespace, text)

    def key(self, *parts: str) -> str:
        return ui.ns_key(self.inst, *parts)

    @property
    def mission(self) -> str:
        return self.inst.rsplit("_", 1)[0]

    def stage_inst(self, k: int) -> str:
        """Instance id of interactive stage `k` (1-based) of THIS mission (for work that builds on earlier stages)."""
        return f"{self.mission}_{k - 1}"


def component(namespace: str, modes: dict[str, Callable[[Ctx], None]]):
    def render(config: dict[str, Any] | None = None) -> None:
        config = config or {}
        fn = modes.get(config.get("mode"))
        if fn is None:
            st.error(f"Unknown {namespace} mode: '{config.get('mode')}'")
            return
        fn(Ctx(ui.instance_of(config), config, namespace))

    def is_complete(instance_id: str) -> bool:
        return ui.is_done(instance_id, namespace)

    render.modes = modes  # type: ignore[attr-defined]
    return render, is_complete


# ------------------------------------------------------------------------------------------------ the analyses (always the real engine)
def rd(p: ExecutionProgram, boundary: str | None = None) -> MD.AnalysisResult:
    return A.solve_cached(p, RD, MD.VARS_SYMBOLS, boundary)


def lv(p: ExecutionProgram, boundary: str | None = EMPTY) -> MD.AnalysisResult:
    """Liveness. The teaching default is the EMPTY boundary ('nothing is needed after the program ends'); stages that are about observable final state ask for the observable boundary explicitly."""
    return A.solve_cached(p, LV, MD.VARS_SYMBOLS, boundary)


def lv_obs(p: ExecutionProgram) -> MD.AnalysisResult:
    return A.solve_cached(p, LV, MD.VARS_SYMBOLS, None)


def du(p: ExecutionProgram) -> DU.DefUse:
    return DU.extract(p, MD.VARS_SYMBOLS)


def graph(p: ExecutionProgram) -> DU.Graph:
    return DU.graph_of(p)


def fx(p: ExecutionProgram) -> A.Effects:
    return A.effects_of(p, MD.VARS_SYMBOLS)


def labels(p: ExecutionProgram, kind: str) -> dict[str, str]:
    return V.fact_labels(p, kind)


def label_of(p: ExecutionProgram, kind: str):
    lab = labels(p, kind)
    return lambda ids: tuple(lab[x] for x in sorted(ids, key=ui._natural))


def domain(p: ExecutionProgram, kind: str) -> tuple[str, ...]:
    return tuple(sorted(A.domain_of(p, kind, MD.VARS_SYMBOLS), key=ui._natural))


def blocks(p: ExecutionProgram) -> tuple[str, ...]:
    return graph(p).blocks


def block_choices(p: ExecutionProgram) -> tuple[str, ...]:
    return blocks(p)


def point_choices(p: ExecutionProgram) -> tuple[str, ...]:
    return tuple(f"{b} {s}" for b in blocks(p) for s in ("IN", "OUT"))


# ------------------------------------------------------------------------------------------------ option helpers
def numeric_options(*values: int) -> tuple[str, ...]:
    s = {int(v) for v in values}
    base = max(s) if s else 1
    k = 0
    while len(s) < 4:
        k += 1
        if base - k >= 0 and (base - k) not in s:
            s.add(base - k)
        if len(s) < 4:
            s.add(base + k)
    return tuple(str(v) for v in sorted(s))


def set_text(facts) -> str:
    return ui.fmt(facts)


def set_options(truth: frozenset[str], dom: tuple[str, ...], *extra: frozenset[str]) -> tuple[str, ...]:
    """A set of answer options: the truth plus plausible wrong sets (one member missing, one extra, empty, everything, and any given)."""
    t = frozenset(truth)
    cands = [t] + list(extra)
    if t:
        cands.append(frozenset(sorted(t, key=ui._natural)[1:]))
    miss = [d for d in dom if d not in t]
    if miss:
        cands.append(t | {miss[0]})
    cands += [frozenset(), frozenset(dom)]
    for d in dom:
        cands.append(frozenset({d}))
    out, seen = [], set()
    for c in cands:
        if c not in seen:
            seen.add(c)
            out.append(c)
        if len(out) >= 5 and t in seen:
            break
    return tuple(set_text(c) for c in out)


def index_choices_(program: ExecutionProgram, extra: int = 0) -> tuple[str, ...]:
    return tuple(str(n) for n in range(len(program) + extra))


def classes_options() -> tuple[str, ...]:
    from components.compiler_construction import cc_arc12_model as MD12
    return (MD12.SAFE, MD12.UNSAFE, MD12.NOT_APPLICABLE)


def output_choices_(correct, *extra: str) -> tuple[str, ...]:
    text = ", ".join(correct) if correct else ui.NOTHING_PRINTED
    return tuple(dict.fromkeys([text, ui.NOTHING_PRINTED, *extra]))


def yes_no(cond: bool) -> str:
    return YES if cond else NO


def instr_labels(p: ExecutionProgram, idx) -> tuple[str, ...]:
    return tuple(f"{i}: {p.instructions[i].text()}" for i in sorted(idx))


def all_instr_labels(p: ExecutionProgram, skip=("LABEL",)) -> tuple[str, ...]:
    return tuple(f"{i}: {x.text()}" for i, x in enumerate(p.instructions) if x.kind not in skip)


def acyclic_paths(p: ExecutionProgram, target: str) -> list[tuple[str, ...]]:
    """Every simple path from the entry block to `target` along the real CFG edges (used for 'one block, many paths')."""
    g = graph(p)
    out: list[tuple[str, ...]] = []

    def go(b: str, path: tuple[str, ...]) -> None:
        if b == target:
            out.append(path)
            return
        for s in g.succ(b):
            if s not in path:
                go(s, path + (s,))
    go(g.blocks[0], (g.blocks[0],))
    return out


def path_reaching(p: ExecutionProgram, path: tuple[str, ...], var: str) -> str | None:
    """The definition of `var` that supplies a read at the END of an explicit path of blocks: the last definition of it along the path (None if there is none)."""
    d, g = du(p), graph(p)
    last = None
    for b in path[:-1] if len(path) > 1 else ():
        for i in g.span(b):
            x = d.def_at(i)
            if x is not None and x.var == var:
                last = x.did
    return last


def var_of(p: ExecutionProgram, name: str) -> str:
    """The variable id of the (first) variable spelled `name`."""
    return next(v.vid for v in du(p).vars if v.name == name)


def defs_of_name(p: ExecutionProgram, name: str) -> tuple[str, ...]:
    d = du(p)
    return tuple(x.did for x in d.defs if d.var(x.var).name == name)


def block_with_instr(p: ExecutionProgram, kind: str, nth: int = 0) -> int:
    idx = [i for i, x in enumerate(p.instructions) if x.kind == kind]
    return idx[nth]


def block_after(p: ExecutionProgram, b: str, k: int = 1) -> str:
    return blocks(p)[blocks(p).index(b) + k]


# ------------------------------------------------------------------------------------------------ the learner's own earlier work
def solved_state(ctx: Ctx, stage: int, name: str) -> dict | None:
    s = ui.state(ctx.stage_inst(stage)).get(name)
    return s if isinstance(s, dict) and s.get("solved") else None


def need(ctx: Ctx, stages: tuple[int, ...]) -> bool:
    missing = [k for k in stages if not any(isinstance(v, dict) and v.get("solved") for v in ui.state(ctx.stage_inst(k)).values())]
    if missing:
        mid = ctx.mission.replace("CC-", "")
        st.info("Complete stage(s) " + ", ".join(f"{mid}.{k}" for k in missing) + " first - this stage works on what you built there.")
        return False
    return True


# ------------------------------------------------------------------------------------------------ Forge (optional, after the stage is solved)
SAVE_LABEL = "Save to the Compiler Forge"
INCIDENT_LABEL = "File the incident report in the Compiler Forge"


def record_verified(analysis_id: str, program: ExecutionProgram, result: MD.AnalysisResult, *, last: bool, decision: str | None = None) -> MD.Validation:
    """Store a VERIFIED analysis in the Forge (the program's source or IR text + a compact record) after the real validator has accepted it; idempotent by id. A result that does not validate is never stored."""
    from components.compiler_construction import cc_forge_state as forge
    v = A.validate(program, result)
    if not v.valid:
        return v
    rec = A.record_of(result)
    forge.set_analysis_model(MD.MODEL_VERSION, MD.ANALYSIS_VERSION)
    forge.record_analysis_kind(result.kind)
    forge.add_verified_analysis(analysis_id, program.source, list(program.texts()), rec, {"kind": result.kind, "steps": result.step_count, "status": result.status, "digest": result.digest()})
    forge.set_latest_analysis(result.kind, rec)
    if last:
        forge.set_last_verified_analysis(analysis_id, result.kind, rec, decision)
    return v


def save_to_forge(ctx: Ctx, *, principles: tuple[tuple[str, str], ...] = (), model: bool = False, verified: tuple[str, ExecutionProgram, MD.AnalysisResult] | None = None) -> None:
    """Optional, after the stage is solved: record what this mission confirmed in the persistent program-analysis contract (idempotent, compact)."""
    from components.compiler_construction import cc_forge_state as forge
    if not ui.is_done(ctx.inst, ctx.namespace):
        return
    if st.button(SAVE_LABEL, key=ctx.key("save")):
        if model:
            forge.set_analysis_model(MD.MODEL_VERSION, MD.ANALYSIS_VERSION)
        for pid, text in principles:
            forge.add_analysis_principle(pid, text)
        if verified is not None:
            record_verified(verified[0], verified[1], verified[2], last=False)
        ui.state(ctx.inst)["saved"] = True
    if ui.state(ctx.inst).get("saved"):
        st.caption("✓ Saved: this is now part of your Compiler Forge program-analysis contract.")


def incident_from_fault(ctx: Ctx, key: str, title: str, fb: FL.FaultBuild, fixes: tuple[str, ...], *, assumption: str, takeaway: str) -> None:
    """After the learner's repair is VERIFIED, optionally file one keyed incident whose evidence is the real faulty result and the real verification of the repair."""
    from components.compiler_construction import cc_forge_state as forge
    if not ui.is_done(ctx.inst, ctx.namespace) or not FL.repair_complete(fb, fixes):
        return
    fixed = FL.repaired_result(fb, fixes)
    div = fb.divergence
    if st.button(INCIDENT_LABEL, key=ctx.key("incident")):
        forge.record_incident_keyed(
            key, title, initial_assumption=assumption,
            observed_evidence=(f"Stage {ctx.mission.replace('CC-', '')}; {MD.KIND_NAMES[fb.kind]} on program {fb.truth.program_fp}; submitted facts {fb.faulty.digest()} against the equations' {fb.truth.digest()}; "
                               f"first divergence {div.block} {div.side} (missing {sorted(div.missing)}, extra {sorted(div.extra)})." if div else "no divergence"),
            diagnosis=f"{MD.INCIDENT_MEANING[fb.category]}. Evidence: {fb.wrong}. After the repair the analysis digest is {fixed.digest()} ({fixed.status}).",
            learning_takeaway=takeaway,
            details={"category": fb.category, "stage": ctx.mission, "fault": fb.fault, "analysis_kind": fb.kind, "program_fingerprint": fb.truth.program_fp, "cfg_fingerprint": fb.truth.cfg_fp,
                     "analysis_fingerprint": fb.truth.analysis_fp, "first_divergent_location": [div.block, div.side] if div else None, "repair": list(fixes), "repair_digest": fixed.digest(), "verified": True})
        ui.state(ctx.inst)["incident_filed"] = True
    if ui.state(ctx.inst).get("incident_filed") or forge.incident_id_for_key(key) is not None:
        st.caption(f"✓ Incident filed ({fb.category}) - it is in the canonical Incident Log.")


def show_session(ctx: Ctx, sess: ui.Session, *, name: str = "sess", map_: bool = True) -> None:
    """The conveyor (pending queue, last block, what changed) and the fact map with the facts exactly as the solver has them NOW."""
    V.worklist_conveyor(ctx.inst, sess, name=name + "_conv")
    if map_:
        V.program_fact_map(ctx.inst, sess.program, None, kind=sess.kind, facts=sess.facts(), current=sess.last.block if sess.last else None, caption=f"{MD.KIND_NAMES[sess.kind]} · {sess.status}", name=name + "_map")
