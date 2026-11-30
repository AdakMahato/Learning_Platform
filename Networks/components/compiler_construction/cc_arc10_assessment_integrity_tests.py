"""Arc 10 assessment-integrity tests: guess resistance, bounded feedback, no answer leakage, draft-vs-committed placement, diagnose-before-repair, repairs judged by the
real engine, constructive capstone (downstream views are DERIVED from the learner's own placements), prediction-before-reveal, option hygiene.

Run via:
    python -m components.compiler_construction.cc_arc10_assessment_integrity_tests
"""

from __future__ import annotations

from collections import Counter

from streamlit.testing.v1 import AppTest

from components.compiler_construction import cc_arc10_audit_harvest as H
from components.compiler_construction import cc_arc10_fixtures as F
from components.compiler_construction import cc_arc10_profile as RP
from components.compiler_construction.cc_arc7_test_kit import Checker

c = Checker("arc10 assessment integrity")

# ---------------------------------------------------------------------------------------------------- 1. guess resistance over every graded task
data = H.harvest()
pos, tasks = Counter(), []
for stage, ts in data.items():
    for kind, name, a, kw in ts:
        if kind in ("choice_task", "prediction_task"):
            if name.endswith("_diag"):
                continue
            p = 1.0
            for it in a[0]:
                key = it.correct if kind == "choice_task" else it.actual
                opts = list(it.options)
                if isinstance(key, (tuple, list)):
                    p *= 1 / (2 ** len(opts) - 1)
                else:
                    pos[opts.index(key)] += 1
                    p *= 1 / len(opts)
            tasks.append((p, stage, name, len(a[0])))
worst = max(tasks)
c.check("1.1: no graded choice/prediction task can be passed by one random guess with probability above 15%", worst[0] <= 0.15, str(worst))
c.check("1.2: no answer position dominates (the correct option is at index 0 in at most 40% of single-choice items)", pos[0] / sum(pos.values()) <= 0.4, f"{pos[0]}/{sum(pos.values())}")
c.check("1.3: the correct option appears at four or more different positions across the course", len([k for k, v in pos.items() if v]) >= 4, str(sorted(pos)))
singles = [(s, n) for p, s, n, k in tasks if k == 1 and p >= 0.5]
c.check("1.4: no task consists of a single binary question (a coin flip)", not singles, str(singles))
constructive = [(s, n) for s, ts in data.items() for kind, n, a, kw in ts if kind in ("mapping_task", "events_task", "classify_task", "map_repair_task", "life_repair_task", "ir_repair_task", "arrange_task")]
c.check("1.5: mapping, events, classify, arrange and repair tasks exist as construction tasks with no option list to guess the answer from", len(constructive) >= 20, str(len(constructive)))
dup, empty = [], []
for stage, ts in data.items():
    for kind, name, a, kw in ts:
        if kind == "choice_task":
            for k, it in enumerate(a[0], 1):
                if len(set(it.options)) != len(it.options):
                    dup.append(f"{stage}/{name}#{k}")
                if not it.label.strip() or not it.principle.strip():
                    empty.append(f"{stage}/{name}#{k}")
c.check("1.6: no item has duplicate options", not dup, str(dup[:4]))
c.check("1.7: every choice item has a label and a principle for the wrong-answer feedback", not empty, str(empty[:4]))


# ---------------------------------------------------------------------------------------------------- 2. bounded feedback on a choice task (five items)
def _app() -> None:
    import importlib
    import streamlit as st
    mod = importlib.import_module("components.compiler_construction." + st.session_state["_mod"])
    if "_cap" in st.session_state:
        st.session_state["cc_arc10_state"] = st.session_state["_cap"]
    mod.render({"mode": st.session_state["_mode"], "instance_id": st.session_state["_inst"]})


def app(module: str, mode: str, inst: str, prefill=None) -> AppTest:
    at = AppTest.from_function(_app, default_timeout=90)
    at.session_state["_mod"], at.session_state["_mode"], at.session_state["_inst"] = module, mode, inst
    if prefill is not None:
        at.session_state["_cap"] = prefill
    at.run()
    return at


