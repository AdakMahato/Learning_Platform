"""Mission 7.7 "Build the Semantic Pass": semantic analysis as a sequence of
real compiler work over one program (`pass_demo`). Stage modes:

    meaning_is_missing 7.7.1   build_scopes 7.7.2        collect_declarations 7.7.3
    resolve_names 7.7.4        compute_types 7.7.5       check_statements 7.7.6
    collect_diagnostics 7.7.7  inspect_dependencies 7.7.8  repair_one 7.7.9
    rerun_pass 7.7.10          whole_audit 7.7.11        forge_checkpoint 7.7.12
"""

from __future__ import annotations

import streamlit as st

from components.compiler_construction import cc_arc7_ast_v1 as ast1
from components.compiler_construction import cc_arc7_language_v1 as lang
from components.compiler_construction import cc_arc7_mission_kit as mk
from components.compiler_construction import cc_arc7_semantic_model as sm
from components.compiler_construction import cc_arc7_semantic_queries as Q
from components.compiler_construction import cc_arc7_semantic_rules as rules
from components.compiler_construction import cc_arc7_semantic_visuals as V
from components.compiler_construction import cc_arc7_ui as ui

NAMESPACE = "cc_arc7_m7"
FIXTURE = "pass_demo"


def _phase_reveal(ctx: mk.Ctx, sp: sm.SemanticProgram, phase: str):
    def reveal() -> None:
        events = [e for e in sp.trace if e.phase == phase]
        with st.expander(f"{phase}: {len(events)} real trace event(s)", expanded=True):
            for e in events[:30]:
                st.caption(f"{e.index}. {e.kind}: {e.detail}")
    return reveal


def meaning_is_missing(ctx: mk.Ctx) -> None:
    ctx.header("🕳️", "Meaning Is Missing", "The parser gave us this AST and nothing more. Predict how much MEANING the analyzer still has to establish.")
    sp = ctx.sp(FIXTURE)
    ui.show_source(sp)
    st.code("\n".join(f"{n.node_id}: {Q.node_label(n)}" for n in ast1.walk(sp.ast)), language=None)
    canonical = [s for s in sp.symbols if s.status == sm.SYMBOL_CANONICAL]
    items = [
        ui.PItem("How many scopes will it build?", mk.numeric_options(1, 5), str(len(sp.scopes))),
        ui.PItem("How many symbols will it collect?", mk.numeric_options(0, 6), str(len(canonical))),
        ui.PItem("How many name uses must it resolve?", mk.numeric_options(0, 8), str(len(sp.bindings))),
        ui.PItem("How many diagnostics will it produce (all kinds)?", mk.numeric_options(0, 6), str(len(sp.diagnostics))),
    ]
    solved = ui.prediction_task(ctx.inst, "predict", items, reveal=lambda: V.semantic_pass_timeline(ctx.inst, sp, "reveal"))
    ctx.complete_if(solved, "Predicted the analyzer's workload from the AST alone, then saw the real pass timeline.")


def build_scopes(ctx: mk.Ctx) -> None:
    ctx.header("1️⃣", "Pass 1 - Build Scopes", "The first pass walks the AST and builds the scope tree. Predict its result.")
    sp = ctx.sp(FIXTURE)
    ui.show_source(sp)
    items = []
    for sc in sp.scopes[1:]:
        items.append(ui.PItem(f"Parent of the block starting on line {mk.line_of(sp, sc.span[0])}:", tuple(mk.scope_label(sp, s) for s in sp.scopes),
                              mk.scope_label(sp, Q.scope(sp, sc.parent_scope_id))))
    items.append(ui.PItem("Total number of scopes:", mk.numeric_options(1, 5), str(len(sp.scopes))))
    solved = ui.prediction_task(ctx.inst, "scopes", items, reveal=_phase_reveal(ctx, sp, "SCOPES"))
    ctx.complete_if(solved, "Predicted pass 1's output and compared it with the real scope events.")


