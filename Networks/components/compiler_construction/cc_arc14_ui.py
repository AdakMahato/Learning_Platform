"""Compiler Construction Arc 14's shared interaction primitives.

Every graded Arc 14 stage is built from a small set of STRUCTURED task shapes. None shows an answer before the learner has committed; none reveals the answer after a wrong attempt (only the PRINCIPLE being
violated); every one is judged by the production backend (ForgeCPU, the code generator, the register allocator, the equivalence check) and the Arc 11 / 12 / 13 engines - never by a script of its own.

  choice_task / prediction_task     per-item selectboxes; predict -> COMMIT (locks) -> the real result -> RECONCILE
  arrange_task / grid_task          order, fill a table - judged against the model
  fact_table_task                   one multiselect per row: the learner builds each SET of facts; graded as exact set equality (order is never part of the answer)
  machine_task                      operate the REAL ForgeCPU: STEP / RUN / RESET; the session is folded from a list of actions
  assemble_task                     build a ForgeASM program instruction by instruction from structured controls (no free text parsing), run it and have the real machine judge it
  repair_task                       a real backend fault: choose a boundary and a mode, the real backend is rebuilt under the repaired configuration and the real equivalence check judges it

Feedback policy (graduated, identical across tasks): the first three failed drafts of a task get principle-level feedback; afterwards only "not yet correct".
State lives under ONE namespaced root `cc_arc14_state` keyed by instance id; every widget key is `<instance>_a14_<name>_...`. Sessions store only a LIST OF ACTIONS: everything displayed is recomputed from
them, nothing is cached across instances.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, replace
from typing import Any, Callable

import streamlit as st

from components import interaction_tracking
from components.compiler_construction import cc_arc9_ir_model as ir
from components.compiler_construction import cc_arc11_program as PR
from components.compiler_construction import cc_arc14_isa as ISA
from components.compiler_construction import cc_arc14_machine as MC
from components.compiler_construction.cc_arc11_model import ExecutionProgram

_STATE_ROOT = "cc_arc14_state"
DETAIL_ATTEMPTS = 3
ALL_MATCHED = "All predictions matched"
NOTHING_PRINTED = "(nothing printed)"
EMPTY_SET = "(the empty set)"


def instance_of(config: dict[str, Any] | None) -> str:
    return (config or {}).get("instance_id", "default")


def ns_key(instance_id: str, *parts: str) -> str:
    return "_".join((instance_id, "a14", *parts))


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
    """The order options are DISPLAYED in. A stage author lists the options in whatever order is natural to write (often the right one first); showing them in that order would let the learner guess from the
    position of the answer. Every list with a non-numeric option is therefore shown in a deterministic pseudo-random order (a hash of the question and the option: stable across reruns, independent of the
    answer). Numbers keep their numeric order. The graded value is the option's text, never its position."""
    opts = list(options)
    if opts and all(_NUMERIC.match(o) for o in opts):
        return sorted(opts, key=int)
    if len(opts) < 2:
        return opts
    return sorted(opts, key=lambda o: hashlib.sha1((label + "|" + o).encode("utf-8")).hexdigest())


def mixed(label: str, options: tuple[str, ...]) -> tuple[str, ...]:
    """The same pseudo-random order for a list that is not an answer list of choice_task (the options of a fact table, for instance)."""
    return tuple(shown_order(label, tuple(options)))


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
                picks[(rid, cid)] = st.selectbox(clabel, shown_order(f"{name}|{rid}|{cid}", tuple(opts)), index=None, key=ns_key(instance_id, name, "cell", rid, cid), placeholder="Choose...")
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


# ---------------------------------------------------------------------------------------------------- showing programs and machine state
def show_ir(program: ExecutionProgram, title: str = "ForgeIR", marks: dict[int, str] | None = None) -> None:
    """The IR listing, each line numbered by its position (the index every later artifact refers to)."""
    st.markdown(f"**{title}**")
    if not len(program):
        st.code("(no instructions)", language=None)
        return
    marks = marks or {}
    st.code(chr(10).join(f"{n:>3}  {i.text()}" + (f"    <- {marks[n]}" if n in marks else "") for n, i in enumerate(program.instructions)), language=None)


