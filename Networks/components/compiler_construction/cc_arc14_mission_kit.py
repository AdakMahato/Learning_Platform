"""Shared scaffolding for Arc 14's eight mission components (same contract as Arcs 7-13).

`component(namespace, modes)` turns a `{mode: function(ctx)}` table into the `(render, is_complete)` pair the visualization registry expects. The helpers derive every option and every answer key from the REAL
backend (the ISA tables, the ForgeCPU machine, the code generator and its policies, the register allocator and the Arc 13 liveness behind it, the equivalence check, the artifact chain and the six rescue cases): a
stage never authors a fact, a listing, a count or a verdict. Conceptual yes/no items are hand-stated and are marked as such by the audits.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, replace
from functools import lru_cache
from typing import Any, Callable

import streamlit as st

from components.compiler_construction import cc_arc14_cases as CS
from components.compiler_construction import cc_arc14_codegen as CG
from components.compiler_construction import cc_arc14_equivalence as EQ
from components.compiler_construction import cc_arc14_fixtures as FX
from components.compiler_construction import cc_arc14_isa as ISA
from components.compiler_construction import cc_arc14_machine as MC
from components.compiler_construction import cc_arc14_pipeline as PL
from components.compiler_construction import cc_arc14_regalloc as RA
from components.compiler_construction import cc_arc14_ui as ui
from components.compiler_construction import cc_arc14_visuals as V
from components.compiler_construction.cc_arc11_model import ExecutionProgram

SCOPE_NOTE = ("ForgeCPU is a teaching architecture: registers, memory, a program counter and a branch - the parts a backend must reason about, not the parts of a real processor. "
              "The backend here translates the course's ForgeIR; its correctness claim is observable equivalence, not speed.")
YES, NO = "yes", "no"


@dataclass
class Ctx:
    inst: str
    config: dict[str, Any]
    namespace: str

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


# ------------------------------------------------------------------------------------------------ the real backend (always)
def prog(pid: str) -> ExecutionProgram:
    return FX.program_of(pid)


@lru_cache(maxsize=None)
def art(pid: str, allocation: str = CG.REGISTERS, shape: str = CG.BRANCH_FALSE, registers: int = ISA.NUM_REGISTERS, optimize: bool | None = None) -> PL.Artifacts:
    opt = FX.optimize_for(pid) if optimize is None else optimize
    return PL.build(FX.program_of(pid), CG.BackendPolicy(allocation=allocation, branch_shape=shape, num_registers=registers), optimize=opt)


def gen(pid: str, **kw) -> CG.Generated:
    return art(pid, **kw).gen


def asm_lines(g: CG.Generated) -> tuple[str, ...]:
    return tuple(it.text() for it in g.items)


def instrs(g: CG.Generated) -> tuple[ISA.Instr, ...]:
    return tuple(it for it in g.items if isinstance(it, ISA.Instr))


def run_of(items, **kw) -> MC.Run:
    return MC.execute(list(items), **kw)


def out_text(run: MC.Run) -> str:
    o = run.final.output_text()
    return ", ".join(o) if o else ui.NOTHING_PRINTED


def parse(*lines: str) -> list:
    return [ISA.parse_line(x) for x in lines]


def prints(items, *expected: str, **kw) -> bool:
    r = MC.execute(list(items), **kw)
    return r.final.status == MC.HALTED and r.final.output_text() == tuple(expected)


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


def yes_no(cond: bool) -> str:
    return YES if cond else NO


def output_choices_(correct, *extra: str) -> tuple[str, ...]:
    text = ", ".join(correct) if correct else ui.NOTHING_PRINTED
    return tuple(dict.fromkeys([text, ui.NOTHING_PRINTED, *extra]))


def output_options(correct, label: str = "") -> tuple[str, ...]:
    """Exactly four answer options for 'what is printed': the right output and three plausible wrong ones built from it (a value changed, a value negated, nothing printed). The same four-option shape for every
    program, so the number and look of the options never depend on the answer."""
    vals = [str(v) for v in correct]

    def bump(vs, k, f):
        out = list(vs)
        if out and re.fullmatch(r"-?\d+", out[k % len(out)]):
            out[k % len(out)] = str(f(int(out[k % len(out)])))
        elif out:
            out[k % len(out)] = "false" if out[k % len(out)] == "true" else "true"
        return out
    cands = [vals, bump(vals, -1, lambda v: -v if v else 1), bump(vals, 0, lambda v: v + 1), bump(vals, -1, lambda v: v + 2), bump(vals, 0, lambda v: v - 1)]
    texts = [", ".join(c) if c else ui.NOTHING_PRINTED for c in cands]
    good = texts[0]
    pool = [t for t in dict.fromkeys(texts[1:]) if t != good and t != ui.NOTHING_PRINTED]
    for extra in ("0", "1", "2", "3", "4"):
        if extra != good and extra not in pool:
            pool.append(extra)
    first = ui.NOTHING_PRINTED if good != ui.NOTHING_PRINTED else pool.pop(0)
    return tuple([good, first] + [t for t in pool if t != first][:2])


def variants(pid: str, *defects: str, **kw) -> dict[str, CG.Generated]:
    """The listing a faithful backend gives for `pid` and the listings the deliberately wrong generators give (for distractors that are REAL mistakes, never invented text)."""
    art_ = art(pid, **kw)
    base = art_.gen
    out = {"faithful": base}
    for d in defects:
        try:
            out[d] = CG.generate(art_.optimized, replace(art_.policy, defects=(d,)), art_.analysis if art_.policy.allocation == CG.REGISTERS else None)
        except Exception:  # noqa: BLE001 - a defect that cannot be generated for this program is simply not offered
            continue
    return out


def listing_options(g_good: CG.Generated, *others: CG.Generated, window: tuple[int, int] | None = None) -> tuple[tuple[str, ...], str]:
    """Distinct multi-line answer options from real listings: (options, the correct one). `window` is a slice of the instructions."""
    def text(g):
        ins = [i.text() for i in g.items if isinstance(i, ISA.Instr)]
        return "  /  ".join(ins[slice(*window)] if window else ins)
    good = text(g_good)
    opts = [good] + [t for t in (text(o) for o in others) if t != good]
    return tuple(dict.fromkeys(opts)), good


def instr_line(i: ISA.Instr) -> str:
    return i.text()


def grade(g: CG.Generated) -> str:
    return EQ.compare(g).status


def regs_used(g: CG.Generated) -> tuple[str, ...]:
    return tuple(sorted({r for i in instrs(g) for r in (i.rd, i.ra, i.rb) if r}))


def rule_text(rule: str) -> str:
    return CG.SELECTION_RULES.get(rule, rule)


def line_options(g: CG.Generated, correct_pc: int, salt: str, n: int = 6) -> tuple[tuple[str, ...], str]:
    """`n` listing lines as answer options: the correct one and n-1 others chosen by a hash of (salt, pc), so the number and shape of the options never depend on which line is correct."""
    import hashlib
    ins = [(pc, g.items[aid].text()) for pc, aid in enumerate(g.instr_aids())]
    others = sorted((x for x in ins if x[0] != correct_pc), key=lambda x: hashlib.sha1(f"{salt}|{x[0]}".encode()).hexdigest())[: n - 1]
    pick = sorted([x for x in ins if x[0] == correct_pc] + others)
    text = lambda x: f"PC {x[0]}: {x[1]}"            # noqa: E731
    return tuple(text(x) for x in pick), text(next(x for x in ins if x[0] == correct_pc))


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


def record_translation(translation_id: str, program: ExecutionProgram, policy: CG.BackendPolicy, *, last: bool = True, optimize: bool = False) -> bool:
    """Store a VERIFIED translation (the program's source or IR text, the policy and a compact summary) after the real equivalence check has accepted the build; idempotent by id. A build that is not
    equivalent is never stored."""
    from components.compiler_construction import cc_forge_state as forge
    a = PL.build(program, policy, optimize=optimize)
    if not a.equivalence.equivalent or not a.end_to_end.equivalent:
        return False
    forge.set_backend_model(ISA.TARGET_VERSION, ISA.ISA_VERSION, CG.CODEGEN_VERSION, RA.ALLOCATOR_VERSION)
    forge.set_backend_policy(policy.allocation, policy.branch_shape, policy.num_registers)
    forge.add_verified_translation(translation_id, program.source, list(program.texts()), {"allocation": policy.allocation, "branch_shape": policy.branch_shape, "num_registers": policy.num_registers, "optimize": bool(optimize)},
                                   {"status": a.equivalence.status, "instructions": len(a.gen.asm()), "target": a.gen.target_fp})
    if last:
        forge.set_last_verified_translation(translation_id, a.equivalence.status, CG.ir_fp(a.optimized), CG.storage_fp(a.optimized), a.gen.target_fp)
    return True


def save_to_forge(ctx: Ctx, *, principles: tuple[tuple[str, str], ...] = (), model: bool = False, policy: CG.BackendPolicy | None = None, verified: tuple[str, ExecutionProgram, CG.BackendPolicy] | None = None) -> None:
    """Optional, after the stage is solved: record what this mission confirmed in the persistent backend contract (idempotent, compact)."""
    from components.compiler_construction import cc_forge_state as forge
    if not ui.is_done(ctx.inst, ctx.namespace):
        return
    if st.button(SAVE_LABEL, key=ctx.key("save")):
        if model:
            forge.set_backend_model(ISA.TARGET_VERSION, ISA.ISA_VERSION, CG.CODEGEN_VERSION, RA.ALLOCATOR_VERSION)
        if policy is not None:
            forge.set_backend_policy(policy.allocation, policy.branch_shape, policy.num_registers)
        for pid, text in principles:
            forge.add_backend_principle(pid, text)
        if verified is not None:
            record_translation(verified[0], verified[1], verified[2], last=False)
        ui.state(ctx.inst)["saved"] = True
    if ui.state(ctx.inst).get("saved"):
        st.caption("✓ Saved: this is now part of your Compiler Forge backend contract.")


def save_last_translation(ctx: Ctx, translation_id: str, program: ExecutionProgram, policy: CG.BackendPolicy) -> None:
    """After the stage is solved, optionally make this translation the LAST verified one (the one the backend contract's freshness is judged against)."""
    if not ui.is_done(ctx.inst, ctx.namespace):
        return
    if st.button(SAVE_LABEL, key=ctx.key("save_last")):
        ui.state(ctx.inst)["saved_last"] = record_translation(translation_id, program, policy, last=True)
    if ui.state(ctx.inst).get("saved_last"):
        st.caption("✓ Saved: this verified translation is now the one your backend contract is judged against.")


def file_incident_for_case(ctx: Ctx, cid: str, repair: CS.Repair, cfg: CS.Config) -> None:
    """After a case's repair is VERIFIED and its regression corpus passes, optionally file one keyed incident whose evidence is the real first divergence, the real verification and the real regression."""
    from components.compiler_construction import cc_forge_state as forge
    entry = CS.incident_entry(cid, repair, cfg)
    if entry.status != CS.RESOLVED:
        return
    key = f"arc14_rescue_{cid}"
    if st.button(INCIDENT_LABEL, key=ctx.key("incident", cid)):
        forge.record_incident_keyed(key, f"Rescue {CS.case(cid).letter}: {entry.title}", initial_assumption="The compiled program should behave like the IR it was built from.",
                                    observed_evidence=f"{entry.symptom} First divergence: {entry.first_divergence}.", diagnosis=f"The defect lived at: {entry.boundary}. Repair: {entry.repair}. Verified against listing {entry.verification_fp}; regression {entry.regression}.",
                                    learning_takeaway="Locate the first observable divergence, then the boundary that caused it, before changing anything; verify against the corpus, not only the failing program.",
                                    details={"case": cid, "boundary": entry.boundary, "repair": entry.repair, "verification_fp": entry.verification_fp, "regression": entry.regression, "verified": True})
        if cid.startswith("CASE-"):
            forge.record_rescue_case(cid, CS.RESOLVED, entry.boundary, entry.repair, entry.verification_fp, entry.regression)
        forge.add_incident_trail_entry(cid, entry.title, entry.boundary, entry.repair, entry.regression)
        ui.state(ctx.inst)[f"incident_filed_{cid}"] = True
    if ui.state(ctx.inst).get(f"incident_filed_{cid}") or forge.incident_id_for_key(key) is not None:
        st.caption("✓ Incident filed - it is in the canonical Incident Log and the release manifest's incident trail.")