def collect_declarations(ctx: mk.Ctx) -> None:
    ctx.header("2️⃣", "Pass 2 - Collect Declarations", "The second pass creates a symbol for each declaration and notes shadowing.")
    sp = ctx.sp(FIXTURE)
    ui.show_source(sp)
    labels = mk.symbol_labels(sp)
    inner = next(s for s in sp.symbols if s.shadowed_symbol_id)
    items = [
        ui.PItem("How many symbols are created?", mk.numeric_options(0, 6), str(len(sp.symbols))),
        ui.PItem("Which declaration shadows another?", tuple(labels[s.symbol_id] for s in sp.symbols) + ("none",), labels[inner.symbol_id]),
        ui.PItem("What does it shadow?", tuple(labels[s.symbol_id] for s in sp.symbols) + ("nothing",), labels[inner.shadowed_symbol_id]),
        ui.PItem("Type of the inner `limit`:", ("int", "bool"), inner.declared_type),
    ]
    solved = ui.prediction_task(ctx.inst, "decls", items, reveal=lambda: V.symbol_table(ctx.inst, sp, "reveal"))
    ctx.complete_if(solved, "Predicted pass 2's symbol table and shadowing relation.")


def resolve_names(ctx: mk.Ctx) -> None:
    ctx.header("3️⃣", "Pass 3 - Resolve Names", "The third pass looks up every use. Predict each binding.")
    sp = ctx.sp(FIXTURE)
    ui.show_source(sp)
    solved = ui.prediction_task(ctx.inst, "bind", mk.bind_pitems(sp), reveal=lambda: V.cross_reference_graph(ctx.inst, sp, "reveal"))
    ctx.complete_if(solved, "Predicted pass 3's bindings and saw the real cross-reference graph.")


def compute_types(ctx: mk.Ctx) -> None:
    ctx.header("4️⃣", "Pass 4 - Compute Expression Types", "The fourth pass types every expression, using the bindings just built.")
    sp = ctx.sp(FIXTURE)
    ui.show_source(sp)
    roots = [r for r in Q.expression_roots(sp)]
    solved = ui.prediction_task(ctx.inst, "types", mk.type_pitems(sp, roots), reveal=lambda: V.expression_type_inspector(ctx.inst, sp, "reveal"))
    ctx.complete_if(solved, "Predicted every statement-level expression type.")


def check_statements(ctx: mk.Ctx) -> None:
    ctx.header("5️⃣", "Pass 5 - Check Statements", "The fifth pass applies contextual rules: initializers, assignments, conditions, print.")
    sp = ctx.sp(FIXTURE)
    ui.show_source(sp)
    options = ("OK", "ERROR - a rule is broken", "UNVERIFIABLE - blocked by an earlier problem")
    lab = {"OK": options[0], "ERROR": options[1], "UNVERIFIABLE": options[2]}
    items = [ui.PItem(f"{r.kind} check on `{ast1.span_text(sp.source, r.span)}` ({r.check}):", options, lab[r.status]) for r in sp.statement_results]

    def reveal() -> None:
        st.markdown("**Real statement results**")
        for r in sp.statement_results:
            st.caption(f"{r.kind} / {r.check}: {r.status} - {r.detail}")

    solved = ui.prediction_task(ctx.inst, "stmts", items, reveal=reveal)
    ctx.complete_if(solved, "Predicted each statement check's outcome.")


def collect_diagnostics(ctx: mk.Ctx) -> None:
    ctx.header("6️⃣", "Pass 6 - Collect Diagnostics", "The last pass turns failures into structured diagnostics.")
    sp = ctx.sp(FIXTURE)
    ui.show_source(sp)
    items = [
        ui.PItem("Number of PRIMARY diagnostics:", mk.numeric_options(0, 6), str(len(Q.primary_diagnostics(sp)))),
        ui.PItem("Number of DEPENDENT diagnostics:", mk.numeric_options(0, 6), str(len(Q.dependent_diagnostics(sp)))),
        ui.PItem("Semantic status:", ("ANALYSIS_COMPLETED_CLEAN", "ANALYSIS_COMPLETED_WITH_ERRORS", "NOT_ANALYZED"), sp.semantic_status),
    ]
    solved = ui.prediction_task(ctx.inst, "diags", items, reveal=lambda: V.diagnostic_radar(ctx.inst, sp, "reveal"))
    ctx.complete_if(solved, "Predicted the final diagnostic counts and semantic status.")


