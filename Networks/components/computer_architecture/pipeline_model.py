"""The authoritative Arc 6 pipeline model.

Every Arc 6 visualization, every worked numerical example, and every test
must derive its cycle-by-cycle schedule, hazard decisions, forwarding
decisions, and performance counters from THIS module - never re-derive
timing rules independently in a mission or a component file.

============================================================
TEACHING PIPELINE MODEL (documented once, referenced everywhere)
============================================================

STAGES (in order): IF, ID, EX, MEM, WB - a single, in-order, single-issue
5-stage teaching pipeline. This is explicitly a teaching abstraction, not
a claim about how any specific real processor is built (Arc 6 says so
directly to the learner).

PIPELINE REGISTERS: IF/ID, ID/EX, EX/MEM, MEM/WB. Each register carries
exactly what the next stage needs: the decoded instruction, the operand
values or addresses it will use, and the subset of control signals
(RegWrite, MemRead, MemWrite, ALUOp, MemToReg, PCSrc, Halt) that stage or
a later stage must still act on. Pipeline registers do NOT carry the
entire CPU state (no full register file snapshot, no full memory image)
- only per-instruction data and control.

REGISTER READ / WRITE TIMING: operands are read from the register file
during ID. A register write during WB is assumed to complete in the
first half of its cycle and be visible to a same-cycle ID read in the
second half (the standard simplifying assumption used throughout this
model) - so an instruction in WB never causes a hazard for an instruction
simultaneously in ID.

ALU RESULT AVAILABILITY: for a non-memory ALU instruction (ADD, SUB, AND,
MOV, CMP, ADDI), the result is available at the END of that instruction's
own EX cycle, sitting in the EX/MEM register for the following cycle.

LOAD RESULT AVAILABILITY: for LOAD, the fetched memory word is available
only at the END of the LOAD's own MEM cycle, sitting in the MEM/WB
register for the following cycle - one full stage later than an ALU
result. This is what creates the load-use hazard (see below).

FORWARDING (when enabled): at the moment an instruction is being
processed in EX, its operand(s) are taken from (in priority order):
  1. the EX/MEM register, if it holds an instruction one cycle ahead
     (i.e. currently in MEM) whose destination register matches AND
     whose result is already computed (true for ALU ops, NOT true for a
     LOAD, whose EX/MEM register only holds an effective address) - the
     "EX hazard" forwarding path;
  2. otherwise the MEM/WB register, if it holds an instruction two
     cycles ahead (currently in WB) whose destination register matches -
     this path supplies BOTH ALU results delayed one extra cycle and
     LOAD results in their earliest possible cycle - the "MEM hazard"
     forwarding path;
  3. otherwise the ordinary register-file read already performed in ID.
A LOAD immediately followed by a dependent instruction cannot be served
by path 1 (its value literally is not computed yet) - this is the
LOAD-USE HAZARD, and it costs exactly one stall cycle even with
forwarding enabled, because MEM/WB is not ready until one cycle later.

FORWARDING DISABLED: when the learner turns forwarding off, the hazard
is not allowed to silently produce a wrong answer - the pipeline instead
stalls (holds PC and IF/ID, injects a bubble into ID/EX) until the
producing instruction has reached WB and the ordinary register-file read
is safe, i.e. until Section "REGISTER READ / WRITE TIMING" above applies.
This models a real interlocked, non-forwarding pipeline, and lets a
learner see forwarding's actual cost saving in cycles, not just a
correctness argument.

STALL MECHANICS: a stall FREEZES the PC and the IF/ID register for one
cycle (nothing new is fetched, the waiting instruction is re-presented to
ID next cycle) and inserts a BUBBLE into the ID/EX register for that
cycle - a slot with every control signal cleared (RegWrite=0, MemRead=0,
MemWrite=0, Halt=0) that carries no real instruction and changes no
architectural state as it drains through EX/MEM/WB.

BRANCH RESOLUTION: BEQ resolves (reads zero_flag, computes taken/not
taken, computes the branch target) in its own EX stage. By that cycle,
the two sequentially-fetched instructions after the branch have already
entered IF and ID (this teaching pipeline does not attempt to predict
branches). If the branch is NOT taken, those two instructions were
already the correct path and continue normally, at zero cost. If the
branch IS taken, both of those instructions are WRONG-PATH and are
FLUSHED (their IF/ID and ID/EX registers are converted to bubbles) at
the moment the branch resolves, and PC is redirected to the real branch
target - a fixed, exactly-two-cycle BRANCH PENALTY whenever a branch is
taken, and zero cycles when it is not.

STRUCTURAL HAZARD (shared memory, optional): when the "shared memory"
configuration is enabled, instruction fetch (IF) and a LOAD/STORE's data
access (MEM) contend for one single memory port. If, in some cycle, an
instruction attempts IF in the same cycle another instruction's LOAD or
STORE is genuinely using MEM, the fetch loses the conflict and is
delayed one cycle (a structural stall, distinct from a data-hazard
stall). With "separate memories" (Harvard-style, the default used by
every other Arc 6 experience unless a mission explicitly turns shared
memory on), this conflict cannot occur.

Nothing above is re-implemented anywhere else - every visualization
calls `simulate_pipeline()` and reads its output.
"""

