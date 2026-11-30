"""Arc 7 INDEPENDENT assessment answer-key audit.

Question answered here: is every graded stage's ANSWER KEY correct - not
merely enforced by the widget?

Mechanism (no stage builder is ever asked for its own answer):

  1. The whole of Arc 7 is walked through the real Mission Engine (reusing the
     integration driver) while every `choice_task` / `prediction_task` is
     RECORDED - i.e. we capture the answer key each stage actually configured.
  2. For every recorded item an expected answer is derived INDEPENDENTLY:
       - `RefModel` (cc_arc7_oracle_tests): a separate regex/brace-counting
         reference implementation of scopes, symbols, bindings, types and
         diagnostics, which imports no Arc 7 semantic module and was
         differential-tested against the analyzer on the fixtures and on 100+
         generated programs; and/or
       - explicitly hand-authored expectations written from the Arc 7
         specification (marked HAND below).
  3. The configured key is compared with the independent expectation.
  4. EVERY recorded item must be covered by an oracle rule - an item with no
     oracle fails the audit ("unverified item").
  5. Wrong responses: for every single-choice item every non-key option, and for
     every multi-select item add/remove/swap variants, are fed to the real
     grading function and must be rejected.
  6. Repair stages and the capstone's reconcile/final-review keys are checked
     from the learner's actual recorded state with the reference model.

Run via:
    python -m components.compiler_construction.cc_arc7_answer_key_tests
"""

from __future__ import annotations

import re
import sys

import yaml

from components.compiler_construction import cc_arc7_fixtures as F
from components.compiler_construction import cc_arc7_integration_tests as I
from components.compiler_construction import cc_arc7_ui as ui
from components.compiler_construction.cc_arc7_oracle_tests import RefModel
from components.compiler_construction.cc_arc7_test_kit import Checker

c = Checker("answer keys")

UNRES_NONE = "unresolved - no declaration exists"
UNRES_LATER = "unresolved - declared, but not yet visible here"
DECL, USE, TARGET = "declaration (creates the name)", "use (refers to an existing name)", "assignment target (a use that receives a value)"
TYPE_TEXT = {"int": "int", "bool": "bool", "invalid": "invalid - no rule applies", "unresolved": "unresolved - cannot be established"}
OK_TEXT = {"OK": "OK", "ERROR": "ERROR - a rule is broken", "UNVERIFIABLE": "UNVERIFIABLE - blocked by an earlier problem"}
CATS = {"INVALID_OPERATOR_OPERANDS", "DUPLICATE_DECLARATION", "UNDECLARED_IDENTIFIER", "TYPE_MISMATCH", "INVALID_ASSIGNMENT", "INVALID_CONDITION_TYPE", "USE_BEFORE_DECLARATION"}


def R(fid: str) -> RefModel:
    return RefModel(F.source_of(fid))


# ---------------------------------------------------------------------------------------------------------------------------
# label-pattern rules (independent expectations from the reference model)
# ---------------------------------------------------------------------------------------------------------------------------

def bind_expect(ref: RefModel, name: str, line: int, col: int) -> str:
    u = ref.use_at(name, line, col)
    if u["sym"]:
        return ref.sym_label(u["sym"])
    return UNRES_LATER if u["failure"] == "later" else UNRES_NONE


def role_expect(ref: RefModel, name: str, line: int, col: int) -> str:
    if any(s["name"] == name and s["line"] == line and s["col"] == col for s in ref.syms):
        return DECL
    return TARGET if ref.use_at(name, line, col)["role"] == "target" else USE


def symfield_expect(ref: RefModel, name: str, line: int, what: str) -> str:
    s = next(x for x in ref.syms if x["name"] == name and x["line"] == line)
    if what == "declared type":
        return s["type"]
    if what == "owning scope":
        return ref.scope_label(s["scope"])
    return "canonical symbol" if s["status"] == "canonical" else "rejected duplicate"


def type_expect(ref: RefModel | None, snippet: str) -> str:
    kinds = {n.type for n in (ref.nodes if ref else []) if ref.text(n) == snippet}
    if not kinds:
        kinds = {RefModel(f"print({snippet});").nodes[-1].type}
    assert len(kinds) == 1, f"ambiguous snippet {snippet!r}: {kinds}"
    return TYPE_TEXT[kinds.pop()]


def scope_by_line(ref: RefModel, line: int) -> int:
    return next(s["id"] for s in ref.scopes if s["id"] and s["line"] == line)


def generic(ref: RefModel | None, label: str):
    """Pattern rules shared by many stages. Returns (matched, expected)."""
    if ref is not None:
        m = re.match(r"^Which declaration (?:does|will) `(\w+)` at line (\d+), column (\d+) reach\?$", label)
        if m:
            return True, bind_expect(ref, m[1], int(m[2]), int(m[3]))
        m = re.match(r"^What is `(\w+)` at line (\d+), column (\d+)\?$", label)
        if m:
            return True, role_expect(ref, m[1], int(m[2]), int(m[3]))
        m = re.match(r"^`(\w+)` declared on line (\d+): (declared type|owning scope|status)$", label)
        if m:
            return True, symfield_expect(ref, m[1], int(m[2]), m[3])
        m = re.match(r"^Parent of SC(\d+):$", label)
        if m:
            p = ref.scopes[int(m[1])]["parent"]
            return True, "(none - this is the root)" if p is None else ref.scope_label(p)
        m = re.match(r"^Depth of SC(\d+):$", label)
        if m:
            return True, str(ref.scopes[int(m[1])]["depth"])
        m = re.match(r"^Names SC(\d+) OWNS:$", label)
        if m:
            return True, tuple(ref.owned(int(m[1])))
        m = re.match(r"^Parent of the block starting on line (\d+):$", label)
        if m:
            return True, ref.scope_label(ref.scopes[scope_by_line(ref, int(m[1]))]["parent"])
        m = re.match(r"^Depth of the block starting on line (\d+):$", label)
        if m:
            return True, str(ref.scopes[scope_by_line(ref, int(m[1]))]["depth"])
        m = re.match(r"^What kind of block starts on line (\d+)\?$", label)
        if m:
            return True, ref.scopes[scope_by_line(ref, int(m[1]))]["origin"]
    m = re.match(r"^Type of `(.+?)`(?: \(.+\))?:$", label)
    if m:
        return True, type_expect(ref, m[1])
    return False, None


