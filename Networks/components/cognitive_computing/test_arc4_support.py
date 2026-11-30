"""Shared test support for Arc 4: answer sheets for every gate and a builder for a completed journal. Numeric answers that can be derived independently
(baseline, residuals, covariance, tanh, least-squares refits and their MSEs) come from the oracle `cc4_reference`; decision/ID answers that depend on the
engine's candidate search are read from the gate's own key (the search itself is verified against the oracle's re-implementation in test_arc4_models.py).
Named `test_arc4_support.py` so the Arc 0 hygiene scan treats it as test support."""

from __future__ import annotations

import copy

from components.cognitive_computing import cc4_gates as G
from components.cognitive_computing import cc4_journal as J
from components.cognitive_computing import cc4_reference as ref
from components.cognitive_computing import cc4_scenarios as S


def _auto(gid: str, card=None) -> dict:
    out = {}
    for f in G.gate_fields(G.GATES[gid], card):
        a = f.answer
        if f.kind == "number":
            out[f.id] = float(a)
        elif f.kind == "multi":
            out[f.id] = sorted(a)
        else:
            out[f.id] = sorted(a)[0] if isinstance(a, (set, frozenset)) else a
    return out


def _score(x: float) -> float:
    return float(ref.BETA0) + float(ref.BETA1) * x


def _canon_rows():
    x, t, train, val = ref.ref_dataset()
    return x, t, train, val


def independent() -> dict[str, dict]:
    """Oracle-derived answers (override the auto sheet)."""
    x, t, train, val = _canon_rows()
    res = lambda i: t[i] - _score(x[i])                                                           # noqa: E731
    k = G.K()
    h1 = k.sn[1]["model"]["hidden"]
    h2 = k.sn[2]["model"]["hidden"]
    e0, e1, e2 = ref.ref_evaluate([]), ref.ref_evaluate(h1), ref.ref_evaluate(h2)
    series = [ref.ref_evaluate(s["model"]["hidden"]) for s in k.sn]
    rises = next(i + 1 for i in range(len(series) - 1) if series[i + 1]["val_mse"] > series[i]["val_mse"])
    walk_pre = S.WALK_W * S.WALK_X + S.WALK_B
    mv, me = sum(S.FOUR_ROW_V) / 4, sum(S.FOUR_ROW_E) / 4
    mini_v, mini_e = (0.2, 0.8, 0.4, 0.6), (-0.3, 0.5, -0.1, 0.3)
    mvb, meb = sum(mini_v) / 4, sum(mini_e) / 4
    r06 = x.index(-0.4)
    sig1 = ref.ref_signals(h1, -0.4)
    c = k.win[1]
    pre = c["w"][0] * sig1[0] + c["w"][1] * sig1[1] + c["b"]
    alt = [S.ALT_BETA[0] + S.ALT_BETA[1] * x[i] for i in range(21)]
    regions = {"edge": (-1.0, -0.9), "wa": (-0.8, -0.5), "mid": (-0.3, 0.3), "wb": (0.4, 0.7)}
    means = {r: sum(res(i) for i in range(21) if lo - 1e-9 <= x[i] <= hi + 1e-9) / sum(1 for i in range(21) if lo - 1e-9 <= x[i] <= hi + 1e-9) for r, (lo, hi) in regions.items()}
    sq = [res(x.index(v)) ** 2 for v in (-0.6, 0.0, 0.4, 0.6)]
    cap_x, cap_t, ctr, cva = ref.ref_dataset("shifted")
    nz = ref.ref_evaluate([], "canonical", 10)
    return {
        "m1_split": {"n_train": len(train), "n_val": len(val), "pos_train": sum(t[i] for i in train)},
        "m1_line": {"score": _score(0.4), "cls": "0", "right": "wrong"},
        "m1_b0": {"sum_t": sum(t[i] for i in train), "n": len(train), "beta0": float(ref.BETA0)},
        "m1_b1": {"sum_xt": float(ref.SUM_XT), "sum_xx": float(ref.SUM_XX), "beta1": float(ref.BETA1), "sign": "down"},
        "m1_resid": {"e": res(x.index(-0.6)), "in": "pos", "out": "neg"},
        "m2_worked": {"score": _score(-0.6), "e": res(x.index(-0.6)), "sign": "pos"},
        "m2_squares": {"sq_a": sq[0], "sq_b": sq[1], "mse": sum(sq) / 4},
        "m2_metrics": {"train": float(ref.BASELINE_TRAIN_MSE), "val": float(ref.BASELINE_VAL_MSE)},
        "m2_region": {"region": max(means, key=means.get)},
        "m2_altered": {"alt": sum((t[i] - alt[i]) ** 2 for i in train) / 11, "delta": sum((t[i] - alt[i]) ** 2 for i in train) / 11 - float(ref.BASELINE_TRAIN_MSE)},
        "m3_tanh": {"contrib": S.WALK_W * S.WALK_X, "pre": walk_pre, "v": ref.ref_tanh(walk_pre)},
        "m3_means": {"vbar": mvb, "ebar": meb, "sum": sum((a - mvb) * (b - meb) for a, b in zip(mini_v, mini_e))},
        "m3_four": {"vbar": mv, "p1": (S.FOUR_ROW_V[0] - mv) * (S.FOUR_ROW_E[0] - me), "sum": ref.FOUR_ROW_SCORE, "score": ref.FOUR_ROW_SCORE},
        "m3_compare": {"rev": ref.ref_cov([-v for v in S.FOUR_ROW_V], S.FOUR_ROW_E), "const": ref.ref_cov([0.3] * 4, S.FOUR_ROW_E)},
        "m3_limit": {"scaled": ref.ref_cov([10 * v for v in S.FOUR_ROW_V], S.FOUR_ROW_E)},
        "m4_refit": {"coef": e1["beta"][2]},
        "m4_train": {"before": e0["train_mse"], "after": e1["train_mse"], "gain": e0["train_mse"] - e1["train_mse"]},
        "m4_val": {"first": e1["val_mse"] - e0["val_mse"], "next": e2["val_mse"] - e1["val_mse"]},
        "m5_calc": {"h1": sig1[1], "cx": c["w"][0] * sig1[0], "ch": c["w"][1] * sig1[1], "pre": pre, "v": ref.ref_tanh(pre)},
        "m5_matrix": {"entry": ref.ref_signals(h2, -0.4)[2]},
        "m5_replay": {"rise": rises},
        "m6_compare": {"base": series[0]["val_mse"], "best": min(range(len(series)), key=lambda i: (round(series[i]["val_mse"], 12), i))},
        "m6_gap": {"tr": series[6]["train_mse"], "va": series[6]["val_mse"]},
        "m7_noise": {"b0": nz["beta"][0]},
        "m8_baseline": {"b1": ref.ref_evaluate([], "shifted")["beta"][1], "val": ref.ref_evaluate([], "shifted")["val_mse"]},
    }