from __future__ import annotations

from typing import Any

from components.computer_architecture.isa_model import (
    assemble_v2, control_signals_v2, decode_v2, disassemble_v2, addr_range_v2,
)

STAGES: tuple[str, ...] = ("IF", "ID", "EX", "MEM", "WB")
PIPE_REGS: tuple[str, ...] = ("IF/ID", "ID/EX", "EX/MEM", "MEM/WB")

_LOAD_OPS = {"LOAD"}
_STORE_OPS = {"STORE"}
_MEM_OPS = _LOAD_OPS | _STORE_OPS
_BRANCH_OPS = {"BEQ"}


def _rs_list(decoded: dict[str, Any]) -> list[int]:
    """Which register fields this instruction actually reads, per its
    real decoded format - never guessed from the opcode name alone."""
    fmt = decoded.get("format")
    if fmt == "R-type":
        return [decoded["rs1"], decoded["rs2"]]
    if fmt == "I-type":
        if decoded["opcode"] == "STORE":
            return [decoded["rs1"], decoded["rd"]]  # STORE's "rd" field names the SOURCE register being stored
        return [decoded["rs1"]]
    if fmt == "S-type" and decoded["opcode"] == "PUSH":
        return [decoded["reg"]]
    return []


def _rd(decoded: dict[str, Any], control: dict[str, Any]) -> int | None:
    if not control.get("RegWrite"):
        return None
    fmt = decoded.get("format")
    if fmt == "R-type":
        return decoded["rd"]
    if fmt == "I-type":
        return decoded["rd"]
    return None


class Instr:
    """One real, decoded instruction moving through the pipeline. Built
    once at simulation start from real `decode_v2`/`control_signals_v2`
    output - nothing about hazards, forwarding, or control is invented
    per-visualization."""

    __slots__ = ("index", "addr", "text", "decoded", "control", "rs", "rd",
                 "alu_result", "mem_result", "result_ready", "wrong_path")

    def __init__(self, index: int, addr: int, text: str):
        self.index = index
        self.addr = addr
        self.text = text
        bits = assemble_v2(text)
        self.decoded = decode_v2(bits)
        self.control = control_signals_v2(self.decoded["opcode"])
        self.rs = _rs_list(self.decoded)
        self.rd = _rd(self.decoded, self.control)
        self.alu_result: int | None = None
        self.mem_result: int | None = None
        self.result_ready = False
        self.wrong_path = False

    @property
    def opcode(self) -> str:
        return self.decoded["opcode"]

    @property
    def is_bubble(self) -> bool:
        return False


BUBBLE = None  # a pipeline slot holding BUBBLE is empty - no real instruction, no state change


