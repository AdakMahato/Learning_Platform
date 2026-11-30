"""Arc 11 mutation audit of the VERIFICATION: if the production machine were wrong, would the independent oracle notice?

Each mutant below is a deliberately broken variant of the production machine (or of the freshness / diff helpers), installed temporarily by replacing a function in the
production module. A fixed BATTERY (fixtures, IR examples, hand fault programs, a breakpoint run, a reset check, freshness and diff checks) compares production with the
independent reference machine. The unmutated machine must pass the battery with ZERO discrepancies; every mutant must be KILLED (at least one discrepancy).

Mutations: wrong next pc, wrong jump target, reversed branch polarity, LABEL treated as a computation, wrong READ location, wrong WRITE location, wrong temporary written,
missing-temporary check removed, uninitialized-storage check removed, inactive-storage check removed, wrong arithmetic operation, wrong unary operation, wrong output value,
premature halt, late halt, fault misclassification, step-limit off-by-one, corrupted trace event, reset contamination, wrong breakpoint pause, always-CURRENT freshness,
state diff that ignores storage, floor instead of truncating division, a fault that discards the trace prefix.

Run via:
    python -m components.compiler_construction.cc_arc11_mutation_tests
"""

from __future__ import annotations

from dataclasses import replace

from components.compiler_construction import cc_arc9_ir_model as ir
from components.compiler_construction import cc_arc9_semantics as sem
from components.compiler_construction import cc_arc11_fixtures as F
from components.compiler_construction import cc_arc11_machine as M
from components.compiler_construction import cc_arc11_model as MD
from components.compiler_construction import cc_arc11_profile as P11
from components.compiler_construction import cc_arc11_program as PR
from components.compiler_construction.cc_arc11_reference_model_tests import RefMachine, ref_machine_for_source
from components.compiler_construction.cc_arc7_test_kit import Checker

c = Checker("arc11 mutation audit")
PROGRAMS = {"alloc": F.source_of("alloc"), "shadow": F.source_of("shadow"), "branch_then": F.source_of("branch_then"), "branch_else": F.source_of("branch_else"), "ex_capstone": F.source_of("ex_capstone"),
            "divzero": F.source_of("divzero"), "calc": F.source_of("calc"), "join_only": F.source_of("join_only"), "two_prints": F.source_of("two_prints"), "not": F.source_of("not")}
HAND = {"cycle": (["CONST t0, 0", "WRITE S_1, t0", "LABEL L_top", "READ t1, S_1", "CONST t2, 3", "BIN t3, t1, <, t2", "CJUMP t3, L_body, L_out", "LABEL L_body", "READ t4, S_1", "CONST t5, 1", "BIN t6, t4, +, t5",
                   "WRITE S_1, t6", "PRINT t6", "JUMP L_top", "LABEL L_out"], {"S_1": "F0.slot0"}),
        "undef_temp": (["CONST t0, 1", "PRINT t9"], {}), "uninit_read": (["READ t0, S_1", "PRINT t0"], {"S_1": "F0.slot0"}), "missing_label": (["JUMP L_gone"], {}),
        "type_err": (["CONST t0, 1", "UN t1, !, t0"], {}), "neg_div": (["CONST t0, 0", "CONST t3, 7", "BIN t1, t0, -, t3", "CONST t2, 2", "BIN t4, t1, /, t2", "PRINT t4"], {}),
        "bool_ops": (["CONST t0, true", "CONST t1, false", "BIN t2, t0, &&, t1", "UN t3, !, t2", "PRINT t3"], {})}


def sig(e) -> tuple:
    return (e.step, e.pc_before, e.instruction, tuple((a, repr(b)) for a, b in e.reads), tuple((w.space, w.target, repr(w.before), repr(w.after)) for w in e.writes), tuple(repr(x) for x in e.output),
            None if e.branch is None else (e.branch.cond, repr(e.branch.value), e.branch.true_label, e.branch.false_label, e.branch.selected), e.pc_after, e.status_after, e.fault.code if e.fault else None)


