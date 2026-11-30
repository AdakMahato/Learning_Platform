"""Compiler Construction Arc 11's shared interaction primitives.

Every graded Arc 11 stage is built from a small set of STRUCTURED task shapes. None shows an answer before the learner has committed; none reveals the answer after a
wrong attempt (only the PRINCIPLE being violated); every one is judged by a pure function over the real ForgeMachine, so a learner's draft is examined by the same
machine that executes the compiler's own program.

  choice_task / prediction_task      per-item selectboxes; predict -> COMMIT (locks) -> the real machine's result -> RECONCILE
  arrange_task                       put steps in order
  sequence_task                      build a sequence (executed pcs, output values) one element at a time; judged against the machine's real sequence
  grid_task                          fill a table (e.g. instruction kind x effect); judged cell by cell against the model
  snapshot_task                      reconstruct a full machine state (pc, status, storage, temps, output) after k steps
  machine_controls / machine_goal_task   operate a REAL machine session (Step / Run / Reset / breakpoints / state edits): the learner's actions are replayed through the
                                         machine, so the displayed state is always the state the model computes
  machine_repair_task                diagnose FIRST (first divergent step, failure category), then edit ONE instruction, then the real machine re-runs

Feedback policy (graduated, identical across tasks): the first three failed drafts of a task get principle-level feedback; afterwards only "not yet correct".
State lives under ONE namespaced root `cc_arc11_state` keyed by instance id; every widget key is `<instance>_a11_<name>_...`. A machine session stores only a LIST OF
ACTIONS (step, run, reset, edit): the state is recomputed by replaying them, so replay is deterministic by construction and nothing is cached across instances.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

import streamlit as st

from components import interaction_tracking
from components.compiler_construction import cc_arc9_faults as af
from components.compiler_construction import cc_arc9_ir_model as ir
from components.compiler_construction import cc_arc11_compare as C
from components.compiler_construction import cc_arc11_machine as M
from components.compiler_construction import cc_arc11_model as MD
from components.compiler_construction import cc_arc11_profile as P11
from components.compiler_construction import cc_arc11_program as PR
from components.compiler_construction.cc_arc11_model import ExecutionPolicy, ExecutionProgram, MachineState, value_text

_STATE_ROOT = "cc_arc11_state"
DETAIL_ATTEMPTS = 3
ALL_MATCHED = "All predictions matched"
UNDEFINED = "(undefined)"
NOTHING = "(nothing printed)"


def instance_of(config: dict[str, Any] | None) -> str:
    return (config or {}).get("instance_id", "default")


def ns_key(instance_id: str, *parts: str) -> str:
    return "_".join((instance_id, "a11", *parts))


def state(instance_id: str) -> dict[str, Any]:
    return st.session_state.setdefault(_STATE_ROOT, {}).setdefault(instance_id, {})


def mark_done(instance_id: str, namespace: str) -> None:
    interaction_tracking.mark_interacted(instance_id, namespace)


def is_done(instance_id: str, namespace: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, namespace)


def done_caption(instance_id: str, namespace: str, text: str) -> None:
    if is_done(instance_id, namespace):
        st.caption(f"✓ {text}")


def show_source(source: str, title: str = "SOURCE") -> None:
    st.markdown(f"**{title}**")
    st.code(chr(10).join(f"{i + 1:>2} | {ln}" for i, ln in enumerate(source.split(chr(10)))), language=None)


def show_program(program: ExecutionProgram, title: str = "ForgeIR (Arc 9)", marks: dict[int, str] | None = None) -> None:
    st.markdown(f"**{title}**")
    if not len(program):
        st.code("(no instructions)", language=None)
        return
    marks = marks or {}
    st.code(chr(10).join(f"{n:>3}  {i.text()}" + (f"    ← {marks[n]}" if n in marks else "") for n, i in enumerate(program.instructions)), language=None)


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
        val = st.multiselect(it.label, list(it.options), key=wkey) if it.multi else st.selectbox(it.label, list(it.options), index=None, key=wkey, placeholder="Choose...")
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


def prediction_task(instance_id: str, name: str, items: list[PItem], reveal: Callable[[], None] | None = None, *, commit_label: str = "Commit prediction and run the machine") -> bool:
    s = state(instance_id).setdefault(name, {"committed": None, "recon": None, "solved": False})
    locked = s["committed"] is not None
    picks: dict[int, Any] = {}
    for k, it in enumerate(items, 1):
        picks[k] = st.selectbox(it.label, list(it.options), index=None, key=ns_key(instance_id, name, f"item{k}"), placeholder="Predict...", disabled=locked)
    if not locked:
        if st.button(commit_label, key=ns_key(instance_id, name, "commit")):
            if any(v is None for v in picks.values()):
                st.warning("Make every prediction before committing - the machine's answer stays hidden until then.")
            else:
                s["committed"] = dict(picks)
                st.rerun()
        return False
    diffs: list[int] = []
    st.markdown("**Machine result**")
    for k, it in enumerate(items, 1):
        predicted = s["committed"][k]
        match = predicted == it.actual
        if not match:
            diffs.append(k)
        st.caption(f"[item{k}:{'match' if match else 'differs'}] Item {k}: you predicted **{predicted}**; the machine produced **{it.actual}**")
    if reveal is not None:
        reveal()
    st.markdown("**Reconcile**")
    options = [ALL_MATCHED] + [f"item {k}" for k in range(1, len(items) + 1)]
    correct = (ALL_MATCHED,) if not diffs else tuple(f"item {k}" for k in diffs)
    chosen = st.multiselect("Which of your predictions differed from the machine?", options, key=ns_key(instance_id, name, "recon"))
    rec = s["recon"]
    if rec is not None and rec["answer"] == _norm(chosen) and chosen:
        st.caption(f"[recon:{'✓' if rec['ok'] else '✗'}] " + ("" if rec["ok"] else "Compare each prediction with the machine's result above, one item at a time."))
    if st.button("Check my reconciliation", key=ns_key(instance_id, name, "reconcheck")):
        if not chosen:
            st.warning("Choose at least one option.")
        else:
            ok = _norm(chosen) == tuple(sorted(correct))
            s["recon"] = {"answer": _norm(chosen), "ok": ok}
            s["solved"] = s["solved"] or ok
            st.rerun()
    return bool(s["solved"])


def arrange_task(instance_id: str, name: str, items: list[tuple[str, str]], expected_order: list[str], *, check_label: str = "Check my order",
                 hint: str = "Think about which step has to happen before which.") -> bool:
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
        st.caption("[order:✗] Not the order the machine requires. " + hint if s["fails"] <= DETAIL_ATTEMPTS else "[order:retry] Not yet correct. Detailed feedback is shown only for the first three attempts.")
    elif v is not None:
        st.caption("[order:✓] This is the order the machine requires.")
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


# ---------------------------------------------------------------------------------------------------- sequence_task
def judge_sequence(candidate: list, expected: list) -> dict:
    n = next((k for k in range(min(len(candidate), len(expected))) if candidate[k] != expected[k]), None)
    return {"solved": list(candidate) == list(expected), "first_wrong": n, "length_ok": len(candidate) == len(expected)}


def sequence_task(instance_id: str, name: str, options: list[str], expected: list[str], *, label: str = "Next element", noun: str = "sequence", check_label: str = "Check my sequence",
                  principle: str = "Replay the machine in your head, one transition at a time, from the starting state.") -> bool:
    """Build a sequence one element at a time (e.g. the pcs the machine executes). Feedback names only that the sequence differs (and, early on, whether the length is right)."""
    s = state(instance_id).setdefault(name, {"seq": [], "verdict": None, "solved": False, "fails": 0, "last_failed": None})
    seq: list[str] = s["seq"]
    pick = st.selectbox(label, list(options), index=None, key=ns_key(instance_id, name, "pick", str(len(seq))), placeholder="Choose...")
    b1, b2, b3 = st.columns(3)
    with b1:
        if st.button("Append", key=ns_key(instance_id, name, "append")):
            if pick is None:
                st.warning("Choose an element to append.")
            else:
                seq.append(pick)
                s["verdict"] = None
                st.rerun()
    with b2:
        if seq and st.button("Undo last", key=ns_key(instance_id, name, "undo")):
            seq.pop()
            s["verdict"] = None
            st.rerun()
    with b3:
        if seq and st.button("Clear all", key=ns_key(instance_id, name, "clear")):
            seq.clear()
            s["verdict"] = None
            st.rerun()
    st.markdown(f"**Your {noun} - {len(seq)} element(s)**")
    st.code(", ".join(seq) or "(empty)", language=None)
    v = s["verdict"]
    if v is not None and not v["solved"]:
        st.caption(f"[seq:✗] This is not the {noun} the machine produces. " + ("The length is not right either. " if not v["length_ok"] else "") + principle if s["fails"] <= DETAIL_ATTEMPTS else
                   "[seq:retry] Not yet correct. Detailed feedback is shown only for the first three attempts.")
    elif v is not None:
        st.caption(f"[seq:✓] This is the {noun} the machine produces.")
    if st.button(check_label, key=ns_key(instance_id, name, "check")):
        if not seq:
            st.warning("Append at least one element first.")
        else:
            v = judge_sequence(list(seq), list(expected))
            s["verdict"] = v
            if v["solved"]:
                s["solved"] = True
            key = tuple(seq)
            if not v["solved"] and key != s.get("last_failed"):
                s["fails"] += 1
                s["last_failed"] = key
            st.rerun()
    return bool(s["solved"])


# ---------------------------------------------------------------------------------------------------- grid_task
def grid_task(instance_id: str, name: str, rows: list[tuple[str, str]], cols: list[tuple[str, str, tuple[str, ...]]], truth: dict[tuple[str, str], str], *,
              check_label: str = "Check my table", principle: str = "Re-read what the instruction does to the machine's data, storage, output and program counter.") -> bool:
    """A table of selectboxes: one row per rid, one column per cid with its own option list. `truth` maps (rid, cid) -> the correct option."""
    s = state(instance_id).setdefault(name, {"verdict": None, "solved": False, "fails": 0, "last_failed": None})
    picks: dict[tuple[str, str], str | None] = {}
    st.caption("  |  ".join(["row"] + [label for _, label, _ in cols]))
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
        st.caption("[grid:✓] Every cell matches the machine's semantics.")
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


# ---------------------------------------------------------------------------------------------------- snapshot_task
def value_choices(*values) -> tuple[str, ...]:
    """Distinct value texts (sorted numerically, booleans after integers) plus the undefined marker: the options for 'what does this location hold?'."""
    seen = {value_text(v) for v in values if v is not None}
    nums = sorted((x for x in seen if x.lstrip("-").isdigit()), key=int)
    return tuple(nums + sorted(x for x in seen if x not in nums) + [UNDEFINED])


def output_choices(final_output: tuple[str, ...]) -> tuple[str, ...]:
    """'What has been printed?' options: nothing, and every prefix of the program's full output (as comma-separated text)."""
    opts = [NOTHING] + [", ".join(final_output[:k]) for k in range(1, len(final_output) + 1)]
    return tuple(dict.fromkeys(opts))


