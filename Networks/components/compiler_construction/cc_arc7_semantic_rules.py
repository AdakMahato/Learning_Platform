"""Compiler Construction Arc 7's ONE authoritative ForgeLang V1 type-rule
table (Part 69/70): every operator signature, every contextual constraint
and every literal rule lives here and nowhere else. The semantic analyzer,
the Type Rule Matrix, the Type Rule Laboratory and every mission that shows
a rule all READ this table - none re-implements `if op == "+"` logic.

`UNKNOWN` is an INTERNAL analysis value used for uncertainty/error
propagation (Part 11). It is deliberately not a ForgeLang type: it can
never be declared, never appears in `SURFACE_TYPES`, and learner-facing
text renders it as "unresolved", never as a type name.
"""

from __future__ import annotations

from dataclasses import dataclass

INT = "int"
BOOL = "bool"
UNKNOWN = "UNKNOWN"

SURFACE_TYPES: tuple[str, ...] = (INT, BOOL)   # the only types a program can declare

CONTEXT_OPERATOR = "operator"
CONTEXT_ASSIGNMENT = "assignment"
CONTEXT_CONDITION = "condition"
CONTEXT_PRINT = "print"
CONTEXT_LITERAL = "literal"

RULES_VERSION = "1.0"


@dataclass(frozen=True)
class TypeRule:
    rule_id: str
    operator: str            # operator lexeme, or a context label for non-operator rules
    arity: int
    operand_types: tuple[str, ...]
    result_type: str
    context: str
    family: str              # arithmetic | relational | equality | boolean | literal | context

    @property
    def signature(self) -> str:
        if self.arity == 0:
            return f"{self.operator} : {self.result_type}"
        if self.arity == 1:
            return f"{self.operator} {self.operand_types[0]} -> {self.result_type}"
        return f"{self.operand_types[0]} {self.operator} {self.operand_types[1]} -> {self.result_type}"


def _bin(rule_id: str, op: str, a: str, b: str, result: str, family: str) -> TypeRule:
    return TypeRule(rule_id, op, 2, (a, b), result, CONTEXT_OPERATOR, family)


BINARY_RULES: tuple[TypeRule, ...] = (
    _bin("ADD_INT_INT", "+", INT, INT, INT, "arithmetic"),
    _bin("SUB_INT_INT", "-", INT, INT, INT, "arithmetic"),
    _bin("MUL_INT_INT", "*", INT, INT, INT, "arithmetic"),
    _bin("DIV_INT_INT", "/", INT, INT, INT, "arithmetic"),
    _bin("LT_INT_INT", "<", INT, INT, BOOL, "relational"),
    _bin("LE_INT_INT", "<=", INT, INT, BOOL, "relational"),
    _bin("GT_INT_INT", ">", INT, INT, BOOL, "relational"),
    _bin("GE_INT_INT", ">=", INT, INT, BOOL, "relational"),
    _bin("EQ_INT_INT", "==", INT, INT, BOOL, "equality"),
    _bin("EQ_BOOL_BOOL", "==", BOOL, BOOL, BOOL, "equality"),
    _bin("NE_INT_INT", "!=", INT, INT, BOOL, "equality"),
    _bin("NE_BOOL_BOOL", "!=", BOOL, BOOL, BOOL, "equality"),
    _bin("AND_BOOL_BOOL", "&&", BOOL, BOOL, BOOL, "boolean"),
    _bin("OR_BOOL_BOOL", "||", BOOL, BOOL, BOOL, "boolean"),
)

UNARY_RULES: tuple[TypeRule, ...] = (
    TypeRule("NOT_BOOL", "!", 1, (BOOL,), BOOL, CONTEXT_OPERATOR, "boolean"),
)

LITERAL_RULES: tuple[TypeRule, ...] = (
    TypeRule("LIT_INT", "integer literal", 0, (), INT, CONTEXT_LITERAL, "literal"),
    TypeRule("LIT_BOOL", "true / false", 0, (), BOOL, CONTEXT_LITERAL, "literal"),
)

