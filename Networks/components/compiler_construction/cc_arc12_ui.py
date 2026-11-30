"""Compiler Construction Arc 12's shared interaction primitives.

Every graded Arc 12 stage is built from a small set of STRUCTURED task shapes. None shows an answer before the learner has committed; none reveals the answer after a wrong attempt
(only the PRINCIPLE being violated); every one is judged by the production optimizer, the Arc 9 validator and the Arc 11 machine - never by a script of its own.

  choice_task / prediction_task     per-item selectboxes; predict -> COMMIT (locks) -> the real result -> RECONCILE
  arrange_task / sequence_task / grid_task   order, build a sequence, fill a table - judged against the model
  machine_controls / machine_goal_task       operate a REAL ForgeMachine session (Step / Run / Reset)
  workbench_task      choose rewrites from the optimizer's REAL match list and apply them one at a time; the baseline is never overwritten
  edit_task           edit instructions by hand; after every edit the validator, the machine and the optimizer's comparison judge the result
  counterexample_task vary a literal of the baseline and compare both versions on the machine to find where a rewrite is wrong
  pass_order_task     choose the order of the passes and run the real pipeline
  run_pair_task       run the baseline and the candidate

Feedback policy (graduated, identical across tasks): the first three failed drafts of a task get principle-level feedback; afterwards only "not yet correct".
State lives under ONE namespaced root `cc_arc12_state` keyed by instance id; every widget key is `<instance>_a12_<name>_...`. Sessions store only a LIST OF ACTIONS (or a list of program
versions): everything displayed is recomputed from them, nothing is cached across instances.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

import streamlit as st

from components import interaction_tracking
from components.compiler_construction import cc_arc9_faults as af
from components.compiler_construction import cc_arc9_ir_model as ir
from components.compiler_construction import cc_arc11_machine as M
from components.compiler_construction import cc_arc11_model as MD11
from components.compiler_construction import cc_arc11_program as PR
from components.compiler_construction import cc_arc11_ui as U11
from components.compiler_construction import cc_arc12_equivalence as EQ
from components.compiler_construction import cc_arc12_faults as FL
from components.compiler_construction import cc_arc12_model as MD
from components.compiler_construction import cc_arc12_optimizer as O
from components.compiler_construction import cc_arc12_rules as R
from components.compiler_construction.cc_arc11_model import ExecutionProgram

_STATE_ROOT = "cc_arc12_state"
DETAIL_ATTEMPTS = 3
ALL_MATCHED = "All predictions matched"
NOTHING = "(nothing printed)"
UNDEFINED = "(undefined)"


def instance_of(config: dict[str, Any] | None) -> str:
    return (config or {}).get("instance_id", "default")


def ns_key(instance_id: str, *parts: str) -> str:
    return "_".join((instance_id, "a12", *parts))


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


def show_program(program: ExecutionProgram, title: str = "ForgeIR", marks: dict[int, str] | None = None) -> None:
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


def prediction_task(instance_id: str, name: str, items: list[PItem], reveal: Callable[[], None] | None = None, *, commit_label: str = "Lock my prediction and run it") -> bool:
    s = state(instance_id).setdefault(name, {"committed": None, "recon": None, "solved": False})
    locked = s["committed"] is not None
    picks: dict[int, Any] = {}
    for k, it in enumerate(items, 1):
        picks[k] = st.selectbox(it.label, list(it.options), index=None, key=ns_key(instance_id, name, f"item{k}"), placeholder="Predict...", disabled=locked)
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
        st.caption("[order:✗] Not the order the procedure requires. " + hint if s["fails"] <= DETAIL_ATTEMPTS else "[order:retry] Not yet correct. Detailed feedback is shown only for the first three attempts.")
    elif v is not None:
        st.caption("[order:✓] This is the order the procedure requires.")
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
              principle: str = "Re-read the pattern and the preconditions of the rule at that location.") -> bool:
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


# ---------------------------------------------------------------------------------------------------- machine sessions (the Arc 11 ForgeMachine, driven from Arc 12 state)
def get_session(instance_id: str, name: str, program: ExecutionProgram) -> U11.Session:
    s = state(instance_id).setdefault(name, {"actions": [], "breakpoints": [], "solved": False})
    return U11.fold_session(program, M.DEFAULT_POLICY, s["actions"], s["breakpoints"])


def machine_controls(instance_id: str, name: str, program: ExecutionProgram, *, allow_run: bool = True) -> U11.Session:
    s = state(instance_id).setdefault(name, {"actions": [], "breakpoints": [], "solved": False})
    sess = get_session(instance_id, name, program)
    cols = st.columns(3 if allow_run else 2)
    with cols[0]:
        if st.button("Step", key=ns_key(instance_id, name, "step"), disabled=not sess.state.running):
            s["actions"].append(("step",))
            st.rerun()
    if allow_run:
        with cols[1]:
            if st.button("Run to the end", key=ns_key(instance_id, name, "run"), disabled=not sess.state.running):
                s["actions"].append(("run", ()))
                st.rerun()
    with cols[2 if allow_run else 1]:
        if st.button("Reset", key=ns_key(instance_id, name, "reset")):
            s["actions"].append(("reset",))
            st.rerun()
    st.caption(f"Machine: **{MD11.STATUS_TEXT[sess.state.status]}** · pc {sess.state.pc} · {sess.state.step_count} completed step(s) · output {list(sess.state.output_text())}")
    return sess


def machine_goal_task(instance_id: str, name: str, program: ExecutionProgram, goal: Callable[[U11.Session], bool], *, goal_text: str, allow_run: bool = True,
                      show: Callable[[U11.Session], None] | None = None) -> tuple[bool, U11.Session]:
    sess = machine_controls(instance_id, name, program, allow_run=allow_run)
    s = state(instance_id)[name]
    if show is not None:
        show(sess)
    if not s["solved"] and goal(sess):
        s["solved"] = True
        st.rerun()
    st.caption(f"Goal: {goal_text}" + ("  ✓ reached" if s["solved"] else ""))
    return bool(s["solved"]), sess


# ---------------------------------------------------------------------------------------------------- run both versions
def run_pair_task(instance_id: str, name: str, baseline: ExecutionProgram, candidate: ExecutionProgram, *, labels: tuple[str, str] = ("the baseline", "the candidate")) -> bool:
    """Run each version on the real machine; solved once both have been run. What each run produced is shown from the machine's own result."""
    s = state(instance_id).setdefault(name, {"ran": [], "solved": False})
    c1, c2 = st.columns(2)
    for slot, (col, prog, label) in enumerate(((c1, baseline, labels[0]), (c2, candidate, labels[1]))):
        with col:
            if st.button(f"Run {label}", key=ns_key(instance_id, name, f"run{slot}")) and slot not in s["ran"]:
                s["ran"].append(slot)
                st.rerun()
            if slot in s["ran"]:
                run = O.run_of(prog)
                st.caption(f"{label}: **{MD11.STATUS_TEXT[run.final.status]}** · {run.final.step_count} steps · output {list(run.output)}")
    s["solved"] = s["solved"] or sorted(s["ran"]) == [0, 1]
    return bool(s["solved"])


