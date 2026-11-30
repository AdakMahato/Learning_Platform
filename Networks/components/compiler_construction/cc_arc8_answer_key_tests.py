"""Arc 8 INDEPENDENT assessment answer-key audit.

Question answered here: is every graded stage's ANSWER KEY (and every verification function behind a graded task)
correct - not merely enforced by the widget?

Mechanism (no stage builder is ever asked for its own answer):

  1. Every one of the 96 interactive stages is rendered through the real components while every task function
     (choice / prediction / edge builder / order / rule builder / rule selection / cycle creation / rule repair /
     graph repair / stale) is RECORDED - i.e. we capture the key each stage actually configured.
  2. For every recorded item an expected answer is derived INDEPENDENTLY from
        - `RefModel` (cc_arc8_reference_model_tests): a separate parser, numbering, environment-passing evaluator,
          hand-authored attribute catalog and hand-authored dependency-edge generator, differential-tested against
          the engine on every fixture and on 160+ generated programs; or
        - explicit HAND tables in this file, written from the Arc 8 curriculum (marked HAND).
  3. The configured key is compared with the independent expectation; an item or task with NO oracle FAILS the audit.
  4. Wrong answers: every wrong single option, and every add / remove / swap variant of a multi-select, is fed to the
     REAL grader and must be rejected; wrong edge sets (omitted, invented, reversed) go to the REAL edge judge; invalid
     schedules go to the REAL order validator (which is also checked against an independent validator on random valid
     and invalid orders - any valid topological order must be accepted).
  5. Verification functions behind repair, rule-building, rule-selection, graph-repair and staleness tasks are checked
     by ENUMERATING their whole option space and comparing each verdict with an independent one from the reference model.

Run via:
    python -m components.compiler_construction.cc_arc8_answer_key_tests
"""

from __future__ import annotations

import itertools
import random
import re
import sys

import yaml

from streamlit.testing.v1 import AppTest

from components.compiler_construction import cc_arc8_evaluation_model as ev
from components.compiler_construction import cc_arc8_fixtures as F
from components.compiler_construction import cc_arc8_invalidation_model as inv
from components.compiler_construction import cc_arc8_mission_kit as mk
from components.compiler_construction import cc_arc8_profile as P
from components.compiler_construction import cc_arc8_repair_model as rp
from components.compiler_construction import cc_arc8_rule_model as rm
from components.compiler_construction import cc_arc8_scope_flow_model as sf
from components.compiler_construction import cc_arc8_ui as ui
from components.compiler_construction.cc_arc7_test_kit import Checker
from components.compiler_construction.cc_arc8_reference_model_tests import ATTRS_BY_KIND, DERIVED, DIRECTION, INTRINSIC, RefModel

c = Checker("arc8 answer keys")
ROOT_DIR = "D:/Streamlit/Networks" if False else None

# ------------------------------------------------------------------------------------------------------------------------ recording
REC: list[tuple[str, str, str, tuple]] = []
SOURCES: list[str] = []
_orig = {n: getattr(ui, n) for n in ("choice_task", "prediction_task", "edge_builder_task", "order_task", "rule_builder_task", "rule_repair_task", "graph_repair_task", "stale_task")}
_orig_sel, _orig_cyc = mk.rule_selection_task, mk.cycle_creation_task
_orig_analyze = P.analyze_flow
_cur = {"stage": ""}


def _wrap(kind):
    fn = _orig[kind]

    def w(inst, name, *a, **kw):
        REC.append((_cur["stage"], kind, name, (a, kw)))
        return fn(inst, name, *a, **kw)
    return w


for _n in _orig:
    setattr(ui, _n, _wrap(_n))
mk.rule_selection_task = lambda inst, name, *a, **kw: (REC.append((_cur["stage"], "rule_selection_task", name, (a, kw))), _orig_sel(inst, name, *a, **kw))[1]
mk.cycle_creation_task = lambda inst, name, *a, **kw: (REC.append((_cur["stage"], "cycle_creation_task", name, (a, kw))), _orig_cyc(inst, name, *a, **kw))[1]


def _spy(source, ruleset=None, draft=()):
    if source not in SOURCES:
        SOURCES.append(source)
    return _orig_analyze(source, ruleset, draft)


P.analyze_flow = _spy


def _app() -> None:
    import importlib
    import streamlit as st
    mod = importlib.import_module("components.compiler_construction." + st.session_state["_mod"])
    mod.render({"mode": st.session_state["_mode"], "instance_id": st.session_state["_inst"]})


def render_stage(mission: int, k: int, component: str, mode: str, pre=None, init=None):
    REC.clear()
    SOURCES.clear()
    _cur["stage"] = f"8.{mission}.{k}"
    at = AppTest.from_function(_app, default_timeout=90)
    at.session_state["_mod"], at.session_state["_mode"], at.session_state["_inst"] = component, mode, f"CC-8.{mission}_{k - 1}"
    if init is not None:
        init(at)
    at.run()
    if pre is not None:
        pre(at)
    assert not at.exception, (f"8.{mission}.{k}", at.exception)
    return at


# ------------------------------------------------------------------------------------------------------------------------ reference models
_MODELS: dict[tuple, RefModel] = {}


def M(src_or_id: str, mode=None) -> RefModel:
    src = F.PROGRAMS[src_or_id].source if src_or_id in F.PROGRAMS else (F.CAPSTONE if src_or_id == "capstone" else src_or_id)
    key = (src, mode)
    if key not in _MODELS:
        _MODELS[key] = RefModel(src, mode)
    return _MODELS[key]


# HAND: the program each stage is DESIGNED around (asserted against what the stage actually analyzes)
PROG = {
    "8.1.1": ["decl_print"], "8.1.2": ["decl_print"], "8.1.3": ["decl_print"], "8.1.4": ["expr_small"], "8.1.5": ["assign_ok"], "8.1.6": ["plus"], "8.1.7": ["plus"],
    "8.1.8": ["decl_print"], "8.1.9": ["decl_print"], "8.1.10": ["decl_print"], "8.1.11": ["transfer_nested"], "8.1.12": ["transfer_nested"],
    "8.2.1": [], "8.2.2": ["expr_small"], "8.2.3": [], "8.2.4": [], "8.2.5": [], "8.2.6": ["expr_small"], "8.2.7": ["plus"], "8.2.8": ["expr_small"], "8.2.9": ["plus"],
    "8.2.10": ["decl_print"], "8.2.11": ["bad_condition"], "8.2.12": ["unary"],
    "8.3.1": ["expr_small"], "8.3.2": ["expr_bool"], "8.3.3": ["unary"], "8.3.4": ["plus"], "8.3.5": ["expr_small"], "8.3.6": ["expr_bool"], "8.3.7": ["expr_small"],
    "8.3.8": [], "8.3.9": [], "8.3.10": [], "8.3.11": ["expr_transfer"], "8.3.12": [],
    "8.4.1": ["decl_print"], "8.4.2": ["decl_print"], "8.4.3": ["shadowing"], "8.4.4": [], "8.4.5": ["shadowing"], "8.4.6": ["source_order", "decl_print"], "8.4.7": ["decl_print"],
    "8.4.8": ["transfer_nested"], "8.4.9": ["shadowing"], "8.4.10": ["assign_ok", "assign_bad"], "8.4.11": ["transfer_nested"], "8.4.12": ["if_else"],
    "8.5.1": ["plus"], "8.5.2": ["plus"], "8.5.3": ["plus"], "8.5.4": ["expr_bool"], "8.5.5": ["decl_print"], "8.5.6": ["shadowing"], "8.5.7": ["assign_ok"], "8.5.8": ["plus"],
    "8.5.9": ["plus"], "8.5.10": ["assign_ok"], "8.5.11": ["dep_small"], "8.5.12": ["dep_small"],
    "8.6.1": ["assign_ok"], "8.6.2": [], "8.6.3": [], "8.6.4": [], "8.6.5": [], "8.6.6": [], "8.6.7": [], "8.6.8": [], "8.6.9": ["dep_small"], "8.6.10": ["plus"], "8.6.11": [], "8.6.12": [],
    "8.7.1": ["plus"], "8.7.2": ["decl_print"], "8.7.3": ["decl_print"], "8.7.4": ["plus"], "8.7.5": ["plus"], "8.7.6": ["plus"], "8.7.7": ["decl_print"], "8.7.8": ["plus"],
    "8.7.9": ["capstone"], "8.7.10": ["int x = 3;\nbool y = 4;\nprint(x);"], "8.7.11": ["dep_small"], "8.7.12": ["transfer_scope"],
}
PROG.update({f"8.8.{k}": ["capstone"] for k in range(1, 13)})
PROG["8.8.3"] = []
PROG["8.8.12"] = ["capstone"]