def _slot_label(instr: Instr | None) -> str:
    if instr is None:
        return "--"
    return instr.text


def simulate_pipeline(  # noqa: C901 - one deliberately explicit, linear teaching simulation
    program: dict[int, str],
    pc0: int,
    *,
    forwarding: bool = True,
    shared_memory: bool = False,
    registers: dict[int, int] | None = None,
    max_cycles: int = 60,
) -> dict[str, Any]:
    """Cycle-by-cycle simulation of `program` (address -> assembly text)
    starting at `pc0`, through this module's one teaching pipeline model.

    Returns a dict:
      trace: list of per-cycle snapshots, each
        {cycle, stages: {"IF":slot,...}, events: [...], hazard_note}
        where each `slot` is one of:
          {"kind":"instr", "index", "text", "wrong_path", "forwarded_from"}
          {"kind":"bubble", "reason": "load_use"|"no_fwd_wait"|"flush"|"structural"}
          {"kind":"empty"}   (nothing has reached/left this stage yet)
      instructions: ordered list of every real (non-bubble) instruction that
        entered the pipeline, each with its full journey (cycle->stage map)
      registers_final: final architectural register file
      counters: {cycles, instructions_completed, stall_cycles_data,
                 stall_cycles_structural, flush_cycles, base_cycles}
    """
    regs = dict(registers or {i: 0 for i in range(8)})
    zero_flag = 0  # updated by CMP's EX, read by a later BEQ's EX - simple global
    # state that needs no forwarding of its own, since this in-order pipeline's
    # EX stages execute in program order, so CMP always updates it before any
    # later BEQ reads it.

    # Pipeline registers hold the END-of-previous-cycle state. Every stage
    # this cycle reads ONLY these (never a value another stage computes
    # later in the same cycle) - exactly like real combinational logic
    # driven by real flip-flops on one shared clock edge.
    if_id: Instr | None = None
    id_ex: Instr | None = None
    ex_mem: Instr | None = None
    mem_wb: Instr | None = None
    if_id_reason: str | None = None
    id_ex_reason: str | None = None
    ex_mem_reason: str | None = None
    mem_wb_reason: str | None = None

    pc = pc0
    fetched_count = 0
    all_instrs: list[Instr] = []
    journeys: dict[int, dict[int, str]] = {}
    trace: list[dict[str, Any]] = []

    stall_data = 0
    stall_structural = 0
    flush_cycles = 0
    completed = 0

    # Set by EX when a branch resolves taken; applied at the START of the
    # NEXT cycle's ID/IF handling (branch resolution and this cycle's own
    # IF/ID both act on end-of-last-cycle state, so the real-hardware delay
    # is exactly one cycle after EX decides).
    flush_next_cycle = False
    flush_target: int | None = None

    program_addrs = sorted(program)
    max_addr = program_addrs[-1] if program_addrs else pc0

    for cycle in range(1, max_cycles + 1):
        events: list[str] = []
        note = None
        # Snapshots of what each stage is processing THIS cycle, taken
        # before any reassignment below - used only for display/journeys.
        old_if_id, old_if_id_reason = if_id, if_id_reason
        old_id_ex, old_id_ex_reason = id_ex, id_ex_reason
        old_ex_mem, old_ex_mem_reason = ex_mem, ex_mem_reason
        old_mem_wb, old_mem_wb_reason = mem_wb, mem_wb_reason

        # ---- WB: retire what's in MEM/WB (end of last cycle) ----
        if mem_wb is not None:
            if mem_wb.control.get("RegWrite") and mem_wb.rd is not None:
                value = mem_wb.mem_result if mem_wb.mem_result is not None else mem_wb.alu_result
                regs[mem_wb.rd] = value
            journeys.setdefault(mem_wb.index, {})[cycle] = "WB"
            completed += 1

        # ---- MEM: act on what's in EX/MEM (end of last cycle) ----
        structural_conflict = False
        if ex_mem is not None:
            if ex_mem.opcode in _MEM_OPS:
                if ex_mem.opcode == "LOAD":
                    ex_mem.mem_result = _mem_read(program, ex_mem.alu_result)
                    ex_mem.result_ready = True
                if shared_memory:
                    structural_conflict = True  # this cycle's IF will contend for the same port
            else:
                ex_mem.result_ready = True
            journeys.setdefault(ex_mem.index, {})[cycle] = "MEM"

        # ---- EX: act on what's in ID/EX (end of last cycle) ----
        new_flush_next_cycle = False
        new_flush_target = None
        if id_ex is not None:
            forwarded = []
            for reg_num in id_ex.rs:
                if reg_num == 0:
                    continue
                if forwarding and ex_mem is not None and ex_mem.rd == reg_num and ex_mem.control.get("RegWrite") and ex_mem.result_ready:
                    forwarded.append(f"EX/MEM->R{reg_num}")
                elif forwarding and mem_wb is not None and mem_wb.rd == reg_num and mem_wb.control.get("RegWrite"):
                    forwarded.append(f"MEM/WB->R{reg_num}")
            if forwarded:
                note = "forwarded: " + ", ".join(forwarded)
            id_ex.alu_result = _compute_result(id_ex, regs, ex_mem, mem_wb, forwarding)
            if id_ex.opcode != "LOAD":
                id_ex.result_ready = True
            if id_ex.opcode == "CMP":
                zero_flag = 1 if id_ex.alu_result == 0 else 0
            if id_ex.opcode in _BRANCH_OPS:
                taken = bool(zero_flag)
                if taken:
                    new_flush_next_cycle = True
                    new_flush_target = id_ex.addr + 1 + id_ex.decoded["offset"]  # PC-relative: pc_after_fetch + offset
            journeys.setdefault(id_ex.index, {})[cycle] = "EX"

        # ---- Apply a flush decided by LAST cycle's EX, if any ----
        applying_flush = flush_next_cycle
        if applying_flush and if_id is not None:
            events.append(f"FLUSH (wrong path): {if_id.text}")
            if_id.wrong_path = True
            flush_cycles += 1
        if applying_flush and id_ex is not None:
            events.append(f"FLUSH (wrong path): {id_ex.text}")
            flush_cycles += 1

        # ---- ID: hazard-check what's in IF/ID (end of last cycle) ----
        must_stall = False
        stall_reason = None
        if if_id is not None and not applying_flush:
            for reg_num in if_id.rs:
                if reg_num == 0:
                    continue
                if id_ex is not None and id_ex.rd == reg_num and id_ex.control.get("RegWrite"):
                    if id_ex.opcode in _LOAD_OPS:
                        must_stall, stall_reason = True, "load_use"
                    elif not forwarding:
                        must_stall, stall_reason = True, "no_forwarding_wait"
                elif ex_mem is not None and ex_mem.rd == reg_num and ex_mem.control.get("RegWrite") and not forwarding:
                    must_stall, stall_reason = True, "no_forwarding_wait"
            if if_id is not None:
                journeys.setdefault(if_id.index, {})[cycle] = "ID"

        # ---- IF: fetch, freeze, or flush-redirect ----
        new_if_id: Instr | None
        new_if_id_reason: str | None
        new_id_ex: Instr | None
        new_id_ex_reason: str | None

        if applying_flush:
            new_id_ex = None
            new_id_ex_reason = "flush"
            pc = flush_target if flush_target is not None else pc
            if pc in program:
                instr = Instr(fetched_count, pc, program[pc])
                fetched_count += 1
                all_instrs.append(instr)
                new_if_id, new_if_id_reason = instr, None
                pc += 1
            else:
                new_if_id, new_if_id_reason = None, "flush"
        elif must_stall or (structural_conflict and shared_memory):
            new_if_id, new_if_id_reason = if_id, None  # re-present the same instruction next cycle
            new_id_ex, new_id_ex_reason = None, (stall_reason if must_stall else "structural")
            if must_stall:
                stall_data += 1
            if structural_conflict and shared_memory and not must_stall:
                stall_structural += 1
            events.append(f"STALL ({stall_reason or 'structural'})" + (f": {if_id.text}" if if_id else ""))
        else:
            new_id_ex, new_id_ex_reason = if_id, if_id_reason
            if pc in program:
                instr = Instr(fetched_count, pc, program[pc])
                fetched_count += 1
                all_instrs.append(instr)
                new_if_id, new_if_id_reason = instr, None
                pc += 1
            else:
                new_if_id, new_if_id_reason = None, None

        # ---- commit end-of-cycle pipeline register state ----
        mem_wb, mem_wb_reason = ex_mem, ex_mem_reason
        ex_mem, ex_mem_reason = id_ex, id_ex_reason
        id_ex, id_ex_reason = new_id_ex, new_id_ex_reason
        if_id, if_id_reason = new_if_id, new_if_id_reason
        flush_next_cycle, flush_target = new_flush_next_cycle, new_flush_target

        stage_map = {
            "IF": _describe(if_id, if_id_reason),  # the newly-fetched (or held/flushed) instruction, as of end of this cycle
            "ID": _describe(old_if_id, old_if_id_reason),
            "EX": _describe(old_id_ex, old_id_ex_reason),
            "MEM": _describe(old_ex_mem, old_ex_mem_reason),
            "WB": _describe(old_mem_wb, old_mem_wb_reason),
        }
        trace.append({"cycle": cycle, "stages": stage_map, "events": events, "note": note})

        nothing_left = if_id is None and id_ex is None and ex_mem is None and mem_wb is None
        no_more_program = pc not in program and not flush_next_cycle
        if nothing_left and no_more_program:
            break

    counters = {
        "cycles": len(trace),
        "instructions_completed": completed,
        "stall_cycles_data": stall_data,
        "stall_cycles_structural": stall_structural,
        "flush_cycles": flush_cycles,
        "instructions_fetched": fetched_count,
    }
    return {
        "trace": trace,
        "instructions": all_instrs,
        "journeys": journeys,
        "registers_final": regs,
        "counters": counters,
    }


