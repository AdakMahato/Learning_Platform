"""Arc 8 attribute-model, environment-flow and type-flow tests.
Expectations are hand-authored from the Arc 8 specification.

Run via:
    python -m components.compiler_construction.cc_arc8_attribute_model_tests
"""

from __future__ import annotations

import dataclasses
import itertools

from components.compiler_construction import cc_arc7_language_v1 as L
from components.compiler_construction import cc_arc8_attribute_model as am
from components.compiler_construction import cc_arc8_profile as P
from components.compiler_construction import cc_arc8_scope_flow_model as sf
from components.compiler_construction import cc_arc8_type_flow_model as tf
from components.compiler_construction.cc_arc7_test_kit import Checker

c = Checker("attribute model")

# ---- A. catalog: definitions and directions (spec Part 10/11) -------------------------------------------------------------------
dirs = {a.name: a.direction for a in am.CATALOG.attributes}
c.check("A1: env_in and expected_type are INHERITED", dirs["env_in"] == "inherited" and dirs["expected_type"] == "inherited")
c.check("A2: env_out, symbol, type, check, scope are SYNTHESIZED", all(dirs[n] == "synthesized" for n in ("env_out", "symbol", "type", "check", "scope")))
c.check("A3: the supporting attribute inner_env is synthesized (and the only addition to the seven core attributes)", dirs["inner_env"] == "synthesized")
c.check("A4: name / value / operator / declared_type / node_id are INTRINSIC (given by the syntax, never computed)",
        all(dirs[n] == "intrinsic" for n in ("name", "value", "operator", "declared_type", "node_id")))
c.check("A5: derived attributes are exactly the eight non-intrinsic ones", {a.name for a in am.CATALOG.derived()} == {"env_in", "env_out", "inner_env", "symbol", "type", "expected_type", "check", "scope"})
c.check("A6: a definition applies to specific node kinds (type: expressions + LHS; env_out: statements; scope: Program/Block only)",
        am.CATALOG.get("type").kinds == frozenset({"Identifier", "IntegerLiteral", "BooleanLiteral", "Binary", "Unary", "LHS"})
        and "Print" in am.CATALOG.get("env_out").kinds and am.CATALOG.get("scope").kinds == frozenset({"Program", "Block"}))
c.check("A7: an attribute DEFINITION is not an INSTANCE: the instance id is node id + attribute name", am.instance_id("N12", "type") == "N12.type" and am.split_instance_id("N0.body.env_in") == ("N0.body", "env_in"))
c.check("A8: catalog version is stable", am.CATALOG_VERSION == "1.0" and am.CATALOG.version == "1.0")

# ---- B. flow tree over Arc 7's frozen AST -----------------------------------------------------------------------------------------------
src = "int x = 3;\nx = 4;"
parsed = L.parse_v1(src)
tree = am.build_flow_tree(parsed.ast, src)
kinds = {nid: n.kind for nid, n in tree.nodes.items()}
c.check("B1: the tree reuses Arc 7's deterministic ids and adds only the StmtList and LHS pseudo-nodes",
        kinds == {"N0": "Program", "N0.body": "StmtList", "N1": "Declaration", "N2": "IntegerLiteral", "N3": "Assignment", "N3.lhs": "LHS", "N4": "IntegerLiteral"}, str(kinds))
c.check("B2: intrinsic information sits on the nodes (name, declared type, literal value, spelling of the target)",
        tree.nodes["N1"].intrinsics["name"] == "x" and tree.nodes["N1"].intrinsics["declared_type"] == "int" and tree.nodes["N2"].intrinsics["value"] == 3
        and tree.nodes["N3.lhs"].intrinsics["name"] == "x")
p2 = L.parse_v1("if (true) { } else { }")
t2 = am.build_flow_tree(p2.ast, p2.source)
ifn = next(n for n in t2.walk() if n.kind == "If")
c.check("B3: an `if` has children condition, then, else in that left-to-right order", ifn.child_roles() == ["condition", "then", "else"] and ifn.child("then").kind == "Block")
c.check("B4: child roles are recorded in production order (assignment: lhs before rhs)", tree.nodes["N3"].child_roles() == ["lhs", "rhs"] and am.SCHEMA.position("Assignment", "lhs") < am.SCHEMA.position("Assignment", "rhs"))
c.check("B5: parent links are set", tree.nodes["N4"].parent_id == "N3" and tree.nodes["N3.lhs"].parent_id == "N3" and tree.nodes["N0.body"].parent_id == "N0")
c.check("B6: ids are identical across independent builds (no counters)", [n for n in tree.nodes] == [n for n in am.build_flow_tree(L.parse_v1(src).ast, src).nodes])
c.check("B7: spans come from the AST; the LHS pseudo-node's span is the target name", tree.text("N3.lhs") == "x" and tree.text("N2") == "3")
c.check("B8: the empty program is a Program with an empty StmtList", [ (k) for k in am.build_flow_tree(L.parse_v1("").ast, "").nodes] == ["N0", "N0.body"])

