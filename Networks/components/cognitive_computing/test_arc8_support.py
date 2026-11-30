"""Shared test support for Arc 8: answer sheets for every gate, a builder for a completed labbook, and AppTest drivers that perform the genuine interaction each stage asks for.
Numeric answers that can be derived independently (the worked Euler trace, matrix entries, basis values, a hand-built reconstruction, MAEs from a plain-loop scoring protocol, operation counts,
the instability step) come from the oracle `cc8_reference`; choice/ID answers and the seeded-noise cases are read from the gate's key (the noise stream is numpy-seeded, so it has no pure-Python
twin; it is verified by dedicated model tests). Named `test_arc8_support.py` so the Arc 0 hygiene scan treats it as test support (AppTest drivers need `.run()`)."""

from __future__ import annotations

import copy
import math
from functools import lru_cache

import numpy as np
from streamlit.testing.v1 import AppTest

from components.cognitive_computing import cc8_gates as G
from components.cognitive_computing import cc8_journal as J
from components.cognitive_computing import cc8_reference as ref
from components.cognitive_computing import cc8_scenarios as S
from components.cognitive_computing.aster_testkit import SHARED_BACKEND, click_next, goto, new_component, new_mission, next_is_disabled, stage_index   # noqa: F401  (re-exported for the tests)
from core.mission_loader import load_mission

SELECT_SLIDERS = {"m8_params": ("theta", "dt")}
SLIDERS = {"m8_dimension": ("d",)}
CAPSTONE = {"m8_hypothesis": {"bench": "mixed", "claim": "small"}, "m8_params": {"theta": 1.0, "dt": 0.01}, "m8_dimension": {"d": 4}}
LABS = ("cc8_window_lab", "cc8_basis_lab", "cc8_replay_lab", "cc8_stress_lab")


def register() -> None:
    """Make the Arc 8 labs resolvable by the registry in a test process before the shared registry carries them (idempotent; a no-op once the registry already maps them)."""
    from components import visualization_registry as reg
    from components.cognitive_computing import cc8_basis_lab, cc8_replay_lab, cc8_stress_lab, cc8_window_lab
    for name, mod in (("cc8_window_lab", cc8_window_lab), ("cc8_basis_lab", cc8_basis_lab), ("cc8_replay_lab", cc8_replay_lab), ("cc8_stress_lab", cc8_stress_lab)):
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


# --- independent helpers built only from the oracle -----------------------------------------------------------------------------------------------------------
def ref_state(sig: str, theta: float, dt: float, d: int, t: float) -> list[float]:
    n = round(t / dt)
    return [float(x) for x in ref.ref_states([ref.ref_signal(sig, (k + 1) * dt) for k in range(n)], theta, dt, d)[-1]]


def ref_lag_mae(sig: str, theta: float, dt: float, d: int) -> list[float]:
    """The MAE at every look-back on the 0.05 s grid, from plain loops."""
    n = round(5.0 / dt)
    st = ref.ref_states([ref.ref_signal(sig, (k + 1) * dt) for k in range(n)], theta, dt, d)
    lags = round(theta / 0.05) + 1
    acc = [[] for _ in range(lags)]
    j = 0
    while theta + j * 0.05 <= 5.0 + 1e-9:
        t = theta + j * 0.05
        m = st[round(t / dt) - 1]
        for l in range(lags):
            acc[l].append(abs(ref.ref_reconstruct(m, l * 0.05 / theta) - ref.ref_signal(sig, t - l * 0.05)))
        j += 1
    return [sum(a) / len(a) for a in acc]


def ref_mae(sig, theta, dt, d) -> float:
    return ref.ref_experiment_mae(sig, theta, dt, d)[0]


def ref_gap_mae(policy: str) -> float:
    dt = 0.05
    inj, last, miss = [], 0.0, []
    for k in range(round(5.0 / dt)):
        t = (k + 1) * dt
        gap = 2.5 - 1e-9 <= t < 3.0 - 1e-9
        miss.append(gap)
        v = ref.ref_signal("two_tone", t)
        inj.append((last if policy == "hold" else 0.0) if gap else v)
        last = v if not gap else last
    st = ref.ref_states(inj, 1.0, dt, 4)
    errs = []
    j = 0
    while 1.0 + j * 0.05 <= 5.0 + 1e-9:
        t = 1.0 + j * 0.05
        m = st[round(t / dt) - 1]
        for l in range(21):
            kk = round(t / dt) - l
            if policy == "mask" and miss[kk - 1]:
                continue
            errs.append(abs(ref.ref_reconstruct(m, l * 0.05) - ref.ref_signal("two_tone", t - l * 0.05)))
        j += 1
    return sum(errs) / len(errs)


