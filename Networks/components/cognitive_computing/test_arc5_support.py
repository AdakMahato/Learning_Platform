"""Shared test support for Arc 5: answer sheets for every gate, a builder for a completed labbook, and AppTest drivers that perform the genuine interaction each stage asks for.
Numeric answers that can be derived independently (worked update, residuals, tanh derivative, backprop gradients, the contraction factor, clipping) come from the oracle `cc5_reference`;
choice/ID answers that depend on the engine's own runs are read from the gate's key (those runs are verified against the oracle's plain-loop trainer in test_arc5_models.py).
Named `test_arc5_support.py` so the Arc 0 hygiene scan treats it as test support (AppTest drivers need `.run()`)."""

from __future__ import annotations

import copy
import math

from streamlit.testing.v1 import AppTest

from components.cognitive_computing import cc5_gates as G
from components.cognitive_computing import cc5_journal as J
from components.cognitive_computing import cc5_reference as ref
from components.cognitive_computing import cc5_scenarios as S
from components.cognitive_computing.aster_testkit import SHARED_BACKEND, click_next, goto, new_component, new_mission, next_is_disabled, stage_index   # noqa: F401  (re-exported for the tests)
from core.mission_loader import load_mission

SLIDER_GATES = {"m8_model": ("width",), "m8_rate": ("lr",), "m8_run": ("epochs",)}
CAPSTONE = {"m8_model": {"width": 4}, "m8_rate": {"lr": 0.1}, "m8_run": {"epochs": 120}}


def register() -> None:
    """Make the Arc 5 labs resolvable by the registry in a test process before the shared registry carries them (idempotent; a no-op once the registry already maps them)."""
    from components import visualization_registry as reg
    from components.cognitive_computing import cc5_chain_lab, cc5_error_lab, cc5_repair_lab, cc5_trail_lab
    for name, mod in (("cc5_error_lab", cc5_error_lab), ("cc5_chain_lab", cc5_chain_lab), ("cc5_trail_lab", cc5_trail_lab), ("cc5_repair_lab", cc5_repair_lab)):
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


def independent() -> dict[str, dict]:
    """Oracle-derived numeric answers (they override the auto sheet and verify the gate keys independently)."""
    w = ref.ref_worked()
    fx = S.BP
    b = ref.ref_backprop_fixture(fx["x"], fx["t"], fx["W"], fx["bh"], fx["V"], fx["c"])
    fx2 = S.BP2
    b2 = ref.ref_backprop_fixture(fx2["x"], fx2["t"], fx2["W"], fx2["bh"], fx2["V"], fx2["c"])
    xs = [x for x, _t in ref.ref_rows()]
    ts = [t for _x, t in ref.ref_rows()]
    xtr, ttr = [xs[i] for i in ref.REF_TRAIN], [ts[i] for i in ref.REF_TRAIN]
    pred = lambda x: 0.4 + 0.2 * x                                                                           # noqa: E731
    e = lambda i: pred(xs[i]) - ts[i]                                                                         # noqa: E731
    gw, gb = ref.ref_linear_gradient(0.6, 0.9, xtr, ttr)
    mom = ref.ref_momentum(0.8, -0.5, 0.05, 0.9, 2, xtr, ttr)
    g0 = ref.ref_linear_gradient(0.8, -0.5, xtr, ttr)
    g1 = ref.ref_linear_gradient(mom[1][0], mom[1][1], xtr, ttr)
    clip, norm = ref.ref_clip([3.0, 4.0], 2.0)
    wf = float(w["w2"])
    return {
        "m1_residual": {"yhat": pred(xs[2]), "e": e(2), "e_flip": -e(2)},
        "m1_rowloss": {"loss_r0": 0.5 * e(0) ** 2, "mean3": sum(0.5 * e(i) ** 2 for i in (0, 4, 8)) / 3},
        "m1_halfsq": {"e": 0.4, "loss": 0.5 * 0.4 ** 2},
        "m2_deriv": {"d": 0.5, "d_at_target": 0.0},
        "m2_sign": {"g_hi": ref.ref_linear_gradient(0.9, 0.5, xtr, ttr)[0], "g_lo": ref.ref_linear_gradient(-0.3, 0.5, xtr, ttr)[0]},
        "m2_gradmap": {"gw": gw, "gb": gb},
        "m3_graph": {"z": b["z"], "h": b["h"], "yhat": b["yhat"]},
        "m3_path": {"dy_dz": fx["V"] * b["tanh_prime"]},
        "m3_outdelta": {"dL_dy": b["e"], "dL_dc": b["d_c"]},
        "m3_hidden": {"h": b["h"], "yhat": b["yhat"], "dL_dW": b["d_W"]},
        "m3_checkpoint": {"f1": b["e"], "f2": fx["V"], "f3": b["tanh_prime"], "f4": fx["x"], "total": b["d_W"]},
        "m3_activation": {"tanh_z": 1 - math.tanh(2.5) ** 2, "sig_z": math.exp(-1.5) / (1 + math.exp(-1.5)) ** 2},
        "m4_worked": {"yhat": float(w["yhat"]), "e": float(w["e"]), "loss": float(w["loss"]), "d_w": float(w["dw"]), "d_b": float(w["db"]), "w2": wf, "b2": float(w["b2"]), "yhat2": float(w["yhat2"]), "loss2": float(w["loss2"])},
        "m4_tiny": {"factor": ref.ref_contraction(0.01), "e6": ref.ref_error_after(6, 0.01)},
        "m4_large": {"factor": ref.ref_contraction(0.8), "e3": ref.ref_error_after(3, 0.8), "eta_crit": 0.4},
        "m4_surface": {"gw": g0[0], "gb": g0[1], "w1": 0.8 - 0.2 * g0[0], "b1": -0.5 - 0.2 * g0[1]},
        "m4_momentum": {"v1w": mom[1][0] - 0.8, "v2w": mom[2][0] - mom[1][0]},
        "m4_clip": {"norm": norm, "cx": clip[0], "cy": clip[1]},
        "m5_hidden": {"z": b2["z"], "h": b2["h"], "yhat": b2["yhat"]},
        "m5_outdelta": {"d_yhat": b2["e"], "d_V": b2["d_V"], "d_c": b2["d_c"]},
        "m5_hiddendelta": {"d_h": b2["d_h"], "prime": b2["tanh_prime"], "delta": b2["delta"]},
        "m5_gradV": {"d_V": b2["d_V"]},
        "m5_gradW": {"d_W": b2["d_W"], "d_b": b2["d_bh"]},
        "m3_shared": {"p1": 2.0, "p2": -0.5, "total": ref.ref_shared_node()["ds_du"]},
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
        return at.session_state["cc5_labbook_store"]
    except Exception:
        return None


def solve_stage(at: AppTest, iid: str, cfg: dict) -> None:
    mode, view = cfg.get("mode"), cfg.get("view")
    if (mode, view) == ("error", "opener"):
        for rid in ("r0", "r2", "r4", "r6", "r8"):
            at.select_slider(key=f"{iid}__row").set_value(rid).run()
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
