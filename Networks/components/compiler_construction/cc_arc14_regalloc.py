"""ForgeCPU-1 register allocation: a deterministic BLOCK-LOCAL allocator that consumes Arc 13's liveness facts.

THE POLICY (the document the allocator and every test are written from)
  * LIVENESS COMES FROM THE ARC 13 ENGINE: `A.solve(program, LIVENESS, "all")` (temporaries included). The allocator reads, for each IR instruction, the temporaries LIVE AFTER it (`result.after[i]`) and, for each
    block, the temporaries LIVE OUT of it. Static liveness is a fact about all executions; the registers are a decision made from it.
  * VALUES: a temporary is a value; program variables (symbols) are never kept in registers: a READ is a LOAD from the symbol's slot and a WRITE a STORE to it. So registers only ever hold temporaries (copies of
    values whose canonical home is F0.tempN, or whose backend home is an F0.spillN slot).
  * BLOCK-LOCAL: register assignments are authoritative only inside a basic block. Every block STARTS with all registers empty; a value that must survive a block boundary is MATERIALIZED (stored to its canonical
    F0.tempN) before the block ends, and a successor LOADs it when it first needs it. Registers are never assumed to survive an edge or a join.
  * PRESSURE: at a program point the live temporaries need registers. With R registers, |Live(p)| <= R is allocatable without spilling; |Live(p)| > R forces a SPILL.
  * ALGORITHM (instruction by instruction, in block order; no randomness, deterministic tie-breaks):
      1. make every source operand resident (LOAD from its canonical storage or RELOAD from its spill slot; an operand already in a register costs nothing);
      2. registers of operands that are NOT live after the instruction are released BEFORE the destination is chosen, so `ADD R0, R0, R1` is possible;
      3. the destination takes the LOWEST-numbered free register; if none is free the allocator SPILLS: among the resident values it picks the one whose NEXT USE is FARTHEST (a value with no further use in the block but
         live out counts as farther than any use; ties go to the smaller temporary name), stores it to a fresh F0.spillN (unless an identical copy already exists in memory), and takes its register;
      4. after the instruction every register whose value is not live is released;
      5. before a block ends (before its JMP / BRZ) every live-out value is stored to its canonical F0.tempN unless that copy is already valid.
  * A value is never in two places that disagree: temporaries are defined once, so a memory copy, once valid, stays valid.
  * The allocator needs at least three registers (two operands and a destination).
STALENESS: the analysis passed in must be CURRENT for the IR being compiled (`A.freshness`); a stale one is refused (StaleArtifactError) unless the policy bypasses the gate.
"""

from __future__ import annotations

from dataclasses import dataclass

from components.compiler_construction import cc_arc9_ir_model as ir
from components.compiler_construction import cc_arc13_analysis as A
from components.compiler_construction import cc_arc13_model as AM
from components.compiler_construction import cc_arc14_codegen as CG
from components.compiler_construction import cc_arc14_isa as ISA
from components.compiler_construction.cc_arc11_model import ExecutionProgram

ALLOCATOR_VERSION = "ForgeCPU-1 block-local allocator 1.0"
INF = 10 ** 6


def temp_names(program: ExecutionProgram) -> frozenset[str]:
    out = set()
    for x in program.instructions:
        if x.dest is not None:
            out.add(x.dest.name)
        for u in x.uses():
            if isinstance(u, ir.Temp):
                out.add(u.name)
    return frozenset(out)


def liveness_of(program: ExecutionProgram) -> AM.AnalysisResult:
    """The Arc 13 liveness result (observable boundary, temporaries included) for exactly this program."""
    return A.solve_cached(program, AM.LV, AM.VARS_ALL, None)


def analysis_status(program: ExecutionProgram, analysis: AM.AnalysisResult | None) -> tuple[str, tuple[str, ...]]:
    """(freshness, evidence lines) of an analysis for a program."""
    if analysis is None:
        return AM.UNVERIFIED, ("no analysis was supplied",)
    fr = A.freshness(A.record_of(analysis), program, AM.LV, AM.VARS_ALL)
    ev = (f"the analysis was computed for program fingerprint {analysis.program_fp}", f"the IR being compiled has program fingerprint {A.program_fp(program)}",
          f"the analysis' own fingerprint is {analysis.analysis_fp}")
    return fr, ev


