"""Mission 14.7 "Assemble the Whole Pipeline": source to execution as one chain of artifacts, each made from the one before it.

Stage modes (config["mode"]):

    one_program_every_representation 14.7.1   the_pipeline_contract 14.7.2    a_clean_handoff 14.7.3        the_stale_artifact 14.7.4
    compile_dont_skip 14.7.5                  build_and_run 14.7.6            compare_all_observables 14.7.7   cost_without_sacrificing_meaning 14.7.8
    build_the_release_artifact 14.7.9         write_the_incident_trail 14.7.10  reproduce_the_build 14.7.11   release_readiness_review 14.7.12

One program is followed through every representation the course built: source, ForgeIR, optimized ForgeIR, liveness analysis, storage map, ForgeASM and its execution. Each artifact carries the fingerprint of what
it was made from; an artifact whose upstream changed is STALE and is recomputed, never reused. The learner builds, runs and compares the whole chain, reproduces it, writes the incident trail of the repairs
made along the way and reviews the fifteen release criteria.
"""

from __future__ import annotations

from dataclasses import replace

import streamlit as st

from components.compiler_construction import cc_arc11_program as PR
from components.compiler_construction import cc_arc14_cases as CS
from components.compiler_construction import cc_arc14_codegen as CG
from components.compiler_construction import cc_arc14_equivalence as EQ
from components.compiler_construction import cc_arc14_isa as ISA
from components.compiler_construction import cc_arc14_machine as MC
from components.compiler_construction import cc_arc14_mission_kit as mk
from components.compiler_construction import cc_arc14_pipeline as PL
from components.compiler_construction import cc_arc14_ui as ui
from components.compiler_construction import cc_arc14_visuals as V

NAMESPACE = "cc_arc14_m7"
YES, NO = mk.YES, mk.NO
PID = "a14_final"


def _edited(a: PL.Artifacts):
    """The IR after a hand edit: its last instruction is replaced by a print of a new constant."""
    return PR.from_lines([x.text() for x in a.baseline.instructions][:-1] + ["CONST t99, 1", "PRINT t99"])


def one_program_every_representation(ctx: mk.Ctx) -> None:
    ctx.header("🔭", "One Program, Every Representation", "The same program, seen at every stage of the compiler you built. Choose a stage to see it, and read how big each representation is.")
    a = mk.art(PID)
    out = V.pipeline_explorer(ctx.inst, a, name="pipe")
    n_src = len([ln for ln in a.source.split(chr(10)) if ln.strip()])
    sizes = {"source (lines)": n_src, "ForgeIR": len(a.baseline), "optimized ForgeIR": len(a.optimized), "ForgeASM": len(a.gen.asm())}
    items = [ui.Item("How many instructions does the ForgeIR have?", mk.numeric_options(len(a.baseline), 10, 20, 60), str(len(a.baseline)), "Read the ForgeIR stage's count."),
             ui.Item("How many does the OPTIMIZED ForgeIR have?", mk.numeric_options(len(a.optimized), 10, 46, 20), str(len(a.optimized)), "Read the optimized stage's count."),
             ui.Item("How many ForgeASM instructions does the target listing have?", mk.numeric_options(len(a.gen.asm()), 10, 20, 46), str(len(a.gen.asm())), "Read the ForgeASM stage's count."),
             ui.Item("Which representation is the smallest?", tuple(sizes), min(sizes, key=sizes.get), "Compare the sizes."),
             ui.Item("Does the program mean the same thing in every representation? (hand-stated)", (YES, NO), YES, "Each stage is checked against the one before for the same observable behavior.")]
    solved = ui.choice_task(ctx.inst, "sizes", items)
    ctx.complete_if(solved, "Followed one program through every representation.")


