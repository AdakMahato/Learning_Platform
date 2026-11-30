"""Shared scaffolding for Arc 12's eight mission components (same contract as Arcs 7-11).

`component(namespace, modes)` turns a `{mode: function(ctx)}` table into the `(render, is_complete)` pair the visualization registry expects. The helpers derive every option and every
answer key from the REAL optimizer, the Arc 9 validator and the Arc 11 machine: a stage never authors a classification, a cost, a rewrite or a verdict.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

import streamlit as st

from components.compiler_construction import cc_arc9_ir_model as ir
from components.compiler_construction import cc_arc11_machine as M
from components.compiler_construction import cc_arc12_faults as FL
from components.compiler_construction import cc_arc12_fixtures as F
from components.compiler_construction import cc_arc12_model as MD
from components.compiler_construction import cc_arc12_optimizer as O
from components.compiler_construction import cc_arc12_rules as R
from components.compiler_construction import cc_arc12_ui as ui
from components.compiler_construction import cc_arc11_model as MD11
from components.compiler_construction.cc_arc11_model import ExecutionProgram, value_text

SCOPE_NOTE = ("The optimizer works on the course's abstract ForgeIR and ForgeMachine. Its costs are abstract (ForgeIR instructions and ForgeMachine steps), not the speed of a real processor, and "
              "'behavior preserved' means preserved under the observable-behavior contract used by this course - not a proof that the compiler is correct.")
YES, NO = "yes", "no"


@dataclass
class Ctx:
    inst: str
    config: dict[str, Any]
    namespace: str

    def prog(self, pid: str) -> ExecutionProgram:
        return F.ir_example(pid) if pid in F.IR_EXAMPLES else F.program_of(pid)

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


def vt(v) -> str:
    return value_text(v)


def instr_choices(program: ExecutionProgram) -> tuple[str, ...]:
    return tuple(dict.fromkeys(i.text() for i in program.instructions))


def index_choices(program: ExecutionProgram, extra: int = 0) -> tuple[str, ...]:
    return tuple(str(n) for n in range(len(program) + extra))


def rule_names(rules=MD.RULES) -> tuple[str, ...]:
    return tuple(MD.RULE_NAMES[r] for r in rules)


def rname(rule: str) -> str:
    return MD.RULE_NAMES[rule]


def classes() -> tuple[str, ...]:
    return MD.CLASSIFICATIONS


def verdicts() -> tuple[str, ...]:
    return MD.VERDICTS


def status_options() -> tuple[str, ...]:
    return tuple(MD11.STATUS_TEXT[x] for x in MD11.STATUSES)


def status_word(status: str) -> str:
    return MD11.STATUS_TEXT[status]


def out_text(out) -> str:
    return ", ".join(out) if out else ui.NOTHING


def output_choices(correct: tuple[str, ...], *extra: str) -> tuple[str, ...]:
    return tuple(dict.fromkeys([out_text(correct), ui.NOTHING, *extra]))


# ------------------------------------------------------------------------------------------------ real candidates
def safe_matches(program: ExecutionProgram, rule: str) -> list[MD.Check]:
    return [c for c in R.find(program, (rule,)) if c.classification == MD.SAFE]


def candidate_of(program: ExecutionProgram, rule: str, nth: int = 0, *, classification: str = MD.SAFE) -> O.Candidate:
    """The rewrite the `nth` match of `rule` (with the given classification) would make, built by the production optimizer."""
    c = [x for x in R.find(program, (rule,)) if x.classification == classification][nth]
    return O.candidate(program, rule, c.match.index, c.match.aux)


def evaluated(program: ExecutionProgram, rule: str, nth: int = 0, *, classification: str = MD.SAFE) -> tuple[O.Candidate, O.OptimizationResult]:
    cand = candidate_of(program, rule, nth, classification=classification)
    return cand, O.evaluate_candidate(cand)


def region_texts(program: ExecutionProgram, check: MD.Check) -> tuple[str, ...]:
    """The instructions a fold replaces: the operand CONSTs and the operation itself."""
    idx = sorted(set(R.operand_defs(program, check.match.index)) | {check.match.index})
    return tuple(program.instructions[i].text() for i in idx)


def pre_holds(check: MD.Check, pid: str) -> str:
    return YES if check.holds(pid) else NO


def static_after(program: ExecutionProgram, rule: str, nth: int = 0) -> int:
    return len(candidate_of(program, rule, nth).program)


# ------------------------------------------------------------------------------------------------ the learner's own earlier work
def solved_state(ctx: Ctx, stage: int, name: str) -> dict | None:
    s = ui.state(ctx.stage_inst(stage)).get(name)
    return s if isinstance(s, dict) and s.get("solved") else None


def need(ctx: Ctx, stages: tuple[int, ...]) -> bool:
    """True when every named earlier stage of THIS mission was solved (any of its tasks marked solved); otherwise tell the learner what to finish first."""
    missing = [k for k in stages if not any(isinstance(v, dict) and v.get("solved") for v in ui.state(ctx.stage_inst(k)).values())]
    if missing:
        mid = ctx.mission.replace("CC-", "")
        st.info("Complete stage(s) " + ", ".join(f"{mid}.{k}" for k in missing) + " first - this stage works on what you built there.")
        return False
    return True


def learner_workbench(ctx: Ctx, stage: int, name: str, baseline: ExecutionProgram) -> ui.WBSession | None:
    s = solved_state(ctx, stage, name)
    return ui.fold_workbench(baseline, s["actions"]) if s else None


def learner_edit(ctx: Ctx, stage: int, name: str) -> ExecutionProgram | None:
    s = solved_state(ctx, stage, name)
    return s["versions"][-1] if s and len(s.get("versions", [])) > 1 else None


# ------------------------------------------------------------------------------------------------ Forge (optional, after the stage is solved)
SAVE_LABEL = "Save to the Compiler Forge"
INCIDENT_LABEL = "File the incident report in the Compiler Forge"


def save_to_forge(ctx: Ctx, *, principles: tuple[tuple[str, str], ...] = (), model: bool = False, rules: tuple[str, ...] = (), verified: tuple[str, ProgramPair] | None = None) -> None:
    """Optional, after the stage is solved: record what this mission confirmed in the persistent optimization contract (idempotent, compact)."""
    from components.compiler_construction import cc_forge_state as forge
    if not ui.is_done(ctx.inst, ctx.namespace):
        return
    if st.button(SAVE_LABEL, key=ctx.key("save")):
        if model:
            forge.set_optimization_model(MD.MODEL_VERSION, MD.OPTIMIZER_VERSION)
        for pid, text in principles:
            forge.add_optimization_principle(pid, text)
        for r in rules:
            forge.record_applied_rule(r)
        if verified is not None:
            record_verified(verified[0], verified[1].baseline, verified[1].candidate, last=False)
        ui.state(ctx.inst)["saved"] = True
    if ui.state(ctx.inst).get("saved"):
        st.caption("✓ Saved: this is now part of your Compiler Forge optimization contract.")


@dataclass(frozen=True)
class ProgramPair:
    baseline: ExecutionProgram
    candidate: ExecutionProgram


def record_verified(opt_id: str, baseline: ExecutionProgram, candidate: ExecutionProgram, *, last: bool, rule: str | None = None) -> O.OptimizationResult:
    """Store a VERIFIED optimization in the Forge (source, candidate text, compact record) after the real comparison has judged it; idempotent by id."""
    from components.compiler_construction import cc_forge_state as forge
    res = O.evaluate(baseline, candidate, None)
    rec = O.record_of(res)
    forge.set_optimization_model(MD.MODEL_VERSION, MD.OPTIMIZER_VERSION)
    forge.add_verified_optimization(opt_id, baseline.source or "", {"lines": list(candidate.texts()), "scopes": list(candidate.scope_of_instr)}, rec, O.compact_summary(res))
    if last:
        forge.set_last_optimization(opt_id, res.verdict, rec, {"static": res.baseline_cost.static, "dynamic": res.baseline_cost.dynamic}, {"static": res.candidate_cost.static, "dynamic": res.candidate_cost.dynamic}, res.behavior_status)
    if rule:
        forge.record_applied_rule(rule)
    return res


def incident_from_injection(ctx: Ctx, key: str, title: str, inj: FL.Injection, *, repaired: ExecutionProgram | None, assumption: str, takeaway: str) -> None:
    """After the learner's repair is VERIFIED, optionally file one keyed incident whose evidence is the real failing candidate and the real verification of the repair."""
    from components.compiler_construction import cc_forge_state as forge
    if repaired is None or not ui.is_done(ctx.inst, ctx.namespace):
        return
    res = FL.injection_result(inj)
    fixed = O.evaluate(inj.baseline, repaired, None)
    if st.button(INCIDENT_LABEL, key=ctx.key("incident")):
        forge.record_incident_keyed(
            key, title, initial_assumption=assumption,
            observed_evidence=(f"Stage {ctx.mission.replace('CC-', '')}; the optimizer claimed {inj.rule_id} at instruction {inj.index}. Candidate fingerprint {res.candidate_ir}, baseline {res.baseline_ir}; "
                               f"verdict {res.verdict}; baseline output {list(res.equivalence.baseline.output)}, candidate output {list(res.equivalence.candidate.output)}."),
            diagnosis=f"{MD.INCIDENT_MEANING[inj.category]}. Evidence: {inj.wrong}. After the repair the verdict is {fixed.verdict} (behavior {fixed.behavior_status}).",
            learning_takeaway=takeaway,
            details={"category": inj.category, "stage": ctx.mission, "rule": inj.rule_id, "location": inj.index, "baseline_fingerprint": res.baseline_ir, "candidate_fingerprint": res.candidate_ir,
                     "first_divergent_step": res.equivalence.first_divergent_step, "static_cost": [res.baseline_cost.static, res.candidate_cost.static], "verdict": res.verdict,
                     "repair_verdict": fixed.verdict, "repair_fingerprint": fixed.candidate_ir, "verified": fixed.behavior_status == MD.EQUIVALENT})
        ui.state(ctx.inst)["incident_filed"] = True
    if ui.state(ctx.inst).get("incident_filed") or forge.incident_id_for_key(key) is not None:
        st.caption(f"✓ Incident filed ({inj.category}) - it is in the canonical Incident Log.")


def show_machine(sess, *, compact: bool = True) -> None:
    st.caption(f"Output so far: {list(sess.state.output_text())} · status {sess.state.status}")
