"""The Arc 4 teaching ISA: ONE authoritative definition of "our teaching
computer" - opcodes, instruction formats, addressing, control-signal
generation, and the fetch/decode/execute step simulator. Every Arc 4
component (instruction_format_lab, addressing_mode_lab, fetch_cycle_lab,
control_unit_lab, living_computer, program_tracer) imports from here and
computes nothing about instruction meaning on its own - this is what
guarantees the encoder, decoder, execution model, and every visualization
can never disagree about what an instruction does.

    THE TEACHING ISA, IN FULL
    -------------------------
    Word size:        16 bits (instructions AND register/memory values)
    Memory:           word-addressed (address N holds one 16-bit word) -
                       chosen specifically so a fixed instruction length
                       of L = 1 (one word) needs no separate byte/word
                       distinction. This is a choice for THIS teaching
                       computer, not a universal rule.
    Registers:        8 general registers, R0-R7. R0 is hardwired to
                       always read as 0; writes to R0 are silently
                       ignored. (This one convention is what lets direct
                       addressing fall out of the SAME base+offset
                       mechanism every other addressing mode uses -
                       see `EFFECTIVE ADDRESS AND ADDRESSING MODES`.)
    Opcode field:      3 bits -> 2^3 = 8 possible operations, exactly
                       matching the 8 opcodes this ISA actually defines.
    Register fields:   3 bits -> 2^3 = 8 possible registers, exactly
                       matching R0-R7.
    Immediate field:   7 bits, signed two's complement (reusing Arc 1
                       directly) -> range -2^6 to 2^6-1, i.e. -64 to 63.

    Every one of these widths is a deliberate design choice for THIS
    teaching computer - stated explicitly, never implied to be a
    universal CPU rule.

    INSTRUCTION FORMATS
    --------------------
    R-type (register-register):  opcode(3) | Rd(3) | Rs1(3) | Rs2(3) | unused(4)
    I-type (register+immediate): opcode(3) | Rd(3) | Rs1(3) | imm7(7)

    OPCODES (all 8 - this IS the complete instruction set)
    --------------------------------------------------------
    0 ADD    R-type   Rd <- Rs1 + Rs2
    1 SUB    R-type   Rd <- Rs1 - Rs2
    2 AND    R-type   Rd <- Rs1 AND Rs2
    3 MOV    R-type   Rd <- Rs1                 (Rs2 field unused, must be 0)
    4 ADDI   I-type   Rd <- Rs1 + imm7
    5 LOAD   I-type   Rd <- Memory[Rs1 + imm7]
    6 STORE  I-type   Memory[Rs1 + imm7] <- Rd  (the "Rd" field names the
                       SOURCE register being stored, not a destination -
                       STORE is the one instruction where that field's
                       role flips)
    7 HALT   special  no fields used; the machine stops advancing

    EFFECTIVE ADDRESS AND ADDRESSING MODES
    ----------------------------------------
    Every LOAD/STORE computes its effective address with exactly one
    formula, using the exact same adder Arc 3 already built:

        EA = value(Rs1) + imm7          (imm7 sign-extended)

    Every addressing mode this ISA supports is a special case of that
    one formula - not five separate mechanisms:
      - Direct:            Rs1 = R0 (always 0)      -> EA = imm7
      - Register indirect:  imm7 = 0                 -> EA = value(Rs1)
      - Base + offset (indexed): Rs1 != R0, imm7 != 0 -> EA = value(Rs1) + imm7
    Immediate addressing (ADDI) and register addressing (R-type operands)
    involve no memory access or EA calculation at all - the operand IS
    the immediate field, or IS a register's contents, directly.

    CONTROL SIGNALS (generated purely from the opcode - see control_signals())
    -----------------------------------------------------------------------
    RegWrite   - destination register should load a new value this instruction
    ALUSrc     - 0: ALU's second input is Rs2 (register) - 1: it's imm7 (immediate)
    ALUOp      - which operation the ALU performs (ADD / SUB / AND / PASS)
    MemRead    - read memory at the computed effective address
    MemWrite   - write memory at the computed effective address
    MemToReg   - 0: write-back value is the ALU result - 1: it's memory data
    Halt       - stop advancing the instruction cycle

    MICROOPERATION / TIMING SEQUENCE (execute phase only - fetch is its own
    two-step phase, common to every instruction, covered separately)
    ------------------------------------------------------------------
    ADD/SUB/AND: T0 ALU computes Rs1 op Rs2         T1 Rd <- ALU result
    MOV:         T0 ALU passes Rs1 through           T1 Rd <- ALU result
    ADDI:        T0 ALU computes Rs1 + imm7          T1 Rd <- ALU result
    LOAD:        T0 EA <- Rs1 + imm7   T1 MemRead at EA   T2 Rd <- MemData
    STORE:       T0 EA <- Rs1 + imm7   T1 MemWrite Rd's value at EA
    HALT:        T0 Halt asserted, no further fetch occurs
"""

from __future__ import annotations

from typing import Any

from components.computer_architecture.bits_model import to_binary, twos_complement_to_signed_int
from components.computer_architecture.datapath_model import gate_and as _gate_and

WORD_WIDTH = 16
OPCODE_WIDTH = 3
REG_WIDTH = 3
IMM_WIDTH = 7
N_REGISTERS = 8
N_OPCODES = 8

OPCODES: tuple[str, ...] = ("ADD", "SUB", "AND", "MOV", "ADDI", "LOAD", "STORE", "HALT")
OPCODE_TO_CODE: dict[str, int] = {name: i for i, name in enumerate(OPCODES)}
R_TYPE_OPS = {"ADD", "SUB", "AND", "MOV"}
I_TYPE_OPS = {"ADDI", "LOAD", "STORE"}


def field_sizing(n_choices: int) -> dict[str, Any]:
    """Smallest k with 2^k >= n_choices, every intermediate power shown -
    the exact same derivation Arc 2's select_bits_required used, now
    applied to opcode/register field widths instead of MUX select lines."""
    k = 0
    powers = []
    while True:
        p = 1 << k
        powers.append((k, p))
        if p >= n_choices:
            break
        k += 1
    return {"n_choices": n_choices, "k": k, "powers_tried": powers}


def sign_extend_imm(raw_bits: str) -> int:
    """Interpret a 7-bit field as two's complement, reusing Arc 1 directly."""
    return twos_complement_to_signed_int(raw_bits)


def imm_to_bits(value: int) -> str:
    return to_binary(value & ((1 << IMM_WIDTH) - 1), IMM_WIDTH)


def imm_range() -> tuple[int, int]:
    return -(1 << (IMM_WIDTH - 1)), (1 << (IMM_WIDTH - 1)) - 1


# --- Encoding ----------------------------------------------------------