class _Facts:
    """The liveness facts the allocator reads, tolerant of a stale analysis (indices past the analysis' end read as 'nothing live', exactly the hazard a stale analysis creates)."""

    def __init__(self, program: ExecutionProgram, analysis: AM.AnalysisResult, temps: frozenset[str]):
        self.a, self.temps = analysis, temps
        self.cfg = CG.cfg_of(program)

    def after(self, i: int) -> frozenset[str]:
        return frozenset(x for x in (self.a.after[i] if i < len(self.a.after) else frozenset()) if x in self.temps)

    def out(self, block: str) -> frozenset[str]:
        try:
            return frozenset(x for x in self.a.OUT(block) if x in self.temps)
        except KeyError:
            return frozenset()


@dataclass(frozen=True)
class Interval:
    value: str
    block: str
    start: int               # the defining instruction (or the block's first instruction for a live-in value)
    end: int                 # the last use inside the block (the block's last instruction when the value is live out)
    live_in: bool
    live_out: bool


def live_intervals(program: ExecutionProgram, analysis: AM.AnalysisResult | None = None) -> tuple[Interval, ...]:
    """Local live ranges of every temporary, per block, from the Arc 13 analysis. A value is live from its definition to its last use (or to the end of the block if it is live out)."""
    analysis = analysis or liveness_of(program)
    temps = temp_names(program)
    f = _Facts(program, analysis, temps)
    out: list[Interval] = []
    for b in f.cfg.blocks:
        defs: dict[str, int] = {}
        last: dict[str, int] = {}
        first_use: dict[str, int] = {}
        for i in b.indices:
            x = program.instructions[i]
            for u in x.uses():
                if isinstance(u, ir.Temp):
                    last[u.name] = i
                    first_use.setdefault(u.name, i)
            if x.dest is not None:
                defs[x.dest.name] = i
        lo = f.out(b.id)
        for v in sorted(set(defs) | set(last), key=lambda n: AM_key(n)):
            live_in = v not in defs
            start = b.start if live_in else defs[v]
            end = (b.end - 1) if v in lo else last.get(v, defs.get(v, start))
            out.append(Interval(v, b.id, start, max(start, end), live_in, v in lo))
    return tuple(out)


def AM_key(name: str):
    d = "".join(c for c in name if c.isdigit())
    return (0, int(d), name) if d else (1, 0, name)


def pressure_profile(program: ExecutionProgram, analysis: AM.AnalysisResult | None = None) -> tuple[tuple[int, tuple[str, ...]], ...]:
    """For every IR instruction i: the temporaries live AFTER it (the allocator's pressure at that point), sorted."""
    analysis = analysis or liveness_of(program)
    f = _Facts(program, analysis, temp_names(program))
    return tuple((i, tuple(sorted(f.after(i), key=AM_key))) for i in range(len(program.instructions)))


def max_pressure(program: ExecutionProgram, analysis: AM.AnalysisResult | None = None) -> int:
    return max((len(v) for _, v in pressure_profile(program, analysis)), default=0)


# ---------------------------------------------------------------------------------------------------- the allocator
class _BlockState:
    def __init__(self, regs: tuple[str, ...]):
        self.regs = regs
        self.reg_of: dict[str, str] = {}
        self.val_of: dict[str, str] = {}
        self.mem: dict[str, str] = {}               # value -> a memory location currently holding an identical copy
        self.defined_here: set[str] = set()

    def free_regs(self) -> list[str]:
        return [r for r in self.regs if r not in self.val_of]