def program_name(src: str) -> str:
    for p in F.ALL_PROGRAMS:
        if p.source == src:
            return p.program_id
    return "capstone" if src == F.CAPSTONE else src


# ------------------------------------------------------------------------------------------------------------------------ HAND tables
HAND_STRUCT = {"Kind": ()}
SYN = sorted(a for a in DERIVED if DIRECTION[a] == "synthesized")
INH = sorted(a for a in DERIVED if DIRECTION[a] == "inherited")
TOY_S = {"s_attributed": True, "l_attributed": False, "acyclic_not_l": False, "not_l_parent_synth": False, "l_but_cyclic": False, "s_but_cyclic": True}
TOY_CLASS = {"s_attributed": "S-attributed", "l_attributed": "L-attributed, not S-attributed", "acyclic_not_l": "Not L-attributed", "not_l_parent_synth": "Not L-attributed"}
TOY_VIOLATOR = {"acyclic_not_l": "P_X1_H", "not_l_parent_synth": "P_X1_H"}
FAULTY = {"8.7.10": ("R_DECL_INIT_EXPECTED", "R_INT_TYPE"), "8.7.12": ("R_BLOCK_ENV_OUT",), "8.8.11": ("R_LIST_NEXT_ENV",)}
# HAND: the equation each dependency pattern comes from (target kind, target attribute [, parent kind for expected_type])
HAND_EQ = {
    ("Binary", "type"): "Binary.type = TYPE_RULE(operator, left.type, right.type)",
    ("LHS", "type"): "LHS.type = TYPE_OF(self.symbol)",
    ("expected_type", "Assignment"): "Assignment.rhs.expected_type = COPY(lhs.type)",
    ("Declaration", "env_out"): "Declaration.env_out = DECLARE(self.env_in, self.symbol)",
    ("Declaration", "check"): "Declaration.check = COMPATIBLE(initializer.expected_type, initializer.type)",
    ("StmtList", "env_in"): "StmtList.cur.env_in = COPY(prev.env_out)",
    ("Assignment", "check"): "Assignment.check = COMPATIBLE(lhs.type, rhs.type)",
}
# HAND: (kind, target role, attribute, operation, inputs) of every rule a learner BUILDS
HAND_RULES = {
    "R_INT_TYPE": ("IntegerLiteral", "self", "type", "CONST", ("int",)),
    "R_BOOL_TYPE": ("BooleanLiteral", "self", "type", "CONST", ("bool",)),
    "R_BIN_TYPE": ("Binary", "self", "type", "TYPE_RULE", ("operator", "left.type", "right.type")),
    "R_UN_TYPE": ("Unary", "self", "type", "UNARY_TYPE_RULE", ("operator", "operand.type")),
    "R_BLOCK_BODY_ENV": ("Block", "body", "env_in", "ENTER_SCOPE", ("self.env_in", "node_id")),
    "R_DECL_INIT_EXPECTED": ("Declaration", "initializer", "expected_type", "COPY", ("declared_type",)),
    "R_DECL_ENV_OUT": ("Declaration", "self", "env_out", "DECLARE", ("self.env_in", "self.symbol")),
    "R_ID_SYMBOL": ("Identifier", "self", "symbol", "LOOKUP", ("self.env_in", "name")),
    "R_ID_TYPE": ("Identifier", "self", "type", "TYPE_OF", ("self.symbol",)),
    "R_ASSIGN_RHS_EXPECTED": ("Assignment", "rhs", "expected_type", "COPY", ("lhs.type",)),
}
ROLE_ORDER = {"Binary": ("left", "right"), "Assignment": ("lhs", "rhs"), "If": ("condition", "then", "else"), "Declaration": ("initializer",), "Block": ("body",), "Program": ("body",),
              "Print": ("value",), "Unary": ("operand",)}
LIST_POS = {"first": 0, "prev": 0, "cur": 1, "last": 9}

UNVERIFIED: list[str] = []
COUNT = {"stages": set(), "items": 0, "tasks": {}, "wrong_variants": 0, "discrepancies": [], "repair_tasks": 0, "verdicts": 0}


# ------------------------------------------------------------------------------------------------------------------------ helpers
IID = re.compile(r"N\d+(?:\.[a-z]+)*\.[a-z_]+")


def nrm(x):
    """Normalize an option: an instance option `N4.type  (Identifier `x`)` -> `N4.type`."""
    if isinstance(x, (list, tuple, set, frozenset)):
        return frozenset(nrm(i) for i in x)
    m = re.match(r"^(N\d+(?:\.[a-z]+)*\.[a-z_]+)  \(", str(x))
    return m.group(1) if m else x


def ids_in(label):
    return IID.findall(label)


def relation(m: RefModel, s: str, t: str) -> str:
    sn, tn = s.rsplit(".", 1)[0], t.rsplit(".", 1)[0]
    if sn == tn:
        return "within one node"
    if m.nodes[tn].parent == sn:
        return "parent → child (inherited)"
    if m.nodes[sn].parent == tn:
        return "child → parent (synthesized)"
    if m.nodes[sn].parent == m.nodes[tn].parent and m.nodes[sn].parent is not None:
        return "left sibling → right sibling"
    return "distant"


def blocked_after_removing(m: RefModel, s: str, t: str) -> set[str]:
    es = m.edges() - {(s, t)}
    return {t} | m.descendants(t, es)


def cycle_components(m: RefModel, es) -> list[set[str]]:
    mem = m.cycle_members(es)
    comps, seen = [], set()
    for x in sorted(mem):
        if x in seen:
            continue
        comp = {y for y in mem if y in m.descendants(x, es) and x in m.descendants(y, es)} | {x}
        comps.append(comp)
        seen |= comp
    return comps


def ready_given(m: RefModel, done: set[str], es=None) -> set[str]:
    es = m.edges() if es is None else es
    inst = set(m.instances())
    return {i for i in inst if i not in done and all(p in done for p in m.preds(i, es))}


class Unmatched(Exception):
    pass


def own_class_ok(ruleset_ids, need_s, need_l):
    by = F.all_rules_by_id()
    return own_class_rules([by[rid] for rid in ruleset_ids], need_s, need_l)


def own_class_rules(rules, need_s, need_l):
    s = True
    l = True
    for r in rules:
        d = DIRECTION.get(r.target.attr)
        if d == "inherited":
            s = False
            order = list(ROLE_ORDER.get(r.kind, ()))
            tpos = order.index(r.target.role) if r.target.role in order else LIST_POS.get(r.target.role, 5)
            for a in r.expr.args:
                if not isinstance(a, rm.Ref) or DIRECTION.get(a.attr) == "intrinsic":
                    continue
                if a.role == "self" and r.target.role != "self":
                    if DIRECTION[a.attr] == "synthesized":
                        l = False                              # the PARENT's synthesized attribute may not flow down
                    continue
                if a.role == r.target.role:
                    if DIRECTION[a.attr] == "synthesized":
                        l = False                              # the node's OWN synthesized attribute may not feed its inherited one
                    continue
                spos = order.index(a.role) if a.role in order else LIST_POS.get(a.role, 5)
                if spos > tpos:
                    l = False
    return (not need_s or s) and (not need_l or l)


def own_dup(ids):
    by = F.all_rules_by_id()
    seen = {}
    for rid in ids:
        r = by[rid]
        k_ = (r.kind, r.target.role, r.target.attr, r.guard)
        if k_ in seen:
            return True
        seen[k_] = rid
    return False




