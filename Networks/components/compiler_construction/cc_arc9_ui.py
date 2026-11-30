"""Compiler Construction Arc 9's shared interaction primitives.

Every graded Arc 9 stage is built from a small set of STRUCTURED task shapes. None shows an answer before the learner has
committed; none reveals the answer after a wrong attempt (only the PRINCIPLE being violated); every one is judged by a pure
function over the real model, so a learner's draft is examined by the same validator / block builder / interpreter that
judge the compiler's own output.

  choice_task            per-item selectboxes / multiselects, checked per item
  prediction_task        predict -> COMMIT (locks) -> engine result -> RECONCILE
  instruction_builder    build ONE ForgeIR instruction field by field (kind, destination, operands, operator, label targets)
  sequence_builder       build an instruction sequence one instruction at a time; judged modulo temp/label NAMES only
  arrange_task           put operations in the order the lowering rules emit them
  leaders_task           choose the leaders; the blocks they produce are DERIVED from the learner's choice and invariant-checked
  cfg_edges_task         build CFG edges (source block, target block, kind)
  ir_repair_task         diagnose a fault FIRST (which instruction, which invariant), then edit, then re-run everything

Feedback policy (graduated, identical across tasks): the first three failed drafts of a task get specific but principle-level
feedback; afterwards only "not yet correct", so a task cannot be solved by probing one option at a time.

State lives under ONE namespaced root `cc_arc9_state` keyed by instance id; every widget key is `<instance>_a9_<name>_...`.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

import streamlit as st

from components import interaction_tracking
from components.compiler_construction import cc_arc9_cfg_model as cfgm
from components.compiler_construction import cc_arc9_equivalence as eqv
from components.compiler_construction import cc_arc9_faults as faults
from components.compiler_construction import cc_arc9_ir_model as ir
from components.compiler_construction import cc_arc9_profile as P
from components.compiler_construction import cc_arc9_validator as va

_STATE_ROOT = "cc_arc9_state"
DETAIL_ATTEMPTS = 3
ALL_MATCHED = "All predictions matched"
SEMANTIC_DRIFT_INVARIANT = "the IR must give the source program's output and final symbol values"
INVARIANT_CHOICES: tuple[str, ...] = tuple(va.INVARIANTS[c] for c in (
    "UNDEFINED_TEMP", "USE_BEFORE_DEF", "DUPLICATE_TEMP_DEF", "UNKNOWN_SYMBOL", "PROVENANCE_MISMATCH", "OPERAND_TYPE", "UNKNOWN_LABEL", "DUPLICATE_LABEL",
    "MALFORMED_BRANCH", "TERMINATOR_NOT_LAST", "MISSING_EDGE", "UNJUSTIFIED_EDGE")) + (SEMANTIC_DRIFT_INVARIANT,)


def instance_of(config: dict[str, Any] | None) -> str:
    return (config or {}).get("instance_id", "default")


def ns_key(instance_id: str, *parts: str) -> str:
    return "_".join((instance_id, "a9", *parts))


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


def show_ir(unit: ir.IRUnit | None, title: str = "ForgeIR", marks: dict[int, str] | None = None) -> None:
    st.markdown(f"**{title}**")
    if unit is None or not len(unit):
        st.code("(no instructions)", language=None)
        return
    marks = marks or {}
    st.code(chr(10).join(f"{n:>3}  {i.text()}" + (f"    ← {marks[n]}" if n in marks else "") for n, i in enumerate(unit.instructions)), language=None)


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
                s["fails"] += 1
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
# instruction builder (one instruction, field by field)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class BuildOptions:
    temps: tuple[str, ...]
    symbols: tuple[tuple[str, str], ...]                # (symbol id, source spelling)
    literals: tuple[str, ...]
    labels: tuple[str, ...]
    binary_ops: tuple[str, ...] = ir.BINARY_OPERATORS
    unary_ops: tuple[str, ...] = ir.UNARY_OPERATORS
    kinds: tuple[str, ...] = ir.KINDS


def options_for(unit: ir.IRUnit, *, extra_temps: int = 0, extra_labels: tuple[str, ...] = ()) -> BuildOptions:
    """Option lists derived from the unit being worked on: every temporary it names (plus `extra_temps` fresh ones), its symbols, its literals, its labels."""
    temps = list(dict.fromkeys(t.name for i in unit.instructions for t in (i.dest, i.a, i.b, i.c) if isinstance(t, ir.Temp)))
    temps = sorted(temps, key=lambda n: int(n[1:]) if n[1:].isdigit() else 0)
    n = len(temps)
    for k in range(extra_temps):
        temps.append(f"t{n + k}")
    lits = list(dict.fromkeys(i.a.text() for i in unit.instructions if isinstance(i.a, ir.Lit)))
    for extra in ("true", "false"):
        if extra not in lits:
            lits.append(extra)
    labels = list(dict.fromkeys([i.a.name for i in unit.instructions if isinstance(i.a, ir.Lab)] + [i.b.name for i in unit.instructions if isinstance(i.b, ir.Lab)]
                                + [i.c.name for i in unit.instructions if isinstance(i.c, ir.Lab)] + list(extra_labels)))
    return BuildOptions(tuple(temps), tuple((s.sid, s.name) for s in unit.symbols), tuple(lits), tuple(labels))


def _parse_lit(text: str) -> ir.Lit:
    return ir.Lit(True) if text == "true" else ir.Lit(False) if text == "false" else ir.Lit(int(text))


def instruction_widgets(instance_id: str, name: str, suffix: str, opts: BuildOptions) -> ir.Instr | None:
    """Render the structured fields for one instruction and return the Instr they describe (None until every required field is chosen)."""
    k = lambda part: ns_key(instance_id, name, f"{part}{suffix}")
    kind = st.selectbox("Instruction kind", list(opts.kinds), index=None, key=k("kind"), placeholder="Choose the kind of instruction...")
    if kind is None:
        return None
    sym_labels = {f"{sid}  ({spell})": sid for sid, spell in opts.symbols}

    def pick_temp(label, part):
        return st.selectbox(label, list(opts.temps), index=None, key=k(part), placeholder="Choose a temporary...")

    def pick_label(label, part):
        return st.selectbox(label, list(opts.labels), index=None, key=k(part), placeholder="Choose a label...")

    if kind == ir.CONST:
        d, v = pick_temp("Destination temporary", "dest"), st.selectbox("Literal value", list(opts.literals), index=None, key=k("a"), placeholder="Choose a value...")
        return ir.Instr(ir.CONST, ir.Temp(d), _parse_lit(v)) if d and v else None
    if kind == ir.READ:
        d, s = pick_temp("Destination temporary", "dest"), st.selectbox("Symbol to read", list(sym_labels), index=None, key=k("a"), placeholder="Choose a symbol...")
        return ir.Instr(ir.READ, ir.Temp(d), ir.Sym(sym_labels[s])) if d and s else None
    if kind == ir.WRITE:
        s, t = st.selectbox("Symbol to write", list(sym_labels), index=None, key=k("a"), placeholder="Choose a symbol..."), pick_temp("Source temporary", "b")
        return ir.Instr(ir.WRITE, None, ir.Sym(sym_labels[s]), ir.Temp(t)) if s and t else None
    if kind == ir.BIN:
        d, a = pick_temp("Destination temporary", "dest"), pick_temp("Left operand (temporary)", "a")
        o, b = st.selectbox("Operator", list(opts.binary_ops), index=None, key=k("op"), placeholder="Choose an operator..."), pick_temp("Right operand (temporary)", "b")
        return ir.Instr(ir.BIN, ir.Temp(d), ir.Temp(a), ir.Temp(b), op=o) if d and a and o and b else None
    if kind == ir.UN:
        d, o = pick_temp("Destination temporary", "dest"), st.selectbox("Operator", list(opts.unary_ops), index=None, key=k("op"), placeholder="Choose an operator...")
        a = pick_temp("Operand (temporary)", "a")
        return ir.Instr(ir.UN, ir.Temp(d), ir.Temp(a), op=o) if d and o and a else None
    if kind == ir.PRINT:
        a = pick_temp("Temporary to print", "a")
        return ir.Instr(ir.PRINT, None, ir.Temp(a)) if a else None
    if kind in (ir.LABEL, ir.JUMP):
        a = pick_label("Label", "a")
        return ir.Instr(kind, None, ir.Lab(a)) if a else None
    if kind == ir.CJUMP:
        c, t, f = pick_temp("Condition (temporary)", "a"), pick_label("Label when TRUE", "b"), pick_label("Label when FALSE", "c")
        return ir.Instr(ir.CJUMP, None, ir.Temp(c), ir.Lab(t), ir.Lab(f)) if c and t and f else None
    return None


def judge_instruction(built: ir.Instr | None, expected: ir.Instr) -> dict:
    """Field-by-field comparison with the expected instruction (provenance ignored)."""
    if built is None:
        return {"solved": False, "kind_ok": False, "fields_wrong": 99}
    kind_ok = built.kind == expected.kind
    wrong = sum(1 for f in ("dest", "a", "b", "c", "op") if getattr(built, f) != getattr(expected, f)) if kind_ok else 99
    return {"solved": kind_ok and wrong == 0, "kind_ok": kind_ok, "fields_wrong": wrong}


def instruction_builder_task(instance_id: str, name: str, expected: ir.Instr, opts: BuildOptions, *, check_label: str = "Check my instruction") -> bool:
    s = state(instance_id).setdefault(name, {"solved": False, "built": None, "verdict": None, "fails": 0, "last_failed": None})
    built = instruction_widgets(instance_id, name, "", opts)
    if built is not None:
        st.code(built.text(), language=None)
    v = s["verdict"]
    if v is not None and s.get("built") == (built.text() if built else None) and not v["solved"]:
        if s["fails"] <= DETAIL_ATTEMPTS:
            if not v["kind_ok"]:
                st.caption("[instr:✗] This kind of instruction cannot do what the construct requires at this point. Decide what the lowering rule for this construct must emit first.")
            else:
                st.caption(f"[instr:✗] The kind is right, but {v['fields_wrong']} field(s) do not match the construct: compare each operand with what the source construct produces and consumes, and with the temporary policy.")
        else:
            st.caption("[instr:retry] Not yet correct. Detailed feedback is shown only for the first three attempts - re-derive the instruction from the lowering rule instead of trying fields one at a time.")
    elif v is not None and v["solved"]:
        st.caption("[instr:✓] This instruction matches what the construct requires.")
    if st.button(check_label, key=ns_key(instance_id, name, "check")):
        if built is None:
            st.warning("Complete every field of the instruction first.")
        else:
            v = judge_instruction(built, expected)
            s["built"], s["verdict"] = built.text(), v
            s["solved"] = s["solved"] or v["solved"]
            if not v["solved"] and s.get("last_failed") != built.text():
                s["fails"] += 1
                s["last_failed"] = built.text()
            st.rerun()
    return bool(s["solved"])


# ---------------------------------------------------------------------------
# sequence builder
# ---------------------------------------------------------------------------


def judge_sequence(seq: list[ir.Instr], expected: list[ir.Instr] | tuple[ir.Instr, ...], exact: bool = False, mode: str = "canonical") -> dict:
    """Two grading contracts, chosen per task and stated to the learner:

    * mode="canonical": the task teaches the lowering POLICY. Equivalent iff identical after erasing temporary and label NAMES only (or, with `exact`, identical
      including the canonical names). Reports the position of the first difference.
    * mode="equivalent": the task asks for a VALID representation of a piece. Accepted iff `eqv.piece_equivalent`: the piece defines exactly the temporaries
      reserved for it and is the same program up to renaming and dependency-respecting reordering of independent instructions (see cc_arc9_equivalence).
    """
    if mode == "equivalent":
        return {"solved": bool(seq) and eqv.piece_equivalent(list(seq), list(expected)), "first_diff": None, "shorter": len(seq) < len(expected), "longer": len(seq) > len(expected)}
    na, nb = (tuple(seq), tuple(expected)) if exact else (ir.normalize(seq), ir.normalize(expected))
    first = next((i for i in range(min(len(na), len(nb))) if na[i] != nb[i]), None)
    if first is None and len(na) != len(nb):
        first = min(len(na), len(nb))
    return {"solved": na == nb and len(seq) > 0, "first_diff": first, "shorter": len(seq) < len(expected), "longer": len(seq) > len(expected)}


CANONICAL_CONTRACT = ("Contract - CANONICAL: construct the canonical ForgeIR sequence produced by the ForgeLang lowering policy. "
                      "Temporary and label names are normalized; the order of instructions is not.")


def equivalent_contract(expected) -> str:
    names = ", ".join(sorted(eqv.defined_temps(list(expected)), key=lambda n: int(n[1:]) if n[1:].isdigit() else 0)) or "none"
    return ("Contract - VALID REPRESENTATION: construct a valid ForgeIR representation of this piece. Equivalent temporary / label names are accepted, and independent "
            f"instructions may be ordered differently. This piece defines exactly the temporaries reserved for it ({names}) so assembled pieces never collide.")


def sequence_builder_task(instance_id: str, name: str, expected: list[ir.Instr] | tuple[ir.Instr, ...], opts: BuildOptions, *, symbols: tuple = (),
                          check_label: str = "Check my instruction sequence", title: str = "Your instruction sequence", exact_names: bool = False, mode: str = "canonical") -> bool:
    s = state(instance_id).setdefault(name, {"seq": [], "verdict": None, "solved": False, "fails": 0, "last_failed": None})
    seq: list[ir.Instr] = s["seq"]
    n = len(seq)
    st.caption(equivalent_contract(expected) if mode == "equivalent" else CANONICAL_CONTRACT)
    built = instruction_widgets(instance_id, name, f"_{n}", opts)
    c1, c2, c3 = st.columns(3)
    with c1:
        if st.button("Append instruction", key=ns_key(instance_id, name, "append")):
            if built is None:
                st.warning("Complete every field of the instruction first.")
            else:
                seq.append(built)
                s["verdict"] = None
                st.rerun()
    with c2:
        if seq and st.button("Undo last", key=ns_key(instance_id, name, "undo")):
            seq.pop()
            s["verdict"] = None
            st.rerun()
    with c3:
        if seq and st.button("Clear all", key=ns_key(instance_id, name, "clear")):
            seq.clear()
            s["verdict"] = None
            st.rerun()
    st.markdown(f"**{title} - {len(seq)} instruction(s)**")
    st.code(chr(10).join(f"{i:>3}  {x.text()}" for i, x in enumerate(seq)) or "(empty)", language=None)
    v = s["verdict"]
    if v is not None and not v["solved"]:
        if s["fails"] <= DETAIL_ATTEMPTS:
            msg = "[seq:✗] The sequence is not yet a valid representation of this piece." if mode == "equivalent" else "[seq:✗] The sequence is not yet the lowering of this construct."
            if v["first_diff"] is not None and mode != "equivalent":
                msg += f" Re-check from position {v['first_diff']} onward" + (" - it stops too early." if v["shorter"] else " - it goes on too long." if v["longer"] else ".")
            st.caption(msg + (" Independent instructions may be reordered only when neither depends on the other's result and observable behavior (prints, symbol updates) is unchanged; every value must be computed from the right operands." if mode == "equivalent"
                              else " Apply the lowering rule node by node: left operand, then right operand, then the operation; fresh temporaries in order."))
        else:
            st.caption("[seq:retry] Not yet correct. Detailed feedback is shown only for the first three attempts - re-derive the sequence from the lowering rules.")
        rep = va.validate(ir.IRUnit(tuple(seq), tuple(ir.SymbolInfo(sid, sp, "?", "") for sid, sp in opts.symbols)))
        problems = [i for i in rep.issues if i.code in ("UNDEFINED_TEMP", "USE_BEFORE_DEF", "DUPLICATE_TEMP_DEF", "MALFORMED_INSTRUCTION", "OPERAND_CATEGORY")]
        if problems and s["fails"] <= DETAIL_ATTEMPTS:
            st.caption("[seq:validator] " + problems[0].message + " - invariant: " + problems[0].invariant)
    elif v is not None and v["solved"]:
        st.caption("[seq:✓] This sequence lowers the construct correctly.")
    if st.button(check_label, key=ns_key(instance_id, name, "check")):
        if not seq:
            st.warning("Append at least one instruction first.")
        else:
            v = judge_sequence(seq, expected, exact_names, mode)
            s["verdict"] = v
            s["solved"] = s["solved"] or v["solved"]
            key = tuple(x.text() for x in seq)
            if not v["solved"] and key != s.get("last_failed"):
                s["fails"] += 1
                s["last_failed"] = key
            st.rerun()
    return bool(s["solved"])


# ---------------------------------------------------------------------------
# arrange_task
# ---------------------------------------------------------------------------


def arrange_task(instance_id: str, name: str, items: list[tuple[str, str]], expected_order: list[str], *, check_label: str = "Check my order",
                 accept: Callable[[list[str]], bool] | None = None) -> bool:
    """Put `items` (key, label) in the order the lowering rules emit them; the expected order is unique (canonical policy)."""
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
        if s["fails"] <= DETAIL_ATTEMPTS:
            st.caption("[order:✗] Not the order the lowering rules emit. " + (f"The first place that differs is position {v['first_diff'] + 1}." if v["first_diff"] is not None else "Some operations are still missing.")
                       + " Remember: a node's operands are lowered before the node's own operation, left before right.")
        else:
            st.caption("[order:retry] Not yet correct. Detailed feedback is shown only for the first three attempts.")
    elif v is not None:
        st.caption("[order:✓] This is the order the lowering rules emit.")
    if st.button(check_label, key=ns_key(instance_id, name, "check")):
        o = s["order"]
        first = next((i for i in range(min(len(o), len(expected_order))) if o[i] != expected_order[i]), None)
        if first is None and len(o) != len(expected_order):
            first = min(len(o), len(expected_order))
        v = {"solved": bool(o) and (o == list(expected_order) or (accept is not None and accept(list(o)))), "first_diff": first}
        s["verdict"] = v
        s["solved"] = s["solved"] or v["solved"]
        if not v["solved"] and tuple(o) != s.get("last_failed"):
            s["fails"] += 1
            s["last_failed"] = tuple(o)
        st.rerun()
    return bool(s["solved"])


# ---------------------------------------------------------------------------
# leaders_task
# ---------------------------------------------------------------------------


def leaders_task(instance_id: str, name: str, unit: ir.IRUnit, expected: frozenset[int], *, check_label: str = "Check my leaders") -> bool:
    s = state(instance_id).setdefault(name, {"verdict": None, "solved": False, "chosen": None, "fails": 0, "last_failed": None})
    labels = {n: f"{n}: {i.text()}" for n, i in enumerate(unit.instructions)}
    picked = st.multiselect("Choose every LEADER (the first instruction of a basic block)", list(labels.values()), key=ns_key(instance_id, name, "sel"))
    chosen = sorted(n for n, lab in labels.items() if lab in picked)
    if chosen:
        blocks = cfgm.build_blocks(unit, set(chosen))
        cfg = cfgm.build_cfg(unit, blocks)
        st.markdown("**The blocks YOUR leaders produce**")
        st.code(chr(10).join(f"{b.id}: instructions {b.start}–{b.end - 1}" for b in blocks), language=None)
        v = s["verdict"]
        if v is not None and s.get("chosen") == tuple(chosen) and not v["solved"]:
            if s["fails"] <= DETAIL_ATTEMPTS:
                inv = [i for i in cfgm.check_cfg(cfg, unit) if i.code in ("TERMINATOR_NOT_LAST", "LABEL_MID_BLOCK")]
                st.caption(f"[leaders:✗] Your partition is not the canonical one: {len(v['missing'])} leader(s) missing, {len(v['extra'])} that should not start a block.")
                for i in inv[:2]:
                    st.caption(f"[leaders:invariant] {i.message}")
            else:
                st.caption("[leaders:retry] Not yet correct. Detailed feedback is shown only for the first three attempts - reason from the definition of a leader.")
        elif v is not None and v["solved"]:
            st.caption("[leaders:✓] These are exactly the leaders: each block is entered only at its first instruction.")
    if st.button(check_label, key=ns_key(instance_id, name, "check")):
        if not chosen:
            st.warning("Choose at least one leader.")
        else:
            have = frozenset(chosen)
            v = {"solved": have == expected, "missing": sorted(expected - have), "extra": sorted(have - expected)}
            s["verdict"], s["chosen"] = v, tuple(chosen)
            s["solved"] = s["solved"] or v["solved"]
            if not v["solved"] and tuple(chosen) != s.get("last_failed"):
                s["fails"] += 1
                s["last_failed"] = tuple(chosen)
            st.rerun()
    return bool(s["solved"])


# ---------------------------------------------------------------------------
# cfg_edges_task
# ---------------------------------------------------------------------------


def judge_cfg_edges(edges, expected) -> dict:
    have = {tuple(e) for e in edges}
    exp = {tuple(e) for e in expected}
    return {"solved": have == exp and bool(have), "missing": len(exp - have), "wrong": len(have - exp), "wrong_edges": sorted(have - exp), "missing_edges": sorted(exp - have)}


def cfg_edges_task(instance_id: str, name: str, block_ids: list[str], expected: frozenset[tuple[str, str, str]], *, initial: tuple = (), unit: ir.IRUnit | None = None,
                   blocks=None, check_label: str = "Check my CFG") -> bool:
    s = state(instance_id).setdefault(name, {"edges": [tuple(e) for e in initial], "verdict": None, "solved": False, "fails": 0, "last_failed": None})
    c1, c2, c3, c4 = st.columns([2, 2, 2, 1])
    with c1:
        src = st.selectbox("From block", block_ids, index=None, key=ns_key(instance_id, name, "src"), placeholder="From...")
    with c2:
        dst = st.selectbox("To block", block_ids, index=None, key=ns_key(instance_id, name, "dst"), placeholder="To...")
    with c3:
        kind = st.selectbox("Kind of transfer", list(cfgm.EDGE_KINDS), index=None, key=ns_key(instance_id, name, "kind"), placeholder="Kind...")
    with c4:
        st.markdown("&nbsp;", unsafe_allow_html=True)
        if st.button("Add edge", key=ns_key(instance_id, name, "add")):
            if src is None or dst is None or kind is None:
                st.warning("Choose the source block, the target block and the kind of transfer.")
            elif (src, dst, kind) in [tuple(e) for e in s["edges"]]:
                st.warning("That edge is already in your graph.")
            else:
                s["edges"].append((src, dst, kind))
                s["verdict"] = None
                st.rerun()
    st.markdown(f"**Your CFG - {len(s['edges'])} edge(s)**")
    for k, e in enumerate(s["edges"], 1):
        cols = st.columns([8, 1])
        with cols[0]:
            st.caption(f"{e[0]}  -[{e[2]}]->  {e[1]}")
        with cols[1]:
            if st.button("✕", key=ns_key(instance_id, name, f"rm{k}")):
                s["edges"].pop(k - 1)
                s["verdict"] = None
                st.rerun()
    v = s["verdict"]
    if v is not None and not v["solved"]:
        if s["fails"] <= DETAIL_ATTEMPTS:
            st.caption(f"[cfg:✗] {v['wrong']} drafted edge(s) are not justified by any terminator or fall-through, and {v['missing']} justified transfer(s) are missing.")
            st.caption("Principle: a block's successors come only from how it ENDS - a jump, a conditional branch (true and false), or falling into the next block.")
        else:
            st.caption("[cfg:retry] Not yet correct. Detailed feedback is shown only for the first three attempts - read how each block ends instead of probing edges.")
    elif v is not None:
        st.caption("[cfg:✓] Every edge is justified by how its block ends, and none is missing.")
    if st.button(check_label, key=ns_key(instance_id, name, "check")):
        v = judge_cfg_edges(s["edges"], expected)
        s["verdict"] = v
        s["solved"] = s["solved"] or v["solved"]
        key = tuple(sorted(tuple(e) for e in s["edges"]))
        if not v["solved"] and key != s.get("last_failed"):
            s["fails"] += 1
            s["last_failed"] = key
        st.rerun()
    return bool(s["solved"])


# ---------------------------------------------------------------------------
# ir_repair_task: diagnose FIRST, then edit, then re-run the real engine
# ---------------------------------------------------------------------------


def repair_outcome(source: str, unit: ir.IRUnit) -> P.IRProgram:
    return P.build_program(source, unit)


def repair_complete(source: str, unit: ir.IRUnit, prog: P.IRProgram | None = None) -> bool:
    """A repair is COMPLETE only when (1) the engine's re-run reconciles the unit with the source AND (2) the unit is a VALID EQUIVALENT of the canonical lowering:
    the same program up to renaming of temporaries / labels and reordering of provably independent instructions (cc_arc9_equivalence). Matching output on one
    input alone is not enough: deleting the faulty branch can print the same thing, and that is not an equivalent representation."""
    prog = prog if prog is not None else repair_outcome(source, unit)
    return prog.status == "SEMANTICALLY_RECONCILED" and eqv.valid_equivalent(unit, P.build_program(source).unit)


def ir_repair_task(instance_id: str, name: str, source: str, broken: ir.IRUnit, faulty_index: int, invariant: str, opts: BuildOptions, *,
                   invariant_options: tuple[str, ...] | None = None) -> tuple[bool, ir.IRUnit]:
    """Diagnosis (which instruction, which invariant) unlocks the edit; every edit re-runs validator, blocks, interpreter and the source comparison.
    Completion means the re-run reaches SEMANTICALLY_RECONCILED - never that a particular instruction was chosen."""
    s = state(instance_id).setdefault(name, {"versions": [broken], "log": [], "solved": False})
    current: ir.IRUnit = s["versions"][-1]
    prog = repair_outcome(source, current)
    show_ir(current, f"ForgeIR (version {len(s['versions']) - 1})", {n: "; ".join(i.code for i in prog.report.at(n)) for n in range(len(current)) if prog.report.at(n)} if prog.report else None)
    rep = prog.report
    st.caption(f"Validator: **{rep.status}** ({len(rep.issues)} issue(s)) - execution: **{prog.execution.status if prog.execution else '-'}** - source comparison: "
               f"**{('MATCH' if prog.reconciliation.match else 'MISMATCH') if prog.reconciliation and prog.reconciliation.comparable else 'n/a'}**")
    for i in rep.issues[:3]:
        st.caption(f"[evidence] {i.message}")
    if prog.reconciliation is not None and prog.reconciliation.comparable and not prog.reconciliation.match and rep.valid:
        st.caption(f"[evidence] {prog.reconciliation.detail}")
    inv_opts = invariant_options or INVARIANT_CHOICES
    items = [Item("Diagnosis 1 - which instruction is at fault? (Read the evidence above first.)", tuple(f"{n}: {i.text()}" for n, i in enumerate(broken.instructions)),
                  f"{faulty_index}: {broken.instructions[faulty_index].text()}",
                  "Find the FIRST instruction whose operands, destination or placement contradict the construct it came from or the validator's evidence; earlier instructions that only feed correct ones are not at fault."),
             Item("Diagnosis 2 - which invariant does the fault violate?", tuple(sorted(set(inv_opts) | {invariant})), invariant,
                  "State the rule that must hold for every well-formed ForgeIR unit and find which of them the evidence shows broken.")]
    if not choice_task(instance_id, name + "_diag", items, check_label="Check my diagnosis"):
        st.caption("The edit controls unlock once the diagnosis is correct.")
        return bool(s["solved"]), current
    st.markdown("**Repair - apply ONE edit, then the real engine re-runs**")
    st.caption("Contract - VALID REPRESENTATION: the repair is complete when the re-run reconciles the unit with the source and the unit is a valid equivalent of the program: equivalent temporary / label names and independent instructions in a different order are accepted; removing, rewiring or reordering dependent instructions is not.")
    op = st.selectbox("Edit", [faults.REPLACE, faults.INSERT, faults.DELETE], index=None, key=ns_key(instance_id, name, "op", str(len(s["versions"]))), placeholder="Choose an edit...")
    index = st.selectbox("At instruction", [f"{n}: {i.text()}" for n, i in enumerate(current.instructions)] if op != faults.INSERT else [f"before {n}" for n in range(len(current) + 1)],
                         index=None, key=ns_key(instance_id, name, "at", str(len(s["versions"]))), placeholder="Choose the position...")
    built = None
    if op in (faults.REPLACE, faults.INSERT):
        built = instruction_widgets(instance_id, name, f"_v{len(s['versions'])}", opts)
        if built is not None:
            st.code(built.text(), language=None)
    if st.button("Apply the edit and re-run", key=ns_key(instance_id, name, "apply")):
        if op is None or index is None or (op != faults.DELETE and built is None):
            st.warning("Choose the edit, the position and (for replace / insert) complete the instruction.")
        else:
            at_ = int(index.split(":")[0]) if op != faults.INSERT else int(index.split(" ")[1])
            edit = faults.Edit(op, at_, built)
            new = faults.apply_edit(current, edit)
            after = repair_outcome(source, new)
            s["versions"].append(new)
            s["log"].append({"edit": edit.describe(), "before": list(prog.report.codes()), "after": list(after.report.codes()), "status_before": prog.status, "status_after": after.status,
                             "verified": repair_complete(source, new, after),
                             "evidence": {"before_text": list(current.texts())[max(0, faulty_index - 1):faulty_index + 2], "after_text": list(new.texts())[max(0, faulty_index - 1):faulty_index + 2]}})
            st.rerun()
    if len(s["versions"]) > 1 and st.button("Undo the last edit", key=ns_key(instance_id, name, "undo")):
        s["versions"].pop()
        s["log"].pop()
        st.rerun()
    for n, rec in enumerate(s["log"], 1):
        st.caption(f"[fix{n}:{'VERIFIED' if rec['verified'] else rec['status_after']}] {rec['edit']} - validator issues {rec['before']} → {rec['after']}")
    if prog.status == "SEMANTICALLY_RECONCILED" and len(s["versions"]) > 1 and not repair_complete(source, current, prog):
        st.caption("[evidence] The output matches on this input, but the unit is not a valid equivalent of this program - matching output on one input does not prove the repair.")
    s["solved"] = s["solved"] or (len(s["versions"]) > 1 and repair_complete(source, current, prog))
    return bool(s["solved"]), current


# ---------------------------------------------------------------------------
# Forge status panel
# ---------------------------------------------------------------------------


def forge_status_lines() -> list[str]:
    from components.compiler_construction import cc_forge_state as forge
    p = forge.ensure_project()
    ic = p.get("ir_contract") or {}
    last = ic.get("last_verified_program") or {}
    return [
        "COMPILER FORGE",
        "├─ Frontend",
        f"│    ├─ Semantic analysis (Arc 7): {p['semantic_contract']['status']}",
        f"│    └─ Information flow (Arc 8): {p['attribute_flow_contract']['status']}",
        "├─ Intermediate representation (Arc 9)",
        f"│    ├─ IR: {ic.get('ir_version') or 'not chosen yet'} ({len(ic.get('instruction_set') or [])} instruction kinds)",
        f"│    ├─ Policies: {ic.get('temporary_policy') or '-'} / {ic.get('label_policy') or '-'}",
        f"│    ├─ Verified examples: {len(ic.get('verified_examples') or [])}",
        f"│    └─ Last verified program: {last.get('case_id', '-')} ({last.get('status', '-')})",
        "└─ Status",
        f"     └─ {'IR ready' if ic.get('status') == 'ir_ready' else 'IR: ' + str(ic.get('status', 'not started'))}",
    ]


def forge_status_panel() -> None:
    st.markdown("**Compiler Forge - current state (read from your persisted project)**")
    st.code(chr(10).join(forge_status_lines()), language=None)
