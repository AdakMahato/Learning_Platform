"""Abstract execution semantics used by Arc 9's two execution models (the ForgeIR interpreter and the source-level
evaluator). The frozen ForgeLang V1 defines STATIC semantics (scopes, types); it says nothing about run time. Arc 9 therefore
fixes the small abstract run-time contract it needs, once, here:

  * `int` is an unbounded mathematical integer (no overflow, no word size - that is a later, machine-level question);
  * `/` is integer division truncating toward zero; dividing by zero is a run-time FAULT (status ERROR), never a value;
  * comparisons produce `bool`; `==` / `!=` compare two values of the same type;
  * `&&`, `||`, `!` are ordinary value-producing operations on `bool` operands: BOTH operands are evaluated (no short-circuit
    control flow), which is exactly what the language's type rules describe.

This is an Arc 9 teaching contract for abstract execution, not a change to V1.
"""

from __future__ import annotations


class RuntimeFault(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code, self.message = code, message


def _is_int(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def apply_binary(op: str, left, right):
    if op in ("+", "-", "*", "/", "<", "<=", ">", ">="):
        if not (_is_int(left) and _is_int(right)):
            raise RuntimeFault("TYPE_FAULT", f"`{op}` needs two integers at run time")
        if op == "+":
            return left + right
        if op == "-":
            return left - right
        if op == "*":
            return left * right
        if op == "/":
            if right == 0:
                raise RuntimeFault("DIVISION_BY_ZERO", "integer division by zero")
            q = abs(left) // abs(right)
            return q if (left >= 0) == (right >= 0) else -q
        return {"<": left < right, "<=": left <= right, ">": left > right, ">=": left >= right}[op]
    if op in ("==", "!="):
        if type(left) is not type(right):
            raise RuntimeFault("TYPE_FAULT", f"`{op}` compares two values of the same type")
        return (left == right) if op == "==" else (left != right)
    if op in ("&&", "||"):
        if not (isinstance(left, bool) and isinstance(right, bool)):
            raise RuntimeFault("TYPE_FAULT", f"`{op}` needs two booleans at run time")
        return (left and right) if op == "&&" else (left or right)
    raise RuntimeFault("UNSUPPORTED_OPERATOR", f"unsupported binary operator `{op}`")


def apply_unary(op: str, operand):
    if op == "!":
        if not isinstance(operand, bool):
            raise RuntimeFault("TYPE_FAULT", "`!` needs a boolean at run time")
        return not operand
    raise RuntimeFault("UNSUPPORTED_OPERATOR", f"unsupported unary operator `{op}`")


def value_text(v) -> str:
    if v is None:
        return "(unset)"
    return "true" if v is True else "false" if v is False else str(v)