def the_pipeline_contract(ctx: mk.Ctx) -> None:
    ctx.header("📜", "The Pipeline Contract", "Every artifact names the artifact it was made from. If that upstream artifact changes, the downstream one is out of date. Find the links that break when something changes.")
    a = mk.art(PID)
    rows = []
    changed_ir = PL.check_chain(PL.with_new_ir(a, _edited(a)))
    changed_opt = PL.check_chain(PL.with_new_optimized(a, mk.prog("a14_calc")))
    break_ir = frozenset(f.artifact for f in changed_ir)
    break_opt = frozenset(f.artifact for f in changed_opt)
    opts = ("optimized IR", "analysis", "ForgeASM")
    ok = ui.fact_table_task(ctx.inst, "links", [("ir", "If the IR is changed after the pipeline ran, which artifact is reported stale?"), ("opt", "If the optimized IR is replaced after the pipeline ran, which artifacts are reported stale?")], opts,
                            {"ir": break_ir, "opt": break_opt}, principle="An artifact is stale when the fingerprint of what it was made from no longer matches the artifact now on file.")
    if not ok:
        return
    items = [ui.Item("What does the chain's check compare?", ("the fingerprint each artifact recorded of its upstream with the upstream now on file", "the length of each artifact", "the time each was made", "the names of the files"), "the fingerprint each artifact recorded of its upstream with the upstream now on file", "Fingerprints identify content; a mismatch means the content changed."),
             ui.Item("The optimized IR is stale when only the IR changed. What about the target? (hand-stated)", ("it is stale too once the optimized IR is re-made", "never", "only if the output changes", "only if registers change"), "it is stale too once the optimized IR is re-made", "Staleness travels downstream: re-making one artifact makes everything made from it stale in turn."),
             ui.Item("Can a stale artifact still give the right output? (hand-stated)", (YES, NO), YES, "Possibly - but nothing guarantees it, so it is never reused.")]
    solved = ui.choice_task(ctx.inst, "links_q", items)
    ctx.complete_if(solved, "Read the dependencies that make an artifact stale.")


def a_clean_handoff(ctx: mk.Ctx) -> None:
    ctx.header("🤝", "A Clean Handoff", "When every artifact was made from the one before it, the chain hands off cleanly. Check this build's chain, link by link.")
    a = mk.art(PID)
    findings = PL.check_chain(a)
    fps = a.fps()
    st.dataframe([{"Artifact": k, "Fingerprint": v or "-"} for k, v in fps.items()], hide_index=True, width="stretch")
    crit = {k.name: k for k in PL.release_criteria(a)}
    items = [ui.Item("How many stale links does the chain's check report?", mk.numeric_options(len(findings), 0, 1, 3), str(len(findings)), "Run the check: it lists every broken dependency."),
             ui.Item("Is the 'no artifact is stale' release criterion satisfied?", (YES, NO), mk.yes_no(crit["no artifact is stale"].ok), "It is satisfied exactly when the check reports no stale link."),
             ui.Item("How many fingerprints identify this build?", mk.numeric_options(len(fps), 3, 5, 9), str(len(fps)), "Count the rows of the fingerprint table."),
             ui.Item("Which fingerprint identifies the ForgeASM listing?", ("target", "source", "storage", "backend"), "target", "The target fingerprint is computed from the listing itself.")]
    solved = ui.choice_task(ctx.inst, "clean", items)
    ctx.complete_if(solved, "Verified that a fresh chain hands off cleanly.")