def output_text_of(out: tuple[str, ...]) -> str:
    return ", ".join(out) if out else NOTHING


def snapshot_task(instance_id: str, name: str, program: ExecutionProgram, expected: MachineState, *, pc_options: tuple[str, ...], value_pool: tuple[str, ...],
                  out_options: tuple[str, ...], temp_names: tuple[str, ...], show_status: bool = True, check_label: str = "Check my snapshot") -> bool:
    """Reconstruct a full machine configuration. Fields: pc, status, the value at every symbol's location, every named temporary, and the output so far."""
    s = state(instance_id).setdefault(name, {"verdict": None, "solved": False, "fails": 0, "last_failed": None})
    picks: dict[str, str | None] = {}
    c1, c2 = st.columns(2)
    with c1:
        picks["pc"] = st.selectbox("pc (the instruction about to execute)", list(pc_options), index=None, key=ns_key(instance_id, name, "pc"), placeholder="Choose...")
    with c2:
        if show_status:
            picks["status"] = st.selectbox("status", [MD.STATUS_TEXT[x] for x in MD.STATUSES], index=None, key=ns_key(instance_id, name, "status"), placeholder="Choose...")
    st.markdown("**Storage** - the value held at each symbol's location")
    for sid, cell in program.symbol_cells:
        picks[f"loc {cell}"] = st.selectbox(f"{cell} (holds {sid})", list(value_pool), index=None, key=ns_key(instance_id, name, "loc", cell), placeholder="Choose...")
    if temp_names:
        st.markdown("**Temporaries**")
        for t in temp_names:
            picks[f"temp {t}"] = st.selectbox(t, list(value_pool), index=None, key=ns_key(instance_id, name, "tmp", t), placeholder="Choose...")
    picks["output"] = st.selectbox("output so far", list(out_options), index=None, key=ns_key(instance_id, name, "out"), placeholder="Choose...")
    truth = {"pc": str(expected.pc), "output": output_text_of(expected.output_text())}
    if show_status:
        truth["status"] = MD.STATUS_TEXT[expected.status]
    st_map, t_map = expected.storage_map(), expected.temp_map()
    for sid, cell in program.symbol_cells:
        truth[f"loc {cell}"] = value_text(st_map.get(cell)) if cell in st_map else UNDEFINED
    for t in temp_names:
        truth[f"temp {t}"] = value_text(t_map.get(t)) if t in t_map else UNDEFINED
    v = s["verdict"]
    if v is not None and not v["solved"]:
        st.caption(f"[snap:✗] {v['wrong']} of {len(picks)} fields do not match the machine's state after those steps. Replay the transitions one at a time from the starting state."
                   if s["fails"] <= DETAIL_ATTEMPTS else "[snap:retry] Not yet correct. Detailed feedback is shown only for the first three attempts.")
    elif v is not None:
        st.caption("[snap:✓] Every field matches the machine's state.")
    if st.button(check_label, key=ns_key(instance_id, name, "check")):
        if any(p is None for p in picks.values()):
            st.warning("Fill every field before checking.")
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