def inspect_dependencies(ctx: mk.Ctx) -> None:
    ctx.header("🔗", "Inspect Dependencies", "Not every diagnostic is a root cause. Classify each, and trace each dependent one to its cause.")
    sp = ctx.sp(FIXTURE)
    ui.show_source(sp)
    items = []
    for d in sp.diagnostics:
        items.append(ui.Item(f"{d.diagnostic_id} at `{ast1.span_text(sp.source, d.span)}` (line {mk.line_of(sp, d.span[0])}):", ("PRIMARY", "DEPENDENT"), d.dependency_status,
                             "A dependent diagnostic exists only because something upstream is unresolved."))
        if d.dependency_status == sm.DEP_DEPENDENT:
            items.append(ui.Item(f"Which diagnostic causes {d.diagnostic_id}?", tuple(x.diagnostic_id for x in sp.diagnostics if x.diagnostic_id != d.diagnostic_id),
                                 d.caused_by[0], "Follow the unresolved name or type back to the primary error that left it unresolved."))
    solved = ui.choice_task(ctx.inst, "deps", items)
    if solved:
        mk.file_incident(
            "cc7_semantic_cascade", "One Cause, Several Symptoms", "SEMANTIC_CASCADE", FIXTURE, sp,
            "Every diagnostic in the list is a separate root cause.",
            f"{len(Q.primary_diagnostics(sp))} primary and {len(Q.dependent_diagnostics(sp))} dependent diagnostic(s); the dependent one traces back to an unresolved name.",
            "A dependent diagnostic exists only because an upstream error left an operand unresolved; the analyzer did not invent a type for it.",
            "Separate root causes from their consequences, and never fabricate a downstream type after an earlier failure.")
    ctx.complete_if(solved, "Classified diagnostics and traced dependencies to their primary causes.")


def repair_one(ctx: mk.Ctx) -> None:
    ctx.header("🛠️", "Repair One Semantic Problem", "Choose ONE controlled edit. The whole pipeline re-runs; the repair counts only if the analyzer agrees.")
    sp = ctx.sp(FIXTURE)
    solved, _ = ui.repair_task(ctx.inst, "repair", sp, min_improving=1)
    ctx.complete_if(solved, "Made one edit that the real pipeline confirmed as an improvement.")


def rerun_pass(ctx: mk.Ctx) -> None:
    ctx.header("🔁", "Re-run the Semantic Pass", "Keep repairing and re-running until the analyzer reports a clean result. Each re-run is the full pipeline again.")
    sp = ctx.sp(FIXTURE)
    solved, current = ui.repair_task(ctx.inst, "rerun", sp, require_clean=True, min_improving=2)
    if current.analyzed:
        V.semantic_pass_timeline(ctx.inst, current, "current")
    ctx.complete_if(solved, "Re-ran the full semantic pass until it completed clean.")


def whole_audit(ctx: mk.Ctx) -> None:
    ctx.header("🔬", "Whole-Program Semantic Audit", "An unfamiliar program with an unresolved name beside valid work. Audit the whole result.")
    sp = ctx.sp("transfer_b")
    ui.show_source(sp)
    canonical = [s for s in sp.symbols if s.status == sm.SYMBOL_CANONICAL]
    unresolved = [b for b in sp.bindings if b.symbol_id is None]
    items = [
        ui.Item("Parser status:", ("ACCEPTED", "REJECTED"), sp.parser_status, "The parser looks only at shape."),
        ui.Item("Number of scopes:", mk.numeric_options(1, 4), str(len(sp.scopes)), "Count the global scope and every block."),
        ui.Item("Number of symbols:", mk.numeric_options(0, 6), str(len(canonical)), "One per declaration."),
        ui.Item("Number of UNRESOLVED uses:", mk.numeric_options(0, 6), str(len(unresolved)), "Uses that could not bind to any visible declaration."),
        ui.Item("Number of PRIMARY diagnostics:", mk.numeric_options(0, 6), str(len(Q.primary_diagnostics(sp))), "Independent root causes only."),
        ui.Item("Type of `scaled` (declared `int scaled = base * factor;`):", ("int", "bool", "unresolved"), "int",
                "A symbol's type is what its DECLARATION states - the initializer's trouble does not change it."),
        ui.Item("Semantic status:", ("ANALYSIS_COMPLETED_CLEAN", "ANALYSIS_COMPLETED_WITH_ERRORS"), sp.semantic_status, "Any diagnostic means errors."),
    ]
    solved = ui.choice_task(ctx.inst, "audit", items, check_label="Submit the audit")
    ctx.complete_if(solved, "Audited a whole program's semantic result.")