def the_stale_artifact(ctx: mk.Ctx) -> None:
    ctx.header("🥀", "The Stale Artifact", "Someone edited the IR after the build ran, and nothing was rebuilt. Read what the chain's check reports, then see what the old build still does.")
    a = mk.art(PID)
    new = _edited(a)
    s = PL.with_new_ir(a, new)
    findings = PL.check_chain(s)
    st.dataframe([{"Artifact": f.artifact, "Depends on": f.depends_on, "What is wrong": f.message} for f in findings], hide_index=True, width="stretch")
    old_out, new_out = a.run.final.output_text(), EQ.source_observable(new).output
    items = [ui.Item("Which artifact does the check report stale?", ("the optimized IR", "the source", "the target listing only", "nothing"), "the optimized IR", "It was made from the IR that has since changed."),
             ui.Item("What does the OLD target listing still print?", mk.output_choices_(old_out, "1"), ", ".join(old_out), "Nothing re-ran it: it prints what the old IR meant."),
             ui.Item("What should the edited IR print?", mk.output_choices_(new_out, "9, 5"), ", ".join(new_out), "Run the edited IR on the ForgeIR machine."),
             ui.Item("If you shipped the old build now, would it match the edited IR?", (NO, YES), mk.yes_no(old_out == new_out), "The behaviors differ: the old build is not a build of the edited IR."),
             ui.Item("What is the first step to fix a stale chain?", ("recompute every artifact downstream of the change", "edit the target listing by hand", "ignore the report", "delete the source"), "recompute every artifact downstream of the change", "Rebuild from the changed artifact down.")]
    solved = ui.choice_task(ctx.inst, "stale", items)
    ctx.complete_if(solved, "Saw what a stale artifact reports and what it still does.")


def compile_dont_skip(ctx: mk.Ctx) -> None:
    ctx.header("🔁", "Compile, Don't Skip", "The repair for a stale chain is to rebuild it from the changed artifact. Compare the stale build with the recomputed one against the edited IR.")
    a = mk.art(PID)
    new = _edited(a)
    s = PL.with_new_ir(a, new)
    rc = PL.recompute(s)
    stale_vs_new = EQ.compare(replace(a.gen, program=new))
    rows = [{"Build": "stale (old target, edited IR)", "Stale links": len(PL.check_chain(s)), "Equivalent to the edited IR": stale_vs_new.status}, {"Build": "recomputed", "Stale links": len(PL.check_chain(rc)), "Equivalent to the edited IR": rc.end_to_end.status}]
    st.dataframe(rows, hide_index=True, width="stretch")
    items = [ui.Item("How many stale links remain after recomputing?", mk.numeric_options(len(PL.check_chain(rc)), 0, 1, 3), str(len(PL.check_chain(rc))), "Run the chain check on the rebuilt chain."),
             ui.Item("Is the recomputed build equivalent to the edited IR?", (YES, NO), mk.yes_no(rc.end_to_end.equivalent), "It was generated from the edited IR."),
             ui.Item("Is the STALE build equivalent to the edited IR?", (NO, YES), mk.yes_no(stale_vs_new.equivalent), "It still does what the old IR did."),
             ui.Item("Why not just skip the rebuild when the change 'looks small'? (hand-stated)", ("a small change can change behavior and nothing else tells you", "rebuilding is forbidden", "it is always slower", "the listing would be longer"), "a small change can change behavior and nothing else tells you", "The fingerprints, not a human's guess, decide what is stale.")]
    solved = ui.choice_task(ctx.inst, "skip", items)
    ctx.complete_if(solved, "Recomputed a stale chain and compared it with the stale build.")


def build_and_run(ctx: mk.Ctx) -> None:
    ctx.header("🏃", "Build and Run", "Run the finished build on ForgeCPU and compare its observable behavior with the IR's. The claim the backend makes is a formula: Obs(OptimizedIR) = Obs(ForgeCPU), where Obs is the final status, the output, the final value of every program variable and the fault.")
    a = mk.art(PID)
    ok, sess = ui.machine_task(ctx.inst, "run", a.gen.items, lambda s: s.state.status == MC.HALTED, goal_text="run the build until it HALTs")
    if not ok:
        return
    eq = a.equivalence
    items = [ui.Item("What does the ForgeCPU run print?", mk.output_choices_(eq.target.output, "0", "9, 4"), ", ".join(eq.target.output), "Read the output of the run."),
             ui.Item("What did the IR print?", mk.output_choices_(eq.source.output, "0", "9, 4"), ", ".join(eq.source.output), "Run the IR on the ForgeIR machine."),
             ui.Item("Verdict of the equivalence check against the optimized IR?", ("EQUIVALENT", "DIFFERENT", "UNDETERMINED"), eq.status, "The two observable behaviors agree field by field."),
             ui.Item("Verdict against the ORIGINAL (unoptimized) IR?", ("EQUIVALENT", "DIFFERENT", "UNDETERMINED"), a.end_to_end.status, "Everything the pipeline did, optimization included, preserved the behavior."),
             ui.Item("How many machine steps did the run take?", mk.numeric_options(a.run.final.steps, 8, 11, 30), str(a.run.final.steps), "Read the final step count.")]
    solved = ui.choice_task(ctx.inst, "run_q", items)
    ctx.complete_if(solved, "Ran the build and compared it with both IRs.")


