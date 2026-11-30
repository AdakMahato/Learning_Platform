"""Shared test support for Arc 7: answer sheets for every gate, a builder for a completed labbook, and AppTest drivers that perform the genuine interaction each stage asks for.
Numeric answers that can be derived independently (the worked trace, update arithmetic, spike steps, counts, rates, intervals, latencies, tuning counts, the decoder scores) come from the oracle
`cc7_reference` (exact rational arithmetic); choice/ID answers are read from the gate's key. Named `test_arc7_support.py` so the Arc 0 hygiene scan treats it as test support (AppTest drivers
need `.run()`)."""

from __future__ import annotations

import copy
import math

from streamlit.testing.v1 import AppTest

from components.cognitive_computing import cc7_gates as G
from components.cognitive_computing import cc7_journal as J
from components.cognitive_computing import cc7_reference as ref
from components.cognitive_computing import cc7_scenarios as S
from components.cognitive_computing.aster_testkit import SHARED_BACKEND, click_next, goto, new_component, new_mission, next_is_disabled, stage_index   # noqa: F401  (re-exported for the tests)
from core.mission_loader import load_mission

SLIDER_GATES = {"m7_sweep": ("lo", "hi", "n"), "m8_calibrate": ("isi_thr",)}
CAPSTONE = {"m7_sweep": {"lo": 0.0, "hi": 0.8, "n": 9}, "m8_raster": {"case": "3"}, "m8_calibrate": {"isi_thr": 13}}
LABS = ("cc7_membrane_lab", "cc7_event_lab", "cc7_code_lab", "cc7_decode_lab")


def register() -> None:
    """Make the Arc 7 labs resolvable by the registry in a test process before the shared registry carries them (idempotent; a no-op once the registry already maps them)."""
    from components import visualization_registry as reg
    from components.cognitive_computing import cc7_code_lab, cc7_decode_lab, cc7_event_lab, cc7_membrane_lab
    for name, mod in (("cc7_membrane_lab", cc7_membrane_lab), ("cc7_event_lab", cc7_event_lab), ("cc7_code_lab", cc7_code_lab), ("cc7_decode_lab", cc7_decode_lab)):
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


def _spk(current, alpha=0.9, th=0.6, R=0, reset=True):
    return ref.ref_lif(current, alpha, th, R, reset)[0]


def _case_spikes(family, spec, R=2, scale=1.0):
    cur = ref.ref_constant(spec["value"], 80, 5) if family == "sustained" else ref.ref_pulses(spec["onsets"])
    cur = [v * scale for v in cur]
    return _spk(cur, 0.9, 0.6, R)