# ---------------------------------------------------------------------------------------------------- the optimization workbench
@dataclass(frozen=True)
class WBStep:
    rule: str
    index: int
    aux: int
    classification: str
    forced: bool
    verdict: str
    behavior: str
    static_before: int
    static_after: int
    text_before: tuple[str, ...]
    text_after: tuple[str, ...]


@dataclass(frozen=True)
class WBSession:
    baseline: ExecutionProgram
    programs: tuple[ExecutionProgram, ...]       # programs[0] is the baseline; programs[-1] is the current candidate
    steps: tuple[WBStep, ...]                    # one per APPLIED rewrite
    ignored: int                                 # actions that named a location where the rule's pattern is absent
    result: O.OptimizationResult                 # the current program judged against the baseline

    @property
    def current(self) -> ExecutionProgram:
        return self.programs[-1]

    def applied(self, rule: str) -> int:
        return sum(1 for s in self.steps if s.rule == rule)


def fold_workbench(baseline: ExecutionProgram, actions: list) -> WBSession:
    """Replay a learner's workbench actions through the real optimizer. Pure: the same actions always give the same session. The baseline is never changed."""
    progs = [baseline]
    steps: list[WBStep] = []
    ignored = 0
    for act in actions:
        if act[0] == "apply":
            _, rule, index, aux = act
            cand = O.candidate(progs[-1], rule, index, aux)
            if cand is None:
                ignored += 1
                continue
            ev = O.evaluate_candidate(cand)
            steps.append(WBStep(rule, index, cand.check.match.aux, cand.check.classification, cand.forced, ev.verdict, ev.behavior_status, len(progs[-1]), len(cand.program), cand.transform.before, cand.transform.after))
            progs.append(cand.program)
        elif act[0] == "undo" and len(progs) > 1:
            progs.pop()
            steps.pop()
        elif act[0] == "reset":
            progs, steps = [baseline], []
    return WBSession(baseline, tuple(progs), tuple(steps), ignored, O.evaluate(baseline, progs[-1], None))