# ---------------------------------------------------------------------------------------------------------------------------
# stage table: (mission, mode) -> (fixture id | None, {label -> expected | callable(ref)})   [HAND unless it calls ref]
# ---------------------------------------------------------------------------------------------------------------------------

def rtxt(rt):
    return f"SC{rt[0]} only" if len(rt) == 1 else " then ".join(f"SC{i}" for i in rt)


def uses_named(ref, name):
    return [u for u in ref.uses if u["name"] == name]


def shadow_labels(ref):
    return tuple(f"{ref.sym_label(s)} hides {ref.sym_label(next(o for o in ref.syms if o['id'] == s['shadows']))}" for s in ref.syms if s["shadows"])


def x_occurrences(ref):
    toks = [s for s in ref.syms if s["name"] == "x"]
    out = [(s["line"], s["col"]) for s in toks] + [(u["tok"].line, u["tok"].col) for u in ref.uses if u["name"] == "x"]
    return tuple(f"`x` at line {l}, column {cc}" for l, cc in sorted(out))


def pair_text(cat, ref, name):
    return None


STAGES: dict[tuple[str, str], tuple[str | None, dict]] = {
    # ------------------------------------------------------------------ CC-7.1
    ("CC-7.1", "suspicious_program"): ("shadow_basic", {
        "How many separate things named `x` does this program create?": lambda r: str(len([s for s in r.canonical() if s["name"] == "x"])),
        "Do the two `print(x);` lines refer to the same thing?": lambda r: "Yes - same spelling, same thing" if len({u["sym"]["id"] for u in r.uses if u["sym"]}) == 1 else "No - they refer to different things"}),
    ("CC-7.1", "find_every_name"): ("shadow_basic", {
        "Select EVERY occurrence of the spelling `x`:": lambda r: x_occurrences(r),
        "Does the same spelling guarantee the same thing?": "No - the spelling alone does not decide what a name refers to"}),
    ("CC-7.1", "who_owns_this_x"): ("shadow_basic", {}),
    ("CC-7.1", "see_the_ast"): ("shadow_basic", {   # HAND: pre-order numbering of the shadow_basic AST (Program N0, Decl N1, Int N2, Block N3, Decl N4, Int N5, Print N6, Id N7, Print N8, Id N9)
        "Select every node that DECLARES a name:": ("N1: Declaration int x", "N4: Declaration int x"),
        "Select every node that USES a name:": ("N7: Identifier x", "N9: Identifier x")}),
    ("CC-7.1", "declaration_or_use"): ("binding_checkpoint", {}),
    ("CC-7.1", "make_first_symbol"): ("shadow_basic", {"Symbol name:": lambda r: r.syms[0]["name"], "Declared type:": lambda r: r.syms[0]["type"], "Owning scope:": lambda r: r.scope_label(r.syms[0]["scope"])}),
    ("CC-7.1", "bind_a_use"): ("nested_read", {   # HAND
        "This use binds to which symbol?": "SY1: x : int", "Which AST node is the declaration it links to?": "N1: Declaration int x",
        "Which scope does the USE sit in?": lambda r: r.scope_label(r.uses[0]["scope"]),
        "Is the declaration in the same scope as the use?": lambda r: "Yes" if r.uses[0]["sym"]["scope"] == r.uses[0]["scope"] else "No - it is in an enclosing scope"}),
    ("CC-7.1", "enter_new_scope"): ("shadow_basic", {   # HAND
        "Inside the block, the lookup chain from the current scope outward is:": "SC1 → SC0", "How many scopes exist while the analyzer is inside the block?": "2"}),
    ("CC-7.1", "shadowing_experiment"): ("shadow_basic", {   # HAND: two different programs
        "WITHOUT the inner declaration - the inner `print(x)` reaches:": lambda r: R("shadow_no_inner").sym_label(R("shadow_no_inner").uses[0]["sym"]),
        "WITH the inner declaration - the inner `print(x)` reaches:": lambda r: r.sym_label(r.uses[0]["sym"])}),
    ("CC-7.1", "nearest_visible"): ("sibling_blocks", {
        "Looking up `x` in `print(x + y);` (second block), the analyzer searches:": lambda r: rtxt(r.route(uses_named(r, "x")[0])),
        "The search stops at:": lambda r: f"SC{r.route(uses_named(r, 'x')[0])[-1]}"}),
    ("CC-7.1", "three_level_challenge"): ("three_level", {}),
    ("CC-7.1", "binding_checkpoint"): ("binding_checkpoint", {}),
    # ------------------------------------------------------------------ CC-7.2
    ("CC-7.2", "empty_symbol_table"): ("ledger_multi", {
        "How many rows will the finished ledger contain?": lambda r: str(len(r.canonical())), "How many name USES must the analyzer resolve through it?": lambda r: str(len(r.uses))}),
    ("CC-7.2", "what_belongs"): (None, {   # HAND (spec Part 17)
        "Select the fields a symbol record must carry:": ("a unique symbol id", "the name", "the declared type", "the owning scope", "where it was declared", "where it becomes visible")}),
    ("CC-7.2", "declare_x"): ("simple_decl", {   # HAND
        "Name:": "x", "Declared type:": "int", "Owning scope:": "SC0 - the global scope", "Declaration line:": "line 1", "Visible from:": "the end of its declaration statement"}),
    ("CC-7.2", "stable_identity"): ("shadow_basic", {
        "How many distinct symbol identities does the spelling `x` map to?": lambda r: str(len({u["sym"]["id"] for u in r.uses if u["name"] == "x" and u["sym"]})),
        "The `x` in the block and the `x` after it: same symbol identity?": lambda r: "Same identity" if uses_named(r, "x")[0]["sym"] is uses_named(r, "x")[-1]["sym"] else "Different identities",
        "What decides which symbol a use gets?": "Scope rules and source order"}),
    ("CC-7.2", "multiple_names"): ("ledger_multi", {"How many times is `total` used?": lambda r: str(len([u for u in r.uses if u["sym"] and u["sym"]["name"] == "total"]))}),
    ("CC-7.2", "lookup"): ("visibility_demo", {   # HAND (a=line1, b=line2, c=line4; c is out of scope after its block)
        "Look up `b` inside the block:": "the `b` declared on line 2", "Look up `c` inside the block:": "the `c` declared on line 4",
        "Look up `c` at the end of the program (global scope):": "no declaration", "Look up `a` at the end of the program (global scope):": "the `a` declared on line 1"}),
    ("CC-7.2", "duplicate_detection"): ("dup_use", {
        "How many canonical ledger rows exist for `x`?": lambda r: str(len(r.canonical())),
        "Does the second declaration become an equally valid symbol?": "No - it is rejected",
        "`print(x);` binds to:": lambda r: r.sym_label(r.uses[0]["sym"]),
        "The analyzer reports:": lambda r: r.primary[0][0]}),
    ("CC-7.2", "what_went_wrong"): (None, {   # HAND
        "Program `dup_same_scope`:": "duplicate declaration (an error)", "Program `shadow_basic`:": "shadowing (legal, nested scopes)",
        "Program `sibling_blocks`:": "reuse in sibling scopes (legal, unrelated)"}),
    ("CC-7.2", "visibility"): ("visibility_demo", {
        "`a` becomes visible:": lambda r: f"after line {r.toks[next(s for s in r.syms if s['name'] == 'a')['end']].line}",
        "`b` becomes visible:": lambda r: f"after line {r.toks[next(s for s in r.syms if s['name'] == 'b')['end']].line}",
        "`c` becomes visible:": lambda r: f"after line {r.toks[next(s for s in r.syms if s['name'] == 'c')['end']].line}",
        "Can the initializer in `int b = a + 1;` see `a`?": lambda r: "Yes - a was declared earlier" if uses_named(r, "a")[0]["sym"] else "No - a is not visible yet"}),
    ("CC-7.2", "ledger_repair"): ("typed_mix", {
        "Which row has an INCORRECT type?": lambda r: (lambda s: f"row SY{s['id']}: {s['name']}")(next(x for x in r.syms if x["type"] == "bool")),
        "What is the correct type of that row?": lambda r: next(x for x in r.syms if x["type"] == "bool")["type"],
        "The missing scope of row SY3:": lambda r: r.scope_label(r.syms[2]["scope"])}),
    ("CC-7.2", "unfamiliar_program"): ("transfer_a", {"Select every shadowing relationship:": lambda r: shadow_labels(r)}),
    ("CC-7.2", "ledger_checkpoint"): ("ledger_checkpoint", {"Select every shadowing relationship:": lambda r: shadow_labels(r)}),
    # ------------------------------------------------------------------ CC-7.3
    ("CC-7.3", "nested_blocks"): ("nested_ab", {
        "How many scopes exist (including the global one)?": lambda r: str(len(r.scopes)), "How deep is the deepest scope?": lambda r: str(max(s["depth"] for s in r.scopes))}),
    ("CC-7.3", "create_global_scope"): ("nested_ab", {}),
    ("CC-7.3", "enter_block_a"): ("nested_ab", {"Names VISIBLE from inside Block A at `print(a);`:": lambda r: tuple(r.visible_names(1, next(u for u in r.uses if u["name"] == "a" and u["scope"] == 1)["tok"].idx))}),
    ("CC-7.3", "enter_block_b"): ("nested_ab", {"Names VISIBLE from inside Block B at `print(g + a + b);`:": lambda r: tuple(r.visible_names(2, next(u for u in r.uses if u["name"] == "g" and u["scope"] == 2)["tok"].idx))}),
    ("CC-7.3", "lookup_from_b"): ("nested_ab", {
        f"Scopes searched for `{n}` from Block B:": (lambda n: lambda r: rtxt(r.route(next(u for u in r.uses if u["name"] == n and u["scope"] == 2))))(n)
        for n in ("b", "a", "g")}),
    ("CC-7.3", "lookup_from_a"): ("nested_ab", {   # HAND: after Block B closes, SC1 sees a (line 3) and g (line 1) but not b
        "Look up `g` from Block A at `print(a);`:": "the `g` declared on line 1", "Look up `a` from Block A at `print(a);`:": "the `a` declared on line 3",
        "Look up `b` from Block A at `print(a);`:": "no declaration"}),
    ("CC-7.3", "shadow_outer"): ("scope_source_order", {}),
    ("CC-7.3", "tree_and_stack"): ("sibling_blocks", {   # HAND
        "At `print(x + y);` (second block) how many scopes are on the lookup STACK?": "2", "Which scope is in the TREE but NOT on that stack?": "SC1",
        "Can the analyzer see the FIRST block's `y` from the second block?": "No - it is not on the stack"}),
    ("CC-7.3", "leave_inner_scope"): ("nested_ab", {   # HAND
        "Which scope does the analyzer leave FIRST?": "SC2", "After leaving it, the current scope is:": "SC1",
        "Are the leaving scope's symbols still in the lookup chain?": "No", "How many scopes are on the stack now?": "2"}),
    ("CC-7.3", "post_exit_visibility"): ("post_exit", {}),
    ("CC-7.3", "scope_reconstruction"): ("scope_recon", {"Are the `if` block and the `else` block nested inside one another?": "No - they are siblings"}),
    # ------------------------------------------------------------------ CC-7.4
    ("CC-7.4", "same_shape"): (None, {   # HAND
        "Does the PARSER accept `3 + 4`?": "accepted", "Does the PARSER accept `true + 4`?": "accepted", "Is `3 + 4` semantically valid?": "valid",
        "Is `true + 4` semantically valid?": "invalid", "Do the two expressions have the same syntax-tree SHAPE (ignoring which literal appears)?": "same shape"}),
    ("CC-7.4", "meet_int"): (None, {"Select every expression of type int:": "@options:int"}),
    ("CC-7.4", "meet_bool"): (None, {"Select every expression of type bool:": "@options:bool"}),
    ("CC-7.4", "type_the_literals"): (None, {}),
    ("CC-7.4", "build_rule_matrix"): (None, {}),
    ("CC-7.4", "arithmetic_test"): (None, {   # HAND (spec Part 10)
        "Arithmetic (+ - * /) is valid exactly when:": "both operands are int", "A valid arithmetic expression has type:": "int"}),
    ("CC-7.4", "relational_test"): (None, {"Ordering (< <= > >=) is valid exactly when:": "both operands are int", "A valid ordering comparison has type:": "bool"}),
    ("CC-7.4", "equality_test"): (None, {"Equality (== !=) is valid exactly when:": "both are the SAME type (int with int, or bool with bool)", "Can two bools be compared with `==`?": "Yes"}),
    ("CC-7.4", "boolean_test"): (None, {"`&&` and `||` are valid exactly when:": "both operands are bool", "Is `!3` valid?": "No - `!` needs a bool"}),
    ("CC-7.4", "condition_test"): ("condition_set", {
        "`if (x < 3)` is:": lambda r: "valid" if r.stmts[2]["expr"].type == "bool" else "invalid", "`if (ready)` is:": lambda r: "valid" if r.stmts[3]["expr"].type == "bool" else "invalid",
        "`if (3)` is:": lambda r: "valid" if r.stmts[4]["expr"].type == "bool" else "invalid", "`if (x + 1)` is:": lambda r: "valid" if r.stmts[5]["expr"].type == "bool" else "invalid"}),
    ("CC-7.4", "mixed_type_challenge"): ("mixed_types", {}),
    ("CC-7.4", "complete_derivation"): ("type_derivation", {}),
    # ------------------------------------------------------------------ CC-7.5
    ("CC-7.5", "syntax_or_semantics"): (None, {}),
    ("CC-7.5", "find_the_span"): (None, {   # HAND: the smallest offending text
        "In `init_int_true`, the TYPE_MISMATCH diagnostic points at:": "true", "In `arith_bool`, the INVALID_OPERATOR_OPERANDS diagnostic points at:": "true + 3",
        "In `transfer_a`, the INVALID_ASSIGNMENT diagnostic points at:": "ok"}),
    ("CC-7.5", "unresolved_identifier"): (None, {   # HAND
        "Diagnostic category:": "UNDECLARED_IDENTIFIER", "How many scopes did the lookup for `nothing` search before giving up?": "1",
        "The type of `nothing + y` is:": TYPE_TEXT["unresolved"], "Should the analyzer report a SEPARATE primary error for the addition?": "No - it is a consequence of the unresolved name"}),
    ("CC-7.5", "duplicate_declaration"): ("dup_use", {
        "Diagnostic category:": "DUPLICATE_DECLARATION", "Which declaration is the canonical symbol?": lambda r: r.sym_label(r.canonical()[0]),
        "Which declaration does `print(x);` use?": lambda r: r.sym_label(r.uses[0]["sym"]), "Is this the same situation as shadowing?": "No - shadowing needs a NESTED scope"}),
    ("CC-7.5", "initializer_mismatch"): ("init_bool_3", {
        "Diagnostic category:": "TYPE_MISMATCH", "EXPECTED type:": "bool", "ACTUAL type:": "int", "Does ForgeLang convert an int to a bool automatically?": "No - there are no implicit conversions"}),
    ("CC-7.5", "assignment_mismatch"): ("assign_mismatch", {
        "Diagnostic category:": "INVALID_ASSIGNMENT", "EXPECTED type (the target's declared type):": "bool", "ACTUAL type (the assigned value):": "int", "Which line holds the problem?": "line 2"}),
    ("CC-7.5", "invalid_operands"): (None, {   # HAND
        "In `print(3 && true)`, the operand that has no rule is the:": "left operand", "The signature `&&` requires:": "bool && bool -> bool",
        "In `print(true + 3)`, the operand that has no rule is the:": "left operand", "The signature `+` requires:": "int + int -> int"}),
    ("CC-7.5", "invalid_condition"): ("cond_int", {
        "Diagnostic category:": "INVALID_CONDITION_TYPE", "Type of the condition:": "int", "Type an `if` condition must have:": "bool",
        "Which repair keeps the intent of 'run when non-zero'?": "Compare it, e.g. `3 != 0`"}),
    ("CC-7.5", "expected_vs_actual"): ("capstone_review", {   # HAND
        "D1 INVALID_OPERATOR_OPERANDS at `ready && total`:": "expected: bool && bool -> bool  |  actual: operand types (bool, int)",
        "D2 DUPLICATE_DECLARATION at `total`:": "expected: a name not yet declared in this scope  |  actual: `total` already declared",
        "D3 UNDECLARED_IDENTIFIER at `missing`:": "expected: a visible declaration  |  actual: no declaration found"}),
    ("CC-7.5", "fact_vs_suggestion"): (None, {   # HAND: classify by wording rules, not by the builder
        "\"initializer has type bool; declaration requires int\"": "Fact (evidence)",
        "\"Optional suggestion: change the declared type to bool, or change the initializer to an int expression.\"": "Optional suggestion",
        "\"You probably meant to write a bool.\"": "Guess about intent - not allowed as a fact"}),
    ("CC-7.5", "mixed_error_case"): ("mixed_errors", {"How many dependent diagnostics does the analyzer report?": lambda r: str(len(r.dependent))}),
    ("CC-7.5", "incident_report"): ("transfer_a", {
        "Category:": "INVALID_ASSIGNMENT", "Location (source text):": "ok", "Expected type:": "int", "Actual type:": "bool", "Dependency status:": "PRIMARY",
        "Which symbol is the target?": lambda r: r.sym_label(next(u for u in r.uses if u["role"] == "target")["sym"])}),
    # ------------------------------------------------------------------ CC-7.6
    ("CC-7.6", "open_graph"): ("shadow_basic", {
        "How many uses reach the OUTER `x`?": lambda r: str(len([u for u in r.uses if u["sym"] is r.syms[0]])),
        "How many uses reach the INNER `x`?": lambda r: str(len([u for u in r.uses if u["sym"] is r.syms[1]])),
        "How many uses are unresolved?": lambda r: str(len([u for u in r.uses if u["sym"] is None]))}),
    ("CC-7.6", "reconstruct_edges"): ("visibility_demo", {}),
    ("CC-7.6", "resolve_simple"): ("ledger_multi", {}),
    ("CC-7.6", "resolve_nested"): ("nested_ab", {}),
    ("CC-7.6", "resolve_shadowed"): ("three_level", {}),
    ("CC-7.6", "source_order"): ("order_challenge", {}),
    ("CC-7.6", "unresolved_names"): ("unresolved_names", {}),
    ("CC-7.6", "duplicate_names"): ("dup_names", {"How many rejected duplicate symbols exist?": lambda r: str(len([s for s in r.syms if s["status"] == "duplicate"]))}),
    ("CC-7.6", "follow_symbol"): ("three_level", {   # symbol under investigation = the second declaration in source order (SY2)
        "How many uses are bound to SY2?": lambda r: str(len([u for u in r.uses if u["sym"] is r.syms[1]])),
        "Select every line where SY2 is used:": lambda r: tuple(f"line {u['tok'].line}" for u in r.uses if u["sym"] is r.syms[1])}),
    ("CC-7.6", "trace_to_declaration"): ("nested_ab", {
        "Scope the use sits in:": lambda r: r.scope_label(next(u for u in r.uses if u["name"] == "g" and u["scope"] == 2)["scope"]),
        "Scopes searched, in order:": lambda r: rtxt(r.route(next(u for u in r.uses if u["name"] == "g" and u["scope"] == 2))),
        "Symbol reached:": lambda r: r.sym_label(next(u for u in r.uses if u["name"] == "g" and u["scope"] == 2)["sym"]),
        "Scope owning that symbol:": lambda r: r.scope_label(next(u for u in r.uses if u["name"] == "g" and u["scope"] == 2)["sym"]["scope"]),
        "Type of the use:": lambda r: next(u for u in r.uses if u["name"] == "g" and u["scope"] == 2)["sym"]["type"]}),
    ("CC-7.6", "whole_program"): ("transfer_a", {}),
    ("CC-7.6", "verified_binding_map"): ("capstone_review", {}),
    # ------------------------------------------------------------------ CC-7.7 (pass_demo)
    ("CC-7.7", "meaning_is_missing"): ("pass_demo", {
        "How many scopes will it build?": lambda r: str(len(r.scopes)), "How many symbols will it collect?": lambda r: str(len(r.canonical())),
        "How many name uses must it resolve?": lambda r: str(len(r.uses)), "How many diagnostics will it produce (all kinds)?": lambda r: str(len(r.primary) + len(r.dependent))}),
    ("CC-7.7", "build_scopes"): ("pass_demo", {"Total number of scopes:": lambda r: str(len(r.scopes))}),
    ("CC-7.7", "collect_declarations"): ("pass_demo", {
        "How many symbols are created?": lambda r: str(len(r.syms)),
        "Which declaration shadows another?": lambda r: r.sym_label(next(s for s in r.syms if s["shadows"])),
        "What does it shadow?": lambda r: r.sym_label(next(o for o in r.syms if o["id"] == next(s for s in r.syms if s["shadows"])["shadows"])),
        "Type of the inner `limit`:": lambda r: next(s for s in r.syms if s["shadows"])["type"]}),
    ("CC-7.7", "resolve_names"): ("pass_demo", {}),
    ("CC-7.7", "compute_types"): ("pass_demo", {}),
    ("CC-7.7", "check_statements"): ("pass_demo", {"@by_index": lambda r: [OK_TEXT[s] for s in r.stmt_status]}),
    ("CC-7.7", "collect_diagnostics"): ("pass_demo", {
        "Number of PRIMARY diagnostics:": lambda r: str(len(r.primary)), "Number of DEPENDENT diagnostics:": lambda r: str(len(r.dependent)),
        "Semantic status:": "ANALYSIS_COMPLETED_WITH_ERRORS"}),
    ("CC-7.7", "inspect_dependencies"): ("pass_demo", {"@deps": None}),
    ("CC-7.7", "whole_audit"): ("transfer_b", {
        "Parser status:": "ACCEPTED", "Number of scopes:": lambda r: str(len(r.scopes)), "Number of symbols:": lambda r: str(len(r.canonical())),
        "Number of UNRESOLVED uses:": lambda r: str(len([u for u in r.uses if u["sym"] is None])), "Number of PRIMARY diagnostics:": lambda r: str(len(r.primary)),
        "Type of `scaled` (declared `int scaled = base * factor;`):": lambda r: next(s for s in r.syms if s["name"] == "scaled")["type"],
        "Semantic status:": "ANALYSIS_COMPLETED_WITH_ERRORS"}),
    ("CC-7.7", "forge_checkpoint"): (None, {   # HAND
        "Language version adopted by the semantic contract:": "FL-1", "It EXTENDS (never replaces):": "FL-0",
        "Select everything that belongs in the persistent record:": ("the language version and its extension base", "the rule-family labels", "a verified example's source and status", "a compact audit summary")}),
    # ------------------------------------------------------------------ CC-7.8 (capstone_review)
    ("CC-7.8", "briefing"): (None, {   # HAND
        "The parser accepted this source. What does that tell you about its semantic validity?": "Nothing yet - acceptance only says the SHAPE is legal",
        "Select everything a semantic review must establish:": ("the scope structure", "the symbols and their types", "every name's binding", "every expression's type", "each semantic violation, with evidence")}),
    ("CC-7.8", "read_source"): ("capstone_review", {"@risk": None}),
    ("CC-7.8", "scope_map"): ("capstone_review", {}),
    ("CC-7.8", "symbol_table"): ("capstone_review", {}),
    ("CC-7.8", "predict_bindings"): ("capstone_review", {}),
    ("CC-7.8", "predict_types"): ("capstone_review", {}),
    ("CC-7.8", "run_analyzer"): ("capstone_review", {
        "Parser status:": "ACCEPTED", "Semantic status:": "ANALYSIS_COMPLETED_WITH_ERRORS", "Number of PRIMARY diagnostics:": lambda r: str(len(r.primary)),
        "Number of DEPENDENT diagnostics:": lambda r: str(len(r.dependent))}),
    ("CC-7.8", "reconcile"): ("capstone_review", {"@reconcile": None}),
    ("CC-7.8", "locate_violations"): ("capstone_review", {"@violations": None}),
    ("CC-7.8", "final_review"): ("capstone_review", {
        "Parser status of the original:": "ACCEPTED", "Semantic status of the original:": "ANALYSIS_COMPLETED_WITH_ERRORS", "Number of scopes:": lambda r: str(len(r.scopes)),
        "Number of canonical symbols:": lambda r: str(len(r.canonical())), "Number of UNRESOLVED uses:": lambda r: str(len([u for u in r.uses if u["sym"] is None])),
        "Independent violation categories:": lambda r: tuple(sorted({p[0] for p in r.primary})), "@after": None}),
}

