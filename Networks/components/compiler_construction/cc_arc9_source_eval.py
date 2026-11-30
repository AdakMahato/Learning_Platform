"""Source-level evaluator: what a ForgeLang V1 program DOES, computed directly from the semantic handoff (the tree, the
symbol bindings) with no IR involved. It is the production side of the "did lowering preserve meaning?" comparison; an
independent second implementation lives in the test-support reference model.

Observable behaviour compared with the IR interpreter: the ordered output, and the final abstract value of every symbol
(keyed by semantic symbol identity, so shadowed variables are compared separately).
"""

from __future__ import annotations

from dataclasses import dataclass

from components.compiler_construction import cc_arc9_handoff as hand
from components.compiler_construction import cc_arc9_semantics as sem

OK = "OK"
ERROR = "ERROR"


@dataclass(frozen=True)
class Outcome:
    status: str                                   # OK | ERROR | NOT_EVALUATED
    output: tuple = ()
    symbols: tuple = ()                           # ((symbol id, value), ...) sorted by symbol number
    fault: str | None = None
    message: str = ""

    def output_text(self) -> tuple[str, ...]:
        return tuple(sem.value_text(v) for v in self.output)

    def symbol_map(self) -> dict:
        return dict(self.symbols)


def evaluate_view(view: hand.LoweringView) -> Outcome:
    if not view.ready:
        return Outcome("NOT_EVALUATED", message="; ".join(view.reasons))
    store: dict[str, object] = {}
    out: list = []

    def ev(nid: str):
        n = view.node(nid)
        k = n.kind
        if k in ("IntegerLiteral", "BooleanLiteral"):
            return n.value
        if k == "Identifier":
            sid = view.symbol_of(nid).sid
            if sid not in store:
                raise sem.RuntimeFault("UNINITIALIZED_SYMBOL", f"{sid} was read before any value was stored")
            return store[sid]
        if k == "Unary":
            return sem.apply_unary(n.operator, ev(view.kids(nid)["operand"]))
        if k == "Binary":
            kids = view.kids(nid)
            left = ev(kids["left"])
            right = ev(kids["right"])
            return sem.apply_binary(n.operator, left, right)
        raise sem.RuntimeFault("UNSUPPORTED", f"cannot evaluate {k}")

    def run(nid: str):
        n = view.node(nid)
        k = n.kind
        kids = view.kids(nid)
        if k in ("Program", "Block"):
            run(kids["body"])
        elif k == "StmtList":
            for _, c in n.children:
                run(c)
        elif k == "Declaration":
            store[view.symbol_of(nid).sid] = ev(kids["initializer"])
        elif k == "Assignment":
            store[view.symbol_of(kids["lhs"]).sid] = ev(kids["rhs"])
        elif k == "Print":
            out.append(ev(kids["value"]))
        elif k == "If":
            if ev(kids["condition"]):
                run(kids["then"])
            elif "else" in kids:
                run(kids["else"])

    try:
        run(view.order()[0])
        status, fault, msg = OK, None, ""
    except sem.RuntimeFault as e:
        status, fault, msg = ERROR, e.code, e.message
    return Outcome(status, tuple(out), tuple(sorted(store.items(), key=lambda kv: int(kv[0][2:]))), fault, msg)


def evaluate_source(source: str) -> Outcome:
    return evaluate_view(hand.build_view(source))
