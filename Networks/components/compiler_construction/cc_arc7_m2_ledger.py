"""Mission 7.2 "Build the Name Ledger": what a compiler actually stores about
declarations. Stage modes (config["mode"]):

    empty_symbol_table 7.2.1    what_belongs 7.2.2      declare_x 7.2.3
    stable_identity 7.2.4       multiple_names 7.2.5    lookup 7.2.6
    duplicate_detection 7.2.7   what_went_wrong 7.2.8   visibility 7.2.9
    ledger_repair 7.2.10        unfamiliar_program 7.2.11
    ledger_checkpoint 7.2.12
"""

from __future__ import annotations

import dataclasses

import streamlit as st

from components.compiler_construction import cc_arc7_ast_v1 as ast1
from components.compiler_construction import cc_arc7_mission_kit as mk
from components.compiler_construction import cc_arc7_semantic_model as sm
from components.compiler_construction import cc_arc7_semantic_queries as Q
from components.compiler_construction import cc_arc7_semantic_visuals as V
from components.compiler_construction import cc_arc7_ui as ui

NAMESPACE = "cc_arc7_m2"


def empty_symbol_table(ctx: mk.Ctx) -> None:
    ctx.header("📒", "The Empty Symbol Table", "The parser produced this AST and nothing else. The ledger below is empty. Predict what it will hold once the analyzer has read the program.")
    sp = ctx.sp("ledger_multi")
    ui.show_source(sp)
    st.code("\n".join(f"{n.node_id}: {Q.node_label(n)}" for n in ast1.walk(sp.ast)), language=None)
    st.caption("SYMBOL LEDGER: (empty)")
    canonical = [s for s in sp.symbols if s.status == sm.SYMBOL_CANONICAL]
    items = [
        ui.PItem("How many rows will the finished ledger contain?", mk.numeric_options(0, 6), str(len(canonical))),
        ui.PItem("How many name USES must the analyzer resolve through it?", mk.numeric_options(0, 6), str(len(sp.bindings))),
    ]
    solved = ui.prediction_task(ctx.inst, "predict", items, reveal=lambda: V.symbol_table(ctx.inst, sp, "reveal"))
    ctx.complete_if(solved, "Predicted the ledger's size, then saw the real one filled in.")


_FIELD_LABELS = {
    "symbol_id": "a unique symbol id", "name": "the name", "declared_type": "the declared type", "scope_id": "the owning scope",
    "declaration_span": "where it was declared", "visibility_start": "where it becomes visible",
}
_DISTRACTORS = ("the value it holds while the program runs", "a machine register", "a memory address", "how many times the loop repeats")


def what_belongs(ctx: mk.Ctx) -> None:
    ctx.header("🧾", "What Belongs in a Symbol?", "A symbol is a record. Choose the fields a semantic analyzer needs to keep - and only those.")
    real = {f.name for f in dataclasses.fields(sm.Symbol)}
    correct = tuple(label for field, label in _FIELD_LABELS.items() if field in real)
    options = tuple(sorted(set(correct) | set(_DISTRACTORS)))
    items = [ui.Item("Select the fields a symbol record must carry:", options, correct,
                     "The analyzer records what it can know from the SOURCE: identity, name, type, owner, site, visibility. Run-time values and machine locations do not exist at this stage.", multi=True)]
    solved = ui.choice_task(ctx.inst, "fields", items)
    ctx.complete_if(solved, "Chose exactly the fields the real symbol record carries.")


def declare_x(ctx: mk.Ctx) -> None:
    ctx.header("✍️", "Declare x", "Construct the first ledger row for `int x = 3;` field by field.")
    sp = ctx.sp("simple_decl")
    ui.show_source(sp)
    s = sp.symbols[0]
    vis_line = mk.line_of(sp, s.visibility_start - 1)
    items = [
        ui.Item("Name:", ("x", "print", "3"), s.name, "The name is the identifier being declared."),
        ui.Item("Declared type:", ("int", "bool"), s.declared_type, "Read the declaration's type keyword."),
        ui.Item("Owning scope:", mk.scope_options(sp), mk.scope_label(sp, sp.scopes[0]), "This declaration is not inside any block."),
        ui.Item("Declaration line:", tuple(f"line {i}" for i in (1, 2)), f"line {mk.line_of(sp, s.declaration_span[0])}", "Use the source display: which line declares x?"),
        ui.Item("Visible from:", ("the start of the program", "before its own initializer", "the end of its declaration statement"),
                "the end of its declaration statement", "A declaration takes effect only after its statement completes, so its own initializer cannot see it."),
    ]
    solved = ui.choice_task(ctx.inst, "row", items, check_label="Check the row")
    ctx.complete_if(solved, "Constructed a complete, correct ledger row.")