CONTEXT_RULES: tuple[TypeRule, ...] = (
    TypeRule("ASSIGN_EXACT", "= (declaration / assignment)", 1, ("same as target",), "-", CONTEXT_ASSIGNMENT, "context"),
    TypeRule("COND_BOOL", "if ( ... )", 1, (BOOL,), "-", CONTEXT_CONDITION, "context"),
    TypeRule("PRINT_ANY", "print( ... )", 1, ("int or bool",), "-", CONTEXT_PRINT, "context"),
)

ALL_RULES: tuple[TypeRule, ...] = (*LITERAL_RULES, *BINARY_RULES, *UNARY_RULES, *CONTEXT_RULES)

BINARY_OPERATORS: tuple[str, ...] = tuple(dict.fromkeys(r.operator for r in BINARY_RULES))
UNARY_OPERATORS: tuple[str, ...] = tuple(dict.fromkeys(r.operator for r in UNARY_RULES))

STATUS_VALID = "VALID"
STATUS_INVALID = "INVALID"
STATUS_INDETERMINATE = "INDETERMINATE"   # an operand type is unresolved: validity cannot be decided yet


def rule_by_id(rule_id: str) -> TypeRule | None:
    return next((r for r in ALL_RULES if r.rule_id == rule_id), None)


def rules_for_operator(operator: str, arity: int) -> tuple[TypeRule, ...]:
    pool = BINARY_RULES if arity == 2 else UNARY_RULES
    return tuple(r for r in pool if r.operator == operator)


@dataclass(frozen=True)
class RuleApplication:
    operator: str
    operand_types: tuple[str, ...]
    status: str                        # VALID | INVALID | INDETERMINATE
    rule_id: str | None                # the rule selected (VALID only)
    result_type: str                   # INT/BOOL when VALID, UNKNOWN otherwise (never fabricated)
    expected_signatures: tuple[str, ...]
    bad_operand_indices: tuple[int, ...]   # operands whose (known) type NO rule accepts in that slot


def apply_operator(operator: str, operand_types: tuple[str, ...]) -> RuleApplication:
    """Select and apply the rule for `operator` over `operand_types`.

    A known operand type is judged independently of unknown ones: `!3` and
    `missing && 3` are invalid regardless of what `missing` turns out to be
    (the `3` can never be a Boolean operand), while `missing == 3` is merely
    INDETERMINATE - some resolution of `missing` would make it valid."""
    arity = len(operand_types)
    rules = rules_for_operator(operator, arity)
    expected = tuple(r.signature for r in rules)
    if not rules:
        return RuleApplication(operator, operand_types, STATUS_INVALID, None, UNKNOWN, expected, tuple(range(arity)))

    def accepts(rule: TypeRule, i: int) -> bool:
        return operand_types[i] == UNKNOWN or operand_types[i] == rule.operand_types[i]

    exact = [r for r in rules if all(operand_types[i] == r.operand_types[i] for i in range(arity))]
    if exact:
        return RuleApplication(operator, operand_types, STATUS_VALID, exact[0].rule_id, exact[0].result_type, expected, ())

    compatible = [r for r in rules if all(accepts(r, i) for i in range(arity))]
    if compatible:
        return RuleApplication(operator, operand_types, STATUS_INDETERMINATE, None, UNKNOWN, expected, ())

    bad = tuple(i for i in range(arity)
                if operand_types[i] != UNKNOWN and not any(r.operand_types[i] == operand_types[i] for r in rules))
    if not bad:
        # Each operand is individually acceptable somewhere, but no single rule accepts the COMBINATION
        # (e.g. int == bool): report every known operand as part of the mismatch.
        bad = tuple(i for i in range(arity) if operand_types[i] != UNKNOWN)
    return RuleApplication(operator, operand_types, STATUS_INVALID, None, UNKNOWN, expected, bad)


def assignment_compatible(declared: str, value_type: str) -> str:
    """VALID | INVALID | INDETERMINATE for `declared = value` (exact match only)."""
    if value_type == UNKNOWN:
        return STATUS_INDETERMINATE
    return STATUS_VALID if declared == value_type else STATUS_INVALID


def condition_status(cond_type: str) -> str:
    if cond_type == UNKNOWN:
        return STATUS_INDETERMINATE
    return STATUS_VALID if cond_type == BOOL else STATUS_INVALID


def display_type(t: str) -> str:
    """Learner-facing text: UNKNOWN is never shown as a ForgeLang type."""
    return "unresolved" if t == UNKNOWN else t