def compare_all_observables(ctx: mk.Ctx) -> None:
    ctx.header("🔬", "Compare All Observables", "Equivalence compares four things: the final status, the output, the final value of every program variable and the fault. Matching output alone is not enough. For each build, find the FIRST observable that differs from the IR's.")
    a = mk.art("a14_sum", optimize=False)
    g = a.gen
    nohalt = replace(g, items=g.items[:-1])
    extra = replace(g, items=g.items[:-1] + (ISA.li("R0", 99), ISA.store("F0.slot0", "R0"), ISA.halt()))
    builds = (("Build 1", g), ("Build 2", nohalt), ("Build 3", extra))
    kinds = ("none: they are equivalent", "the final status", "the output", "a final variable value", "the fault")
    field = {None: kinds[0], "status": kinds[1], "output": kinds[2], "symbols": kinds[3], "fault": kinds[4]}
    rows, truth = [], {}
    for name, bg in builds:
        e = EQ.compare(bg)
        rows.append((name, f"{name}: prints {', '.join(MC.execute(list(bg.items)).final.output_text())}"))
        truth[(name, "f")] = field[e.field]
    ui.show_source(a.baseline.source)
    ok = ui.grid_task(ctx.inst, "obs", rows, [("f", "The first observable that differs from the IR's", kinds)], truth, principle="Compare in order: status, output, final variable values, fault. A build can print the right output and still differ in how it ended or in a variable's final value.")
    if not ok:
        return
    items = [ui.Item("Which builds print exactly what the IR prints?", ("all three", "only Build 1", "Builds 1 and 2", "none"), "all three", "Compare each build's printed output with the IR's."),
             ui.Item("Is matching output enough for equivalence?", (NO, YES), NO, "Builds 2 and 3 match the output and still differ."),
             ui.Item("Why is a final variable's value observable? (hand-stated)", ("a program's meaning includes the state it leaves behind", "variables are printed", "registers are visible", "it is not observable"), "a program's meaning includes the state it leaves behind", "Later code, or a debugger, can see it.")]
    solved = ui.choice_task(ctx.inst, "obs_q", items)
    ctx.complete_if(solved, "Compared every observable, not just the output.")


def cost_without_sacrificing_meaning(ctx: mk.Ctx) -> None:
    ctx.header("💰", "Cost Without Sacrificing Meaning", "Backend choices - where values live, how decisions are lowered, how many registers - change cost, not meaning. Compare the choices on one program and pick the cheapest CORRECT one.")
    pid = "a14_final"
    pols = {"memory-only": CG.MEMORY_POLICY, "registers (6)": CG.DEFAULT_POLICY, "registers (3)": CG.BackendPolicy(num_registers=3), "registers, branch on true": CG.BackendPolicy(branch_shape=CG.BRANCH_TRUE)}
    rows = {}
    for k, pol in pols.items():
        a = PL.build(mk.prog(pid), pol, optimize=False)
        c = MC.cost_of(a.run)
        rows[k] = (c.static, c.dynamic, c.loads + c.stores, a.equivalence.status)
    st.dataframe([{"Backend choice": k, "Static": v[0], "Steps": v[1], "Loads+stores": v[2], "Verdict": v[3]} for k, v in rows.items()], hide_index=True, width="stretch")
    correct = {k: v for k, v in rows.items() if v[3] == "EQUIVALENT"}
    worst = max(correct, key=lambda k: (correct[k][1], k))
    assert sum(1 for v in correct.values() if v[1] == correct[worst][1]) == 1, "the question needs a unique answer"
    items = [ui.Item("Which choice executes the MOST steps among the correct ones?", tuple(rows), worst, "Compare the Steps column of the rows whose verdict is EQUIVALENT."),
             ui.Item("How many of the choices are correct?", mk.numeric_options(len(correct), 1, 2, 3), str(len(correct)), "Count the EQUIVALENT rows."),
             ui.Item("Does using fewer registers change what the program means?", (NO, YES), mk.yes_no(rows["registers (3)"][3] != "EQUIVALENT"), "Fewer registers means more spills; the meaning is the same."),
             ui.Item("When is a cheaper build NOT acceptable?", ("when it changes the observable behavior", "when it has more labels", "when it uses a different shape", "never"), "when it changes the observable behavior", "Meaning is the constraint; cost is what is optimized within it.")]
    solved = ui.choice_task(ctx.inst, "cost", items)
    ctx.complete_if(solved, "Compared backend choices by cost with meaning held fixed.")