def caps(at) -> str:
    return " ".join(x.value for x in at.caption)


def state_of(at) -> dict:
    return at.session_state["cc_arc10_state"]


at = app("cc_arc10_m1_home", "four_things", "G_0")
layers = ("source name", "semantic symbol", "storage object", "location", "value")
truth = ["source name", "semantic symbol", "storage object", "location", "value"]
texts = []
for mask in (1, 2, 4, 8, 16):
    for k, ans in enumerate(truth, 1):
        wrong = layers[(layers.index(ans) + 1) % 5] if (mask >> (k - 1)) & 1 else ans
        at.selectbox(key=f"G_0_a10_four_item{k}").select(wrong)
    at.button(key="G_0_a10_four_check").click().run()
    texts.append(caps(at))
c.check("2.1: the first three distinct failed drafts show per-item marks", all("[item" in texts[i] for i in range(3)))
c.check("2.2: from the fourth distinct failed draft on, per-item marks are withdrawn and only 'not yet correct' remains", "[items:retry]" in texts[3] and "[item1:" not in texts[3] and "[items:retry]" in texts[4])
c.check("2.3: the task stays unsolved throughout", state_of(at)["G_0"]["four"]["solved"] is False)
at.button(key="G_0_a10_four_check").click().run()
c.check("2.4: re-submitting the SAME wrong draft does not count as a new attempt", state_of(at)["G_0"]["four"]["fails"] == 5 and True, str(state_of(at)["G_0"]["four"]["fails"]))
for k, ans in enumerate(truth, 1):
    at.selectbox(key=f"G_0_a10_four_item{k}").select(ans)
at.button(key="G_0_a10_four_check").click().run()
c.check("2.5: the all-correct draft solves the task", state_of(at)["G_0"]["four"]["solved"] is True)

# ---------------------------------------------------------------------------------------------------- 3. mapping: draft vs committed, bounded feedback, no leakage
rt = RP.build_runtime(F.source_of("alloc"))
syms = [o.owner_id for o in rt.canonical_map.symbols()]
canon_cell = {o.owner_id: f"{o.location.kind}{o.location.index}" for o in rt.canonical_map.symbols()}


def place(a: AppTest, inst: str, name: str, mapping: dict[str, str]) -> None:
    for owner, ce in mapping.items():
        a.selectbox(key=f"{inst}_a10_{name}_frame_{owner}").select("F0")
        a.selectbox(key=f"{inst}_a10_{name}_cell_{owner}").select(ce)


ma = app("cc_arc10_m3_map", "allocate_symbols", "M_0")
rev = {o: f"slot{len(syms) - 1 - int(canon_cell[o][4:])}" for o in syms}
place(ma, "M_0", "sym", rev)
c.check("3.1: placing without pressing Check stores NOTHING committed (draft widgets are not state)", state_of(ma).get("M_0", {}).get("sym", {}).get("placed") is None and not state_of(ma).get("M_0", {}).get("sym", {}).get("solved"))
ma.button(key="M_0_a10_sym_check").click().run()
t1 = caps(ma)
c.check("3.2: a valid-but-non-canonical layout on a CANONICAL task is rejected with a policy hint, and nothing is committed", "[map:✗]" in t1 and "canonical allocation policy" in t1 and state_of(ma)["M_0"]["sym"]["placed"] is None and state_of(ma)["M_0"]["sym"]["solved"] is False, t1[-200:])
c.check("3.3: the hint does not state any correct cell", not any(f"{o} → F0.{ce}" in t1 or f"{o} -> F0.{ce}" in t1 for o, ce in canon_cell.items()))
c.check("3.4: the grading contract is stated on the task", "Contract - CANONICAL" in " ".join(x.value for x in ma.caption))
# three more distinct wrong drafts withdraw the detailed feedback
others = [dict(zip(syms, [f"slot{(k + shift) % len(syms)}" for k in range(len(syms))])) for shift in (1, 2)] + [{**canon_cell, syms[0]: canon_cell[syms[1]], syms[1]: canon_cell[syms[0]]}]
for d in others:
    place(ma, "M_0", "sym", d)
    ma.button(key="M_0_a10_sym_check").click().run()