def encode(opcode: str, rd: int = 0, rs1: int = 0, rs2: int = 0, imm: int = 0) -> str:
    """Assemble one instruction's 16 bits from its named fields. Which
    fields are meaningful depends entirely on the opcode - callers should
    only ever pass the fields that opcode actually uses; unused fields
    default to 0, matching this ISA's own "unused bits are always zero"
    convention."""
    if opcode not in OPCODE_TO_CODE:
        raise ValueError(f"Unknown opcode: {opcode!r}")
    op_bits = to_binary(OPCODE_TO_CODE[opcode], OPCODE_WIDTH)
    rd_bits = to_binary(rd, REG_WIDTH)
    rs1_bits = to_binary(rs1, REG_WIDTH)
    if opcode == "HALT":
        return op_bits + "0" * (WORD_WIDTH - OPCODE_WIDTH)
    if opcode in R_TYPE_OPS:
        rs2_bits = to_binary(rs2, REG_WIDTH)
        return op_bits + rd_bits + rs1_bits + rs2_bits + "0000"
    # I-type
    return op_bits + rd_bits + rs1_bits + imm_to_bits(imm)


def decode(bits: str) -> dict[str, Any]:
    """Split a 16-bit instruction into its raw fields plus the resolved,
    named operands for its specific opcode - the single decode path every
    Arc 4 component (and the CPU simulator itself) uses."""
    if len(bits) != WORD_WIDTH or any(b not in "01" for b in bits):
        raise ValueError(f"Instruction must be exactly {WORD_WIDTH} bits of 0/1, got {bits!r}")
    op_bits = bits[0:OPCODE_WIDTH]
    opcode_index = int(op_bits, 2)
    if opcode_index >= len(OPCODES):
        raise ValueError(f"No opcode assigned to code {opcode_index} ({op_bits})")
    opcode = OPCODES[opcode_index]

    result: dict[str, Any] = {"opcode": opcode, "opcode_bits": op_bits, "raw_bits": bits}

    if opcode == "HALT":
        result.update({"format": "special"})
        return result

    rd_bits = bits[OPCODE_WIDTH:OPCODE_WIDTH + REG_WIDTH]
    rs1_bits = bits[OPCODE_WIDTH + REG_WIDTH:OPCODE_WIDTH + 2 * REG_WIDTH]
    rd = int(rd_bits, 2)
    rs1 = int(rs1_bits, 2)
    result.update({"rd_bits": rd_bits, "rs1_bits": rs1_bits, "rd": rd, "rs1": rs1})

    if opcode in R_TYPE_OPS:
        rs2_bits = bits[OPCODE_WIDTH + 2 * REG_WIDTH:OPCODE_WIDTH + 3 * REG_WIDTH]
        rs2 = int(rs2_bits, 2)
        result.update({"format": "R-type", "rs2_bits": rs2_bits, "rs2": rs2})
    else:
        imm_bits = bits[OPCODE_WIDTH + 2 * REG_WIDTH:WORD_WIDTH]
        result.update({"format": "I-type", "imm_bits": imm_bits, "imm": sign_extend_imm(imm_bits)})
    return result


def to_hex(bits: str) -> str:
    return f"0x{int(bits, 2):04X}"


# --- Assembly-language disassembly / assembly ---------------------------


def disassemble(bits: str) -> str:
    """Instruction bits -> human-readable assembly text."""
    d = decode(bits)
    op = d["opcode"]
    if op == "HALT":
        return "HALT"
    if op == "MOV":
        return f"MOV R{d['rd']}, R{d['rs1']}"
    if op in ("ADD", "SUB", "AND"):
        return f"{op} R{d['rd']}, R{d['rs1']}, R{d['rs2']}"
    if op == "ADDI":
        return f"ADDI R{d['rd']}, R{d['rs1']}, #{d['imm']}"
    if op == "LOAD":
        return f"LOAD R{d['rd']}, [{_mem_operand_text(d['rs1'], d['imm'])}]"
    if op == "STORE":
        return f"STORE R{d['rd']}, [{_mem_operand_text(d['rs1'], d['imm'])}]"
    raise ValueError(f"Unhandled opcode in disassemble: {op}")


def _mem_operand_text(rs1: int, imm: int) -> str:
    """Render a memory operand in the form that matches its actual
    addressing mode: direct ([20]) when Rs1=R0, register indirect ([R4])
    when imm=0, base+offset ([R2+8]) otherwise - never a misleading
    '[R0+20]' for what is really direct addressing."""
    if rs1 == 0:
        return str(imm)
    if imm == 0:
        return f"R{rs1}"
    return f"R{rs1}{_signed_suffix(imm)}"


def _signed_suffix(imm: int) -> str:
    if imm == 0:
        return ""
    return f"+{imm}" if imm > 0 else f"{imm}"


def assemble(text: str) -> str:
    """Human-readable assembly text -> instruction bits (the reverse of
    disassemble - used for the reverse-decoding / human<->fields activity
    and for loading whole programs written as plain assembly)."""
    text = text.strip()
    parts = text.replace(",", " ").split()
    if not parts:
        raise ValueError("Empty instruction text")
    op = parts[0].upper()
    if op == "HALT":
        return encode("HALT")
    if op == "MOV":
        rd, rs1 = _reg(parts[1]), _reg(parts[2])
        return encode("MOV", rd=rd, rs1=rs1)
    if op in ("ADD", "SUB", "AND"):
        rd, rs1, rs2 = _reg(parts[1]), _reg(parts[2]), _reg(parts[3])
        return encode(op, rd=rd, rs1=rs1, rs2=rs2)
    if op == "ADDI":
        rd, rs1 = _reg(parts[1]), _reg(parts[2])
        imm = int(parts[3].lstrip("#"))
        return encode("ADDI", rd=rd, rs1=rs1, imm=imm)
    if op in ("LOAD", "STORE"):
        rd = _reg(parts[1])
        rs1, imm = _parse_mem_operand(parts[2])
        return encode(op, rd=rd, rs1=rs1, imm=imm)
    raise ValueError(f"Unknown mnemonic: {op!r}")


def _reg(token: str) -> int:
    token = token.strip().upper()
    if not token.startswith("R"):
        raise ValueError(f"Expected a register like R3, got {token!r}")
    return int(token[1:])


def _parse_mem_operand(token: str) -> tuple[int, int]:
    """'[R2+8]' -> (2, 8); '[20]' -> (0, 20) (implicitly R0 = direct addressing);
    '[R4]' -> (4, 0) (implicitly offset 0 = register indirect)."""
    token = token.strip()
    if not (token.startswith("[") and token.endswith("]")):
        raise ValueError(f"Expected a memory operand like [R2+8] or [20], got {token!r}")
    inner = token[1:-1].strip()
    if inner.upper().startswith("R"):
        if "+" in inner:
            reg_part, imm_part = inner.split("+", 1)
            return _reg(reg_part), int(imm_part)
        if "-" in inner[1:]:
            idx = inner.index("-", 1)
            reg_part, imm_part = inner[:idx], inner[idx:]
            return _reg(reg_part), int(imm_part)
        return _reg(inner), 0
    return 0, int(inner)  # direct addressing: base is always R0


# --- Effective address ---------------------------------------------------


def effective_address(rs1_value: int, imm: int) -> int:
    """EA = value(Rs1) + imm7 - the one formula every addressing mode this
    ISA supports reduces to."""
    return rs1_value + imm


def addressing_mode_of(rs1: int, imm: int) -> str:
    if rs1 == 0 and imm != 0:
        return "direct"
    if rs1 != 0 and imm == 0:
        return "register indirect"
    if rs1 == 0 and imm == 0:
        return "direct"  # EA = 0, degenerate but still direct
    return "base + offset (indexed)"