# ---------------------------------------------------------------------------------------------------- the machine session
@dataclass(frozen=True)
class Session:
    program: ExecutionProgram
    policy: ExecutionPolicy
    state: MachineState
    events: tuple
    states: tuple                       # states[k] = the state BEFORE event k; states[-1] = the current state
    breakpoints: tuple[int, ...]
    last_break: int | None
    edits: tuple[tuple[int, str], ...]  # (number of events when the edit happened, description)
    actions: int

    @property
    def steps(self) -> int:
        return self.state.step_count


def fold_session(program: ExecutionProgram, policy: ExecutionPolicy, actions: list, breakpoints=()) -> Session:
    """Replay a learner's actions through the machine. Pure: the same actions always give the same session."""
    cur = M.initial_state(program, policy)
    events: list = []
    states = [cur]
    last_break = None
    edits: list = []
    for act in actions:
        kind = act[0]
        if kind == "reset":
            cur = M.reset(program, policy)
            events, states, last_break, edits = [], [cur], None, []
        elif kind == "step":
            cur, ev = M.step(program, cur, policy)
            last_break = None
            if ev is not None:
                events.append(ev)
                states.append(cur)
            else:
                states[-1] = cur
        elif kind == "run":
            bps = frozenset(act[1])
            res = M.run(program, cur, policy, bps, skip_current_breakpoint=(last_break is not None and last_break == cur.pc))
            events += list(res.events)
            states += list(res.states[1:])
            states[len(states) - 1] = res.final
            cur, last_break = res.final, res.breakpoint
        elif kind == "set_pc":
            cur = M.set_pc(cur, act[1])
            states[-1] = cur
            edits.append((len(events), f"pc set to {act[1]}"))
            last_break = None
        elif kind == "set_temp":
            cur = M.set_temp(cur, act[1], act[2])
            states[-1] = cur
            edits.append((len(events), f"{act[1]} set to {value_text(act[2])}"))
        elif kind == "set_storage":
            cur = M.set_storage(cur, act[1], act[2])
            states[-1] = cur
            edits.append((len(events), f"{act[1]} set to {value_text(act[2])}"))
        elif kind == "clear_storage":
            cur = M.clear_storage(cur, act[1])
            states[-1] = cur
            edits.append((len(events), f"{act[1]} cleared"))
    return Session(program, policy, cur, tuple(events), tuple(states), tuple(sorted(breakpoints)), last_break, tuple(edits), len(actions))


