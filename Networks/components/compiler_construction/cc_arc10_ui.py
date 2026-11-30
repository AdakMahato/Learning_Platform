"""Compiler Construction Arc 10's shared interaction primitives.

Every graded Arc 10 stage is built from a small set of STRUCTURED task shapes. None shows an answer before the learner has committed; none reveals the
answer after a wrong attempt (only the PRINCIPLE being violated); every one is judged by a pure function over the real model, so a learner's draft is
examined by the same validator / trace that judge the compiler's own canonical layout.

  choice_task / prediction_task   per-item selectboxes; predict -> COMMIT (locks) -> engine result -> RECONCILE
  arrange_task                    put steps in order (optionally: any order accepted by a validity test)
  mapping_task                    place owners (symbols / temporaries) into frame cells; judged by the storage validator and the layout-equivalence layer
  events_task                     build a scope / lifetime event sequence; judged against the DERIVED events
  classify_task                   assign each scenario a category (regions)
  map_repair_task / life_repair_task   diagnose FIRST (which owner, which invariant), then edit, then re-run the validator and the storage replay

CONTRACTS (always shown): CANONICAL = reproduce the deterministic allocation policy; VALID REPRESENTATION = any structurally valid layout of the same storage
objects (cells may be renamed) is accepted.

Feedback policy (graduated, identical across tasks): the first three failed drafts of a task get principle-level feedback; afterwards only "not yet
correct", so a task cannot be solved by probing one option at a time. State lives under ONE namespaced root `cc_arc10_state` keyed by instance id; every
widget key is `<instance>_a10_<name>_...`.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

import streamlit as st

from components import interaction_tracking
from components.compiler_construction import cc_arc10_equivalence as EQ
from components.compiler_construction import cc_arc10_faults as FL
from components.compiler_construction import cc_arc10_profile as RP
from components.compiler_construction import cc_arc10_validator as V
from components.compiler_construction.cc_arc10_model import (INVARIANTS, SLOT, STACK, TEMP, Location, Report, StorageMap, StorageObject)

_STATE_ROOT = "cc_arc10_state"
DETAIL_ATTEMPTS = 3
ALL_MATCHED = "All predictions matched"
CANONICAL = "canonical"
VALID = "valid"
CANONICAL_CONTRACT = ("Contract - CANONICAL: reproduce the canonical allocation policy of the ForgeLang runtime model "
                      "(source variables take slots in declaration order; a temporary tN takes temporary cell N).")
VALID_CONTRACT = ("Contract - VALID REPRESENTATION: build a valid runtime layout of these storage objects. Equivalent cell names are accepted; "
                  "collisions, wrong kinds, wrong frames or wrong owners are not.")
INVARIANT_CHOICES: tuple[str, ...] = tuple(INVARIANTS[c] for c in INVARIANTS)


def instance_of(config: dict[str, Any] | None) -> str:
    return (config or {}).get("instance_id", "default")


def ns_key(instance_id: str, *parts: str) -> str:
    return "_".join((instance_id, "a10", *parts))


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


def show_ir(unit, title: str = "ForgeIR (Arc 9)", marks: dict[int, str] | None = None) -> None:
    st.markdown(f"**{title}**")
    if unit is None or not len(unit):
        st.code("(no instructions)", language=None)
        return
    marks = marks or {}
    st.code(chr(10).join(f"{n:>3}  {i.text()}" + (f"    ← {marks[n]}" if n in marks else "") for n, i in enumerate(unit.instructions)), language=None)


def show_map(smap: StorageMap, title: str = "Storage map") -> None:
    st.markdown(f"**{title}**")
    rows = smap.rows()
    st.dataframe(rows, hide_index=True, width="stretch") if rows else st.code("(no storage objects)", language=None)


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


def prediction_task(instance_id: str, name: str, items: list[PItem], reveal: Callable[[], None] | None = None, *, commit_label: str = "Commit prediction and run the engine") -> bool:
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


def arrange_task(instance_id: str, name: str, items: list[tuple[str, str]], expected_order: list[str], *, check_label: str = "Check my order",
                 accept: Callable[[list[str]], bool] | None = None, hint: str = "Think about which step has to happen before which.") -> bool:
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
        st.caption("[order:✗] Not the order the runtime model requires. " + hint if s["fails"] <= DETAIL_ATTEMPTS else "[order:retry] Not yet correct. Detailed feedback is shown only for the first three attempts.")
    elif v is not None:
        st.caption("[order:✓] This is the order the runtime model requires.")
    if st.button(check_label, key=ns_key(instance_id, name, "check")):
        o = s["order"]
        v = {"solved": bool(o) and (o == list(expected_order) or (accept is not None and accept(list(o))))}
        s["verdict"] = v
        s["solved"] = s["solved"] or v["solved"]
        if not v["solved"] and tuple(o) != s.get("last_failed"):
            s["fails"] += 1
            s["last_failed"] = tuple(o)
        st.rerun()
    return bool(s["solved"])


# ---------------------------------------------------------------------------------------------------- mapping_task
def _cell(text: str, frame: str) -> Location:
    kind = SLOT if text.startswith(SLOT) else TEMP
    return Location(STACK, frame, kind, int(text[len(kind):]))


def cell_options(rt: RP.RuntimeProgram, extra: int = 2) -> tuple[str, ...]:
    return tuple(f"slot{k}" for k in range(len(rt.canonical_map.symbols()) + extra)) + tuple(f"temp{k}" for k in range(len(rt.canonical_map.temps()) + extra))


def candidate_map(rt: RP.RuntimeProgram, placements: dict[str, tuple[str, str]], owners: tuple[str, ...]) -> StorageMap:
    """The canonical map with every owner in `owners` re-placed where the learner put it (owners outside the task keep their canonical cell)."""
    cand = rt.canonical_map
    for owner in owners:
        frame, cell = placements[owner]
        base = rt.canonical_map.by_owner(owner)
        cand = cand.with_object(StorageObject(base.object_id, base.owner_kind, owner, base.type, _cell(cell, frame), base.scope_id, base.node_id, base.span, "learner"))
    return cand


def judge_mapping(rt: RP.RuntimeProgram, placements: dict[str, tuple[str, str]], owners: tuple[str, ...], contract: str) -> dict:
    cand = candidate_map(rt, placements, owners)
    rep = V.validate(rt.input, cand)
    identical = all(cand.by_owner(o).location == rt.canonical_map.by_owner(o).location for o in owners)
    equivalent = EQ.valid_equivalent_layout(rt.input, cand, rt.canonical_map)
    solved = identical if contract == CANONICAL else equivalent
    return {"solved": solved, "valid": rep.valid, "codes": rep.codes(), "identical": identical, "equivalent": equivalent, "report": rep, "map": cand}


def _principle(codes: tuple[str, ...], limit: int = 2) -> str:
    return " ".join(f"({c}) {INVARIANTS[c]}." for c in codes[:limit])


def mapping_task(instance_id: str, name: str, rt: RP.RuntimeProgram, owners: tuple[str, ...], contract: str = VALID, *, check_label: str = "Check my map",
                 initial: dict[str, tuple[str, str]] | None = None) -> bool:
    """Place each owner in a frame cell. Draft widgets are separate from the committed result: only a SOLVED check stores `placed`."""
    s = state(instance_id).setdefault(name, {"verdict": None, "solved": False, "fails": 0, "last_failed": None, "placed": None})
    st.caption(CANONICAL_CONTRACT if contract == CANONICAL else VALID_CONTRACT)
    cells = cell_options(rt)
    frames = ["F0", "F1"]
    picks: dict[str, tuple[str | None, str | None]] = {}
    for owner in owners:
        sym = rt.input.symbol(owner)
        tmp = rt.input.temp(owner)
        label = f"{owner} `{sym.name}` ({sym.type}, declared in {sym.scope_id})" if sym else f"{owner} (temporary, {tmp.type})"
        c1, c2 = st.columns(2)
        init = (initial or {}).get(owner)
        with c1:
            f = st.selectbox(f"{label} - frame", frames, index=frames.index(init[0]) if init else None, key=ns_key(instance_id, name, "frame", owner), placeholder="Frame...")
        with c2:
            ce = st.selectbox("cell", cells, index=cells.index(init[1]) if init else None, key=ns_key(instance_id, name, "cell", owner), placeholder="Cell...")
        picks[owner] = (f, ce)
    v = s["verdict"]
    if v is not None and not v["solved"]:
        if s["fails"] <= DETAIL_ATTEMPTS:
            if v["codes"]:
                st.caption(f"[map:✗] {len(v['codes'])} kind(s) of invariant problem in this layout. " + _principle(v["codes"]))
            else:
                st.caption("[map:✗] This layout is structurally valid, but this task asks for the canonical allocation policy: check how the policy orders and numbers the cells.")
        else:
            st.caption("[map:retry] Not yet correct. Detailed feedback is shown only for the first three attempts - reason from the allocation policy and the invariants.")
    elif v is not None:
        st.caption("[map:✓] This layout satisfies the contract.")
    if st.button(check_label, key=ns_key(instance_id, name, "check")):
        if any(f is None or ce is None for f, ce in picks.values()):
            st.warning("Place every owner (frame and cell) before checking.")
        else:
            res = judge_mapping(rt, {o: (f, ce) for o, (f, ce) in picks.items()}, owners, contract)
            s["verdict"] = {"solved": res["solved"], "codes": res["codes"], "valid": res["valid"]}
            key = tuple(sorted((o, f, ce) for o, (f, ce) in picks.items()))
            if res["solved"]:
                s["solved"] = True
                s["placed"] = tuple(sorted((o, f, ce) for o, (f, ce) in picks.items()))
            elif key != s.get("last_failed"):
                s["fails"] += 1
                s["last_failed"] = key
            st.rerun()
    return bool(s["solved"])


def placed_map(rt: RP.RuntimeProgram, *tasks: dict) -> StorageMap | None:
    """The learner's own committed placements from solved mapping tasks (state dicts), merged over the canonical map's owners; None if any task is unsolved."""
    cand = rt.canonical_map
    for t in tasks:
        if not t.get("solved") or not t.get("placed"):
            return None
        for owner, frame, cell in t["placed"]:
            base = rt.canonical_map.by_owner(owner)
            cand = cand.with_object(StorageObject(base.object_id, base.owner_kind, owner, base.type, _cell(cell, frame), base.scope_id, base.node_id, base.span, "learner"))
    return cand


# ---------------------------------------------------------------------------------------------------- events_task
def judge_events(candidate: list[tuple[str, str]], expected: list[tuple[int, str, str]]) -> dict:
    """The candidate must contain exactly the expected events, in the expected order of STEPS; events that happen at the same step may be listed in any order."""
    if len(candidate) != len(expected):
        return {"solved": False, "bad_group": min(len(candidate), len(expected))}
    pos, group = 0, 0
    for step in dict.fromkeys(s for s, _, _ in expected):
        want = sorted((k, t) for s_, k, t in expected if s_ == step)
        got = sorted(candidate[pos:pos + len(want)])
        if got != want:
            return {"solved": False, "bad_group": group}
        pos += len(want)
        group += 1
    return {"solved": True, "bad_group": None}


def events_task(instance_id: str, name: str, kinds: tuple[str, ...], targets: tuple[str, ...], expected: list[tuple[int, str, str]], *, check_label: str = "Check my events",
                contract_text: str = "Contract - CANONICAL EVENT ORDER: list the events in the order execution produces them; events at the same moment may be listed in either order.") -> bool:
    s = state(instance_id).setdefault(name, {"seq": [], "verdict": None, "solved": False, "fails": 0, "last_failed": None})
    seq: list[tuple[str, str]] = s["seq"]
    st.caption(contract_text)
    c1, c2 = st.columns(2)
    with c1:
        kind = st.selectbox("Event", list(kinds), index=None, key=ns_key(instance_id, name, "kind", str(len(seq))), placeholder="Event...")
    with c2:
        target = st.selectbox("Of", list(targets), index=None, key=ns_key(instance_id, name, "target", str(len(seq))), placeholder="Scope or symbol...")
    b1, b2, b3 = st.columns(3)
    with b1:
        if st.button("Append event", key=ns_key(instance_id, name, "append")):
            if kind is None or target is None:
                st.warning("Choose the event and what it applies to.")
            else:
                seq.append((kind, target))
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
    st.markdown(f"**Your events - {len(seq)}**")
    st.code(chr(10).join(f"{n + 1:>3}  {k} {t}" for n, (k, t) in enumerate(seq)) or "(empty)", language=None)
    v = s["verdict"]
    if v is not None and not v["solved"]:
        st.caption("[events:✗] These events are not what execution produces. A scope is entered before anything inside it runs and exited when execution leaves it; "
                   "a symbol is activated when its declaration initializes it and deactivated when its scope exits." if s["fails"] <= DETAIL_ATTEMPTS else
                   "[events:retry] Not yet correct. Detailed feedback is shown only for the first three attempts.")
    elif v is not None:
        st.caption("[events:✓] These are the events execution produces.")
    if st.button(check_label, key=ns_key(instance_id, name, "check")):
        if not seq:
            st.warning("Append at least one event first.")
        else:
            v = judge_events(list(seq), expected)
            s["verdict"] = v
            if v["solved"]:
                s["solved"] = True
            key = tuple(seq)
            if not v["solved"] and key != s.get("last_failed"):
                s["fails"] += 1
                s["last_failed"] = key
            st.rerun()
    return bool(s["solved"])


# ---------------------------------------------------------------------------------------------------- classify_task
def classify_task(instance_id: str, name: str, rows: list[tuple[str, str]], options: tuple[str, ...], truth: dict[str, str], *, initial: dict[str, str] | None = None,
                  check_label: str = "Check my classification", principle: str = "Match each scenario to the lifetime discipline that governs it.") -> bool:
    s = state(instance_id).setdefault(name, {"verdict": None, "solved": False, "fails": 0, "last_failed": None, "placed": None})
    picks: dict[str, str | None] = {}
    for rid, label in rows:
        init = (initial or {}).get(rid)
        picks[rid] = st.selectbox(label, list(options), index=options.index(init) if init else None, key=ns_key(instance_id, name, "row", rid), placeholder="Choose...")
    v = s["verdict"]
    if v is not None and not v["solved"]:
        st.caption(f"[classify:✗] {v['wrong']} of {len(rows)} scenarios are classified against their lifetime discipline. {principle}" if s["fails"] <= DETAIL_ATTEMPTS else
                   "[classify:retry] Not yet correct. Detailed feedback is shown only for the first three attempts.")
    elif v is not None:
        st.caption("[classify:✓] Every scenario matches its lifetime discipline.")
    if st.button(check_label, key=ns_key(instance_id, name, "check")):
        if any(p is None for p in picks.values()):
            st.warning("Classify every scenario before checking.")
        else:
            wrong = sum(1 for rid, p in picks.items() if p != truth[rid])
            s["verdict"] = {"solved": wrong == 0, "wrong": wrong}
            key = tuple(sorted(picks.items()))
            if wrong == 0:
                s["solved"] = True
                s["placed"] = key
            elif key != s.get("last_failed"):
                s["fails"] += 1
                s["last_failed"] = key
            st.rerun()
    return bool(s["solved"])


# ---------------------------------------------------------------------------------------------------- repair tasks (diagnosis FIRST)
def _diagnosis(instance_id: str, name: str, owners: tuple[str, ...], faulty_owner: str, invariant: str) -> bool:
    items = [Item("Diagnosis 1 - which storage object is at fault? (Read the evidence above first.)", tuple(owners), faulty_owner,
                  "Find the owner whose placement, type, frame or lifetime contradicts the evidence; objects that only appear in the evidence because they share its cell are not the ones to change."),
             Item("Diagnosis 2 - which invariant does the fault violate?", INVARIANT_CHOICES, invariant,
                  "State the rule that must hold for every well-formed runtime layout and find which one the evidence shows broken.")]
    if not choice_task(instance_id, name + "_diag", items, check_label="Check my diagnosis"):
        st.caption("The edit controls unlock once the diagnosis is correct.")
        return False
    return True


def _evidence(rep: Report, limit: int = 3) -> None:
    for i in rep.issues[:limit]:
        st.caption(f"[evidence] [{i.code}] {i.message}")


def map_repair_task(instance_id: str, name: str, rt_base: RP.RuntimeProgram, broken: StorageMap, faulty_owner: str, code: str, *, contract: str = VALID) -> tuple[bool, StorageMap]:
    """Repair a faulty STORAGE MAP. Complete when the engine's re-run is VALID and the layout meets the contract (canonical, or a valid equivalent of it)."""
    source = rt_base.input.source
    s = state(instance_id).setdefault(name, {"versions": [broken], "log": [], "solved": False})
    current: StorageMap = s["versions"][-1]
    res = RP.build_runtime(source, None, current)
    show_map(current, f"Storage map (version {len(s['versions']) - 1})")
    st.caption(f"Validator: **{res.report.status}** ({len(res.report.issues)} issue(s)) - storage replay: **{'MATCHES Arc 9' if res.reconciliation and res.reconciliation.match else 'DIFFERS from Arc 9'}** - replayed output {list(res.trace.output)}")
    _evidence(res.report)
    owners = tuple(o.owner_id for o in rt_base.canonical_map.objects)
    if not _diagnosis(instance_id, name, owners, faulty_owner, INVARIANTS[code]):
        return bool(s["solved"]), current
    st.markdown("**Repair - apply ONE edit, then the real engine re-runs**")
    st.caption(CANONICAL_CONTRACT if contract == CANONICAL else VALID_CONTRACT)
    n = len(s["versions"])
    op = st.selectbox("Edit", list(FL.MAP_EDITS), index=None, key=ns_key(instance_id, name, "op", str(n)), placeholder="Choose an edit...")
    who = st.selectbox("Owner", list(owners), index=None, key=ns_key(instance_id, name, "who", str(n)), placeholder="Choose the owner...")
    arg = None
    if op in (FL.MOVE, FL.ADD):
        arg = st.selectbox("New location", [f"{f}.{c}" for f in ("F0", "F1") for c in cell_options(rt_base)], index=None, key=ns_key(instance_id, name, "arg", str(n)), placeholder="Choose the cell...")
    elif op == FL.SET_TYPE:
        arg = st.selectbox("Type", ["int", "bool"], index=None, key=ns_key(instance_id, name, "arg", str(n)), placeholder="Choose the type...")
    elif op == FL.SET_REGION:
        arg = st.selectbox("Region", ["STACK", "HEAP", "STATIC"], index=None, key=ns_key(instance_id, name, "arg", str(n)), placeholder="Choose the region...")
    elif op == FL.SET_SCOPE:
        arg = st.selectbox("Scope", [sc.id for sc in rt_base.input.scopes], index=None, key=ns_key(instance_id, name, "arg", str(n)), placeholder="Choose the scope...")
    if st.button("Apply the edit and re-run", key=ns_key(instance_id, name, "apply")):
        if op is None or who is None or arg is None:
            st.warning("Choose the edit, the owner and its new value.")
        else:
            edit = FL.Edit(op, who, arg)
            new = FL.apply_edit(rt_base.input, current, edit)
            after = RP.build_runtime(source, None, new)
            s["versions"].append(new)
            s["log"].append({"edit": edit.describe(), "before": list(res.report.codes()), "after": list(after.report.codes()), "status_before": res.status, "status_after": after.status,
                             "verified": map_repair_complete(rt_base, new, contract),
                             "evidence": {"before_text": [f"{o.owner_id}@{o.location.text}" for o in current.objects if o.owner_id == faulty_owner],
                                          "after_text": [f"{o.owner_id}@{o.location.text}" for o in new.objects if o.owner_id == faulty_owner]}})
            st.rerun()
    if len(s["versions"]) > 1 and st.button("Undo the last edit", key=ns_key(instance_id, name, "undo")):
        s["versions"].pop()
        s["log"].pop()
        st.rerun()
    for k, rec in enumerate(s["log"], 1):
        st.caption(f"[fix{k}:{'VERIFIED' if rec['verified'] else rec['status_after']}] {rec['edit']} - validator issues {rec['before']} → {rec['after']}")
    if res.report.valid and len(s["versions"]) > 1 and not map_repair_complete(rt_base, current, contract):
        st.caption("[evidence] The layout passes the validator, but it is not the layout this contract asks for: a valid layout of different storage objects does not complete the repair.")
    s["solved"] = s["solved"] or (len(s["versions"]) > 1 and map_repair_complete(rt_base, current, contract))
    return bool(s["solved"]), current