def generate_registers(program: ExecutionProgram, policy: CG.BackendPolicy, analysis: AM.AnalysisResult | None = None) -> CG.Generated:
    if not 3 <= policy.num_registers <= ISA.NUM_REGISTERS:
        raise ValueError(f"the allocator needs between 3 and {ISA.NUM_REGISTERS} registers, not {policy.num_registers}")
    if analysis is None:
        analysis = liveness_of(program)
    else:
        fr, ev = analysis_status(program, analysis)
        if fr != AM.CURRENT and not policy.allow_stale:
            raise CG.StaleArtifactError(f"the liveness analysis is {fr} for this IR: it must be recomputed before code is generated from it", ev)
    em = CG.Emitter(program, policy, "block-local register allocation")
    types = CG.infer_types(program)
    temps = temp_names(program)
    facts = _Facts(program, analysis, temps)
    regs = ISA.REGISTERS[:policy.num_registers]
    events: list[CG.AllocEvent] = []
    spill_count = [0]
    ins = program.instructions
    cfg = facts.cfg

    for blk in cfg.blocks:
        S = _BlockState(regs)
        live_out = facts.out(blk.id)

        def pressure() -> int:
            return len(S.reg_of)

        def log(i: int, kind: str, value: str, reg: str | None, where: str | None, why: str, cands: tuple = ()) -> None:
            events.append(CG.AllocEvent(i, blk.id, kind, value, reg, where, why, pressure(), tuple(cands)))

        def next_use(v: str, i: int) -> int:
            for j in range(i + 1, blk.end):
                if any(isinstance(u, ir.Temp) and u.name == v for u in ins[j].uses()):
                    return j
            return INF if v in live_out else -1

        def location(v: str) -> str:
            return S.mem.get(v) or CG.temp_loc(program, v)

        def free_reg_for(i: int, protect: frozenset[str]) -> str:
            """A free register, or spill one value to make one."""
            free = S.free_regs()
            if free:
                return free[0]
            cands = [(v, next_use(v, i)) for v in sorted(S.reg_of, key=AM_key) if v not in protect]
            if not cands:
                raise RuntimeError("no register can be freed: every register holds a protected operand")
            if CG.D_WRONG_SPILL_VICTIM in policy.defects:
                victim, nu = min(cands, key=lambda c: (c[1], AM_key(c[0])))                    # the NEAREST next use: legal code, wrong choice
            else:
                victim, nu = max(cands, key=lambda c: (c[1], tuple(-x for x in AM_key(c[0])[:2])))   # the FARTHEST next use; ties: the smaller temporary name
            r = S.reg_of[victim]
            if victim in S.mem:
                log(i, "evict-clean", victim, r, S.mem[victim], f"{victim} already has a valid memory copy at {S.mem[victim]}: no store is needed", cands)
            else:
                slot = f"F0.spill{spill_count[0]}"
                spill_count[0] += 1
                em.at(i)
                if CG.D_MISSING_SPILL not in policy.defects:
                    em.emit(ISA.store(slot, r), CG.R_SPILL, f"spill {victim}", reads=((victim, r),))
                S.mem[victim] = slot
                log(i, "spill", victim, r, slot, f"every register is occupied; {victim} is the candidate whose next use is " + ("farthest" if nu >= 0 else "not needed") + f" (next use {'beyond this block' if nu == INF else nu})", cands)
            del S.reg_of[victim]
            del S.val_of[r]
            return r

        def make_resident(v: str, i: int, protect: frozenset[str]) -> str:
            if v in S.reg_of:
                return S.reg_of[v]
            r = free_reg_for(i, protect)
            loc = location(v)
            spilled = ISA.location_kind(loc) == "spill"
            em.at(i)
            if not (spilled and CG.D_MISSING_RELOAD in policy.defects):
                em.emit(ISA.load(r, loc), CG.R_RELOAD if spilled else CG.R_LIVEIN, f"{'reload' if spilled else 'load live-in'} {v}", defines=((r, v),))
            S.reg_of[v], S.val_of[r] = r, v
            log(i, "reload" if spilled else "live-in", v, r, loc, f"{v} is needed by instruction {i} and is not in a register")
            return r

        def release(v: str, i: int, why: str) -> None:
            if v in S.reg_of:
                r = S.reg_of.pop(v)
                del S.val_of[r]
                log(i, "release", v, r, None, why)

        def materialize(i: int, keep: frozenset[str]) -> None:
            """Before the block ends: every live-out value defined here gets its canonical copy. `keep` are registers that must not be clobbered (the branch condition)."""
            em.at(i)
            pending = [v for v in sorted(live_out, key=AM_key) if v in S.defined_here and S.mem.get(v) != CG.temp_loc(program, v)]
            for v in pending:                                      # pass 1: values in registers are stored from them
                if v in S.reg_of:
                    canon = CG.temp_loc(program, v)
                    if CG.D_MISSING_STORE not in policy.defects:
                        em.emit(ISA.store(canon, S.reg_of[v]), CG.R_MATERIALIZE, f"materialize {v}", reads=((v, S.reg_of[v]),))
                    S.mem[v] = canon
                    log(i, "materialize", v, S.reg_of[v], canon, f"{v} is live out of {blk.id}: registers do not survive the block boundary")
            for v in pending:                                      # pass 2: spilled values are copied through a scratch register
                if v not in S.reg_of:
                    canon = CG.temp_loc(program, v)
                    scratch = next(r for r in regs if r not in keep)
                    if scratch in S.val_of:                        # every resident value now has a memory copy or is dead after the block: the register may be reused
                        del S.reg_of[S.val_of.pop(scratch)]
                    em.emit(ISA.load(scratch, S.mem[v]), CG.R_RELOAD, f"reload {v} to materialize it", defines=((scratch, v),))
                    em.emit(ISA.store(canon, scratch), CG.R_MATERIALIZE, f"materialize {v}", reads=((v, scratch),))
                    S.mem[v] = canon
                    log(i, "materialize", v, scratch, canon, f"{v} is live out of {blk.id} and was spilled: it is copied to its canonical storage")

        for i in blk.indices:
            x = ins[i]
            K = x.kind
            em.at(i)
            if K == ir.LABEL:
                em.emit(ISA.Label(x.a.name), CG.R_LABEL)
                continue
            used = [u.name for u in x.uses() if isinstance(u, ir.Temp)]
            uniq = tuple(dict.fromkeys(used))
            after = facts.after(i)
            dest = x.dest.name if x.dest is not None else None
            if K in (ir.JUMP,):
                materialize(i, frozenset())
                em.at(i)
                em.emit(ISA.jmp(x.a.name), CG.R_JUMP)
                continue
            # 1. operands resident
            protect = frozenset(uniq)
            for u in uniq:
                make_resident(u, i, protect)
            ureg = {u: S.reg_of[u] for u in uniq}
            if K == ir.CJUMP:
                # materialize first (stores only read registers), then the branch; the condition stays resident
                materialize(i, frozenset({ureg[uniq[0]]}))
                em.at(i)
                scratch = next(r for r in regs if r != ureg[uniq[0]])
                CG.lower_branch(em, i, ureg[uniq[0]], x.b.name, x.c.name, scratch, uniq[0])
                continue
            # 2. release dying operands (a redefined temporary's old value dies here too)
            for u in uniq:
                if u not in after or u == dest:
                    release(u, i, f"{u} has no use after instruction {i}")
            # 3. destination
            drd = None
            if dest is not None:
                if dest in S.reg_of:
                    release(dest, i, f"{dest} is redefined")
                S.mem.pop(dest, None)
                drd = free_reg_for(i, frozenset())
                S.reg_of[dest], S.val_of[drd] = drd, dest
                S.defined_here.add(dest)
                log(i, "assign", dest, drd, None, f"{dest} is defined by instruction {i}")
            # 4. emit
            em.at(i)
            if K == ir.CONST:
                em.emit(ISA.li(drd, CG.lit_value(x.a.value)), CG.R_CONST, defines=((drd, dest),))
            elif K == ir.READ:
                em.emit(ISA.load(drd, CG.slot_for(program, x.a.sid, policy)), CG.R_READ, defines=((drd, dest),))
            elif K == ir.WRITE:
                em.emit(ISA.store(CG.slot_for(program, x.a.sid, policy), ureg[uniq[0]]), CG.R_WRITE, reads=((uniq[0], ureg[uniq[0]]),))
            elif K == ir.BIN:
                opcode, rule = CG.select_binary(x.op, policy)
                a, b = CG.source_order(x.op, ureg[x.a.name], ureg[x.b.name], policy)
                em.emit(ISA.op3(opcode, drd, a, b), rule, reads=((x.a.name, ureg[x.a.name]), (x.b.name, ureg[x.b.name])), defines=((drd, dest),))
            elif K == ir.UN:
                em.emit(ISA.op2("NOT", drd, ureg[x.a.name]), CG.R_NOT, reads=((x.a.name, ureg[x.a.name]),), defines=((drd, dest),))
            elif K == ir.PRINT:
                em.emit(ISA.print_(ureg[x.a.name], types.get(x.a.name, "int")), CG.R_PRINT, reads=((x.a.name, ureg[x.a.name]),))
            # 5. release whatever is no longer live (a dead definition leaves its register at once)
            for v in sorted(list(S.reg_of), key=AM_key):
                if v not in after:
                    release(v, i, f"{v} is not live after instruction {i}")
        # the block ended without a terminator: materialize before falling into the next block
        last = ins[blk.end - 1] if blk.end > blk.start else None
        if last is None or last.kind not in (ir.JUMP, ir.CJUMP):
            materialize(blk.end - 1 if blk.end > blk.start else blk.start, frozenset())
    return CG.finish(program, policy, em, events, analysis.analysis_fp, spill_count[0])