def independent() -> dict[str, dict]:
    """Oracle-derived numeric answers (they override the auto sheet and verify the gate keys independently)."""
    one = lambda n: [1.0] * n                                                   # noqa: E731
    w = _spk(one(40))
    vol = ref.ref_lif(one(40), 0.9, 0.6)[1]
    pre = ref.ref_pre_reset(one(40), 0.9)
    nores = _spk(one(40), reset=False)
    tr2 = _spk(one(60), R=2)
    sp_l09 = _case_spikes("sustained", {"value": 0.9})
    sp_l10 = _case_spikes("sustained", {"value": 1.0})
    first = lambda cur, a, th: next((t for t, v in enumerate(ref.ref_pre_reset(cur, a), start=1) if v >= ref.Fraction(str(th))), 0)        # noqa: E731
    f = float
    sp_em = ref.ref_lif(one(20), 0.8, 0.7)
    t_em = sp_em[0][0]
    pre_em = ref.ref_pre_reset(one(20), 0.8)
    r3 = ref.ref_lif(one(30), 0.9, 0.6, 3)
    r2 = ref.ref_lif(one(40), 0.9, 0.6, 2)
    pulse_sp = lambda gap, R: _spk(ref.ref_pulses((5, 5 + gap)), 0.9, 0.6, R)                                                               # noqa: E731
    bug = G.M.lif_run_double_counter(one(60), G.M.LIFConfig(refractory=4))["spikes"]
    near = _case_spikes("near", {"onsets": (5, 11)})
    far = _case_spikes("far", {"onsets": (5, 25)})
    s2 = ref.ref_lif([0.55] * 40, 0.9, 0.6)
    rate_cur = lambda i: len(_spk([i] * 100, 0.9, 0.6, 3)) / 100                                                                           # noqa: E731
    cal = S.CASES["calibration"]
    held = S.CASES["heldout"]
    cnt = lambda fam, sp: len(_case_spikes(fam, sp))                                                                                       # noqa: E731
    lat = lambda fam, sp: (lambda s: s[0] - 5 if s else None)(_case_spikes(fam, sp))                                                       # noqa: E731
    jit = []
    for k in range(-2, 3):
        cur = ref.ref_pulses((5, 11))
        cur = ([0] * k + cur)[:len(cur)] if k >= 0 else cur[-k:] + [0] * (-k)
        jit.append(_spk(cur, 0.9, 0.6, 2))
    out = {
        "m1_threshold": {"first_a": f(first([0.8] * 40, 0.9, 0.7))},
        "m1_nocross": {"vmax": f(max(ref.ref_pre_reset([0.5] * 60, 0.9)))},
        "m1_marker": {"first": f(w[0]), "v_cross": f(pre[w[0] - 1])},
        "m1_reset": {"v_after": f(vol[w[0] - 1]), "v_next_reset": f(vol[w[0]]), "v_next_none": f(ref.ref_pre_reset(one(40), 0.9)[w[0]])},
        "m2_leak": {"alpha_a": ref.ref_alpha(10, 1), "alpha_b": ref.ref_alpha(5, 1)},
        "m2_update": {"v1": f(pre[0]), "keep": 0.8 * 0.3, "inject": 0.2 * 0.5, "v_mid": 0.8 * 0.3 + 0.2 * 0.5},
        "m2_carry": {"v2": f(pre[1]), "v3": f(pre[2])},
        "m2_steady": {"ss": 0.7, "v10": f(ref.ref_closed_form(0.9, 0.7, 10)), "first": f(first([0.7] * 80, 0.9, 0.6))},
        "m2_tau": {"t_fast": f(first(one(80), 0.8, 0.6)), "t_slow": f(first(one(80), 0.95, 0.6))},
        "m2_sampling": {"t1": f(first(one(80), ref.ref_alpha(10, 1), 0.6) * 1), "t3": f(first(one(80), ref.ref_alpha(10, 3), 0.6) * 3)},
        "m3_first": {"first_a": f(first(one(80), 0.9, 0.5)), "first_b": f(first(one(80), 0.9, 0.8))},
        "m3_emit": {"t": f(t_em), "v_pre": f(pre_em[t_em - 1]), "v_post": f(sp_em[1][t_em - 1])},
        "m3_resume": {"v1": f(sp_em[1][t_em]), "v2": f(sp_em[1][t_em + 1])},
        "m3_edge": {"step": f(ref.ref_lif([1] * 3, 0.5, 0.5)[0][0])},
        "m3_nospike": {"n": f(len(s2[0])), "vmax": f(max(ref.ref_pre_reset([0.55] * 40, 0.9)))},
        "m3_multi": {"n": f(len(w)), "final": f(w[-1])},
        "m3_count": {"n": f(ref.ref_count(w, 9, 27)), "T": 19.0, "rate": f(ref.ref_rate(w, 9, 27))},
        "m3_audit": {"n_bug": f(len(nores))},
        "m4_counter": {"c10": f(r3[2][9]), "c12": f(r3[2][11]), "first_int": f(w[0] + 3 + 1)},
        "m4_compare": {"n_r2": f(len(_spk(one(60), R=2))), "n_r4": f(len(_spk(one(60), R=4)))},
        "m4_indep": {"n_on3": f(len(_spk(one(40), R=3))), "n_off3": f(len(_spk(one(40), R=3, reset=False)))},
        "m4_paired": {"step_g6": f(pulse_sp(6, 3)[1])},
        "m4_recover": {"first": f(r2[0][0] + 2 + 1), "v_first": f(r2[1][r2[0][0] + 2]), "next_spike": f(r2[0][1])},
        "m4_broken": {"isi_bug": f(bug[1] - bug[0])},
        "m5_count": {"n_a": f(ref.ref_count(tr2, 10, 45)), "n_b": f(ref.ref_count(tr2, 20, 42))},
        "m5_window": {"r_first": f(ref.ref_rate(tr2, 1, 30)), "r_second": f(ref.ref_rate(tr2, 31, 60))},
        "m5_pattern": {"n_near": f(len(near)), "n_far": f(len(far))},
        "m5_sweep": {"rate_a": rate_cur(0.8), "rate_b": rate_cur(1.5)},
        "m5_decode": {"cal_acc": sum(1 for fam, sp in cal if (cnt(fam, sp) >= 4) == (fam == "sustained")) / len(cal),
                      "held_tp": f(sum(1 for fam, sp in held if fam == "sustained" and cnt(fam, sp) >= 4)), "held_fp": f(sum(1 for fam, sp in held if fam != "sustained" and cnt(fam, sp) >= 4))},
        "m6_latency": {"lat_a": f(sp_l09[0] - 5), "lat_b": f(sp_l10[0] - 5)},
        "m6_isi": {"isi_first": f(ref.ref_isis(sp_l09)[0]), "n_isi": f(len(ref.ref_isis(sp_l09)))},
        "m6_paired": {"gap6": f(ref.ref_isis(pulse_sp(6, 2))[0]), "gap4": f(ref.ref_isis(pulse_sp(4, 2))[0])},
        "m6_jitter": {"spread": f(max(s[0] for s in jit) - min(s[0] for s in jit)), "isi_spread": f(max(s[1] - s[0] for s in jit) - min(s[1] - s[0] for s in jit))},
        "m6_decoder": {"cal_acc": sum(1 for fam, sp in cal if ((lat(fam, sp) is not None and lat(fam, sp) >= 5)) == (fam == "sustained")) / len(cal),
                       "held_acc": sum(1 for fam, sp in held if ((lat(fam, sp) is not None and lat(fam, sp) >= 5)) == (fam == "sustained")) / len(held)},
        "m7_nearest": {"dist_a": math.dist(G.QUERY_A, G.codebook()["near"])},
    }
    return out


def sheet(gid: str, card=None) -> dict:
    s = _auto(gid, card)
    s.update(independent().get(gid, {}))
    s.update(CAPSTONE.get(gid, {}))
    if gid == "m8_raster":
        fam, spec = S.CASES["heldout"][int(CAPSTONE["m8_raster"]["case"]) - 1]
        s["count"] = float(len(_case_spikes(fam, spec)))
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
            at.slider(key=key).set_value(float(value) if fid in ("lo", "hi") else int(value))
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
        return at.session_state["cc7_labbook_store"]
    except Exception:
        return None


def solve_stage(at: AppTest, iid: str, cfg: dict) -> None:
    mode, view = cfg.get("mode"), cfg.get("view")
    if (mode, view) == ("watch", "opener"):
        for i in (0.5, 0.7, 0.9, 1.1, 1.3):
            at.slider(key=f"{iid}__w_i").set_value(i).run()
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