# ---- C. environments are immutable and persistent (spec Part 12) ------------------------------------------------------------------------------
e0 = sf.EMPTY_ENV
sym = sf.make_symbol(e0, "x", "int", "N1")
e1 = sf.declare(e0, sym)
c.check("C1: declare returns a NEW environment; the old one is unchanged and both coexist", e0.symbols == () and e1.symbols == (sym,) and e0 is not e1)
try:
    e1.scope_id = "z"  # type: ignore[misc]
    frozen = False
except dataclasses.FrozenInstanceError:
    frozen = True
c.check("C2: environments are frozen (assignment raises FrozenInstanceError)", frozen)
c.check("C3: lookup finds the declared symbol; an unknown name is an UnknownReference, never a type",
        sf.lookup(e1, "x") == sym and isinstance(sf.lookup(e0, "x"), sf.UnknownReference) and tf.type_of_symbol(sf.lookup(e0, "x")) == "UNKNOWN")
inner = sf.enter_scope(e1, "N3")
c.check("C4: entering a scope adds an empty frame whose parent is the outer environment (depth 1, scope FS:N3)",
        inner.scope_id == "FS:N3" and inner.symbols == () and inner.parent is e1 and inner.depth == 1)
c.check("C5: a nested lookup sees outer symbols", sf.lookup(inner, "x") == sym)
inner_sym = sf.make_symbol(inner, "x", "bool", "N5")
c.check("C6: a nested re-declaration is CANONICAL and records that it SHADOWS the outer symbol", inner_sym.status == sf.CANONICAL and inner_sym.shadows == sym.flow_symbol_id)
inner2 = sf.declare(inner, inner_sym)
c.check("C7: the inner symbol wins inside; the outer environment is untouched (outer x still int)",
        sf.lookup(inner2, "x").type == "bool" and sf.lookup(e1, "x").type == "int" and inner.symbols == ())
dup = sf.make_symbol(e1, "x", "bool", "N9")
c.check("C8: a SAME-scope re-declaration is a DUPLICATE (not a shadow) pointing at the first symbol, and is NOT added to the environment",
        dup.status == sf.DUPLICATE and dup.duplicate_of == sym.flow_symbol_id and dup.shadows is None and sf.declare(e1, dup) is e1)
c.check("C9: declaration order is preserved within a frame",
        [s.name for s in sf.declare(sf.declare(e0, sf.make_symbol(e0, "a", "int", "N1")), sf.make_symbol(e0, "b", "int", "N2")).symbols] == ["a", "b"])
c.check("C10: symbol ids derive from the declaration node (deterministic, traceable)", sym.flow_symbol_id == "FSY:N1" and sym.declaration_node_id == "N1" and sym.scope_id == "FS:global")
c.check("C11: environment text lists the innermost frame first", sf.env_lines(inner2) == ["FS:N3 {x:bool}", "FS:global {x:int}"])
c.check("C12: `visible` returns one symbol per name, innermost wins", [(s.type) for s in sf.visible(inner2)] == ["bool"])

# ---- D. type flow delegates to Arc 7's single rule table (independent oracle for all 12 binary operators) ---------------------------------------
ORACLE = {"+": {("int", "int"): "int"}, "-": {("int", "int"): "int"}, "*": {("int", "int"): "int"}, "/": {("int", "int"): "int"},
          "<": {("int", "int"): "bool"}, "<=": {("int", "int"): "bool"}, ">": {("int", "int"): "bool"}, ">=": {("int", "int"): "bool"},
          "==": {("int", "int"): "bool", ("bool", "bool"): "bool"}, "!=": {("int", "int"): "bool", ("bool", "bool"): "bool"},
          "&&": {("bool", "bool"): "bool"}, "||": {("bool", "bool"): "bool"}}
bad = []
for op, table in ORACLE.items():
    for lt, rt in itertools.product(("int", "bool"), repeat=2):
        want = table.get((lt, rt))
        got_t, got_c = tf.type_rule(op, lt, rt), tf.operator_check(op, lt, rt)
        if got_t != (want or "UNKNOWN") or got_c != ("VALID" if want else "INVALID"):
            bad.append((lt, op, rt, got_t, got_c))
c.check("D1: all 12 binary operators x 4 operand pairs agree with the hand-authored oracle (type AND check)", not bad, str(bad))
c.check("D2: unary ! - valid on bool, invalid on int", (tf.unary_type_rule("!", "bool"), tf.unary_operator_check("!", "bool")) == ("bool", "VALID")
        and (tf.unary_type_rule("!", "int"), tf.unary_operator_check("!", "int")) == ("UNKNOWN", "INVALID"))