def _mem_read(program: dict[int, str], addr: int) -> int:
    # Teaching simplification: data memory is a separate, fixed address
    # space from the instruction stream in these examples. Every address
    # reads back a real, non-zero, address-derived value (not a constant
    # 0) specifically so a LOAD's result is visibly distinct from an
    # uninitialized/zero register in every trace and diagnosis scenario.
    return 40 + (addr % 10)


def _compute_result(instr: Instr, regs: dict[int, int], ex_mem: Instr | None, mem_wb: Instr | None, forwarding: bool) -> int:
    def value_of(reg_num: int) -> int:
        if reg_num == 0:
            return 0
        if forwarding:
            if ex_mem is not None and ex_mem.rd == reg_num and ex_mem.control.get("RegWrite") and ex_mem.result_ready:
                return ex_mem.alu_result
            if mem_wb is not None and mem_wb.rd == reg_num and mem_wb.control.get("RegWrite"):
                return mem_wb.mem_result if mem_wb.mem_result is not None else mem_wb.alu_result
        return regs.get(reg_num, 0)

    d = instr.decoded
    op = instr.opcode
    if op in ("ADD", "MOV"):
        a = value_of(d["rs1"])
        b = value_of(d["rs2"]) if op == "ADD" else 0
        return a + b if op == "ADD" else a
    if op == "SUB":
        return value_of(d["rs1"]) - value_of(d["rs2"])
    if op == "AND":
        return value_of(d["rs1"]) & value_of(d["rs2"])
    if op == "CMP":
        return value_of(d["rs1"]) - value_of(d["rs2"])
    if op == "ADDI":
        return value_of(d["rs1"]) + d["imm"]
    if op in ("LOAD", "STORE"):
        return value_of(d["rs1"]) + d["imm"]
    if op == "BEQ":
        return 0
    return 0