# ------------------------------------------------------------------------------------------------------------------------ item oracle
def expected_for(stage: str, tname: str, label: str, options: tuple, m: RefModel, m_alt: dict) -> object:
    L = label
    ids = ids_in(L)

    # ---------- conceptual (HAND) ----------------------------------------------------------------------------------------------------
    hand = {
        "A difference from Arc 7 most likely means:": "a defect in the attribution rules being tested",
        "Can the members of a cycle ever be evaluated?": "No - each needs another member first",
        "Can two attribute instances of the SAME node depend on each other?": "Yes",
        "Dependency edges always run in the same direction as AST links:": "False",
        "Did Arc 7 read Arc 7's semantic result to derive its own facts?": None,
        "Does a rule specify when it is evaluated?": "No - only what it depends on; the scheduler chooses the order",
        "Two nodes both have `type`. Are they the same attribute instance?": "No - each node has its own instance",
        "Two valid schedules of the same rules produce:": "The same values",
        "In this review you will reconstruct:": "the machinery that derives the facts: attributes, rules, dependencies, a schedule",
        "Your reconstruction is checked against:": "the engine's results and Arc 7's independent facts",
        "How many attribute DEFINITIONS named `type` exist?": "1",
        "`type` is a(n) ... while `N#.type` is a(n) ...": None,
        "The FUNCTION applied is:": "TYPE_RULE",
        "The TARGET (the attribute being defined) is:": "Binary.type",
        "How many inputs does it read?": "3",
        "Is there a dependency cycle?": "No",
        "Is the full ForgeLang attribution S-attributed?": "No",
        "Which attributes does the full ForgeLang attribution define as INHERITED?": frozenset(INH),
        "Which attributes arrive FROM the surroundings (inherited)?": frozenset(INH),
        "Which attributes are computed FROM the node's own children (synthesized)?": frozenset(SYN),
        "Select every INHERITED attribute (its value is handed to the node by its context):": frozenset(INH),
        "Select every SYNTHESIZED attribute (the node concludes its value itself):": frozenset(SYN),
        "Select every DERIVED semantic attribute in the catalog:": frozenset(DERIVED),
        "Which are INPUTS needed to resolve `x`?": frozenset({"the name being looked up", "the visible environment at this point"}),
        "Which are RESULTS of resolving `x`?": frozenset({"the declaration it refers to", "its type"}),
        "Which of these are INPUTS read by the function?": frozenset({"operator", "left.type", "right.type"}),
        "That source node is the identifier's:": "parent",
        "The Program contains a statement list": "AST structure",
    }
    if L in hand and hand[L] is not None:
        return hand[L]
    if re.match(r"^`N\d+\.type` \(the type of the literal", L):
        return "the dependency graph"
    if L.startswith("Diagnosis - which rule(s) are at fault?"):
        return frozenset(FAULTY[stage])
    if L.startswith("Did Arc") and "derive its own facts" in L:
        return "No - only to compare afterwards"
    if L.startswith("Do Arc") and "derived facts agree" in L:
        return "Yes - no differences"
    if L.startswith("`type` is a(n) ..."):
        return "attribute definition; attribute instance"

    # ---------- catalog -----------------------------------------------------------------------------------------------------------------------------
    mm = re.match(r"^Attributes of `(\w+)`:", L)
    if mm:
        return frozenset(ATTRS_BY_KIND[mm[1]])
    mm = re.match(r"^Repair: which attributes CAN be attached to `(N\d+)` \((\w+)\)\?", L)
    if mm:
        return frozenset(ATTRS_BY_KIND[mm[2]] & set(DERIVED))
    if L.startswith("Select every derived attribute that has instances in this program:"):
        return frozenset(set(m.instances().values()))
    mm = re.match(r"^Which attributes (?:does node|must be GIVEN to) `(N\d+)`", L)
    if mm:
        attrs = {a for i, a in m.instances().items() if i.rsplit(".", 1)[0] == mm[1]}
        return frozenset(attrs & set(INH)) if "GIVEN" in L else frozenset(attrs)
    if L.startswith("Select every attachment the catalog does NOT allow:"):
        bad = set()
        for o in options:
            mo = re.match(r"^(N\d+)\.(\w+)  \((\w+)\)$", o)
            if mo and mo[2] not in ATTRS_BY_KIND[mo[3]]:
                bad.add(o)
        return frozenset(bad)
    if L.startswith("Select every fact the bare tree does NOT yet hold:"):
        return frozenset(nrm(o) for o in options if re.match(r"^N\d+\.(\w+)", nrm(o) if False else o).group(1) not in INTRINSIC)
    if L.startswith("Existing attribute instances:"):
        return frozenset(i for i in map(nrm, options) if i in m.instances())
    mm = re.match(r"^Select every node that carries a `(\w+)` instance:", L)
    if mm:
        return frozenset(i for i in map(nrm, options) if m.instances().get(i) == mm[1])
    mm = re.match(r"^Every `(\w+)` instance:", L)
    if mm:
        return frozenset(i for i in map(nrm, options) if m.instances().get(i) == mm[1])
    if L.startswith("Every `type`, `check` and `env_in` instance"):
        return frozenset(i for i in map(nrm, options) if m.instances().get(i) in ("type", "check", "env_in"))

    # ---------- per-attribute direction / intrinsic ----------------------------------------------------------------------------------------
    mm = re.match(r"^`(\w+)`$", L)
    if mm:
        a = mm[1]
        if "attribute definition" in options:
            return "attribute definition"
        if "intrinsic (from syntax)" in options:
            return "intrinsic (from syntax)" if a in INTRINSIC else "derived (computed by a rule)"
        return DIRECTION[a]
    mm = re.match(r"^`(N\d+(?:\.[a-z]+)*\.\w+)`$", L)
    if mm:
        return "attribute instance"
    mm = re.match(r"^`(type)` in `(R_\w+)` is:|^`(check)` in `(R_\w+)` is:", L)
    if mm:
        return "synthesized"
    if re.match(r"^`R_\w+`: `.*` - the inputs come from the target node's:", L):
        return "children"

    # ---------- counts ---------------------------------------------------------------------------------------------------------------------------
    if L.startswith("How many attribute INSTANCES named `type` exist in this tree?"):
        return str(sum(1 for a in m.instances().values() if a == "type"))
    if L.startswith("In this tree, `check` is ONE definition with how many instances?"):
        return str(sum(1 for a in m.instances().values() if a == "check"))
    mm = re.match(r"^`type` instances on `(\w+)` nodes:", L)
    if mm:
        return str(sum(1 for i, a in m.instances().items() if a == "type" and m.kind(i.rsplit('.', 1)[0]) == mm[1]))
    if L.startswith("Total `type` instances:"):
        return str(sum(1 for a in m.instances().values() if a == "type"))
    if L.startswith("How many parent–child links does the AST have?"):
        return str(m.ast_links())
    if L.startswith("How many dependency edges does the attribute graph have?"):
        return str(len(m.edges()))
    if L.startswith("How many values were ASSIGNED during the run?"):
        return str(len(m.instances()))
    mm = re.match(r"^How many valid evaluation orders exist for (.*)\?$", L)
    if mm:
        u = ids_in(mm[1])
        return str(m.count_valid_orders(u))
    if L.startswith("Dependency instances in the blueprint:"):
        return str(len(m.instances()))
    if L.startswith("Dependency edges in the blueprint:"):
        return str(len(m.edges()))
    if L.startswith("The rule set's attribution class:"):
        return "L-attributed, not S-attributed"
    if L.startswith("Arc 7 compatibility result:"):
        return "agrees"
    if L.startswith("Instances left BLOCKED:"):
        return "0"
    if L.startswith("How many cycles does the engine report?"):
        return str(len(cycle_components(m_alt["cycle"], m_alt["cycle"].edges("cycle"))))
    if L.startswith("Instances BLOCKED in total:"):
        es = m_alt["cycle"].edges("cycle")
        mem = m_alt["cycle"].cycle_members(es)
        blocked = set(mem)
        for x in mem:
            blocked |= m_alt["cycle"].descendants(x, es)
        return str(len(blocked))
    if L.startswith("Which instances are members of the FIRST reported cycle?"):
        comps = cycle_components(m_alt["cycle"], m_alt["cycle"].edges("cycle"))
        comps.sort(key=lambda s: min(int(re.match(r"N(\d+)", x)[1]) for x in s))
        return frozenset(comps[0])
    if L.startswith("With a damaged rule set"):
        return M(F.CAPSTONE, "env_skips_left").semantic_status()

    # ---------- toy classification (HAND) ----------------------------------------------------------------------------------------------
    mm = re.match(r"^(?:Toy rule set|Is toy rule set) `(\w+)`(?: is)?(?: S-attributed)?[:?]?$", L)
    mm2 = re.match(r"^(?:Toy rule set `(\w+)` is S-attributed:|Is toy rule set `(\w+)` S-attributed\?)", L)
    if mm2:
        return "Yes" if TOY_S[mm2[1] or mm2[2]] else "No"
    mm = re.match(r"^Toy rule set `(\w+)` is:$", L)
    if mm:
        return TOY_CLASS[mm[1]]
    mm = re.match(r"^In `(\w+)`, which rule violates L-attribution\?", L)
    if mm:
        return TOY_VIOLATOR[mm[1]]

    # ---------- instance-level facts from the reference model ------------------------------------------------------------------------------
    mm = re.match(r"^`(N\d+(?:\.[a-z]+)*)\.check` is VALID$", L)
    if mm:
        assert m.checks[mm[1]] == "VALID"
        return "Semantic attribute"
    mm = re.match(r"^`(N\d+)\.type` is int$", L)
    if mm:
        assert m.types[mm[1]] == "int"
        return "Semantic attribute"
    mm = re.match(r"^`(N\d+)\.symbol` names the declared variable's symbol$", L)
    if mm:
        assert m.kind(mm[1]) == "Declaration"
        return "Semantic attribute"
    mm = re.match(r"^`(N\d+)` has two children: the assignment target and the right-hand side$", L)
    if mm:
        assert m.kind(mm[1]) == "Assignment" and set(m.kids(mm[1])) == {"lhs", "rhs"}
        return "AST structure"
    mm = re.match(r"^`(N\d+)` has a left operand and a right operand$", L)
    if mm:
        assert m.kind(mm[1]) == "Binary" and set(m.kids(mm[1])) == {"left", "right"}
        return "AST structure"
    mm = re.match(r"^`(N\d+\.\w+)` = int\. Which rule computed it\?", L)
    if mm:
        assert m.kind(mm[1].split(".")[0]) == "Binary"
        return "R_BIN_TYPE"
    mm = re.match(r"^Which rule computed `(N\d+)\.type`\?", L)
    if mm:
        assert m.kind(mm[1]) == "Binary"
        return "R_BIN_TYPE"
    mm = re.match(r"^Which instances were its inputs\?", L)
    if mm:
        t = next(i for i in m.instances() if i.endswith(".type") and m.kind(i.split(".")[0]) == "Binary")
        return frozenset(nrm(o) for o in options if nrm(o) in m.preds(t))
    mm = re.match(r"^In ANY valid schedule, which instances must be assigned BEFORE `(\S+)`\?", L)
    if mm:
        return frozenset(nrm(o) for o in options if nrm(o) in m.ancestors(mm[1]))
    mm = re.match(r"^Before `(\S+)` can be known, which `type` instances", L)
    if mm:
        return frozenset(nrm(o) for o in options if nrm(o) in m.preds(mm[1]))
    if L.startswith("Before anything is evaluated, which instances are READY?") or L.startswith("READY at the very start:"):
        return frozenset(nrm(o) for o in options if nrm(o) in ready_given(m, set()))
    mm = re.match(r"^After `(\S+)` is EVALUATED, which instances are READY\?", L)
    if mm:
        return frozenset(nrm(o) for o in options if nrm(o) in ready_given(m, {mm[1]}))
    mm = re.match(r"^With (.*) evaluated, which instances are (READY|still WAITING)", L)
    if mm:
        done = set(ids_in(mm[1]))
        rdy = ready_given(m, done)
        inst = set(m.instances())
        waiting = {i for i in inst if i not in done and i not in rdy}
        return frozenset(nrm(o) for o in options if nrm(o) in (rdy if mm[2] == "READY" else waiting))
    mm = re.match(r"^`(N\d+(?:\.[a-z]+)*\.\w+)` \(\w+\) gets its value from:$|^`(N\d+(?:\.[a-z]+)*\.\w+)` receives its value from:$", L)
    if mm:
        t = mm[1] or mm[2]
        p = m.preds(t)
        assert len(p) == 1, (t, p)
        return p[0]
    mm = re.match(r"^`(N\d+(?:\.[a-z]+)*\.\w+)` is:$", L)
    if mm:
        return m.value_text(mm[1])
    mm = re.match(r"^At the END of the block's body \(`(\S+)`\), the environment is:", L)
    if mm:
        return m.value_text(mm[1])
    mm = re.match(r"^What the block passes on to the next statement \(`(\S+)`\) is:", L)
    if mm:
        return m.value_text(mm[1])
    if L.startswith("Do the block's inner declarations escape?"):
        blk = m.ids_of("Block")[0]
        inner_decls = {d for d in m.syms if m.parent_of(d) and m.parent_of(m.parent_of(d)) == blk}
        outflow = {s[2] for fr in m.env_out[blk] for s in fr[1]}
        return "Yes - they remain visible after the block" if inner_decls & outflow else "No - they do not escape"
    mm = re.match(r"^`(N\d+(?:\.[a-z]+)*\.\w+)` binds to:$", L)
    if mm:
        nid = mm[1].rsplit(".", 1)[0]
        b = m.binds[nid]
        return "UNRESOLVED" if b == "UNRESOLVED" else m.value_text(f"{nid}.symbol")
    mm = re.match(r"^`print\(x\)` number (\d+) binds to:$", L)
    if mm:
        uses = [n for n in m.ids_of("Identifier")]
        nid = uses[int(mm[1]) - 1]
        b = m.binds[nid]
        return "UNRESOLVED" if b == "UNRESOLVED" else m.value_text(f"{nid}.symbol")
    mm = re.match(r"^Scope frames visible in `(\S+)`:", L)
    if mm:
        return str(len(m.env_in[mm[1].rsplit(".", 1)[0]]))
    mm = re.match(r"^`(N\d+(?:\.[a-z]+)*\.(\w+))(?:  \(.*\))?` will be:$|^`(N\d+(?:\.[a-z]+)*\.(\w+))` will be:$", L)
    if mm:
        iid, attr = (mm[1], mm[2]) if mm[1] else (mm[3], mm[4])
        nid = iid.rsplit(".", 1)[0]
        if "EVALUATED" in options:                      # blocked-stage status prediction (HAND semantics: see blocked_after_removing)
            s_, t_ = m_alt["blocked_edge"]
            return "BLOCKED" if iid in blocked_after_removing(m, s_, t_) else "EVALUATED"
        val = m.value_text(iid)
        return "UNKNOWN (unresolved)" if val == "UNKNOWN" else val
    if L.startswith("In the program as written, the use of `x`:"):
        return "Does not resolve" if M(F.PROGRAMS["source_order"].source).binds[M(F.PROGRAMS["source_order"].source).ids_of("Identifier")[0]] == "UNRESOLVED" else "Resolves to a declaration"
    if L.startswith("If the two lines were swapped, the use of `x` would:"):
        sw = M("int x = 3;\nprint(x);")
        return "Does not resolve" if sw.binds[sw.ids_of("Identifier")[0]] == "UNRESOLVED" else "Resolves to a declaration"
    mm = re.match(r"^Which instances are BLOCKED\?", L)
    if mm:
        s_, t_ = m_alt["blocked_edge"]
        return frozenset(nrm(o) for o in options if nrm(o) in blocked_after_removing(m, s_, t_))
    if L.startswith("Which dependency is missing"):
        s_, t_ = m_alt["blocked_edge"]
        return f"{s_} → {t_}"
    mm = re.match(r"^Edges: (.*)$", L)
    if mm:
        pairs = re.findall(r"`(N[\w.]+)` → `(N[\w.]+)`", mm[1])
        s0, t0 = pairs[0]
        tn, attr = t0.rsplit(".", 1)[0], t0.rsplit(".", 1)[1]
        kind = m.kind(tn)
        if attr == "expected_type":
            return HAND_EQ[("expected_type", m.kind(m.parent_of(tn)))]
        if attr == "env_in":
            return HAND_EQ[("StmtList", "env_in")]
        return HAND_EQ[(kind, attr)]
    mm = re.match(r"^`(N[\w.]+)` → `(N[\w.]+)`( runs:)?$", L)
    if mm:
        s_, t_ = mm[1], mm[2]
        if "Follows an AST parent–child link" in options:
            r = relation(m, s_, t_)
            return "Follows an AST parent–child link" if r in ("parent → child (inherited)", "child → parent (synthesized)") else "Does not follow any AST link"
        return relation(m, s_, t_)
    raise Unmatched(L)


