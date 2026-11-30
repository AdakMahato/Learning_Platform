"""Streamlit-side runtime shared by Cognitive Computing Arcs 9-16: assembles one arc's gates, labbook journal, state and UI from its public content (`courses/cognitive_computing/
content/cc<N>.json`) and its server-side keys module, and renders a design-driven stage (briefing -> arc-specific interactive panel -> evidence gate -> worked solution after the pass).

`make_arc(n, keys, ...)` returns the arc API used by the arc's lab modules. The pure parts (gate checking, journal, import validation) live in `cc916_core` and the shared
`cclab_journal`; this module only draws widgets and calls them. Answer keys never reach a widget: the renderer shows gate fields and calls the pure checker."""

from __future__ import annotations

import time
from types import SimpleNamespace
from typing import Any, Callable

import streamlit as st

from components.cognitive_computing import cc916_core as core
from components.cognitive_computing.cclab_gates import MISSING, OK, WRONG
from components.cognitive_computing.cclab_journal import ArcSpec, make_journal, predictions
from components.cognitive_computing.cclab_state import make_state
from components.cognitive_computing.cclab_ui import SAVE_FLUSH_SECONDS, make_ui as _make_base_ui, num as fmt_num, table  # noqa: F401  (re-exported for the labs)

NOTE = "Synthetic teaching data and deterministic code - nothing here is a real station, a real model or a claim about any real system."


def display(v: Any) -> str:
    """Human-readable form of a stored canonical answer (used to re-fill text boxes)."""
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, float):
        return f"{v:.10g}"
    if isinstance(v, list):
        return ", ".join(f"({display(x)})" if isinstance(x, list) else display(x) for x in v)
    if isinstance(v, dict):
        return ", ".join(f"{k}: [{display(x)}]" if isinstance(x, list) else f"{k}: {display(x)}" for k, x in v.items())
    return "" if v is None else str(v)


def _slug(key: str) -> str:
    return key.split("_", 1)[1].rsplit("_", 1)[0]


def make_arc(n: int, keys: dict, *, final_stage: str, derive: Callable | None = None, derived_keys: tuple[str, ...] = (), note: str = NOTE, dynamic: dict | None = None) -> SimpleNamespace:
    content = core.load_content(n)
    gates = core.build_gateset(n, keys, dynamic)
    arc_id = f"CC{n}"
    commit = "m8_commit"
    groups = {i: tuple(g for g in gates.gates if g.startswith(f"m{i + 1}_") and g != commit) for i in range(8)}
    check_names = tuple(m["title"] for m in content["missions"])
    pred = tuple((gid, g.fields[0].id) for gid, g in gates.gates.items() if g.prediction)
    spec = ArcSpec(arc=arc_id, key=content["artifact_key"], gates=gates, groups=groups, check_names=check_names, commit_gate=commit, in_progress_stage=f"cc{n}_in_progress",
                   final_stage=final_stage, saved_check="A valid, saved labbook", derived_keys=tuple(derived_keys) + ("predictions",), derive=_wrap_derive(derive, spec_pred=pred, n=n), prediction_gates=pred)
    journal = make_journal(spec)
    state = make_state(journal, f"cc{n}", {})
    base = _make_base_ui(gates, journal, state, note, commit)       # setup / explored / done_note / already_passed / check_rows / artifact_panel / chart come from the shared UI
    stage_index = {s["design_id"]: s for m in content["missions"] for s in m["stages"]}
    api = SimpleNamespace(n=n, content=content, gates=gates, journal=journal, state=state, base=base, spec=spec, note=note, stage_index=stage_index)
    api.render_stage = lambda config, panel=None, extra=None: _render_stage(api, config, panel, extra)
    api.is_complete = lambda iid: state.is_explored(iid) or state.is_gate_instance_complete(iid)
    api.render_gate = lambda gate_id, iid, after=None: _render_gate(api, gate_id, iid, after)
    return api


