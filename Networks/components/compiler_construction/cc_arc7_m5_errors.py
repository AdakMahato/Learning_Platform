"""Mission 7.5 "Catch the Meaning Errors": from finding errors to explaining
them with evidence. Stage modes:

    syntax_or_semantics 7.5.1   find_the_span 7.5.2        unresolved_identifier 7.5.3
    duplicate_declaration 7.5.4 initializer_mismatch 7.5.5 assignment_mismatch 7.5.6
    invalid_operands 7.5.7      invalid_condition 7.5.8    expected_vs_actual 7.5.9
    fact_vs_suggestion 7.5.10   mixed_error_case 7.5.11    incident_report 7.5.12
"""

from __future__ import annotations

import hashlib

import streamlit as st

from components.compiler_construction import cc_arc7_ast_v1 as ast1
from components.compiler_construction import cc_arc7_fixtures as F
from components.compiler_construction import cc_arc7_mission_kit as mk
from components.compiler_construction import cc_arc7_semantic_model as sm
from components.compiler_construction import cc_arc7_semantic_queries as Q
from components.compiler_construction import cc_arc7_semantic_rules as rules
from components.compiler_construction import cc_arc7_semantic_visuals as V
from components.compiler_construction import cc_arc7_ui as ui

NAMESPACE = "cc_arc7_m5"

CATEGORY_OPTIONS = tuple(sm.DIAGNOSTIC_CATEGORIES)
_PRINCIPLE_CAT = "Name the RULE that was broken: a missing declaration, a repeated one, a type that does not fit, or an operator/condition/assignment that has no matching rule."


def _primary(sp: sm.SemanticProgram, category: str | None = None) -> sm.Diagnostic:
    return next(d for d in Q.primary_diagnostics(sp) if category is None or d.category == category)


def syntax_or_semantics(ctx: mk.Ctx) -> None:
    ctx.header("🧭", "Syntax or Semantics?", "Two programs are wrong, but not in the same way. Classify four programs by what actually rejects them.")
    cases = ("syntax_broken", "semantic_broken", "simple_decl")
    programs = [F.source_of(c) for c in cases] + ["print(3 +);"]
    options = ("syntax error - the parser rejects it", "semantic error - the parser accepts it, the analyzer rejects it", "valid - both stages accept it")
    items = []
    for src in programs:
        sp = sm.analyze_program(src)
        ui.show_plain_source(src, title="")
        if sp.parser_status != "ACCEPTED":
            actual = options[0]
        elif sp.semantic_status == sm.SEMANTIC_STATUS_WITH_ERRORS:
            actual = options[1]
        else:
            actual = options[2]
        items.append(ui.Item(f"`{src}` is:", options, actual,
                             "First ask: is the token sequence a legal program shape (parser)? Only if so, ask whether its names and types make sense (analyzer)."))
    solved = ui.choice_task(ctx.inst, "sortout", items)
    ctx.complete_if(solved, "Separated parser rejection from semantic rejection.")


def find_the_span(ctx: mk.Ctx) -> None:
    ctx.header("📍", "Find the Source Span", "The analyzer reports a location, not just a message. Pick the exact source text it points at.")
    items = []
    for fid in ("init_int_true", "arith_bool", "transfer_a"):
        sp = ctx.sp(fid)
        ui.show_plain_source(sp.source, title=F.get(fid).title)
        d = Q.primary_diagnostics(sp)[0]
        texts = list(dict.fromkeys([ast1.span_text(sp.source, d.span)]
                                   + [snippet for snippet in (ast1.span_text(sp.source, n.span) for n in sp.node_index.values() if n.span) if snippet and len(snippet) < 40]))
        options = tuple(sorted(set(texts)))[:8]
        correct = ast1.span_text(sp.source, d.span)
        if correct not in options:
            options = tuple(sorted(set(options) | {correct}))
        items.append(ui.Item(f"In `{fid}`, the {d.category} diagnostic points at:", options, correct,
                             "The span is the smallest piece of source that CAUSES the problem - not the whole statement."))
    solved = ui.choice_task(ctx.inst, "spans", items)
    ctx.complete_if(solved, "Located each diagnostic's exact source span.")