def map_repair_complete(rt_base: RP.RuntimeProgram, smap: StorageMap, contract: str = VALID) -> bool:
    return EQ.identical_layout(smap, rt_base.canonical_map) if contract == CANONICAL else EQ.valid_equivalent_layout(rt_base.input, smap, rt_base.canonical_map)


def life_repair_task(instance_id: str, name: str, rt_base: RP.RuntimeProgram, broken, faulty_owner: str, code: str) -> tuple[bool, Any]:
    """Repair a faulty LIFETIME MODEL: complete when the re-run is VALID (the lifetime equals the one the executed scopes derive)."""
    source = rt_base.input.source
    s = state(instance_id).setdefault(name, {"versions": [broken], "log": [], "solved": False})
    current = s["versions"][-1]
    res = RP.build_runtime(source, None, None, current)
    st.markdown(f"**Lifetime model (version {len(s['versions']) - 1})** - enter / activate / exit, in execution steps")
    st.dataframe([{"Owner": i.owner, "Enter": "never" if i.enter is None else str(i.enter), "Activate": "never" if i.activate is None else str(i.activate), "Exit": "never" if i.exit is None else str(i.exit)}
                  for i in current.intervals if i.owner.startswith("S_")], hide_index=True, width="stretch")
    st.caption(f"Validator: **{res.report.status}** ({len(res.report.issues)} issue(s))")
    _evidence(res.report)
    owners = tuple(i.owner for i in rt_base.canonical_lifetimes.intervals if i.owner.startswith("S_"))
    if not _diagnosis(instance_id, name, owners, faulty_owner, INVARIANTS[code]):
        return bool(s["solved"]), current
    st.markdown("**Repair - set ONE lifetime event, then the real engine re-runs**")
    n = len(s["versions"])
    who = st.selectbox("Owner", list(owners), index=None, key=ns_key(instance_id, name, "who", str(n)), placeholder="Choose the owner...")
    field_ = st.selectbox("Event", ["enter", "activate", "exit"], index=None, key=ns_key(instance_id, name, "field", str(n)), placeholder="Which event...")
    steps = [f"step {k}: {rt_base.input.unit.instructions[pc].text()}" for k, pc in enumerate(rt_base.input.pcs)] + [f"step {rt_base.input.n_steps}: end of the run"]
    when = st.selectbox("Happens before", steps + ["never"], index=None, key=ns_key(instance_id, name, "when", str(n)), placeholder="Choose the moment...")
    if st.button("Apply the edit and re-run", key=ns_key(instance_id, name, "apply")):
        if who is None or field_ is None or when is None:
            st.warning("Choose the owner, the event and the moment.")
        else:
            step = "never" if when == "never" else when.split(":")[0].split(" ")[1]
            edit = FL.Edit(FL.SET_STEP, who, f"{field_}:{step}")
            new = FL.apply_life_edit(current, edit)
            after = RP.build_runtime(source, None, None, new)
            s["versions"].append(new)
            s["log"].append({"edit": f"set {field_} of {who} to {when.split(':')[0]}", "before": list(res.report.codes()), "after": list(after.report.codes()), "status_before": res.status,
                             "status_after": after.status, "verified": after.report.valid,
                             "evidence": {"before_text": [str(current.of(faulty_owner))], "after_text": [str(new.of(faulty_owner))]}})
            st.rerun()
    if len(s["versions"]) > 1 and st.button("Undo the last edit", key=ns_key(instance_id, name, "undo")):
        s["versions"].pop()
        s["log"].pop()
        st.rerun()
    for k, rec in enumerate(s["log"], 1):
        st.caption(f"[fix{k}:{'VERIFIED' if rec['verified'] else rec['status_after']}] {rec['edit']} - validator issues {rec['before']} → {rec['after']}")
    s["solved"] = s["solved"] or (len(s["versions"]) > 1 and res.report.valid)
    return bool(s["solved"]), current