def match_label(program: ExecutionProgram, c: MD.Check, reveal: bool) -> str:
    m = c.match
    text = program.instructions[m.index].text()
    where = f"instruction {m.index}: {text}"
    extra = f" (using the write at {m.aux})" if m.aux >= 0 else ""
    return f"{where} - {MD.RULE_NAMES[m.rule_id]}{extra}" + (f" - {c.classification}" if reveal else "")


def workbench_task(instance_id: str, name: str, baseline: ExecutionProgram, goal: Callable[[WBSession], bool], *, goal_text: str, rules=MD.PASS_ORDER, reveal: bool = True,
                   show: Callable[[WBSession], None] | None = None) -> tuple[bool, WBSession]:
    """Apply rewrites one at a time from the optimizer's REAL match list for the CURRENT program. Safe and unsafe matches are both offered: applying an unsafe one builds the rewrite the rule
    would make anyway, and the real comparison shows what it did."""
    s = state(instance_id).setdefault(name, {"actions": [], "solved": False})
    sess = fold_workbench(baseline, s["actions"])
    matches = list(R.find(sess.current, rules))
    labels = {match_label(sess.current, c, reveal): c for c in matches}
    show_program(sess.current, f"Current program ({len(sess.steps)} rewrite(s) applied; the baseline is kept unchanged)")
    pick = st.selectbox("Rewrite to apply", list(labels), index=None, key=ns_key(instance_id, name, "pick", str(len(s["actions"]))),
                        placeholder="Choose a rewrite..." if matches else "(the optimizer finds nothing to rewrite here)")
    c1, c2, c3 = st.columns(3)
    with c1:
        if st.button("Apply the rewrite", key=ns_key(instance_id, name, "apply")):
            if pick is None:
                st.warning("Choose a rewrite first.")
            else:
                m = labels[pick].match
                s["actions"].append(("apply", m.rule_id, m.index, m.aux))
                st.rerun()
    with c2:
        if sess.steps and st.button("Undo the last rewrite", key=ns_key(instance_id, name, "undo")):
            s["actions"].append(("undo",))
            st.rerun()
    with c3:
        if st.button("Reset to the baseline", key=ns_key(instance_id, name, "reset")):
            s["actions"].append(("reset",))
            st.rerun()
    for k, step in enumerate(sess.steps, 1):
        flag = "" if not step.forced else " (the rule's preconditions did not all hold)"
        st.caption(f"[rewrite{k}:{step.verdict}] {MD.RULE_NAMES[step.rule]} at instruction {step.index}: {step.classification}{flag} - behavior {step.behavior}, instructions {step.static_before} → {step.static_after}")
    if show is not None:
        show(sess)
    if not s["solved"] and goal(sess):
        s["solved"] = True
        st.rerun()
    st.caption(f"Goal: {goal_text}" + ("  ✓ reached" if s["solved"] else ""))
    return bool(s["solved"]), sess