def show_asm(items, title: str = "ForgeASM", *, pc: int | None = None, marks: dict[int, str] | None = None) -> None:
    """A ForgeASM listing: labels on their own lines, instructions numbered by the PC that selects them; `pc` marks the instruction the machine is about to execute."""
    st.markdown(f"**{title}**")
    items = list(items)
    if not items:
        st.code("(empty listing)", language=None)
        return
    marks, out, n = marks or {}, [], 0
    for it in items:
        if isinstance(it, ISA.Label):
            out.append(f"     {it.name}:")
        else:
            out.append(f"{'>>' if pc == n else '  '} {n:>3}  {it.text()}" + (f"    ; {marks[n]}" if n in marks else ""))
            n += 1
    st.code(chr(10).join(out), language=None)


def register_rows(state: MC.State) -> list[dict]:
    return [{"Register": r, "Value": "(not written yet)" if state.reg(r) is None else str(state.reg(r))} for r in ISA.REGISTERS]


def memory_rows(state: MC.State) -> list[dict]:
    return [{"Location": k, "Value": str(v)} for k, v in state.mem] or [{"Location": "(nothing stored yet)", "Value": ""}]


def show_state(state: MC.State, *, last: MC.Event | None = None) -> dict:
    """PC, status, registers, memory and output of one machine state. Returns what it displayed."""
    c1, c2 = st.columns(2)
    with c1:
        st.markdown("**Registers**")
        st.dataframe(register_rows(state), hide_index=True, width="stretch")
    with c2:
        st.markdown("**Memory**")
        st.dataframe(memory_rows(state), hide_index=True, width="stretch")
    out = state.output_text()
    st.caption(f"PC {state.pc} · status **{MC.STATUS_TEXT[state.status]}** · {state.steps} step(s) · output: {', '.join(out) if out else NOTHING_PRINTED}"
               + (f" · fault {state.fault.code}: {state.fault.message}" if state.fault else ""))
    if last is not None:
        st.caption(f"Last step: `{last.text}`" + (f" · branch {last.branch}" if last.branch else "") + (f" · wrote {', '.join(f'{p} = {a}' for p, b, a in last.writes if p != 'PC')}" if any(p != "PC" for p, _, _ in last.writes) else ""))
    return {"pc": state.pc, "status": state.status, "steps": state.steps, "output": out, "registers": {r: state.reg(r) for r in ISA.REGISTERS}, "memory": dict(state.mem), "fault": state.fault.code if state.fault else None}


# ---------------------------------------------------------------------------------------------------- operating the real ForgeCPU
@dataclass(frozen=True)
class MachineSession:
    items: tuple
    program: ISA.Assembled
    state: MC.State
    events: tuple
    issues: tuple

    @property
    def done(self) -> bool:
        return self.state.status != MC.RUNNING or bool(self.issues)

    @property
    def last(self) -> MC.Event | None:
        return self.events[-1] if self.events else None


def fold_machine(items, actions: list, *, memory: dict | None = None, registers: dict | None = None, inputs: tuple = (), max_steps: int = 2000) -> MachineSession:
    """Replay a learner's machine actions. Pure: the same actions always give the same session."""
    prog, state, events, issues = MC.fold(list(items), actions, memory, registers, inputs, max_steps)
    return MachineSession(tuple(items), prog, state, events, tuple(issues))


def machine_task(instance_id: str, name: str, items, goal: Callable[[MachineSession], bool], *, goal_text: str, memory: dict | None = None, registers: dict | None = None, inputs: tuple = (),
                 show: Callable[[MachineSession], None] | None = None) -> tuple[bool, MachineSession]:
    """Operate the REAL ForgeCPU. STEP executes one instruction; RUN continues until the machine stops; RESET starts again."""
    s = state(instance_id).setdefault(name, {"actions": [], "solved": False})
    sess = fold_machine(items, s["actions"], memory=memory, registers=registers, inputs=inputs)
    c = st.columns(3)
    with c[0]:
        if st.button("Step one instruction", key=ns_key(instance_id, name, "step"), disabled=sess.done):
            s["actions"].append(("step",))
            st.rerun()
    with c[1]:
        if st.button("Run until it stops", key=ns_key(instance_id, name, "run"), disabled=sess.done):
            s["actions"].append(("run",))
            st.rerun()
    with c[2]:
        if st.button("Reset the machine", key=ns_key(instance_id, name, "reset")):
            s["actions"].append(("reset",))
            st.rerun()
    for it in sess.issues[:2]:
        st.warning(f"The listing cannot run: {it.message}")
    show_asm(items, "Program", pc=sess.state.pc if not sess.done else None)
    show_state(sess.state, last=sess.last)
    if show is not None:
        show(sess)
    if not s["solved"] and goal(sess):
        s["solved"] = True
        st.rerun()
    st.caption(f"Goal: {goal_text}" + ("  ✓ reached" if s["solved"] else ""))
    return bool(s["solved"]), sess