def stable_identity(ctx: mk.Ctx) -> None:
    ctx.header("🪪", "Stable Identity", "Two names with the same spelling are still two symbols. Symbols are told apart by identity, not spelling.")
    sp = ctx.sp("shadow_basic")
    ui.show_source(sp)
    ids = {b.symbol_id for b in sp.bindings if b.name == "x"}
    inner_use = next(b for b in sp.bindings if b.name == "x")
    outer_use = [b for b in sp.bindings if b.name == "x"][-1]
    items = [
        ui.PItem("How many distinct symbol identities does the spelling `x` map to?", mk.numeric_options(1, 4), str(len(ids))),
        ui.PItem("The `x` in the block and the `x` after it: same symbol identity?", ("Same identity", "Different identities"),
                 "Same identity" if inner_use.symbol_id == outer_use.symbol_id else "Different identities"),
        ui.PItem("What decides which symbol a use gets?", ("Its spelling alone", "Scope rules and source order"), "Scope rules and source order"),
    ]
    solved = ui.prediction_task(ctx.inst, "identity", items, reveal=lambda: V.symbol_table(ctx.inst, sp, "reveal"))
    ctx.complete_if(solved, "Distinguished symbol identity from spelling using the real ledger.")


def multiple_names(ctx: mk.Ctx) -> None:
    ctx.header("📚", "Multiple Names", "Build the ledger for a program with three declarations.")
    sp = ctx.sp("ledger_multi")
    ui.show_source(sp)
    total = next(s for s in sp.symbols if s.name == "total")
    items = mk.symbol_field_items(sp, sp.symbols) + [
        ui.Item("How many times is `total` used?", mk.numeric_options(0, 3), str(len(total.reference_ids)), "Count uses that bind to it - a declaration is not a use.")]
    solved = ui.choice_task(ctx.inst, "table", items, check_label="Check the ledger")
    ctx.complete_if(solved, "Built a correct multi-row ledger including reference counts.")


def lookup(ctx: mk.Ctx) -> None:
    ctx.header("🔍", "Lookup", "Perform real lookups against the ledger at specific points in this program.")
    sp = ctx.sp("visibility_demo")
    ui.show_source(sp)
    labels = mk.symbol_labels(sp)
    by_name = {s.name: s for s in sp.symbols}
    end = len(sp.source)
    block_pt = sp.source.index("print(c)")
    plan = [("b", "inside the block", sp.scopes[1].scope_id, block_pt), ("c", "inside the block", sp.scopes[1].scope_id, block_pt),
            ("c", "at the end of the program (global scope)", "SC0", end), ("a", "at the end of the program (global scope)", "SC0", end)]
    items = []
    for name, where, scope_id, offset in plan:
        ev = sm.lookup_name(sp.scopes, sp.symbols, name, scope_id, offset)
        actual = labels[ev.matched_symbol_id] if ev.matched_symbol_id else mk.NO_DECLARATION
        opts = tuple(labels[s.symbol_id] for s in sp.symbols) + (mk.NO_DECLARATION,)
        items.append(ui.Item(f"Look up `{name}` {where}:", opts, actual,
                             "Lookup searches the current scope, then each parent; a declaration only counts once it is visible and its scope is still open."))
    solved = ui.choice_task(ctx.inst, "lookups", items, check_label="Check the lookups")
    ctx.complete_if(solved, "Performed four real lookups correctly.")


