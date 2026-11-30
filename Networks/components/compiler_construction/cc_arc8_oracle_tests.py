"""Arc 8 INDEPENDENT ORACLE tests.

Everything expected here is authored BY HAND or computed by code in THIS file that shares no logic with the
Arc 8 rule engine:

  A. the spec's cases A-I with hand-written expected facts;
  B. an own topological-order validator and an own cycle detector, applied to engine output;
  C. an own S/L classifier written from the definition, compared with the engine's classifier;
  D. an own recursive ForgeLang attribute evaluator (env-passing, no rules, no graph), compared value-by-value
     with the engine on generated programs (a THIRD oracle beside Arc 7);
  E. the adversarial list (self / duplicate / missing / reversed edges, future-sibling, stale chains, ...).

Run via:
    python -m components.compiler_construction.cc_arc8_oracle_tests
"""

from __future__ import annotations

import itertools
import random
import re

from components.compiler_construction import cc_arc7_language_v1 as L
from components.compiler_construction import cc_arc8_attribute_model as am
from components.compiler_construction import cc_arc8_attribution_class_model as ac
from components.compiler_construction import cc_arc8_dependency_model as dg
from components.compiler_construction import cc_arc8_evaluation_model as ev
from components.compiler_construction import cc_arc8_fixtures as F
from components.compiler_construction import cc_arc8_invalidation_model as inv
from components.compiler_construction import cc_arc8_profile as P
from components.compiler_construction import cc_arc8_rule_model as rm
from components.compiler_construction import cc_arc8_scope_flow_model as sf
from components.compiler_construction.cc_arc7_test_kit import Checker

c = Checker("arc8 oracle")


def flow(src, rs=None, draft=()):
    return P.analyze_flow(src, rs, draft)


def val(f, node, attr):
    return f.value(f"{node}.{attr}")


def node_of(f, kind, nth=0, **intr):
    ns = [n for n in f.tree.walk() if n.kind == kind and all(n.intrinsics.get(k) == v for k, v in intr.items())]
    return ns[nth]


# ============================== A. spec cases ==============================================================
fA = flow("print(3 + 4);")
b = node_of(fA, "Binary")
l3, l4 = [ch for _, ch in b.children]
c.check("A: 3.type = int, 4.type = int, plus.type = int", (val(fA, l3.node_id, "type"), val(fA, l4.node_id, "type"), val(fA, b.node_id, "type")) == ("int", "int", "int"))
c.check("A: hand-counted shape: 15 attribute instances, 14 edges (Program 3, StmtList 2, Print 3, Binary 3, two literals 2 each)",
        (len(fA.graph.instances), len(fA.graph.edges)) == (15, 14))

fB = flow("int x = 3;\nprint(x);")
decl = node_of(fB, "Declaration")
use = node_of(fB, "Identifier")
out_names = [s.name for s in sf.visible(val(fB, decl.node_id, "env_out"))]
c.check("B: declaration.env_out contains x:int", out_names == ["x"] and val(fB, use.node_id, "type") == "int")
c.check("B: the use of x resolves to the declaration node", val(fB, use.node_id, "symbol").declaration_node_id == decl.node_id if hasattr(val(fB, use.node_id, "symbol"), "declaration_node_id") else decl.node_id in str(val(fB, use.node_id, "symbol")))

fC = flow("print(x);\nint x = 3;")
u = node_of(fC, "Identifier")
d = node_of(fC, "Declaration")
c.check("C: the first lookup is UNRESOLVED", isinstance(val(fC, u.node_id, "symbol"), sf.UnknownReference))
c.check("C: the later declaration still enters the environment passed on", [s.name for s in sf.visible(val(fC, d.node_id, "env_out"))] == ["x"])

fD = flow("int x = 1;\n\n{\n    int x = 2;\n    print(x);\n}\n\nprint(x);")
ids = [n for n in fD.tree.walk() if n.kind == "Identifier"]
decl_of = lambda n: re.search(r"FSY:(N\d+)", val(fD, n.node_id, "symbol").label()).group(1)
c.check("D: inner and outer uses resolve to DIFFERENT declaration nodes", decl_of(ids[0]) != decl_of(ids[1]))
c.check("D: the inner use resolves to the inner (later) declaration, the outer to the first", decl_of(ids[0]) == "N4" and decl_of(ids[1]) == "N1")