def build_the_release_artifact(ctx: mk.Ctx) -> None:
    ctx.header("📦", "Build the Release Artifact", "A release is more than a listing. Its manifest records the program, the fingerprint of every artifact in the chain and the result of each release criterion. Select what belongs in the manifest.")
    a = mk.art(PID)
    stm = {"the program (its source and IR)": True, "the fingerprint of the source, IR, optimized IR, analysis, storage map, backend contract and target": True, "the result of each of the fifteen release criteria": True,
           "the incident trail of every repair made along the way": True, "the learner's name": False, "the machine's clock time": False, "the exact order the stages were opened": False}
    truth = frozenset(k for k, v in stm.items() if v)
    ok = ui.fact_table_task(ctx.inst, "manifest", [("m", "Belongs in the release manifest")], tuple(stm), {"m": truth}, principle="A manifest records what lets someone reproduce and check the build: content, fingerprints, results and the trail of repairs - not who or when.")
    if not ok:
        return
    crit = PL.release_criteria(a)
    st.dataframe([{"Fingerprint": k, "Value": v or "-"} for k, v in a.fps().items()], hide_index=True, width="stretch")
    items = [ui.Item("How many fingerprints does the manifest record for this build?", mk.numeric_options(len(a.fps()), 3, 5, 9), str(len(a.fps())), "Count the fingerprint table."),
             ui.Item("How many release criteria are there?", mk.numeric_options(len(crit), 10, 12, 20), str(len(crit)), "The release criteria list has one row for each."),
             ui.Item("Why record fingerprints instead of the listing text alone? (hand-stated)", ("they let anyone check that a later artifact is the same one", "they make the file smaller", "they are prettier", "they replace the tests"), "they let anyone check that a later artifact is the same one", "A fingerprint identifies content exactly.")]
    solved = ui.choice_task(ctx.inst, "manifest_q", items)
    ctx.complete_if(solved, "Decided what a release manifest records.")
    if ui.is_done(ctx.inst, ctx.namespace):
        from components.compiler_construction import cc_forge_state as forge
        if st.button(mk.SAVE_LABEL, key=ctx.key("save_manifest")):
            forge.set_release_program(a.source, list(a.baseline.texts()))
            forge.set_release_manifest(a.fps(), [{"n": k.n, "name": k.name, "ok": k.ok} for k in crit], PL.reproduce(a).reproducible)
            mk.record_translation("cc14_release_build", mk.prog(PID), CG.DEFAULT_POLICY, last=True, optimize=True)
            ui.state(ctx.inst)["manifest_saved"] = True
        if ui.state(ctx.inst).get("manifest_saved"):
            st.caption("✓ Saved: the manifest of this build is now part of your Compiler Forge release record.")