def duplicate_detection(ctx: mk.Ctx) -> None:
    ctx.header("💥", "Duplicate Detection", "Break the ledger: declare the same name twice in one scope. Predict what the analyzer does with the second declaration.")
    sp = ctx.sp("dup_use")
    ui.show_source(sp)
    canonical = [s for s in sp.symbols if s.status == sm.SYMBOL_CANONICAL]
    use = sp.bindings[0]
    labels = mk.symbol_labels(sp)
    items = [
        ui.PItem("How many canonical ledger rows exist for `x`?", mk.numeric_options(1, 3), str(len(canonical))),
        ui.PItem("Does the second declaration become an equally valid symbol?", ("Yes - both are valid", "No - it is rejected"), "No - it is rejected"),
        ui.PItem("`print(x);` binds to:", tuple(labels[s.symbol_id] for s in sp.symbols) + (mk.UNRESOLVED_UNDECLARED,), labels[use.symbol_id]),
        ui.PItem("The analyzer reports:", tuple(sm.DIAGNOSTIC_CATEGORIES[:7]) + ("no diagnostic",), sp.diagnostics[0].category),
    ]
    solved = ui.prediction_task(ctx.inst, "dup", items, reveal=lambda: V.symbol_table(ctx.inst, sp, "reveal"))
    if solved:
        rej = next(s for s in sp.symbols if s.status == sm.SYMBOL_DUPLICATE_REJECTED)
        mk.file_incident(
            "cc7_duplicate_symbol", "Two Declarations, One Scope", "DUPLICATE_SYMBOL", "dup_use", sp,
            "Declaring a name again simply gives it a new value.",
            f"{rej.symbol_id} repeats `{rej.name}` from {rej.duplicate_of} in scope {rej.scope_id} and is rejected; later uses still bind to {rej.duplicate_of}.",
            "Same scope means duplicate declaration (an error); a nested scope would have meant shadowing (legal).",
            "The first declaration in a scope stays canonical; a repeat is reported, never silently merged or replaced.")
    ctx.complete_if(solved, "Predicted duplicate handling and confirmed it in the real ledger.")


def what_went_wrong(ctx: mk.Ctx) -> None:
    ctx.header("🧐", "What Went Wrong?", "Same name, same scope is one situation. Same name, different scope is another. Classify three programs.")
    fixtures = ("dup_same_scope", "shadow_basic", "sibling_blocks")
    options = ("duplicate declaration (an error)", "shadowing (legal, nested scopes)", "reuse in sibling scopes (legal, unrelated)")
    items = []
    for fid in fixtures:
        sp = ctx.sp(fid)
        st.markdown(f"**{F_title(fid)}**")
        ui.show_plain_source(sp.source, title="")
        if any(d.category == sm.CAT_DUPLICATE for d in sp.diagnostics):
            actual = options[0]
        elif Q.shadow_pairs(sp):
            actual = options[1]
        else:
            actual = options[2]
        items.append(ui.Item(f"Program `{fid}`:", options, actual,
                             "Ask two questions: are the declarations in the SAME scope (duplicate)? If not, is one scope NESTED inside the other (shadowing) or are they siblings?"))
    solved = ui.choice_task(ctx.inst, "classify", items)
    ctx.complete_if(solved, "Told duplicates, shadowing and sibling reuse apart.")


def F_title(fid: str) -> str:
    from components.compiler_construction import cc_arc7_fixtures as F
    return F.get(fid).title


def visibility(ctx: mk.Ctx) -> None:
    ctx.header("👁️", "Visibility", "A declaration is not visible everywhere - it becomes visible at a point. Find where.")
    sp = ctx.sp("visibility_demo")
    ui.show_source(sp)
    n_lines = len(sp.source.split("\n"))
    opts = tuple(f"after line {i}" for i in range(1, n_lines + 1))
    items = []
    for s in sp.symbols:
        end_line = mk.line_of(sp, s.visibility_start - 1)
        items.append(ui.Item(f"`{s.name}` becomes visible:", opts, f"after line {end_line}",
                             "A symbol becomes visible where its declaration STATEMENT ends (after the semicolon), and stays visible to the end of its scope."))
    first_use_b = next(b for b in sp.bindings if b.name == "a")
    items.append(ui.Item("Can the initializer in `int b = a + 1;` see `a`?", ("Yes - a was declared earlier", "No - a is not visible yet"),
                         "Yes - a was declared earlier" if first_use_b.symbol_id else "No - a is not visible yet",
                         "An earlier, completed declaration is visible to later statements."))
    solved = ui.choice_task(ctx.inst, "visibility", items)
    ctx.complete_if(solved, "Located each symbol's visibility point in source order.")