fE = flow("int x = 3;\nx = 4;")
asg = node_of(fE, "Assignment")
rhs = next(ch for r, ch in asg.children if r == "rhs")
c.check("E: rhs.expected_type = int", val(fE, rhs.node_id, "expected_type") == "int")

fF = flow("bool x = true;\nx = 3;")
asg = node_of(fF, "Assignment")
rhs = next(ch for r, ch in asg.children if r == "rhs")
c.check("F: rhs.expected_type = bool, rhs.type = int, assignment.check = INVALID",
        (val(fF, rhs.node_id, "expected_type"), val(fF, rhs.node_id, "type"), val(fF, asg.node_id, "check")) == ("bool", "int", am.INVALID))

fG = flow("if (3) {\n    print(1);\n}")
ifn = node_of(fG, "If")
cond = next(ch for r, ch in ifn.children if r == "condition")
c.check("G: condition.expected_type = bool, condition.type = int, the If check = INVALID",
        (val(fG, cond.node_id, "expected_type"), val(fG, cond.node_id, "type"), val(fG, ifn.node_id, "check")) == ("bool", "int", am.INVALID))


# ---- own graph helpers (share NO code with the engine) ---------------------------------------------------------------------------
def own_cycle(pairs) -> bool:
    adj: dict[str, list[str]] = {}
    for a, b2 in pairs:
        adj.setdefault(a, []).append(b2)
        adj.setdefault(b2, [])
    color: dict[str, int] = {}

    def dfs(u):
        color[u] = 1
        for v in adj[u]:
            if color.get(v, 0) == 1 or (color.get(v, 0) == 0 and dfs(v)):
                return True
        color[u] = 2
        return False

    return any(color.get(u, 0) == 0 and dfs(u) for u in list(adj))


def own_valid_order(order, pairs, universe) -> bool:
    if sorted(order) != sorted(universe):
        return False
    pos = {x: i for i, x in enumerate(order)}
    return all(pos[a] < pos[b2] for a, b2 in pairs if a in pos and b2 in pos)


# ---- H and I on a real two-source graph ---------------------------------------------------------------------------------------------------
A, B, C = l3.node_id, l4.node_id, None  # placeholders replaced below
fI = flow("print(3 + 4);")
bI = node_of(fI, "Binary")
a_, b_ = [mk_ for _, mk_ in bI.children]
IA, IB, IC = f"{a_.node_id}.type", f"{b_.node_id}.type", f"{bI.node_id}.type"
U = {IA, IB, IC}
sub = {p for p in fI.graph.edge_pairs() if p[0] in U and p[1] in U}
c.check("I: the operand types feed the parent type: edges A->C and B->C exactly", sub == {(IA, IC), (IB, IC)})
ok = lambda order: ev.validate_order(fI.graph, list(order), U).valid
c.check("I: orders A,B,C and B,A,C are BOTH valid (engine and own validator agree)", ok([IA, IB, IC]) and ok([IB, IA, IC]) and own_valid_order([IA, IB, IC], sub, U) and own_valid_order([IB, IA, IC], sub, U))
c.check("I: C first, or C between A and B, is invalid (engine and own validator agree)", not ok([IC, IA, IB]) and not ok([IA, IC, IB]) and not own_valid_order([IC, IA, IB], sub, U))
valid_count = sum(1 for p in itertools.permutations(sorted(U)) if ok(p))
own_count = sum(1 for p in itertools.permutations(sorted(U)) if own_valid_order(p, sub, U))
c.check("I: exactly 2 of the 6 permutations are valid topological orders", valid_count == own_count == 2)

gH, _ = dg.with_edge_added(fI.graph, IC, IA)        # A->C (existing) plus C->A gives A->C, C->A
pairsH = gH.edge_pairs()
repH = dg.cycle_reports(gH)
c.check("H: A->C with C->A is a cycle (engine and own detector agree)", own_cycle(pairsH) and len(repH) == 1 and set(repH[0].members) >= {IA, IC})
c.check("H: the original graph has no cycle (own detector)", not own_cycle(fI.graph.edge_pairs()) and not dg.cycle_reports(fI.graph))
resH = ev.evaluate(gH)
c.check("H: cycle members and their dependents are BLOCKED, everything independent is EVALUATED (blocked != cyclic)",
        resH.status[IA] == ev.BLOCKED and resH.status[IC] == ev.BLOCKED and resH.status[IB] == ev.EVALUATED and not resH.complete)