def _wrap_derive(derive, spec_pred, n):
    def _d(jr, P, A):
        out = derive(jr, P, A) if derive else {}
        out["predictions"] = [{"gate": g, "value": A(g).get(f)} for g, f in spec_pred if P(g)]
        return out
    return _d


# --- gate widgets -------------------------------------------------------------------------------------------------------------------------------------------
def _k(iid: str, fid: str) -> str:
    return f"{iid}__{fid}"


def _label(f) -> str:
    return f.label[:1].upper() + f.label[1:]


def _render_field(f, iid: str, disabled: bool) -> None:
    k = _k(iid, f.id)
    if f.kind == "number":
        st.number_input(_label(f), value=None, step=0.0001, format="%.6g", key=k, disabled=disabled, placeholder="Enter a number", help=f.hint)
    elif f.kind == "choice":
        st.radio(_label(f), list(f.options), index=None, key=k, disabled=disabled, horizontal=len(f.options) <= 3 and all(len(o) <= 18 for o in f.options))
    elif f.kind == "multi":
        st.multiselect(_label(f), list(f.options), key=k, disabled=disabled, placeholder="Choose…", help=f.hint)
    elif f.kind == "rows":
        st.markdown(f"**{_label(f)}**")
        for rid, rlabel in f.rows:
            st.selectbox(rlabel, list(f.options), index=None, key=f"{k}__{rid}", disabled=disabled, placeholder="Choose…")
    else:
        st.text_input(_label(f), key=k, disabled=disabled, placeholder=f.hint, max_chars=core.MAX_ANSWER_CHARS * 2, help=f.hint)


def _collect(fields, iid: str) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for f in fields:
        k = _k(iid, f.id)
        if f.kind == "rows":
            vals = {rid: st.session_state.get(f"{k}__{rid}") for rid, _ in f.rows}
            out[f.id] = {r: v for r, v in vals.items() if v is not None}
        elif f.kind == "text":
            raw = (st.session_state.get(k) or "").strip()
            if not raw:
                continue
            if f.mode in ("set", "seq", "map", "atleast") or f.mode == "shape":
                canon = core.parse(raw, 0, f.opaque)
                out[f.id] = canon if canon is not None else raw
            elif f.mode == "num":
                canon = core.parse(raw)
                out[f.id] = canon if isinstance(canon, float) else raw
            else:
                out[f.id] = raw[: core.MAX_ANSWER_CHARS]
        else:
            out[f.id] = st.session_state.get(k)
    return out


def _prepopulate(api, gate_id: str, iid: str, jr: dict) -> None:
    flag = f"{iid}__prepopulated"
    if st.session_state.get(flag):
        return
    st.session_state[flag] = True
    if not api.journal.gate_passed(jr, gate_id):
        return
    fields = {f.id: f for f in api.gates.fields(gate_id, jr)}
    for fid, v in api.journal.gate_answers(jr, gate_id).items():
        f = fields.get(fid)
        if f is None:
            continue
        if f.kind == "rows" and isinstance(v, dict):
            for rid, rv in v.items():
                opt = next((o for o in f.options if o == rv or core._canon(o) == core._canon(rv)), None)
                if opt is not None:
                    st.session_state.setdefault(f"{_k(iid, fid)}__{rid}", opt)
        elif f.kind == "text":
            st.session_state.setdefault(_k(iid, fid), display(v))
        elif f.kind == "number" and isinstance(v, (int, float)):
            st.session_state.setdefault(_k(iid, fid), float(v))
        elif f.kind == "multi":
            st.session_state.setdefault(_k(iid, fid), list(v) if isinstance(v, list) else [v])
        else:
            st.session_state.setdefault(_k(iid, fid), v)