def ledger_repair(ctx: mk.Ctx) -> None:
    ctx.header("🛠️", "Ledger Repair", "This ledger was filled in by someone else. It contains errors. Find and repair them.")
    sp = ctx.sp("typed_mix")
    ui.show_source(sp)
    rows = Q.symbol_rows(sp)
    shown = [dict(r) for r in rows]
    wrong_i = next(i for i, s in enumerate(sp.symbols) if s.declared_type == "bool")
    shown[wrong_i]["Type"] = "int"
    blank_i = len(shown) - 1
    shown[blank_i]["Scope"] = "?"
    st.dataframe([{k: r[k] for k in ("ID", "Name", "Type", "Scope", "Declaration")} for r in shown], hide_index=True, width="stretch")
    labels = [f"row {r['ID']}: {r['Name']}" for r in shown]
    wrong_sym = sp.symbols[wrong_i]
    items = [
        ui.Item("Which row has an INCORRECT type?", tuple(labels), labels[wrong_i], "Check each row's type against its declaration in the source."),
        ui.Item("What is the correct type of that row?", ("int", "bool"), wrong_sym.declared_type, "Read the type keyword in that declaration."),
        ui.Item(f"The missing scope of row {shown[blank_i]['ID']}:", mk.scope_options(sp), mk.scope_label(sp, Q.scope(sp, sp.symbols[blank_i].scope_id)),
                "It is declared outside any block."),
    ]
    solved = ui.choice_task(ctx.inst, "repair", items, check_label="Check the repair")
    ctx.complete_if(solved, "Found the corrupted row and repaired the ledger.")


def unfamiliar_program(ctx: mk.Ctx) -> None:
    ctx.header("🧩", "An Unfamiliar Program", "Nothing here has been seen before. Construct the complete ledger.")
    sp = ctx.sp("transfer_a")
    ui.show_source(sp)
    items = mk.symbol_field_items(sp, sp.symbols)
    pairs = tuple(mk.shadow_label(sp, i, o) for i, o in Q.shadow_pairs(sp))
    all_pairs = tuple(mk.shadow_label(sp, a, b) for a in sp.symbols for b in sp.symbols if a is not b and a.name == b.name)
    items.append(ui.Item("Select every shadowing relationship:", all_pairs, pairs, "Shadowing is a NESTED same-name declaration hiding an enclosing one.", multi=True))
    solved = ui.choice_task(ctx.inst, "ledger", items, check_label="Check the ledger")
    ctx.complete_if(solved, "Built a full ledger for an unseen program, including shadowing.")


def ledger_checkpoint(ctx: mk.Ctx) -> None:
    from components.compiler_construction import cc_forge_state as forge
    ctx.header("🏁", "Name Ledger Checkpoint", "Duplicates, shadowing and several types in one program. The final table must match the analyzer exactly.")
    sp = ctx.sp("ledger_checkpoint")
    ui.show_source(sp)
    items = mk.symbol_field_items(sp, sp.symbols, with_status=True)
    pairs = tuple(mk.shadow_label(sp, i, o) for i, o in Q.shadow_pairs(sp))
    all_pairs = tuple(mk.shadow_label(sp, a, b) for a in sp.symbols for b in sp.symbols if a is not b and a.name == b.name)
    items.append(ui.Item("Select every shadowing relationship:", all_pairs, pairs, "Shadowing is nested; a same-scope repeat is a rejected duplicate instead.", multi=True))
    solved = ui.choice_task(ctx.inst, "checkpoint", items, check_label="Submit the ledger")
    if solved:
        forge.add_semantic_verified_example("ledger_checkpoint", sp.source, sp.semantic_status, len(sp.diagnostics))
    ctx.complete_if(solved, "Submitted a ledger matching the authoritative engine state; saved as a verified example.")


render, is_complete = mk.component(NAMESPACE, {
    "empty_symbol_table": empty_symbol_table, "what_belongs": what_belongs, "declare_x": declare_x, "stable_identity": stable_identity,
    "multiple_names": multiple_names, "lookup": lookup, "duplicate_detection": duplicate_detection, "what_went_wrong": what_went_wrong,
    "visibility": visibility, "ledger_repair": ledger_repair, "unfamiliar_program": unfamiliar_program, "ledger_checkpoint": ledger_checkpoint,
})