def unresolved_identifier(ctx: mk.Ctx) -> None:
    ctx.header("👻", "Unresolved Identifier", "`nothing` is never declared. Work out exactly what the analyzer can and cannot conclude.")
    sp = sm.analyze_program("int y = 4;\nprint(nothing + y);")
    ui.show_source(sp)
    d = _primary(sp)
    bd = sp.bindings[0]
    root = Q.expression_roots(sp)[-1]
    items = [
        ui.Item("Diagnostic category:", CATEGORY_OPTIONS, d.category, _PRINCIPLE_CAT),
        ui.Item("How many scopes did the lookup for `nothing` search before giving up?", mk.numeric_options(1, 4), str(len(bd.lookup.searched_scopes)),
                "Count the scopes on the lookup chain from where the name is used - this program has no blocks."),
        ui.Item("The type of `nothing + y` is:", mk.TYPE_OPTIONS, mk.type_choice(sp.expression_types[root.node_id]),
                "The analyzer never invents a type for a name it could not resolve - the expression stays unresolved."),
        ui.Item("Should the analyzer report a SEPARATE primary error for the addition?", ("Yes - the sum is also wrong", "No - it is a consequence of the unresolved name"),
                "No - it is a consequence of the unresolved name", "A downstream uncertainty caused by one root error is a dependent effect, not a second root cause."),
    ]
    solved = ui.choice_task(ctx.inst, "unresolved", items)
    ctx.complete_if(solved, "Explained an unresolved name and its non-fabricated consequences.")


def duplicate_declaration(ctx: mk.Ctx) -> None:
    ctx.header("👥", "Duplicate Declaration", "Read the analyzer's evidence for a repeated name.")
    sp = ctx.sp("dup_use")
    ui.show_source(sp)
    d = _primary(sp, sm.CAT_DUPLICATE)
    labels = mk.symbol_labels(sp)
    canonical = next(s for s in sp.symbols if s.status == sm.SYMBOL_CANONICAL)
    items = [
        ui.Item("Diagnostic category:", CATEGORY_OPTIONS, d.category, _PRINCIPLE_CAT),
        ui.Item("Which declaration is the canonical symbol?", tuple(labels[s.symbol_id] for s in sp.symbols), labels[canonical.symbol_id],
                "The FIRST declaration in a scope stays canonical."),
        ui.Item("Which declaration does `print(x);` use?", tuple(labels[s.symbol_id] for s in sp.symbols), labels[sp.bindings[0].symbol_id],
                "Uses always bind to the canonical symbol, never to a rejected duplicate."),
        ui.Item("Is this the same situation as shadowing?", ("Yes - the second x shadows the first", "No - shadowing needs a NESTED scope"),
                "No - shadowing needs a NESTED scope", "Same scope = duplicate. Nested scope = shadowing."),
    ]
    solved = ui.choice_task(ctx.inst, "dup", items)
    ctx.complete_if(solved, "Explained a duplicate declaration with its evidence.")


def initializer_mismatch(ctx: mk.Ctx) -> None:
    ctx.header("🔀", "Initializer Type Mismatch", "`bool ready = 3;` - read the expected and actual types straight from the evidence.")
    sp = ctx.sp("init_bool_3")
    ui.show_source(sp)
    d = _primary(sp)
    items = [
        ui.Item("Diagnostic category:", CATEGORY_OPTIONS, d.category, _PRINCIPLE_CAT),
        ui.Item("EXPECTED type:", ("int", "bool"), d.expected, "The declaration states the type it requires."),
        ui.Item("ACTUAL type:", ("int", "bool"), d.actual, "Type the initializer expression itself."),
        ui.Item("Does ForgeLang convert an int to a bool automatically?", ("Yes - non-zero becomes true", "No - there are no implicit conversions"),
                "No - there are no implicit conversions", "Assignment needs an exact type match."),
    ]
    solved = ui.choice_task(ctx.inst, "init", items)
    ctx.complete_if(solved, "Read expected and actual types from an initializer mismatch.")


def assignment_mismatch(ctx: mk.Ctx) -> None:
    ctx.header("📥", "Assignment Type Mismatch", "The declaration was fine. A LATER assignment breaks the rule.")
    sp = ctx.sp("assign_mismatch")
    ui.show_source(sp)
    d = _primary(sp)
    items = [
        ui.Item("Diagnostic category:", CATEGORY_OPTIONS, d.category, _PRINCIPLE_CAT + " An assignment statement has its own category."),
        ui.Item("EXPECTED type (the target's declared type):", ("int", "bool"), d.expected, "The target's type was fixed at its declaration."),
        ui.Item("ACTUAL type (the assigned value):", ("int", "bool"), d.actual, "Type the right-hand side."),
        ui.Item("Which line holds the problem?", tuple(f"line {i}" for i in (1, 2)), f"line {mk.line_of(sp, d.span[0])}", "Follow the diagnostic's span."),
    ]
    solved = ui.choice_task(ctx.inst, "assign", items)
    ctx.complete_if(solved, "Explained an assignment mismatch and located it.")