def _show_feedback(api, gate, fields, result: dict) -> None:
    labels = {f.id: _label(f) for f in fields}
    bad = [labels[fid] for fid, r in result["fields"].items() if r["state"] == WRONG]
    unanswered = [labels[fid] for fid, r in result["fields"].items() if r["state"] == MISSING]
    shown = set()
    for fid, r in result["fields"].items():
        if r["state"] == WRONG and r.get("message") and r["message"] not in shown:
            shown.add(r["message"])
            st.warning(r["message"])
    if bad and len(bad) < len(result["fields"]):
        st.caption("Not yet right: " + ", ".join(bad) + ".  Already right: " + (", ".join(labels[f] for f, r in result["fields"].items() if r["state"] == OK) or "none") + ".")
    for msg in result["messages"]:
        st.warning(msg)
    if unanswered and not bad:
        st.info("Some items are still unanswered: " + ", ".join(unanswered) + ".")


def _render_gate(api, gate_id: str, iid: str, after: Callable[[dict], None] | None = None) -> None:
    gate = api.gates.gates[gate_id]
    state = api.state
    state.register_instance(iid, gate_id)
    jr = state.get_journal()
    _prepopulate(api, gate_id, iid, jr)
    st.markdown(f"#### Evidence: {gate.title}")
    st.markdown(gate.prompt)
    fields = api.gates.fields(gate, jr)
    done = state.is_gate_instance_complete(iid)
    editing = bool(st.session_state.get(f"{iid}__editing"))
    for f in fields:
        _render_field(f, iid, disabled=done and not editing)
    last_key = f"{iid}__gate_result"

    def passed_block() -> None:
        st.success(gate.pass_message, icon="✅")
        if gate.worked and not gate.prediction:
            with st.expander("Worked solution and interpretation", expanded=False):
                st.markdown(gate.worked)
        if after:
            after(state.get_journal())

    if done and not editing:
        passed_block()
        if gate_id != "m8_commit" and st.button("Edit my answers", key=f"{iid}__edit"):
            st.session_state[f"{iid}__editing"] = True
            st.rerun()
        return
    label = "Check my answers" if not gate.prediction else "Record my prediction"
    if st.button(label, key=f"{iid}__check", type="primary"):
        result = state.commit_gate(iid, gate_id, _collect(fields, iid))
        st.session_state[last_key] = result
        if result["passed"]:
            st.session_state[f"{iid}__editing"] = False
    result = st.session_state.get(last_key)
    if result is None:
        return
    if result["passed"]:
        passed_block()
        return
    _show_feedback(api, gate, fields, result)
    n = state.attempts(iid)
    if n >= 2 and gate.hints:
        st.info(gate.hints[min(n - 2, len(gate.hints) - 1)], icon="💡")
    if n >= 3 and gate.worked and not gate.prediction:
        if st.toggle("Show the worked path (this reveals the method and the values)", key=f"{iid}__worked"):
            st.markdown(gate.worked)