# ---------------------------------------------------------------------------------------------------- assembling a program from structured controls
THREE_FORM, TWO_FORM = tuple(ISA.THREE), tuple(ISA.TWO)
LABEL_ITEM = "(a label line)"


def _builder_item(op: str, vals: dict[str, Any]):
    if op == LABEL_ITEM:
        return ISA.Label(vals["label"])
    if op == "LI":
        return ISA.li(vals["rd"], int(vals["imm"]))
    if op in TWO_FORM:
        return ISA.op2(op, vals["rd"], vals["ra"])
    if op in THREE_FORM:
        return ISA.op3(op, vals["rd"], vals["ra"], vals["rb"])
    if op == "LOAD":
        return ISA.load(vals["rd"], vals["loc"])
    if op == "STORE":
        return ISA.store(vals["loc"], vals["ra"])
    if op == "JMP":
        return ISA.jmp(vals["label"])
    if op == "BRZ":
        return ISA.brz(vals["ra"], vals["label"])
    if op == "PRINT":
        return ISA.print_(vals["ra"], vals.get("ty") or "int")
    if op == "HALT":
        return ISA.halt()
    raise KeyError(op)


def _builder_fields(op: str) -> tuple[str, ...]:
    return {LABEL_ITEM: ("label",), "LI": ("rd", "imm"), "LOAD": ("rd", "loc"), "STORE": ("loc", "ra"), "JMP": ("label",), "BRZ": ("ra", "label"), "PRINT": ("ra", "ty"), "HALT": ()}.get(op, ("rd", "ra") if op in TWO_FORM else ("rd", "ra", "rb"))


def assemble_task(instance_id: str, name: str, goal: Callable[[tuple], bool], *, goal_text: str, ops: tuple[str, ...], locations: tuple[str, ...] = (), labels: tuple[str, ...] = (),
                  registers: tuple[str, ...] = ISA.REGISTERS, memory: dict | None = None, preset: tuple = (), principle: str = "Run your program and compare what it did with what was asked.",
                  show: Callable[[tuple, MC.Run], None] | None = None, reference: tuple = ()) -> tuple[bool, tuple]:
    """(`reference` is a known-correct listing used ONLY by the audits to answer the stage; it is never displayed and never compared with the learner's listing.)
    Build a ForgeASM program one instruction at a time from structured controls (an opcode and its operands: no free text is parsed). RUN executes it on the real ForgeCPU. CHECK judges the listing with `goal`
    (always an observable-behavior test written by the stage from the model, never a string comparison against a stored answer unless the task is to choose a specific form)."""
    s = state(instance_id).setdefault(name, {"items": [], "solved": False, "fails": 0, "last_failed": None, "verdict": None, "ran": False})
    cur = tuple(preset) + tuple(_builder_item(o, v) for o, v in s["items"])
    n = len(s["items"])
    op = st.selectbox("Next line", list(ops) + ([LABEL_ITEM] if labels else []), index=None, key=ns_key(instance_id, name, "op", str(n)), placeholder="Choose an opcode...")
    vals: dict[str, Any] = {}
    if op is not None:
        fields = _builder_fields(op)
        cols = st.columns(max(1, len(fields)))
        for f, c in zip(fields, cols):
            with c:
                k = ns_key(instance_id, name, f, str(n))
                if f in ("rd", "ra", "rb"):
                    vals[f] = st.selectbox({"rd": "Destination", "ra": "Source", "rb": "Second source"}[f] if op in THREE_FORM + TWO_FORM + ("PRINT", "STORE", "BRZ") else "Register", list(registers), index=None, key=k, placeholder="Register...")
                elif f == "imm":
                    vals[f] = st.number_input("Value", value=0, step=1, key=k)
                elif f == "loc":
                    vals[f] = st.selectbox("Location", list(locations), index=None, key=k, placeholder="Location...")
                elif f == "label":
                    vals[f] = st.selectbox("Label", list(labels), index=None, key=k, placeholder="Label...")
                elif f == "ty":
                    vals[f] = st.selectbox("Print as", ["int", "bool"], key=k)
    b = st.columns(3)
    with b[0]:
        if st.button("Add this line", key=ns_key(instance_id, name, "add")):
            if op is None or any(v is None for v in vals.values()):
                st.warning("Choose the opcode and fill every field of the line.")
            else:
                s["items"].append((op, dict(vals)))
                s["verdict"], s["ran"] = None, False
                st.rerun()
    with b[1]:
        if s["items"] and st.button("Remove the last line", key=ns_key(instance_id, name, "undo")):
            s["items"].pop()
            s["verdict"], s["ran"] = None, False
            st.rerun()
    with b[2]:
        if s["items"] and st.button("Clear my program", key=ns_key(instance_id, name, "clear")):
            s["items"].clear()
            s["verdict"], s["ran"] = None, False
            st.rerun()
    show_asm(cur, f"Your program - {len([i for i in cur if isinstance(i, ISA.Instr)])} instruction(s)")
    run_ = MC.execute(cur, memory=memory) if cur else None
    if cur and st.button("Run my program on ForgeCPU", key=ns_key(instance_id, name, "run")):
        s["ran"] = True
        st.rerun()
    if s["ran"] and run_ is not None:
        issues = ISA.validate(cur)
        if issues:
            st.warning(f"The listing cannot run: {issues[0].message}")
        out = run_.final.output_text()
        st.caption(f"[run] status {MC.STATUS_TEXT[run_.final.status]} after {run_.final.steps} step(s) · output: {', '.join(out) if out else NOTHING_PRINTED}" + (f" · fault {run_.final.fault.code}" if run_.final.fault else ""))
        if show is not None:
            show(cur, run_)
    v = s["verdict"]
    if v is not None and not v["solved"]:
        st.caption("[asm:✗] This program does not do what was asked. " + principle if s["fails"] <= DETAIL_ATTEMPTS else "[asm:retry] Not yet correct. Detailed feedback is shown only for the first three attempts.")
    elif v is not None:
        st.caption("[asm:✓] This program does what was asked.")
    if st.button("Check my program", key=ns_key(instance_id, name, "check")):
        ok = bool(cur) and bool(goal(cur))
        s["verdict"] = {"solved": ok}
        if ok:
            s["solved"] = True
        elif tuple(i.text() for i in cur) != s.get("last_failed"):
            s["fails"] += 1
            s["last_failed"] = tuple(i.text() for i in cur)
        st.rerun()
    st.caption(f"Goal: {goal_text}" + ("  ✓ reached" if s["solved"] else ""))
    return bool(s["solved"]), cur