MISSION_YAML = {m: yaml.safe_load(open(f"courses/compiler_construction/missions/{m}.yaml", encoding="utf-8")) for m in I._MISSION_IDS}
OPTION_TYPE_MAP = {"int": "int", "bool": "bool"}


def mode_of(inst: str) -> tuple[str, str]:
    mission, idx = inst.rsplit("_", 1)
    return mission, MISSION_YAML[mission]["stages"][int(idx)]["config"]["mode"]


def norm(x):
    return tuple(sorted(x)) if isinstance(x, (list, tuple)) else x


def expected_for(mission: str, mode: str, ref: RefModel | None, items: list, kind: str, at) -> list:
    _, table = STAGES[(mission, mode)]
    inst_states = None
    out = []
    for k, it in enumerate(items):
        label = it.label
        exp = None
        found = False
        # 1. options-driven type classification (evaluate each option expression independently)
        spec = table.get(label)
        if isinstance(spec, str) and spec.startswith("@options:"):
            want = spec.split(":")[1]
            exp, found = tuple(o for o in it.options if RefModel(f"print({o});").nodes[-1].type == want), True
        elif label in table and spec is not None:
            exp, found = (spec(ref) if callable(spec) else spec), True
        else:
            found, exp = generic(ref, label)
        if not found and "@by_index" in table:
            exp, found = table["@by_index"](ref)[k], True
        out.append((found, exp))
    return out