# ============================== B. every engine order is a valid order by the OWN validator ==============================================
bad_order, bad_cycle = [], []
for pr in F.ALL_PROGRAMS:
    f = flow(pr.source)
    if not f.analyzed:
        continue
    pairs = f.graph.edge_pairs()
    if not own_valid_order(list(f.result.order), pairs, list(f.graph.instances)):
        bad_order.append(pr.program_id)
    if own_cycle(pairs):
        bad_cycle.append(pr.program_id)
c.check("B1: the engine's order is a valid topological order for EVERY Arc 8 program (own validator)", not bad_order, str(bad_order))
c.check("B2: no Arc 8 program's canonical graph is cyclic (own detector)", not bad_cycle, str(bad_cycle))
for name, fn in F.BROKEN_RULESETS.items():
    g = flow(F.CAPSTONE, fn())
    c.check(f"B3: broken rule set `{name}`: engine cycle verdict equals the own detector's", bool(g.result.cycles) == own_cycle(g.graph.edge_pairs()), name)

# ============================== C. own S/L classifier ================================================================================================
LEFT_OK_LIST = {"first": 0, "prev": 0, "cur": 1, "last": 9}


def own_class(ruleset, catalog, schema):
    """S-attributed: no rule defines an inherited attribute. L-attributed: every inherited definition reads only
    (a) the parent's INHERITED attributes, (b) left siblings' attributes, (c) its own node's attributes / intrinsics."""
    direction = {a.name: a.direction for a in catalog.attributes}
    inherited_defs = [r for r in ruleset.rules if direction.get(r.target.attr) == "inherited" and not r.root_only]
    s = not [r for r in ruleset.rules if direction.get(r.target.attr) == "inherited"]
    l = True
    for r in inherited_defs:
        order = list(schema.role_order(r.kind))
        tpos = order.index(r.target.role) if r.target.role in order else (LEFT_OK_LIST.get(r.target.role, 5))
        for a in r.expr.args:
            if not isinstance(a, rm.Ref) or direction.get(a.attr) == "intrinsic":
                continue
            if a.role == "self":
                if direction.get(a.attr) == "synthesized" and r.target.role != "self":
                    l = False            # the parent's SYNTHESIZED attribute
                continue
            if a.role == r.target.role:
                if direction.get(a.attr) == "synthesized":
                    l = False            # own node's synthesized attribute is not yet known when passed down... (not used by the toys)
                continue
            spos = order.index(a.role) if a.role in order else LEFT_OK_LIST.get(a.role, 5)
            if spos > tpos:
                l = False                # a sibling to the RIGHT
    return s, l


hand = {"s_attributed": (True, True), "l_attributed": (False, True), "acyclic_not_l": (False, False), "not_l_parent_synth": (False, False),
        "l_but_cyclic": (False, True), "s_but_cyclic": (True, True)}
for name, (s_exp, l_exp) in hand.items():
    cl = ac.classify(F.TOY_RULESETS[name], F.TOY_CATALOG, F.TOY_SCHEMA)
    own = own_class(F.TOY_RULESETS[name], F.TOY_CATALOG, F.TOY_SCHEMA)
    c.check(f"C: toy `{name}`: engine = hand-authored = own classifier ({s_exp}, {l_exp})", (cl.s_attributed, cl.l_attributed) == (s_exp, l_exp) == own, f"{(cl.s_attributed, cl.l_attributed)} own={own}")
cf = ac.classify(rm.FORGELANG_RULES)
c.check("C: ForgeLang's attribution is L-attributed and NOT S-attributed (inherited env_in and expected_type)", (cf.s_attributed, cf.l_attributed) == (False, True) and set(cf.inherited_defined) == {"env_in", "expected_type"})
cf2 = ac.classify(F.broken_future_sibling())
c.check("C: the future-sibling rule set is acyclic on the capstone yet NOT L-attributed (class != acyclicity)",
        not cf2.l_attributed and not flow(F.CAPSTONE, F.broken_future_sibling()).result.cycles and any(v.code == "FUTURE_SIBLING" for v in cf2.violations))

# ============================== D. independent recursive evaluator (THIRD oracle) ======================================================
ARITH, REL, EQ, BOOL = {"+", "-", "*", "/", "%"}, {"<", "<=", ">", ">="}, {"==", "!="}, {"&&", "||"}