def sheet(gid: str, card=None) -> dict:
    s = _auto(gid, card)
    s.update(independent().get(gid, {}))
    if gid == "m7_repair":
        s = {"max_units": 3, "patience": 3, "error_target": 0.0}
    elif gid == "m8_config":
        s = {"max_units": 3, "patience": 2, "error_target": 0.02, "why": "val"}
    elif gid == "m8_justify":
        r = G.cap_for(card)
        s = {"decision": "stop_best", "snap": str(r["best_index"]), "basis": "val"}
    elif gid == "m8_commit":
        s = {"review": ["data", "search", "model", "limits"], "stored": "recompute"}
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


# =============================================================================== AppTest drivers ====================================================================
from streamlit.testing.v1 import AppTest                                                                  # noqa: E402

from components.cognitive_computing.aster_testkit import (  # noqa: E402,F401  (re-exported for the tests)
    SHARED_BACKEND, click_next, goto, new_component, new_mission, next_is_disabled, stage_index)
from core.mission_loader import load_mission                                                            # noqa: E402

GATE_VIEWS = {
    ("bench", "predict"): "m1_predict", ("bench", "reveal"): "m1_split", ("bench", "baseline"): "m1_line", ("bench", "beta0"): "m1_b0", ("bench", "beta1"): "m1_b1",
    ("bench", "residuals"): "m1_resid", ("bench", "capacity"): "m1_capacity",
    ("residual", "predict"): "m2_predict", ("residual", "define"): "m2_define", ("residual", "worked"): "m2_worked", ("residual", "squares"): "m2_squares",
    ("residual", "metrics"): "m2_metrics", ("residual", "region"): "m2_region", ("residual", "altered"): "m2_altered", ("residual", "reasoning"): "m2_reasoning",
    ("audition", "pool"): "m3_pool", ("audition", "tanh"): "m3_tanh", ("audition", "means"): "m3_means", ("audition", "four_row"): "m3_four", ("audition", "compare"): "m3_compare",
    ("audition", "run"): "m3_audition", ("audition", "rank"): "m3_rank", ("audition", "limit"): "m3_limit",
    ("install", "inspect"): "m4_inspect", ("install", "roles"): "m4_roles", ("install", "install"): "m4_install", ("install", "refit"): "m4_refit", ("install", "train"): "m4_train",
    ("install", "val"): "m4_val", ("install", "frozen"): "m4_frozen", ("install", "explain"): "m4_explain",
    ("cascade", "signals"): "m5_signals", ("cascade", "calc"): "m5_calc", ("cascade", "audition"): "m5_aud2", ("cascade", "install"): "m5_inst2", ("cascade", "matrix"): "m5_matrix",
    ("cascade", "diff"): "m5_diff", ("cascade", "replay"): "m5_replay", ("cascade", "compare"): "m5_cascade",
    ("stopping", "compare"): "m6_compare", ("stopping", "settings"): "m6_settings", ("stopping", "patience"): "m6_patience", ("stopping", "gap"): "m6_gap",
    ("stopping", "complexity"): "m6_complexity", ("stopping", "rerun"): "m6_rerun", ("stopping", "select"): "m6_select", ("stopping", "claim"): "m6_claim",
    ("failure", "constant"): "m7_constant", ("failure", "duplicate"): "m7_duplicate", ("failure", "gains"): "m7_gains", ("failure", "frozen"): "m7_frozen", ("failure", "noise"): "m7_noise",
    ("failure", "stopping"): "m7_stopping", ("failure", "repair"): "m7_repair", ("failure", "limits"): "m7_limits",
    ("capstone", "request"): "m8_request", ("capstone", "config"): "m8_config", ("capstone", "baseline"): "m8_baseline", ("capstone", "growth"): "m8_growth",
    ("capstone", "compare"): "m8_compare", ("capstone", "limit"): "m8_limit", ("capstone", "justify"): "m8_justify", ("capstone", "commit"): "m8_commit"}