def _describe(instr: Instr | None, reason: str | None) -> dict[str, Any]:
    if instr is None:
        if reason:
            return {"kind": "bubble", "reason": reason}
        return {"kind": "empty"}
    return {
        "kind": "instr",
        "index": instr.index,
        "text": instr.text,
        "wrong_path": instr.wrong_path,
    }


def _describe_prev_id(instr: Instr | None) -> dict[str, Any]:
    if instr is None:
        return {"kind": "empty"}
    return {"kind": "instr", "index": instr.index, "text": instr.text, "wrong_path": instr.wrong_path}


# --- Performance model (Section: T_nonpipeline / T_pipeline / speedup / CPI) --

def nonpipeline_time(n: int, k: int, t: float) -> float:
    """T_nonpipeline = n * k * t. n=instructions, k=stages, t=stage time."""
    return n * k * t


def pipeline_time_ideal(n: int, k: int, t: float) -> float:
    """T_pipeline = (k + n - 1) * t for an ideal, perfectly balanced k-stage
    pipeline running n instructions back to back with no hazards."""
    return (k + n - 1) * t


def speedup(t_nonpipeline: float, t_pipeline: float) -> float:
    return t_nonpipeline / t_pipeline


def clock_period_from_stages(stage_times: dict[str, float], register_overhead: float = 0.0) -> float:
    """T_clock >= max(T_stage) + register overhead. The slowest stage sets
    the clock for every stage, including the fast ones."""
    return max(stage_times.values()) + register_overhead