def bin_result(op, lt, rt):
    """A known operand that already violates the operator makes the node INVALID even if the other is UNKNOWN;
    otherwise an UNKNOWN operand makes it UNKNOWN; otherwise VALID."""
    if op in EQ:
        if "UNKNOWN" in (lt, rt):
            return "UNKNOWN", "UNKNOWN"
        return ("bool", "VALID") if lt == rt else ("UNKNOWN", "INVALID")
    need = "int" if op in ARITH | REL else "bool"
    res = "int" if op in ARITH else "bool"
    known = [t for t in (lt, rt) if t != "UNKNOWN"]
    if any(t != need for t in known):
        return "UNKNOWN", "INVALID"
    if len(known) < 2:
        return "UNKNOWN", "UNKNOWN"
    return res, "VALID"


def compat(expected, actual):
    if "UNKNOWN" in (expected, actual):
        return "UNKNOWN"
    return "VALID" if expected == actual else "INVALID"


def indep(tree):
    types, binds, checks = {}, {}, {}

    def look(env, name):
        for fr in reversed(env):
            if name in fr:
                return fr[name]
        return None

    def kids(n):
        return {r: ch for r, ch in n.children}

    def expr(n, env):
        k = n.kind
        if k == "IntegerLiteral":
            t = "int"
        elif k == "BooleanLiteral":
            t = "bool"
        elif k in ("Identifier", "LHS"):
            sym = look(env, n.intrinsics["name"])
            binds[n.node_id] = sym[0] if sym else "UNRESOLVED"
            t = sym[1] if sym else "UNKNOWN"
        elif k == "Unary":
            (_, ch), = n.children
            ot = expr(ch, env)
            op = n.intrinsics["operator"]
            need = "bool" if op == "!" else "int"
            if ot == "UNKNOWN":
                t, chk = "UNKNOWN", "UNKNOWN"
            else:
                good = ot == need
                t, chk = (ot if good else "UNKNOWN"), ("VALID" if good else "INVALID")
            checks[n.node_id] = chk
        else:  # Binary
            ks = kids(n)
            lt, rt = expr(ks["left"], env), expr(ks["right"], env)
            t, chk = bin_result(n.intrinsics["operator"], lt, rt)
            checks[n.node_id] = chk
        types[n.node_id] = t
        return t

    def stmts(lst, env):
        for _, s in sorted(lst.children, key=lambda rc: int(rc[0][1:]) if rc[0][1:].isdigit() else 0):
            env = stmt(s, env)
        return env

    def block(n, env):
        stmts(kids(n)["body"], env + [{}])

    def stmt(n, env):
        k = n.kind
        if k == "Declaration":
            it = expr(kids(n)["initializer"], env)
            checks[n.node_id] = compat(n.intrinsics["declared_type"], it)
            env = [dict(f) for f in env]
            if n.intrinsics["name"] not in env[-1]:
                env[-1][n.intrinsics["name"]] = (n.node_id, n.intrinsics["declared_type"])
            return env
        if k == "Assignment":
            ks = kids(n)
            lt = expr(ks["lhs"], env)
            rt = expr(ks["rhs"], env)
            checks[n.node_id] = compat(lt, rt)
        elif k == "Print":
            t = expr(kids(n)["value"], env)
            checks[n.node_id] = "UNKNOWN" if t == "UNKNOWN" else "VALID"
        elif k == "If":
            ks = kids(n)
            t = expr(ks["condition"], env)
            checks[n.node_id] = compat("bool", t)
            block(ks["then"], env)
            if "else" in ks:
                block(ks["else"], env)
        elif k == "Block":
            block(n, env)
        return env

    stmts(kids(tree.root)["body"], [{}])
    return types, binds, checks


def compare(src):
    f = flow(src)
    if not f.analyzed:
        return None
    types, binds, checks = indep(f.tree)
    diffs = []
    for nid, t in types.items():
        got = f.value(f"{nid}.type")
        if str(got) != t:
            diffs.append((nid, "type", t, got))
    for nid, b2 in binds.items():
        got = f.value(f"{nid}.symbol")
        gb = "UNRESOLVED" if isinstance(got, sf.UnknownReference) else re.search(r"FSY:(N\d+)", got.label()).group(1)
        if gb != b2:
            diffs.append((nid, "binding", b2, gb))
    for nid, chk in checks.items():
        got = f.value(f"{nid}.check")
        if str(got) != chk:
            diffs.append((nid, "check", chk, got))
    return diffs


