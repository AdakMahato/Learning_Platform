"""Shared test support for Arcs 9-16 (named test_*_support so the Arc 0 hygiene scan treats it as test support; AppTest drivers need `.run()`): answer sheets derived from each arc's
server-side keys, a builder for a completed labbook, and AppTest drivers that set the real widgets of a stage. Nothing here is imported by the learner-facing app."""

from __future__ import annotations

import copy
import importlib
import json
from functools import lru_cache

from streamlit.testing.v1 import AppTest

from components.cognitive_computing import cc916_core as core
from components.cognitive_computing.aster_testkit import SHARED_BACKEND, install_backend, new_component, new_mission, goto, stage_index   # noqa: F401  (re-exported for the tests)

ARCS = (9, 10, 11, 12, 13, 14, 15, 16)


def arc_api(n: int):
    return importlib.import_module(f"components.cognitive_computing.cc{n}_arc").ARC


def content(n: int) -> dict:
    return core.load_content(n)


def _opt(options, norm_value):
    for o in options:
        if core.norm_str(o) == norm_value or core._canon(o) == core._canon(norm_value):
            return o
    return norm_value


def answer_value(pub: dict, spec: dict, dynamic_value=None):
    """The accepted answer for one field, in the canonical form the UI stores (typed from the key; options mapped back to their display text)."""
    mode, key, opts = spec["mode"], spec.get("key"), pub.get("options", [])
    if dynamic_value is not None:
        return float(dynamic_value)
    if mode == "num":
        return float(key)
    if mode == "str":
        if isinstance(key, float):
            hit = [o for o in opts if core.parse(o) == key]
            return hit[0] if hit else float(key)
        return _opt(opts, key) if opts else key
    if mode == "order":
        return list(key["items"])
    if mode == "range":
        return float(key["min"])
    if mode == "oneof":
        return _opt(opts, core.norm_str(key[0]))
    if mode == "atleast":
        need = list(key.get("required", []))
        for v in key["valid"]:
            if len(need) >= int(key.get("min", 1)):
                break
            if v not in need:
                need.append(v)
        return [_opt(opts, core.norm_str(v)) for v in need]
    if mode in ("set", "seq"):
        if pub.get("kind") == "multi":
            return [_opt(opts, core.norm_str(v)) for v in key]
        return copy.deepcopy(key)
    if mode == "map":
        if pub.get("kind") == "rows":
            return {rid: _opt(opts, v) for rid, v in key.items()}
        return copy.deepcopy(key)
    if mode == "shape":
        spec_txt = pub.get("spec", "")
        if pub.get("kind") == "rows":
            return {rid: opts[0] for rid, _ in pub["rows"]}
        if opts:
            return [opts[0]] if pub.get("kind") == "multi" else opts[0]
        if "integer" in spec_txt:
            return 2.0
        return "1"
    raise AssertionError(mode)


def sheet(n: int, gid: str, card=None) -> dict:
    api = arc_api(n)
    pub = content(n)["gates"][gid]
    keys = importlib.import_module(f"components.cognitive_computing.cc{n}_keys").KEYS[gid]["fields"]
    out = {}
    for pf, ks in zip(pub["fields"], keys):
        dyn = None
        if ks.get("dynamic"):
            dyn = api.gates.dynamic[ks["dynamic"]](card)
        out[pf["id"]] = answer_value(pf, ks, dyn)
    return out


def gate_order(n: int) -> list[str]:
    gates = arc_api(n).gates.gates
    return [g for g in gates if g != "m8_commit"] + ["m8_commit"]


def build_complete(n: int) -> dict:
    """Drive the pure journal API through the whole arc using the key-derived answer sheets (prerequisites first, commit last)."""
    api = arc_api(n)
    jr = api.journal.default_journal()
    for gid in gate_order(n):
        jr, res = api.journal.record_gate(jr, gid, sheet(n, gid, jr))
        assert res["passed"], (n, gid, res)
    return jr


# --- AppTest drivers ----------------------------------------------------------------------------------------------------------------------------------------
def fill_gate(at: AppTest, iid: str, n: int, gid: str, answers: dict, submit: bool = True) -> AppTest:
    gate = arc_api(n).gates.gates[gid]
    for f in gate.fields:
        if f.id not in answers:
            continue
        v, k = answers[f.id], f"{iid}__{f.id}"
        if f.kind == "number":
            at.number_input(key=k).set_value(float(v))
        elif f.kind == "choice":
            at.radio(key=k).set_value(v)
        elif f.kind == "multi":
            at.multiselect(key=k).set_value(list(v))
        elif f.kind == "rows":
            for rid, val in v.items():
                at.selectbox(key=f"{k}__{rid}").set_value(val)
        else:
            at.text_input(key=k).set_value(core_display(v))
    if submit:
        at.button(key=f"{iid}__check").click().run()
    return at


def core_display(v) -> str:
    from components.cognitive_computing.cc916_runtime import display
    return display(v)


def stage_config(n: int, design_id: str, iid: str = "t") -> tuple[str, dict]:
    rec = arc_api(n).stage_index[design_id]
    return rec["component"], {"stage": design_id, "view": rec["view"], "intro": rec["outcome"], "instance_id": iid}


def all_stages(n: int):
    for m in content(n)["missions"]:
        for s in m["stages"]:
            yield s


def register(n: int) -> None:
    from components import visualization_registry as reg
    comps = {s["component"] for s in all_stages(n)}
    for c in comps:
        mod = importlib.import_module(f"components.cognitive_computing.{c}")
        reg._REGISTRY.setdefault(c, mod.render)
        reg._COMPLETION_CHECKS.setdefault(c, mod.is_complete)