# --- the stage page -----------------------------------------------------------------------------------------------------------------------------------------
class Ctx:
    """What a panel receives: the stage record, the arc API and small widget helpers whose keys are namespaced by the stage instance (so two stages never share widget state)."""

    def __init__(self, api, config: dict, rec: dict) -> None:
        self.api, self.config, self.rec = api, config, rec
        self.iid = config.get("instance_id", "default")
        self.view = rec["view"]

    def k(self, name: str) -> str:
        return _k(self.iid, "w_" + name)

    def _seen(self, name: str, value: Any) -> None:
        self.api.state.observe(self.iid, name, value)

    def slider(self, name: str, label: str, lo, hi, default, step=None, **kw):
        v = st.slider(label, lo, hi, default, step, key=self.k(name), **kw)
        self._seen(name, v)
        return v

    def select(self, name: str, label: str, options, index: int = 0, **kw):
        v = st.selectbox(label, options, index=index, key=self.k(name), **kw)
        self._seen(name, str(v))
        return v

    def radio(self, name: str, label: str, options, index: int = 0, **kw):
        v = st.radio(label, options, index=index, key=self.k(name), horizontal=kw.pop("horizontal", True), **kw)
        self._seen(name, str(v))
        return v

    def number(self, name: str, label: str, lo, hi, default, step=None, **kw):
        v = st.number_input(label, lo, hi, default, step, key=self.k(name), **kw)
        self._seen(name, v)
        return v

    def checkbox(self, name: str, label: str, default: bool = False, **kw):
        v = st.checkbox(label, default, key=self.k(name), **kw)
        self._seen(name, v)
        return v

    def multiselect(self, name: str, label: str, options, default=None, **kw):
        v = st.multiselect(label, options, default=default or [], key=self.k(name), **kw)
        self._seen(name, tuple(v))
        return v

    def button(self, name: str, label: str, **kw) -> bool:
        v = st.button(label, key=self.k(name), **kw)
        if v:
            self._seen(name, "clicked")
        return v

    def chart(self, fig, name: str) -> None:
        self.api.base.chart(fig, self.iid, "c_" + name)

    def calculator(self) -> None:
        """A scratch calculator: plain arithmetic only (see `cc916_core.safe_calc`), so a learner never needs another tool."""
        with st.expander("Scratch calculator (plain arithmetic, e.g. 0.02*0.95/(0.02*0.95+0.98*0.1))", expanded=False):
            expr = st.text_input("Expression", key=self.k("calc"), max_chars=200, placeholder="0.5*0.8")
            if expr.strip():
                try:
                    st.markdown(f"= **{core.safe_calc(expr):.10g}**")
                except (ValueError, SyntaxError):
                    st.caption("Use numbers, + - * / ** and parentheses (and sqrt, ln, exp, abs).")

    def explored(self, need: int = 2) -> bool:
        """An ungated opener completes once the learner has seen `need` distinct values of at least one control."""
        seen = st.session_state.get(self.api.state.names._OBS, {}).get(self.iid, {})
        if any(len(v) >= need for v in seen.values()):
            self.api.state.mark_done(self.iid)
        return self.api.state.is_explored(self.iid)


def _render_stage(api, config: dict, panel: Callable[[Ctx], None] | None, extra: dict | None) -> None:
    did = config.get("stage")
    rec = api.stage_index.get(did)
    if rec is None:
        st.error(f"Unknown Arc {api.n} stage {did!r} (check the mission YAML 'stage' value).")
        return
    iid = config.get("instance_id", "default")
    api.base.setup({}, banner=False)
    st.markdown(f"**{rec['design_id']} · {rec['title']}**")
    st.markdown(rec["outcome"])
    st.markdown(f'<div class="cclab-banner">ⓘ {api.note}</div>', unsafe_allow_html=True)
    method = rec.get("method") or ""
    if method:
        with st.expander("Method and background", expanded=True):
            st.markdown(method)
    ctx = Ctx(api, config, rec)
    if panel is None:
        st.error(f"No panel is registered for view {rec['view']!r} in {rec['component']}.")
    else:
        try:
            panel(ctx)
        except Exception as e:                                  # a broken panel must name itself, never fail silently
            st.error(f"{rec['component']} / {rec['view']} could not be drawn: {type(e).__name__}: {e}")
            raise
    if rec["gate"] and any(f.kind == "number" or f.mode == "num" for f in api.gates.gates[rec["gate"]].fields):
        ctx.calculator()
    if rec["controls"]:
        with st.expander("What the controls do", expanded=False):
            for c in rec["controls"]:
                st.markdown(f"- **{c['name']}** ({c['kind']}, {c['range']}; default {c['default']}) - {c['drives']}")
    if rec["gate"]:
        _render_gate(api, rec["gate"], iid)
    else:
        if ctx.explored():
            st.success("Exploration complete - you can continue.", icon="✅")
        else:
            st.caption("Ungraded opener: change a control to at least two different values to continue.")