def rsig(e: dict) -> tuple:
    return (e["step"], e["pc"], e["text"], tuple((a, repr(b)) for a, b in e["reads"]), tuple((s, t, repr(b), repr(a)) for s, t, b, a in e["writes"]), tuple(repr(x) for x in e["out"]),
            None if e["branch"] is None else (e["branch"][0], repr(e["branch"][1]), e["branch"][2], e["branch"][3], e["branch"][4]), e["pc_after"], e["status"], e["fault"])


def state_sig(s) -> tuple:
    return (s.pc, s.status, tuple(sorted((k, repr(v)) for k, v in s.storage)), tuple(sorted((k, repr(v)) for k, v in s.temps)), tuple(repr(x) for x in s.output), s.step_count, s.fault.code if s.fault else None)


def rstate_sig(s: dict) -> tuple:
    return (s["pc"], s["status"], tuple(sorted((k, repr(v)) for k, v in s["store"].items())), tuple(sorted((k, repr(v)) for k, v in s["temps"].items())), tuple(repr(x) for x in s["out"]), s["n"], s["fault"][0] if s["fault"] else None)


def battery() -> list[str]:
    """Run production and reference on the fixed corpus and return every discrepancy found."""
    bad: list[str] = []

    def cmp(tag, prod, ref):
        if [sig(e) for e in prod.events] != [rsig(e) for e in ref["events"]]:
            bad.append(f"{tag}: events differ")
        if state_sig(prod.final) != rstate_sig(ref["state"]):
            bad.append(f"{tag}: final state differs")
        if [state_sig(s) for s in prod.states] != [rstate_sig(s) for s in ref["states"]]:
            bad.append(f"{tag}: intermediate states differ")
        if prod.breakpoint != ref["hit"]:
            bad.append(f"{tag}: breakpoint differs")

    for name, src in PROGRAMS.items():
        p = PR.program_of(src)
        rm = ref_machine_for_source(src)
        cmp(name, M.execute(p), rm.run())
        n = len(M.execute(p).events)
        rm2 = ref_machine_for_source(src, max(n - 1, 1))
        cmp(f"{name}@budget{max(n - 1, 1)}", M.execute(p, MD.ExecutionPolicy(max(n - 1, 1))), rm2.run())
        cmp(f"{name}@budget1", M.execute(p, MD.ExecutionPolicy(1)), ref_machine_for_source(src, 1).run())
    for name, (lines, cells) in HAND.items():
        p = PR.from_lines(lines)
        p = replace(p, symbol_cells=tuple(sorted(cells.items())))
        cmp(name, M.execute(p, MD.ExecutionPolicy(60)), RefMachine(lines, cells, max_steps=60).run())
    # a scoped program: S_2 lives in SC1 but the last READ executes in SC0 (INACTIVE_STORAGE_ACCESS)
    lines = ["CONST t0, 1", "WRITE S_2, t0", "CONST t1, 2", "READ t2, S_2"]
    sp = MD.ExecutionProgram(tuple(ir.parse_unit(lines).instructions), (("S_2", "F0.slot0"),), (), (("S_2", "SC1"),), (("SC0", None), ("SC1", "SC0")), ("SC1", "SC1", "SC0", "SC0"))
    cmp("inactive", M.execute(sp), RefMachine(lines, {"S_2": "F0.slot0"}, {"SC0": None, "SC1": "SC0"}, {"S_2": "SC1"}, ["SC1", "SC1", "SC0", "SC0"]).run())
    p = PR.program_of(PROGRAMS["alloc"])
    cmp("breakpoint", M.run(p, None, M.DEFAULT_POLICY, frozenset({5})), ref_machine_for_source(PROGRAMS["alloc"]).run(None, {5}))
    # reset must restore EVERY field after a dirty run
    dirty = M.run(p, None, M.DEFAULT_POLICY, max_new_steps=7).final
    fresh = M.reset(p)
    if state_sig(fresh) != (0, "RUNNING", (), (), (), 0, None) or fresh == dirty:
        bad.append("reset: not the initial state")
    # freshness
    an = P11.analyze_program(p)
    rec = P11.recorded_of(an)
    if P11.freshness(an, rec) != "CURRENT":
        bad.append("freshness: a matching recording is not CURRENT")
    other = P11.analyze_program(PR.program_of(PROGRAMS["shadow"]))
    if P11.freshness(other, rec) != "STALE":
        bad.append("freshness: a different program is not STALE")
    # the diff helper
    r = M.execute(p)
    d = M.diff(r.states[0], r.states[2])
    if set(d) != {"pc", "step_count", "storage F0.slot0", "temp t0"}:
        bad.append(f"diff: {sorted(d)}")
    return bad


