"""Pure register/arithmetic/datapath model for Computer Architecture Arc 3.

No Streamlit here - independently testable, mirroring bits_model.py (Arc 1)
and logic_model.py (Arc 2). Arc 3 deliberately REUSES both rather than
reimplementing: two's-complement negation comes from bits_model, and every
gate (AND/OR/XOR/NOT) comes from logic_model - a half adder, for instance,
is built directly from logic_model.gate_xor/gate_and, never a fresh
from-scratch implementation of the same rule.

    Arc 3 visualization engines (register_system_lab.py, microoperation_lab.py,
    adder_lab.py, alu_lab.py, datapath_lab.py)
          v
    components.computer_architecture.datapath_model (+ bits_model, logic_model)
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

from components.computer_architecture.bits_model import to_binary, twos_complement_to_signed_int
from components.computer_architecture.logic_model import gate_and, gate_not, gate_or, gate_xor

# --- Registers --------------------------------------------------------------


def register_load(current: str, candidate: str, load_enable: bool) -> str:
    """A register's next stored value: candidate ONLY if load_enable is set
    at the (implicit) clock edge - otherwise the current value holds,
    exactly like the Arc 2 flip-flop this is built from, one bit at a time."""
    return candidate if load_enable else current


def register_width_info(width: int) -> dict[str, Any]:
    return {"width": width, "n_patterns": 1 << width, "max_unsigned": (1 << width) - 1}


# --- Register transfer (RTL) -------------------------------------------------


def rtl_transfer(registers: dict[str, str], dest: str, src: str) -> dict[str, str]:
    """dest <- src : the CURRENT contents of src become the NEXT stored
    contents of dest. src is read, never altered or destroyed."""
    new_regs = dict(registers)
    new_regs[dest] = registers[src]
    return new_regs


# --- Half adder / full adder -------------------------------------------------


def half_adder(a: int, b: int) -> dict[str, int]:
    """Sum = A XOR B, Carry = A AND B - both derived from Arc 2's own gates,
    not a new primitive."""
    return {"sum": gate_xor(a, b), "carry": gate_and(a, b)}


def full_adder(a: int, b: int, cin: int) -> dict[str, int]:
    """A full adder built explicitly from two half adders plus an OR of
    their carries - S = A xor B xor Cin, Cout = AB + ACin + BCin."""
    ha1 = half_adder(a, b)
    ha2 = half_adder(ha1["sum"], cin)
    cout = gate_or(ha1["carry"], ha2["carry"])
    return {"sum": ha2["sum"], "cout": cout, "ha1": ha1, "ha2": ha2}


# --- Ripple-carry addition ---------------------------------------------------


def ripple_carry_add(a_bits: str, b_bits: str, carry_in: int = 0) -> dict[str, Any]:
    """Add two same-width bit strings LSB-first, threading the carry through
    a chain of full adders - every per-bit intermediate state is exposed,
    not just the final sum, so carry propagation is genuinely visible."""
    width = len(a_bits)
    a_rev, b_rev = a_bits[::-1], b_bits[::-1]
    carry = carry_in
    stages = []
    sum_bits_rev = []
    for i in range(width):
        a, b = int(a_rev[i]), int(b_rev[i])
        fa = full_adder(a, b, carry)
        stages.append({"bit": i, "a": a, "b": b, "cin": carry, "sum": fa["sum"], "cout": fa["cout"]})
        sum_bits_rev.append(str(fa["sum"]))
        carry = fa["cout"]
    sum_bits = "".join(sum_bits_rev[::-1])
    return {"sum_bits": sum_bits, "carry_out": carry, "stages": stages, "width": width}


def incrementer(a_bits: str) -> dict[str, Any]:
    """A+1 via the same ripple-carry chain, with B fixed to 0...01 - a
    specialized adder, not a conceptually different mechanism."""
    width = len(a_bits)
    plus_one = "0" * (width - 1) + "1"
    return ripple_carry_add(a_bits, plus_one, carry_in=0)


# --- Two's-complement subtraction (shared adder hardware) -------------------


def conditional_invert(bits: str, invert: bool) -> str:
    """B passes through unchanged when invert is False; every bit is
    flipped when True - the literal hardware role of a SUB control line
    feeding a bank of XOR gates (each bit XORed with the control signal)."""
    if not invert:
        return bits
    return "".join(str(gate_xor(int(b), 1)) for b in bits)


def add_sub_unit(a_bits: str, b_bits: str, sub: bool) -> dict[str, Any]:
    """The shared adder/subtractor: SUB=0 computes A+B with Cin=0; SUB=1
    computes A + (~B) + 1 = A - B, using the EXACT SAME ripple-carry adder
    for both - only the B path and the carry-in change."""
    b_used = conditional_invert(b_bits, sub)
    result = ripple_carry_add(a_bits, b_used, carry_in=1 if sub else 0)
    return {**result, "b_used": b_used, "sub": sub}


def signed_overflow_from_add(a_bits: str, b_bits_used: str, result_bits: str) -> bool:
    """The real signed-overflow test (from Arc 1/Arc 2): same-sign operands,
    opposite-sign result - deliberately independent of carry-out."""
    a_sign, b_sign, r_sign = a_bits[0], b_bits_used[0], result_bits[0]
    return a_sign == b_sign and r_sign != a_sign


# --- Shifts -------------------------------------------------------------


def shift_left_logical(bits: str) -> dict[str, str]:
    discarded = bits[0]
    return {"result": bits[1:] + "0", "discarded": discarded, "inserted": "0"}


def shift_right_logical(bits: str) -> dict[str, str]:
    discarded = bits[-1]
    return {"result": "0" + bits[:-1], "discarded": discarded, "inserted": "0"}


def shift_right_arithmetic(bits: str) -> dict[str, str]:
    """Sign bit is replicated, not zero-filled - preserving the value's
    sign, the same idea Arc 1's sign extension already relied on."""
    sign = bits[0]
    discarded = bits[-1]
    return {"result": sign + bits[:-1], "discarded": discarded, "inserted": sign}