def get_session(instance_id: str, name: str, program: ExecutionProgram, policy: ExecutionPolicy | None = None) -> Session:
    s = state(instance_id).setdefault(name, {"actions": [], "breakpoints": [], "solved": False})
    pol = ExecutionPolicy(s["max_steps"]) if s.get("max_steps") else (policy or M.DEFAULT_POLICY)
    return fold_session(program, pol, s["actions"], s["breakpoints"])


def machine_controls(instance_id: str, name: str, program: ExecutionProgram, *, policy: ExecutionPolicy | None = None, breakpoints: bool = False, budget_control: bool = False,
                     run_label: str = "Run", allow_run: bool = True) -> Session:
    """Render Step / Run / Reset (and optionally breakpoints and a step budget) for a machine session and return the CURRENT session."""
    s = state(instance_id).setdefault(name, {"actions": [], "breakpoints": [], "solved": False})
    if breakpoints:
        opts = [f"pc {n}: {i.text()}" for n, i in enumerate(program.instructions)]
        cur_labels = [opts[p] for p in s["breakpoints"] if p < len(opts)]
        chosen = st.multiselect("Breakpoints (the machine pauses BEFORE executing these)", opts, default=cur_labels, key=ns_key(instance_id, name, "bps"))
        s["breakpoints"] = sorted(opts.index(x) for x in chosen)
    if budget_control:
        base = (policy or M.DEFAULT_POLICY).max_steps
        s["max_steps"] = int(st.number_input("Step budget (max_steps)", min_value=1, max_value=500, value=int(s.get("max_steps") or min(base, 500)), step=1, key=ns_key(instance_id, name, "budget")))
    sess = get_session(instance_id, name, program, policy)
    cols = st.columns(4 if allow_run else 3)
    with cols[0]:
        if st.button("Step", key=ns_key(instance_id, name, "step"), disabled=not sess.state.running):
            s["actions"].append(("step",))
            st.rerun()
    if allow_run:
        with cols[1]:
            if st.button(run_label, key=ns_key(instance_id, name, "run"), disabled=not sess.state.running):
                s["actions"].append(("run", tuple(s["breakpoints"])))
                st.rerun()
    with cols[2 if allow_run else 1]:
        if st.button("Reset", key=ns_key(instance_id, name, "reset")):
            s["actions"].append(("reset",))
            st.rerun()
    with cols[3 if allow_run else 2]:
        if st.button("Replay", key=ns_key(instance_id, name, "replay"), help="Reset, then run again from the starting state"):
            s["actions"] += [("reset",), ("run", tuple(s["breakpoints"]))]
            st.rerun()
    label = MD.STATUS_TEXT[sess.state.status]
    st.caption(f"Machine: **{label}** · pc {sess.state.pc} · {sess.state.step_count} completed step(s)" + (f" · paused before pc {sess.last_break}" if sess.last_break is not None and sess.state.running else ""))
    return sess