def check_baseline() -> None:
    base = battery()
    c.check("BASELINE: the unmutated production machine agrees with the independent reference on the whole battery", not base, "; ".join(base[:4]))


# ---------------------------------------------------------------------------------------------------- the mutants (each returns a restore function)
def _patch(obj, name, new):
    old = getattr(obj, name)
    setattr(obj, name, new)
    return lambda: setattr(obj, name, old)


_real_step = M.step
_real_run = M.run
_real_binary = sem.apply_binary
_real_unary = sem.apply_unary
_real_reset = M.reset
_real_fresh = P11.freshness
_real_diff = M.diff


def _wrap_event(fn):
    """Mutate the (state, event) a correct step returns."""
    return lambda program, state, policy=M.DEFAULT_POLICY: fn(program, state, policy, *_real_step(program, state, policy))


def m_next_pc(program, state, policy, new, ev):
    if ev is not None and ev.fault is None and ev.kind in ("CONST", "READ"):
        return replace(new, pc=new.pc + 1), replace(ev, pc_after=ev.pc_after + 1)
    return new, ev


def m_jump_target(program, state, policy, new, ev):
    if ev is not None and ev.kind == "JUMP" and ev.fault is None:
        return replace(new, pc=new.pc + 1), replace(ev, pc_after=ev.pc_after + 1)
    return new, ev


def m_polarity(program, state, policy, new, ev):
    if ev is not None and ev.kind == "CJUMP" and ev.fault is None and ev.branch is not None:
        b = ev.branch
        other = b.false_label if b.value else b.true_label
        pos = program.labels()[other]
        return replace(new, pc=pos), replace(ev, pc_after=pos, branch=replace(b, selected=other))
    return new, ev


def m_label_computes(program, state, policy, new, ev):
    if ev is not None and ev.kind == "LABEL" and ev.fault is None:
        w = MD.Write("temp", "t77", None, 0)
        return MD.make_state(new.pc, new.status, new.storage_map(), {**new.temp_map(), "t77": 0}, new.output, new.step_count, None), replace(ev, writes=(w,))
    return new, ev


def m_wrong_read(program, state, policy, new, ev):
    if ev is not None and ev.kind == "READ" and ev.fault is None and len(program.symbol_cells) > 1:
        other = next(cell for sid, cell in program.symbol_cells if cell != ev.reads[0][0].split("@")[1])
        v = state.storage_map().get(other, 0)
        t = ev.writes[0].target
        return MD.make_state(new.pc, new.status, new.storage_map(), {**new.temp_map(), t: v}, new.output, new.step_count, None), replace(ev, writes=(MD.Write("temp", t, ev.writes[0].before, v),))
    return new, ev


def m_wrong_write(program, state, policy, new, ev):
    if ev is not None and ev.kind == "WRITE" and ev.fault is None and len(program.symbol_cells) > 1:
        w = ev.writes[0]
        other = next(cell for sid, cell in program.symbol_cells if cell != w.target)
        s = new.storage_map()
        s.pop(w.target, None)
        s[other] = w.after
        return MD.make_state(new.pc, new.status, s, new.temp_map(), new.output, new.step_count, None), replace(ev, writes=(MD.Write("storage", other, None, w.after),))
    return new, ev


