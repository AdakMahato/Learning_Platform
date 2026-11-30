"""Shared scaffolding for Arc 9's eight mission components (same contract as Arcs 7 and 8).

`component(namespace, modes)` turns a `{mode: function(ctx)}` table into the `(render, is_complete)` pair the visualization
registry expects. The helpers derive every option and every answer key from a REAL `IRProgram`: a stage never authors an
instruction, a temporary, a block or an edge.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

import streamlit as st

from components.compiler_construction import cc_arc9_cfg_model as cfgm
from components.compiler_construction import cc_arc9_faults as faults
from components.compiler_construction import cc_arc9_fixtures as F
from components.compiler_construction import cc_arc9_ir_model as ir
from components.compiler_construction import cc_arc9_profile as P
from components.compiler_construction import cc_arc9_ui as ui


@dataclass
class Ctx:
    inst: str
    config: dict[str, Any]
    namespace: str

    def prog(self, pid_or_source: str) -> P.IRProgram:
        return P.build_program(F.source_of(pid_or_source) if pid_or_source in F.PROGRAMS else pid_or_source)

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


# ------------------------------------------------------------------------------------------------ helpers
def numeric_options(*values: int) -> tuple[str, ...]:
    s = {int(v) for v in values}
    base = max(s) if s else 1
    k = 0
    while len(s) < 4:
        k += 1
        s.add(max(0, base - k) if (base - k) not in s else base + k)
        if len(s) < 4:
            s.add(base + k)
    return tuple(str(v) for v in sorted(s))


def instr_label(unit: ir.IRUnit, n: int) -> str:
    return f"{n}: {unit.instructions[n].text()}"


def instr_options(unit: ir.IRUnit) -> tuple[str, ...]:
    return tuple(instr_label(unit, n) for n in range(len(unit)))


def slice_of(unit: ir.IRUnit, a: int, b: int) -> list[ir.Instr]:
    return list(unit.instructions[a:b])


def english(ins: ir.Instr) -> str:
    """A plain-English phrase for what one instruction does (used where a stage asks about operations, not syntax)."""
    k = ins.kind
    if k == ir.CONST:
        return f"put the value {ins.a.text()} into a temporary"
    if k == ir.READ:
        return f"read the symbol {ins.a.text()} into a temporary"
    if k == ir.WRITE:
        return f"store a temporary into the symbol {ins.a.text()}"
    if k == ir.BIN:
        return f"compute `{ins.op}` of two temporaries"
    if k == ir.UN:
        return f"compute `{ins.op}` of one temporary"
    if k == ir.PRINT:
        return "print a temporary"
    if k == ir.LABEL:
        return f"mark the position {ins.a.text()}"
    if k == ir.JUMP:
        return f"jump to {ins.a.text()}"
    return "branch on a temporary to one of two labels"


# ------------------------------------------------------------------------------------------------ standard task wrappers
def builder(ctx: Ctx, name: str, pid: str, index: int, *, extra_temps: int = 0, extra_labels: tuple[str, ...] = ()) -> bool:
    """Build ONE instruction: the instruction at `index` of the canonical lowering of `pid`."""
    p = ctx.prog(pid)
    opts = ui.options_for(p.unit, extra_temps=extra_temps, extra_labels=extra_labels)
    return ui.instruction_builder_task(ctx.inst, name, p.unit.instructions[index], opts)


def sequence(ctx: Ctx, name: str, pid: str, start: int = 0, end: int | None = None, *, exact: bool = False, title: str = "Your instruction sequence") -> bool:
    """Build the canonical lowering (or a slice of it) of `pid` instruction by instruction."""
    p = ctx.prog(pid)
    end = len(p.unit) if end is None else end
    opts = ui.options_for(p.unit)
    return ui.sequence_builder_task(ctx.inst, name, slice_of(p.unit, start, end), opts, exact_names=exact, title=title)


def repair(ctx: Ctx, name: str, pid_or_source: str, broken: ir.IRUnit, faulty_index: int, invariant: str, *, show_source: bool = True) -> bool:
    src = F.source_of(pid_or_source) if pid_or_source in F.PROGRAMS else pid_or_source
    if show_source:
        ui.show_source(src)
    opts = ui.options_for(P.build_program(src).unit, extra_temps=2)
    solved, _ = ui.ir_repair_task(ctx.inst, name, src, broken, faulty_index, invariant, opts)
    return solved


def explore(ctx: Ctx, title: str, fn, *args, **kwargs) -> None:
    """Show one of the signature visuals as an optional, NON-gating exploration once a stage is solved."""
    if ui.is_done(ctx.inst, ctx.namespace):
        with st.expander(f"🔭 Explore: {title}"):
            fn(ctx.inst, *args, **kwargs)


# ------------------------------------------------------------------------------------------------ incidents (evidence comes from the learner's REAL repair)
INCIDENT_LABEL = "File the incident report in the Compiler Forge"
CATEGORIES = ("IR_RULE_ERROR", "TEMPORARY_ERROR", "OPERAND_ERROR", "CONTROL_FLOW_ERROR", "CFG_ERROR", "SEMANTIC_DRIFT", "VALIDATION_ERROR", "CAPSTONE_IR_REVIEW")


def incident_from_repair(ctx: Ctx, key: str, title: str, category: str, repair_name: str, *, source: str, construct: str, invariant: str, assumption: str, takeaway: str) -> None:
    """After the learner's repair is VERIFIED, optionally file one keyed incident whose evidence is the learner's own repair log."""
    from components.compiler_construction import cc_forge_state as forge
    log = ui.state(ctx.inst).get(repair_name, {}).get("log", [])
    if not log or not ui.state(ctx.inst).get(repair_name, {}).get("solved"):
        return
    rec = next((r for r in reversed(log) if r["verified"]), log[-1])
    if st.button(INCIDENT_LABEL, key=ctx.key("incident")):
        forge.record_incident_keyed(
            key, title, initial_assumption=assumption,
            observed_evidence=f"Stage {ctx.mission}; construct `{construct}`. Before the repair the validator reported {rec['before'] or 'no structural issue'} and the pipeline status was {rec['status_before']}.",
            diagnosis=f"Invariant violated: {invariant}. Repair applied: {rec['edit']}. After the repair the validator reported {rec['after'] or 'no issue'} and the status was {rec['status_after']} (verified: {rec['verified']}).",
            learning_takeaway=takeaway,
            details={"category": category, "stage": ctx.mission, "source": source, "construct": construct, "invariant": invariant, "repair": rec["edit"],
                     "before": {"issues": rec["before"], "status": rec["status_before"], "around": rec["evidence"]["before_text"]},
                     "after": {"issues": rec["after"], "status": rec["status_after"], "around": rec["evidence"]["after_text"]}, "verified": bool(rec["verified"])})
        ui.state(ctx.inst)["incident_filed"] = True
    if ui.state(ctx.inst).get("incident_filed") or forge.incident_id_for_key(key) is not None:
        st.caption(f"✓ Incident filed ({category}) - it is in the canonical Incident Log.")


# ------------------------------------------------------------------------------------------------ seeded faults used by the repair stages
def seeded(pid: str, fault: faults.Fault) -> ir.IRUnit:
    return faults.inject(P.build_program(F.source_of(pid)).unit, fault)


def edited(pid: str, edit: faults.Edit) -> ir.IRUnit:
    return faults.apply_edit(P.build_program(F.source_of(pid)).unit, edit)


# ------------------------------------------------------------------------------------------------ persistence of what a mission confirmed
SAVE_LABEL = "Save to the Compiler Forge"


def save_to_forge(ctx: Ctx, *, principles: tuple[tuple[str, str], ...] = (), policies: dict | None = None, version: bool = False,
                  example: tuple[str, str] | None = None) -> None:
    """Optional, after the stage is solved: record what this mission confirmed in the persistent Forge contract (idempotent, compact)."""
    from components.compiler_construction import cc_forge_state as forge
    if not ui.is_done(ctx.inst, ctx.namespace):
        return
    if st.button(SAVE_LABEL, key=ctx.key("save")):
        if version:
            forge.set_ir_version(ir.IR_VERSION, list(ir.KINDS))
        for pid, text in principles:
            forge.add_ir_principle(pid, text)
        if policies:
            forge.set_ir_policies(**policies)
        if example is not None:
            pr = P.build_program(example[1])
            forge.add_ir_verified_example(example[0], example[1], P.compact_summary(pr))
        ui.state(ctx.inst)["saved"] = True
    if ui.state(ctx.inst).get("saved"):
        st.caption("✓ Saved: this is now part of your Compiler Forge IR contract.")
