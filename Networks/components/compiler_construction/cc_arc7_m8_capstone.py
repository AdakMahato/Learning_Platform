"""Mission 7.8 "The Semantic Code Review" (Arc 7 capstone): the learner
reviews an unfamiliar, syntactically valid ForgeLang V1 program end to end.
Stage modes:

    briefing 7.8.1          read_source 7.8.2       scope_map 7.8.3
    symbol_table 7.8.4      predict_bindings 7.8.5  predict_types 7.8.6
    run_analyzer 7.8.7      reconcile 7.8.8         locate_violations 7.8.9
    repair_one 7.8.10       rerun 7.8.11            final_review 7.8.12

Predictions made in 7.8.2/7.8.5/7.8.6 are kept in mission-shared state so
7.8.8 can reconcile the learner's OWN predictions against the analyzer;
repair versions from 7.8.10 carry into 7.8.11 and 7.8.12.
"""

from __future__ import annotations

import hashlib

import streamlit as st

from components.compiler_construction import cc_arc7_ast_v1 as ast1
from components.compiler_construction import cc_arc7_language_v1 as lang
from components.compiler_construction import cc_arc7_mission_kit as mk
from components.compiler_construction import cc_arc7_repair as repair
from components.compiler_construction import cc_arc7_semantic_model as sm
from components.compiler_construction import cc_arc7_semantic_queries as Q
from components.compiler_construction import cc_arc7_semantic_rules as rules
from components.compiler_construction import cc_arc7_semantic_visuals as V
from components.compiler_construction import cc_arc7_ui as ui

NAMESPACE = "cc_arc7_m8"
FIXTURE = "capstone_review"


def _store_predictions(ctx: mk.Ctx, task: str, items: list[ui.PItem]) -> None:
    rec = ui.state(ctx.inst).get(task, {}).get("committed")
    if rec:
        ctx.shared.setdefault("predictions", {})[task] = [
            {"label": it.label, "predicted": rec[k], "actual": it.actual} for k, it in enumerate(items, 1) if k in rec]


def briefing(ctx: mk.Ctx) -> None:
    ctx.header("📋", "Review Briefing", "You have been handed a program that the parser ACCEPTED. Your job is to decide whether it has a coherent MEANING.")
    sp = ctx.sp(FIXTURE)
    ui.show_source(sp)
    st.markdown(f"Parser status: **{sp.parser_status}**. Semantic status: **not yet analyzed**.")
    needs = ("the scope structure", "the symbols and their types", "every name's binding", "every expression's type", "each semantic violation, with evidence")
    distractors = ("machine code", "register assignments")
    items = [
        ui.Item("The parser accepted this source. What does that tell you about its semantic validity?",
                ("It is semantically valid", "Nothing yet - acceptance only says the SHAPE is legal"), "Nothing yet - acceptance only says the SHAPE is legal",
                "Syntax and semantics are different questions; the parser answers only the first."),
        ui.Item("Select everything a semantic review must establish:", tuple(sorted(needs + distractors)), tuple(sorted(needs)),
                "Semantic review covers meaning (scopes, symbols, bindings, types, violations); producing executable output is a later concern.", multi=True),
    ]
    solved = ui.choice_task(ctx.inst, "brief", items)
    ctx.complete_if(solved, "Understood that parser acceptance is not semantic validity, and what the review must establish.")


def read_source(ctx: mk.Ctx) -> None:
    ctx.header("👀", "Read the Source", "Before running anything: which lines look semantically risky? Commit your judgment first.")
    sp = ctx.sp(FIXTURE)
    ui.show_source(sp)
    risky_lines = {mk.line_of(sp, d.span[0]) for d in Q.primary_diagnostics(sp)}
    lines = [(i + 1, ln) for i, ln in enumerate(sp.source.split("\n")) if ln.strip() and ln.strip() not in ("{", "}")]
    opts = ("semantic risk", "no semantic problem")
    items = [ui.PItem(f"Line {n}: `{ln.strip()}`", opts, opts[0] if n in risky_lines else opts[1]) for n, ln in lines]
    solved = ui.prediction_task(ctx.inst, "risk", items, reveal=lambda: V.diagnostic_radar(ctx.inst, sp, "reveal"))
    _store_predictions(ctx, "risk", items)
    ctx.complete_if(solved, "Committed a risk assessment, then reconciled it with the analyzer's diagnostics.")


