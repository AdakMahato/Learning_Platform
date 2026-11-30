"""Arc 8 type functions used by the semantic-rule vocabulary (Part 15).

There is NO second operator table here: every operator judgment is delegated
to Arc 7's single frozen rule table (`cc_arc7_semantic_rules.apply_operator`),
adapted to Arc 8's attribute values:

    a type value  ->  "int" | "bool" | UNKNOWN            (UNKNOWN is internal)
    a check value ->  VALID | INVALID | UNKNOWN

INVALID and INDETERMINATE operator applications both yield the UNKNOWN TYPE
(never a fabricated one); the distinction survives in the operator's `check`.
"""

from __future__ import annotations

from components.compiler_construction import cc_arc7_semantic_rules as rules
from components.compiler_construction.cc_arc8_attribute_model import UNKNOWN, VALID, INVALID
from components.compiler_construction.cc_arc8_scope_flow_model import FlowSymbol

_KNOWN = (rules.INT, rules.BOOL)


def _norm(t) -> str:
    return t if t in _KNOWN else UNKNOWN


def type_of_symbol(symbol) -> str:
    return symbol.type if isinstance(symbol, FlowSymbol) else UNKNOWN


def type_rule(operator: str, left, right) -> str:
    app = rules.apply_operator(operator, (_norm(left), _norm(right)))
    return app.result_type if app.status == rules.STATUS_VALID else UNKNOWN


def unary_type_rule(operator: str, operand) -> str:
    app = rules.apply_operator(operator, (_norm(operand),))
    return app.result_type if app.status == rules.STATUS_VALID else UNKNOWN


def _status_to_check(status: str) -> str:
    return VALID if status == rules.STATUS_VALID else INVALID if status == rules.STATUS_INVALID else UNKNOWN


def operator_check(operator: str, left, right) -> str:
    return _status_to_check(rules.apply_operator(operator, (_norm(left), _norm(right))).status)


def unary_operator_check(operator: str, operand) -> str:
    return _status_to_check(rules.apply_operator(operator, (_norm(operand),)).status)


def compatible(expected, actual) -> str:
    """Exact-match compatibility (no implicit conversions)."""
    return _status_to_check(rules.assignment_compatible(_norm(expected), _norm(actual))) if _norm(expected) != UNKNOWN else UNKNOWN


def print_check(t) -> str:
    return VALID if _norm(t) != UNKNOWN else UNKNOWN