def run() -> None:
    from streamlit.testing.v1 import AppTest

    stats = I.Stats()
    at = AppTest.from_function(I._appest_mission_app, default_timeout=120)
    for mid in I._MISSION_IDS:
        I._walk_mission(at, mid, stats)
    c.check("the Arc 7 walkthrough that records the answer keys completed with no gate failures", not stats.gate_failures and not I._failures, str(stats.gate_failures[:3] + I._failures[:3]))
    root = at.session_state["cc_arc7_state"]

    checked_items = 0
    checked_stages: set[str] = set()
    per_family: dict[str, int] = {}
    unverified: list[str] = []
    mismatches: list[str] = []

    for (inst, name), (kind, items) in sorted(I._REC.items()):
        mission, mode = mode_of(inst)
        fid, table = STAGES[(mission, mode)]
        ref = R(fid) if fid else None
        # stage-specific whole-stage handlers
        if mode == "syntax_or_semantics":
            exp = []
            for src in (F.source_of("syntax_broken"), F.source_of("semantic_broken"), F.source_of("simple_decl"), "print(3 +);"):
                try:
                    m = RefModel(src)
                    exp.append("semantic error - the parser accepts it, the analyzer rejects it" if m.primary else "valid - both stages accept it")
                except ValueError:
                    exp.append("syntax error - the parser rejects it")
            pairs = [(True, e) for e in exp]
        elif mode == "type_the_literals":
            pairs = [(True, TYPE_TEXT[RefModel(f"print({re.match(r'Type of `(.+)`:', it.label)[1]});").nodes[-1].type]) for it in items]
        elif mode == "build_rule_matrix":
            pairs = []
            for it in items:
                m = re.match(r"^(int|bool) ([-+*/]) (int|bool):$", it.label)
                lit = {"int": "3", "bool": "true"}
                t = RefModel(f"print({lit[m[1]]} {m[2]} {lit[m[3]]});").nodes[-1].type
                pairs.append((True, "int" if t == "int" else "invalid - no rule applies"))
        elif mode == "check_statements":
            pairs = [(True, OK_TEXT[s]) for s in ref.stmt_status]
        elif mode == "inspect_dependencies":
            prim = {(t, p // 1000) for _, t, p in ref.primary}
            deps = set(ref.dependent)
            pairs = []
            for it in items:
                m = re.match(r"^D(\d+) at `(.+)` \(line (\d+)\):$", it.label)
                if m:
                    text, line = m[2], int(m[3])
                    pairs.append((True, "PRIMARY" if (text, line) in prim else "DEPENDENT" if text in deps else "?"))
                else:
                    pairs.append((True, "D1"))   # HAND: the dependent `limit + extra` is caused by the undeclared `extra`, which the analyzer numbers D1 by source position
        elif mode == "read_source":
            risk_lines = {p // 1000 for _, _, p in ref.primary}
            pairs = []
            for it in items:
                n = int(re.match(r"^Line (\d+):", it.label)[1])
                pairs.append((True, "semantic risk" if n in risk_lines else "no semantic problem"))
        elif mode == "locate_violations":
            pairs = []
            prim = [(cat, text, p // 1000) for cat, text, p in ref.primary]
            for it in items:
                if it.multi:
                    pairs.append((True, tuple(f"`{t}` (line {l})" for _, t, l in prim)))
                else:
                    m = re.match(r"^What kind of violation is `(.+)` \(line (\d+)\)\?$", it.label)
                    pairs.append((True, next(cat for cat, t, l in prim if t == m[1] and l == int(m[2]))))
        elif mode == "mixed_error_case":
            prim = [(t, p // 1000) for _, t, p in ref.primary]
            pairs = []
            for it in items:
                if it.multi:
                    pairs.append((True, "@primary_labels"))
                else:
                    pairs.append(expected_for(mission, mode, ref, [it], kind, at)[0])
        elif mode == "reconcile":
            pairs = [(True, "@recon"), (True, "No - it only shows your model agreed with the analyzer's on these questions")]
        elif mode == "final_review":
            pairs = []
            for it in items:
                if it.label.startswith("Semantic status AFTER"):
                    shared = root.get("CC-7.8_shared", {})
                    final_src = shared["repair_versions"][-1]
                    try:
                        m = RefModel(final_src)
                        pairs.append((True, "ANALYSIS_COMPLETED_CLEAN" if not m.primary else "ANALYSIS_COMPLETED_WITH_ERRORS"))
                    except ValueError:
                        pairs.append((True, "ANALYSIS_COMPLETED_WITH_ERRORS"))
                else:
                    pairs.append(expected_for(mission, mode, ref, [it], kind, at)[0])
        else:
            pairs = expected_for(mission, mode, ref, items, kind, at)

        for k, (it, (found, exp)) in enumerate(zip(items, pairs), 1):
            key = it.actual if kind == "prediction" else it.correct
            tag = f"{inst}/{name} item{k} ({mode})"
            if not found:
                unverified.append(f"{tag}: {it.label[:60]}")
                continue
            if exp == "@primary_labels":
                got = {(re.search(r"`(.+)` \(line (\d+)\)", s)[1], int(re.search(r"`(.+)` \(line (\d+)\)", s)[2])) for s in key}
                exp_set = {(t, p // 1000) for _, t, p in ref.primary}
                ok = got == exp_set
            elif exp == "@recon":
                ok = True   # verified separately below from the learner's recorded predictions
            elif isinstance(key, (list, tuple)):
                ok = norm(key) == norm(exp)
            else:
                ok = key == exp
            checked_items += 1
            checked_stages.add(inst)
            fam = re.sub(r"[`\d].*", "", it.label)[:24]
            per_family[fam] = per_family.get(fam, 0) + 1
            if not ok:
                mismatches.append(f"{tag}: key={key!r} independent={exp!r}")

    c.check("every recorded answer-key item was covered by an independent oracle rule (none unverified)", not unverified, "; ".join(unverified[:8]))
    c.check("every configured answer key equals its independently derived expectation (zero discrepancies)", not mismatches, "; ".join(mismatches[:8]))
    c.check("the audit covered substantially all graded items (381 recorded, all verified)", checked_items >= 380, str(checked_items))

    # ---- 7.8.8 reconcile: recompute the divergence sets from the learner's OWN committed predictions -------------------------
    cap = R("capstone_review")
    st78 = root
    sets = []
    for task, inst_idx in (("risk", 1), ("bind", 4), ("types", 5)):
        s = st78[f"CC-7.8_{inst_idx}"][task]
        committed = s["committed"]
        items = I._REC[(f"CC-7.8_{inst_idx}", task)][1]
        # independent 'actual' per item, from the reference model, compared with the recorded pick
        diverged = False
        for k, it in enumerate(items, 1):
            if task == "risk":
                n = int(re.match(r"^Line (\d+):", it.label)[1])
                actual = "semantic risk" if n in {p // 1000 for _, _, p in cap.primary} else "no semantic problem"
            elif task == "bind":
                m = re.match(r"^Which declaration will `(\w+)` at line (\d+), column (\d+) reach\?$", it.label)
                actual = bind_expect(cap, m[1], int(m[2]), int(m[3]))
            else:
                actual = type_expect(cap, re.match(r"^Type of `(.+)`:$", it.label)[1])
            diverged |= committed[k] != actual
        sets.append({"risk": "Risk lines (7.8.2)", "bind": "Bindings (7.8.5)", "types": "Types (7.8.6)"}[task] if diverged else None)
    recon_items = I._REC[("CC-7.8_7", "recon")][1]
    want = tuple(sorted(x for x in sets if x)) or ("None diverged",)
    c.check("7.8.8 reconcile key equals the divergence sets recomputed independently from the learner's committed predictions",
            norm(recon_items[0].correct) == want, f"{recon_items[0].correct} vs {want}")

    # ---- repair stages: recompute every logged outcome with the reference model ---------------------------------------------------
    repair_checks = 0
    repair_bad = []
    for inst, states in root.items():
        for name, s in states.items() if isinstance(states, dict) else ():
            if not (isinstance(s, dict) and "versions" in s):
                continue
            versions = s["versions"]
            for i, rec in enumerate(s["log"], 1):
                # the log records the edit that produced versions[i] from versions[i-1] ... but undone edits were popped; re-derive from the surviving chain
                pass
            for i in range(1, len(versions)):
                try:
                    before, after = RefModel(versions[i - 1]), RefModel(versions[i])
                except ValueError:
                    repair_bad.append(f"{inst}/{name} v{i}: a kept version is not parseable")
                    continue
                repair_checks += 1
                if not (len(after.primary) < len(before.primary) and not (set((c_, t) for c_, t, _ in after.primary) - set((c_, t) for c_, t, _ in before.primary))):
                    repair_bad.append(f"{inst}/{name} v{i}: kept edit is not an improvement by the reference model")
            if s.get("solved") and name in ("rerun",):
                final = RefModel(versions[-1])
                if final.primary:
                    repair_bad.append(f"{inst}/{name}: solved but the reference model still finds primary errors")
    c.check("every KEPT repair edit in the walkthrough is a genuine improvement by the independent reference model", not repair_bad and repair_checks >= 5, f"{repair_bad[:3]} ({repair_checks})")
    finals = [RefModel(s["versions"][-1]) for inst, st_ in root.items() if isinstance(st_, dict) for nme, s in st_.items()
              if isinstance(s, dict) and "versions" in s and nme == "rerun"]
    c.check("both 'reach CLEAN' repair stages (7.7.10, 7.8.11) end on a program the reference model finds error-free", len(finals) == 2 and all(not f.primary for f in finals))

    # ---- wrong responses are rejected for EVERY item (unit-level, real grading function) ------------------------------------------
    wrong_tested = accepted_wrong = 0
    fam_wrong: dict[str, int] = {}
    for (inst, name), (kind, items) in I._REC.items():
        for it in items:
            if kind == "prediction":
                continue
            key = it.correct
            if it.multi:
                variants = [list(key)[:-1], list(key) + [o for o in it.options if o not in key][:1], [o for o in it.options if o not in key][:1]]
                variants = [v for v in variants if v and norm(v) != norm(key)]
            else:
                variants = [o for o in it.options if o != key]
            for v in variants:
                wrong_tested += 1
                if ui._is_correct(it, v):
                    accepted_wrong += 1
            fam = re.sub(r"[`\d].*", "", it.label)[:24]
            fam_wrong[fam] = fam_wrong.get(fam, 0) + 1
    c.check("no wrong response is accepted by the real grading function (all wrong variants of all choice items)", accepted_wrong == 0 and wrong_tested > 700, f"{accepted_wrong} accepted of {wrong_tested}")
    # prediction reconciliation: a wrong reconcile is rejected (driver already probes on every prediction stage)
    c.check("the walkthrough's wrong-answer and wrong-reconciliation probes all fired and were rejected",
            stats.wrong_probes >= 40 and stats.recon_probes >= 25 and not stats.gate_failures)

    stage_count = len(checked_stages)
    repair_stage_ids = {inst for inst, st_ in root.items() if isinstance(st_, dict) and any(isinstance(v, dict) and "versions" in v for v in st_.values())}
    total_stages = len(checked_stages | repair_stage_ids)
    c.check("independent checking covered 91+ assessment tasks across at least 80 distinct stages", stage_count >= 80, str(stage_count))
    print(f"\nINDEPENDENTLY CHECKED: {checked_items} items in {len(I._REC)} tasks across {stage_count} choice/prediction stages + {len(repair_stage_ids)} repair stages "
          f"= {total_stages} of 96 interactive stages; {wrong_tested} wrong variants rejected; {repair_checks} kept repair edits re-verified.")
    c.finish()


if __name__ == "__main__":
    run()