def scope_map(ctx: mk.Ctx) -> None:
    ctx.header("🗺️", "Build the Scope Map", "Construct the scope tree from the source alone.")
    sp = ctx.sp(FIXTURE)
    ui.show_source(sp)
    items = []
    origins = ("block", "if-then", "if-else")
    for sc in sp.scopes[1:]:
        parent_opts = tuple(mk.scope_label(sp, s) for s in sp.scopes if s is not sc)
        items.append(ui.Item(f"Parent of the block starting on line {mk.line_of(sp, sc.span[0])}:", parent_opts, mk.scope_label(sp, Q.scope(sp, sc.parent_scope_id)),
                             "A block's parent is the scope that directly contains it."))
        items.append(ui.Item(f"Depth of the block starting on line {mk.line_of(sp, sc.span[0])}:", mk.numeric_options(1, 4), str(sc.depth), "Count enclosing scopes."))
        items.append(ui.Item(f"What kind of block starts on line {mk.line_of(sp, sc.span[0])}?", origins, sc.origin, "An `if` body is its own scope, distinct from a bare block."))
    solved = ui.choice_task(ctx.inst, "scopes", items, check_label="Check the scope map")
    ctx.complete_if(solved, "Built the review program's scope map.")


def symbol_table(ctx: mk.Ctx) -> None:
    ctx.header("📒", "Build the Symbol Table", "Every declaration, including the ones that will be rejected.")
    sp = ctx.sp(FIXTURE)
    ui.show_source(sp)
    solved = ui.choice_task(ctx.inst, "symbols", mk.symbol_field_items(sp, sp.symbols, with_status=True), check_label="Check the table")
    ctx.complete_if(solved, "Built the symbol table including statuses.")


def predict_bindings(ctx: mk.Ctx) -> None:
    ctx.header("🔗", "Predict the Bindings", "Where does every use go? Commit, then compare.")
    sp = ctx.sp(FIXTURE)
    ui.show_source(sp)
    items = mk.bind_pitems(sp)
    solved = ui.prediction_task(ctx.inst, "bind", items, reveal=lambda: V.cross_reference_graph(ctx.inst, sp, "reveal"))
    _store_predictions(ctx, "bind", items)
    ctx.complete_if(solved, "Predicted every binding and reconciled.")


def predict_types(ctx: mk.Ctx) -> None:
    ctx.header("🏷️", "Predict the Types", "What type does each statement-level expression have?")
    sp = ctx.sp(FIXTURE)
    ui.show_source(sp)
    roots = [r for r in Q.expression_roots(sp) if not isinstance(r, (ast1.IntegerLiteral, ast1.BooleanLiteral))]
    seen = set()
    picked = []
    for r in roots:
        key = ast1.span_text(sp.source, r.span)
        if key not in seen:
            seen.add(key)
            picked.append(r)
    items = mk.type_pitems(sp, picked)
    solved = ui.prediction_task(ctx.inst, "types", items, reveal=lambda: V.expression_type_inspector(ctx.inst, sp, "reveal"))
    _store_predictions(ctx, "types", items)
    ctx.complete_if(solved, "Predicted expression types and reconciled with the analyzer.")


def run_analyzer(ctx: mk.Ctx) -> None:
    ctx.header("⚙️", "Run the Authoritative Analyzer", "Now reveal the analyzer's actual result.")
    sp = ctx.sp(FIXTURE)
    ui.show_source(sp)
    s = ui.state(ctx.inst)
    if not s.get("ran"):
        if st.button("Run the authoritative analyzer", key=ctx.key("run")):
            s["ran"] = True
            st.rerun()
        return
    V.meaning_map(ctx.inst, sp, "map")
    V.semantic_pass_timeline(ctx.inst, sp, "timeline")
    items = [
        ui.Item("Parser status:", ("ACCEPTED", "REJECTED"), sp.parser_status, "See the pass timeline's RESULT phase."),
        ui.Item("Semantic status:", ("ANALYSIS_COMPLETED_CLEAN", "ANALYSIS_COMPLETED_WITH_ERRORS", "NOT_ANALYZED"), sp.semantic_status, "Any diagnostic makes the status WITH_ERRORS."),
        ui.Item("Number of PRIMARY diagnostics:", mk.numeric_options(0, 6), str(len(Q.primary_diagnostics(sp))), "Count PRIMARY entries in the radar."),
        ui.Item("Number of DEPENDENT diagnostics:", mk.numeric_options(0, 6), str(len(Q.dependent_diagnostics(sp))), "Count DEPENDENT entries in the radar."),
    ]
    solved = ui.choice_task(ctx.inst, "read", items, check_label="Confirm what the analyzer reported")
    ctx.complete_if(solved, "Ran the authoritative analyzer and read its result correctly.")