def m_wrong_temp(program, state, policy, new, ev):
    if ev is not None and ev.kind == "BIN" and ev.fault is None:
        w = ev.writes[0]
        t = dict(new.temp_map())
        v = t.pop(w.target)
        t["t55"] = v
        return MD.make_state(new.pc, new.status, new.storage_map(), t, new.output, new.step_count, None), replace(ev, writes=(MD.Write("temp", "t55", None, v),))
    return new, ev


def m_no_temp_check(program, state, policy, new, ev):
    if ev is not None and ev.fault is not None and ev.fault.code == "UNINITIALIZED_TEMP":
        return M.set_pc(state, state.pc + 1), replace(ev, fault=None, pc_after=state.pc + 1, status_after="RUNNING")
    return new, ev


def m_no_storage_check(program, state, policy, new, ev):
    if ev is not None and ev.fault is not None and ev.fault.code == "UNINITIALIZED_STORAGE":
        return replace(M.set_pc(state, state.pc + 1), step_count=state.step_count + 1), replace(ev, fault=None, pc_after=state.pc + 1, status_after="RUNNING")
    return new, ev


def m_no_inactive_check(program, state, policy, new, ev):
    if ev is not None and ev.fault is not None and ev.fault.code == "INACTIVE_STORAGE_ACCESS":
        return replace(M.set_pc(state, state.pc + 1), step_count=state.step_count + 1), replace(ev, fault=None, pc_after=state.pc + 1, status_after="RUNNING")
    return new, ev


def m_output(program, state, policy, new, ev):
    if ev is not None and ev.kind == "PRINT" and ev.fault is None and isinstance(ev.output[0], int) and not isinstance(ev.output[0], bool):
        v = ev.output[0] + 1
        return MD.make_state(new.pc, new.status, new.storage_map(), new.temp_map(), state.output + (v,), new.step_count, None), replace(ev, output=(v,))
    return new, ev


def m_premature_halt(program, state, policy, new, ev):
    if ev is not None and ev.fault is None and new.status == "RUNNING" and new.pc == len(program) - 1:
        return replace(new, status="HALTED"), replace(ev, status_after="HALTED")
    return new, ev


def m_late_halt(program, state, policy, new, ev):
    if ev is not None and ev.fault is None and new.status == "HALTED":
        return replace(new, status="RUNNING"), replace(ev, status_after="RUNNING")
    return new, ev


def m_misclassify(program, state, policy, new, ev):
    if ev is not None and ev.fault is not None and ev.fault.code == "DIVIDE_BY_ZERO":
        f = replace(ev.fault, code="RUNTIME_TYPE_ERROR")
        return replace(new, fault=f), replace(ev, fault=f)
    return new, ev


def m_budget_off(program, state, policy, new, ev):
    return _real_step(program, state, MD.ExecutionPolicy(max(policy.max_steps - 1, 0)))


def m_corrupt_event(program, state, policy, new, ev):
    if ev is not None and ev.fault is None and ev.step == 2:
        return new, replace(ev, pc_after=ev.pc_after + 1)
    return new, ev


def m_trace_drop(program, state, policy, new, ev):
    return new, ev


MUTANTS: list[tuple[str, object]] = []


def add_step_mutant(name, fn):
    def install():
        return _patch(M, "step", _wrap_event(fn))
    MUTANTS.append((name, install))


for nm, fn in (("wrong next pc after CONST / READ", m_next_pc), ("wrong jump target (label position + 1)", m_jump_target), ("reversed CJUMP polarity", m_polarity), ("LABEL treated as a computation", m_label_computes),
               ("READ copies the wrong location", m_wrong_read), ("WRITE stores into the wrong location", m_wrong_write), ("BIN defines the wrong temporary", m_wrong_temp),
               ("missing-temporary check removed", m_no_temp_check), ("uninitialized-storage check removed", m_no_storage_check), ("inactive-storage check removed", m_no_inactive_check),
               ("PRINT appends the wrong value", m_output), ("premature halt (one instruction early)", m_premature_halt), ("late halt (never reaches HALTED)", m_late_halt),
               ("fault misclassification (divide by zero reported as a type error)", m_misclassify), ("corrupted trace event (a wrong pc-after)", m_corrupt_event)):
    add_step_mutant(nm, fn)