# --- Control signals -----------------------------------------------------


def control_signals(opcode: str) -> dict[str, Any]:
    """Every control signal this ISA needs, generated purely from the
    opcode - exactly the "opcode -> decoder -> control signals" pipeline
    Experience 4.7 teaches. No instance-specific data (register numbers,
    immediate values) affects control signals at all - only the opcode does."""
    if opcode == "HALT":
        return {"RegWrite": 0, "ALUSrc": 0, "ALUOp": "-", "MemRead": 0, "MemWrite": 0, "MemToReg": 0, "Halt": 1}
    if opcode in ("ADD", "SUB", "AND"):
        return {"RegWrite": 1, "ALUSrc": 0, "ALUOp": opcode, "MemRead": 0, "MemWrite": 0, "MemToReg": 0, "Halt": 0}
    if opcode == "MOV":
        return {"RegWrite": 1, "ALUSrc": 0, "ALUOp": "PASS", "MemRead": 0, "MemWrite": 0, "MemToReg": 0, "Halt": 0}
    if opcode == "ADDI":
        return {"RegWrite": 1, "ALUSrc": 1, "ALUOp": "ADD", "MemRead": 0, "MemWrite": 0, "MemToReg": 0, "Halt": 0}
    if opcode == "LOAD":
        return {"RegWrite": 1, "ALUSrc": 1, "ALUOp": "ADD", "MemRead": 1, "MemWrite": 0, "MemToReg": 1, "Halt": 0}
    if opcode == "STORE":
        return {"RegWrite": 0, "ALUSrc": 1, "ALUOp": "ADD", "MemRead": 0, "MemWrite": 1, "MemToReg": 0, "Halt": 0}
    raise ValueError(f"Unknown opcode: {opcode!r}")


def microop_sequence(opcode: str) -> list[dict[str, str]]:
    """The execute-phase timing table (T0, T1, ...) for one opcode - fetch
    is NOT included here since it's identical for every instruction and
    taught as its own phase."""
    if opcode in ("ADD", "SUB", "AND"):
        return [
            {"t": "T0", "microop": f"ALU computes Rs1 {_op_symbol(opcode)} Rs2", "control": f"ALUOp={opcode}, ALUSrc=0"},
            {"t": "T1", "microop": "Rd <- ALU result", "control": "RegWrite=1, MemToReg=0"},
        ]
    if opcode == "MOV":
        return [
            {"t": "T0", "microop": "ALU passes Rs1 through unchanged", "control": "ALUOp=PASS"},
            {"t": "T1", "microop": "Rd <- ALU result", "control": "RegWrite=1, MemToReg=0"},
        ]
    if opcode == "ADDI":
        return [
            {"t": "T0", "microop": "ALU computes Rs1 + imm7", "control": "ALUOp=ADD, ALUSrc=1"},
            {"t": "T1", "microop": "Rd <- ALU result", "control": "RegWrite=1, MemToReg=0"},
        ]
    if opcode == "LOAD":
        return [
            {"t": "T0", "microop": "EA <- Rs1 + imm7", "control": "ALUOp=ADD, ALUSrc=1"},
            {"t": "T1", "microop": "Read Memory at EA -> MemData", "control": "MemRead=1"},
            {"t": "T2", "microop": "Rd <- MemData", "control": "RegWrite=1, MemToReg=1"},
        ]
    if opcode == "STORE":
        return [
            {"t": "T0", "microop": "EA <- Rs1 + imm7", "control": "ALUOp=ADD, ALUSrc=1"},
            {"t": "T1", "microop": "Write Rd's value to Memory at EA", "control": "MemWrite=1"},
        ]
    if opcode == "HALT":
        return [{"t": "T0", "microop": "Halt asserted - no further fetch occurs", "control": "Halt=1"}]
    raise ValueError(f"Unknown opcode: {opcode!r}")


def _op_symbol(opcode: str) -> str:
    return {"ADD": "+", "SUB": "-", "AND": "AND"}[opcode]


def alu_apply(op: str, a: int, b: int, width: int = WORD_WIDTH) -> int:
    """The actual ALU computation for control_unit_lab/living_computer/
    program_tracer to call - reuses the Arc 3 ALU's own operations rather
    than reimplementing arithmetic."""
    mask = (1 << width) - 1
    if op == "ADD":
        return (a + b) & mask
    if op == "SUB":
        return (a - b) & mask
    if op == "AND":
        return _gate_and_word(a, b, width)
    if op == "PASS":
        return a & mask
    raise ValueError(f"Unknown ALU op: {op!r}")


def _gate_and_word(a: int, b: int, width: int) -> int:
    a_bits = to_binary(a, width)
    b_bits = to_binary(b, width)
    return int("".join(str(_gate_and(int(x), int(y))) for x, y in zip(a_bits, b_bits)), 2)


# --- CPU state / simulator -------------------------------------------------


def initial_state(memory: dict[int, int], registers: dict[int, int] | None = None, pc: int = 0) -> dict[str, Any]:
    regs = {i: 0 for i in range(N_REGISTERS)}
    if registers:
        regs.update(registers)
    regs[0] = 0  # R0 is always 0, regardless of what the caller passed
    return {"pc": pc, "ir": None, "registers": regs, "memory": dict(memory), "halted": False, "cycle": 0}


def fetch(state: dict[str, Any]) -> dict[str, Any]:
    """IR <- Memory[PC]; PC <- PC + 1 - this teaching computer's fetch
    sequence, in full (no MAR - this design has no need for one)."""
    pc = state["pc"]
    word = state["memory"].get(pc, 0)
    ir_bits = to_binary(word, WORD_WIDTH)
    new_state = dict(state)
    new_state["registers"] = dict(state["registers"])
    new_state["memory"] = dict(state["memory"])
    new_state["ir"] = ir_bits
    new_state["pc"] = pc + 1
    return new_state, {"pc_before": pc, "fetched_word": word, "ir": ir_bits, "pc_after": pc + 1}