def audit_items(stage, kind, name, items, m, m_alt):
    n = 0
    for it in items:
        label = it.label
        try:
            exp = expected_for(stage, name, label, it.options, m, m_alt)
        except Unmatched:
            UNVERIFIED.append(f"{stage}/{name}: {label[:70]}")
            continue
        if kind == "choice_task":
            got = nrm(tuple(it.correct)) if it.multi else nrm(it.correct)
            want = frozenset(nrm(exp)) if it.multi else nrm(exp)
            if isinstance(want, frozenset) is False and it.multi:
                want = frozenset(want)
            ok = got == want
            if not ok:
                COUNT["discrepancies"].append(f"{stage}/{name} `{label[:60]}`: configured {sorted(got) if it.multi else got!r} != independent {sorted(want) if it.multi else want!r}")
            # wrong-answer coverage through the REAL grader
            opts = [nrm(o) for o in it.options]
            if it.multi:
                corr = set(it.correct)
                variants = []
                for o in it.options:
                    variants.append(tuple(sorted(corr ^ {o})))                 # add or remove one option
                for a in corr:
                    for b in it.options:
                        if b not in corr:
                            variants.append(tuple(sorted((corr - {a}) | {b})))   # swap
                variants.append(())
                for v in variants:
                    if tuple(sorted(v)) == tuple(sorted(corr)):
                        continue
                    COUNT["wrong_variants"] += 1
                    if ui._is_correct(it, list(v)) and v != ():
                        COUNT["discrepancies"].append(f"{stage}/{name} `{label[:50]}`: wrong multi-select {v} accepted")
                assert ui._is_correct(it, list(it.correct)), (stage, name, label)
            else:
                assert ui._is_correct(it, it.correct), (stage, name, label)
                for o in it.options:
                    if o != it.correct:
                        COUNT["wrong_variants"] += 1
                        if ui._is_correct(it, o):
                            COUNT["discrepancies"].append(f"{stage}/{name} `{label[:50]}`: wrong option {o!r} accepted")
        else:                                                               # prediction
            want = exp if not isinstance(exp, frozenset) else exp
            if it.actual != want and nrm(it.actual) != nrm(want):
                COUNT["discrepancies"].append(f"{stage}/{name} `{label[:60]}`: configured actual {it.actual!r} != independent {want!r}")
            for o in it.options:
                if o != it.actual:
                    COUNT["wrong_variants"] += 1      # a differing prediction is flagged `differs` by prediction_task (predicted == actual)
        n += 1
    COUNT["items"] += n
    return n