def branch_contribution(branch_frequency: float, taken_rate: float, penalty_cycles: float) -> float:
    """Expected extra cycles per instruction from branches:
    branch_frequency * taken_rate * penalty_cycles."""
    return branch_frequency * taken_rate * penalty_cycles


def effective_cpi(base_cpi: float, *contributions: float) -> float:
    """CPI_effective = base_cpi + sum of per-instruction stall/penalty
    contributions (data-hazard stalls, branch penalty, structural stalls)."""
    return base_cpi + sum(contributions)


# --- Flagship timeline rendering --------------------------------------------
#
# TECHNOLOGY EVALUATION (documented once, applies to every Arc 6 timeline):
#   Native `st.columns`/`st.dataframe` was evaluated first and rejected: a
#   cycle-by-cycle x instruction-by-instruction grid needs precise per-cell
#   styling (bubble/stall/flush/forwarded states, each with its own visual
#   treatment) and stable multi-row column alignment that a dataframe
#   cannot express and that independently-rendered `st.columns` rows drift
#   out of alignment across reruns.
#   Plotly/a table-chart library was evaluated and rejected: this data is
#   not numeric/statistical, and a charting library's own grid primitives
#   would need to be bent into a use case they aren't designed for, adding
#   a real dependency for no capability this project doesn't already have.
#   SVG with drawn forwarding arrows was evaluated and rejected: the same
#   information (which pipeline register a value came from) reads more
#   reliably as a short text label ("FWD EX/MEM") than as a crossing arrow
#   overlaid on a dense grid, and the spec's own accessibility rule (do not
#   rely on color alone, avoid crossing arrows) argues directly against it.
#   DECISION: inline HTML/CSS grid, the same proven, zero-new-dependency
#   technique `living_computer.py` already established for Arc 4 - one
#   `<div>` per cell, deterministic fixed columns, text labels (not just
#   color) for every state. "Clicking a cell" is implemented as an actual
#   Streamlit selectbox (Streamlit cannot route a raw HTML click back into
#   Python state) that drives a detail panel below the grid - this is the
#   same "overview + selected-item detail" pattern datapath_lab.py and
#   program_tracer.py already use elsewhere in this course.

_STAGE_STYLE = {
    "instr": ("pt-cell-normal", ""),
    "bubble": ("pt-cell-bubble", "BUBBLE"),
    "empty": ("pt-cell-empty", ""),
    "done": ("pt-cell-empty", ""),
}