def invalid_operands(ctx: mk.Ctx) -> None:
    ctx.header("🚫", "Invalid Operand Types", "The operator exists, but not for these operands. Which operand is at fault?")
    items = []
    for fid in ("and_int_bool", "arith_bool"):
        sp = ctx.sp(fid)
        ui.show_plain_source(sp.source, title="")
        d = _primary(sp)
        tr = sp.expression_types[d.primary_node_id]
        app = rules.apply_operator(tr.operator, tr.operand_types)
        opts = ("left operand", "right operand", "both operands")
        actual = {(0,): opts[0], (1,): opts[1], (0, 1): opts[2]}[tuple(app.bad_operand_indices)]
        items.append(ui.Item(f"In `{sp.source[:-1]}`, the operand that has no rule is the:", opts, actual,
                             "Check each operand against the operator's signature; some fail alone, some only fail together."))
        items.append(ui.Item(f"The signature `{tr.operator}` requires:", tuple(sorted({r.signature for r in rules.BINARY_RULES if r.operator in ("&&", "+")})),
                             app.expected_signatures[0], "Read the rule table for that operator."))
    solved = ui.choice_task(ctx.inst, "ops", items)
    ctx.complete_if(solved, "Identified faulty operands against the real rule table.")


def invalid_condition(ctx: mk.Ctx) -> None:
    ctx.header("🚦", "Invalid Condition", "`if (3)` compiles in some languages. Not here.")
    sp = ctx.sp("cond_int")
    ui.show_source(sp)
    d = _primary(sp)
    items = [
        ui.Item("Diagnostic category:", CATEGORY_OPTIONS, d.category, _PRINCIPLE_CAT),
        ui.Item("Type of the condition:", ("int", "bool"), d.actual, "Type the expression inside the parentheses."),
        ui.Item("Type an `if` condition must have:", ("int", "bool"), d.expected, "Conditions choose a branch, so they must be Boolean."),
        ui.Item("Which repair keeps the intent of 'run when non-zero'?", ("Wrap the number in `!`", "Compare it, e.g. `3 != 0`", "Nothing - the program is fine"), "Compare it, e.g. `3 != 0`",
                "Produce a real bool with a comparison; `!` needs a bool too."),
    ]
    solved = ui.choice_task(ctx.inst, "cond", items)
    ctx.complete_if(solved, "Explained an invalid condition and a legal alternative.")


def expected_vs_actual(ctx: mk.Ctx) -> None:
    ctx.header("⚖️", "Expected vs Actual", "Three different diagnostics each state what was expected and what was found. Match them.")
    sp = ctx.sp("capstone_review")
    ui.show_source(sp)
    prim = Q.primary_diagnostics(sp)
    pairs = tuple(f"expected: {d.expected}  |  actual: {d.actual}" for d in prim)
    items = [ui.Item(f"{d.diagnostic_id} {d.category} at `{ast1.span_text(sp.source, d.span)}`:", pairs, f"expected: {d.expected}  |  actual: {d.actual}",
                     "Each category expects something different: a declaration, a unique name, or a type signature.") for d in prim]
    solved = ui.choice_task(ctx.inst, "pairs", items)
    ctx.complete_if(solved, "Matched three diagnostics to their expected/actual evidence.")


def fact_vs_suggestion(ctx: mk.Ctx) -> None:
    ctx.header("📑", "Fact vs Suggestion", "Evidence comes first. A repair idea is optional. A claim about what the programmer MEANT is neither.")
    sp = ctx.sp("init_int_true")
    ui.show_source(sp)
    d = _primary(sp)
    options = ("Fact (evidence)", "Optional suggestion", "Guess about intent - not allowed as a fact")
    items = [
        ui.Item(f"\"{d.fact}\"", options, options[0], "A fact states what the analyzer OBSERVED."),
        ui.Item(f"\"{d.suggestion}\"", options, options[1], "A suggestion offers a possible repair and says it is optional."),
        ui.Item("\"You probably meant to write a bool.\"", options, options[2], "The analyzer cannot know intent; stating it as fact would be fabrication."),
    ]
    solved = ui.choice_task(ctx.inst, "facts", items)
    ctx.complete_if(solved, "Separated evidence, optional suggestions and unjustified guesses about intent.")


