"""Arc 15 engine tests against the independent oracle (cc15_reference) and the design's hand-derived values, plus gate-key agreement."""

from __future__ import annotations

import math
import random

import numpy as np
import pytest

from components.cognitive_computing import cc15_model as M
from components.cognitive_computing import cc15_reference as R
from components.cognitive_computing.cc15_keys import KEYS


def K(gid, fid):
    return next(f for f in KEYS[gid]["fields"] if f["id"] == fid)["key"]


def test_stream_cleaning_windows_and_anomalies():
    raw = M.stream_raw()
    d, dropped = M.dedupe(raw)
    s, inv = M.sort_by_ts(d)
    assert (len(raw), len(d), [e[0] for e in dropped], M.inversions(raw), inv, M.inversions(s)) == (23, 20, ["e03", "e08", "e13"], 5, 1, 0)
    v, filled = M.fill_missing(s)
    vg, fg = M.fill_missing(s, max_jump=2.0)
    assert filled == [7, 16] and fg == [7] and v[16] == pytest.approx(3.9) and vg[16] is None and v[7] == pytest.approx(2.0)
    assert [round(x, 4) for x in M.tumbling(v, 5)] == [2.04, 2.02, 3.76, 3.14] and [round(x, 4) for x in M.tumbling(vg, 5)] == [2.04, 2.02, 3.76, 2.95]
    fl, zs = M.robust_flags(v)
    assert [i for i, f in enumerate(fl) if f] == [13, 14, 15] and [round(zs[i], 2) for i in (13, 14, 15)] == [54.63, 29.0, 16.41]
    assert all(zs[i] == pytest.approx(R.robust_z(v, i, 6), abs=1e-9) for i in range(6, 20))
    assert [i for i, f in enumerate(M.mean_sigma_flags(v)) if f] == [13]
    assert [[i for i, f in enumerate(M.robust_flags(v, w)[0]) if f] for w in (4, 8)] == [[13, 14, 16, 17], [13, 14, 15, 16]]
    mild = [2.0, 2.1, 1.9, 2.0, 2.2, 2.1, 2.3, 2.0]
    assert [[i for i, f in enumerate(M.robust_flags(mild, 6, t)[0]) if f] for t in (2.5, 3.5, 5.0)] == [[6], [], []]
    ramp = [round(2.0 + 0.05 * t, 4) for t in range(20)]
    assert not any(M.robust_flags(ramp)[0]) and round(M.robust_flags(ramp)[1][10], 3) == 1.574
    shifted = [x + 100 for x in v]
    assert M.robust_flags(shifted)[0] == fl                                    # z is shift-invariant
    with pytest.raises(ValueError):
        M.dedupe([("e", 1, float("nan"))])
    with pytest.raises(ValueError):
        M.dedupe([("e", -1, 1.0)])
    with pytest.raises(ValueError):
        M.dedupe([("e%d" % i, i, 1.0) for i in range(M.MAX_EVENTS + 1)])
    with pytest.raises(ValueError):
        M.robust_flags(v, 1)
    rng = random.Random(15)
    for _ in range(50):
        evs = [(f"x{rng.randint(0, 9)}", rng.randint(0, 20), rng.random()) for _ in range(30)]
        once, _ = M.dedupe(evs)
        assert M.dedupe(once)[0] == once and len({e[0] for e in once}) == len(once)
        assert M.inversions(M.sort_by_ts(once)[0]) == 0


def test_forecasting_baselines_and_leakage():
    S = M.SERIES
    got = {m: (round(M.forecast_mae(S, m, 28, 34), 4), round(M.forecast_mae(S, m, 34, 40), 4)) for m in ("naive", "ma3", "lin")}
    assert got == {"naive": (0.1821, 0.2037), "ma3": (0.3325, 0.3179), "lin": (0.2062, 0.2102)}
    assert {m: (round(M.six_step_mae(S, m, 27, 28, 34), 4), round(M.six_step_mae(S, m, 33, 34, 40), 4)) for m in ("naive", "lin")} == {"naive": (0.608, 0.6955), "lin": (0.2062, 0.2102)}
    a, b = M.ols_fit(list(range(28)), S[:28])
    assert (round(a, 4), round(b, 4)) == (20.0647, 0.0952)
    leak, honest = M.interpolation_leak(S)
    assert (round(leak, 4), round(honest, 4)) == (0.0747, 0.1813)
    poisoned = S[:34] + [1e6] * 6                                             # the honest forecasts of the validation segment never read the test segment
    assert M.forecast_mae(poisoned, "naive", 28, 34) == M.forecast_mae(S, "naive", 28, 34) and M.forecast_mae(poisoned, "lin", 28, 34) == M.forecast_mae(S, "lin", 28, 34)