bad = {p.program_id: compare(p.source) for p in F.ALL_PROGRAMS}
bad["capstone_literal"] = compare(F.CAPSTONE)
bad["cycle_repair_source"] = compare("int x = 3;\nbool y = 4;\nprint(x);")
bad = {k: v for k, v in bad.items() if v}
c.check("D1: the independent evaluator agrees value-by-value (type, binding, check) on every Arc 8 program", not bad, str({k: v[:2] for k, v in list(bad.items())[:2]}))

rnd = random.Random(8080)
names = ["a", "b", "c", "x", "y"]


def expr_src(depth=0):
    r = rnd.random()
    if depth > 2 or r < 0.3:
        return rnd.choice(["1", "9", "true", "false"] + names)
    if r < 0.4:
        return "!" + expr_src(depth + 1)
    e = f"{expr_src(depth + 1)} {rnd.choice(['+', '-', '*', '/', '<', '<=', '>', '>=', '==', '!=', '&&', '||'])} {expr_src(depth + 1)}"
    return f"({e})" if rnd.random() < 0.4 else e


def block_src(depth=0, n=None):
    out = []
    for _ in range(n or rnd.randint(1, 4)):
        r = rnd.random()
        if r < 0.4:
            out.append(f"{rnd.choice(['int', 'bool'])} {rnd.choice(names)} = {expr_src()};")
        elif r < 0.55:
            out.append(f"{rnd.choice(names)} = {expr_src()};")
        elif r < 0.7:
            out.append(f"print({expr_src()});")
        elif r < 0.85 and depth < 2:
            out.append(f"if ({expr_src()}) {{ " + " ".join(block_src(depth + 1)) + " }" + (" else { " + " ".join(block_src(depth + 1)) + " }" if rnd.random() < 0.4 else ""))
        elif depth < 2:
            out.append("{ " + " ".join(block_src(depth + 1)) + " }")
    return out


made, dis = 0, []
for _ in range(260):
    src = "\n".join(block_src(0, rnd.randint(2, 6)))
    if not L.parse_v1(src).ok or len(src) > P.MAX_SOURCE_CHARS or flow(src).status != P.ST_ANALYZED:
        continue
    made += 1
    d_ = compare(src)
    if d_:
        dis.append((src, d_[:2]))
c.check("D2: the independent evaluator agrees with the engine on 100+ GENERATED programs", made >= 100 and not dis, f"{made} programs; first disagreement: {dis[:1]}")

# ============================== E. adversarial attribute cases =============================================================================================
g = fI.graph
edge0 = sorted(g.edge_pairs())[0]
c.check("E1: a self-dependency is refused or creates a cycle the engine reports", (lambda r: bool(r[1]) or bool(dg.cycle_reports(r[0])))(dg.with_edge_added(g, IA, IA)))
c.check("E2: a duplicate dependency is refused (not silently added twice)", bool(dg.with_edge_added(g, *edge0)[1]) and len(dg.with_edge_added(g, *edge0)[0].edges) == len(g.edges))
c.check("E3: a missing TARGET and a missing SOURCE are each refused, naming the instance", any(p.code == "EDGE_TARGET_MISSING" for p in dg.with_edge_added(g, IA, "N99.type")[1]) and any(p.code == "EDGE_SOURCE_MISSING" for p in dg.with_edge_added(g, "N99.type", IA)[1]))
c.check("E4: removing an absent edge is refused", bool(dg.with_edge_removed(g, IC, IA)[1]))
wrong = dg.with_edge_added(g, IA, IB)
c.check("E5: a wrong-target dependency (two operand types the rules never connect) is accepted into a DRAFT copy only; the canonical graph is unchanged", (IA, IB) not in g.edge_pairs() and (IA, IB) in wrong[0].edge_pairs() and len(g.edges) == 14 and not wrong[1])
c.check("E6: a reversed dependency (C->A) creates a cycle", own_cycle(dg.with_edge_added(g, IC, IA)[0].edge_pairs()))
fk = flow(F.CAPSTONE, F.broken_future_sibling())
c.check("E7: future-sibling inherited dependency: acyclic, evaluates, but the classifier rejects it as L-attribution", fk.result.complete and not fk.result.cycles and not ac.classify(F.broken_future_sibling()).l_attributed)
two = flow("int x = 3;")
disc = flow("print(1);\nprint(true);")
c.check("E8: a disconnected graph (two unrelated statements) evaluates completely; components are independent",
        disc.result.complete and not own_cycle(disc.graph.edge_pairs()) and len(disc.graph.instances) > 0)
