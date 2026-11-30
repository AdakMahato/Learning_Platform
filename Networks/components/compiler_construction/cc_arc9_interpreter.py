"""A bounded ABSTRACT ForgeIR interpreter for validation and teaching. It is NOT the final runtime.

State: PC, symbol store, temporary store, label map, output, status. It executes the actual `Instr` objects; a learner
stepping through an instruction sees the real state change (READ copies the symbol's current value, WRITE updates it,
BIN computes and stores, CJUMP inspects the condition and picks the target, PRINT appends to the output).

Bounded by design: generic ForgeIR (and the abstract CFG transfer examples) may contain cycles, so every run has an
explicit step limit and stops with LIMIT_REACHED rather than looping. Status is always explicit.
"""

from __future__ import annotations

from dataclasses import dataclass

from components.compiler_construction import cc_arc9_ir_model as ir
from components.compiler_construction import cc_arc9_semantics as sem

READY, RUNNING, HALTED, ERROR, LIMIT_REACHED = "READY", "RUNNING", "HALTED", "ERROR", "LIMIT_REACHED"
DEFAULT_MAX_STEPS = 1000


@dataclass(frozen=True)
class Step:
    index: int                                   # step number (0-based)
    pc: int                                      # instruction index executed
    instr: ir.Instr
    reads: tuple[tuple[str, object], ...]        # operands consumed: (operand text, value)
    wrote: tuple[str, object] | None             # (target text, value) or None
    next_pc: int | None
    branch: tuple[str, object, str, str, str] | None   # (condition temp, its value, true label, false label, selected label) for CJUMP
    output_len: int
    temps: tuple[tuple[str, object], ...]        # state AFTER the step
    symbols: tuple[tuple[str, object], ...]
    block: str | None = None


@dataclass(frozen=True)
class ExecResult:
    status: str
    steps: tuple[Step, ...]
    output: tuple
    symbols: tuple[tuple[str, object], ...]
    temps: tuple[tuple[str, object], ...]
    pc: int
    fault: str | None = None
    message: str = ""
    max_steps: int = DEFAULT_MAX_STEPS

    def output_text(self) -> tuple[str, ...]:
        return tuple(sem.value_text(v) for v in self.output)

    def symbol_map(self) -> dict:
        return dict(self.symbols)


def _num(name: str) -> tuple:
    """Order `t2` before `t10` and `S_2` before `S_16` (numeric, not lexicographic), names without a number last."""
    digits = "".join(ch for ch in name if ch.isdigit())
    return (0, int(digits), name) if digits else (1, 0, name)


def execute(unit: ir.IRUnit, max_steps: int = DEFAULT_MAX_STEPS, block_of: tuple[str, ...] | None = None) -> ExecResult:
    ins = unit.instructions
    labels: dict[str, int] = {}
    dup = None
    for n, i in enumerate(ins):
        if i.kind == ir.LABEL and isinstance(i.a, ir.Lab):
            if i.a.name in labels:
                dup = i.a.name
            labels.setdefault(i.a.name, n)
    temps: dict[str, object] = {}
    syms: dict[str, object] = {}
    out: list = []
    steps: list[Step] = []
    pc = 0
    status, fault, msg = RUNNING, None, ""
    if dup is not None:
        return ExecResult(ERROR, (), (), (), (), 0, "DUPLICATE_LABEL", f"label {dup} is defined more than once", max_steps)

    def snap():
        return tuple(sorted(temps.items(), key=lambda kv: _num(kv[0]))), tuple(sorted(syms.items(), key=lambda kv: _num(kv[0])))

    def get_temp(o):
        if not isinstance(o, ir.Temp):
            raise sem.RuntimeFault("BAD_OPERAND", f"expected a temporary, found {o.text() if o is not None else 'nothing'}")
        if o.name not in temps:
            raise sem.RuntimeFault("UNDEFINED_TEMP", f"{o.name} is read before any instruction defines it")
        return temps[o.name]

    n_steps = 0
    while pc < len(ins):
        if n_steps >= max_steps:
            status, fault, msg = LIMIT_REACHED, "STEP_LIMIT", f"stopped after {max_steps} steps: execution is bounded (this IR may loop)"
            break
        i = ins[pc]
        reads: list = []
        wrote = None
        nxt = pc + 1
        branch = None
        try:
            k = i.kind
            if k == ir.CONST:
                v = i.a.value
                temps[i.dest.name] = v
                wrote = (i.dest.name, v)
            elif k == ir.READ:
                sid = i.a.sid
                if sid not in syms:
                    raise sem.RuntimeFault("UNINITIALIZED_SYMBOL", f"{sid} is read before any value was stored")
                v = syms[sid]
                reads.append((sid, v))
                temps[i.dest.name] = v
                wrote = (i.dest.name, v)
            elif k == ir.WRITE:
                v = get_temp(i.b)
                reads.append((i.b.name, v))
                syms[i.a.sid] = v
                wrote = (i.a.sid, v)
            elif k == ir.BIN:
                lv, rv = get_temp(i.a), get_temp(i.b)
                reads += [(i.a.name, lv), (i.b.name, rv)]
                v = sem.apply_binary(i.op, lv, rv)
                temps[i.dest.name] = v
                wrote = (i.dest.name, v)
            elif k == ir.UN:
                ov = get_temp(i.a)
                reads.append((i.a.name, ov))
                v = sem.apply_unary(i.op, ov)
                temps[i.dest.name] = v
                wrote = (i.dest.name, v)
            elif k == ir.PRINT:
                v = get_temp(i.a)
                reads.append((i.a.name, v))
                out.append(v)
            elif k == ir.LABEL:
                pass
            elif k == ir.JUMP:
                if i.a.name not in labels:
                    raise sem.RuntimeFault("UNKNOWN_LABEL", f"jump to unknown label {i.a.name}")
                nxt = labels[i.a.name]
            elif k == ir.CJUMP:
                cv = get_temp(i.a)
                reads.append((i.a.name, cv))
                if not isinstance(cv, bool):
                    raise sem.RuntimeFault("TYPE_FAULT", f"CJUMP condition {i.a.name} is not a boolean")
                tl, fl = i.b.name, i.c.name
                sel = tl if cv else fl
                if sel not in labels:
                    raise sem.RuntimeFault("UNKNOWN_LABEL", f"branch to unknown label {sel}")
                nxt = labels[sel]
                branch = (i.a.name, cv, tl, fl, sel)
            else:
                raise sem.RuntimeFault("UNSUPPORTED", f"unknown instruction kind {k}")
        except sem.RuntimeFault as e:
            t_, s_ = snap()
            steps.append(Step(n_steps, pc, i, tuple(reads), None, None, None, len(out), t_, s_, block_of[pc] if block_of else None))
            status, fault, msg = ERROR, e.code, e.message
            break
        except (AttributeError, KeyError) as e:      # malformed operands (wrong category) are an ERROR, never a crash
            t_, s_ = snap()
            steps.append(Step(n_steps, pc, i, tuple(reads), None, None, None, len(out), t_, s_, block_of[pc] if block_of else None))
            status, fault, msg = ERROR, "MALFORMED_INSTRUCTION", f"instruction `{i.text()}` is malformed ({type(e).__name__})"
            break
        t_, s_ = snap()
        steps.append(Step(n_steps, pc, i, tuple(reads), wrote, nxt, branch, len(out), t_, s_, block_of[pc] if block_of else None))
        n_steps += 1
        pc = nxt
    else:
        status = HALTED
    t_, s_ = snap()
    return ExecResult(status, tuple(steps), tuple(out), s_, t_, pc, fault, msg, max_steps)