def reconcile(ctx: mk.Ctx) -> None:
    ctx.header("⚖️", "Evidence Reconciliation", "Compare the predictions YOU committed earlier with what the analyzer found.")
    preds = ctx.shared.get("predictions", {})
    titles = {"risk": "Risk lines (7.8.2)", "bind": "Bindings (7.8.5)", "types": "Types (7.8.6)"}
    available = {k: v for k, v in preds.items() if v}
    if not available:
        st.info("No earlier predictions were recorded in this session, so make a fresh prediction here.")
        sp = ctx.sp(FIXTURE)
        ui.show_source(sp)
        solved = ui.prediction_task(ctx.inst, "fresh", mk.bind_pitems(sp), reveal=lambda: V.cross_reference_graph(ctx.inst, sp, "reveal"))
        ctx.complete_if(solved, "Made and reconciled a fresh set of predictions.")
        return
    diverged = []
    for task, rows in available.items():
        wrong = [r for r in rows if r["predicted"] != r["actual"]]
        st.markdown(f"**{titles[task]}** - {len(rows) - len(wrong)} of {len(rows)} matched")
        for i, r in enumerate(rows, 1):
            mark = "match" if r["predicted"] == r["actual"] else "differs"
            st.caption(f"[{task}{i}:{mark}] {r['label']} - you: {r['predicted']} / analyzer: {r['actual']}")
        if wrong:
            diverged.append(titles[task])
    options = tuple(titles[k] for k in available) + ("None diverged",)
    correct = tuple(diverged) if diverged else ("None diverged",)
    items = [ui.Item("Which of your prediction sets contained ANY divergence from the analyzer?", options, correct,
                     "Look at the match/differs markers set by set.", multi=True),
             ui.Item("If all your predictions had matched, would that PROVE the program correct?", ("Yes", "No - it only shows your model agreed with the analyzer's on these questions"),
                     "No - it only shows your model agreed with the analyzer's on these questions",
                     "Agreement between predictions and analysis is evidence about YOUR understanding, not a proof about the program.")]
    solved = ui.choice_task(ctx.inst, "recon", items)
    ctx.complete_if(solved, "Reconciled your own predictions against the authoritative result.")


def locate_violations(ctx: mk.Ctx) -> None:
    ctx.header("🎯", "Locate the Genuine Violations", "Some suspicious-looking code is legal. Select only the real, independent violations - then say what each violates.")
    sp = ctx.sp(FIXTURE)
    ui.show_source(sp)
    prim = Q.primary_diagnostics(sp)

    def label(span) -> str:
        return f"`{ast1.span_text(sp.source, span)}` (line {mk.line_of(sp, span[0])})"

    correct = tuple(label(d.span) for d in prim)
    diag_spans = {d.span for d in sp.diagnostics}
    distractors = [label(n.span) for n in ast1.walk(sp.ast)
                   if isinstance(n, (ast1.VarDeclaration, ast1.Print)) and n.span not in diag_spans and not any(d.span[0] >= n.span[0] and d.span[1] <= n.span[1] for d in prim)]
    distractors += [label(d.span) for d in Q.dependent_diagnostics(sp)]
    options = tuple(sorted(set(correct) | set(distractors)))
    items = [ui.Item("Select every genuine, independent violation:", options, correct,
                     "Shadowing and ordinary declarations are legal; a dependent diagnostic is a consequence, not a separate violation.", multi=True)]
    for d in prim:
        items.append(ui.Item(f"What kind of violation is {label(d.span)}?", tuple(sm.DIAGNOSTIC_CATEGORIES[:7]), d.category,
                             "Name the specific rule that was broken."))
    solved = ui.choice_task(ctx.inst, "violations", items, check_label="Check the diagnosis")
    ctx.complete_if(solved, "Located each genuine violation and named its category.")