def ref_first_exceed(d: int, rho: float, bound: float = 1e3, steps: int = 80) -> int | None:
    m = [0.0] * d
    for k in range(1, steps + 1):
        m = ref.ref_step(m, rho, 1.0, d)
        if max(abs(x) for x in m) > bound:
            return k
    return None


@lru_cache(maxsize=1)
def independent() -> dict[str, dict]:
    """Oracle-derived numeric answers (they override the auto sheet and verify the gate keys independently)."""
    f = float
    w = [x[0] for x in ref.ref_states([1.0] * 3, "1.0", "0.05", 1)]
    u2 = ref.ref_reconstruct([0.5, 0.2], 0.0)
    a2, b2 = ref.ref_a(2), ref.ref_b(2)
    m2 = [0.5, 0.2]
    am = [sum(a2[i][j] * m2[j] for j in range(2)) for i in range(2)]
    bu = [x * 0.8 for x in b2]
    step = ref.ref_step(m2, 0.05, 0.8, 2)
    seq = ref.ref_states(list(S.FIX["seq"]), 1.0, 0.05, 2)
    s3 = ref_state("two_tone", 1.0, 0.01, 3, 3.0)
    s2 = ref_state("two_tone", 1.0, 0.01, 2, 3.0)
    s1 = ref_state("two_tone", 1.0, 0.01, 1, 3.0)
    p25 = [f(ref.ref_legendre(i, 0.25)) for i in range(3)]
    lag4 = ref_lag_mae("two_tone", 1.0, 0.01, 4)
    thirds = {"near": [], "mid": [], "edge": []}
    n = len(lag4)
    for li, x in enumerate(lag4):
        thirds[("near", "mid", "edge")[min(2, li * 3 // n)]].append(x)
    dim = {d: ref_mae("two_tone", 1.0, 0.01, d) for d in range(1, 7)}
    cells = {d: ref_pulse_est(d) for d in (2, 6)}
    mixed4 = ref_mae("mixed", 1.0, 0.01, 4)
    out = {
        "m1_theta": {"oldest": 1.5}, "m1_rate": {"hz": 25.0, "n": 60.0}, "m1_buffer": {"n_buf": 21.0}, "m1_budget": {"n": 41.0, "ratio": 41 / 6},
        "m2_units": {"rho_ms": 0.05}, "m2_ratio": {"a": 0.025, "b": 0.1}, "m2_update": {"rho": 0.05, "drive": 1.0, "m1": f(w[0])}, "m2_carry": {"m2": f(w[1]), "m3": f(w[2])},
        "m2_matched": {"a": f(ref.ref_states([1.0] * 4, "1.0", "0.05", 1)[-1][0]), "b": f(ref.ref_states([1.0] * 8, "1.0", "0.025", 1)[-1][0])}, "m2_notstate": {"u0": u2},
        "m3_zoo": {"p1": f(ref.ref_legendre(1, 0.25)), "p2": f(ref.ref_legendre(2, 0.25))}, "m3_normalize": {"r_a": 0.25, "r_b": 1.5},
        "m3_constant": {"m0": ref_state_const(2)[0], "m1": ref_state_const(2)[1]}, "m3_linear": {"p1": f(ref.ref_legendre(1, 0.75)), "zero": 0.5}, "m3_quadratic": {"half": f(ref.ref_legendre(2, 0.5)), "ends": f(ref.ref_legendre(2, 0))},
        "m3_dimension": {"ops6": f(ref.ref_ops(6, 1)), "ops3": f(ref.ref_ops(3, 1))}, "m3_audit": {"exp": f(ref.ref_legendre(3, 0.3))},
        "m4_build": {"a20": f(ref.ref_a(3)[2][0]), "a02": f(ref.ref_a(3)[0][2]), "b2": f(ref.ref_b(3)[2])}, "m4_sign": {"a12": f(ref.ref_a(3)[1][2]), "a21": f(ref.ref_a(3)[2][1]), "a11": f(ref.ref_a(3)[1][1])},
        "m4_amul": {"c0": am[0], "c1": am[1]}, "m4_bu": {"bu0": bu[0], "bu1": bu[1], "s0": am[0] + bu[0], "s1": am[1] + bu[1]}, "m4_euler": {"m0": step[0], "m1": step[1]},
        "m4_guard": {"ind": math.sqrt((1 - 2 * 0.05) ** 2 + 2 * 0.05 ** 2)}, "m4_replay": {"m0": f(seq[3][0]), "m1": f(seq[3][1])},
        "m5_rule": {"c0": s3[0] * p25[0], "c1": s3[1] * p25[1], "c2": s3[2] * p25[2], "total": sum(a * b for a, b in zip(p25, s3))},
        "m5_onemode": {"err": abs(s1[0] - ref.ref_signal("two_tone", 2.5))}, "m5_twomode": {"c1": f(ref.ref_legendre(1, 0.25)) * s2[1], "est2": s2[0] + f(ref.ref_legendre(1, 0.25)) * s2[1]},
        "m5_scan": {"rec": ref.ref_reconstruct(s3, 0.5)}, "m5_errlag": {"e0": lag4[0], "e1": lag4[-1]}, "m5_buffer": {"state_err": ref_mae("two_tone", 1.0, 0.01, 4), "buf_err": 0.0},
        "m6_dimension": {"e2": dim[2], "e6": dim[6]}, "m6_window": {"e1": ref_mae("two_tone", 1.0, 0.01, 4), "e2": ref_mae("two_tone", 2.0, 0.01, 4)},
        "m6_step": {"coarse": ref_mae("two_tone", 1.0, 0.05, 4), "fine": ref_mae("two_tone", 1.0, 0.01, 4)}, "m6_detail": {"est2": cells[2], "est6": cells[6]},
        "m6_cost": {"updates": 500.0, "ops": f(ref.ref_ops(4, 500))}, "m6_task": {"d_trend": f(next(d for d in range(1, 7) if ref_mae("trend_wave", 1.0, 0.01, d) <= 0.06)), "d_pulse": f(next(d for d in range(1, 7) if ref_mae("pulse", 1.0, 0.01, d) <= 0.06))},
        "m7_missing": {"n_missing": 10.0, "hold": ref_gap_mae("hold"), "mask": ref_gap_mae("mask")}, "m7_oversized": {"first": f(ref_first_exceed(6, 0.2)), "ind": f(max(abs(1 + 0.2 * np.linalg.eigvals(np.array(ref.ref_a(6), float)))))},
        "m7_fewmodes": {"e2": abs(cells[2] - ref.ref_signal("pulse", 2.2)), "e6": abs(cells[6] - ref.ref_signal("pulse", 2.2))}, "m7_wrongwindow": {"r": 1.4, "lag_max": 1.0},
        "m7_recovery": {"before": ref_mae("pulse", 1.0, 0.01, 2), "after": ref_mae("pulse", 1.0, 0.01, 4)},
        "m8_baseline": {"state": mixed4, "leaky": ref_mae("mixed", 1.0, 0.01, 1), "buf": 101.0}, "m8_reconstruct": {"mae": mixed4}, "m8_defend": {"ratio": 101 / 4},
    }
    return out


def ref_pulse_est(d: int) -> float:
    return ref.ref_reconstruct(ref_state("pulse", 1.0, 0.01, d, 2.5), 0.3)


def ref_state_const(d: int) -> list[float]:
    return [float(x) for x in ref.ref_states([1.0] * 500, 1.0, 0.01, d)[-1]]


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
        if fid in SELECT_SLIDERS.get(gate_id, ()):
            at.select_slider(key=key).set_value(float(value))
            continue
        if fid in SLIDERS.get(gate_id, ()):
            at.slider(key=key).set_value(int(value))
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
        return at.session_state["cc8_labbook_store"]
    except Exception:
        return None


def solve_stage(at: AppTest, iid: str, cfg: dict) -> None:
    mode, view = cfg.get("mode"), cfg.get("view")
    if (mode, view) == ("window", "opener"):
        for th in (0.5, 1.5, 2.0, 3.0):
            at.slider(key=f"{iid}__w_theta").set_value(th).run()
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