# ---------------------------------------------------------------------------------------------------- hand-editing a candidate
def _edit_options(baseline: ExecutionProgram):
    """The choices the instruction builder offers: the baseline's own temporaries, symbols and labels, plus every integer value the baseline's real run computes (so a hand-folded constant can be written)."""
    from dataclasses import replace as _replace
    opts = U11.build_options_for(baseline)
    run = O.run_of(baseline)
    values = [str(w.after) for e in run.events for w in e.writes if isinstance(w.after, int) and not isinstance(w.after, bool)]
    return _replace(opts, literals=tuple(dict.fromkeys(opts.literals + tuple(values) + ("0", "1"))))



def edit_task(instance_id: str, name: str, baseline: ExecutionProgram, start: ExecutionProgram, goal: Callable[[ExecutionProgram, O.OptimizationResult], bool], *, goal_text: str,
              show: Callable[[ExecutionProgram, O.OptimizationResult], None] | None = None) -> tuple[bool, ExecutionProgram]:
    """Edit the candidate ONE instruction at a time (replace / insert / delete). After every edit the Arc 9 validator, the Arc 11 machine and the optimizer's comparison with the unchanged
    baseline judge the result. The baseline is never edited."""
    s = state(instance_id).setdefault(name, {"versions": [start], "log": [], "solved": False})
    current: ExecutionProgram = s["versions"][-1]
    res = O.evaluate(baseline, current, None)
    show_program(current, f"Candidate (version {len(s['versions']) - 1})")
    st.caption(f"Judged against the unchanged baseline: **{res.verdict}** · validity {res.validation_status} · behavior {res.behavior_status} · {res.candidate_cost.static} instructions "
               f"(baseline {res.baseline_cost.static})" + (f" · {', '.join(res.validation_codes[:3])}" if res.validation_codes else ""))
    if show is not None:
        show(current, res)
    n = len(s["versions"])
    op = st.selectbox("Edit", [af.REPLACE, af.INSERT, af.DELETE], index=None, key=ns_key(instance_id, name, "op", str(n)), placeholder="Choose an edit...")
    at_opts = [f"{i}: {ins.text()}" for i, ins in enumerate(current.instructions)] if op != af.INSERT else [f"before {i}" for i in range(len(current) + 1)]
    where = st.selectbox("At", at_opts, index=None, key=ns_key(instance_id, name, "at", str(n)), placeholder="Choose the position...")
    built = None
    if op in (af.REPLACE, af.INSERT):
        from components.compiler_construction import cc_arc9_ui as a9
        built = a9.instruction_widgets(instance_id, name, f"_v{n}", _edit_options(baseline))
        if built is not None:
            st.code(built.text(), language=None)
    if st.button("Apply the edit", key=ns_key(instance_id, name, "apply")):
        if op is None or where is None or (op != af.DELETE and built is None):
            st.warning("Choose the edit, the position and (for replace / insert) complete the instruction.")
        else:
            at_ = int(where.split(":")[0]) if op != af.INSERT else int(where.split(" ")[1])
            e = af.Edit(op, at_, built)
            new = PR.edit(current, e)
            after = O.evaluate(baseline, new, None)
            s["versions"].append(new)
            s["log"].append({"edit": e.describe(), "before": res.verdict, "after": after.verdict, "valid": after.validation_status, "behavior": after.behavior_status})
            st.rerun()
    if len(s["versions"]) > 1 and st.button("Undo the last edit", key=ns_key(instance_id, name, "undo")):
        s["versions"].pop()
        s["log"].pop()
        st.rerun()
    for i, rec in enumerate(s["log"], 1):
        st.caption(f"[edit{i}:{rec['after']}] {rec['edit']} - {rec['before']} → {rec['after']}")
    if not s["solved"] and len(s["versions"]) > 1 and goal(current, res):
        s["solved"] = True
        st.rerun()
    st.caption(f"Goal: {goal_text}" + ("  ✓ reached" if s["solved"] else ""))
    return bool(s["solved"]), current


# ---------------------------------------------------------------------------------------------------- counterexamples
DOMAIN = (0, 1, 2, 3, 4, 5, 7, 9)


