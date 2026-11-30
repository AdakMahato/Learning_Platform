"""Shared scaffolding for Arc 10's eight mission components (same contract as Arcs 7-9).

`component(namespace, modes)` turns a `{mode: function(ctx)}` table into the `(render, is_complete)` pair the visualization registry expects. The helpers derive
every option and every answer key from a REAL `RuntimeProgram`: a stage never authors a location, a state, a lifetime or a value.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

import streamlit as st

from components.compiler_construction import cc_arc10_fixtures as F
from components.compiler_construction import cc_arc10_profile as RP
from components.compiler_construction import cc_arc10_trace as T
from components.compiler_construction import cc_arc10_ui as ui
from components.compiler_construction.cc_arc10_model import state_at


@dataclass
class Ctx:
    inst: str
    config: dict[str, Any]
    namespace: str

    def rt(self, pid: str) -> RP.RuntimeProgram:
        return RP.build_runtime(F.source_of(pid) if pid in F.PROGRAMS else pid)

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


def loc_options(rt: RP.RuntimeProgram, kind: str | None = None, extra: int = 1) -> tuple[str, ...]:
    """Location texts of the canonical map (optionally only slots or only temporary cells) plus `extra` unused cells of that kind as plausible distractors."""
    out = []
    for k in ((kind,) if kind else ("slot", "temp")):
        used = sorted({o.location.index for o in rt.canonical_map.objects if o.location.kind == k})
        top = (max(used) + 1) if used else 0
        out += [f"F0.{k}{i}" for i in used] + [f"F0.{k}{top + j}" for j in range(extra)]
    return tuple(out)


def sym_name(rt: RP.RuntimeProgram, sid: str) -> str:
    return rt.input.symbol(sid).name


def sym_label(rt: RP.RuntimeProgram, sid: str) -> str:
    s = rt.input.symbol(sid)
    return f"{sid} `{s.name}` ({s.type}, {s.scope_id})"


def where(rt: RP.RuntimeProgram, owner: str) -> str:
    return rt.canonical_map.by_owner(owner).location.text


def value_text(v) -> str:
    return "(no value yet)" if v is None else "true" if v is True else "false" if v is False else str(v)


def value_before(rt: RP.RuntimeProgram, owner: str, step: int):
    return T.values_before(rt.trace, step).get(where(rt, owner))


def state_text(rt: RP.RuntimeProgram, owner: str, step: int) -> str:
    return state_at(rt.canonical_lifetimes.of(owner), step)


def step_of_pc(rt: RP.RuntimeProgram, pc: int) -> int:
    return rt.input.pcs.index(pc)


def pc_of(rt: RP.RuntimeProgram, kind: str, owner: str, nth: int = 0) -> int:
    """Instruction index of the nth READ / WRITE of a symbol."""
    hits = [a.index for a in rt.accesses if a.kind == kind and a.symbol == owner]
    return hits[nth]


STATE_OPTIONS = ("UNALLOCATED", "ALLOCATED_UNINITIALIZED", "ACTIVE", "INACTIVE")


# ------------------------------------------------------------------------------------------------ incidents (evidence from the learner's REAL repair)
INCIDENT_LABEL = "File the incident report in the Compiler Forge"
CATEGORIES = ("STORAGE_MAPPING_ERROR", "SLOT_COLLISION", "UNINITIALIZED_ACCESS", "INACTIVE_ACCESS", "LIFETIME_ERROR", "SHADOWING_STORAGE_ERROR", "TEMP_STORAGE_ERROR",
              "FRAME_LAYOUT_ERROR", "REGION_CLASSIFICATION_ERROR", "CAPSTONE_RUNTIME_REVIEW")


def incident_from_log(ctx: Ctx, key: str, title: str, category: str, repair_name: str, *, source: str, construct: str, invariant: str, assumption: str, takeaway: str,
                      owner: str = "", location: str = "") -> None:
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
            observed_evidence=f"Stage {ctx.mission}; construct `{construct}`; {owner or 'storage'} {('at ' + location) if location else ''}. Before the repair the validator reported {rec['before'] or 'no issue'}; status {rec['status_before']}.",
            diagnosis=f"Invariant violated: {invariant}. Repair applied: {rec['edit']}. After the repair the validator reported {rec['after'] or 'no issue'}; status {rec['status_after']} (verified: {rec['verified']}).",
            learning_takeaway=takeaway,
            details={"category": category, "stage": ctx.mission, "source": source, "construct": construct, "owner": owner, "location": location, "invariant": invariant, "repair": rec["edit"],
                     "before": {"issues": rec["before"], "status": rec["status_before"], "around": rec["evidence"]["before_text"]},
                     "after": {"issues": rec["after"], "status": rec["status_after"], "around": rec["evidence"]["after_text"]}, "verified": bool(rec["verified"])})
        ui.state(ctx.inst)["incident_filed"] = True
    if ui.state(ctx.inst).get("incident_filed") or forge.incident_id_for_key(key) is not None:
        st.caption(f"✓ Incident filed ({category}) - it is in the canonical Incident Log.")


SAVE_LABEL = "Save to the Compiler Forge"


def save_to_forge(ctx: Ctx, *, principles: tuple[tuple[str, str], ...] = (), policies: dict | None = None, model: bool = False, example: tuple[str, str] | None = None,
                  frame_model: dict | None = None, regions: list[str] | None = None) -> None:
    """Optional, after the stage is solved: record what this mission confirmed in the persistent Forge contract (idempotent, compact)."""
    from components.compiler_construction import cc_forge_state as forge
    if not ui.is_done(ctx.inst, ctx.namespace):
        return
    if st.button(SAVE_LABEL, key=ctx.key("save")):
        if model:
            forge.set_runtime_model("ForgeRuntime V1 (program frame F0, abstract cells)", ["STACK"])
        for pid, text in principles:
            forge.add_runtime_principle(pid, text)
        if policies:
            forge.set_runtime_policies(**policies)
        if frame_model is not None:
            forge.set_frame_model(frame_model)
        if regions is not None:
            forge.set_runtime_model("ForgeRuntime V1 (program frame F0, abstract cells)", regions)
        if example is not None:
            rt = RP.build_runtime(example[1])
            forge.add_verified_storage_map(example[0], example[1], RP.compact_summary(rt))
        ui.state(ctx.inst)["saved"] = True
    if ui.state(ctx.inst).get("saved"):
        st.caption("✓ Saved: this is now part of your Compiler Forge runtime storage contract.")
