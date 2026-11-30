"""Shared test support for Arc 6: answer sheets for every gate, a builder for a completed labbook, and AppTest drivers that perform the genuine interaction each stage asks for.
Numeric answers that can be derived independently (the worked product, hand-set contrasts, the fixture's forward values and BPTT terms, LSTM/GRU steps, parameter counts, clipping) come from
the oracle `cc6_reference`; choice/ID answers that depend on the engine's own training runs are read from the gate's key (those runs are verified against the oracle's plain-loop BPTT trainer in
test_arc6_models.py). Named `test_arc6_support.py` so the Arc 0 hygiene scan treats it as test support (AppTest drivers need `.run()`)."""

from __future__ import annotations

import copy
import math

from streamlit.testing.v1 import AppTest

from components.cognitive_computing import cc6_gates as G
from components.cognitive_computing import cc6_journal as J
from components.cognitive_computing import cc6_reference as ref
from components.cognitive_computing import cc6_scenarios as S
from components.cognitive_computing.aster_testkit import SHARED_BACKEND, click_next, goto, new_component, new_mission, next_is_disabled, stage_index   # noqa: F401  (re-exported for the tests)
from core.mission_loader import load_mission

SLIDER_GATES = {"m8_delay": ("delay",), "m8_train": ("hidden", "lr", "epochs")}
CAPSTONE = {"m8_delay": {"delay": 4}, "m8_train": {"hidden": 1, "lr": 0.1, "epochs": 150}}
LABS = ("cc6_cue_lab", "cc6_bptt_lab", "cc6_gate_lab", "cc6_trial_lab")


def register() -> None:
    """Make the Arc 6 labs resolvable by the registry in a test process before the shared registry carries them (idempotent; a no-op once the registry already maps them)."""
    from components import visualization_registry as reg
    from components.cognitive_computing import cc6_bptt_lab, cc6_cue_lab, cc6_gate_lab, cc6_trial_lab
    for name, mod in (("cc6_cue_lab", cc6_cue_lab), ("cc6_bptt_lab", cc6_bptt_lab), ("cc6_gate_lab", cc6_gate_lab), ("cc6_trial_lab", cc6_trial_lab)):
        reg._REGISTRY.setdefault(name, mod.render)
        reg._COMPLETION_CHECKS.setdefault(name, mod.is_complete)


def _auto(gid: str, card=None) -> dict:
    out = {}
    for f in G.gate_fields(G.GATES[gid], card):
        a = f.answer
        if f.kind == "number":
            out[f.id] = float(a)
        elif f.kind == "multi":
            out[f.id] = sorted(a)
        elif f.kind == "rows":
            out[f.id] = {r: (sorted(v)[0] if isinstance(v, (set, frozenset)) else v) for r, v in a.items()}
        else:
            out[f.id] = sorted(a)[0] if isinstance(a, (set, frozenset)) else a
    return out


def _hand_contrast(delay: int) -> float:
    xs = S.build_sequences(delay)["train"][0]["x"]
    plus, minus = list(xs), [-1.0] + list(xs[1:])
    y = lambda s: ref.ref_forward([0.9], [[0.6]], [0.0], [1.2], 0.0, s)[1]                                      # noqa: E731
    return y(plus) - y(minus)