def execute_decoded(state: dict[str, Any], decoded: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    """Run the decoded instruction's full execute (+ write-back / memory
    action) phase, returning the new state and a detailed trace of every
    microoperation - used by both the step-by-step tools and the full
    program simulator, so there is exactly one execution path."""
    opcode = decoded["opcode"]
    ctrl = control_signals(opcode)
    new_state = dict(state)
    new_state["registers"] = dict(state["registers"])
    new_state["memory"] = dict(state["memory"])
    trace: dict[str, Any] = {"opcode": opcode, "control": ctrl, "microops": []}

    if opcode == "HALT":
        new_state["halted"] = True
        trace["microops"].append({"t": "T0", "action": "HALT asserted - machine stops advancing."})
        return new_state, trace

    rd, rs1 = decoded["rd"], decoded["rs1"]
    rs1_val = state["registers"][rs1]

    if opcode in ("ADD", "SUB", "AND"):
        rs2_val = state["registers"][decoded["rs2"]]
        result = alu_apply(opcode, rs1_val, rs2_val)
        new_state["registers"][rd] = result if rd != 0 else 0
        trace["microops"] = [
            {"t": "T0", "action": f"ALU: R{rs1}({rs1_val}) {_op_symbol(opcode)} R{decoded['rs2']}({rs2_val}) = {result}"},
            {"t": "T1", "action": f"R{rd} <- {result}" + ("  (R0 write ignored)" if rd == 0 else "")},
        ]
    elif opcode == "MOV":
        result = alu_apply("PASS", rs1_val, 0)
        new_state["registers"][rd] = result if rd != 0 else 0
        trace["microops"] = [
            {"t": "T0", "action": f"ALU passes R{rs1}({rs1_val}) through"},
            {"t": "T1", "action": f"R{rd} <- {result}" + ("  (R0 write ignored)" if rd == 0 else "")},
        ]
    elif opcode == "ADDI":
        imm = decoded["imm"]
        result = alu_apply("ADD", rs1_val, imm)
        new_state["registers"][rd] = result if rd != 0 else 0
        trace["microops"] = [
            {"t": "T0", "action": f"ALU: R{rs1}({rs1_val}) + imm({imm}) = {result}"},
            {"t": "T1", "action": f"R{rd} <- {result}" + ("  (R0 write ignored)" if rd == 0 else "")},
        ]
    elif opcode == "LOAD":
        imm = decoded["imm"]
        ea = effective_address(rs1_val, imm)
        mem_val = state["memory"].get(ea, 0)
        new_state["registers"][rd] = mem_val if rd != 0 else 0
        trace["microops"] = [
            {"t": "T0", "action": f"EA <- R{rs1}({rs1_val}) + imm({imm}) = {ea}"},
            {"t": "T1", "action": f"Read Memory[{ea}] = {mem_val}"},
            {"t": "T2", "action": f"R{rd} <- {mem_val}" + ("  (R0 write ignored)" if rd == 0 else "")},
        ]
        trace["effective_address"] = ea
    elif opcode == "STORE":
        imm = decoded["imm"]
        ea = effective_address(rs1_val, imm)
        store_val = state["registers"][rd]
        new_state["memory"][ea] = store_val
        trace["microops"] = [
            {"t": "T0", "action": f"EA <- R{rs1}({rs1_val}) + imm({imm}) = {ea}"},
            {"t": "T1", "action": f"Memory[{ea}] <- R{rd}({store_val})"},
        ]
        trace["effective_address"] = ea
    else:
        raise ValueError(f"Unknown opcode: {opcode}")

    return new_state, trace


def step(state: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    """One complete instruction cycle: fetch -> decode -> execute (+
    write-back/memory action) -> updated state. Returns (new_state,
    full_trace) where full_trace always has the same shape regardless of
    opcode, so every visualization can rely on it."""
    if state.get("halted"):
        return state, {"halted_already": True}
    fetched_state, fetch_trace = fetch(state)
    decoded = decode(fetched_state["ir"])
    new_state, exec_trace = execute_decoded(fetched_state, decoded)
    new_state["cycle"] = state["cycle"] + 1
    return new_state, {
        "cycle": new_state["cycle"],
        "fetch": fetch_trace,
        "decoded": decoded,
        "disassembly": disassemble(fetched_state["ir"]),
        "execute": exec_trace,
        "registers_before": state["registers"],
        "registers_after": new_state["registers"],
        "memory_before": state["memory"],
        "memory_after": new_state["memory"],
    }


def run_program(memory: dict[int, int], registers: dict[int, int] | None = None, pc: int = 0, max_steps: int = 50) -> dict[str, Any]:
    """Run until HALT or max_steps, returning the final state plus the
    full per-instruction trace list - the authoritative "what actually
    happened" record every test and the program tracer both read."""
    state = initial_state(memory, registers, pc)
    trace_log = []
    for _ in range(max_steps):
        if state.get("halted"):
            break
        state, step_trace = step(state)
        trace_log.append(step_trace)
    return {"final_state": state, "trace": trace_log}


# =========================================================================
# ARC 5 ISA UPGRADE (v2) - "Upgrade the Brain"
# =========================================================================
#
# WHY THIS SECTION EXISTS, STATED HONESTLY
# -----------------------------------------
# Arc 4's ISA (everything above this line) already assigns all 8 possible
# values of its 3-bit opcode field (2^3 = 8, and OPCODES already has 8
# entries). There is no unused opcode left to give to PUSH, POP, CALL,
# RETURN, JUMP, or a conditional branch - not a design oversight, a hard
# ceiling of 2^3.
#
# Arc 5's job is literally to upgrade this machine, so rather than hide
# that ceiling, this section makes hitting it - and fixing it - the
# concrete, real example behind Arc 5's own "instruction-set design
# tradeoffs" lesson. The fix: widen the opcode field from 3 bits to 4
# bits (2^4 = 16 slots), which is only possible by taking a bit away from
# somewhere else in a still-16-bit word - here, from the I-type immediate
# field (7 bits -> 6 bits, range -64..63 -> -32..31). That is a real,
# unavoidable density-vs-capability tradeoff, not a contrived one.
#
# EVERYTHING ABOVE THIS LINE (OPCODES, OPCODE_WIDTH, IMM_WIDTH, encode,
# decode, control_signals, step, run_program, ...) IS UNCHANGED. Arc 4's
# missions, components, and tests keep calling those exact names with
# their exact original behavior - v1 is not touched, retired, or
# reinterpreted by anything below. Every new v2 symbol is named with a
# `_v2` (or `_V2`) suffix specifically so it can never be confused with,
# or silently shadow, its v1 counterpart. This is "extend the same
# authoritative model," not "create a second ISA definition": both
# generations of the one teaching machine live in this one file, and any
# component or mission teaching Arc 5 content imports the `_v2` names
# from here - never hand-computes instruction bits itself.
#
#   THE UPGRADED TEACHING ISA (v2), IN FULL
#   ----------------------------------------
#   Word size:          16 bits (unchanged - still one word per
#                        instruction, still no byte/word distinction)
#   Registers:           unchanged - R0-R7, R0 hardwired to 0
#   Opcode field:        4 bits -> 2^4 = 16 possible operations; 15 are
#                        assigned, 1 (code 15) is deliberately left
#                        unused - room to grow, on purpose, unlike v1's
#                        zero spare opcodes.
#   Register fields:     unchanged, 3 bits each
#   Immediate field:     SHRUNK from 7 bits to 6 bits (I-type only) as
#                        the direct, honest cost of the wider opcode ->
#                        range -32..31 (was -64..63 in v1). This is
#                        stated to learners explicitly, not hidden.
#   New fields:
#     addr12 (12 bits, unsigned 0-4095)  - absolute target address,
#                        used by CALL and JUMP.
#     offset12 (12 bits, signed two's complement, -2048..2047) - a
#                        PC-RELATIVE displacement, used only by BEQ.
#   New CPU state:
#     sp          - the stack pointer; a dedicated piece of CPU state,
#                    NOT one of R0-R7 (so stack bookkeeping never
#                    competes with the general register file for space).
#     sp_initial  - SP's starting value, defining "nothing has been
#                    pushed yet" for underflow detection.
#     stack_limit - the lowest address the stack is allowed to occupy;
#                    a PUSH that would take SP below this is flagged as
#                    stack exhaustion (the stack colliding with other
#                    memory), not silently prevented - this machine has
#                    no hardware guard rail against it, and that is the
#                    point being taught.
#     zero_flag   - 1 if the most recent CMP (or ALU op that sets it)
#                    produced a zero result, 0 otherwise. This teaching
#                    computer implements exactly ONE condition flag,
#                    on purpose, to keep the branch mechanism simple and
#                    complete rather than partially covering all four
#                    classic flags (Zero/Negative/Carry/Overflow) - the
#                    other three are named and explained conceptually in
#                    Arc 5's own content, but only Zero is wired into an
#                    actual instruction here.
#
#   INSTRUCTION FORMATS (all still exactly 16 bits)
#   --------------------------------------------------
#   R-type   opcode(4) | Rd(3)  | Rs1(3) | Rs2(3) | unused(3)
#   I-type   opcode(4) | Rd(3)  | Rs1(3) | imm6(6)
#   S-type   opcode(4) | reg(3) | unused(9)                  (PUSH/POP)
#   J-type   opcode(4) | addr12(12)                          (CALL/JUMP)
#   B-type   opcode(4) | offset12(12, signed)                (BEQ)
#   special  opcode(4) | unused(12)                          (HALT/RET)
#
#   OPCODES (v2) - codes 0-6 keep v1's exact meanings and relative order;
#   this is deliberate continuity, even though the bit layout around them
#   has shifted because the opcode field itself is now one bit wider.
#   ---------------------------------------------------------------------
#    0 ADD    R-type   Rd <- Rs1 + Rs2
#    1 SUB    R-type   Rd <- Rs1 - Rs2
#    2 AND    R-type   Rd <- Rs1 AND Rs2
#    3 MOV    R-type   Rd <- Rs1
#    4 ADDI   I-type   Rd <- Rs1 + imm6
#    5 LOAD   I-type   Rd <- Memory[Rs1 + imm6]
#    6 STORE  I-type   Memory[Rs1 + imm6] <- Rd
#    7 HALT   special  the machine stops advancing
#    8 PUSH   S-type   SP <- SP-1 ; Memory[SP] <- reg
#    9 POP    S-type   reg <- Memory[SP] ; SP <- SP+1
#   10 CALL   J-type   SP <- SP-1 ; Memory[SP] <- return address (the
#                       address of the instruction AFTER this CALL) ;
#                       PC <- addr12
#   11 RET    special  PC <- Memory[SP] ; SP <- SP+1  (pops exactly what
#                       CALL pushed - the same stack mechanism, reused)
#   12 JUMP   J-type   PC <- addr12, unconditionally
#   13 BEQ    B-type   if zero_flag: PC <- PC_after_fetch + offset12,
#                       else PC continues sequentially. PC-relative, so
#                       moving the branch+target pair together in memory
#                       never changes its meaning.
#   14 CMP    R-type-shaped (Rd ignored, must be 0) - computes
#                       Rs1 - Rs2, sets zero_flag from the result, writes
#                       no register. Exists specifically so BEQ has
#                       something to test - "compare, then branch" is
#                       this teaching computer's only conditional-branch
#                       idiom, deliberately, rather than folding
#                       comparison into every ALU op.
#   15 (unused)         Deliberately reserved - this machine still has
#                       one spare opcode after the Arc 5 upgrade, unlike
#                       v1's zero.
#
#   STACK CONVENTION
#   ------------------
#   The stack grows DOWNWARD: PUSH decrements SP first, then writes;
#   POP reads first, then increments SP. SP always names the address of
#   the most-recently-pushed, not-yet-popped word (or, on an empty
#   stack, SP == sp_initial, one past where the first push will land).
# =========================================================================

OPCODE_WIDTH_V2 = 4
IMM_WIDTH_V2 = 6
ADDR_WIDTH_V2 = 12
OFFSET_WIDTH_V2 = 12
N_OPCODES_V2 = 16

OPCODES_V2: tuple[str, ...] = (
    "ADD", "SUB", "AND", "MOV", "ADDI", "LOAD", "STORE", "HALT",
    "PUSH", "POP", "CALL", "RET", "JUMP", "BEQ", "CMP",
)
OPCODE_TO_CODE_V2: dict[str, int] = {name: i for i, name in enumerate(OPCODES_V2)}
R_TYPE_OPS_V2 = {"ADD", "SUB", "AND", "MOV", "CMP"}
I_TYPE_OPS_V2 = {"ADDI", "LOAD", "STORE"}
S_TYPE_OPS_V2 = {"PUSH", "POP"}
J_TYPE_OPS_V2 = {"CALL", "JUMP"}
B_TYPE_OPS_V2 = {"BEQ"}
SPECIAL_OPS_V2 = {"HALT", "RET"}


def imm_range_v2() -> tuple[int, int]:
    return -(1 << (IMM_WIDTH_V2 - 1)), (1 << (IMM_WIDTH_V2 - 1)) - 1


def offset_range_v2() -> tuple[int, int]:
    return -(1 << (OFFSET_WIDTH_V2 - 1)), (1 << (OFFSET_WIDTH_V2 - 1)) - 1


def addr_range_v2() -> tuple[int, int]:
    return 0, (1 << ADDR_WIDTH_V2) - 1


def _imm6_to_bits(value: int) -> str:
    return to_binary(value & ((1 << IMM_WIDTH_V2) - 1), IMM_WIDTH_V2)


def _offset12_to_bits(value: int) -> str:
    return to_binary(value & ((1 << OFFSET_WIDTH_V2) - 1), OFFSET_WIDTH_V2)


def _addr12_to_bits(value: int) -> str:
    return to_binary(value & ((1 << ADDR_WIDTH_V2) - 1), ADDR_WIDTH_V2)


# --- Encoding (v2) -------------------------------------------------------


def encode_v2(opcode: str, rd: int = 0, rs1: int = 0, rs2: int = 0, imm: int = 0,
              reg: int = 0, addr: int = 0, offset: int = 0) -> str:
    """v2 counterpart of encode() - callers should only pass the field(s)
    that opcode's format actually uses."""
    if opcode not in OPCODE_TO_CODE_V2:
        raise ValueError(f"Unknown v2 opcode: {opcode!r}")
    op_bits = to_binary(OPCODE_TO_CODE_V2[opcode], OPCODE_WIDTH_V2)
    if opcode in SPECIAL_OPS_V2:
        return op_bits + "0" * (WORD_WIDTH - OPCODE_WIDTH_V2)
    if opcode in R_TYPE_OPS_V2:
        rd_use = rd if opcode != "CMP" else 0
        return (op_bits + to_binary(rd_use, REG_WIDTH) + to_binary(rs1, REG_WIDTH)
                + to_binary(rs2, REG_WIDTH) + "0" * 3)
    if opcode in I_TYPE_OPS_V2:
        return op_bits + to_binary(rd, REG_WIDTH) + to_binary(rs1, REG_WIDTH) + _imm6_to_bits(imm)
    if opcode in S_TYPE_OPS_V2:
        return op_bits + to_binary(reg, REG_WIDTH) + "0" * 9
    if opcode in J_TYPE_OPS_V2:
        return op_bits + _addr12_to_bits(addr)
    if opcode in B_TYPE_OPS_V2:
        return op_bits + _offset12_to_bits(offset)
    raise ValueError(f"Unhandled v2 opcode format: {opcode!r}")


def decode_v2(bits: str) -> dict[str, Any]:
    """v2 counterpart of decode()."""
    if len(bits) != WORD_WIDTH or any(b not in "01" for b in bits):
        raise ValueError(f"Instruction must be exactly {WORD_WIDTH} bits of 0/1, got {bits!r}")
    op_bits = bits[0:OPCODE_WIDTH_V2]
    opcode_index = int(op_bits, 2)
    if opcode_index >= len(OPCODES_V2):
        raise ValueError(f"No v2 opcode assigned to code {opcode_index} ({op_bits})")
    opcode = OPCODES_V2[opcode_index]
    result: dict[str, Any] = {"opcode": opcode, "opcode_bits": op_bits, "raw_bits": bits}

    if opcode in SPECIAL_OPS_V2:
        result["format"] = "special"
        return result

    rest = bits[OPCODE_WIDTH_V2:]
    if opcode in R_TYPE_OPS_V2:
        rd_bits, rs1_bits, rs2_bits = rest[0:3], rest[3:6], rest[6:9]
        result.update({
            "format": "R-type", "rd_bits": rd_bits, "rs1_bits": rs1_bits, "rs2_bits": rs2_bits,
            "rd": int(rd_bits, 2), "rs1": int(rs1_bits, 2), "rs2": int(rs2_bits, 2),
        })
    elif opcode in I_TYPE_OPS_V2:
        rd_bits, rs1_bits, imm_bits = rest[0:3], rest[3:6], rest[6:12]
        result.update({
            "format": "I-type", "rd_bits": rd_bits, "rs1_bits": rs1_bits, "imm_bits": imm_bits,
            "rd": int(rd_bits, 2), "rs1": int(rs1_bits, 2),
            "imm": twos_complement_to_signed_int(imm_bits),
        })
    elif opcode in S_TYPE_OPS_V2:
        reg_bits = rest[0:3]
        result.update({"format": "S-type", "reg_bits": reg_bits, "reg": int(reg_bits, 2)})
    elif opcode in J_TYPE_OPS_V2:
        addr_bits = rest[0:12]
        result.update({"format": "J-type", "addr_bits": addr_bits, "addr": int(addr_bits, 2)})
    elif opcode in B_TYPE_OPS_V2:
        offset_bits = rest[0:12]
        result.update({
            "format": "B-type", "offset_bits": offset_bits,
            "offset": twos_complement_to_signed_int(offset_bits),
        })
    else:
        raise ValueError(f"Unhandled v2 opcode format: {opcode!r}")
    return result


# --- Assembly-language disassembly / assembly (v2) ------------------------


def disassemble_v2(bits: str) -> str:
    d = decode_v2(bits)
    op = d["opcode"]
    if op == "HALT":
        return "HALT"
    if op == "RET":
        return "RET"
    if op == "MOV":
        return f"MOV R{d['rd']}, R{d['rs1']}"
    if op in ("ADD", "SUB", "AND"):
        return f"{op} R{d['rd']}, R{d['rs1']}, R{d['rs2']}"
    if op == "CMP":
        return f"CMP R{d['rs1']}, R{d['rs2']}"
    if op == "ADDI":
        return f"ADDI R{d['rd']}, R{d['rs1']}, #{d['imm']}"
    if op == "LOAD":
        return f"LOAD R{d['rd']}, [{_mem_operand_text(d['rs1'], d['imm'])}]"
    if op == "STORE":
        return f"STORE R{d['rd']}, [{_mem_operand_text(d['rs1'], d['imm'])}]"
    if op == "PUSH":
        return f"PUSH R{d['reg']}"
    if op == "POP":
        return f"POP R{d['reg']}"
    if op == "CALL":
        return f"CALL {d['addr']}"
    if op == "JUMP":
        return f"JUMP {d['addr']}"
    if op == "BEQ":
        return f"BEQ #{d['offset']}" if d["offset"] < 0 else f"BEQ #+{d['offset']}"
    raise ValueError(f"Unhandled v2 opcode in disassemble_v2: {op}")


def assemble_v2(text: str) -> str:
    text = text.strip()
    parts = text.replace(",", " ").split()
    if not parts:
        raise ValueError("Empty instruction text")
    op = parts[0].upper()
    if op in ("HALT", "RET"):
        return encode_v2(op)
    if op == "MOV":
        return encode_v2("MOV", rd=_reg(parts[1]), rs1=_reg(parts[2]))
    if op in ("ADD", "SUB", "AND"):
        return encode_v2(op, rd=_reg(parts[1]), rs1=_reg(parts[2]), rs2=_reg(parts[3]))
    if op == "CMP":
        return encode_v2("CMP", rs1=_reg(parts[1]), rs2=_reg(parts[2]))
    if op == "ADDI":
        return encode_v2("ADDI", rd=_reg(parts[1]), rs1=_reg(parts[2]), imm=int(parts[3].lstrip("#")))
    if op in ("LOAD", "STORE"):
        rs1, imm = _parse_mem_operand(parts[2])
        return encode_v2(op, rd=_reg(parts[1]), rs1=rs1, imm=imm)
    if op in ("PUSH", "POP"):
        return encode_v2(op, reg=_reg(parts[1]))
    if op in ("CALL", "JUMP"):
        return encode_v2(op, addr=int(parts[1]))
    if op == "BEQ":
        return encode_v2("BEQ", offset=int(parts[1].lstrip("#").lstrip("+")))
    raise ValueError(f"Unknown v2 mnemonic: {op!r}")


# --- Control signals / microoperations (v2) -------------------------------


def control_signals_v2(opcode: str) -> dict[str, Any]:
    """Every control signal the v2 ISA needs, generated purely from the
    opcode - same "opcode alone decides control" principle as v1, extended
    with the signals PUSH/POP/CALL/RET/JUMP/BEQ/CMP actually need."""
    base: dict[str, Any] = {
        "RegWrite": 0, "ALUSrc": 0, "ALUOp": "-", "MemRead": 0, "MemWrite": 0, "MemToReg": 0,
        "SPUpdate": "none", "StackRead": 0, "StackWrite": 0, "PCSrc": "next",
        "ZeroFlagWrite": 0, "Halt": 0,
    }
    if opcode in ("ADD", "SUB", "AND"):
        base.update(RegWrite=1, ALUOp=opcode)
    elif opcode == "MOV":
        base.update(RegWrite=1, ALUOp="PASS")
    elif opcode == "ADDI":
        base.update(RegWrite=1, ALUSrc=1, ALUOp="ADD")
    elif opcode == "LOAD":
        base.update(RegWrite=1, ALUSrc=1, ALUOp="ADD", MemRead=1, MemToReg=1)
    elif opcode == "STORE":
        base.update(ALUSrc=1, ALUOp="ADD", MemWrite=1)
    elif opcode == "HALT":
        base.update(Halt=1)
    elif opcode == "PUSH":
        base.update(StackWrite=1, SPUpdate="-1")
    elif opcode == "POP":
        base.update(RegWrite=1, StackRead=1, SPUpdate="+1")
    elif opcode == "CALL":
        base.update(StackWrite=1, SPUpdate="-1", PCSrc="target")
    elif opcode == "RET":
        base.update(StackRead=1, SPUpdate="+1", PCSrc="target")
    elif opcode == "JUMP":
        base.update(PCSrc="target")
    elif opcode == "BEQ":
        base.update(PCSrc="cond")
    elif opcode == "CMP":
        base.update(ALUOp="SUB", ZeroFlagWrite=1)
    else:
        raise ValueError(f"Unknown v2 opcode: {opcode!r}")
    return base


def microop_sequence_v2(opcode: str) -> list[dict[str, str]]:
    if opcode in ("ADD", "SUB", "AND"):
        return [
            {"t": "T0", "microop": f"ALU computes Rs1 {_op_symbol(opcode)} Rs2", "control": f"ALUOp={opcode}, ALUSrc=0"},
            {"t": "T1", "microop": "Rd <- ALU result", "control": "RegWrite=1, MemToReg=0"},
        ]
    if opcode == "MOV":
        return [
            {"t": "T0", "microop": "ALU passes Rs1 through unchanged", "control": "ALUOp=PASS"},
            {"t": "T1", "microop": "Rd <- ALU result", "control": "RegWrite=1, MemToReg=0"},
        ]
    if opcode == "ADDI":
        return [
            {"t": "T0", "microop": "ALU computes Rs1 + imm6", "control": "ALUOp=ADD, ALUSrc=1"},
            {"t": "T1", "microop": "Rd <- ALU result", "control": "RegWrite=1, MemToReg=0"},
        ]
    if opcode == "LOAD":
        return [
            {"t": "T0", "microop": "EA <- Rs1 + imm6", "control": "ALUOp=ADD, ALUSrc=1"},
            {"t": "T1", "microop": "Read Memory at EA -> MemData", "control": "MemRead=1"},
            {"t": "T2", "microop": "Rd <- MemData", "control": "RegWrite=1, MemToReg=1"},
        ]
    if opcode == "STORE":
        return [
            {"t": "T0", "microop": "EA <- Rs1 + imm6", "control": "ALUOp=ADD, ALUSrc=1"},
            {"t": "T1", "microop": "Write Rd's value to Memory at EA", "control": "MemWrite=1"},
        ]
    if opcode == "HALT":
        return [{"t": "T0", "microop": "Halt asserted - no further fetch occurs", "control": "Halt=1"}]
    if opcode == "PUSH":
        return [
            {"t": "T0", "microop": "SP <- SP - 1", "control": "SPUpdate=-1"},
            {"t": "T1", "microop": "Memory[SP] <- reg", "control": "StackWrite=1"},
        ]
    if opcode == "POP":
        return [
            {"t": "T0", "microop": "reg <- Memory[SP]", "control": "StackRead=1"},
            {"t": "T1", "microop": "SP <- SP + 1", "control": "SPUpdate=+1"},
        ]
    if opcode == "CALL":
        return [
            {"t": "T0", "microop": "SP <- SP - 1", "control": "SPUpdate=-1"},
            {"t": "T1", "microop": "Memory[SP] <- return address (PC after this CALL)", "control": "StackWrite=1"},
            {"t": "T2", "microop": "PC <- addr12 (the called procedure)", "control": "PCSrc=target"},
        ]
    if opcode == "RET":
        return [
            {"t": "T0", "microop": "PC <- Memory[SP] (the saved return address)", "control": "StackRead=1, PCSrc=target"},
            {"t": "T1", "microop": "SP <- SP + 1", "control": "SPUpdate=+1"},
        ]
    if opcode == "JUMP":
        return [{"t": "T0", "microop": "PC <- addr12, unconditionally", "control": "PCSrc=target"}]
    if opcode == "BEQ":
        return [{"t": "T0", "microop": "if zero_flag: PC <- PC(after fetch) + offset12; else PC continues sequentially", "control": "PCSrc=cond"}]
    if opcode == "CMP":
        return [{"t": "T0", "microop": "zero_flag <- (Rs1 - Rs2 == 0); no register written", "control": "ALUOp=SUB, ZeroFlagWrite=1"}]
    raise ValueError(f"Unknown v2 opcode: {opcode!r}")


# --- CPU state / simulator (v2) -------------------------------------------


def initial_state_v2(memory: dict[int, int], registers: dict[int, int] | None = None, pc: int = 0,
                      sp: int = 999, stack_limit: int = 900) -> dict[str, Any]:
    """v2 counterpart of initial_state(), adding sp/sp_initial/stack_limit/
    zero_flag. Defaults (sp=999, stack_limit=900) match the worked examples
    used throughout Arc 5's own mission content."""
    regs = {i: 0 for i in range(N_REGISTERS)}
    if registers:
        regs.update(registers)
    regs[0] = 0
    return {
        "pc": pc, "ir": None, "registers": regs, "memory": dict(memory), "halted": False, "cycle": 0,
        "sp": sp, "sp_initial": sp, "stack_limit": stack_limit, "zero_flag": 0,
    }


def execute_decoded_v2(state: dict[str, Any], decoded: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    """v2 counterpart of execute_decoded() - handles all 15 assigned v2
    opcodes, including stack/PC/flag effects the v1 ISA never needed.
    Underflow/exhaustion are NOT silently prevented: the memory access
    still happens (mirroring real hardware with no such guard) and is
    only FLAGGED in the trace for the diagnosis/teaching layer to surface."""
    opcode = decoded["opcode"]
    ctrl = control_signals_v2(opcode)
    new_state = dict(state)
    new_state["registers"] = dict(state["registers"])
    new_state["memory"] = dict(state["memory"])
    trace: dict[str, Any] = {"opcode": opcode, "control": ctrl, "microops": [], "pc_after_fetch": state["pc"]}

    if opcode == "HALT":
        new_state["halted"] = True
        trace["microops"].append({"t": "T0", "action": "HALT asserted - machine stops advancing."})
        return new_state, trace

    if opcode in ("ADD", "SUB", "AND"):
        rd, rs1, rs2 = decoded["rd"], decoded["rs1"], decoded["rs2"]
        rs1_val, rs2_val = state["registers"][rs1], state["registers"][rs2]
        result = alu_apply(opcode, rs1_val, rs2_val)
        new_state["registers"][rd] = result if rd != 0 else 0
        trace["microops"] = [
            {"t": "T0", "action": f"ALU: R{rs1}({rs1_val}) {_op_symbol(opcode)} R{rs2}({rs2_val}) = {result}"},
            {"t": "T1", "action": f"R{rd} <- {result}" + ("  (R0 write ignored)" if rd == 0 else "")},
        ]
    elif opcode == "MOV":
        rd, rs1 = decoded["rd"], decoded["rs1"]
        rs1_val = state["registers"][rs1]
        new_state["registers"][rd] = rs1_val if rd != 0 else 0
        trace["microops"] = [
            {"t": "T0", "action": f"ALU passes R{rs1}({rs1_val}) through"},
            {"t": "T1", "action": f"R{rd} <- {rs1_val}" + ("  (R0 write ignored)" if rd == 0 else "")},
        ]
    elif opcode == "CMP":
        rs1, rs2 = decoded["rs1"], decoded["rs2"]
        rs1_val, rs2_val = state["registers"][rs1], state["registers"][rs2]
        result = alu_apply("SUB", rs1_val, rs2_val)
        new_state["zero_flag"] = 1 if result == 0 else 0
        trace["microops"] = [
            {"t": "T0", "action": f"R{rs1}({rs1_val}) - R{rs2}({rs2_val}) = {result} -> zero_flag={new_state['zero_flag']}"},
        ]
    elif opcode == "ADDI":
        rd, rs1, imm = decoded["rd"], decoded["rs1"], decoded["imm"]
        rs1_val = state["registers"][rs1]
        result = alu_apply("ADD", rs1_val, imm)
        new_state["registers"][rd] = result if rd != 0 else 0
        trace["microops"] = [
            {"t": "T0", "action": f"ALU: R{rs1}({rs1_val}) + imm({imm}) = {result}"},
            {"t": "T1", "action": f"R{rd} <- {result}" + ("  (R0 write ignored)" if rd == 0 else "")},
        ]
    elif opcode == "LOAD":
        rd, rs1, imm = decoded["rd"], decoded["rs1"], decoded["imm"]
        rs1_val = state["registers"][rs1]
        ea = effective_address(rs1_val, imm)
        mem_val = state["memory"].get(ea, 0)
        new_state["registers"][rd] = mem_val if rd != 0 else 0
        trace["microops"] = [
            {"t": "T0", "action": f"EA <- R{rs1}({rs1_val}) + imm({imm}) = {ea}"},
            {"t": "T1", "action": f"Read Memory[{ea}] = {mem_val}"},
            {"t": "T2", "action": f"R{rd} <- {mem_val}" + ("  (R0 write ignored)" if rd == 0 else "")},
        ]
        trace["effective_address"] = ea
    elif opcode == "STORE":
        rd, rs1, imm = decoded["rd"], decoded["rs1"], decoded["imm"]
        rs1_val = state["registers"][rs1]
        ea = effective_address(rs1_val, imm)
        store_val = state["registers"][rd]
        new_state["memory"][ea] = store_val
        trace["microops"] = [
            {"t": "T0", "action": f"EA <- R{rs1}({rs1_val}) + imm({imm}) = {ea}"},
            {"t": "T1", "action": f"Memory[{ea}] <- R{rd}({store_val})"},
        ]
        trace["effective_address"] = ea
    elif opcode == "PUSH":
        reg = decoded["reg"]
        val = state["registers"][reg]
        new_sp = state["sp"] - 1
        new_state["sp"] = new_sp
        new_state["memory"][new_sp] = val
        exhausted = new_sp < state["stack_limit"]
        trace["exhausted"] = exhausted
        trace["microops"] = [
            {"t": "T0", "action": f"SP <- SP({state['sp']}) - 1 = {new_sp}"},
            {"t": "T1", "action": f"Memory[{new_sp}] <- R{reg}({val})" + ("  ** STACK EXHAUSTION: below stack_limit **" if exhausted else "")},
        ]
    elif opcode == "POP":
        reg = decoded["reg"]
        underflow = state["sp"] >= state["sp_initial"]
        val = state["memory"].get(state["sp"], 0)
        new_sp = state["sp"] + 1
        new_state["registers"][reg] = val if reg != 0 else 0
        new_state["sp"] = new_sp
        trace["underflow"] = underflow
        trace["microops"] = [
            {"t": "T0", "action": f"R{reg} <- Memory[{state['sp']}] = {val}" + ("  ** STACK UNDERFLOW: nothing was pushed **" if underflow else "")},
            {"t": "T1", "action": f"SP <- SP({state['sp']}) + 1 = {new_sp}"},
        ]
    elif opcode == "CALL":
        ret_addr = trace["pc_after_fetch"]
        new_sp = state["sp"] - 1
        new_state["sp"] = new_sp
        new_state["memory"][new_sp] = ret_addr
        new_state["pc"] = decoded["addr"]
        exhausted = new_sp < state["stack_limit"]
        trace["exhausted"] = exhausted
        trace["microops"] = [
            {"t": "T0", "action": f"SP <- SP({state['sp']}) - 1 = {new_sp}"},
            {"t": "T1", "action": f"Memory[{new_sp}] <- return address {ret_addr}" + ("  ** STACK EXHAUSTION **" if exhausted else "")},
            {"t": "T2", "action": f"PC <- {decoded['addr']} (call target)"},
        ]
    elif opcode == "RET":
        underflow = state["sp"] >= state["sp_initial"]
        ret_addr = state["memory"].get(state["sp"], 0)
        new_sp = state["sp"] + 1
        new_state["pc"] = ret_addr
        new_state["sp"] = new_sp
        trace["underflow"] = underflow
        trace["microops"] = [
            {"t": "T0", "action": f"PC <- Memory[{state['sp']}] = {ret_addr}" + ("  ** STACK UNDERFLOW **" if underflow else "")},
            {"t": "T1", "action": f"SP <- SP({state['sp']}) + 1 = {new_sp}"},
        ]
    elif opcode == "JUMP":
        new_state["pc"] = decoded["addr"]
        trace["microops"] = [{"t": "T0", "action": f"PC <- {decoded['addr']}, unconditionally"}]
    elif opcode == "BEQ":
        taken = bool(state["zero_flag"])
        if taken:
            new_state["pc"] = trace["pc_after_fetch"] + decoded["offset"]
        trace["branch_taken"] = taken
        trace["microops"] = [{
            "t": "T0",
            "action": (f"zero_flag=1 -> PC <- {trace['pc_after_fetch']} + ({decoded['offset']}) = {new_state['pc']}"
                       if taken else f"zero_flag=0 -> branch NOT taken, PC continues at {trace['pc_after_fetch']}"),
        }]
    else:
        raise ValueError(f"Unknown v2 opcode: {opcode}")

    return new_state, trace


def fetch_v2(state: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    """v2 fetch is identical in mechanism to v1's fetch() (IR <- Memory[PC];
    PC <- PC+1) and v1's fetch() already copies whatever extra state keys
    (sp, zero_flag, ...) are present, so it is reused directly rather than
    duplicated."""
    return fetch(state)


def step_v2(state: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    if state.get("halted"):
        return state, {"halted_already": True}
    fetched_state, fetch_trace = fetch_v2(state)
    decoded = decode_v2(fetched_state["ir"])
    new_state, exec_trace = execute_decoded_v2(fetched_state, decoded)
    new_state["cycle"] = state["cycle"] + 1
    return new_state, {
        "cycle": new_state["cycle"],
        "fetch": fetch_trace,
        "decoded": decoded,
        "disassembly": disassemble_v2(fetched_state["ir"]),
        "execute": exec_trace,
        "registers_before": state["registers"],
        "registers_after": new_state["registers"],
        "memory_before": state["memory"],
        "memory_after": new_state["memory"],
        "sp_before": state["sp"],
        "sp_after": new_state["sp"],
        "zero_flag_before": state["zero_flag"],
        "zero_flag_after": new_state["zero_flag"],
    }


def run_program_v2(memory: dict[int, int], registers: dict[int, int] | None = None, pc: int = 0,
                    sp: int = 999, stack_limit: int = 900, max_steps: int = 100) -> dict[str, Any]:
    state = initial_state_v2(memory, registers, pc, sp, stack_limit)
    trace_log = []
    for _ in range(max_steps):
        if state.get("halted"):
            break
        state, step_trace = step_v2(state)
        trace_log.append(step_trace)
    return {"final_state": state, "trace": trace_log}
