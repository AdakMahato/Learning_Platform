"""Arc 8 S-attributed / L-attributed classification (Parts 20/21/36-38, 153).

The classification is COMPUTED from a rule set's DEFINITION (which attributes
it defines and what each inherited rule depends on) - never from the shape of
one instantiated graph, and never from an example id.

  S-attributed : no attribute defined by the rule set is INHERITED. Every rule
                 computes a synthesized attribute of a node from its own
                 children / intrinsic information.

  L-attributed : for each production  A -> X1 X2 ... Xn , a rule that defines an
                 INHERITED attribute of Xi may depend only on
                   * inherited attributes of A (the parent),
                   * any attributes of X1 ... X(i-1)  (symbols to the LEFT), and
                   * inherited attributes of Xi itself,
                 and on intrinsic information. It must NOT depend on attributes of
                 a symbol to the right of Xi, on a synthesized attribute of A,
                 or on a synthesized attribute of Xi.

Facts the validator keeps separate (and the tests check):
  * every S-attributed definition is also L-attributed (S subset of L);
  * ATTRIBUTION CLASS is a property of the RULE SET; ACYCLICITY is a property
    of an INSTANTIATED GRAPH. An acyclic graph is not automatically L-attributed,
    and a legal L-attributed definition can still be instantiated into a cycle
    if another rule breaks the discipline.
"""

from __future__ import annotations

from dataclasses import dataclass

from components.compiler_construction import cc_arc8_rule_model as rm
from components.compiler_construction.cc_arc8_attribute_model import (
    CATALOG, SCHEMA, Catalog, Schema, INHERITED, SYNTHESIZED, INTRINSIC, LIST_ROLES,
)

# relative left-to-right positions of the StmtList roles within one instantiation
_LIST_POS = {"first": 0, "prev": 0, "cur": 1, "last": 9}


@dataclass(frozen=True)
class Violation:
    rule_id: str
    target: str
    source: str
    code: str            # FUTURE_SIBLING | PARENT_SYNTHESIZED | OWN_SYNTHESIZED
    message: str


@dataclass(frozen=True)
class Evidence:
    rule_id: str
    target: str
    source: str
    verdict: str          # OK | VIOLATION
    origin: str           # "parent inherited" | "left sibling" | "own inherited" | "intrinsic" | "future sibling" ...


@dataclass(frozen=True)
class Classification:
    s_attributed: bool
    l_attributed: bool
    inherited_defined: tuple[str, ...]          # inherited attributes some rule defines
    synthesized_defined: tuple[str, ...]
    evidence: tuple[Evidence, ...]              # every inherited-rule dependency judged
    violations: tuple[Violation, ...]

    @property
    def label(self) -> str:
        if self.s_attributed:
            return "S-attributed (therefore also L-attributed)"
        if self.l_attributed:
            return "L-attributed, not S-attributed"
        return "not L-attributed"


def _position(kind: str, role: str, schema: Schema) -> int | None:
    if role == "self":
        return -1
    if kind in schema.list_kinds and role in LIST_ROLES:
        return _LIST_POS[role]
    return schema.position(kind, role)


def classify(ruleset: rm.RuleSet, catalog: Catalog = CATALOG, schema: Schema = SCHEMA) -> Classification:
    inherited: set[str] = set()
    synthesized: set[str] = set()
    evidence: list[Evidence] = []
    violations: list[Violation] = []
    for r in ruleset.rules:
        tdef = catalog.get(r.target.attr)
        if tdef is None:
            continue
        if tdef.direction == SYNTHESIZED:
            synthesized.add(r.target.attr)
            continue
        if tdef.direction != INHERITED:
            continue
        inherited.add(r.target.attr)
        if r.root_only:
            # the START symbol's inherited attributes are not defined inside any production, so the
            # left-to-right restriction does not apply to them
            evidence.append(Evidence(r.rule_id, f"{r.kind}.{r.target.attr}", "(root definition)", "OK", "root (exempt)"))
            continue
        tpos = _position(r.kind, r.target.role, schema)
        ttext = f"{r.kind}.{r.target.role}.{r.target.attr}" if r.target.role != "self" else f"{r.kind}.{r.target.attr}"
        for ref in r.expr.refs():
            sdef = catalog.get(ref.attr)
            stext = f"{r.kind}.{ref.role}.{ref.attr}" if ref.role != "self" else f"{r.kind}.{ref.attr}"
            if sdef is None:
                continue
            if sdef.direction == INTRINSIC:
                evidence.append(Evidence(r.rule_id, ttext, stext, "OK", "intrinsic"))
                continue
            spos = _position(r.kind, ref.role, schema)
            if ref.role == "self":
                if sdef.direction == INHERITED:
                    evidence.append(Evidence(r.rule_id, ttext, stext, "OK", "parent inherited"))
                else:
                    v = Violation(r.rule_id, ttext, stext, "PARENT_SYNTHESIZED",
                                  f"{ttext} depends on the parent's SYNTHESIZED attribute {stext}; an inherited attribute may use only the parent's inherited attributes.")
                    violations.append(v)
                    evidence.append(Evidence(r.rule_id, ttext, stext, "VIOLATION", "parent synthesized"))
            elif spos is not None and tpos is not None and ref.role == r.target.role:
                if sdef.direction == INHERITED:
                    evidence.append(Evidence(r.rule_id, ttext, stext, "OK", "own inherited"))
                else:
                    violations.append(Violation(r.rule_id, ttext, stext, "OWN_SYNTHESIZED",
                                                f"{ttext} depends on {stext}, a SYNTHESIZED attribute of the very symbol it is being defined for."))
                    evidence.append(Evidence(r.rule_id, ttext, stext, "VIOLATION", "own synthesized"))
            elif spos is not None and tpos is not None and spos < tpos:
                evidence.append(Evidence(r.rule_id, ttext, stext, "OK", "left sibling"))
            else:
                violations.append(Violation(r.rule_id, ttext, stext, "FUTURE_SIBLING",
                                            f"{ttext} depends on {stext}, but `{ref.role}` occurs to the RIGHT of `{r.target.role}` in the production of {r.kind}; inherited attributes may not look right."))
                evidence.append(Evidence(r.rule_id, ttext, stext, "VIOLATION", "future sibling"))
    s_ok = not inherited
    l_ok = not violations
    return Classification(s_ok, l_ok, tuple(sorted(inherited)), tuple(sorted(synthesized)), tuple(evidence), tuple(violations))