def machine_goal_task(instance_id: str, name: str, program: ExecutionProgram, goal: Callable[[Session], bool], *, goal_text: str, policy: ExecutionPolicy | None = None,
                      breakpoints: bool = False, budget_control: bool = False, allow_run: bool = True, show: Callable[[Session], None] | None = None) -> tuple[bool, Session]:
    """Operate a real machine until `goal(session)` holds. Solved stays solved (a later Reset does not undo it)."""
    sess = machine_controls(instance_id, name, program, policy=policy, breakpoints=breakpoints, budget_control=budget_control, allow_run=allow_run)
    s = state(instance_id)[name]
    if show is not None:
        show(sess)
    if not s["solved"] and goal(sess):
        s["solved"] = True
        st.rerun()
    st.caption(f"Goal: {goal_text}" + ("  ✓ reached" if s["solved"] else ""))
    return bool(s["solved"]), sess


def machine_state_edit(instance_id: str, name: str, program: ExecutionProgram, sess: Session, *, what: str = "storage") -> None:
    """Edit one runtime value of the CURRENT machine state: a storage location (or a temporary). The edit is a recorded action, so replay reproduces it."""
    s = state(instance_id)[name]
    if what == "storage":
        cells = [f"{c} (holds {sid})" for sid, c in program.symbol_cells]
        pick = st.selectbox("Location to edit", cells, index=None, key=ns_key(instance_id, name, "ed_loc"), placeholder="Choose a location...")
    else:
        names = sorted(sess.state.temp_map(), key=MD.temp_key)
        pick = st.selectbox("Temporary to edit", names, index=None, key=ns_key(instance_id, name, "ed_tmp"), placeholder="Choose a temporary...") if names else None
    val = st.selectbox("New value", ["0", "1", "2", "3", "4", "5", "6", "7", "8", "9", "10", "12", "20", "true", "false"], index=None, key=ns_key(instance_id, name, "ed_val"), placeholder="Choose a value...")
    if st.button("Set the value", key=ns_key(instance_id, name, "ed_apply")):
        if pick is None or val is None:
            st.warning("Choose what to edit and the new value.")
        else:
            v = True if val == "true" else False if val == "false" else int(val)
            if what == "storage":
                s["actions"].append(("set_storage", pick.split(" ")[0], v))
            else:
                s["actions"].append(("set_temp", pick, v))
            st.rerun()