SLIDER_GATES = {"m7_repair": ("max_units", "patience", "error_target"), "m8_config": ("max_units", "patience", "error_target")}
PRE_ACTIONS = {("audition", "run"): ("run",), ("install", "install"): ("do",), ("install", "frozen"): ("try", "clone"), ("cascade", "audition"): ("go",), ("cascade", "install"): ("do",)}


def field_kind(gate_id: str, fid: str) -> str:
    for f in G.gate_fields(G.GATES[gate_id], None):
        if f.id == fid:
            return f.kind
    raise KeyError((gate_id, fid))


def fill_gate(at: AppTest, iid: str, gate_id: str, answers: dict, submit: bool = True) -> AppTest:
    for fid, value in answers.items():
        key = f"{iid}__{fid}"
        if fid in SLIDER_GATES.get(gate_id, ()):
            at.slider(key=key).set_value(float(value) if fid == "error_target" else int(value))
            continue
        kind = field_kind(gate_id, fid)
        if kind == "single":
            at.radio(key=key).set_value(value)
        elif kind == "multi":
            at.multiselect(key=key).set_value(list(value))
        elif kind == "number":
            at.number_input(key=key).set_value(float(value))
    at.run()
    if submit:
        at.button(key=f"{iid}__check").click().run()
    return at


def solve_stage(at: AppTest, iid: str, cfg: dict, jr: dict | None = None) -> None:
    mode, view = cfg.get("mode"), cfg.get("view")
    if (mode, view) == ("bench", "opener"):
        for i in ("r00", "r04", "r08", "r12", "r16", "r20"):
            at.select_slider(key=f"{iid}__row").set_value(i).run()
        return
    gid = GATE_VIEWS[(mode, view)]
    for b in PRE_ACTIONS.get((mode, view), ()):
        if b in ("try", "clone"):
            at.button(key=f"{iid}__{b}").click().run()
        else:
            at.button(key=f"{iid}__{b}").click().run()
    if gid == "m3_rank":                                              # a prediction first (it reveals the ranking), then the gate
        pass
    card = jr if jr is not None else _live_journal(at)
    fill_gate(at, iid, gid, sheet(gid, card))


def _live_journal(at: AppTest):
    try:
        return at.session_state["cc4_journal_store"]
    except Exception:
        return None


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