def forge_checkpoint(ctx: mk.Ctx) -> None:
    from components.compiler_construction import cc_forge_state as forge
    ctx.header("💾", "Forge Semantic Checkpoint", "Record what the Compiler Forge should remember from this arc so far - compactly. Then persist it.")
    sp = ctx.sp(FIXTURE)
    options_persist = ("the language version and its extension base", "the rule-family labels", "a verified example's source and status", "a compact audit summary",
                       "the currently selected symbol", "the full analysis trace", "the widget state of every visual")
    correct = options_persist[:4]
    items = [
        ui.Item("Language version adopted by the semantic contract:", ("FL-0", "FL-1", "FL-2"), lang.LANGUAGE_VERSION_V1, "Arc 7 adopts the V1 extension."),
        ui.Item("It EXTENDS (never replaces):", ("FL-0", "FL-1", "nothing"), lang.LANGUAGE_VERSION_V0, "The V0 contract stays frozen; V1 is V0 plus a delta."),
        ui.Item("Select everything that belongs in the persistent record:", options_persist, correct,
                "Persist durable, compact facts. Transient selection, traces and widget state are re-derivable or worthless later.", multi=True),
    ]
    solved = ui.choice_task(ctx.inst, "checkpoint", items, check_label="Verify the checkpoint plan")
    if solved:
        if st.button("Persist the semantic checkpoint to the Compiler Forge Project", key=ctx.key("persist")):
            forge.set_semantic_language_version(lang.LANGUAGE_VERSION_V1, lang.LANGUAGE_VERSION_V0)
            forge.set_semantic_rules(
                type_rules=f"{len(rules.BINARY_RULES)} binary + {len(rules.UNARY_RULES)} unary operator rules; exact assignment; bool conditions; no implicit conversion",
                scope_rules="lexical block scopes; nearest visible declaration; shadowing in nested scopes; duplicates rejected in one scope",
                name_visibility_rules="a declaration is visible from the end of its statement to the end of its scope",
                diagnostic_rules="PRIMARY vs DEPENDENT diagnostics; UNKNOWN is internal and never a surface type",
            )
            forge.add_semantic_verified_example("pass_demo", sp.source, sp.semantic_status, len(sp.diagnostics))
            forge.set_last_semantic_audit(sm.summarize(sp) | {"case_id": FIXTURE})
            ui.state(ctx.inst)["persisted"] = True
        if ui.state(ctx.inst).get("persisted"):
            ui.forge_status_panel()
            ui.mark_done(ctx.inst, NAMESPACE)
    ui.done_caption(ctx.inst, NAMESPACE, "Persisted a compact semantic checkpoint (language version, rules, verified example, audit) to the Compiler Forge Project.")


render, is_complete = mk.component(NAMESPACE, {
    "meaning_is_missing": meaning_is_missing, "build_scopes": build_scopes, "collect_declarations": collect_declarations,
    "resolve_names": resolve_names, "compute_types": compute_types, "check_statements": check_statements,
    "collect_diagnostics": collect_diagnostics, "inspect_dependencies": inspect_dependencies, "repair_one": repair_one,
    "rerun_pass": rerun_pass, "whole_audit": whole_audit, "forge_checkpoint": forge_checkpoint,
})
