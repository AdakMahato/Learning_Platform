"""Compiler Construction Arc 8's shared interaction primitives.

Every graded Arc 8 stage is built from a small set of STRUCTURED task shapes.
None of them shows an answer before the learner has committed, none reveals
the answer after a wrong attempt (only the PRINCIPLE being violated), and every
one validates the learner's construction against the real engine:

  choice_task        per-item selectboxes / multiselects, checked ✓/✗ per item
  prediction_task    predict -> COMMIT (locks) -> engine result -> RECONCILE
  edge_builder_task  construct dependency edges one at a time; validated as a SET
  order_task         build an evaluation schedule; ANY valid topological order passes
  rule_builder_task  assemble a semantic equation from structured controls
  rule_repair_task   edit the RULE SET, the real engine re-runs, verified by result
  graph_repair_task  edit a DRAFT dependency graph, re-run, verified by result
  stale_task         change a rule, predict the stale set, compare with the engine

State lives under ONE namespaced root `cc_arc8_state` keyed by instance id;
every widget key is `<instance>_a8_<name>_...` (never a bare key, never a
Mission-Engine `_next`/`_previous` suffix).

Driver protocol for the AppTest walkthroughs: per-item keys end `_item<k>`;
verdict captions contain `[item<k>:✓|✗|match|differs]`, `[edge<k>:✓|✗]`,
`[order:valid|invalid]`, `[fix<k>:...]`; a solved task shows a `✓` caption.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

import streamlit as st

from components import interaction_tracking
from components.compiler_construction import cc_arc8_attribute_model as am
from components.compiler_construction import cc_arc8_dependency_model as dg
from components.compiler_construction import cc_arc8_evaluation_model as ev
from components.compiler_construction import cc_arc8_invalidation_model as inv
from components.compiler_construction import cc_arc8_profile as prof
from components.compiler_construction import cc_arc8_repair_model as rp
from components.compiler_construction import cc_arc8_rule_model as rm
from components.compiler_construction import cc_arc8_scope_flow_model as sf

_STATE_ROOT = "cc_arc8_state"
ALL_MATCHED = "All predictions matched"


def instance_of(config: dict[str, Any] | None) -> str:
    return (config or {}).get("instance_id", "default")


def ns_key(instance_id: str, *parts: str) -> str:
    return "_".join((instance_id, "a8", *parts))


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
    st.code("\n".join(f"{i + 1:>2} | {ln}" for i, ln in enumerate(source.split("\n"))), language=None)


def label_of(flow: prof.FlowProgram, iid: str) -> str:
    """`N3.type  (Integer 3)` - the instance id plus a human hint about its node."""
    node_id, attr = am.split_instance_id(iid)
    node = flow.tree.nodes.get(node_id)
    if node is None:
        return iid
    text = flow.tree.text(node_id)
    extra = node.kind + (f" `{text}`" if text and len(text) < 28 else "")
    return f"{iid}  ({extra})"


# ---------------------------------------------------------------------------
# choice_task / prediction_task
# ---------------------------------------------------------------------------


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
    # graduated feedback: a task of 4+ items shows per-item marks for the first DETAIL_ATTEMPTS failed drafts only; after that a
    # single "not yet correct" line - otherwise a long item list could be solved one item at a time without any reasoning
    detailed = len(items) < 4 or s["fails"] <= DETAIL_ATTEMPTS
    answers: dict[int, Any] = {}
    for k, it in enumerate(items, 1):
        wkey = ns_key(instance_id, name, f"item{k}")
        if it.multi:
            val = st.multiselect(it.label, list(it.options), key=wkey)
        else:
            val = st.selectbox(it.label, list(it.options), index=None, key=wkey, placeholder="Choose...")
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
                s["fails"] = s["fails"] + 1
                s["last_failed"] = draft
            st.rerun()
    return bool(s["solved"])


def prediction_task(instance_id: str, name: str, items: list[PItem], reveal: Callable[[], None] | None = None,
                    *, commit_label: str = "Commit prediction and run the engine") -> bool:
    s = state(instance_id).setdefault(name, {"committed": None, "recon": None, "solved": False})
    locked = s["committed"] is not None
    picks: dict[int, Any] = {}
    for k, it in enumerate(items, 1):
        picks[k] = st.selectbox(it.label, list(it.options), index=None, key=ns_key(instance_id, name, f"item{k}"), placeholder="Predict...", disabled=locked)
    if not locked:
        if st.button(commit_label, key=ns_key(instance_id, name, "commit")):
            if any(v is None for v in picks.values()):
                st.warning("Make every prediction before committing - the engine's answer stays hidden until then.")
            else:
                s["committed"] = dict(picks)
                st.rerun()
        return False
    diffs: list[int] = []
    st.markdown("**Engine result**")
    for k, it in enumerate(items, 1):
        predicted = s["committed"][k]
        match = predicted == it.actual
        if not match:
            diffs.append(k)
        st.caption(f"[item{k}:{'match' if match else 'differs'}] Item {k}: you predicted **{predicted}**; the engine found **{it.actual}**")
    if reveal is not None:
        reveal()
    st.markdown("**Reconcile**")
    options = [ALL_MATCHED] + [f"item {k}" for k in range(1, len(items) + 1)]
    correct = (ALL_MATCHED,) if not diffs else tuple(f"item {k}" for k in diffs)
    chosen = st.multiselect("Which of your predictions differed from the engine?", options, key=ns_key(instance_id, name, "recon"))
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
# edge_builder_task
# ---------------------------------------------------------------------------


MARKED_UNIVERSE_LIMIT = 3         # per-edge marks only on the tiniest boards (<= 6 ordered pairs)
DETAIL_ATTEMPTS = 3               # detailed counts are shown for the first three FAILED drafts of a board; afterwards only "not yet correct"


def judge_edges(edges, expected) -> dict:
    """Pure judgement of a drafted edge SET against the required set (every required edge present, no other edge)."""
    have = {tuple(e) for e in edges}
    missing = sorted(expected - have)
    wrong = sorted(have - expected)
    return {"missing": len(missing), "wrong": len(wrong), "missing_pairs": missing, "wrong_pairs": wrong, "solved": not missing and not wrong and bool(have)}


def edge_builder_task(instance_id: str, name: str, flow: prof.FlowProgram, universe: list[str], expected: frozenset[tuple[str, str]],
                      *, check_label: str = "Check my dependency graph") -> bool:
    """The learner constructs directed edges `source -> dependent`. The set is judged AS A SET: every required edge
    must be present and no other. Feedback is deliberately COARSE on larger boards: a check reports how many edges
    are wrong and how many required edges are missing, and - only when the board is small (<= 6 instances) - marks
    each drafted edge. It never names a missing edge and never says which wrong edge is merely reversed, so the
    board cannot be solved by probing one pair at a time."""
    s = state(instance_id).setdefault(name, {"edges": [], "checked": None, "solved": False, "fails": 0, "last_failed": None})
    labels = {i: label_of(flow, i) for i in universe}
    rev = {v: k for k, v in labels.items()}
    opts = [labels[i] for i in universe]
    marked = len(universe) <= MARKED_UNIVERSE_LIMIT
    c1, c2, c3 = st.columns([3, 3, 1])
    with c1:
        src = st.selectbox("Dependency SOURCE (the attribute a rule reads)", opts, index=None, key=ns_key(instance_id, name, "src"), placeholder="Source...")
    with c2:
        tgt = st.selectbox("Dependent TARGET (the attribute the rule defines)", opts, index=None, key=ns_key(instance_id, name, "tgt"), placeholder="Target...")
    with c3:
        st.markdown("&nbsp;", unsafe_allow_html=True)
        if st.button("Add edge", key=ns_key(instance_id, name, "add")):
            if src is None or tgt is None:
                st.warning("Choose both ends of the edge.")
            elif src == tgt:
                st.warning("An attribute cannot be added as its own dependency here.")
            elif (rev[src], rev[tgt]) in [tuple(e) for e in s["edges"]]:
                st.warning("That edge is already in your graph.")
            else:
                s["edges"].append((rev[src], rev[tgt]))
                s["checked"] = None
                st.rerun()
    st.markdown(f"**Your graph - {len(s['edges'])} edge(s)**")
    ck = s["checked"]
    wrong_set = {tuple(e) for e in (ck or {}).get("wrong_pairs", [])}
    for k, (a, b) in enumerate(s["edges"], 1):
        cols = st.columns([8, 1])
        mark = ""
        if ck is not None and marked:
            mark = "[edge%d:%s] " % (k, "✗" if (a, b) in wrong_set else "✓")
        with cols[0]:
            st.caption(f"{mark}{a}  →  {b}")
            if ck is not None and marked and (a, b) in wrong_set:
                st.caption("No semantic rule creates this dependency.")
        with cols[1]:
            if st.button("✕", key=ns_key(instance_id, name, f"rm{k}")):
                s["edges"].pop(k - 1)
                s["checked"] = None
                st.rerun()
    if ck is not None and not ck["solved"]:
        if s.get("fails", 0) <= DETAIL_ATTEMPTS:
            st.caption(f"[graph:{ck['wrong']} wrong, {ck['missing']} missing] {ck['wrong']} drafted edge(s) are not required dependencies and {ck['missing']} required "
                       f"dependenc{'y is' if ck['missing'] == 1 else 'ies are'} still missing.")
        else:
            st.caption("[graph:retry] Not yet correct. Detailed counts are shown only for the first three attempts on a board - from here, re-derive each dependency from the rule equations instead of probing pairs.")
        st.caption("Principle: an edge points from the attribute a rule READS to the attribute that rule DEFINES. Re-read each rule's equation to decide both the pair and its direction.")
    if st.button(check_label, key=ns_key(instance_id, name, "check")):
        s["checked"] = judge_edges(s["edges"], expected)
        s["solved"] = s["solved"] or s["checked"]["solved"]
        draft_key = tuple(sorted(tuple(e) for e in s["edges"]))
        if not s["checked"]["solved"] and draft_key != s.get("last_failed"):
            s["fails"] = s.get("fails", 0) + 1                 # only a NEW failed draft counts: re-checking the same draft teaches nothing
            s["last_failed"] = draft_key
        st.rerun()
    return bool(s["solved"])


# ---------------------------------------------------------------------------
# order_task
# ---------------------------------------------------------------------------


def order_task(instance_id: str, name: str, flow: prof.FlowProgram, universe: list[str], *, check_label: str = "Check my schedule") -> bool:
    """The learner builds an evaluation schedule. ANY order in which every dependency precedes its
    dependent is accepted - there is no single 'right' order."""
    s = state(instance_id).setdefault(name, {"order": [], "report": None, "solved": False})
    remaining = [i for i in sorted(universe) if i not in s["order"]]
    labels = {i: label_of(flow, i) for i in universe}
    rev = {v: k for k, v in labels.items()}
    if remaining:
        pick = st.selectbox("Next to evaluate", [labels[i] for i in remaining], index=None, key=ns_key(instance_id, name, "pick", str(len(s["order"]))), placeholder="Choose the next attribute...")
        c1, c2 = st.columns(2)
        with c1:
            if st.button("Append to schedule", key=ns_key(instance_id, name, "append")):
                if pick is None:
                    st.warning("Choose an attribute to append.")
                else:
                    s["order"].append(rev[pick])
                    s["report"] = None
                    st.rerun()
        with c2:
            if s["order"] and st.button("Undo last", key=ns_key(instance_id, name, "undo")):
                s["order"].pop()
                s["report"] = None
                st.rerun()
    else:
        if st.button("Undo last", key=ns_key(instance_id, name, "undo")):
            s["order"].pop()
            s["report"] = None
            st.rerun()
    st.markdown(f"**Your schedule - {len(s['order'])} of {len(universe)}**")
    if s["order"]:
        st.code("\n".join(f"{n + 1:>2}. {i}" for n, i in enumerate(s["order"])), language=None)
    rep = s["report"]
    if rep is not None:
        if rep["valid"]:
            st.caption("[order:valid] Every dependency precedes its dependent. (Other valid orders exist too.)")
        else:
            st.caption("[order:invalid] " + " ".join(rep["messages"]))
    if st.button(check_label, key=ns_key(instance_id, name, "check")):
        report = ev.validate_order(flow.graph, list(s["order"]), set(universe))
        msgs = []
        pos = {i: n for n, i in enumerate(s["order"])}
        for p in report.problems:
            if p.kind == "PRECEDENCE":
                first = min((pos[t] for _, t in p.detail), default=0) + 1
                msgs.append(f"{len(p.detail)} dependency edge(s) are violated - for example, the attribute at position {first} is scheduled before something it depends on.")
            elif p.kind == "MISSING":
                msgs.append(f"{len(p.detail)} required attribute(s) are not scheduled yet.")
            elif p.kind == "DUPLICATE":
                msgs.append("An attribute is scheduled more than once.")
            elif p.kind == "CYCLE":
                msgs.append("A cyclic component can never be scheduled.")
            else:
                msgs.append(p.message)
        s["report"] = {"valid": report.valid, "messages": msgs}
        s["solved"] = s["solved"] or report.valid
        st.rerun()
    return bool(s["solved"])


# ---------------------------------------------------------------------------
# rule_builder_task
# ---------------------------------------------------------------------------

_OP_ORDER = ("COPY", "KEEP_ENV", "CONST", "ENTER_SCOPE", "DECLARE", "DECLARE_SYMBOL", "LOOKUP", "TYPE_OF", "SCOPE_OF", "TYPE_RULE",
             "UNARY_TYPE_RULE", "COMPATIBLE", "OPERATOR_CHECK", "UNARY_OPERATOR_CHECK", "PRINT_CHECK")


def ref_options(kind: str, domain: str | None = None) -> list[rm.Ref]:
    out = []
    roles = ["self"] + list(am.SCHEMA.role_order(kind)) + (list(am.LIST_ROLES) if kind in am.SCHEMA.list_kinds else [])
    for role in roles:
        for a in am.CATALOG.attributes:
            if domain is not None and a.domain != domain:
                continue
            if am.SCHEMA.kinds_of_role(kind, role) & a.kinds:
                out.append(rm.Ref(role, a.name))
    return out


def rule_builder_task(instance_id: str, name: str, canonical_id: str) -> bool:
    """Assemble the equation for the canonical rule's TARGET. Accepted when it validates AND behaves
    like the canonical rule on probe programs - not when it is textually the stored answer."""
    s = state(instance_id).setdefault(name, {"verdict": None, "solved": False, "built": ""})
    canon = rm.FORGELANG_RULES.by_id(canonical_id)
    tdef = am.CATALOG.get(canon.target.attr)
    st.markdown(f"**Define:** `{canon.kind}.{canon.target.attr if canon.target.role == 'self' else canon.target.role + '.' + canon.target.attr}` "
                f"&nbsp; ({tdef.direction}, holds a {tdef.domain} value)")
    op = st.selectbox("Operation", list(_OP_ORDER), index=None, key=ns_key(instance_id, name, "op"), placeholder="Choose an operation...")
    args: list[Any] = []
    complete = False
    if op is not None:
        doms, _ = rm.OPS[op]
        if op == "CONST":
            consts = [k for k, d in rm.CONST_DOMAIN.items() if d == tdef.domain]
            v = st.selectbox("Constant", consts, index=None, key=ns_key(instance_id, name, "const"), placeholder="Choose a constant...")
            if v is not None:
                args = [rm.Const(v)]
                complete = True
        else:
            picks = []
            for j, d in enumerate(doms):
                options = ref_options(canon.kind, None if d == rm.ANY else d)
                if not options:
                    st.caption(f"(no attribute of {canon.kind} holds a {d} value)")
                labels = [r.text() for r in options]
                choice = st.selectbox(f"Input {j + 1}" + (f" ({d})" if d != rm.ANY else ""), labels, index=None, key=ns_key(instance_id, name, f"arg{j}_{op}"), placeholder="Choose an attribute...")
                picks.append(options[labels.index(choice)] if choice is not None else None)
            if all(p is not None for p in picks) and picks:
                args = picks
                complete = True
            elif not doms:
                complete = True
        if complete:
            preview = rm.RuleDefinition(canon.rule_id, canon.kind, canon.target, rm.Expr(op, tuple(args)))
            st.code(preview.equation(), language=None)
    v = s["verdict"]
    if v is not None and v.get("built") == (op, tuple(a.text() for a in args)):
        if v["kind"] == "invalid":
            for pmsg in v["problems"]:
                st.caption(f"[rule:✗] {pmsg}")
        elif v["kind"] == "lclass":
            st.caption(f"[rule:✗] This rule computes the right values, but it reads `{v['where']}`, which an inherited attribute may not read: the attribution would no longer be L-attributed. Inherited attributes may use only the parent's INHERITED attributes, left siblings and the node's own intrinsic facts.")
        elif v["kind"] == "different":
            st.caption(f"[rule:✗] This rule is well-formed, but it does not behave like the specification: on the probe programs it computes a different value for `{v['where']}`.")
        else:
            st.caption("[rule:✓] Well-formed, and it behaves like the specification on every probe program.")
    if st.button("Check my rule", key=ns_key(instance_id, name, "build")):
        if not complete:
            st.warning("Complete the operation and its inputs first.")
        else:
            cand = rp.build_rule(canon, op, tuple(args))
            verdict = rp.judge_built_rule(cand, canonical_id)
            built = (op, tuple(a.text() for a in args))
            if not verdict.valid:
                s["verdict"] = {"kind": "invalid", "problems": [p.message for p in verdict.problems], "built": built}
            elif verdict.l_violation:
                s["verdict"] = {"kind": "lclass", "where": verdict.l_violation, "built": built}
            elif not verdict.behaves_like_canonical:
                s["verdict"] = {"kind": "different", "where": verdict.first_difference, "built": built}
            else:
                s["verdict"] = {"kind": "ok", "built": built}
                s["solved"] = True
            st.rerun()
    return bool(s["solved"])


# ---------------------------------------------------------------------------
# rule_repair_task
# ---------------------------------------------------------------------------


def _score(o: rp.RuleRepairOutcome) -> tuple:
    return (0 if o.verified else 1, o.cycles, o.blocked, o.diffs)


def _evidence_lines(source: str, ruleset: rm.RuleSet) -> list[str]:
    """What the engine shows about a damaged rule set: cycles it found and the first facts that disagree with Arc 7."""
    flow = prof.analyze_flow(source, ruleset)
    if not flow.analyzed:
        return []
    lines = [f"cycle: {c.text()}" for c in flow.result.cycles[:2]]
    from components.compiler_construction import cc_arc8_semantic_crosscheck as xc
    lines += [d.text() for d in xc.cross_check(source, flow).diffs[:3]]
    return lines


def rule_repair_task(instance_id: str, name: str, source: str, broken: rm.RuleSet, focus: list[str], *, show_summary: bool = True,
                     faulty: tuple[str, ...] | None = None, diag_options: tuple[str, ...] | None = None) -> tuple[bool, rm.RuleSet]:
    """Edit the RULE SET. Each edit is applied to a copy, the real engine re-runs, and success means the
    evaluation completes, is acyclic and agrees with Arc 7 - never that a particular string was chosen.

    With `faulty`, the learner must FIRST diagnose which rule(s) are at fault from the engine's evidence; only then does
    the edit menu unlock, restricted to the diagnosed rules. A wrong diagnosis teaches the principle, never the rule."""
    s = state(instance_id).setdefault(name, {"versions": [broken], "log": [], "solved": False})
    current: rm.RuleSet = s["versions"][-1]
    outcome = rp.verify_rule_repair(source, current)
    if show_summary:
        st.markdown(f"**Rule set v{len(s['versions']) - 1}** - evaluation complete: `{outcome.complete}` - cycles: `{outcome.cycles}` - blocked attributes: `{outcome.blocked}` - differences from Arc 7: `{outcome.diffs}`")
        ev_lines = _evidence_lines(source, current)
        if ev_lines:
            st.code(chr(10).join(ev_lines), language=None)
    if faulty is not None:
        opts = tuple(sorted(set(diag_options or focus) | set(faulty)))
        items = [Item("Diagnosis - which rule(s) are at fault? Read the evidence above first.", opts, tuple(sorted(faulty)),
                      "Find the FIRST fact that is wrong, then look upstream: the fault is in a rule that defines an attribute that fact depends on - a rule whose inputs or function do not match what it is supposed to express. Rules that only feed correct facts are not at fault.", multi=True)]
        if not choice_task(instance_id, name + "_diag", items, check_label="Check my diagnosis"):
            st.caption("The edit menu unlocks once the diagnosis is correct.")
            return bool(s["solved"]), current
        focus = list(faulty)
    edits = rp.enumerate_rule_edits(current, focus)
    labels = [e.label for e in edits]
    choice = st.selectbox("Choose ONE rule edit", labels, index=None, key=ns_key(instance_id, name, "edit", str(len(s["versions"]))), placeholder="Choose an edit...")
    if st.button("Apply the edit and re-run the engine", key=ns_key(instance_id, name, "apply")):
        if choice is None:
            st.warning("Choose an edit first.")
        else:
            edit = edits[labels.index(choice)]
            new = rp.apply_rule_edit(current, edit)
            after = rp.verify_rule_repair(source, new)
            verdict = "IMPROVED" if _score(after) < _score(outcome) else ("NO CHANGE" if _score(after) == _score(outcome) else "WORSE")
            s["versions"].append(new)
            s["log"].append({"label": edit.label, "verdict": verdict, "before": list(_score(outcome)), "after": list(_score(after)), "verified": after.verified})
            st.rerun()
    if len(s["versions"]) > 1 and st.button("Undo the last edit", key=ns_key(instance_id, name, "undo")):
        s["versions"].pop()
        s["log"].pop()
        st.rerun()
    for i, rec in enumerate(s["log"], 1):
        st.caption(f"[fix{i}:{rec['verdict']}] {rec['label']} - cycles/blocked/diffs {rec['before'][1:]} → {rec['after'][1:]}" + (" - VERIFIED" if rec["verified"] else ""))
    s["solved"] = s["solved"] or outcome.verified and len(s["versions"]) > 1
    return bool(s["solved"]), current


# ---------------------------------------------------------------------------
# graph_repair_task
# ---------------------------------------------------------------------------


def graph_repair_task(instance_id: str, name: str, source: str, start_ops: tuple, focus: set[str] | None = None) -> tuple[bool, prof.FlowProgram]:
    """Edit a DRAFT dependency graph (starting from `start_ops` applied to the rule-derived graph).
    Verified by re-evaluating: the drafted graph must evaluate completely to the rule-derived values."""
    s = state(instance_id).setdefault(name, {"ops": list(start_ops), "log": [], "solved": False})
    canon = prof.analyze_flow(source)
    flow = prof.analyze_flow(source, draft=tuple(s["ops"]))
    same, _ = rp.draft_outcome(source, tuple(s["ops"]))
    r = flow.result
    st.markdown(f"**Draft graph** - evaluation complete: `{r.complete}` - blocked: `{len(r.by_status(ev.BLOCKED))}` - cycles: `{len(r.cycles)}` - same values as the rule-derived graph: `{same}`")
    edits = rp.enumerate_edge_edits(flow.graph, canon.graph, focus)
    labels = [e.label for e in edits]
    choice = st.selectbox("Choose ONE graph edit", labels, index=None, key=ns_key(instance_id, name, "edit", str(len(s["ops"]))), placeholder="Choose an edit...")
    if st.button("Apply the edit and re-run the engine", key=ns_key(instance_id, name, "apply")):
        if choice is None:
            st.warning("Choose an edit first.")
        else:
            e = edits[labels.index(choice)]
            s["ops"].append((e.op, e.source, e.target))
            after_same, after = rp.draft_outcome(source, tuple(s["ops"]))
            before_score = (0 if same else 1, len(r.cycles), len(r.by_status(ev.BLOCKED)))
            after_score = (0 if after_same else 1, len(after.result.cycles), len(after.result.by_status(ev.BLOCKED)))
            s["log"].append({"label": e.label, "verdict": "IMPROVED" if after_score < before_score else ("NO CHANGE" if after_score == before_score else "WORSE"), "same": after_same})
            st.rerun()
    if len(s["ops"]) > len(start_ops) and st.button("Undo the last edit", key=ns_key(instance_id, name, "undo")):
        s["ops"].pop()
        s["log"].pop()
        st.rerun()
    for i, rec in enumerate(s["log"], 1):
        st.caption(f"[gfix{i}:{rec['verdict']}] {rec['label']}" + (" - VERIFIED" if rec["same"] else ""))
    s["solved"] = s["solved"] or (same and len(s["ops"]) > len(start_ops))
    return bool(s["solved"]), flow


# ---------------------------------------------------------------------------
# stale_task
# ---------------------------------------------------------------------------


def stale_task(instance_id: str, name: str, source: str, ruleset: rm.RuleSet, candidate_edits: list[rp.RuleEdit]) -> bool:
    """Change ONE rule (chosen by the learner), predict which attribute instances become STALE, then
    compare with the engine. Staleness follows dependencies transitively - not just the direct target."""
    s = state(instance_id).setdefault(name, {"solved": False})
    before = prof.analyze_flow(source, ruleset)
    labels = [e.label for e in candidate_edits]
    choice = st.selectbox("Change which rule?", labels, index=None, key=ns_key(instance_id, name, "edit"), placeholder="Choose a rule change...")
    if choice is None:
        st.caption("Choose a rule change to begin - nothing is re-evaluated until you commit a prediction.")
        return False
    edit = candidate_edits[labels.index(choice)]
    new = rp.apply_rule_edit(ruleset, edit)
    after = prof.analyze_flow(source, new)
    impact = inv.rule_change_impact(before.graph, after.graph, ruleset, new)
    universe = sorted(set(before.graph.instances) | set(after.graph.instances), key=before.graph.order_key)
    decoys = [i for i in universe if i not in impact.stale][:6]
    pool = sorted(set(impact.stale) | set(decoys), key=before.graph.order_key)
    items = [Item("Select EVERY attribute instance that becomes STALE when this rule changes:", tuple(pool), tuple(impact.stale),
                  "Staleness flows along dependency edges: everything that depends, directly or through others, on an instance defined by the changed rule is stale - not only its direct target.", multi=True)]
    solved = choice_task(instance_id, name + "_stale", items)
    if solved:
        st.markdown("**Engine result after re-evaluation**")
        rep = prof.recompute_after_rule_change(before, new)
        for iid, a, b in rep.value_deltas[:12]:
            st.caption(f"{iid}: {a} → {b}")
        st.caption(f"{len(impact.stale)} stale instance(s); changed value(s): {len(rep.value_deltas)}.")
        s["solved"] = True
    return bool(s["solved"])


# ---------------------------------------------------------------------------
# Forge status panel (Arc 8)
# ---------------------------------------------------------------------------


def forge_status_lines() -> list[str]:
    from components.compiler_construction import cc_forge_state as forge
    p = forge.ensure_project()
    sc, af = p["semantic_contract"], p["attribute_flow_contract"]
    last = af.get("last_flow_summary") or {}
    return [
        "COMPILER FORGE",
        "├─ Language",
        f"│    └─ {(sc['language_version'] or 'FL-0')} (V1 semantic extension: {'adopted' if sc['language_version'] else 'not yet'})",
        "├─ Frontend",
        f"│    ├─ Parser: {p['parser_spec']['parser_contract_status']}",
        f"│    └─ Semantic analysis (Arc 7): {sc['status']}",
        "├─ Information flow (Arc 8)",
        f"│    ├─ Attribute catalog: {len(af.get('attribute_catalog') or [])} attributes",
        f"│    ├─ Verified rule set: {(af.get('rule_sets') or [{}])[0].get('fingerprint', '-') if af.get('rule_sets') else '-'}",
        f"│    ├─ Dependency instances / edges: {last.get('instances', '-')} / {last.get('edges', '-')}",
        f"│    └─ Arc 7 cross-check: {(af.get('last_verified_program') or {}).get('crosscheck', '-')}",
        "└─ Status",
        f"     └─ {'Information flow ready' if af['status'] == 'information_flow_ready' else 'Information flow: ' + af['status']}",
    ]


def forge_status_panel() -> None:
    st.markdown("**Compiler Forge - current state (read from your persisted project)**")
    st.code("\n".join(forge_status_lines()), language=None)