c.check("D3: an UNKNOWN operand gives an UNKNOWN check (not INVALID) when some type could make it valid; INVALID when none could",
        tf.operator_check("+", "UNKNOWN", "int") == "UNKNOWN" and tf.operator_check("==", "UNKNOWN", "int") == "UNKNOWN"
        and tf.operator_check("&&", "UNKNOWN", "int") == "INVALID" and tf.operator_check("+", "UNKNOWN", "bool") == "INVALID")
c.check("D4: compatible is exact match only (no implicit conversion), UNKNOWN on either side is UNKNOWN",
        [tf.compatible(a, b) for a, b in (("int", "int"), ("bool", "bool"), ("int", "bool"), ("bool", "int"), ("int", "UNKNOWN"), ("UNKNOWN", "int"))]
        == ["VALID", "VALID", "INVALID", "INVALID", "UNKNOWN", "UNKNOWN"])
c.check("D5: print accepts int and bool; UNKNOWN stays UNKNOWN", [tf.print_check(t) for t in ("int", "bool", "UNKNOWN")] == ["VALID", "VALID", "UNKNOWN"])
c.check("D6: UNKNOWN is never produced as a real type name for a valid application", tf.type_rule("+", "int", "int") == "int" and "UNKNOWN" not in ("int", "bool"))

# ---- E. the engine derives the same environment story as the spec's running examples ------------------------------------------------------------
f = P.analyze_flow("int x = 3;\nprint(x);")
c.check("E1: after `int x = 3;` the NEXT statement receives {x:int} while the declaration itself received the empty environment",
        sf.env_lines(f.value("N1.env_in")) == ["FS:global {}"] and sf.env_lines(f.value("N3.env_in")) == ["FS:global {x:int}"])
c.check("E2: the print's identifier resolves to the declaration's symbol", f.value("N4.symbol").declaration_node_id == "N1" and f.value("N4.type") == "int")
f = P.analyze_flow("print(x);\nint x = 3;")
c.check("E3: a use BEFORE the declaration is unresolved (the future declaration is not in its environment)",
        isinstance(f.value("N2.symbol"), sf.UnknownReference) and f.value("N2.type") == "UNKNOWN")
f = P.analyze_flow("int x = x + 1;")
c.check("E4: the initializer of `int x = x + 1;` does NOT see the declaration being created", isinstance(f.value("N3.symbol"), sf.UnknownReference))
f = P.analyze_flow("int x = 1;\n{\n    int x = 2;\n    print(x);\n}\nprint(x);")
ids = sorted(i for i in f.instance_ids() if i.endswith(".symbol") and f.tree.nodes[i.rsplit(".", 1)[0]].kind == "Identifier")
c.check("E5: shadowing - the inner use resolves to the inner declaration and the outer use (after the block) to the outer one",
        [f.value(i).declaration_node_id for i in ids] == ["N4", "N1"], str([f.value(i) for i in ids]))
c.check("E6: the block's env_out is its env_in - inner declarations do not escape", f.value("N3.env_out") == f.value("N3.env_in") and sf.env_lines(f.value("N3.env_out")) == ["FS:global {x:int}"])

# ---- TREE INVARIANT: every non-root node's parent_id names the node whose children contain it (statements too) ---------------------------------------
from components.compiler_construction import cc_arc8_fixtures as _FX
from components.compiler_construction import cc_arc8_profile as _PR

_bad_parent = []
for _p in list(_FX.ALL_PROGRAMS) + [_FX.Program("cap", "capstone", _FX.CAPSTONE)]:
    _f = _PR.analyze_flow(_p.source)
    if not _f.analyzed:
        continue
    _held = {ch.node_id: n.node_id for n in _f.tree.walk() for _, ch in n.children}
    for _nid, _n in _f.tree.nodes.items():
        if _n.parent_id != _held.get(_nid):
            _bad_parent.append((_p.program_id, _nid, _n.parent_id, _held.get(_nid)))
c.check("PAR1: for EVERY node of EVERY Arc 8 program (statements inside a StmtList included) parent_id equals the node that actually holds it", not _bad_parent, str(_bad_parent[:3]))
_pl = _PR.analyze_flow("print(3 + 4);")
c.check("PAR2: print(3 + 4); has 6 nodes and therefore 5 parent-child links, including Program -> StmtList -> Print", len(_pl.tree.nodes) == 6 and sum(1 for n in _pl.tree.nodes.values() if n.parent_id is not None) == 5
        and _pl.tree.nodes["N1"].parent_id == "N0.body")

c.finish()