# ---------------------------------------------------------------------------------------------------- repairing a defective backend
def repair_task(instance_id: str, name: str, cid: str, *, goal_text: str = "choose where the defect lives, repair it there, and have the real backend verify the repair",
                show: Callable[[Any, Any, Any], None] | None = None) -> tuple[bool, Any]:
    """Choose a BOUNDARY and a MODE. The real backend is rebuilt under the repaired configuration and judged by the real equivalence check and the regression corpus. A fix at the wrong boundary changes nothing;
    a hand patch of the listing can repair this program but is exposed by the corpus. Solved only when the case's own program AND the whole corpus are equivalent."""
    from components.compiler_construction import cc_arc14_cases as CS
    s = state(instance_id).setdefault(name, {"repairs": [], "solved": False})
    cfg = CS.case(cid).config
    for b, m in s["repairs"]:
        cfg = CS.apply_repair(cid, CS.Repair(b, m), cfg)
    titles = {CS.BOUNDARY_TITLES[b]: b for b in CS.BOUNDARIES}
    modes = {label: m for m, label in CS.REPAIR_MODES.items()}
    n = len(s["repairs"])
    c = st.columns(2)
    with c[0]:
        pb = st.selectbox("Boundary to repair", list(titles), index=None, key=ns_key(instance_id, name, "boundary", str(n)), placeholder="Choose a boundary...")
    with c[1]:
        pm = st.selectbox("Kind of repair", list(modes), index=None, key=ns_key(instance_id, name, "mode", str(n)), placeholder="Choose a repair...")
    b2 = st.columns(2)
    with b2[0]:
        if st.button("Apply the repair", key=ns_key(instance_id, name, "apply")):
            if pb is None or pm is None:
                st.warning("Choose the boundary and the kind of repair.")
            else:
                s["repairs"].append((titles[pb], modes[pm]))
                st.rerun()
    with b2[1]:
        if s["repairs"] and st.button("Undo the last repair", key=ns_key(instance_id, name, "undo")):
            s["repairs"].pop()
            st.rerun()
    ver, reg = CS.verify(cid, cfg), CS.regression(cid, cfg)
    for k, (b, m) in enumerate(s["repairs"], 1):
        st.caption(f"[repair{k}] {CS.REPAIR_MODES[m]} - {CS.BOUNDARY_TITLES[b]}")
    if s["repairs"]:
        st.caption(f"[verify] this program: **{ver.status}** · regression corpus: **{reg.passed} of {len(reg.rows)}** programs equivalent")
    if show is not None:
        show(cfg, ver, reg)
    if s["repairs"] and not s["solved"] and ver.status == "EQUIVALENT" and reg.ok and cfg.faithful:
        s["solved"] = True
        st.rerun()
    st.caption(f"Goal: {goal_text}" + ("  ✓ reached" if s["solved"] else ""))
    return bool(s["solved"]), cfg