def counterexample_task(instance_id: str, name: str, inj: FL.Injection, *, need_agreement: bool = False) -> tuple[bool, tuple[FL.CounterRow, ...]]:
    """Pick one integer literal of the BASELINE and some values for it. For each value the same rewrite is rebuilt on the changed program and BOTH versions run on the machine. Solved once a
    value is found for which the rewrite changes the observable behavior (and, when `need_agreement`, one for which it does not)."""
    s = state(instance_id).setdefault(name, {"tries": [], "solved": False})
    lits = FL.varying_literals(inj.baseline)
    labels = {f"instruction {i}: {inj.baseline.instructions[i].text()}": i for i, _ in lits}
    pick = st.selectbox("Literal to vary", list(labels), index=None, key=ns_key(instance_id, name, "lit"), placeholder="Choose a literal...")
    vals = st.multiselect("Values to try", [str(v) for v in DOMAIN], key=ns_key(instance_id, name, "vals"))
    if st.button("Run both versions on these values", key=ns_key(instance_id, name, "go")):
        if pick is None or not vals:
            st.warning("Choose a literal and at least one value.")
        else:
            for v in vals:
                t = (labels[pick], int(v))
                if t not in s["tries"]:
                    s["tries"].append(t)
            st.rerun()
    rows: list[FL.CounterRow] = []
    table = []
    for li, v in s["tries"]:
        got = FL.counterexamples(inj, li, (v,))
        if got:
            rows.append(got[0])
            r = got[0]
            table.append({"Literal": inj.baseline.instructions[li].text(), "Value": v, "Baseline": f"{r.baseline.status} {list(r.baseline.output)}" + (f" {r.baseline.fault}" if r.baseline.fault else ""),
                          "Candidate": f"{r.candidate.status} {list(r.candidate.output)}" + (f" {r.candidate.fault}" if r.candidate.fault else ""), "Same behavior": "SAME" if r.equivalent else "DIFFERENT"})
    if table:
        st.dataframe(table, hide_index=True, width="stretch")
    diff = any(not r.equivalent for r in rows)
    same = any(r.equivalent for r in rows)
    s["solved"] = s["solved"] or (diff and (same or not need_agreement))
    st.caption("Goal: find a value for which the rewrite changes the observable behavior" + (" and one for which it does not" if need_agreement else "") + ("  ✓ reached" if s["solved"] else ""))
    return bool(s["solved"]), tuple(rows)


# ---------------------------------------------------------------------------------------------------- pass order
def pass_order_task(instance_id: str, name: str, program: ExecutionProgram, rules: tuple[str, ...], goal: Callable[[O.PipelineResult], bool], *, goal_text: str,
                    show: Callable[[O.PipelineResult], None] | None = None) -> tuple[bool, O.PipelineResult | None]:
    """Choose the ORDER of the passes (each rule used at most once), run the real bounded pipeline and read what happened. There is no 'best order' to find: the question is what the order did."""
    s = state(instance_id).setdefault(name, {"order": [], "ran": None, "solved": False})
    remaining = [r for r in rules if r not in s["order"]]
    pick = st.selectbox("Next pass", [MD.RULE_NAMES[r] for r in remaining], index=None, key=ns_key(instance_id, name, "pick", str(len(s["order"]))), placeholder="Choose a pass..." if remaining else "(all passes chosen)")
    c1, c2, c3 = st.columns(3)
    with c1:
        if st.button("Append the pass", key=ns_key(instance_id, name, "append")) and pick is not None:
            s["order"].append(next(r for r in rules if MD.RULE_NAMES[r] == pick))
            s["ran"] = None
            st.rerun()
    with c2:
        if s["order"] and st.button("Undo last pass", key=ns_key(instance_id, name, "undo")):
            s["order"].pop()
            s["ran"] = None
            st.rerun()
    with c3:
        if s["order"] and st.button("Run the pipeline", key=ns_key(instance_id, name, "run")):
            s["ran"] = list(s["order"])
            st.rerun()
    st.code(chr(10).join(f"{n + 1}. {MD.RULE_NAMES[r]}" for n, r in enumerate(s["order"])) or "(no passes chosen yet)", language=None)
    result = None
    if s["ran"]:
        result = O.optimize(program, tuple(s["ran"]))
        st.caption(f"Pipeline ({', '.join(s['ran'])}): {len(result.steps)} rewrite(s) in {result.rounds} round(s) · {len(program)} → {len(result.final)} instructions · {result.result.verdict}"
                   + (" · stable" if result.stable else " · not yet stable"))
        if show is not None:
            show(result)
        s["solved"] = s["solved"] or goal(result)
    st.caption(f"Goal: {goal_text}" + ("  ✓ reached" if s["solved"] else ""))
    return bool(s["solved"]), result


