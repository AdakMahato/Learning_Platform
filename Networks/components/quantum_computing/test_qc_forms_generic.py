"""Generic gate-journey tests for every `form` stage of every mission present in courses/quantum_computing/content/.
For each gated form stage the AppTest driver builds the correct answer from the gate key, then checks:
wrong -> Hint 1 -> wrong -> Hint 2 -> reveal (no credit) -> correct -> pass evidence -> reset removes it.
Formative/optional stages must never record evidence. The widget mapping is derived from the same YAML the learner sees."""
import pathlib

import pytest
from streamlit.testing.v1 import AppTest

from components.quantum_computing import qc_content
from components.quantum_computing.qc_test_support import place_order

ROOT = pathlib.Path(__file__).resolve().parents[2]


def _cases():
    out = []
    for mid in qc_content.available_missions():
        for s in qc_content.load_mission(mid)["stages"]:
            if s["interaction"]["kind"] == "form":
                out.append(pytest.param(mid, s["id"], id=s["id"]))
    return out


def _fmt(v):
    return repr(float(v)) if not isinstance(v, str) else v


def _part_keys(stage):
    g = stage["gate"]
    return g["parts"] if g["kind"] == "composite" else {stage["interaction"]["blocks"][0]["name"]: g}


def _fill(at, stage, wrong=False):
    sid = stage["id"]
    first = True
    for blk in stage["interaction"]["blocks"]:
        if blk["type"] == "probe":
            continue
        name, spec = blk["name"], _part_keys(stage)[blk["name"]]
        t = blk["type"]
        flip = wrong and first
        if t in ("numeric", "complex", "grid"):
            key = spec["key"]
            for f, v in key.items():
                v = float(v) + (1.0 if (flip and f == next(iter(key))) else 0.0)
                if t == "numeric":
                    at.text_input(key=f"qc_{sid}_{name}_{f}").set_value(_fmt(v))
                elif t == "complex":
                    base, part = f.rsplit("_", 1)
                    at.text_input(key=f"qc_{sid}_{name}_{base}_{part}").set_value(_fmt(v))
                else:
                    cell, _, part = f.partition("_")
                    k = f"qc_{sid}_{name}_{cell}" + (f"_{part}" if part else "")
                    at.text_input(key=k).set_value(_fmt(v))
        elif t == "choice":
            opts = [o for o in blk["options"] if o != spec["key"]]
            at.radio(key=f"qc_{sid}_{name}").set_value(opts[0] if flip else spec["key"])
        elif t == "multiselect":
            chosen = list(spec["correct"])
            if flip:
                chosen = chosen[:-1] + list(spec.get("decoy", []))[:1] if spec.get("decoy") else chosen[:-1]
            for oid in blk["options"]:
                at.checkbox(key=f"qc_{sid}_{name}_{oid}").set_value(oid in chosen)
        elif t == "classify":
            key = dict(spec["key"])
            if flip:
                item = (spec.get("required") or [next(iter(key))])[0]
                key[item] = next(c for c in blk["categories"] if c != key[item])
            for item, cat in key.items():
                at.radio(key=f"qc_{sid}_{name}_{item}").set_value(cat)
        elif t == "rubric":
            for n, sl in spec["slots"].items():
                pick = sl["correct"]
                if flip and n == next(iter(spec["slots"])):
                    pick = sl["critical"][0]
                at.radio(key=f"qc_{sid}_{name}_{n}").set_value(pick)
        elif t == "order":
            order = list(spec["key"])
            if flip:
                order[0], order[1] = order[1], order[0]
            place_order(at, f"qc_{sid}_{name}_order", order)
        first = False
    at.run()


def _app(mid):
    code = f"import sys; sys.path.insert(0, r'{ROOT}')\nfrom components.quantum_computing.qc_stage_ui import render_mission\nrender_mission('{mid}')"
    return AppTest.from_string(code, default_timeout=120).run()


def _btn(at, key):
    return next(b for b in at.button if b.key == key)


def _ev(at):
    return at.session_state["qc_evidence"] if "qc_evidence" in at.session_state else {}


@pytest.mark.parametrize("mid,sid", _cases())
def test_form_stage_renders_and_gate_journey(mid, sid):
    at = _app(mid)
    assert not at.exception
    stage = qc_content.stage_by_id(qc_content.load_mission(mid), sid)
    if "gate" not in stage:
        assert sid not in _ev(at)                     # formative / optional: nothing to submit, nothing recorded
        return
    sub = f"qc_{sid}_submit"
    assert _btn(at, sub).disabled and _btn(at, f"qc_{sid}_reveal").disabled and sid not in _ev(at)       # no prefilled answer, no credit
    _fill(at, stage, wrong=True)
    _btn(at, sub).click().run()
    assert sid not in _ev(at) and any("Hint 1" in i.value for i in at.info) and not any("Hint 2" in i.value for i in at.info)
    _btn(at, sub).click().run()
    assert any("Hint 2" in i.value for i in at.info)
    _btn(at, f"qc_{sid}_reveal").click().run()
    assert at.session_state["qc_attempts"][sid].revealed and sid not in _ev(at)
    assert stage["gate"]["reveal"][:30] in " ".join(m.value for m in at.markdown)
    _fill(at, stage)
    _btn(at, sub).click().run()
    assert _ev(at).get(sid) is True
    _btn(at, f"qc_{sid}_reset").click().run()
    assert sid not in _ev(at)