# --- Logic microoperations (bitwise, width-preserving) ----------------------


def bitwise_op(a_bits: str, b_bits: str, gate) -> str:
    return "".join(str(gate(int(a), int(b))) for a, b in zip(a_bits, b_bits))


def bitwise_not(a_bits: str) -> str:
    return "".join(str(gate_not(int(a))) for a in a_bits)


# --- Microoperation classification -------------------------------------

MICROOP_CLASS: dict[str, str] = {
    "TRANSFER": "transfer", "ADD": "arithmetic", "SUB": "arithmetic", "INC": "arithmetic",
    "AND": "logic", "OR": "logic", "XOR": "logic", "NOT": "logic",
    "SHL": "shift", "SHR": "shift", "SHR_ARITH": "shift",
}


def run_microop(op: str, a_bits: str, b_bits: str | None = None) -> dict[str, Any]:
    """Dispatch one classified microoperation, returning its full result
    (bits + any exposed intermediate state) - the single execution path
    every Arc 3 engine (microoperation lab, ALU, datapath) shares, so the
    same calculation never gets reimplemented per engine."""
    if op == "TRANSFER":
        return {"result_bits": a_bits}
    if op == "ADD":
        r = ripple_carry_add(a_bits, b_bits, carry_in=0)
        return {**r, "result_bits": r["sum_bits"], "overflow": signed_overflow_from_add(a_bits, b_bits, r["sum_bits"])}
    if op == "SUB":
        r = add_sub_unit(a_bits, b_bits, sub=True)
        return {**r, "result_bits": r["sum_bits"], "overflow": signed_overflow_from_add(a_bits, r["b_used"], r["sum_bits"])}
    if op == "INC":
        r = incrementer(a_bits)
        return {**r, "result_bits": r["sum_bits"]}
    if op == "AND":
        return {"result_bits": bitwise_op(a_bits, b_bits, gate_and)}
    if op == "OR":
        return {"result_bits": bitwise_op(a_bits, b_bits, gate_or)}
    if op == "XOR":
        return {"result_bits": bitwise_op(a_bits, b_bits, gate_xor)}
    if op == "NOT":
        return {"result_bits": bitwise_not(a_bits)}
    if op == "SHL":
        r = shift_left_logical(a_bits)
        return {**r, "result_bits": r["result"]}
    if op == "SHR":
        r = shift_right_logical(a_bits)
        return {**r, "result_bits": r["result"]}
    if op == "SHR_ARITH":
        r = shift_right_arithmetic(a_bits)
        return {**r, "result_bits": r["result"]}
    raise ValueError(f"Unknown microoperation: {op!r}")


# --- ALU ---------------------------------------------------------------

ALU_OPCODES: dict[str, str] = {
    "000": "ADD", "001": "SUB", "010": "AND", "011": "OR",
    "100": "XOR", "101": "SHL", "110": "SHR", "111": "SHR_ARITH",
}


def alu_execute(a_bits: str, b_bits: str, opcode: str) -> dict[str, Any]:
    """Run the ALU_OPCODES-selected operation and compute the basic status
    flags from the REAL result bits - flags are never a separate guess,
    they're read directly off what the operation actually produced."""
    op = ALU_OPCODES[opcode]
    r = run_microop(op, a_bits, b_bits)
    result_bits = r["result_bits"]
    zero = 1 if int(result_bits, 2) == 0 else 0
    negative = int(result_bits[0])
    carry = r.get("carry_out", 0) if op in ("ADD", "SUB") else 0
    overflow = int(r.get("overflow", False)) if op in ("ADD", "SUB") else 0
    return {"op": op, "result_bits": result_bits, "zero": zero, "negative": negative,
            "carry": carry, "overflow": overflow, "detail": r}


# --- Three-state bus ------------------------------------------------------


def bus_resolve(drivers: list[tuple[bool, str]]) -> dict[str, Any]:
    """Every driver is (enabled, value). Exactly one enabled driver puts its
    value on the bus; zero enabled drivers leaves the bus floating (high
    impedance, undefined); more than one enabled driver is bus contention -
    an invalid condition for this shared-bus architecture, not something
    that resolves to a sensible logical value."""
    enabled = [v for e, v in drivers if e]
    if len(enabled) == 0:
        return {"status": "floating", "value": None}
    if len(enabled) > 1:
        return {"status": "contention", "value": None, "n_drivers": len(enabled)}
    return {"status": "ok", "value": enabled[0]}


# --- Datapath / register-file microoperation sequencing --------------------


def apply_cycle(registers: dict[str, str], dest: str, op: str, src_a: str, src_b: str | None) -> dict[str, Any]:
    """One full datapath cycle: read src_a (and src_b if the op needs it)
    off the bus, run the operation, write the result into dest at the next
    clock edge. Returns the new register file plus the executed detail for
    a "before/after" snapshot."""
    a_bits = registers[src_a]
    b_bits = registers[src_b] if src_b else None
    result = run_microop(op, a_bits, b_bits)
    new_registers = dict(registers)
    new_registers[dest] = result["result_bits"]
    return {"registers": new_registers, "dest": dest, "op": op, "src_a": src_a, "src_b": src_b, "detail": result}