def repair_one(ctx: mk.Ctx) -> None:
    ctx.header("🛠️", "Repair One Problem", "Choose ONE controlled edit. The pipeline re-runs from the lexer. The edit must genuinely reduce the primary errors without creating new ones.")
    sp = ctx.sp(FIXTURE)
    solved, _ = ui.repair_task(ctx.inst, "repair", sp, min_improving=1)
    ctx.shared["repair_versions"] = list(ui.state(ctx.inst).get("repair", {}).get("versions", [sp.source]))
    ctx.complete_if(solved, "Made a repair that the full pipeline re-run verified.")


def rerun(ctx: mk.Ctx) -> None:
    ctx.header("🔁", "Re-run the Pipeline", "The real lexer, parser, AST and semantic passes run again on the repaired source. Keep repairing until the analyzer reports CLEAN.")
    sp = ctx.sp(FIXTURE)
    seed = ctx.shared.get("repair_versions")
    solved, current = ui.repair_task(ctx.inst, "rerun", sp, require_clean=True, min_improving=0, seed_versions=seed)
    ctx.shared["repair_versions"] = list(ui.state(ctx.inst).get("rerun", {}).get("versions", [sp.source]))
    st.markdown(f"**Original:** {sp.semantic_status} ({len(Q.primary_diagnostics(sp))} primary) → **current:** {current.semantic_status} ({len(Q.primary_diagnostics(current))} primary)")
    ctx.complete_if(solved, "Re-ran the whole pipeline until the repaired program is semantically clean.")


def _fingerprint(source: str) -> str:
    return hashlib.sha1(source.encode("utf-8")).hexdigest()[:12]