def independent() -> dict[str, dict]:
    """Oracle-derived numeric answers (they override the auto sheet and verify the gate keys independently)."""
    fx = S.FIX
    xs = list(fx["x"])
    hs, y = ref.ref_forward([fx["Wx"]], [[fx["Wh"]]], [fx["bh"]], [fx["Wy"]], fx["by"], xs)
    g = ref.ref_bptt([fx["Wx"]], [[fx["Wh"]]], [fx["bh"]], [fx["Wy"]], fx["by"], xs, fx["target"])
    gt = ref.ref_bptt([fx["Wx"]], [[fx["Wh"]]], [fx["bh"]], [fx["Wy"]], fx["by"], xs, fx["target"], window=2)
    a = [fx["Wx"] * xs[0] + fx["bh"], fx["Wx"] * xs[1] + fx["Wh"] * hs[0][0] + fx["bh"], fx["Wx"] * xs[2] + fx["Wh"] * hs[1][0] + fx["bh"]]
    h = [row[0] for row in hs]
    chk = ref.ref_bptt([fx["Wx"]], [[fx["Wh"]]], [fx["bh"]], [fx["Wy"]], fx["by"], xs, fx["target"])
    fd = ref.ref_central_difference(lambda v: ref.ref_loss([fx["Wx"]], [[v]], [fx["bh"]], [fx["Wy"]], fx["by"], xs, fx["target"]), fx["Wh"], 1e-6)
    gst = S.GRU_STEP
    n = math.tanh(gst["Wn_x"] + gst["Un_h"] * gst["r"] * gst["h_prev"])
    n_nr = math.tanh(gst["Wn_x"] + gst["Un_h"] * gst["h_prev"])
    inv = ref.ref_inventory(3)
    return {
        "m1_delay": {"c1": _hand_contrast(1), "c6": _hand_contrast(6)},
        "m2_forward": {"a1": a[1], "h1": h[1]}, "m2_carry": {"a2": a[2], "h2": h[2]}, "m2_output": {"y": y}, "m2_loss": {"e": y - 1.0, "loss": g["loss"]},
        "m2_accumulate": {"c1": g["delta"][1][0] * h[0], "c2": g["delta"][2][0] * h[1], "total": g["Wh"][0][0]},
        "m3_local": {"factor": 0.8 * (1 - 0.6 ** 2)}, "m3_product": {"p2": float(ref.WORKED_AFTER[2]), "p4": float(ref.WORKED_AFTER[4])},
        "m3_vanish": {"log_lo": 4 * math.log10(0.8 * (1 - 0.09)), "log_hi": 4 * math.log10(0.8 * (1 - 0.81))}, "m3_explode": {"factor": 1.6 * 0.96, "after6": (1.6 * 0.96) ** 6},
        "m3_clip": {"norm": ref.CLIP_EXAMPLE["norm"], "cx": ref.CLIP_EXAMPLE["clipped"][0], "cy": ref.CLIP_EXAMPLE["clipped"][1]},
        "m3_truncate": {"full": g["Wx"][0], "trunc": gt["Wx"][0]}, "m3_saturation": {"prime": 1 - math.tanh(2.0) ** 2}, "m3_audit": {"analytic": chk["Wh"][0][0], "fd": fd},
        "m4_forget": {"keep": ref.LSTM_EXAMPLE["keep"]}, "m4_write": {"write": ref.LSTM_EXAMPLE["write"]}, "m4_cell": {"keep": ref.LSTM_EXAMPLE["keep"], "write": ref.LSTM_EXAMPLE["write"], "c": ref.LSTM_EXAMPLE["c"]},
        "m4_hidden": {"tanh_c": math.tanh(0.69), "h": 0.7 * math.tanh(0.69)}, "m4_keepcue": {"c5": 0.3 * 0.8 * 0.9 ** 5}, "m4_caveats": {"lstm": ref.ref_inventory(1)["lstm"], "elman": ref.ref_inventory(1)["elman"]},
        "m5_reset": {"reset_h": ref.GRU_EXAMPLE["reset_h"], "pre": ref.GRU_EXAMPLE["pre"]},
        "m5_update": {"keep": ref.GRU_EXAMPLE["keep"], "write": 0.3 * n, "h": 0.3 * n + ref.GRU_EXAMPLE["keep"]}, "m5_full": {"reset_h": ref.GRU_EXAMPLE["reset_h"], "n": n, "h": 0.3 * n + ref.GRU_EXAMPLE["keep"]},
        "m5_inventory": {"gru": inv["gru"], "lstm": inv["lstm"], "ratio": inv["lstm"] / inv["gru"]}, "m5_noreset": {"n_wrong": n_nr, "dh": 0.3 * (n_nr - n)},
        "m5_onefactor": {"h_low": 0.2 * n + 0.8 * gst["h_prev"], "h_high": 0.9 * n + 0.1 * gst["h_prev"]},
    }