MUTANTS.append(("step-limit off by one", lambda: _patch(M, "step", m_budget_off_wrapper)))


def m_budget_off_wrapper(program, state, policy=M.DEFAULT_POLICY):
    return _real_step(program, state, MD.ExecutionPolicy(max(policy.max_steps - 1, 0)))


def _bin_floor(op, a, b):
    if op == "/" and isinstance(a, int) and isinstance(b, int) and not isinstance(a, bool) and not isinstance(b, bool) and b != 0:
        return a // b
    return _real_binary(op, a, b)


def _bin_plus_minus(op, a, b):
    return _real_binary("-" if op == "+" else op, a, b)


def _un_identity(op, a):
    return a


def _reset_dirty(program, policy=M.DEFAULT_POLICY):
    s = _real_reset(program, policy)
    return replace(s, output=(0,)) if len(program) else s


def _run_pause_after(program, state=None, policy=M.DEFAULT_POLICY, breakpoints=frozenset(), max_new_steps=None, skip_current_breakpoint=False):
    """A breakpoint that pauses AFTER executing the instruction instead of before."""
    res = _real_run(program, state, policy, frozenset(), max_new_steps, skip_current_breakpoint)
    hit = next((i for i, e in enumerate(res.events) if e.pc_before in breakpoints), None)
    if hit is None:
        return res
    return M.RunResult(program, policy, res.initial, res.events[:hit + 1], res.states[:hit + 2], res.states[hit + 1].pc)


def _run_drop_prefix(program, state=None, policy=M.DEFAULT_POLICY, breakpoints=frozenset(), max_new_steps=None, skip_current_breakpoint=False):
    res = _real_run(program, state, policy, breakpoints, max_new_steps, skip_current_breakpoint)
    if res.final.status == "FAULTED":
        return M.RunResult(program, policy, res.initial, res.events[-1:], (res.states[-2], res.states[-1]), res.breakpoint)
    return res


MUTANTS += [
    ("floor division instead of truncation toward zero", lambda: _patch(sem, "apply_binary", _bin_floor)),
    ("wrong arithmetic: + computes -", lambda: _patch(sem, "apply_binary", _bin_plus_minus)),
    ("wrong unary operation: ! returns its operand", lambda: _patch(sem, "apply_unary", _un_identity)),
    ("reset contamination: the output survives a reset", lambda: _patch(M, "reset", _reset_dirty)),
    ("a breakpoint that pauses AFTER the instruction", lambda: _patch(M, "run", _run_pause_after)),
    ("a fault that discards the successful trace prefix", lambda: _patch(M, "run", _run_drop_prefix)),
    ("freshness is always CURRENT (stale artifacts look current)", lambda: _patch(P11, "freshness", lambda analysis, recorded: "CURRENT")),
    ("the state diff ignores storage", lambda: _patch(M, "diff", lambda a, b: {k: v for k, v in _real_diff(a, b).items() if not k.startswith("storage")})),
]


def run() -> None:
    check_baseline()
    killed = 0
    for name, install in MUTANTS:
        restore = install()
        try:
            found = battery()
        except Exception as e:  # noqa: BLE001  (a mutant that breaks the machine outright is certainly noticed)
            found = [f"battery raised {type(e).__name__}"]
        finally:
            restore()
        ok = bool(found)
        killed += ok
        c.check(f"mutant killed: {name}", ok, "SURVIVED")
    after = battery()
    c.check("AFTER the mutants: the restored production machine passes the battery again with zero discrepancies (no mutant leaked)", not after, "; ".join(after[:3]))
    print(f"\nmutants {len(MUTANTS)}, killed {killed}")
    c.check("every mutant was killed", killed == len(MUTANTS), f"{killed}/{len(MUTANTS)}")
    c.check("at least 20 mutants were audited", len(MUTANTS) >= 20, str(len(MUTANTS)))
    c.finish()


if __name__ == "__main__":
    run()