def final_review(ctx: mk.Ctx) -> None:
    from components.compiler_construction import cc_forge_state as forge
    ctx.header("🏁", "Final Semantic Review", "The complete review: scope map, symbols, bindings, types, evidence, repair result and final status.")
    sp = ctx.sp(FIXTURE)
    versions = ctx.shared.get("repair_versions")
    learner_verified = bool(versions) and len(versions) > 1
    if learner_verified:
        after = sm.analyze_program(versions[-1])
    else:
        # Session state was lost: derive a verified repair chain automatically and say so honestly.
        cur = sp
        chain = [sp.source]
        for _ in range(6):
            if cur.semantic_status == sm.SEMANTIC_STATUS_CLEAN:
                break
            pick = next((e for e in repair.enumerate_edits(cur) if repair.compare_repair(cur, sm.analyze_program(repair.apply_edit(cur.source, e))).improved), None)
            if pick is None:
                break
            chain.append(repair.apply_edit(cur.source, pick))
            cur = sm.analyze_program(chain[-1])
        after = cur
        st.info("No repair history was found in this session, so the review uses an analyzer-derived repair chain and will be filed as NOT learner-verified.")
    ui.show_source(sp, title="ORIGINAL SOURCE")
    repair_evidence = "learner-performed" if learner_verified else "analyzer-derived (not performed by the learner)"
    canonical = [s for s in sp.symbols if s.status == sm.SYMBOL_CANONICAL]
    unresolved = [b for b in sp.bindings if b.symbol_id is None]
    prim = Q.primary_diagnostics(sp)
    items = [
        ui.Item("Parser status of the original:", ("ACCEPTED", "REJECTED"), sp.parser_status, "The parser accepted the shape."),
        ui.Item("Semantic status of the original:", ("ANALYSIS_COMPLETED_CLEAN", "ANALYSIS_COMPLETED_WITH_ERRORS"), sp.semantic_status, "Three independent violations exist."),
        ui.Item("Number of scopes:", mk.numeric_options(1, 6), str(len(sp.scopes)), "Global + the bare block + the `if` body."),
        ui.Item("Number of canonical symbols:", mk.numeric_options(0, 8), str(len(canonical)), "Rejected duplicates are not canonical."),
        ui.Item("Number of UNRESOLVED uses:", mk.numeric_options(0, 6), str(len(unresolved)), "Uses with no visible declaration."),
        ui.Item("Independent violation categories:", tuple(sm.DIAGNOSTIC_CATEGORIES[:7]), tuple(sorted({d.category for d in prim})),
                "List each distinct rule that was broken.", multi=True),
        ui.Item("Semantic status AFTER your repairs:", ("ANALYSIS_COMPLETED_CLEAN", "ANALYSIS_COMPLETED_WITH_ERRORS"), after.semantic_status,
                "Re-analysis of your final version decides this, not your intent."),
    ]
    solved = ui.choice_task(ctx.inst, "final", items, check_label="Submit the final review")
    if solved:
        st.markdown(f"Original: parser **{sp.parser_status}**, semantic **{sp.semantic_status}** → repaired ({repair_evidence}): parser **{after.parser_status}**, semantic **{after.semantic_status}**.")
        if st.button("File the semantic review in the Compiler Forge", key=ctx.key("file")):
            summary = sm.summarize(sp)
            forge.set_semantic_language_version(lang.LANGUAGE_VERSION_V1, lang.LANGUAGE_VERSION_V0)
            forge.set_semantic_rules(
                type_rules=f"{len(rules.BINARY_RULES)} binary + {len(rules.UNARY_RULES)} unary operator rules; exact assignment; bool conditions; no implicit conversion",
                scope_rules="lexical block scopes; nearest visible declaration; shadowing in nested scopes; duplicates rejected in one scope",
                name_visibility_rules="a declaration is visible from the end of its statement to the end of its scope",
                diagnostic_rules="PRIMARY vs DEPENDENT diagnostics; UNKNOWN is internal and never a surface type",
            )
            forge.add_semantic_verified_example("capstone_review", sp.source, sp.semantic_status, len(sp.diagnostics))
            if learner_verified:
                # only a repair the learner actually performed and re-ran is recorded as a verified repaired example
                forge.add_semantic_verified_example("capstone_review_repaired", after.source, after.semantic_status, len(after.diagnostics))
            forge.set_last_semantic_audit(summary | {"case_id": FIXTURE})
            forge.record_semantic_review({
                "case_id": FIXTURE, "source_fingerprint": _fingerprint(sp.source), "rules_fingerprint": sm.rules_fingerprint(),
                "parser_status": sp.parser_status, "semantic_status": sp.semantic_status, "after_status": after.semantic_status,
                "scope_count": summary["scope_count"], "symbol_count": summary["symbol_count"], "binding_count": summary["binding_count"],
                "diagnostic_count": summary["diagnostic_count"], "primary_categories": sorted({d.category for d in prim}),
                "repair_steps": max(0, len(versions) - 1) if learner_verified else 0, "learner_verified": learner_verified,
                "repair_evidence": repair_evidence,
                "verified_case_ids": ["capstone_review", "capstone_review_repaired"] if learner_verified else ["capstone_review"],
            })
            forge.record_incident_keyed(
                "cc7_capstone_review", "Semantic Code Review",
                initial_assumption="A program the parser accepted is a program whose meaning is sound.",
                observed_evidence=f"Parser {sp.parser_status}; semantic {sp.semantic_status} with {len(prim)} independent violations: {', '.join(sorted({d.category for d in prim}))}.",
                diagnosis=f"{len(sp.scopes)} scopes, {len(canonical)} canonical symbols, {len(unresolved)} unresolved use(s); a rejected duplicate and a dependent diagnostic were kept separate from the primaries.",
                learning_takeaway="Meaning is established by scopes, symbols, bindings and types together; each violation carries its own evidence, and repairs are verified only by re-running the analyzer.",
                details={"category": "CAPSTONE_REVIEW", "case_id": FIXTURE, "semantic_status": sp.semantic_status, "after_status": after.semantic_status,
                         "primary_findings": sorted({d.category for d in prim}), "learner_verified": learner_verified, "repair_evidence": repair_evidence},
            )
            forge.set_semantic_contract_status("semantic_ready")
            forge.set_arc_status("Arc 7 complete")
            ui.state(ctx.inst)["filed"] = True
        if ui.state(ctx.inst).get("filed"):
            if not learner_verified:
                st.warning("Filed as NOT learner-verified: the repair evidence in this review is analyzer-derived, not a repair you performed in this session. "
                           "Return to 7.8.10-7.8.11 to perform and verify a repair yourself.")
            ui.forge_status_panel()
            ui.mark_done(ctx.inst, NAMESPACE)
    ui.done_caption(ctx.inst, NAMESPACE, "Filed the semantic review: compact summary, verified examples and a canonical incident are now in the Compiler Forge.")


render, is_complete = mk.component(NAMESPACE, {
    "briefing": briefing, "read_source": read_source, "scope_map": scope_map, "symbol_table": symbol_table,
    "predict_bindings": predict_bindings, "predict_types": predict_types, "run_analyzer": run_analyzer,
    "reconcile": reconcile, "locate_violations": locate_violations, "repair_one": repair_one, "rerun": rerun,
    "final_review": final_review,
})