def sheet(gid: str, card=None) -> dict:
    s = _auto(gid, card)
    s.update(independent().get(gid, {}))
    s.update(CAPSTONE.get(gid, {}))
    return s


def build_complete_journal(upto: str | None = None) -> dict:
    """Record every gate (in mission order) with its answer sheet; optionally stop before `upto`."""
    jr = J.default_journal()
    for gid in G.GATES:
        if gid == upto:
            break
        jr, res = J.record_gate(jr, gid, sheet(gid, jr))
        assert res["passed"], (gid, res)
    return jr


def tampered(jr: dict, **changes) -> dict:
    out = copy.deepcopy(jr)
    out.update(changes)
    return out


# =============================================================================== AppTest drivers ===================================================================
def field_kind(gate_id: str, fid: str, card=None) -> str:
    for f in G.gate_fields(G.GATES[gate_id], card):
        if f.id == fid:
            return f.kind
    raise KeyError((gate_id, fid))


def fill_gate(at: AppTest, iid: str, gate_id: str, answers: dict, submit: bool = True) -> AppTest:
    card = _live_journal(at)
    for fid, value in answers.items():
        key = f"{iid}__{fid}"
        if fid in SLIDER_GATES.get(gate_id, ()):
            at.slider(key=key).set_value(float(value) if fid == "lr" else int(value))
            continue
        kind = field_kind(gate_id, fid, card)
        if kind == "single":
            at.radio(key=key).set_value(value)
        elif kind == "multi":
            at.multiselect(key=key).set_value(list(value))
        elif kind == "number":
            at.number_input(key=key).set_value(float(value))
        elif kind == "rows":
            for rid, v in value.items():
                at.selectbox(key=f"{key}__{rid}").set_value(v)
    at.run()
    if submit:
        at.button(key=f"{iid}__check").click().run()
    return at


def _live_journal(at: AppTest):
    try:
        return at.session_state["cc6_labbook_store"]
    except Exception:
        return None


def solve_stage(at: AppTest, iid: str, cfg: dict) -> None:
    mode, view = cfg.get("mode"), cfg.get("view")
    if (mode, view) == ("cue", "opener"):
        for d in (1, 3, 5, 7, 9):
            at.slider(key=f"{iid}__delay").set_value(d).run()
        return
    gid = G.GATE_VIEWS[(mode, view)]
    fill_gate(at, iid, gid, sheet(gid, _live_journal(at)))


def solve_current_stage(at: AppTest, mid: str) -> dict:
    idx = stage_index(at, mid)
    stage = load_mission("cognitive_computing", mid).stages[idx]
    if stage["type"] == "visualization":
        solve_stage(at, f"{mid}_{idx}", stage.get("config", {}))
    return stage


def play_mission(at: AppTest, mid: str, observe=None) -> list[dict]:
    """Play every stage of a mission through the real Mission Engine, pressing Next only when the engine enables it."""
    stages = load_mission("cognitive_computing", mid).stages
    played = []
    for idx, stage in enumerate(stages):
        assert stage_index(at, mid) == idx, (mid, idx, stage_index(at, mid))
        assert not at.exception, (mid, idx, [e.message for e in at.exception])
        if stage["type"] == "completion":
            played.append(stage)
            break
        if observe:
            observe(at, mid, idx, stage)
        solve_current_stage(at, mid)
        assert not at.exception, (mid, idx, [e.message for e in at.exception])
        click_next(at, mid)
        played.append(stage)
    return played