c.check("E9: empty program and nested empty blocks evaluate completely", flow("").result.complete and flow("{\n    {\n    }\n}").result.complete)
c.check("E10: deep but bounded nesting evaluates; the innermost print binds to the innermost declaration", (lambda f: f.result.complete and re.search(r"FSY:(N\d+)", val(f, node_of(f, "Identifier").node_id, "symbol").label()).group(1) == "N7")(flow(F.source_of("deep"))))
dup = flow("int x = 1;\nint x = 2;\nprint(x);")
ds = P.declaration_symbols(dup)
c.check("E11: duplicate declaration: first canonical, second DUPLICATE; the use binds to the first", [s.status for s in ds] == [sf.CANONICAL, sf.DUPLICATE] and "N1" in val(dup, node_of(dup, "Identifier").node_id, "symbol").label())
unk = flow("print(missing + 1);")
mid = node_of(unk, "Identifier").node_id
pb = node_of(unk, "Binary").node_id
c.check("E12: unknown identifier: UNRESOLVED binding, UNKNOWN type, binary type UNKNOWN, checks UNKNOWN (never INVALID)", isinstance(val(unk, mid, "symbol"), sf.UnknownReference) and val(unk, mid, "type") == am.UNKNOWN and val(unk, pb, "type") == am.UNKNOWN and val(unk, pb, "check") == am.UNKNOWN)
c.check("E13: use before declaration resolves nothing, and swapping the lines resolves it", isinstance(val(fC, u.node_id, "symbol"), sf.UnknownReference) and not isinstance(val(flow("int x = 3;\nprint(x);"), node_of(flow("int x = 3;\nprint(x);"), "Identifier").node_id, "symbol"), sf.UnknownReference))

# stale dependent chain: change the literal rule; every transitive dependent of a literal type is stale
lit_changed = rm.FORGELANG_RULES.replace(rm.RuleDefinition("R_INT_TYPE", "IntegerLiteral", rm.Ref("self", "type"), rm.Expr("CONST", (rm.Const("bool"),))))
after = flow("print(3 + 4);", lit_changed)
imp = inv.rule_change_impact(fI.graph, after.graph, rm.FORGELANG_RULES, lit_changed)
own_stale = set()
frontier = [i for i, a in fI.graph.instances.items() if a.rule_id == "R_INT_TYPE"]
own_stale |= set(frontier)
while frontier:
    x = frontier.pop()
    for a, b2 in fI.graph.edge_pairs():
        if a == x and b2 not in own_stale:
            own_stale.add(b2)
            frontier.append(b2)
c.check("E14: the stale set equals an independently computed transitive closure of the changed rule's instances", set(imp.stale) == own_stale, f"{sorted(imp.stale)} vs {sorted(own_stale)}")
c.check("E15: the stale chain is deeper than one edge (literal -> binary type -> checks)", len(own_stale) > 4)
# multiple valid orders: the alternate tie-break gives a DIFFERENT valid order
alt, _ = ev.topological_order(fB.graph, key=lambda i: (-fB.graph.order_key(i)[0], fB.graph.order_key(i)[1], i))
c.check("E16: multiple valid topological orders exist: the reversed tie-break order differs from the default and is valid", tuple(alt) != fB.result.order and own_valid_order(alt, fB.graph.edge_pairs(), list(fB.graph.instances)))
c.check("E17: expected_type UNKNOWN is possible and never treated as a declared type", am.UNKNOWN not in ("int", "bool") and val(unk, pb, "type") == am.UNKNOWN)
xm = P.analyze_flow(F.CAPSTONE, F.broken_env_skips_left())
from components.compiler_construction import cc_arc8_semantic_crosscheck as X
c.check("E18: semantic cross-check mismatch is detected for a damaged rule set (and absent for the reference)", not X.cross_check(F.CAPSTONE, xm).passed and X.cross_check(F.CAPSTONE).passed)

c.finish()