# ---------------------------------------------------------------------------------------------------- Forge status
def forge_status_lines() -> list[str]:
    from components.compiler_construction import cc_forge_state as forge
    p = forge.ensure_project()
    rc = p.get("runtime_storage_contract") or {}
    last = rc.get("capstone_dossier") or {}
    return [
        "COMPILER FORGE",
        "├─ Frontend",
        f"│    ├─ Semantic analysis (Arc 7): {p['semantic_contract']['status']}",
        f"│    └─ Information flow (Arc 8): {p['attribute_flow_contract']['status']}",
        f"├─ Intermediate representation (Arc 9): {p['ir_contract']['status']}",
        "├─ Runtime storage (Arc 10)",
        f"│    ├─ Model: {rc.get('runtime_model_version') or 'not chosen yet'}",
        f"│    ├─ Frame policy: {rc.get('canonical_frame_policy') or '-'}",
        f"│    ├─ Verified storage maps: {len(rc.get('verified_storage_maps') or [])}",
        f"│    └─ Capstone dossier: {last.get('case_id', '-')} ({last.get('status', '-')})",
        "└─ Status",
        f"     └─ {'runtime storage ready' if rc.get('status') == 'runtime_storage_ready' else 'runtime storage: ' + str(rc.get('status', 'not started'))}",
    ]