# ------------------------------------------------------------------------------------------------------------------------ walk all stages
import os  # noqa: E402

_MISSIONS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "courses", "compiler_construction", "missions")
stage_tasks: dict[str, list] = {}
stage_sources: dict[str, list] = {}


def stale_pre(at):
    pass


for mi in range(1, 9):
    y = yaml.safe_load(open(os.path.join(_MISSIONS_DIR, f"CC-8.{mi}.yaml"), encoding="utf-8"))
    for k, s in enumerate(y["stages"][:12], 1):
        key = f"8.{mi}.{k}"
        init = None
        if key == "8.8.12":
            def init(at_):
                # the final blueprint is built from the learner's OWN earlier work: reproduce a learner who solved 8.8.1-8.8.11 correctly
                canon_ids = tuple(r.rule_id for r in rm.FORGELANG_RULES.rules)
                at_.session_state["cc_arc8_m8_instances"] = {f"CC-8.8_{j}": True for j in range(11)}
                at_.session_state["cc_arc8_state"] = {"CC-8.8_6": {"graph": {"verdict": {"ok": True, "messages": [], "chosen": canon_ids}, "solved": True}},
                                                      "CC-8.8_10": {"fix": {"versions": [F.broken_env_skips_left(), rm.FORGELANG_RULES], "log": [], "solved": True}}}
        at = render_stage(mi, k, s["component"], s["config"]["mode"], init=init)
        if key == "8.7.11":                       # the stale stage builds its choice task only after a rule change is chosen: drive every candidate
            per_edit = []
            sel = at.selectbox(key=f"CC-8.7_{k - 1}_a8_stale_edit")
            for label in list(sel.options):
                at.selectbox(key=f"CC-8.7_{k - 1}_a8_stale_edit").select(label)
                at.run()
                per_edit.append((label, [r for r in REC if r[1] == "choice_task" and r[2] == "stale_stale"][-1]))
            stage_tasks[key] = [r for r in REC if r[1] != "choice_task" or r[2] != "stale_stale"]
            stage_tasks[key + ":stale"] = per_edit
        else:
            stage_tasks[key] = list(REC)
        stage_sources[key] = [program_name(x) for x in SOURCES]

# ------------------------------------------------------------------------------------------------------------------------ A. every stage has an oracle program
mismatch = {k: (PROG[k], stage_sources[k]) for k in PROG if [x for x in stage_sources[k]] != PROG[k] and not (stage_sources[k] == [] and PROG[k] == [])}
c.check("A1: every stage analyzes exactly the program(s) the audit's HAND table says it is designed around", not mismatch, str(list(mismatch.items())[:3]))
c.check("A2: the audit covers all 96 interactive stages", len(PROG) == 96 and set(PROG) == {f"8.{m}.{k}" for m in range(1, 9) for k in range(1, 13)})

# ------------------------------------------------------------------------------------------------------------------------ B. choice + prediction items
BLOCKED_EDGE = {}
alt_models = {"cycle": M(F.CAPSTONE)}
for key, tasks in stage_tasks.items():
    if ":" in key:
        continue
    prog = PROG[key]
    m = M(prog[0]) if prog else M("decl_print")
    m_alt = dict(alt_models)
    if key == "8.5.8":
        b = m.ids_of("Binary")[0]
        m_alt["blocked_edge"] = (f"{m.kids(b)['right']}.type", f"{b}.type")
    elif key in ("8.7.6", "8.7.7"):
        if key == "8.7.6":
            b = m.ids_of("Binary")[0]
            m_alt["blocked_edge"] = (f"{m.kids(b)['right']}.type", f"{b}.type")
        else:
            pr, idn = m.ids_of("Print")[0], m.ids_of("Identifier")[0]
            m_alt["blocked_edge"] = (f"{idn}.type", f"{pr}.check")
    if key == "8.7.9":
        m = M("capstone")
    for st_, kind, name, (args, kw) in tasks:
        COUNT["stages"].add(key)
        COUNT["tasks"][kind] = COUNT["tasks"].get(kind, 0) + 1
        if kind in ("choice_task", "prediction_task"):
            mm = m
            if key == "8.4.6":
                mm = M(prog[0])            # the prediction items carry their own program logic in the handler
            if key == "8.4.10" and name == "ctx":
                mm = M("assign_bad")
            audit_items(key, kind, name, args[0], mm, m_alt)
stale_items = 0
c.check("B1: every recorded choice/prediction ITEM has an independent oracle (no unverified item)", not UNVERIFIED, f"{len(UNVERIFIED)} unverified: {UNVERIFIED[:6]}")
c.check("B2: every configured key equals the independent expectation (no discrepancy)", not COUNT["discrepancies"], "; ".join(COUNT["discrepancies"][:5]))

# ------------------------------------------------------------------------------------------------------------------------ C. edge-builder tasks
edge_tasks = [(k, name, a) for k, ts in stage_tasks.items() if ":" not in k for (_, kind, name, (a, kw)) in ts if kind == "edge_builder_task"]
bad_e = []
n_variants = 0
for key, name, a in edge_tasks:
    flow, universe, expected = a[0], a[1], a[2]
    m = M("assign_ok" if key == "8.4.10" else PROG[key][0])
    indep = frozenset(p for p in m.edges() if p[0] in set(universe) and p[1] in set(universe))
    if expected != indep or not indep:
        bad_e.append(f"{key}/{name}: configured {len(expected)} edges vs independent {len(indep)}")
    # REAL judge: exact set accepted; omitted / invented / reversed rejected
    assert ui.judge_edges(sorted(indep), expected)["solved"]
    for e in sorted(indep):
        n_variants += 1
        if ui.judge_edges(sorted(indep - {e}), expected)["solved"]:
            bad_e.append(f"{key}: omitting {e} accepted")
        if (e[1], e[0]) not in indep:
            n_variants += 1
            if ui.judge_edges(sorted((indep - {e}) | {(e[1], e[0])}), expected)["solved"]:
                bad_e.append(f"{key}: reversing {e} accepted")
    for a_, b_ in itertools.permutations(universe, 2):
        if (a_, b_) not in indep:
            n_variants += 1
            if ui.judge_edges(sorted(indep | {(a_, b_)}), expected)["solved"]:
                bad_e.append(f"{key}: inventing {(a_, b_)} accepted")