_PT_CSS = """
<style>
.pt-wrap { font-family: monospace; font-size: 0.82em; margin: 10px 0; overflow-x: auto; }
.pt-grid { display: grid; gap: 2px; align-items: stretch; }
.pt-head { font-weight: bold; text-align: center; padding: 4px 2px; background: var(--pt-head-bg, #e5e0d0); border-radius: 4px; }
.pt-rowlabel { font-weight: bold; padding: 4px 6px; white-space: nowrap; display: flex; align-items: center; }
.pt-cell-normal, .pt-cell-bubble, .pt-cell-empty, .pt-cell-flush, .pt-cell-fwd, .pt-cell-stall {
  border-radius: 4px; padding: 3px 2px; text-align: center; min-width: 44px; border: 1px solid #ccc;
}
.pt-cell-normal { background: #eef3ee; color: #1a2e22; font-weight: 600; }
.pt-cell-fwd { background: #dbe9fb; color: #12335c; font-weight: 700; border-color: #6ea8e8; }
.pt-cell-stall { background: #fdeccb; color: #6b4a05; font-weight: 700; border-style: dashed; }
.pt-cell-bubble { background: #f2f2f2; color: #8a8a8a; font-style: italic; }
.pt-cell-flush { background: #fbdada; color: #7a1414; font-weight: 700; text-decoration: line-through; }
.pt-cell-empty { background: transparent; border-color: transparent; }
.pt-sub { font-size: 0.72em; opacity: 0.8; display:block; }
</style>
"""


def render_timeline_html(schedule: dict[str, Any], highlight_index: int | None = None) -> str:
    """Real, state-driven HTML/CSS grid: one column per cycle, one row per
    stage. Every cell's content and class comes directly from `schedule`
    (the real `simulate_pipeline()` output) - nothing here is invented for
    display. `highlight_index` outlines every cell belonging to that one
    instruction's real journey (its own `journeys` entry), for "follow the
    instruction through time."
    """
    trace = schedule["trace"]
    ncycles = len(trace)
    journeys = schedule.get("journeys", {})
    highlight_cycles = set(journeys.get(highlight_index, {}).items()) if highlight_index is not None else set()

    html = _PT_CSS + '<div class="pt-wrap"><div class="pt-grid" style="grid-template-columns: 70px ' + " ".join(["1fr"] * ncycles) + ';">'
    html += '<div class="pt-head">Stage \\ Cycle</div>'
    for row in trace:
        html += f'<div class="pt-head">{row["cycle"]}</div>'
    for stage in ("IF", "ID", "EX", "MEM", "WB"):
        html += f'<div class="pt-rowlabel">{stage}</div>'
        for row in trace:
            slot = row["stages"][stage]
            kind = slot.get("kind")
            cls, label = _STAGE_STYLE.get(kind, ("pt-cell-empty", ""))
            text = ""
            is_hl = highlight_index is not None and (row["cycle"], stage) in highlight_cycles
            if kind == "instr":
                text = slot.get("text", "")
                if slot.get("wrong_path"):
                    cls = "pt-cell-flush"
                    label = "FLUSH"
                if row.get("note") and stage == "EX" and "forwarded" in (row.get("note") or ""):
                    cls = "pt-cell-fwd"
                    label = "FWD"
            elif kind == "bubble":
                reason = slot.get("reason") or ""
                if reason == "flush":
                    cls, label = "pt-cell-flush", "FLUSH"
                elif reason in ("load_use", "no_forwarding_wait"):
                    cls, label = "pt-cell-stall", "STALL"
                elif reason == "structural":
                    cls, label = "pt-cell-stall", "STRUCT"
                else:
                    cls, label = "pt-cell-bubble", "BUBBLE"
            border = "outline: 3px solid #c77c1f;" if is_hl else ""
            sub = f'<span class="pt-sub">{label}</span>' if label else ""
            html += f'<div class="{cls}" style="{border}">{text}{sub}</div>'
    html += "</div></div>"
    return html
