"""Compiler Construction Arc 13's shared interaction primitives.

Every graded Arc 13 stage is built from a small set of STRUCTURED task shapes. None shows an answer before the learner has committed; none reveals the answer after a wrong attempt (only the
PRINCIPLE being violated); every one is judged by the production analysis engine, the Arc 12 evaluation and the Arc 11 machine - never by a script of its own.

  choice_task / prediction_task     per-item selectboxes; predict -> COMMIT (locks) -> the real result -> RECONCILE
  arrange_task / grid_task          order, fill a table - judged against the model
  fact_table_task                   one multiselect per row: the learner builds each SET of facts; graded as exact set equality (order is never part of the answer)
  solver_task                       operate the REAL worklist solver: PROCESS NEXT / RUN TO THE FIXED POINT / RESET; the session is folded from a list of actions
  repair_task                       a real analysis fault: choose repairs, the real solver re-runs under the repaired policy, the validator and the equations judge it
  decision_task                     choose analysis-guided compiler decisions from the real list; each is built by the Arc 12 rewriter and judged against the unchanged baseline
  use_edit_task                     Sandbox-local hypothetical edit: insert a READ of a symbol, watch the old analysis go STALE and the new one recompute

Feedback policy (graduated, identical across tasks): the first three failed drafts of a task get principle-level feedback; afterwards only "not yet correct".
State lives under ONE namespaced root `cc_arc13_state` keyed by instance id; every widget key is `<instance>_a13_<name>_...`. Sessions store only a LIST OF ACTIONS (or edits): everything displayed
is recomputed from them, nothing is cached across instances.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, replace
from typing import Any, Callable

import streamlit as st

from components import interaction_tracking
from components.compiler_construction import cc_arc9_faults as af
from components.compiler_construction import cc_arc9_ir_model as ir
from components.compiler_construction import cc_arc11_program as PR
from components.compiler_construction import cc_arc13_analysis as A
from components.compiler_construction import cc_arc13_decisions as D
from components.compiler_construction import cc_arc13_defuse as DU
from components.compiler_construction import cc_arc13_faults as FL
from components.compiler_construction import cc_arc13_model as MD
from components.compiler_construction.cc_arc11_model import ExecutionProgram

_STATE_ROOT = "cc_arc13_state"
DETAIL_ATTEMPTS = 3
ALL_MATCHED = "All predictions matched"
NOTHING_PRINTED = "(nothing printed)"
EMPTY_SET = "(the empty set)"


def instance_of(config: dict[str, Any] | None) -> str:
    return (config or {}).get("instance_id", "default")


def ns_key(instance_id: str, *parts: str) -> str:
    return "_".join((instance_id, "a13", *parts))


def state(instance_id: str) -> dict[str, Any]:
    return st.session_state.setdefault(_STATE_ROOT, {}).setdefault(instance_id, {})


def mark_done(instance_id: str, namespace: str) -> None:
    interaction_tracking.mark_interacted(instance_id, namespace)


def is_done(instance_id: str, namespace: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, namespace)


def done_caption(instance_id: str, namespace: str, text: str) -> None:
    if is_done(instance_id, namespace):
        st.caption(f"✓ {text}")


def show_source(source: str | None, title: str = "SOURCE") -> None:
    st.markdown(f"**{title}**")
    if not source:
        st.code("(this example is written directly in ForgeIR)", language=None)
        return
    st.code(chr(10).join(f"{i + 1:>2} | {ln}" for i, ln in enumerate(source.split(chr(10)))), language=None)


def show_program(program: ExecutionProgram, title: str = "ForgeIR", marks: dict[int, str] | None = None) -> None:
    """The instruction listing, each line prefixed with its block id (the unit analysis works on)."""
    st.markdown(f"**{title}**")
    if not len(program):
        st.code("(no instructions)", language=None)
        return
    marks = marks or {}
    g = DU.graph_of(program)
    st.code(chr(10).join(f"{n:>3}  {g.block_of(n):<3} {i.text()}" + (f"    ← {marks[n]}" if n in marks else "") for n, i in enumerate(program.instructions)), language=None)


def show_blocks(program: ExecutionProgram, title: str = "Control-flow graph (blocks and edges)") -> None:
    g = DU.graph_of(program)
    st.markdown(f"**{title}**")
    rows = [{"Block": b, "Instructions": f"{g.span(b).start}-{g.span(b).stop - 1}", "Predecessors": ", ".join(g.pred(b)) or "(none: entry)" if b == g.blocks[0] else ", ".join(g.pred(b)) or "(none)",
             "Successors": ", ".join(g.succ(b)) or "(none: exit)", "Reachable": "yes" if b in g.reachable else "NO"} for b in g.blocks]
    st.dataframe(rows, hide_index=True, width="stretch")


def fmt(facts, labels: dict[str, str] | None = None) -> str:
    """A fact set, shown in a deterministic sorted order (display order is never part of an answer)."""
    xs = sorted(facts, key=_natural)
    return "{" + ", ".join((labels or {}).get(x, x) for x in xs) + "}" if xs else "{ }"


def _natural(x: str):
    return [int(t) if t.isdigit() else t for t in re.split(r"(\d+)", x)]


# ---------------------------------------------------------------------------------------------------- choice / prediction
@dataclass(frozen=True)
class Item:
    label: str
    options: tuple[str, ...]
    correct: Any
    principle: str
    multi: bool = False


@dataclass(frozen=True)
class PItem:
    label: str
    options: tuple[str, ...]
    actual: str


_NUMERIC = re.compile(r"^-?\d+$")


def shown_order(label: str, options: tuple[str, ...]) -> list[str]:
    """The order options are DISPLAYED in. A stage author lists the options in whatever order is natural to write; showing them in that order would let the learner guess from the position of the answer. Items
    with three or more non-numeric options with a long text are therefore shown in a deterministic pseudo-random order (a hash of the question and the option: stable across reruns, independent of the answer).
    Numbers keep their numeric order, and short vocabularies (ids, SAFE / UNSAFE, yes / no) keep the author's order. The graded value is the option's text, never its position."""
    opts = list(options)
    if len(opts) < 3 or all(_NUMERIC.match(o) for o in opts) or max(len(o) for o in opts) <= 12:
        return opts
    return sorted(opts, key=lambda o: hashlib.sha1((label + "|" + o).encode("utf-8")).hexdigest())


def _norm(value: Any) -> Any:
    return tuple(sorted(value)) if isinstance(value, (list, tuple)) else value


def _is_correct(item: Item, value: Any) -> bool:
    if item.multi:
        return _norm(value) == tuple(sorted(item.correct))
    return value == item.correct


def choice_task(instance_id: str, name: str, items: list[Item], *, check_label: str = "Check my answers") -> bool:
    s = state(instance_id).setdefault(name, {"checked": {}, "solved": False})
    s.setdefault("fails", 0)
    detailed = len(items) < 4 or s["fails"] <= DETAIL_ATTEMPTS
    answers: dict[int, Any] = {}
    for k, it in enumerate(items, 1):
        wkey = ns_key(instance_id, name, f"item{k}")
        shown = shown_order(it.label, it.options)
        val = st.multiselect(it.label, shown, key=wkey) if it.multi else st.selectbox(it.label, shown, index=None, key=wkey, placeholder="Choose...")
        answers[k] = val
        rec = s["checked"].get(k)
        if detailed and rec is not None and rec["answer"] == _norm(val) and (not it.multi or val):
            st.caption(f"[item{k}:{'✓' if rec['ok'] else '✗'}] " + ("" if rec["ok"] else it.principle))
    if not detailed and s["checked"] and not s["solved"]:
        st.caption("[items:retry] Not yet correct. Per-item feedback is shown only for the first three attempts on a task of this size - from here, reason through each item instead of changing answers one at a time.")
    if st.button(check_label, key=ns_key(instance_id, name, "check")):
        if any((v is None) or (it.multi and not v) for it, v in zip(items, answers.values())):
            st.warning("Answer every item before checking.")
        else:
            for k, it in enumerate(items, 1):
                s["checked"][k] = {"answer": _norm(answers[k]), "ok": _is_correct(it, answers[k])}
            s["solved"] = all(r["ok"] for r in s["checked"].values()) and len(s["checked"]) == len(items)
            draft = tuple((k, str(_norm(answers[k]))) for k in sorted(answers))
            if not s["solved"] and draft != s.get("last_failed"):
                s["fails"] += 1
                s["last_failed"] = draft
            st.rerun()
    return bool(s["solved"])


def prediction_task(instance_id: str, name: str, items: list[PItem], reveal: Callable[[], None] | None = None, *, commit_label: str = "Lock my prediction and show the real result") -> bool:
    s = state(instance_id).setdefault(name, {"committed": None, "recon": None, "solved": False})
    locked = s["committed"] is not None
    picks: dict[int, Any] = {}
    for k, it in enumerate(items, 1):
        picks[k] = st.selectbox(it.label, shown_order(it.label, it.options), index=None, key=ns_key(instance_id, name, f"item{k}"), placeholder="Predict...", disabled=locked)
    if not locked:
        if st.button(commit_label, key=ns_key(instance_id, name, "commit")):
            if any(v is None for v in picks.values()):
                st.warning("Make every prediction before locking - the real result stays hidden until then.")
            else:
                s["committed"] = dict(picks)
                st.rerun()
        return False
    diffs: list[int] = []
    st.markdown("**Real result**")
    for k, it in enumerate(items, 1):
        predicted = s["committed"][k]
        match = predicted == it.actual
        if not match:
            diffs.append(k)
        st.caption(f"[item{k}:{'match' if match else 'differs'}] Item {k}: you predicted **{predicted}**; the real result is **{it.actual}**")
    if reveal is not None:
        reveal()
    st.markdown("**Reconcile**")
    options = [ALL_MATCHED] + [f"item {k}" for k in range(1, len(items) + 1)]
    correct = (ALL_MATCHED,) if not diffs else tuple(f"item {k}" for k in diffs)
    chosen = st.multiselect("Which of your predictions differed from the real result?", options, key=ns_key(instance_id, name, "recon"))
    rec = s["recon"]
    if rec is not None and rec["answer"] == _norm(chosen) and chosen:
        st.caption(f"[recon:{'✓' if rec['ok'] else '✗'}] " + ("" if rec["ok"] else "Compare each prediction with the real result above, one item at a time."))
    if st.button("Check my reconciliation", key=ns_key(instance_id, name, "reconcheck")):
        if not chosen:
            st.warning("Choose at least one option.")
        else:
            ok = _norm(chosen) == tuple(sorted(correct))
            s["recon"] = {"answer": _norm(chosen), "ok": ok}
            s["solved"] = s["solved"] or ok
            st.rerun()
    return bool(s["solved"])


def arrange_task(instance_id: str, name: str, items: list[tuple[str, str]], expected_order: list[str], *, check_label: str = "Check my order", hint: str = "Think about which step has to happen before which.") -> bool:
    s = state(instance_id).setdefault(name, {"order": [], "verdict": None, "solved": False, "fails": 0, "last_failed": None})
    labels = {k: lab for k, lab in items}
    rev = {lab: k for k, lab in items}
    remaining = [lab for k, lab in items if k not in s["order"]]
    if remaining:
        pick = st.selectbox("Next in the order", remaining, index=None, key=ns_key(instance_id, name, "pick", str(len(s["order"]))), placeholder="Choose the next one...")
        c1, c2 = st.columns(2)
        with c1:
            if st.button("Append", key=ns_key(instance_id, name, "append")):
                if pick is None:
                    st.warning("Choose an item to append.")
                else:
                    s["order"].append(rev[pick])
                    s["verdict"] = None
                    st.rerun()
        with c2:
            if s["order"] and st.button("Undo last", key=ns_key(instance_id, name, "undo")):
                s["order"].pop()
                s["verdict"] = None
                st.rerun()
    elif st.button("Undo last", key=ns_key(instance_id, name, "undo")):
        s["order"].pop()
        s["verdict"] = None
        st.rerun()
    st.markdown(f"**Your order - {len(s['order'])} of {len(items)}**")
    st.code(chr(10).join(f"{n + 1:>2}. {labels[k]}" for n, k in enumerate(s["order"])) or "(empty)", language=None)
    v = s["verdict"]
    if v is not None and not v["solved"]:
        st.caption("[order:✗] Not the order the evidence requires. " + hint if s["fails"] <= DETAIL_ATTEMPTS else "[order:retry] Not yet correct. Detailed feedback is shown only for the first three attempts.")
    elif v is not None:
        st.caption("[order:✓] This is the order the evidence requires.")
    if st.button(check_label, key=ns_key(instance_id, name, "check")):
        o = s["order"]
        v = {"solved": bool(o) and o == list(expected_order)}
        s["verdict"] = v
        s["solved"] = s["solved"] or v["solved"]
        if not v["solved"] and tuple(o) != s.get("last_failed"):
            s["fails"] += 1
            s["last_failed"] = tuple(o)
        st.rerun()
    return bool(s["solved"])


def grid_task(instance_id: str, name: str, rows: list[tuple[str, str]], cols: list[tuple[str, str, tuple[str, ...]]], truth: dict[tuple[str, str], str], *, check_label: str = "Check my table",
              principle: str = "Re-read the definition of the fact and the evidence for that row.") -> bool:
    """A table of selectboxes: one row per rid, one column per cid with its own option list. `truth` maps (rid, cid) -> the correct option."""
    s = state(instance_id).setdefault(name, {"verdict": None, "solved": False, "fails": 0, "last_failed": None})
    picks: dict[tuple[str, str], str | None] = {}
    for rid, rlabel in rows:
        st.markdown(f"**{rlabel}**")
        cs = st.columns(len(cols))
        for (cid, clabel, opts), c in zip(cols, cs):
            with c:
                picks[(rid, cid)] = st.selectbox(clabel, list(opts), index=None, key=ns_key(instance_id, name, "cell", rid, cid), placeholder="Choose...")
    v = s["verdict"]
    if v is not None and not v["solved"]:
        st.caption(f"[grid:✗] {v['wrong']} of {len(picks)} cells are wrong. {principle}" if s["fails"] <= DETAIL_ATTEMPTS else "[grid:retry] Not yet correct. Detailed feedback is shown only for the first three attempts.")
    elif v is not None:
        st.caption("[grid:✓] Every cell matches the model.")
    if st.button(check_label, key=ns_key(instance_id, name, "check")):
        if any(p is None for p in picks.values()):
            st.warning("Fill every cell before checking.")
        else:
            wrong = sum(1 for k, p in picks.items() if p != truth[k])
            s["verdict"] = {"solved": wrong == 0, "wrong": wrong}
            key = tuple(sorted(picks.items()))
            if wrong == 0:
                s["solved"] = True
            elif key != s.get("last_failed"):
                s["fails"] += 1
                s["last_failed"] = key
            st.rerun()
    return bool(s["solved"])


# ---------------------------------------------------------------------------------------------------- building SETS of facts
def fact_table_task(instance_id: str, name: str, rows: list[tuple[str, str]], options: tuple[str, ...], truth: dict[str, frozenset[str]], *, labels: dict[str, str] | None = None,
                    check_label: str = "Check my sets", principle: str = "Re-derive each set from the equation and the evidence of that row; a set is right only when it has every member and no extra one.") -> bool:
    """One multiselect per row; the learner builds each SET of facts. Graded as EXACT set equality against `truth` (computed by the caller from the model): a missing member, an extra member, a wrong
    identity - each makes the row wrong. The order the learner picks members in never matters. The expected sets are never displayed; a failed check says how many rows are wrong, not which members."""
    s = state(instance_id).setdefault(name, {"verdict": None, "solved": False, "fails": 0, "last_failed": None})
    labels = labels or {}
    picks: dict[str, tuple[str, ...]] = {}
    for rid, rlabel in rows:
        picks[rid] = tuple(st.multiselect(rlabel, list(options), key=ns_key(instance_id, name, "row", rid), format_func=lambda x: labels.get(x, x), placeholder="Choose the members (leave empty for the empty set)..."))
    v = s["verdict"]
    if v is not None and not v["solved"]:
        st.caption(f"[sets:✗] {v['wrong']} of {len(rows)} sets are wrong. {principle}" if s["fails"] <= DETAIL_ATTEMPTS else "[sets:retry] Not yet correct. Detailed feedback is shown only for the first three attempts.")
    elif v is not None:
        st.caption("[sets:✓] Every set matches the model.")
    if st.button(check_label, key=ns_key(instance_id, name, "check")):
        wrong = sum(1 for rid, _ in rows if frozenset(picks[rid]) != frozenset(truth[rid]))
        s["verdict"] = {"solved": wrong == 0, "wrong": wrong}
        key = tuple(sorted((r, tuple(sorted(p))) for r, p in picks.items()))
        if wrong == 0:
            s["solved"] = True
        elif key != s.get("last_failed"):
            s["fails"] += 1
            s["last_failed"] = key
        st.rerun()
    return bool(s["solved"])


# ---------------------------------------------------------------------------------------------------- the real worklist solver, operated by the learner
@dataclass(frozen=True)
class Session:
    ctx: A.Ctx
    state: A.SolverState
    program: ExecutionProgram
    kind: str
    boundary: str | None

    @property
    def done(self) -> bool:
        return self.state.done

    @property
    def steps(self) -> tuple[MD.StepRecord, ...]:
        return self.state.steps

    @property
    def last(self) -> MD.StepRecord | None:
        return self.state.steps[-1] if self.state.steps else None

    @property
    def pending(self) -> tuple[str, ...]:
        return self.state.pending

    @property
    def status(self) -> str:
        return self.state.stopped or "RUNNING"

    def result(self) -> MD.AnalysisResult:
        return A.result_of(self.ctx, self.state, self.boundary)

    def facts(self) -> dict[tuple[str, str], frozenset[str]]:
        """The block facts NOW (program-order IN / OUT), exactly as far as the solver has got."""
        fwd = self.ctx.direction == MD.FORWARD
        inp, outp = dict(self.state.inp), dict(self.state.outp)
        bin_, bout = (inp, outp) if fwd else (outp, inp)
        out = {(b, "IN"): bin_[b] for b in bin_}
        out.update({(b, "OUT"): bout[b] for b in bout})
        return out

    def peek(self) -> MD.StepRecord | None:
        """What PROCESS NEXT would do (the real solver's next step), without taking it. None when the solver is done."""
        if self.done:
            return None
        nxt = A.step(self.ctx, self.state)
        return nxt.steps[-1] if len(nxt.steps) > len(self.state.steps) else None


def fold_solver(program: ExecutionProgram, kind: str, actions: list, *, vars_policy: str = MD.VARS_SYMBOLS, boundary: str | None = None, policy: MD.AnalysisPolicy = A.FAITHFUL) -> Session:
    """Replay a learner's solver actions through the real solver. Pure: the same actions always give the same session."""
    ctx = A.make_ctx(program, kind, vars_policy, boundary, policy)
    st_ = A.initial_state(ctx)
    for act in actions:
        if act[0] == "step" and not st_.done:
            st_ = A.step(ctx, st_)
        elif act[0] == "run":
            while not st_.done:
                st_ = A.step(ctx, st_)
        elif act[0] == "reset":
            st_ = A.initial_state(ctx)
    return Session(ctx, st_, program, kind, boundary)


def solver_task(instance_id: str, name: str, program: ExecutionProgram, kind: str, goal: Callable[[Session], bool], *, goal_text: str, vars_policy: str = MD.VARS_SYMBOLS, boundary: str | None = None,
                policy: MD.AnalysisPolicy = A.FAITHFUL, allow_run: bool = True, show: Callable[[Session], None] | None = None) -> tuple[bool, Session]:
    """Operate the REAL worklist solver. PROCESS NEXT takes one step (a block is processed, and its dependents are enqueued if its fact changed); RUN TO THE FIXED POINT continues until the worklist is
    empty; RESET starts again."""
    s = state(instance_id).setdefault(name, {"actions": [], "solved": False})
    sess = fold_solver(program, kind, s["actions"], vars_policy=vars_policy, boundary=boundary, policy=policy)
    cols = st.columns(3 if allow_run else 2)
    with cols[0]:
        if st.button("Process next block", key=ns_key(instance_id, name, "step"), disabled=sess.done):
            s["actions"].append(("step",))
            st.rerun()
    if allow_run:
        with cols[1]:
            if st.button("Run to the fixed point", key=ns_key(instance_id, name, "run"), disabled=sess.done):
                s["actions"].append(("run",))
                st.rerun()
    with cols[2 if allow_run else 1]:
        if st.button("Reset the analysis", key=ns_key(instance_id, name, "reset")):
            s["actions"].append(("reset",))
            st.rerun()
    st.caption(f"Solver: **{sess.status}** · {sess.state.count} block processing(s) · pending {list(sess.pending) or 'none'}")
    if show is not None:
        show(sess)
    if not s["solved"] and goal(sess):
        s["solved"] = True
        st.rerun()
    st.caption(f"Goal: {goal_text}" + ("  ✓ reached" if s["solved"] else ""))
    return bool(s["solved"]), sess


# ---------------------------------------------------------------------------------------------------- repairing a faulty analysis
def fix_menu() -> dict[str, str]:
    """Every repair the lab offers (the right one and the wrong ones alike): label -> fix id."""
    return {label: fid for fid, (label, _) in FL.FIXES.items()}


def repair_task(instance_id: str, name: str, fb: FL.FaultBuild, *, goal_text: str = "repair the analysis so the real solver gives the facts the equations require",
                show: Callable[[MD.AnalysisResult, MD.Validation], None] | None = None) -> tuple[bool, tuple[str, ...]]:
    """Choose repairs from the menu (the right one among wrong ones). After every change the REAL solver re-runs under the repaired policy and the validator re-checks the equations. Solved when the
    re-run result equals the faithful analysis. A wrong repair is not told what to do instead; it is shown what the validator found."""
    s = state(instance_id).setdefault(name, {"fixes": [], "solved": False, "log": []})
    menu = fix_menu()
    pick = st.selectbox("Repair to apply", list(menu), index=None, key=ns_key(instance_id, name, "pick", str(len(s["fixes"]))), placeholder="Choose a repair...")
    c1, c2 = st.columns(2)
    with c1:
        if st.button("Apply the repair", key=ns_key(instance_id, name, "apply")):
            if pick is None:
                st.warning("Choose a repair first.")
            else:
                s["fixes"].append(menu[pick])
                res_after = FL.repaired_result(fb, s["fixes"])
                v = A.validate(fb.program, res_after)
                s["log"].append({"fix": menu[pick], "valid": v.valid, "codes": list(v.codes()), "matches": FL.repair_complete(fb, s["fixes"])})
                st.rerun()
    with c2:
        if s["fixes"] and st.button("Undo the last repair", key=ns_key(instance_id, name, "undo")):
            s["fixes"].pop()
            s["log"].pop()
            st.rerun()
    res = FL.repaired_result(fb, s["fixes"])
    val = A.validate(fb.program, res)
    for k, rec in enumerate(s["log"], 1):
        st.caption(f"[repair{k}:{'✓' if rec['matches'] else '✗'}] {FL.FIXES[rec['fix']][0]} - the re-run analysis " + ("satisfies the equations everywhere." if rec["valid"] else "still fails the check: " + ", ".join(rec["codes"][:3]) + "."))
    if show is not None:
        show(res, val)
    if s["fixes"] and not s["solved"] and FL.repair_complete(fb, s["fixes"]):
        s["solved"] = True
        st.rerun()
    st.caption(f"Goal: {goal_text}" + ("  ✓ reached" if s["solved"] else ""))
    return bool(s["solved"]), tuple(s["fixes"])


# ---------------------------------------------------------------------------------------------------- hypothetical edits (Sandbox-local)
def _fresh_temp(program: ExecutionProgram) -> str:
    nums = [int(m.group(1)) for i in program.instructions for t in ([i.defines()] if i.defines() is not None else []) for m in [re.fullmatch(r"t(\d+)", getattr(t, "name", ""))] if m]
    return f"t{max(nums, default=-1) + 1}"


def fold_use_edits(program: ExecutionProgram, edits: list[tuple[int, str]]) -> ExecutionProgram:
    """Apply hypothetical edits (insert, before instruction `at`, a READ of symbol `sid` into a fresh temporary) to a PRIVATE copy of the program. The original is never changed."""
    cur = program
    for at, sid in edits:
        cur = PR.edit(cur, af.Edit(af.INSERT, min(at, len(cur)), ir.read(_fresh_temp(cur), sid)))
    return cur


def use_edit_task(instance_id: str, name: str, program: ExecutionProgram, goal: Callable[[ExecutionProgram, ExecutionProgram], bool], *, goal_text: str, symbols: tuple[tuple[str, str], ...],
                  show: Callable[[ExecutionProgram, ExecutionProgram], None] | None = None) -> tuple[bool, ExecutionProgram]:
    """A HYPOTHETICAL use added in a Sandbox-local copy: choose a symbol and a position and insert a READ of it. This is a workspace edit, not an edit of your Compiler Forge program. The analysis of the
    ORIGINAL program is now STALE for the edited one, and the analysis of the edited program is computed again."""
    s = state(instance_id).setdefault(name, {"edits": [], "solved": False})
    edited = fold_use_edits(program, s["edits"])
    labels = {f"{label} ({sid})": sid for sid, label in symbols}
    c1, c2 = st.columns(2)
    with c1:
        pick = st.selectbox("Variable to read", list(labels), index=None, key=ns_key(instance_id, name, "sym", str(len(s["edits"]))), placeholder="Choose a variable...")
    with c2:
        at = st.selectbox("Insert the read before instruction", [str(n) for n in range(len(edited) + 1)], index=None, key=ns_key(instance_id, name, "at", str(len(s["edits"]))), placeholder="Choose a position...")
    b1, b2 = st.columns(2)
    with b1:
        if st.button("Insert the hypothetical read", key=ns_key(instance_id, name, "apply")):
            if pick is None or at is None:
                st.warning("Choose the variable and the position.")
            else:
                s["edits"].append((int(at), labels[pick]))
                st.rerun()
    with b2:
        if s["edits"] and st.button("Undo the last edit", key=ns_key(instance_id, name, "undo")):
            s["edits"].pop()
            st.rerun()
    st.caption("This is a hypothetical, Sandbox-local edit of a private copy - it does not change your Compiler Forge program." if s["edits"] else "No hypothetical edit yet.")
    if show is not None:
        show(program, edited)
    if s["edits"] and not s["solved"] and goal(program, edited):
        s["solved"] = True
        st.rerun()
    st.caption(f"Goal: {goal_text}" + ("  ✓ reached" if s["solved"] else ""))
    return bool(s["solved"]), edited


# ---------------------------------------------------------------------------------------------------- analysis-guided decisions
def decision_options(program: ExecutionProgram) -> dict[str, tuple[str, int]]:
    """Every decision the bridge can classify: label -> (rule, instruction). The label never says SAFE or UNSAFE - that is what the analysis decides."""
    out = {}
    for i, x in enumerate(program.instructions):
        if x.kind == "READ" and isinstance(x.a, ir.Sym) and program.cell_of(x.a.sid) is not None:
            out[f"instruction {i}: {x.text()} - replace the read by a constant (reaching definitions)"] = (D.GLOBAL_CONST, i)
        elif x.kind == "WRITE" and isinstance(x.a, ir.Sym) and program.cell_of(x.a.sid) is not None:
            out[f"instruction {i}: {x.text()} - remove the store (liveness)"] = (D.DEAD_STORE, i)
    return out


def decision_task(instance_id: str, name: str, program: ExecutionProgram, rd: MD.AnalysisResult, lv: MD.AnalysisResult, goal: Callable[[list], bool], *, goal_text: str,
                  show: Callable[[D.Judgement], None] | None = None) -> tuple[bool, list]:
    """Propose analysis-guided decisions one at a time. Each decision is classified from the supplied analysis results, its candidate is built by the Arc 12 rewriter and judged by Arc 12's evaluation
    against the UNCHANGED baseline. Unsafe decisions can be proposed too: the point is to see what the analysis and the machine say."""
    s = state(instance_id).setdefault(name, {"actions": [], "solved": False})
    opts = decision_options(program)
    pick = st.selectbox("Decision to propose", list(opts), index=None, key=ns_key(instance_id, name, "pick", str(len(s["actions"]))), placeholder="Choose a decision..." if opts else "(nothing to decide here)")
    c1, c2 = st.columns(2)
    with c1:
        if st.button("Propose this decision", key=ns_key(instance_id, name, "apply")):
            if pick is None:
                st.warning("Choose a decision first.")
            else:
                s["actions"].append(opts[pick])
                st.rerun()
    with c2:
        if s["actions"] and st.button("Undo the last proposal", key=ns_key(instance_id, name, "undo")):
            s["actions"].pop()
            st.rerun()
    jds = [D.judge(program, rule, i, rd if rule == D.GLOBAL_CONST else lv) for rule, i in s["actions"]]
    for k, (jd, (rule, i)) in enumerate(zip(jds, s["actions"]), 1):
        ev = jd.evaluation
        st.caption(f"[decision{k}:{jd.verdict}] {rule} at instruction {i}: {jd.check.classification}" + (f" - behavior {ev.behavior_status}, instructions {len(program)} → {len(jd.candidate)}" if ev is not None and jd.candidate is not None else ""))
    if show is not None and jds:
        show(jds[-1])
    if jds and not s["solved"] and goal(jds):
        s["solved"] = True
        st.rerun()
    st.caption(f"Goal: {goal_text}" + ("  ✓ reached" if s["solved"] else ""))
    return bool(s["solved"]), jds


# ---------------------------------------------------------------------------------------------------- the persisted contract, as the learner sees it
def program_of_record(rec: dict) -> ExecutionProgram | None:
    """Rebuild the program a stored verified analysis was run on: re-lower the source through the real pipeline, or re-parse the stored IR lines for an IR-level program."""
    try:
        if rec.get("source"):
            p = PR.prepare(rec["source"])
            return p.program if p.ready else None
        return PR.from_lines(list(rec.get("lines") or []), rec.get("id", ""))
    except Exception:  # noqa: BLE001 - a stored record that no longer rebuilds is stale, not a reason to fail the page
        return None


def last_analysis_freshness(ac: dict) -> str:
    last = ac.get("last_verified_analysis")
    if not last:
        return MD.UNVERIFIED
    rec = next((e for e in ac.get("verified_analyses") or [] if e.get("id") == last.get("id")), None)
    if rec is None:
        return MD.STALE
    program = program_of_record(rec)
    if program is None:
        return MD.STALE
    r = rec.get("record") or {}
    fresh = A.freshness(r, program, r.get("kind"), r.get("vars"))
    same = ac.get("verified_program_fingerprint") == r.get("program") and ac.get("verified_cfg_fingerprint") == r.get("cfg") and ac.get("analysis_fingerprint") == r.get("analysis")
    return fresh if same else MD.STALE


def analysis_ready(ac: dict) -> bool:
    """Ready means a verified analysis exists AND it is CURRENT for its program and graph AND the capstone review was filed - never mission completion alone."""
    return bool(ac.get("analysis_ready")) and ac.get("status") == "analysis_ready" and last_analysis_freshness(ac) == MD.CURRENT


def analysis_status_lines() -> list[str]:
    from components.compiler_construction import cc_forge_state as forge
    p = forge.ensure_project()
    ac = p.get("program_analysis_contract") or {}
    oc = p.get("optimization_contract") or {}
    return [
        "COMPILER FORGE",
        "├─ Frontend, intermediate representation, runtime storage, execution",
        f"├─ Optimization (Arc 12): {oc.get('status', 'not started')}",
        "├─ Program analysis (Arc 13)",
        f"│    ├─ Analysis engine: {ac.get('analysis_version') or 'not chosen yet'}",
        f"│    ├─ Analyses verified: {', '.join(ac.get('analysis_kinds') or []) or '-'}",
        f"│    ├─ Verified analyses on file: {len(ac.get('verified_analyses') or [])}",
        f"│    └─ Last verification: {(ac.get('last_verified_analysis') or {}).get('kind') or '-'} ({last_analysis_freshness(ac)})",
        "└─ Status",
        f"     └─ {'program analysis ready' if analysis_ready(ac) else 'program analysis: ' + str(ac.get('status', 'not started'))}",
    ]


def forge_status_panel() -> None:
    st.markdown("**Compiler Forge - current state (read from your persisted project)**")
    st.code(chr(10).join(analysis_status_lines()), language=None)