# ---------------------------------------------------------------------------------------------------- the persisted contract, as the learner sees it
def program_of_record(rec: dict) -> ExecutionProgram | None:
    """Rebuild the program a stored verified translation was made from: re-lower the source through the real pipeline, or re-parse the stored IR lines for an IR-level program."""
    try:
        if rec.get("source"):
            p = PR.prepare(rec["source"])
            return p.program if p.ready else None
        return PR.from_lines(list(rec.get("lines") or []), rec.get("id", ""))
    except Exception:  # noqa: BLE001 - a stored record that no longer rebuilds is stale, not a reason to fail the page
        return None


def policy_of_record(rec: dict):
    from components.compiler_construction import cc_arc14_codegen as CG
    p = rec.get("policy") or {}
    return CG.BackendPolicy(allocation=p.get("allocation", CG.REGISTERS), branch_shape=p.get("branch_shape", CG.BRANCH_FALSE), num_registers=int(p.get("num_registers", ISA.NUM_REGISTERS)))


def last_translation_freshness(bc: dict) -> str:
    """CURRENT only when the last verified translation, rebuilt NOW from its stored program and policy, has exactly the fingerprints the contract recorded."""
    from components.compiler_construction import cc_arc14_codegen as CG
    from components.compiler_construction import cc_arc14_pipeline as PL
    last = bc.get("last_verified_translation")
    if not last:
        return "UNVERIFIED"
    rec = next((e for e in bc.get("verified_translations") or [] if e.get("id") == last.get("id")), None)
    program = program_of_record(rec) if rec else None
    if program is None:
        return "STALE"
    art = PL.build(program, policy_of_record(rec), optimize=bool((rec.get("policy") or {}).get("optimize")))
    same = (bc.get("verified_ir_fingerprint"), bc.get("verified_storage_fingerprint"), bc.get("verified_target_fingerprint")) == (CG.ir_fp(art.optimized), CG.storage_fp(art.optimized), art.gen.target_fp)
    return "CURRENT" if same and art.equivalence.equivalent else "STALE"


def backend_ready(bc: dict) -> bool:
    """Ready means a verified translation exists AND it is CURRENT AND the capstone was filed - never mission completion alone."""
    return bool(bc.get("backend_ready")) and bc.get("status") == "backend_ready" and last_translation_freshness(bc) == "CURRENT"


def backend_status_lines() -> list[str]:
    from components.compiler_construction import cc_forge_state as forge
    p = forge.ensure_project()
    bc = p.get("backend_contract") or {}
    ac = p.get("program_analysis_contract") or {}
    rm = p.get("compiler_release_manifest") or {}
    cases = bc.get("rescue_cases") or {}
    pol = bc.get("policy") or {}
    return [
        "COMPILER FORGE",
        "├─ Frontend, intermediate representation, runtime storage, execution",
        f"├─ Optimization (Arc 12): {(p.get('optimization_contract') or {}).get('status', 'not started')} · Program analysis (Arc 13): {ac.get('status', 'not started')}",
        "├─ Backend (Arc 14)",
        f"│    ├─ Target: {bc.get('target_version') or 'not chosen yet'}",
        f"│    ├─ Policy: {pol.get('allocation', '-')} · branches {pol.get('branch_shape', '-')} · {pol.get('num_registers', '-')} registers",
        f"│    ├─ Verified translations on file: {len(bc.get('verified_translations') or [])} (last: {last_translation_freshness(bc)})",
        f"│    └─ Rescue cases resolved: {sum(1 for k, c in cases.items() if k.startswith('CASE-') and c.get('status') == 'RESOLVED')} of 6",
        "├─ Release",
        f"│    └─ {rm.get('status', 'not started')}",
        "└─ Status",
        f"     └─ {'backend ready' if backend_ready(bc) else 'backend: ' + str(bc.get('status', 'not started'))}",
    ]


def forge_status_panel() -> None:
    st.markdown("**Compiler Forge - current state (read from your persisted project)**")
    st.code(chr(10).join(backend_status_lines()), language=None)