def test_image_regions_against_union_find_and_scipy():
    for k, (lit, art) in {**M.TUNE, **M.UNSEEN}.items():
        img = M.make_image(lit, art)
        mine = M.components(img >= 128)
        assert sorted(sorted(c) for c in mine) == R.union_find_regions((img >= 128).tolist()), k
    nd = pytest.importorskip("scipy.ndimage")
    for k, (lit, art) in {**M.TUNE, **M.UNSEEN}.items():
        img = M.make_image(lit, art)
        assert len(M.components(img >= 128)) == nd.label(img >= 128)[1], k
    img1 = M.make_image({"A", "B"})
    assert [int((img1 >= t).sum()) for t in (60, 128, 200)] == [22, 18, 12] and (int(img1.min()), int(img1.max())) == (20, 210)
    reg = M.regions(img1)
    assert [(r["area"], r["centroid"], r["bbox"]) for r in reg] == [(9, (2.0, 2.0), (1, 1, 3, 3)), (9, (2.0, 9.0), (1, 8, 3, 10))] and M.lamp_states(img1) == {"A": "lit", "B": "lit", "C": "unlit"}
    assert M.image_confusion(M.UNSEEN)[:4] == (4, 0, 1, 7) and M.image_confusion(M.UNSEEN)[4] == [("I6", "A")]
    assert M.lamp_states(M.make_image({"A"}, M.UNSEEN["I6"][1]), min_area=3)["A"] == "lit"
    assert [r["area"] for r in M.regions(M.make_image({"B"}, M.UNSEEN["I5"][1]))] == [9, 1]
    with pytest.raises(ValueError):
        M.components(np.ones((65, 65), dtype=bool))


def test_audio_features_against_direct_dft_and_events():
    x = M.make_audio()
    fe = M.frame_features(x)
    assert len(fe) == 98 and M.spectrogram(x).shape == (98, 101)
    for i in (0, 12, 56, 70):
        frame = [float(v) for v in x[fe[i]["start"]:fe[i]["start"] + 200]]
        assert fe[i]["peak_bin"] == R.direct_dft_peak(frame) and fe[i]["rms"] == pytest.approx(R.rms(frame), abs=1e-9) and fe[i]["zc"] == R.zero_crossings(frame)
    assert (round(fe[12]["rms"], 4), fe[12]["zc"], fe[12]["peak_hz"]) == (0.5664, 50, 1000.0) and (round(fe[56]["rms"], 4), fe[56]["zc"], fe[56]["peak_hz"]) == (0.215, 149, 3000.0)
    assert (round(fe[0]["rms"], 5), fe[0]["zc"], fe[0]["peak_hz"]) == (0.03527, 2, 40.0)
    ev = M.detect_events(fe)
    assert [(e[0]["i"], e[-1]["i"]) for e in ev] == [(8, 19), (38, 49), (55, 57), (68, 79)] and [M.classify_event(e) for e in ev] == ["maintenance beep", "maintenance beep", "alarm tone", "maintenance beep"]
    assert len(M.detect_events(fe, 0.25)) == 3
    assert (8000 - 200) // 80 + 1 == 98
    with pytest.raises(ValueError):
        M.frame_features(np.zeros(20_000))
    with pytest.raises(ValueError):
        M.frame_features(np.zeros(800), size=123)
    bad = x.copy()
    bad[5] = np.nan
    with pytest.raises(ValueError):
        M.frame_features(bad)
    tone = np.sin(2 * math.pi * 1000 * np.arange(8000) / 8000) * 0.8                                    # RMS of a pure tone is A / sqrt(2); a tone on a bin centre peaks at f / 40
    f = M.frame_features(tone)[3]
    assert f["rms"] == pytest.approx(0.8 / math.sqrt(2), abs=1e-3) and f["peak_hz"] == 1000.0


def test_fusion_budget_and_pareto():
    assert [round(M.fuse(0.05, l)[1], 6) for l in ([4, 2.5, 3, 2], [4, 3, 2])] == [0.759494, 0.558140]
    assert round(M.fuse(0.05, [4, 2.5])[1], 4) == 0.3448 and round(M.fuse(0.05, [4])[1], 4) == 0.1739 and round(M.fuse(0.05, [])[1], 4) == 0.05
    assert round(M.fuse(0.05, [4, 0.5])[1], 4) == 0.0952
    drop = {d: round(M.fuse(0.05, [v for k, v in (("stream", 4.0), ("image", 3.0), ("audio", 2.0)) if k != d])[1], 4) for d in ("stream", "image", "audio")}
    assert drop == {"stream": 0.24, "image": 0.2963, "audio": 0.3871}
    for b in (0, 5, 7, 30, 40, 70, 100):
        eng = M.best_subset(b)
        assert (eng[2], eng[1]) == R.best_by_mask(b), b
    assert [M.best_subset(b)[1] for b in (30, 40, 70)] == [("stream", "audio"), ("stream", "image"), ("stream", "image", "audio")]
    front = M.pareto_front()
    assert len(front) == 8 and [(c, s) for c, g, s in front] == [(c, s) for c, g, s in R.pareto_by_mask()]
    assert [g for c, g, s in front] == sorted(g for c, g, s in front)             # along the front, gain increases with cost
    with pytest.raises(ValueError):
        M.fuse(1.0, [2.0])


def test_gate_keys_reproduce_the_engine():
    assert K("m2_audit", "events_out") == 20 and K("m3_flags", "flags") == [13.0, 14.0, 15.0] and K("m4_ma3", "test_mae") == pytest.approx(M.forecast_mae(M.SERIES, "ma3", 34, 40), abs=1e-3)
    assert K("m6_eval", "tp") == 4 and K("m7_frames", "frames") == 98 and K("m8_fuse", "p_ok") == pytest.approx(M.fuse(0.05, [4.0, 3.0, 2.0])[1], abs=1e-4)