c.check("3.5: after more than three distinct failed drafts the detailed feedback is withdrawn", "[map:retry]" in caps(ma) and "[map:✗]" not in caps(ma), caps(ma)[-160:])
place(ma, "M_0", "sym", canon_cell)
ma.button(key="M_0_a10_sym_check").click().run()
c.check("3.6: the canonical placement solves the task and only now stores `placed`", state_of(ma)["M_0"]["sym"]["solved"] is True and state_of(ma)["M_0"]["sym"]["placed"] is not None
        and {o: ce for o, f, ce in state_of(ma)["M_0"]["sym"]["placed"]} == canon_cell)
# a collision
mc = app("cc_arc10_m3_map", "allocate_symbols", "M_1")
coll = dict(canon_cell)
coll[syms[1]] = coll[syms[0]]
place(mc, "M_1", "sym", coll)
mc.button(key="M_1_a10_sym_check").click().run()
c.check("3.7: a slot collision is rejected and the named invariant is the collision rule (not a cell value)", "SLOT_COLLISION" in caps(mc) and state_of(mc)["M_1"]["sym"]["solved"] is False, caps(mc)[-200:])
# an incomplete placement
mi = app("cc_arc10_m3_map", "allocate_symbols", "M_2")
mi.selectbox(key="M_2_a10_sym_frame_" + syms[0]).select("F0")
mi.button(key="M_2_a10_sym_check").click().run()
c.check("3.8: an incomplete placement is refused with a warning, not graded", any("Place every owner" in w.value for w in mi.warning) and state_of(mi).get("M_2", {}).get("sym", {}).get("solved") is not True)

# ---------------------------------------------------------------------------------------------------- 4. valid representation contract accepts a renamed layout
vt = app("cc_arc10_m1_home", "map_symbols", "V_0")
st1 = RP.build_runtime(F.source_of("basic"))
vsyms = [o.owner_id for o in st1.canonical_map.symbols()]
vrev = {o.owner_id: f"slot{len(vsyms) - 1 - o.location.index}" for o in st1.canonical_map.symbols()}
place(vt, "V_0", "sym", vrev)
vt.button(key="V_0_a10_sym_check").click().run()
c.check("4.1: under the VALID REPRESENTATION contract a reversed (valid, non-canonical) layout is accepted", state_of(vt)["V_0"]["sym"]["solved"] is True and "Contract - VALID REPRESENTATION" in " ".join(x.value for x in vt.caption), caps(vt)[-200:])

# ---------------------------------------------------------------------------------------------------- 5. diagnose before repair
ra = app("cc_arc10_m3_map", "repair_collision", "R_0")
c.check("5.1: before the diagnosis is correct no repair control is offered", not any((s.key or "").startswith("R_0_a10_fix_op") for s in ra.selectbox) and "unlock once the diagnosis is correct" in caps(ra))
diag_keys = [s.key for s in ra.selectbox if "_diag_item" in (s.key or "")]
c.check("5.2: the diagnosis asks for the faulty owner and the violated invariant", len(diag_keys) == 2, str(diag_keys))
ra.selectbox(key=diag_keys[0]).select(ra.selectbox(key=diag_keys[0]).options[0])
ra.selectbox(key=diag_keys[1]).select(ra.selectbox(key=diag_keys[1]).options[0])
ra.button(key=diag_keys[0].rsplit("_item", 1)[0] + "_check").click().run()
c.check("5.3: a wrong diagnosis does not unlock the repair (or, if option 0 is right by position, the unlock is genuine)",
        state_of(ra)["R_0"]["fix_diag"]["solved"] == any((s.key or "").startswith("R_0_a10_fix_op") for s in ra.selectbox))