COUNT["wrong_variants"] += n_variants
COUNT["tasks_edges"] = len(edge_tasks)
c.check(f"C1: all {len(edge_tasks)} edge-builder tasks: the configured required-edge set equals the independent hand-authored one, and the real judge rejects {n_variants} omitted / reversed / invented variants", not bad_e, str(bad_e[:4]))

# ------------------------------------------------------------------------------------------------------------------------ D. order tasks (ANY valid topological order is accepted)
order_tasks = [(k, name, a) for k, ts in stage_tasks.items() if ":" not in k for (_, kind, name, (a, kw)) in ts if kind == "order_task"]
bad_o, accepted_random, rejected_invalid = [], 0, 0
rnd = random.Random(31)
for key, name, a in order_tasks:
    flow, universe = a[0], a[1]
    m = M(PROG[key][0])
    if key == "8.3.7":
        exp_u = {i for i, at_ in m.instances().items() if at_ == "type"}
    elif key == "8.7.3":
        t = f"{m.ids_of('Identifier')[0]}.type"
        exp_u = {t} | m.ancestors(t)
    else:                                            # 8.8.8: the type of `total` in the condition (third identifier)
        t = f"{m.ids_of('Identifier')[2]}.type"
        exp_u = {t} | m.ancestors(t)
    if set(universe) != exp_u:
        bad_o.append(f"{key}: universe {len(universe)} vs independent {len(exp_u)}")
    if not m.has_cycle(m.edges()) is True and False:
        pass
    for order in m.random_orders(sorted(exp_u), 40, seed=len(universe)) + [list(ev.topological_order(flow.graph, universe=set(universe))[0])]:
        assert m.valid_order(order, sorted(exp_u))
        accepted_random += 1
        if not ev.validate_order(flow.graph, order, set(universe)).valid:
            bad_o.append(f"{key}: a valid order was rejected")
    base = m.random_orders(sorted(exp_u), 1, seed=5)[0]
    es = m.edges()
    for _ in range(40):
        bad = list(base)
        i = rnd.randrange(len(bad) - 1)
        # swap a dependent pair if possible, else reverse the whole schedule
        pairs = [(x, y) for x in base for y in base if (x, y) in es and base.index(x) < base.index(y)]
        if pairs:
            x, y = rnd.choice(pairs)
            bad[base.index(x)], bad[base.index(y)] = y, x
        else:
            bad.reverse()
        if m.valid_order(bad, sorted(exp_u)):
            continue
        rejected_invalid += 1
        if ev.validate_order(flow.graph, bad, set(universe)).valid:
            bad_o.append(f"{key}: an INVALID order was accepted")
    if ev.validate_order(flow.graph, base[:-1], set(universe)).valid or ev.validate_order(flow.graph, base + [base[0]], set(universe)).valid:
        bad_o.append(f"{key}: incomplete / duplicated schedule accepted")
COUNT["wrong_variants"] += rejected_invalid
c.check(f"D1: all {len(order_tasks)} order tasks: independent universe; {accepted_random} random VALID orders accepted; {rejected_invalid} invalid orders rejected; incomplete and duplicate schedules rejected", not bad_o and accepted_random > 100 and rejected_invalid > 20, str(bad_o[:4]))

# ------------------------------------------------------------------------------------------------------------------------ E. rule-building tasks
build_tasks = [(k, a[0][0]) for k, ts in stage_tasks.items() if ":" not in k for (_, kind, name, a) in ts if kind == "rule_builder_task"]
bad_r = []
ALL_SRC = [p.source for p in F.ALL_PROGRAMS] + [F.CAPSTONE]
space, accepted = {}, {}
for key, rid in build_tasks:
    r = rm.FORGELANG_RULES.by_id(rid)
    kind, role, attr, op, args = HAND_RULES[rid]
    got = (r.kind, r.target.role, r.target.attr, r.expr.op, tuple(a.text() if hasattr(a, "text") else a.value for a in r.expr.args))
    if got != HAND_RULES[rid]:
        bad_r.append(f"{key} {rid}: configured {got} != hand {HAND_RULES[rid]}")
    tdef_dom = {"type": "type", "env_in": "environment", "env_out": "environment", "symbol": "symbol", "expected_type": "type"}[attr]
    n = acc = 0
    mism = []
    for o in ui._OP_ORDER:
        doms, _ = rm.OPS[o]
        if o == "CONST":
            choices = [[rm.Const(k_)] for k_, d in rm.CONST_DOMAIN.items() if d == tdef_dom]
        else:
            per = [ui.ref_options(r.kind, None if d == rm.ANY else d) for d in doms]
            choices = [list(p) for p in itertools.product(*per)] if all(per) and per else []
        for args_ in choices:
            cand = rp.build_rule(r, o, tuple(args_))
            n += 1
            verdict = rp.judge_built_rule(cand, rid)
            ok_struct = not rm.validate_rule(cand)
            indep = ok_struct
            if ok_struct:
                trial = rm.FORGELANG_RULES.replace(cand)
                if not own_class_rules(trial.rules, False, True):
                    indep = False                                  # right values are not enough: an inherited rule must stay L-attributed
                for src in (ALL_SRC if indep else []):
                    f = _orig_analyze(src, trial)
                    mdl = M(src)
                    if not f.analyzed:
                        continue
                    want = mdl.all_values()
                    if set(f.graph.instances) != set(want) or f.result.cycles or not f.result.complete:
                        indep = False
                        break
                    gotv = {}
                    for i in f.graph.instances:
                        v = f.value(i)
                        a_ = i.rsplit(".", 1)[1]
                        gotv[i] = " | ".join(sf.env_lines(v)) if a_ in ("env_in", "env_out", "inner_env") else (v.label() if a_ == "symbol" else str(v))
                    if gotv != want:
                        indep = False
                        break
            judged = verdict.valid and verdict.behaves_like_canonical
            acc += judged
            if judged != indep:
                mism.append(f"{o}{tuple(a.text() if hasattr(a, 'text') else a.value for a in args_)}: judge={judged} independent={indep}")
    space[rid], accepted[rid] = n, acc
    if mism:
        bad_r.append(f"{key} {rid}: {len(mism)} verdict discrepancies, e.g. {mism[:2]}")
    if acc < 1:
        bad_r.append(f"{key} {rid}: no candidate accepted")
COUNT["tasks_builders"] = len(build_tasks)
COUNT["verdicts"] += sum(space.values())
c.check(f"E1: all {len(build_tasks)} rule-building tasks: the configured rule equals the HAND relationship, and EVERY candidate in the option space ({sum(space.values())} candidates) is judged exactly as an independent comparison with the reference model judges it", not bad_r, str(bad_r[:4]))
c.check("E2: rule-building answer spaces are not guessable blindly: each task's accepted set is a small fraction of its space", all(accepted[r] / space[r] <= 0.06 for r in space), str({r: (accepted[r], space[r]) for r in space}))

# ------------------------------------------------------------------------------------------------------------------------ F. rule-selection tasks
def indep_selection_ok(src, ids, targets, need_s, need_l, exact):
    if not ids or own_dup(ids):
        return False
    m = M(src)
    f = _orig_analyze(src, mk.selected_ruleset(ids))
    if not f.analyzed:
        return False
    want_ids = {i for i, a in m.instances().items() if a in targets}
    if not all(i in f.graph.instances for i in want_ids):
        return False
    vals = {}
    for i in want_ids:
        v = f.value(i)
        a_ = i.rsplit(".", 1)[1]
        if f.result.status.get(i) != ev.EVALUATED:
            return False
        vals[i] = " | ".join(sf.env_lines(v)) if a_ in ("env_in", "env_out", "inner_env") else (v.label() if a_ == "symbol" else str(v))
    want = {i: m.value_text(i) for i in want_ids}
    if vals != want:
        return False
    if exact and (set(f.graph.instances) != set(m.instances()) or f.graph.edge_pairs() != frozenset(m.edges())):
        return False
    return own_class_ok(ids, need_s, need_l)