def forge_status_panel() -> None:
    st.markdown("**Compiler Forge - current state (read from your persisted project)**")
    st.code(chr(10).join(forge_status_lines()), language=None)


def ir_repair_task(instance_id: str, name: str, source: str, broken_unit, faulty_owner: str, code: str) -> tuple[bool, Any]:
    """Repair a faulty Arc 9 IR unit whose STORAGE consequence is the problem (e.g. an initializing store is missing). Diagnose first; every edit re-runs the
    Arc 10 pipeline. Complete when the Arc 10 validator is clean AND the unit is a valid equivalent of the canonical lowering (Arc 9's equivalence layer)."""
    from components.compiler_construction import cc_arc9_equivalence as eq9
    from components.compiler_construction import cc_arc9_faults as af
    from components.compiler_construction import cc_arc9_profile as P9
    from components.compiler_construction import cc_arc9_ui as a9
    canon = P9.build_program(source).unit
    s = state(instance_id).setdefault(name, {"versions": [broken_unit], "log": [], "solved": False})
    current = s["versions"][-1]
    res = RP.build_runtime(source, current)
    show_ir(current, f"ForgeIR (version {len(s['versions']) - 1})")
    st.caption(f"Arc 10 validator: **{res.report.status if res.report else res.status}** ({len(res.report.issues) if res.report else 0} issue(s))")
    if res.report is not None:
        _evidence(res.report)
    owners = tuple(sy.sid for sy in res.input.symbols) if res.input.symbols else tuple(sy.sid for sy in RP.build_runtime(source).input.symbols)
    if not _diagnosis(instance_id, name, owners, faulty_owner, INVARIANTS[code]):
        return bool(s["solved"]), current
    st.markdown("**Repair - apply ONE edit, then the real engine re-runs**")
    n = len(s["versions"])
    op = st.selectbox("Edit", [af.REPLACE, af.INSERT, af.DELETE], index=None, key=ns_key(instance_id, name, "op", str(n)), placeholder="Choose an edit...")
    at_opts = [f"{k}: {i.text()}" for k, i in enumerate(current.instructions)] if op != af.INSERT else [f"before {k}" for k in range(len(current) + 1)]
    where = st.selectbox("At", at_opts, index=None, key=ns_key(instance_id, name, "at", str(n)), placeholder="Choose the position...")
    built = None
    if op in (af.REPLACE, af.INSERT):
        built = a9.instruction_widgets(instance_id, name, f"_v{n}", a9.options_for(canon, extra_temps=2))
        if built is not None:
            st.code(built.text(), language=None)
    if st.button("Apply the edit and re-run", key=ns_key(instance_id, name, "apply")):
        if op is None or where is None or (op != af.DELETE and built is None):
            st.warning("Choose the edit, the position and (for replace / insert) complete the instruction.")
        else:
            at_ = int(where.split(":")[0]) if op != af.INSERT else int(where.split(" ")[1])
            edit = af.Edit(op, at_, built)
            new = af.apply_edit(current, edit)
            after = RP.build_runtime(source, new)
            ok = after.report is not None and after.report.valid and eq9.valid_equivalent(new, canon)
            s["versions"].append(new)
            s["log"].append({"edit": edit.describe(), "before": list(res.report.codes()) if res.report else [], "after": list(after.report.codes()) if after.report else [], "status_before": res.status,
                             "status_after": after.status, "verified": ok,
                             "evidence": {"before_text": [i.text() for i in current.instructions[max(0, at_ - 1):at_ + 2]], "after_text": [i.text() for i in new.instructions[max(0, at_ - 1):at_ + 2]]}})
            st.rerun()
    if len(s["versions"]) > 1 and st.button("Undo the last edit", key=ns_key(instance_id, name, "undo")):
        s["versions"].pop()
        s["log"].pop()
        st.rerun()
    for k, rec in enumerate(s["log"], 1):
        st.caption(f"[fix{k}:{'VERIFIED' if rec['verified'] else rec['status_after']}] {rec['edit']} - validator issues {rec['before']} → {rec['after']}")
    ok_now = res.report is not None and res.report.valid and eq9.valid_equivalent(current, canon)
    s["solved"] = s["solved"] or (len(s["versions"]) > 1 and ok_now)
    return bool(s["solved"]), current