def write_the_incident_trail(ctx: mk.Ctx) -> None:
    ctx.header("🧾", "Write the Incident Trail", "Every repair made on the way to a release is part of its record: which boundary the defect lived at and how it was repaired. Complete the trail for the three practice incidents from Mission 14.6.")
    rows, truth = [], {}
    titles = tuple(CS.BOUNDARY_TITLES[b] for b in CS.BOUNDARIES)
    for cid in CS.PRACTICE_IDS:
        c = CS.case(cid)
        rows.append((cid, f"{c.title}: {c.blurb}"))
        truth[(cid, "b")] = CS.BOUNDARY_TITLES[c.layer]
    ok = ui.grid_task(ctx.inst, "trail", rows, [("b", "The defect lived at", titles)], truth, principle="Use what you found in Mission 14.6: the audit that failed names the boundary.")
    if not ok:
        return
    entries = []
    for cid in CS.PRACTICE_IDS:
        c = CS.case(cid)
        cfg = CS.apply_repair(cid, CS.Repair(c.layer, CS.FIX))
        entries.append(CS.incident_entry(cid, CS.Repair(c.layer, CS.FIX), cfg))
    st.dataframe([{"Case": e.cid, "Boundary": e.boundary, "Repair": e.repair, "Regression": e.regression, "Status": e.status} for e in entries], hide_index=True, width="stretch")
    items = [ui.Item("How many of the three repairs are RESOLVED (verified and regression-clean)?", mk.numeric_options(sum(1 for e in entries if e.status == CS.RESOLVED), 0, 1, 2), str(sum(1 for e in entries if e.status == CS.RESOLVED)), "Count the Status column."),
             ui.Item("What must every trail entry carry to be trusted?", ("the verification and the regression result", "the author's opinion", "the machine's clock", "a screenshot"), "the verification and the regression result", "A repair without evidence is a claim."),
             ui.Item("Could a hand patch appear in the trail as RESOLVED? (hand-stated)", (NO, YES), NO, "A patch leaves the generator wrong, so its regression fails and its status stays REPAIR-APPLIED.")]
    solved = ui.choice_task(ctx.inst, "trail_q", items)
    ctx.complete_if(solved, "Wrote an incident trail from verified repairs.")
    if ui.is_done(ctx.inst, ctx.namespace):
        from components.compiler_construction import cc_forge_state as forge
        if st.button(mk.SAVE_LABEL, key=ctx.key("save_trail")):
            for e in entries:
                forge.add_incident_trail_entry(e.cid, e.title, e.boundary, e.repair, e.regression)
            ui.state(ctx.inst)["trail_saved"] = True
        if ui.state(ctx.inst).get("trail_saved"):
            st.caption("✓ Saved: the trail is now part of your Compiler Forge release manifest.")


def reproduce_the_build(ctx: mk.Ctx) -> None:
    ctx.header("♻️", "Reproduce the Build", "A release is only trustworthy if building it again gives the same artifact. Build twice from identical inputs and compare the fingerprints.")
    a = mk.art(PID)
    rep = PL.reproduce(a)
    other = mk.art(PID, allocation=CG.MEMORY)
    st.dataframe([{"Build": "first", "Target fingerprint": rep.first}, {"Build": "second", "Target fingerprint": rep.second}, {"Build": "same IR, different backend choice (memory-only)", "Target fingerprint": other.gen.target_fp}], hide_index=True, width="stretch")
    items = [ui.Item("Are the two builds from identical inputs the same artifact?", (YES, NO), mk.yes_no(rep.reproducible), "The fingerprints match."),
             ui.Item("Is the listing text identical too?", (YES, NO), mk.yes_no(rep.identical_items), "The backend is deterministic: no randomness, fixed tie-breaks."),
             ui.Item("Does a different backend choice give a different fingerprint?", (YES, NO), mk.yes_no(other.gen.target_fp != a.gen.target_fp), "Different choices make a different listing."),
             ui.Item("What would break reproducibility? (hand-stated)", ("randomness, or an input that is not recorded", "a longer program", "a different label", "more registers"), "randomness, or an input that is not recorded", "A deterministic build from recorded inputs gives the same output every time.")]
    solved = ui.choice_task(ctx.inst, "repro", items)
    ctx.complete_if(solved, "Reproduced a build and told a same build from a different one.")


