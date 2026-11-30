"""Theory of Computation - Arc 15 shared interaction toolkit ("computational forensics").

Every Arc 15 mission module builds its stages from these primitives instead of repeating radio + Check:

  choose / choose_many     answer by STABLE option id; display order is a deterministic hash shuffle (never the answer's position);
                           a wrong answer says why it fails, never what the right one is
  predict                  predict -> LOCK -> run the real engine -> compare (the prediction is stored before the run is revealed)
  tally                    run an experiment on learner-chosen inputs; completion needs enough DISTINCT runs
  numeric                  numeric answer with an exact expected value computed by the engine
  order_steps              build a sequence slot by slot
  pick_cells               choose an action for each cell of a table (rule tables)

State is per mission instance under `st.session_state["toc_arc15_state"][instance_id]`; widget keys start with `toc_arc15_`.
Completion is recorded only by a real learner action that is CORRECT (or by finishing the required runs) through
`interaction_tracking.mark_interacted(instance_id, namespace)`.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from typing import Any, Callable, Sequence

import streamlit as st

from components import interaction_tracking

STATE_ROOT = "toc_arc15_state"
_CSS_FLAG = "toc_arc15_css_loaded"

_CSS = """
<style>
.toc15-case{border:1px solid rgba(127,127,127,.35);border-left:4px solid #c2410c;padding:.55rem .8rem;border-radius:4px;margin:.4rem 0;font-family:ui-monospace,Consolas,monospace;font-size:.88rem}
.toc15-case b{letter-spacing:.04em}
.toc15-evidence{background:rgba(127,127,127,.10);padding:.45rem .7rem;border-radius:4px;font-family:ui-monospace,Consolas,monospace;font-size:.86rem;margin:.3rem 0}
.toc15-verdict{border-left:4px solid #15803d;padding:.3rem .7rem;margin:.3rem 0}
.toc15-bounded{border-left:4px solid #b45309;padding:.3rem .7rem;margin:.3rem 0}
.toc15-stamp{display:inline-block;border:2px solid currentColor;padding:0 .5rem;border-radius:3px;font-weight:700;letter-spacing:.08em;font-size:.8rem;transform:rotate(-2deg)}
</style>
"""


def inject_css() -> None:
    if not st.session_state.get(_CSS_FLAG):
        st.session_state[_CSS_FLAG] = True
    st.markdown(_CSS, unsafe_allow_html=True)


def state(instance_id: str) -> dict[str, Any]:
    return st.session_state.setdefault(STATE_ROOT, {}).setdefault(instance_id, {})


def wkey(instance_id: str, name: str) -> str:
    return f"toc_arc15_{instance_id}_{name}"


@dataclass(frozen=True)
class Option:
    id: str
    text: str
    why_not: str = ""       # shown when this wrong option is chosen (must not state the right answer)


def opts(*pairs: tuple) -> list[Option]:
    """opts(("id", "text"), ("id2", "text2", "why not")) -> [Option]"""
    return [Option(*p) for p in pairs]


def shown_order(instance_id: str, ids: Sequence[str]) -> list[str]:
    """Deterministic shuffle keyed by the instance id and each option id (stable across reruns and sessions)."""
    return sorted(ids, key=lambda i: hashlib.sha256(f"{instance_id}|{i}".encode()).hexdigest())


class Kit:
    """Bound to one mission module's interaction namespace."""

    def __init__(self, namespace: str):
        self.ns = namespace

    # -- completion
    def done(self, iid: str) -> bool:
        return interaction_tracking.is_interacted(iid, self.ns)

    def mark(self, iid: str) -> None:
        interaction_tracking.mark_interacted(iid, self.ns)

    def finished(self, iid: str, text: str) -> None:
        if self.done(iid):
            st.caption(f"✓ {text}")

    # -- single choice
    def choose(self, iid: str, question: str, options: list[Option], answer: str, why: str, *, name: str = "q", on_correct: Callable[[], None] | None = None) -> bool:
        """Answer by stable id. Returns True once correct. A wrong choice shows its own `why_not`, never the right answer."""
        by_id = {o.id: o for o in options}
        assert answer in by_id, f"answer id {answer!r} is not among the options"
        st.markdown(f"**{question}**")
        order = shown_order(f"{iid}|{name}", [o.id for o in options])
        stt = state(iid)
        solved_key = f"{name}_solved"
        key = wkey(iid, name)
        idx = st.radio(" ", range(len(order)), format_func=lambda i: by_id[order[i]].text, index=None, key=key, label_visibility="collapsed", disabled=bool(stt.get(solved_key)))
        if stt.get(solved_key):
            st.success(why)
            return True
        if st.button("Check", key=wkey(iid, name + "_check")) and idx is not None:
            stt[f"{name}_attempts"] = stt.get(f"{name}_attempts", 0) + 1
            picked = order[idx]
            if picked == answer:
                stt[solved_key] = True
                if on_correct:
                    on_correct()
                st.rerun()
            else:
                st.warning(by_id[picked].why_not or "That does not follow from the evidence above. Look again.")
        return False

    def choose_many(self, iid: str, question: str, options: list[Option], answers: set, why: str, *, name: str = "m") -> bool:
        by_id = {o.id: o for o in options}
        assert answers <= set(by_id), "answer ids must be among the options"
        st.markdown(f"**{question}**")
        order = shown_order(f"{iid}|{name}", [o.id for o in options])
        stt = state(iid)
        solved_key = f"{name}_solved"
        picked = set()
        for i, oid in enumerate(order):
            if st.checkbox(by_id[oid].text, key=wkey(iid, f"{name}_{i}"), disabled=bool(stt.get(solved_key))):
                picked.add(oid)
        if stt.get(solved_key):
            st.success(why)
            return True
        if st.button("Check", key=wkey(iid, name + "_check")):
            stt[f"{name}_attempts"] = stt.get(f"{name}_attempts", 0) + 1
            if picked == answers:
                stt[solved_key] = True
                st.rerun()
            else:
                missing = bool(answers - picked)
                extra = bool(picked - answers)
                st.warning("Not yet: " + ("something that applies is not selected" if missing else "") + (" and " if missing and extra else "") + ("something selected does not apply" if extra else "") + ".")
        return False

    # -- numeric
    def numeric(self, iid: str, question: str, answer: int, why: str, *, name: str = "n", lo: int = 0, hi: int = 10_000) -> bool:
        st.markdown(f"**{question}**")
        stt = state(iid)
        solved_key = f"{name}_solved"
        if stt.get(solved_key):
            st.success(why)
            return True
        val = st.number_input(" ", min_value=lo, max_value=hi, value=lo, step=1, key=wkey(iid, name), label_visibility="collapsed")
        if st.button("Check", key=wkey(iid, name + "_check")):
            stt[f"{name}_attempts"] = stt.get(f"{name}_attempts", 0) + 1
            if int(val) == int(answer):
                stt[solved_key] = True
                st.rerun()
            else:
                st.warning("That count does not match the evidence. Count again from the trace above.")
        return False

    # -- predict, lock, reveal
    def predict(self, iid: str, prompt: str, options: list[Option], answer: str, *, name: str = "p", reveal: Callable[[bool], None] | None = None) -> bool | None:
        """Phase 1: choose and LOCK (stored). Phase 2: `reveal(correct)` shows the real run. Returns None until locked, then whether the prediction was right."""
        by_id = {o.id: o for o in options}
        stt = state(iid)
        lock_key = f"{name}_locked"
        st.markdown(f"**{prompt}**")
        if lock_key not in stt:
            order = shown_order(f"{iid}|{name}", [o.id for o in options])
            idx = st.radio(" ", range(len(order)), format_func=lambda i: by_id[order[i]].text, index=None, key=wkey(iid, name), label_visibility="collapsed")
            if st.button("Lock prediction", key=wkey(iid, name + "_lock")) and idx is not None:
                stt[lock_key] = order[idx]
                st.rerun()
            return None
        picked = stt[lock_key]
        st.caption(f"Locked prediction: {by_id[picked].text}")
        correct = picked == answer
        if reveal:
            reveal(correct)
        return correct

    # -- run an experiment on chosen inputs
    def tally(self, iid: str, label: str, runner: Callable[[str], str], *, need: int = 3, name: str = "t", suggestions: Sequence[str] = (), max_len: int = 14, show: Callable[[str, str], None] | None = None) -> int:
        """The learner types binary inputs and runs them; `runner(w)` returns a verdict string shown with each run. Completion
        (returned count >= need) needs `need` DISTINCT valid inputs. Bad input is explained, never ignored."""
        stt = state(iid)
        runs: dict = stt.setdefault(f"{name}_runs", {})
        w = st.text_input(label, key=wkey(iid, name + "_in"), max_chars=max_len, help="Binary string over 0 and 1; leave empty to run the empty input.")
        cols = st.columns(len(suggestions) + 1) if suggestions else [st.container()]
        clicked_sugg = None
        for c, sug in zip(cols[1:], suggestions):
            if c.button(f"Try {'ε' if sug == '' else sug}", key=wkey(iid, f"{name}_s_{sug or 'eps'}")):
                clicked_sugg = sug
        go = cols[0].button("Run it", key=wkey(iid, name + "_go"))
        target = clicked_sugg if clicked_sugg is not None else (w if go else None)
        if target is not None:
            if set(target) - {"0", "1"}:
                st.error("An input must use only the symbols 0 and 1.")
            else:
                runs[target] = runner(target)
        for k, v in runs.items():
            (show or _default_show)(k, v)
        return len(runs)


def _default_show(w: str, verdict: str) -> None:
    st.markdown(f"<div class='toc15-evidence'>input {('ε (empty)' if w == '' else w)!s} → {safe_html(verdict)}</div>", unsafe_allow_html=True)


# ---------------------------------------------------------------------------------------------------- composite widgets
def order_steps(kit: Kit, iid: str, prompt: str, pieces: list[Option], correct_order: list[str], why: str, *, name: str = "o") -> bool:
    """Fill slot 1..k by choosing from a menu. Checked by ids."""
    stt = state(iid)
    solved_key = f"{name}_solved"
    st.markdown(f"**{prompt}**")
    by_id = {o.id: o for o in pieces}
    menu = ["—"] + [by_id[i].text for i in shown_order(f"{iid}|{name}", [o.id for o in pieces])]
    text_to_id = {o.text: o.id for o in pieces}
    picks = []
    for i in range(len(correct_order)):
        v = st.selectbox(f"Step {i + 1}", menu, key=wkey(iid, f"{name}_slot{i}"), disabled=bool(stt.get(solved_key)))
        picks.append(text_to_id.get(v))
    if stt.get(solved_key):
        st.success(why)
        return True
    if st.button("Check the order", key=wkey(iid, name + "_check")):
        stt[f"{name}_attempts"] = stt.get(f"{name}_attempts", 0) + 1
        if picks == list(correct_order):
            stt[solved_key] = True
            st.rerun()
        elif None in picks:
            st.warning("Some steps are still empty.")
        elif len(set(picks)) < len(picks):
            st.warning("A step is used twice.")
        else:
            first_bad = next(i for i, (a, b) in enumerate(zip(picks, correct_order)) if a != b)
            st.warning(f"Step {first_bad + 1} does not yet follow from the steps before it.")
    return False


_TAG_OK = re.compile(r"<(?!/?(?:br|code|b|i|span|strong|em)\b)")


def safe_html(text: str) -> str:
    """Learner-visible text goes through HTML markup here, and mathematical notation such as <M,w> must stay visible: every '<' that does not
    start one of the few tags the components use (br, code, b, i, span, strong, em) becomes '&lt;'."""
    return _TAG_OK.sub("&lt;", text)


def verdict_box(text: str, bounded: bool = False) -> None:
    st.markdown(f"<div class='{'toc15-bounded' if bounded else 'toc15-verdict'}'>{safe_html(text)}</div>", unsafe_allow_html=True)


def evidence(text: str) -> None:
    st.markdown(f"<div class='toc15-evidence'>{safe_html(text)}</div>", unsafe_allow_html=True)


def case_header(title: str, subtitle: str) -> None:
    st.markdown(f"<div class='toc15-case'><b>{safe_html(title)}</b><br>{safe_html(subtitle)}</div>", unsafe_allow_html=True)


def classify_rows(kit: Kit, iid: str, prompt: str, rows: Sequence[tuple[str, str]], categories: list[Option], answers: dict, why: str, *, name: str = "c") -> bool:
    """Put each row in a category. `rows` = [(row_id, text)]; `answers` maps row_id -> category id. Checked by ids; a wrong row is
    named (by its text) but its right category is not revealed."""
    stt = state(iid)
    solved_key = f"{name}_solved"
    st.markdown(f"**{prompt}**")
    cat_by_text = {c.text: c.id for c in categories}
    menu = ["—"] + [categories[i].text for i in [[c.id for c in categories].index(x) for x in shown_order(f"{iid}|{name}", [c.id for c in categories])]]
    picks: dict = {}
    for rid, text in rows:
        v = st.selectbox(text, menu, key=wkey(iid, f"{name}_{rid}"), disabled=bool(stt.get(solved_key)))
        picks[rid] = cat_by_text.get(v)
    if stt.get(solved_key):
        st.success(why)
        return True
    if st.button("Check the classification", key=wkey(iid, name + "_check")):
        stt[f"{name}_attempts"] = stt.get(f"{name}_attempts", 0) + 1
        blank = [t for r, t in rows if picks[r] is None]
        wrong = [t for r, t in rows if picks[r] is not None and picks[r] != answers[r]]
        if blank:
            st.warning(f"{len(blank)} row(s) still have no category.")
        elif wrong:
            st.warning("These do not belong where you put them: " + "; ".join(f"“{t}”" for t in wrong))
        else:
            stt[solved_key] = True
            st.rerun()
    return False


def rule_table_builder(kit: Kit, iid: str, language_key: str, *, name: str = "rt", max_len: int = 8) -> bool:
    """Choose an action for every (state, symbol) cell; build a REAL machine; test it on every string up to `max_len`. Returns True
    once the table is a verified decider (complete, total, right on every tested input)."""
    from components.theory_of_computation import toc_decidability_model as dm

    spec = dm.WORKSHOP[language_key]
    stt = state(iid)
    st.markdown(f"**Language: {spec.label}.** Fill in what the machine does in every situation, then build and test it.")
    st.caption("Every move that keeps going moves the head one cell to the right. States: " + ", ".join(spec.states) + ". '_' is the blank after the input.")
    menu = ["—"] + [dm.ACTION_TEXT[a] for a in dm.ACTIONS if not (a in ("GO_Q1",) and "q1" not in spec.states)]
    text_to_action = {dm.ACTION_TEXT[a]: a for a in dm.ACTIONS}
    rules: dict = {}
    for s, a in dm.cells_of(language_key):
        v = st.selectbox(f"In state {s}, reading {a}", menu, key=wkey(iid, f"{name}_{s}_{a}"))
        if v in text_to_action:
            rules[(s, a)] = text_to_action[v]
    if st.button("Build and test the machine", key=wkey(iid, name + "_build")):
        rep = dm.check_rule_machine(language_key, rules, max_len=max_len)
        stt[f"{name}_report"] = {"decider": rep.decider, "summary": rep.summary, "total": rep.total, "total_reason": rep.total_reason, "complete": rep.complete, "tested": rep.tested}
    rep = stt.get(f"{name}_report")
    if rep:
        if rep["decider"]:
            verdict_box(f"Verified decider. {rep['summary']}. Totality is an argument about every input: {rep['total_reason']}.")
            stt[f"{name}_solved"] = True
        else:
            verdict_box(f"Not yet a decider: {rep['summary']}." + ("" if rep["total"] else f" Totality problem: {rep['total_reason']}."), bounded=True)
    return bool(stt.get(f"{name}_solved"))


def rules_text(machine) -> str:
    """The transition table of a machine as plain text (one rule per line)."""
    names = {"R": "move right", "L": "move left", "S": "stay"}
    lines = [f"start: {machine.start}   accept: {machine.accept_state}   reject: {machine.reject_state}"]
    for t in machine.transitions:
        lines.append(f"in {t.from_state}, reading {t.read_symbol!r}: write {t.write_symbol!r}, {names[t.direction]}, go to {t.to_state}")
    return "\n".join(lines)


def show_rules(machine, title: str = "The machine's rules") -> None:
    with st.expander(title, expanded=False):
        st.code(rules_text(machine), language="text")