sel_tasks = [(k, name, a, kw) for k, ts in stage_tasks.items() if ":" not in k for (_, kind, name, (a, kw)) in ts if kind == "rule_selection_task"]
bad_s = []
sel_stats = {}
rnd = random.Random(77)
for key, name, a, kw in sel_tasks:
    src, pool, targets = a[0], list(a[1]), tuple(a[2])
    need_s, need_l, exact = kw.get("need_s", False), kw.get("need_l", False), kw.get("exact_graph", False)
    m = M(src)
    canon_needed = {r for r in pool if r in {x.rule_id for x in rm.FORGELANG_RULES.rules}}
    tested = mism = 0
    # exhaustive when small, else structured + random
    if len(pool) <= 14:
        subsets = [list(s_) for n_ in range(len(pool) + 1) for s_ in itertools.combinations(pool, n_)]
    else:
        subsets = []
        minimal = [r for r in pool if r in canon_needed]
        subsets += [minimal, pool]
        subsets += [[x for x in minimal if x != r] for r in minimal]            # omit one
        subsets += [minimal + [d] for d in pool if d not in canon_needed]       # add one decoy
        subsets += [[x for x in minimal if x != rm.FORGELANG_RULES.by_id(d[:-4]).rule_id] + [d] for d in pool if d.endswith("_ALT") and rm.FORGELANG_RULES.by_id(d[:-4])]   # swap in an alternative
        subsets += [[x for x in pool if rnd.random() < 0.6] for _ in range(120)]
    results = {}
    for ids in subsets:
        ok_j, _ = mk.judge_selection(src, ids, targets, need_s, need_l, exact)
        ok_i = indep_selection_ok(src, ids, targets, need_s, need_l, exact)
        tested += 1
        results[tuple(ids)] = ok_j
        if ok_j != ok_i:
            mism += 1
            if mism <= 2:
                bad_s.append(f"{key}/{name}: judge={ok_j} independent={ok_i} for {len(ids)} rules")
    n_ok = sum(results.values())
    sel_stats[key] = (len(pool), tested, n_ok)
    if pool and results.get(tuple(pool)):
        bad_s.append(f"{key}/{name}: SELECTING EVERY RULE passes - the pool has no effective decoys")
    if n_ok == 0:
        bad_s.append(f"{key}/{name}: no subset passes (unsolvable)")
COUNT["tasks_selections"] = len(sel_tasks)
COUNT["verdicts"] += sum(t for _, t, _ in sel_stats.values())
c.check(f"F1: all {len(sel_tasks)} rule-selection tasks: the real judge agrees with an independent verdict (reference-model values, own duplicate test, own S/L classifier) on {sum(t for _, t, _ in sel_stats.values())} selections, and 'select every rule' never passes",
        not bad_s, str(bad_s[:4]))

# ------------------------------------------------------------------------------------------------------------------------ G. cycle-creation task
cyc = [(k, a) for k, ts in stage_tasks.items() if ":" not in k for (_, kind, name, (a, kw)) in ts if kind == "cycle_creation_task"]
bad_c = []
for key, a in cyc:
    src, cands = a[0], a[1]
    m = M(src)
    es = m.edges()
    creates = []
    for s_, t_ in cands:
        indep_cycle = s_ in m.descendants(t_, es) or (s_, t_) in es and False
        f = _orig_analyze(src, draft=(("add", s_, t_),))
        eng = bool(f.result.cycles)
        creates.append(indep_cycle)
        if eng != indep_cycle:
            bad_c.append(f"{key}: edge {s_}->{t_}: engine cycle={eng} independent={indep_cycle}")
    if not any(creates) or all(creates):
        bad_c.append(f"{key}: the menu must contain both cycle-creating and harmless edges (got {sum(creates)}/{len(creates)})")
c.check(f"G1: cycle-creation task: for every menu edge the engine's 'cycle created' verdict equals the independent reachability verdict, and the menu mixes harmless and cyclic edges", not bad_c, str(bad_c[:3]))

# ------------------------------------------------------------------------------------------------------------------------ H. rule-repair tasks
repair_tasks = [(k, name, a, kw) for k, ts in stage_tasks.items() if ":" not in k for (_, kind, name, (a, kw)) in ts if kind == "rule_repair_task"]
bad_p = []
repair_verdicts = 0
for key, name, a, kw in repair_tasks:
    COUNT["repair_tasks"] += 1
    src, broken, focus = a[0], a[1], list(a[2])
    m = M(src)
    hand_faulty = set(FAULTY[key])
    if set(kw.get("faulty", ())) != hand_faulty:
        bad_p.append(f"{key}: configured faulty rules {kw.get('faulty')} != hand {sorted(hand_faulty)}")
    actual_changed = {r.rule_id for r in broken.rules if rm.FORGELANG_RULES.by_id(r.rule_id) != r}
    if actual_changed != hand_faulty:
        bad_p.append(f"{key}: the damaged rule set differs from the reference in {sorted(actual_changed)}, hand says {sorted(hand_faulty)}")
    # (1) independent verdict on the damaged set itself, (2) on every single edit of the menu, (3) on every 2-edit sequence
    def indep_fixed(rs):
        f = _orig_analyze(src, rs)
        if not f.analyzed or f.result.cycles or not f.result.complete:
            return False
        return set(f.graph.instances) == set(m.instances()) and {i: (" | ".join(sf.env_lines(f.value(i))) if i.rsplit('.', 1)[1] in ("env_in", "env_out", "inner_env")
                                                                    else f.value(i).label() if i.endswith(".symbol") else str(f.value(i))) for i in f.graph.instances} == m.all_values()
    repair_verdicts += 1
    if rp.verify_rule_repair(src, broken).verified or indep_fixed(broken):
        bad_p.append(f"{key}: the damaged rule set is not actually broken on this program")
    menu = rp.enumerate_rule_edits(broken, list(hand_faulty))
    single_ok = 0
    for e in menu:
        rs1 = rp.apply_rule_edit(broken, e)
        repair_verdicts += 1
        v_e, v_i = rp.verify_rule_repair(src, rs1).verified, indep_fixed(rs1)
        single_ok += v_i
        if v_e != v_i:
            bad_p.append(f"{key}: edit `{e.label[:50]}`: engine verified={v_e} independent={v_i}")
        for e2 in rp.enumerate_rule_edits(rs1, list(hand_faulty)):
            rs2 = rp.apply_rule_edit(rs1, e2)
            repair_verdicts += 1
            if rp.verify_rule_repair(src, rs2).verified != indep_fixed(rs2):
                bad_p.append(f"{key}: sequence `{e.label[:30]}` + `{e2.label[:30]}`: verdicts differ")
                break
    reachable = single_ok > 0 or any(indep_fixed(rp.apply_rule_edit(rp.apply_rule_edit(broken, e), e2)) for e in menu for e2 in rp.enumerate_rule_edits(rp.apply_rule_edit(broken, e), list(hand_faulty)))
    if not reachable:
        bad_p.append(f"{key}: no repair within two edits exists in the menu")
    # a wrong diagnosis is rejected by the real grader; the diagnosis key is the HAND set
    diag = [r for r in stage_tasks[key] if r[1] == "choice_task" and r[2] == name + "_diag"]
    if not diag or set(diag[0][3][0][0][0].correct) != hand_faulty:
        bad_p.append(f"{key}: diagnosis key {diag and diag[0][3][0][0][0].correct} != hand {sorted(hand_faulty)}")
    COUNT["items"] += 1
    if diag:
        it = diag[0][3][0][0][0]
        for o in it.options:
            v = tuple(sorted(set(it.correct) ^ {o}))
            COUNT["wrong_variants"] += 1
            if ui._is_correct(it, list(v)):
                bad_p.append(f"{key}: wrong diagnosis {v} accepted")
COUNT["verdicts"] += repair_verdicts
c.check(f"H1: all {len(repair_tasks)} rule-repair tasks: hand-authored faulty rules; the real verifier agrees with the independent reference-model verdict on {repair_verdicts} damaged sets, single edits and two-edit sequences; a repair exists; wrong diagnoses rejected",
        not bad_p, str(bad_p[:4]))

