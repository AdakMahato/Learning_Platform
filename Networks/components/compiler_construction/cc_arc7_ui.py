"""Compiler Construction Arc 7's shared interaction primitives.

Three structured task shapes back every graded Arc 7 stage; none of them
ever shows the answer before the learner has committed, and none reveals a
correct answer when the learner is wrong (only the PRINCIPLE involved):

  * `choice_task`      - per-item selectboxes/multiselects; "Check" marks each
                         item ✓/✗ (with the principle for ✗), never the answer.
  * `prediction_task`  - predict -> COMMIT (locks the widgets) -> the real
                         engine's answer is revealed next to the prediction ->
                         the learner RECONCILES by naming which predictions
                         differed (validated against the real diff).
  * `repair_task`      - pick a controlled source edit, re-run the REAL
                         pipeline, compare before/after; the repair counts only
                         if re-analysis says so.

State (Part 45): everything lives under ONE namespaced session key,
`cc_arc7_state`, sub-keyed by the stage/tool instance id, and every widget
key is `<instance>_a7_<name>_...` - never a bare key, and never a name that
could collide with the Mission Engine's `<mission>_<stage>_next/previous`.

Driver protocol (used by the AppTest walkthroughs): per-item widget keys end
in `_item<k>`, verdict captions contain `[item<k>:✓|✗|match|differs]`, and a
solved task shows a caption starting with `✓`.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

import streamlit as st

from components import interaction_tracking
from components.compiler_construction import cc_arc7_repair as repair
from components.compiler_construction import cc_arc7_semantic_model as sm
from components.compiler_construction import cc_arc7_semantic_queries as Q

_STATE_ROOT = "cc_arc7_state"
NONE_OPTION = "(none of these)"
ALL_MATCHED = "All predictions matched"


def instance_of(config: dict[str, Any] | None) -> str:
    return (config or {}).get("instance_id", "default")


def ns_key(instance_id: str, *parts: str) -> str:
    return "_".join((instance_id, "a7", *parts))


def state(instance_id: str) -> dict[str, Any]:
    return st.session_state.setdefault(_STATE_ROOT, {}).setdefault(instance_id, {})


def mark_done(instance_id: str, namespace: str) -> None:
    interaction_tracking.mark_interacted(instance_id, namespace)


def is_done(instance_id: str, namespace: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, namespace)


def done_caption(instance_id: str, namespace: str, text: str) -> None:
    if is_done(instance_id, namespace):
        st.caption(f"✓ {text}")


# ---------------------------------------------------------------------------
# Source display
# ---------------------------------------------------------------------------


def show_source(sp: sm.SemanticProgram, spans: list[tuple[int, int]] | None = None, title: str = "SOURCE") -> None:
    text = Q.mark_source(sp.source, spans or []) if spans else sp.source
    st.markdown(f"**{title}**")
    st.code(Q.numbered(text), language=None)
    if spans:
        st.caption("⟦ ⟧ marks the selected source span(s).")


def show_plain_source(source: str, title: str = "SOURCE") -> None:
    st.markdown(f"**{title}**")
    st.code(Q.numbered(source), language=None)


# ---------------------------------------------------------------------------
# choice_task
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Item:
    label: str
    options: tuple[str, ...]
    correct: Any                 # str for single-choice, tuple[str, ...] for multi
    principle: str               # shown on a wrong answer - a PRINCIPLE, never the answer
    multi: bool = False


def _norm(value: Any) -> Any:
    return tuple(sorted(value)) if isinstance(value, (list, tuple)) else value


def _is_correct(item: Item, value: Any) -> bool:
    if item.multi:
        return _norm(value) == tuple(sorted(item.correct))
    return value == item.correct


def choice_task(instance_id: str, name: str, items: list[Item], *, check_label: str = "Check my answers") -> bool:
    """Returns True once every item has been answered correctly (sticky)."""
    s = state(instance_id).setdefault(name, {"checked": {}, "solved": False})
    answers: dict[int, Any] = {}
    for k, it in enumerate(items, 1):
        wkey = ns_key(instance_id, name, f"item{k}")
        if it.multi:
            val = st.multiselect(it.label, list(it.options), key=wkey)
        else:
            val = st.selectbox(it.label, list(it.options), index=None, key=wkey, placeholder="Choose...")
        answers[k] = val
        rec = s["checked"].get(k)
        if rec is not None and rec["answer"] == _norm(val) and (not it.multi or val):
            st.caption(f"[item{k}:{'✓' if rec['ok'] else '✗'}] " + ("" if rec["ok"] else it.principle))
    if st.button(check_label, key=ns_key(instance_id, name, "check")):
        if any((v is None) or (it.multi and not v) for it, v in zip(items, answers.values())):
            st.warning("Answer every item before checking.")
        else:
            for k, it in enumerate(items, 1):
                s["checked"][k] = {"answer": _norm(answers[k]), "ok": _is_correct(it, answers[k])}
            s["solved"] = all(r["ok"] for r in s["checked"].values()) and len(s["checked"]) == len(items)
            st.rerun()
    return bool(s["solved"])


# ---------------------------------------------------------------------------
# prediction_task
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class PItem:
    label: str
    options: tuple[str, ...]
    actual: str                  # the ENGINE's answer - never displayed before commit


def prediction_task(instance_id: str, name: str, items: list[PItem], reveal: Callable[[], None] | None = None,
                    *, commit_label: str = "Commit prediction and run the analyzer") -> bool:
    s = state(instance_id).setdefault(name, {"committed": None, "recon": None, "solved": False})
    locked = s["committed"] is not None
    picks: dict[int, Any] = {}
    for k, it in enumerate(items, 1):
        wkey = ns_key(instance_id, name, f"item{k}")
        val = st.selectbox(it.label, list(it.options), index=None, key=wkey, placeholder="Predict...", disabled=locked)
        picks[k] = val
    if not locked:
        if st.button(commit_label, key=ns_key(instance_id, name, "commit")):
            if any(v is None for v in picks.values()):
                st.warning("Make every prediction before committing - the analyzer's answer stays hidden until then.")
            else:
                s["committed"] = dict(picks)
                st.rerun()
        return False

    diffs: list[int] = []
    st.markdown("**Analyzer result**")
    for k, it in enumerate(items, 1):
        predicted = s["committed"][k]
        match = predicted == it.actual
        if not match:
            diffs.append(k)
        st.caption(f"[item{k}:{'match' if match else 'differs'}] Item {k}: you predicted **{predicted}**; the analyzer found **{it.actual}**")
    if reveal is not None:
        reveal()
    st.markdown("**Reconcile**")
    options = [ALL_MATCHED] + [f"item {k}" for k in range(1, len(items) + 1)]
    correct = (ALL_MATCHED,) if not diffs else tuple(f"item {k}" for k in diffs)
    rkey = ns_key(instance_id, name, "recon")
    chosen = st.multiselect("Which of your predictions differed from the analyzer?", options, key=rkey)
    rec = s["recon"]
    if rec is not None and rec["answer"] == _norm(chosen) and chosen:
        st.caption(f"[recon:{'✓' if rec['ok'] else '✗'}] " + ("" if rec["ok"] else "Compare each prediction with the evidence above, one item at a time."))
    if st.button("Check my reconciliation", key=ns_key(instance_id, name, "reconcheck")):
        if not chosen:
            st.warning("Choose at least one option.")
        else:
            ok = _norm(chosen) == tuple(sorted(correct))
            s["recon"] = {"answer": _norm(chosen), "ok": ok}
            s["solved"] = s["solved"] or ok
            st.rerun()
    return bool(s["solved"])


# ---------------------------------------------------------------------------
# repair_task
# ---------------------------------------------------------------------------


def repair_task(instance_id: str, name: str, original: sm.SemanticProgram, *, require_clean: bool = False,
                min_improving: int = 1, seed_versions: list[str] | None = None) -> tuple[bool, sm.SemanticProgram]:
    """Controlled source repair with a real pipeline re-run. Versions are a
    chain: v0 is the untouched original; each applied edit yields a NEW
    version (`seed_versions` lets a later stage CONTINUE an earlier stage's
    chain). Returns (solved, current_semantic_program)."""
    initial = list(seed_versions) if seed_versions else [original.source]
    s = state(instance_id).setdefault(name, {"versions": initial, "improving": 0, "log": [], "solved": False})
    current = sm.analyze_program(s["versions"][-1])
    st.markdown(f"**Version v{len(s['versions']) - 1}** - parser: `{current.parser_status}` - semantic: `{current.semantic_status}`")
    show_source(current, title=f"SOURCE (v{len(s['versions']) - 1})")
    if current.analyzed:
        edits = repair.enumerate_edits(current)
        labels = [e.label for e in edits]
        choice = st.selectbox("Choose ONE controlled edit", labels, index=None, key=ns_key(instance_id, name, "edit", str(len(s["versions"]))),
                              placeholder="Choose an edit...")
        if st.button("Apply the edit and re-run the pipeline", key=ns_key(instance_id, name, "apply")):
            if choice is None:
                st.warning("Choose an edit first.")
            else:
                edit = edits[labels.index(choice)]
                new_source = repair.apply_edit(current.source, edit)
                after = sm.analyze_program(new_source)
                outcome = repair.compare_repair(current, after)
                s["versions"].append(new_source)
                s["log"].append({
                    "label": edit.label, "improved": outcome.improved, "before": outcome.before_status, "after": outcome.after_status,
                    "before_primary": outcome.before_primary, "after_primary": outcome.after_primary,
                    "resolved": [list(x) for x in outcome.resolved], "introduced": [list(x) for x in outcome.introduced], "parser_ok": outcome.parser_ok,
                })
                if outcome.improved:
                    s["improving"] += 1
                st.rerun()
    else:
        st.error("This version is not accepted by the parser, so it has no semantic result. Undo the last edit.")
    if len(s["versions"]) > 1 and st.button("Undo the last edit", key=ns_key(instance_id, name, "undo")):
        s["versions"].pop()
        rec = s["log"].pop()
        if rec["improved"]:
            s["improving"] -= 1
        st.rerun()
    if s["log"]:
        st.markdown("**Re-run history**")
        for i, rec in enumerate(s["log"], 1):
            verdict = "IMPROVED" if rec["improved"] else ("PARSER BROKE" if not rec["parser_ok"] else "NO IMPROVEMENT")
            st.caption(f"[edit{i}:{verdict}] {rec['label']} - primary errors {rec['before_primary']} -> {rec['after_primary']}; "
                       f"status {rec['before']} -> {rec['after']}"
                       + (f"; resolved {len(rec['resolved'])}" if rec['resolved'] else "")
                       + (f"; NEW: {', '.join(c for c, _ in map(tuple, rec['introduced']))}" if rec['introduced'] else ""))
    ok = s["improving"] >= min_improving and (not require_clean or current.semantic_status == sm.SEMANTIC_STATUS_CLEAN)
    s["solved"] = s["solved"] or ok
    return bool(s["solved"]), current


# ---------------------------------------------------------------------------
# Cumulative Compiler Forge status (Part 55/63) - read from the REAL project
# ---------------------------------------------------------------------------


def forge_status_lines() -> list[str]:
    from components.compiler_construction import cc_forge_state as forge
    p = forge.ensure_project()
    sc = p["semantic_contract"]
    v1 = f"{sc['language_version']} extends {sc['extends']}" if sc["language_version"] else "not adopted yet"
    review = sc.get("last_review") or {}
    return [
        "COMPILER FORGE",
        "├─ Language",
        f"│    ├─ V0 contract: {p['language_contract']['status']}",
        f"│    └─ V1 semantic extension: {v1}",
        "├─ Frontend",
        f"│    ├─ Lexer: {p['lexical_spec']['status']}",
        f"│    ├─ Grammar: {p['syntax_contract']['status']}",
        f"│    ├─ Predictive parser: {p['parser_spec']['parser_contract_status']}",
        f"│    └─ Arc 6 recovery / diagnostics (V0 grammar only): {p['diagnostic_spec']['diagnostic_contract_status']}",
        "├─ Meaning",
        f"│    ├─ Scopes: {review.get('scope_count', '-')}",
        f"│    ├─ Symbols: {review.get('symbol_count', '-')}",
        f"│    ├─ Bindings: {review.get('binding_count', '-')}",
        f"│    ├─ Types: {sc['type_rules'] or 'rules not recorded'}",
        f"│    └─ Diagnostics: {review.get('diagnostic_count', '-')}",
        "└─ Status",
        f"     └─ {'Semantic analysis ready' if sc['status'] == 'semantic_ready' else 'Semantic analysis: ' + sc['status']}",
    ]


def forge_status_panel() -> None:
    st.markdown("**Compiler Forge - current state (read from your persisted project)**")
    st.code("\n".join(forge_status_lines()), language=None)