# ---------------------------------------------------------------------------------------------------- 6. prediction before reveal
pa = app("cc_arc10_m3_map", "canonical_order", "P_0")
before = " ".join([m.value for m in pa.markdown] + [x.value for x in pa.caption])
c.check("6.1: before the learner commits, the engine's results are not shown", "Engine result" not in before and "[item1:" not in before)
pa.button(key="P_0_a10_order_commit").click().run()
c.check("6.2: committing with unanswered predictions is refused", state_of(pa)["P_0"]["order"]["committed"] is None and any("every prediction" in w.value for w in pa.warning))

# ---------------------------------------------------------------------------------------------------- 7. constructive capstone: downstream views derive from THE LEARNER'S placement
cap_rt = RP.build_runtime(F.source_of(F.CAPSTONE))
n = len(cap_rt.canonical_map.symbols())
pre = H.capstone_prefill(5)
plain = app("cc_arc10_m8_capstone", "frame_blueprint", "CC-10.8_4", pre)
owner = cap_rt.canonical_map.symbols()[0].owner_id
canon_text = cap_rt.canonical_map.symbols()[0].location.text


def rows_with(a: AppTest, owner_id: str) -> list[list[str]]:
    out = []
    for df in a.dataframe:
        for _, row in df.value.iterrows():
            vals = [str(v) for v in row.tolist()]
            if any(owner_id in v for v in vals):
                out.append(vals)
    return out


c.check("7.1: with the learner's canonical placement the capstone blueprint shows the first symbol in its canonical cell", any(canon_text in r for r in rows_with(plain, owner)), str(rows_with(plain, owner)[:2]))
pre2 = H.capstone_prefill(5)
placed = list(pre2["CC-10.8_2"]["sym"]["placed"])
renamed = tuple(sorted((o, f, f"slot{n - 1 - int(ce[4:])}") for o, f, ce in placed))
pre2["CC-10.8_2"]["sym"]["placed"] = renamed
renamed_cell = f"F0.{dict((o, ce) for o, f, ce in renamed)[owner]}"
mut = app("cc_arc10_m8_capstone", "frame_blueprint", "CC-10.8_4", pre2)
c.check("7.2: change the learner's own piece and the blueprint changes with it (derived, not pre-generated)", not mut.exception and any(renamed_cell in r for r in rows_with(mut, owner)) and renamed_cell != canon_text, str(rows_with(mut, owner)[:2]))
cold = app("cc_arc10_m8_capstone", "frame_blueprint", "CC-10.8_4")
page = " ".join([m.value for m in cold.markdown] + [x.value for x in cold.caption] + [x.value for x in cold.code] + [x.value for x in cold.info])
c.check("7.3: before the pieces exist the stage names the stages to complete and shows no cell of the answer", "Complete stage(s)" in page and canon_text not in page and not rows_with(cold, owner))
bad = H.capstone_prefill(5)
bad["CC-10.8_3"] = bad.pop("CC-10.8_2")                                    # move stage 3's piece under another stage id
moved = app("cc_arc10_m8_capstone", "frame_blueprint", "CC-10.8_4", bad)
c.check("7.4: moving a piece's state under another stage id leaves the dependent stage locked and names the missing stage", any("10.8.3" in i.value for i in moved.info), str([i.value for i in moved.info]))

# ---------------------------------------------------------------------------------------------------- 8. seeded fault lives in the learner's map and repairs are re-judged by the engine
fa = app("cc_arc10_m8_capstone", "repair_fault", "CC-10.8_10", H.capstone_prefill(11))
c.check("8.1: the capstone repair stage renders for the learner's map and demands the diagnosis first", not fa.exception and not any((s.key or "").startswith("CC-10.8_10_a10_fix_op") for s in fa.selectbox), str(fa.exception))
c.finish()