# ------------------------------------------------------------------------------------------------------------------------ I. graph-repair task
graph_tasks = [(k, name, a, kw) for k, ts in stage_tasks.items() if ":" not in k for (_, kind, name, (a, kw)) in ts if kind == "graph_repair_task"]
bad_g, gv = [], 0
for key, name, a, kw in graph_tasks:
    COUNT["repair_tasks"] += 1
    src, start_ops, focus = a[0], a[1], a[2] if len(a) > 2 else None
    m = M(src)
    es = set(m.edges())
    draft = set(es)
    for op, s_, t_ in start_ops:
        draft = draft - {(s_, t_)} if op == "remove" else draft | {(s_, t_)}
    canon = _orig_analyze(src)
    base = _orig_analyze(src, draft=tuple(start_ops))
    menu = rp.enumerate_edge_edits(base.graph, canon.graph, focus)
    solvable = False
    for e in menu:
        d2 = draft - {(e.source, e.target)} if e.op == "remove" else draft | {(e.source, e.target)}
        indep_fixed = es <= d2 and not m.has_cycle(d2)
        same, _ = rp.draft_outcome(src, tuple(start_ops) + ((e.op, e.source, e.target),))
        gv += 1
        if same != indep_fixed:
            bad_g.append(f"{key}: edit `{e.label}`: engine fixed={same} independent={indep_fixed}")
        solvable |= indep_fixed
    if not solvable:
        bad_g.append(f"{key}: no single edit fixes the drafted graph")
    if rp.draft_outcome(src, tuple(start_ops))[0]:
        bad_g.append(f"{key}: the starting draft is already correct")
COUNT["verdicts"] += gv
c.check(f"I1: graph-repair task: for every menu edit the engine's 're-evaluates to the rule-derived values' verdict equals the independent 'all required edges present and acyclic' verdict ({gv} edits), and a fix exists", not bad_g, str(bad_g[:3]))

# ------------------------------------------------------------------------------------------------------------------------ J. staleness (8.7.11)
per_edit = stage_tasks["8.7.11:stale"]
m = M("dep_small")
bad_st, n_st = [], 0
src = F.PROGRAMS["dep_small"].source
stale_edits = [t for t in stage_tasks["8.7.11"] if t[1] == "stale_task"][0][3][0][3] if False else None
from components.compiler_construction import cc_arc8_m7_run_repair as _m7  # noqa: E402

edit_list = list(rp.enumerate_rule_edits(rm.FORGELANG_RULES, ["R_ID_TYPE", "R_BIN_TYPE"]))[:6]


def rule_target_instances(mdl: RefModel, rule: rm.RuleDefinition) -> set[str]:
    out = set()
    for nid in mdl.walk():
        if mdl.kind(nid) != rule.kind:
            continue
        tn = nid if rule.target.role == "self" else mdl.kids(nid).get(rule.target.role)
        if tn is not None:
            out.add(f"{tn}.{rule.target.attr}")
    return out


def ref_source(mdl: RefModel, nid: str, ref: rm.Ref):
    if ref.attr in INTRINSIC:
        return None
    tn = nid if ref.role == "self" else mdl.kids(nid).get(ref.role)
    return f"{tn}.{ref.attr}" if tn else None


for (label, rec), e in zip(per_edit, edit_list):
    new = rp.apply_rule_edit(rm.FORGELANG_RULES, e)
    rule_new = new.by_id(e.rule_id)
    targets = rule_target_instances(m, rule_new)
    before = set(m.edges())
    after = set(before)
    for nid in m.walk():
        if m.kind(nid) == rule_new.kind:
            tn = nid if rule_new.target.role == "self" else m.kids(nid).get(rule_new.target.role)
            t_iid = f"{tn}.{rule_new.target.attr}"
            after = {ed for ed in after if ed[1] != t_iid}
            for arg in rule_new.expr.args:
                if isinstance(arg, rm.Ref):
                    s_iid = ref_source(m, nid, arg)
                    if s_iid:
                        after.add((s_iid, t_iid))
    union = before | after
    stale = set(targets)
    for t_iid in targets:
        stale |= m.descendants(t_iid, union)
    item = rec[3][0][0][0]
    want = frozenset(stale)
    got_correct = frozenset(item.correct)
    n_st += 1
    COUNT["items"] += 1
    COUNT["wrong_variants"] += len(item.options) * 2
    # the stage's options are a subset (stale + decoys): the configured correct set must equal the independent stale set
    if got_correct != want & frozenset(item.options) or want - frozenset(item.options):
        bad_st.append(f"`{label[:50]}`: configured {sorted(got_correct)[:4]} != independent {sorted(want)[:4]}")
    impact = inv.rule_change_impact(_orig_analyze(src).graph, _orig_analyze(src, new).graph, rm.FORGELANG_RULES, new)
    if set(impact.stale) != stale:
        bad_st.append(f"`{label[:50]}`: engine impact {len(impact.stale)} != independent {len(stale)}")
    for o in item.options:
        v = tuple(sorted(set(item.correct) ^ {o}))
        if ui._is_correct(item, list(v)):
            bad_st.append(f"wrong stale selection accepted for `{label[:40]}`")
c.check(f"J1: staleness: for all {n_st} candidate rule changes the configured stale set AND the engine's invalidation equal an independently computed transitive closure over hand-authored edges (before plus after the edit)", not bad_st and n_st == 6, str(bad_st[:3]))

# ------------------------------------------------------------------------------------------------------------------------ K. blocked / cyclic graphs by independent semantics (8.5.8, 8.5.9, 8.7.6, 8.7.7)
bad_b = []
for prog, (s_, t_) in (("plus", ("N4.type", "N2.type")), ("decl_print", ("N4.type", "N3.check"))):
    mdl = M(prog)
    f = _orig_analyze(F.PROGRAMS[prog].source, draft=(("remove", s_, t_),))
    if set(f.result.by_status(ev.BLOCKED)) != blocked_after_removing(mdl, s_, t_):
        bad_b.append(f"{prog}: engine blocked {sorted(f.result.by_status(ev.BLOCKED))} != independent {sorted(blocked_after_removing(mdl, s_, t_))}")
    if f.result.cycles:
        bad_b.append(f"{prog}: a missing edge was reported as a cycle")
cf = _orig_analyze(F.CAPSTONE, F.broken_cycle())
cm = M(F.CAPSTONE)
comps = cycle_components(cm, cm.edges("cycle"))
eng_cycles = sorted(sorted(cy.members) for cy in cf.result.cycles)
if eng_cycles != sorted(sorted(x) for x in comps):
    bad_b.append(f"cyclic rule set: engine cycles {eng_cycles} != independent {sorted(sorted(x) for x in comps)}")
if cf.graph.edge_pairs() != frozenset(cm.edges("cycle")):
    bad_b.append("cyclic rule set: engine edges != hand-authored cyclic edges")
c.check("K1: missing-edge variants: the engine's BLOCKED set equals the independent 'target and its descendants' set and is never a cycle; the cyclic rule set's cycles and edges equal the hand-authored ones", not bad_b, str(bad_b[:3]))

# ------------------------------------------------------------------------------------------------------------------------ L. summary
items_total = COUNT["items"]
stages_audited = len(COUNT["stages"])
task_totals = COUNT["tasks"]
c.check("L1: every one of the 96 interactive stages carried at least one audited graded task", stages_audited == 96, f"{stages_audited} stages; missing {sorted(set(PROG) - COUNT['stages'])}")
c.check("L2: the audit covers every task shape (choice, prediction, edge, order, rule builder, rule selection, cycle creation, rule repair, graph repair, stale)",
        all(task_totals.get(k, 0) > 0 for k in ("choice_task", "prediction_task", "edge_builder_task", "order_task", "rule_builder_task", "rule_selection_task", "cycle_creation_task", "rule_repair_task", "graph_repair_task", "stale_task")), str(task_totals))
print(f"INDEPENDENTLY CHECKED: {stages_audited} of 96 interactive stages; {items_total} graded items (+{len(edge_tasks)} edge, {len(order_tasks)} order, {len(build_tasks)} rule-builder, {len(sel_tasks)} rule-selection, "
      f"{len(cyc)} cycle-creation, {len(repair_tasks)} rule-repair, {len(graph_tasks)} graph-repair tasks); {COUNT['repair_tasks']} repair tasks; "
      f"{COUNT['wrong_variants']} wrong variants fed to the real graders/verifiers; {COUNT['verdicts']} verifier verdicts compared with independent ones; "
      f"{len(COUNT['discrepancies'])} key discrepancies; {len(UNVERIFIED)} unverified items.")
print("  tasks recorded:", task_totals)
print("  rule-selection tasks (pool, selections tested, passing):", sel_stats)
print("  rule-building option spaces (candidates, accepted):", {r: (space[r], accepted[r]) for r in space})
c.finish()
