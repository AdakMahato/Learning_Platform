"""Shared scaffolding for Arc 11's eight mission components (same contract as Arcs 7-10).

`component(namespace, modes)` turns a `{mode: function(ctx)}` table into the `(render, is_complete)` pair the visualization registry expects. The helpers derive every
option and every answer key from a REAL ForgeMachine run: a stage never authors a state, a pc, a value or an outcome.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

import streamlit as st

from components.compiler_construction import cc_arc11_fixtures as F
from components.compiler_construction import cc_arc11_machine as M
from components.compiler_construction import cc_arc11_model as MD
from components.compiler_construction import cc_arc11_profile as P11
from components.compiler_construction import cc_arc11_program as PR
from components.compiler_construction import cc_arc11_ui as ui
from components.compiler_construction.cc_arc11_model import value_text

SCOPE_NOTE = ("The ForgeMachine is an ABSTRACT execution model used to understand compiler-generated instructions. It is NOT a real CPU: no registers, no pipeline, no cache, "
              "no timing, no physical addresses and no instruction encoding.")


@dataclass
class Ctx:
    inst: str
    config: dict[str, Any]
    namespace: str

    def prog(self, pid: str) -> MD.ExecutionProgram:
        return F.ir_program_with_cells(pid) if pid in F.IR_PROGRAMS else F.program_of(pid)

    def analysis(self, pid: str, max_steps: int | None = None) -> P11.ExecutionAnalysis:
        return P11.analyze_program(self.prog(pid), MD.ExecutionPolicy(max_steps) if max_steps else M.DEFAULT_POLICY)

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
        """Instance id of interactive stage `k` (1-based) of THIS mission (for capstone work that builds on earlier stages)."""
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


def pc_choices(program: MD.ExecutionProgram, extra: int = 1) -> tuple[str, ...]:
    return tuple(str(n) for n in range(len(program) + extra))


def instr_choices(program: MD.ExecutionProgram) -> tuple[str, ...]:
    return tuple(dict.fromkeys(i.text() for i in program.instructions))


def step_choices(run: M.RunResult) -> tuple[str, ...]:
    return tuple(f"step {e.step}: {e.instruction}" for e in run.events)


def step_label(e: MD.TraceEvent) -> str:
    return f"step {e.step}: {e.instruction}"


def run_to(program: MD.ExecutionProgram, steps: int) -> M.RunResult:
    return M.run(program, None, M.DEFAULT_POLICY, max_new_steps=steps)


def first_event(run: M.RunResult, kind: str, nth: int = 0) -> MD.TraceEvent:
    return [e for e in run.events if e.kind == kind][nth]


def state_text(s: MD.MachineState) -> str:
    return f"pc {s.pc}, {MD.STATUS_TEXT[s.status]}, storage {dict(s.storage)}, temps {dict(s.temps)}, output {list(s.output_text())}"


def fields_changed(before: MD.MachineState, after: MD.MachineState) -> tuple[str, ...]:
    return tuple(M.diff(before, after))


def field_options(*states: MD.MachineState) -> tuple[str, ...]:
    """Every machine field that could have changed between the given states (the union of their storage locations and temporaries, plus the fixed fields)."""
    names = ["pc", "status", "step_count", "output"]
    for s in states:
        names += [f"storage {k}" for k, _ in s.storage] + [f"temp {k}" for k, _ in s.temps]
    return tuple(dict.fromkeys(names))


def kind_effects(kind: str) -> dict[str, str]:
    """What a ForgeIR instruction kind does, measured on REAL executed events of the teaching programs: writes a temporary? writes storage? appends output? how does the pc move?"""
    best = None
    for pid in ("calc", "branch_then", "not", "two_prints", "shadow", "diamond", "jump_over"):
        run = M.execute(F.ir_program_with_cells(pid) if pid in F.IR_PROGRAMS else F.program_of(pid))
        evs = [e for e in run.events if e.kind == kind and e.fault is None]
        if evs:
            best = evs[0]
            break
    if best is None:
        return {}
    pcmove = "pc = target" if best.kind == "JUMP" else "pc = one of two targets" if best.kind == "CJUMP" else "pc + 1"
    return {"temp": "yes" if any(w.space == "temp" for w in best.writes) else "no", "storage": "yes" if any(w.space == "storage" for w in best.writes) else "no",
            "output": "yes" if best.output else "no", "pc": pcmove, "fault": "yes" if MD.INSTRUCTION_EFFECTS[kind]["faults"] != "none" else "no"}


# ------------------------------------------------------------------------------------------------ Forge (optional, after the stage is solved)
SAVE_LABEL = "Save to the Compiler Forge"
INCIDENT_LABEL = "File the incident report in the Compiler Forge"


def save_to_forge(ctx: Ctx, *, principles: tuple[tuple[str, str], ...] = (), model: bool = False, verified: tuple[str, str] | None = None) -> None:
    """Optional, after the stage is solved: record what this mission confirmed in the persistent execution contract (idempotent, compact)."""
    from components.compiler_construction import cc_forge_state as forge
    if not ui.is_done(ctx.inst, ctx.namespace):
        return
    if st.button(SAVE_LABEL, key=ctx.key("save")):
        if model:
            forge.set_execution_model(MD.MACHINE_VERSION, MD.SEMANTICS_VERSION, f"max_steps {MD.DEFAULT_MAX_STEPS}")
        for pid, text in principles:
            forge.add_execution_principle(pid, text)
        if verified is not None:
            an = P11.analyze(verified[1])
            if an is not None:
                forge.add_verified_execution(verified[0], verified[1], P11.compact_summary(an))
        ui.state(ctx.inst)["saved"] = True
    if ui.state(ctx.inst).get("saved"):
        st.caption("✓ Saved: this is now part of your Compiler Forge execution contract.")


def incident_from_log(ctx: Ctx, key: str, title: str, category: str, repair_name: str, *, source: str, construct: str, invariant: str, assumption: str, takeaway: str) -> None:
    """After the learner's repair is VERIFIED, optionally file one keyed incident whose evidence is the learner's own repair log."""
    from components.compiler_construction import cc_forge_state as forge
    rec_state = ui.state(ctx.inst).get(repair_name, {})
    log = rec_state.get("log", [])
    if not log or not rec_state.get("solved"):
        return
    rec = next((r for r in reversed(log) if r["verified"]), log[-1])
    if st.button(INCIDENT_LABEL, key=ctx.key("incident")):
        forge.record_incident_keyed(
            key, title, initial_assumption=assumption,
            observed_evidence=f"Stage {ctx.mission}; construct `{construct}`. Before the repair the machine reported {rec['before']} (status {rec['status_before']}).",
            diagnosis=f"Invariant violated: {invariant}. Repair applied: {rec['edit']}. After the repair the machine reported {rec['after']} (status {rec['status_after']}, verified: {rec['verified']}).",
            learning_takeaway=takeaway,
            details={"category": category, "stage": ctx.mission, "source": source, "construct": construct, "invariant": invariant, "repair": rec["edit"],
                     "before": {"result": rec["before"], "status": rec["status_before"], "around": rec["evidence"]["before_text"]},
                     "after": {"result": rec["after"], "status": rec["status_after"], "around": rec["evidence"]["after_text"], "output": rec.get("output_after", [])}, "verified": bool(rec["verified"])})
        ui.state(ctx.inst)["incident_filed"] = True
    if ui.state(ctx.inst).get("incident_filed") or forge.incident_id_for_key(key) is not None:
        st.caption(f"✓ Incident filed ({category}) - it is in the canonical Incident Log.")


def session_run(sess: ui.Session) -> M.RunResult:
    """The learner's machine session as a RunResult (events and every state), so the visuals can show exactly what the learner's own actions produced."""
    return M.RunResult(sess.program, sess.policy, sess.states[0], sess.events, sess.states)


def show_machine(ctx: Ctx, sess: ui.Session, *, rail: bool = True, panel: bool = True) -> None:
    from components.compiler_construction import cc_arc11_visuals as V
    if panel:
        V.machine_state_panel(ctx.inst, sess.program, sess.state, name="msp")
    if rail:
        V.pc_rail(ctx.inst, sess.program, sess.state, session_run(sess), name="rail")


def incident_from_run(ctx: Ctx, key: str, title: str, run: M.RunResult, *, source: str, construct: str, assumption: str, takeaway: str) -> None:
    """Optionally file one keyed incident whose evidence is a real FAULTED run's structured fault record (category, step, pc, instruction, preserved prefix)."""
    from components.compiler_construction import cc_forge_state as forge
    f = run.final.fault
    if f is None or not ui.is_done(ctx.inst, ctx.namespace):
        return
    if st.button(INCIDENT_LABEL, key=ctx.key("incident")):
        forge.record_incident_keyed(
            key, title, initial_assumption=assumption,
            observed_evidence=f"Stage {ctx.mission}; construct `{construct}`. The machine ended FAULTED: {f.code} at step {f.step} (pc {f.pc}, instruction {f.instruction or 'none'}); {f.step} completed step(s) were preserved.",
            diagnosis=f"Rule broken: {f.invariant}. {f.message}", learning_takeaway=takeaway,
            details={"category": f.code, "stage": ctx.mission, "source": source, "construct": construct, "step": f.step, "pc": f.pc, "instruction": f.instruction, "invariant": f.invariant,
                     "preserved_steps": f.step, "verified": True})
        ui.state(ctx.inst)["incident_filed"] = True
    if ui.state(ctx.inst).get("incident_filed") or forge.incident_id_for_key(key) is not None:
        st.caption(f"✓ Incident filed ({f.code}) - it is in the canonical Incident Log.")