def mixed_error_case(ctx: mk.Ctx) -> None:
    ctx.header("🧩", "Mixed-Error Case", "One program, several problems. Some are independent root causes; some are consequences. Decide before the radar opens.")
    sp = ctx.sp("mixed_errors")
    ui.show_source(sp)
    prim = Q.primary_diagnostics(sp)
    # labels carry only WHERE the diagnostic points - never its category or dependency status
    labels = {d.diagnostic_id: f"{d.diagnostic_id} at `{ast1.span_text(sp.source, d.span)}` (line {mk.line_of(sp, d.span[0])})" for d in sp.diagnostics}
    items = [
        ui.Item("Select every INDEPENDENT primary problem:", tuple(labels.values()), tuple(labels[d.diagnostic_id] for d in prim),
                "A dependent diagnostic exists only because an earlier error left something unresolved.", multi=True),
        ui.Item("How many dependent diagnostics does the analyzer report?", mk.numeric_options(0, 5), str(len(Q.dependent_diagnostics(sp))),
                "Count diagnostics whose status is DEPENDENT."),
    ]
    solved = ui.choice_task(ctx.inst, "mixed", items)
    if solved:
        V.diagnostic_radar(ctx.inst, sp, "radar")
    ctx.complete_if(solved, "Separated independent errors from dependent consequences.")


def incident_report(ctx: mk.Ctx) -> None:
    from components.compiler_construction import cc_forge_state as forge
    ctx.header("📝", "Semantic Incident Report", "Compile structured evidence for one semantic incident. The report enters the canonical Compiler Incident Log.")
    sp = ctx.sp("transfer_a")
    ui.show_source(sp)
    d = _primary(sp)
    items = [
        ui.Item("Category:", CATEGORY_OPTIONS, d.category, _PRINCIPLE_CAT),
        ui.Item("Location (source text):", tuple(sorted({ast1.span_text(sp.source, d.span), "limit", "ok", "print(limit)", "limit == 3"})), ast1.span_text(sp.source, d.span),
                "The span points at the smallest offending source text."),
        ui.Item("Expected type:", ("int", "bool"), d.expected, "The assignment target's declared type."),
        ui.Item("Actual type:", ("int", "bool"), d.actual, "The type of the assigned value."),
        ui.Item("Dependency status:", ("PRIMARY", "DEPENDENT"), d.dependency_status, "Nothing upstream caused this - it is a root cause."),
        ui.Item("Which symbol is the target?", tuple(mk.symbol_labels(sp).values()) + (mk.NO_DECLARATION,), mk.symbol_labels(sp)[d.related_symbol_id],
                "Follow the assignment target through the scope chain: the nearest visible declaration wins."),
    ]
    solved = ui.choice_task(ctx.inst, "report", items, check_label="Verify the report")
    if solved:
        key = "cc7_report_" + hashlib.sha1(sp.source.encode("utf-8")).hexdigest()[:8]
        if st.button("File the incident report in the Compiler Incident Log", key=ctx.key("file")):
            forge.record_incident_keyed(
                key, "Semantic Incident: Assignment Type Mismatch",
                initial_assumption="If the parser accepted the program, its assignments must be fine.",
                observed_evidence=f"{d.category}: {d.fact}",
                diagnosis=f"{d.category} ({d.dependency_status}); expected {d.expected}, actual {d.actual}; scope {d.related_scope_id}.",
                learning_takeaway="Syntactic acceptance says nothing about type correctness; the analyzer's evidence names the rule that failed.",
                details={"category": "TYPE_MISMATCH", "case_id": "transfer_a", "semantic_status": sp.semantic_status,
                         "primary_findings": [d.category], "verified": True},
            )
            ui.state(ctx.inst)["filed"] = True
            ui.mark_done(ctx.inst, NAMESPACE)
        if ui.state(ctx.inst).get("filed"):
            ui.mark_done(ctx.inst, NAMESPACE)
    ui.done_caption(ctx.inst, NAMESPACE, "Filed a structured semantic incident report in the canonical Compiler Incident Log.")


render, is_complete = mk.component(NAMESPACE, {
    "syntax_or_semantics": syntax_or_semantics, "find_the_span": find_the_span, "unresolved_identifier": unresolved_identifier,
    "duplicate_declaration": duplicate_declaration, "initializer_mismatch": initializer_mismatch, "assignment_mismatch": assignment_mismatch,
    "invalid_operands": invalid_operands, "invalid_condition": invalid_condition, "expected_vs_actual": expected_vs_actual,
    "fact_vs_suggestion": fact_vs_suggestion, "mixed_error_case": mixed_error_case, "incident_report": incident_report,
})