# ---------------------------------------------------------------------------------------------------- helpers shared by stages
def trace_rows(run: M.RunResult) -> list[dict]:
    return U11.trace_rows(run)


def output_text(run: M.RunResult) -> str:
    return ", ".join(run.output) if run.output else NOTHING


def optimization_status_lines() -> list[str]:
    from components.compiler_construction import cc_forge_state as forge
    p = forge.ensure_project()
    oc = p.get("optimization_contract") or {}
    ec = p.get("execution_contract") or {}
    return [
        "COMPILER FORGE",
        "├─ Frontend, intermediate representation, runtime storage",
        f"├─ Execution (Arc 11): {ec.get('status', 'not started')}",
        "├─ Optimization (Arc 12)",
        f"│    ├─ Optimizer: {oc.get('optimizer_version') or 'not chosen yet'}",
        f"│    ├─ Verified optimizations: {len(oc.get('verified_optimizations') or [])}",
        f"│    ├─ Rules applied: {', '.join(oc.get('applied_rules') or []) or '-'}",
        f"│    └─ Last verification: {oc.get('behavior_result') or '-'} ({last_optimization_freshness(oc)})",
        "└─ Status",
        f"     └─ {'optimization ready' if optimization_ready(oc) else 'optimization: ' + str(oc.get('status', 'not started'))}",
    ]


def candidate_of_record(rec: dict) -> tuple[ExecutionProgram, ExecutionProgram] | None:
    """Rebuild (baseline, candidate) from a stored verified optimization: the source is re-lowered through the real pipeline; the candidate is the stored instruction text (and scopes) over the SAME binding."""
    p = PR.prepare(rec["source"])
    if not p.ready:
        return None
    cand = rec.get("candidate") or {}
    try:
        instrs = tuple(ir.parse_line(x) for x in cand.get("lines", []))
    except Exception:  # noqa: BLE001 - a stored line that does not parse means the record is stale, not that the page should fail
        return None
    return p.program, O.with_instructions(p.program, instrs, tuple(cand["scopes"]) if cand.get("scopes") else None)


def last_optimization_freshness(oc: dict) -> str:
    last = oc.get("last_verified_optimization")
    if not last:
        return MD.UNVERIFIED
    rec = next((e for e in oc.get("verified_optimizations") or [] if e.get("id") == last.get("id")), None)
    if rec is None:
        return MD.STALE
    pair = candidate_of_record(rec)
    if pair is None:
        return MD.STALE
    base, cand = pair
    fresh = O.freshness(rec.get("record"), base, cand)
    same = (oc.get("verified_source_fingerprint") == rec["record"].get("source") and oc.get("verified_ir_fingerprint") == rec["record"].get("baseline_ir")
            and oc.get("candidate_fingerprint") == rec["record"].get("candidate_ir"))
    return fresh if same else MD.STALE


def optimization_ready(oc: dict) -> bool:
    """Ready means a verified optimization exists AND it is CURRENT AND the capstone review was filed - never mission completion alone."""
    return bool(oc.get("optimization_ready")) and oc.get("status") == "optimization_ready" and last_optimization_freshness(oc) == MD.CURRENT


def forge_status_panel() -> None:
    st.markdown("**Compiler Forge - current state (read from your persisted project)**")
    st.code(chr(10).join(optimization_status_lines()), language=None)