def release_readiness_review(ctx: mk.Ctx) -> None:
    ctx.header("🚦", "Release Readiness Review", "Fifteen criteria decide whether a build is a release candidate. Judge each one from the evidence: select every criterion this build satisfies.")
    a = mk.art(PID)
    from components.compiler_construction import cc_forge_state as forge
    rm = forge.ensure_project().get("compiler_release_manifest") or {}
    trail_ok = len(rm.get("incident_trail") or []) >= len(CS.PRACTICE_IDS)
    reg_ok = all(CS.regression(cid, CS.apply_repair(cid, CS.Repair(CS.case(cid).layer, CS.FIX))).ok for cid in CS.PRACTICE_IDS)
    crit = PL.release_criteria(a, regression_ok=reg_ok, incident_evidence_ok=trail_ok, state_persisted=bool(rm.get("fingerprints")), manifest_complete=len(rm.get("fingerprints") or {}) == len(a.fps()))
    st.dataframe([{"#": k.n, "Criterion": k.name, "Evidence": k.evidence} for k in crit], hide_index=True, width="stretch")
    ui.forge_status_panel()
    truth = frozenset(k.name for k in crit if k.ok)
    ok = ui.fact_table_task(ctx.inst, "crit", [("ok", "Criteria this build satisfies")], tuple(k.name for k in crit), {"ok": truth}, principle="Read each criterion's evidence: it says whether the check passed.")
    if not ok:
        return
    ready = all(k.ok for k in crit)
    items = [ui.Item("How many of the fifteen criteria are satisfied?", mk.numeric_options(len(truth), 12, 13, 15), str(len(truth)), "Count the criteria you selected."),
             ui.Item("Is this build a release candidate?", (YES, NO), mk.yes_no(ready), "A release candidate satisfies every criterion."),
             ui.Item("If the manifest has not been saved, which criteria cannot yet be satisfied?", ("the state is persisted and the manifest is complete", "the IR is valid", "the output is equivalent", "none"), "the state is persisted and the manifest is complete", "Those two are about the Compiler Forge record, which you create in the earlier stages.")]
    items.append(ui.Item("Transfer: a new artifact, a profile of the build, is added to the pipeline. What must it record?", ("the fingerprint of what it was made from, so that staleness can be detected", "the name of the learner who made it", "the time it was made", "its own length"), "the fingerprint of what it was made from, so that staleness can be detected", "Every artifact names its upstream; that is what makes a stale one detectable."))
    solved = ui.choice_task(ctx.inst, "crit_q", items)
    ctx.complete_if(solved, "Reviewed the fifteen release criteria against the evidence.")
    if ui.is_done(ctx.inst, ctx.namespace):
        if ready:
            if st.button("File the release review in the Compiler Forge", key=ctx.key("file_release")):
                forge.set_release_status("release_candidate")
                ui.state(ctx.inst)["release_filed"] = True
            if ui.state(ctx.inst).get("release_filed") or forge.is_release_candidate():
                st.caption("✓ Filed: this build is recorded as a release candidate.")
        else:
            st.caption("Not every criterion holds yet, so the build cannot be filed as a release candidate. Save the manifest and the incident trail in the earlier stages, then review again.")


MODES = {"one_program_every_representation": one_program_every_representation, "the_pipeline_contract": the_pipeline_contract, "a_clean_handoff": a_clean_handoff, "the_stale_artifact": the_stale_artifact,
         "compile_dont_skip": compile_dont_skip, "build_and_run": build_and_run, "compare_all_observables": compare_all_observables, "cost_without_sacrificing_meaning": cost_without_sacrificing_meaning,
         "build_the_release_artifact": build_the_release_artifact, "write_the_incident_trail": write_the_incident_trail, "reproduce_the_build": reproduce_the_build, "release_readiness_review": release_readiness_review}
render, is_complete = mk.component(NAMESPACE, MODES)