def machine_pc_edit(instance_id: str, name: str, program: ExecutionProgram, sess: Session) -> None:
    """Set the pc of the CURRENT machine state (including values outside the program). A recorded action, so replay reproduces it."""
    s = state(instance_id)[name]
    opts = [str(n) for n in range(len(program) + 1)] + ["-1", str(len(program) + 3)]
    pick = st.selectbox("Set the pc to", opts, index=None, key=ns_key(instance_id, name, "pc_val"), placeholder="Choose a pc...")
    if st.button("Set the pc", key=ns_key(instance_id, name, "pc_apply")):
        if pick is None:
            st.warning("Choose a pc value.")
        else:
            s["actions"].append(("set_pc", int(pick)))
            st.rerun()


# ---------------------------------------------------------------------------------------------------- repair (diagnose first)
def build_options_for(program: ExecutionProgram, extra_temps: int = 2):
    from components.compiler_construction import cc_arc9_ui as a9
    unit = ir.IRUnit(tuple(program.instructions), tuple(ir.SymbolInfo(sid, sid, "int", "") for sid, _ in program.symbol_cells))
    return a9.options_for(unit, extra_temps=extra_temps)


def repair_complete(canonical: ExecutionProgram, current: ExecutionProgram, policy: ExecutionPolicy = M.DEFAULT_POLICY) -> bool:
    """A repair is complete when the machine re-runs the current program to the SAME execution behavior as the canonical program AND the instructions equal the
    canonical ones up to temporary / label renaming (so deleting a faulty instruction that happens not to change this run's output is not a repair)."""
    if not ir.equivalent(tuple(canonical.instructions), tuple(current.instructions)):
        return False
    a, b = P11.analyze_program(canonical, policy), P11.analyze_program(current, policy)
    return C.behavior(b.run) == C.behavior(a.run) and a.run.status == b.run.status


def trace_rows(run: M.RunResult) -> list[dict]:
    """A compact trace table: step, pc, instruction, what it changed and the pc afterwards."""
    rows = []
    for e in run.events:
        eff = [f"{w.target} ← {value_text(w.after)}" for w in e.writes] + [f"output {value_text(x)}" for x in e.output]
        if e.branch is not None:
            eff.append(f"{e.branch.cond}={value_text(e.branch.value)} → {e.branch.selected}")
        if e.fault is not None:
            eff.append(f"FAULT {e.fault.code}")
        rows.append({"Step": e.step, "pc": e.pc_before, "Instruction": e.instruction or "(none)", "Effect": "; ".join(eff) or "-", "pc after": e.pc_after})
    return rows


def _first_divergent_step(canonical: ExecutionProgram, broken: ExecutionProgram, policy: ExecutionPolicy) -> int | None:
    a, b = M.execute(canonical, policy), M.execute(broken, policy)
    return C.first_divergence(b, a)


def diagnosis_items(canonical: ExecutionProgram, broken: ExecutionProgram, policy: ExecutionPolicy) -> tuple[list[Item], int | None, str | None]:
    expected = M.execute(canonical, policy)
    actual = M.execute(broken, policy)
    k = C.first_divergence(actual, expected)
    cat = C.classify_failure(actual, expected)
    n = max(len(actual.events), len(expected.events)) + 1
    steps = tuple(f"step {i}" for i in range(n))
    return ([Item("Diagnosis 1 - at which step does the broken execution FIRST differ from the expected execution? (Compare the two traces above.)", steps, f"step {k}" if k is not None else steps[0],
                  "Walk both traces from step 0; the first step whose instruction, state change, output or next pc differs is the divergence. Everything before it is identical."),
             Item("Diagnosis 2 - how does the broken execution fail?", tuple(MD.INCIDENT_CATEGORIES), cat or MD.TRACE_MISMATCH,
                  "Look at the final status: a FAULTED machine names its fault category; a machine that halts normally but printed different values differs in its output; one that halts with the right output but took different steps differs only in its trace; one that never finishes within its budget ran out of steps.")],
            k, cat)


def machine_repair_task(instance_id: str, name: str, canonical: ExecutionProgram, broken: ExecutionProgram, *, policy: ExecutionPolicy | None = None, diagnose: bool = True) -> tuple[bool, ExecutionProgram]:
    """Diagnose FIRST (first divergent step, failure category), then apply ONE edit at a time; after every edit the real machine re-runs the program."""
    pol = policy or M.DEFAULT_POLICY
    s = state(instance_id).setdefault(name, {"versions": [broken], "log": [], "solved": False})
    current: ExecutionProgram = s["versions"][-1]
    an = P11.analyze_program(current, pol)
    exp = M.execute(canonical, pol)
    show_program(current, f"ForgeIR (version {len(s['versions']) - 1})")
    st.caption(f"Machine re-run: **{MD.STATUS_TEXT[an.run.status]}** · {an.run.final.step_count} completed step(s) · output {list(an.run.output)}"
               + (f" · fault {an.run.final.fault.code} at step {an.run.final.fault.step}, pc {an.run.final.fault.pc}" if an.run.final.fault else ""))
    st.caption(f"[evidence] The expected execution halts after {exp.final.step_count} step(s) with output {list(exp.output)}.")
    with st.expander("Compare the two executions step by step", expanded=True):
        c1, c2 = st.columns(2)
        with c1:
            st.markdown("**Expected execution** (what the intended program does)")
            st.dataframe(trace_rows(exp), hide_index=True, width="stretch")
        with c2:
            st.markdown("**This program's execution**")
            st.dataframe(trace_rows(an.run), hide_index=True, width="stretch")
    if diagnose:
        items, k_first, cat = diagnosis_items(canonical, broken, pol)
        if not choice_task(instance_id, name + "_diag", items, check_label="Check my diagnosis"):
            st.caption("The edit controls unlock once the diagnosis is correct.")
            return bool(s["solved"]), current
    st.markdown("**Repair - apply ONE edit, then the real machine re-runs**")
    n = len(s["versions"])
    op = st.selectbox("Edit", [af.REPLACE, af.INSERT, af.DELETE], index=None, key=ns_key(instance_id, name, "op", str(n)), placeholder="Choose an edit...")
    at_opts = [f"{i}: {ins.text()}" for i, ins in enumerate(current.instructions)] if op != af.INSERT else [f"before {i}" for i in range(len(current) + 1)]
    where = st.selectbox("At", at_opts, index=None, key=ns_key(instance_id, name, "at", str(n)), placeholder="Choose the position...")
    built = None
    if op in (af.REPLACE, af.INSERT):
        from components.compiler_construction import cc_arc9_ui as a9
        built = a9.instruction_widgets(instance_id, name, f"_v{n}", build_options_for(canonical))
        if built is not None:
            st.code(built.text(), language=None)
    if st.button("Apply the edit and re-run", key=ns_key(instance_id, name, "apply")):
        if op is None or where is None or (op != af.DELETE and built is None):
            st.warning("Choose the edit, the position and (for replace / insert) complete the instruction.")
        else:
            at_ = int(where.split(":")[0]) if op != af.INSERT else int(where.split(" ")[1])
            edit = af.Edit(op, at_, built)
            new = PR.edit(current, edit)
            after = P11.analyze_program(new, pol)
            ok = repair_complete(canonical, new, pol)
            s["versions"].append(new)
            s["log"].append({"edit": edit.describe(), "before": an.run.final.fault.code if an.run.final.fault else an.status, "after": after.run.final.fault.code if after.run.final.fault else after.status,
                             "status_before": an.run.status, "status_after": after.run.status, "verified": ok, "output_after": list(after.run.output),
                             "evidence": {"before_text": [i.text() for i in current.instructions[max(0, at_ - 1):at_ + 2]], "after_text": [i.text() for i in new.instructions[max(0, at_ - 1):at_ + 2]]}})
            st.rerun()
    if len(s["versions"]) > 1 and st.button("Undo the last edit", key=ns_key(instance_id, name, "undo")):
        s["versions"].pop()
        s["log"].pop()
        st.rerun()
    for i, rec in enumerate(s["log"], 1):
        st.caption(f"[fix{i}:{'VERIFIED' if rec['verified'] else rec['status_after']}] {rec['edit']} - machine result {rec['before']} → {rec['after']}")
    s["solved"] = s["solved"] or (len(s["versions"]) > 1 and repair_complete(canonical, current, pol))
    return bool(s["solved"]), current


# ---------------------------------------------------------------------------------------------------- Forge status
def last_execution_freshness(ec: dict) -> str:
    """Is the recorded last verified execution still CURRENT? The stored source is re-run through the real pipeline and its program / IR / storage fingerprints are compared with the
    fingerprints stored at verification time; anything else is STALE (the recording must not pose as a current execution)."""
    last = ec.get("last_verified_execution")
    if not last:
        return P11.UNVERIFIED
    rec = next((e for e in ec.get("verified_executions") or [] if e.get("id") == last.get("id")), None)
    if rec is None:
        return P11.STALE
    an = P11.analyze(rec["source"])
    if an is None:
        return P11.STALE
    fp = PR.fingerprints(an.program)
    same = (ec.get("verified_program_fingerprint") == fp["source"] and ec.get("verified_ir_fingerprint") == fp["ir"] and ec.get("storage_map_fingerprint") == fp["storage"])
    return P11.CURRENT if same else P11.STALE


def forge_status_lines() -> list[str]:
    from components.compiler_construction import cc_forge_state as forge
    p = forge.ensure_project()
    ec = p.get("execution_contract") or {}
    rc = p.get("runtime_storage_contract") or {}
    return [
        "COMPILER FORGE",
        "├─ Frontend",
        f"│    ├─ Semantic analysis (Arc 7): {p['semantic_contract']['status']}",
        f"│    └─ Information flow (Arc 8): {p['attribute_flow_contract']['status']}",
        f"├─ Intermediate representation (Arc 9): {p['ir_contract']['status']}",
        f"├─ Runtime storage (Arc 10): {rc.get('status', 'not started')}",
        "├─ Execution (Arc 11)",
        f"│    ├─ Machine: {ec.get('model_version') or 'not chosen yet'}",
        f"│    ├─ Verified executions: {len(ec.get('verified_executions') or [])}",
        f"│    └─ Last execution: {ec.get('last_execution_status') or '-'} ({last_execution_freshness(ec)})",
        "└─ Status",
        f"     └─ {'execution ready' if ec.get('status') == 'execution_ready' else 'execution: ' + str(ec.get('status', 'not started'))}",
    ]


def forge_status_panel() -> None:
    st.markdown("**Compiler Forge - current state (read from your persisted project)**")
    st.code(chr(10).join(forge_status_lines()), language=None)
