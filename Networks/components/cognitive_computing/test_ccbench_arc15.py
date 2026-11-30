"""Tests for the two Arc 15 lab-bench stages: spoken-digit analytics on real FSDD recordings (CC15-M7-B1) and measured inference latency (CC15-M8-B1).

Independent oracles: `ccbench_speech_reference` (plain-Python loops over the RIFF bytes; NumPy only for one FFT call that is itself cross-checked against a plain-Python DFT) and, for the latency lab, plain
arithmetic written in this file. Nothing here asserts a universal speed ordering or a host-specific timing: the latency tests check calculations, contracts and the shape of repeated measurements."""

from __future__ import annotations

import ast
import copy
import hashlib
import importlib.util
import io
import json
import math
import pathlib
import random
import shutil
import struct
import subprocess
import sys
import wave

import numpy as np
import pytest

from components.cognitive_computing import cc916_core as core
from components.cognitive_computing import ccbench_edge as E
from components.cognitive_computing import ccbench_prune as PR
from components.cognitive_computing import ccbench_quant as QT
from components.cognitive_computing import ccbench_speech as S
from components.cognitive_computing import ccbench_speech_reference as O
from components.cognitive_computing import test_ccbench_support as kit
from components.cognitive_computing.cclab_gates import MISSING, OK
from components.cognitive_computing.ccbench_arc import ARC
from components.cognitive_computing.ccbench_keys import KEYS
from core import progress_schema as ps
from core.mission_loader import load_mission
from core.stage_layout import layout_of

ROOT = pathlib.Path(__file__).resolve().parents[2]
PKG = ROOT / "components" / "cognitive_computing"
DATA = ROOT / "courses" / "cognitive_computing" / "data" / "fsdd"
SCRIPT = ROOT / "labs" / "edge_ai" / "latency_benchmark.py"
REFERENCE = ROOT / "labs" / "edge_ai" / "reference" / "latency_reference.json"
J, G = ARC.journal, ARC.gates
SPEECH_CFG = {"stage": "CC15-M7-B1", "view": "speech", "instance_id": "t_sp"}
EDGE_CFG = {"stage": "CC15-M8-B1", "view": "latency", "instance_id": "t_ed"}


@pytest.fixture(autouse=True)
def _fresh_storage():
    from components.cognitive_computing.aster_testkit import SHARED_BACKEND
    SHARED_BACKEND.reset()
    yield


def _clear_speech_caches() -> None:
    for fn in (S.manifest, S.load_clip, S._clip_features, S.matrix, S.fit_statistics, S._predict):
        fn.cache_clear()


@pytest.fixture
def data_copy(tmp_path, monkeypatch):
    """A private copy of the FSDD folder that a test may damage; the module's caches are cleared before and after."""
    dst = tmp_path / "fsdd"
    shutil.copytree(DATA, dst)
    monkeypatch.setattr(S, "DATA_DIR", dst)
    _clear_speech_caches()
    yield dst
    monkeypatch.undo()
    _clear_speech_caches()


def _text(at) -> str:
    parts = [m.value for m in at.markdown] + [c.value for c in at.caption] + [i.value for i in at.info] + [w.value for w in at.warning] + [s.value for s in at.success] + [e.value for e in at.error]
    parts += [f"{m.label} {m.value}" for m in at.metric]
    return "\n".join(parts)


def _wav_bytes(samples, rate=8000, channels=1, width=2) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(channels)
        w.setsampwidth(width)
        w.setframerate(rate)
        if width == 2:
            w.writeframes(struct.pack(f"<{len(samples)}h", *samples))
        else:
            w.writeframes(bytes(samples))
    return buf.getvalue()


# ================================================================================================================================================================
#                                                       SPEECH: data, provenance and integrity
# ================================================================================================================================================================
def test_the_manifest_records_provenance_licence_and_counts_and_every_file_matches_its_hash():
    m = json.loads((DATA / "MANIFEST.json").read_text(encoding="utf-8"))
    assert m["upstream_tag"] == "v1.0.10" and m["upstream_commit"] == "d6938f9bf1545aa66d8489fc9f1385a7abd64282" and m["retrieval_date"] == "2026-10-28"
    assert "CC BY-SA 4.0" in m["license"] and m["license_url"] == "https://creativecommons.org/licenses/by-sa/4.0/" and m["source_url"] == "https://github.com/Jakobovski/free-spoken-digit-dataset"
    assert m["counts"] == {"fit": 180, "validation": 60, "test": 60, "speaker_test": 90, "total": 390} and len(m["files"]) == 390 and "byte-identical" in m["modifications"]
    assert sum(1 for f in m["files"] if f["role"] != "speaker_test") == 300                                          # the development subset of the first batch is unchanged (same files, same hashes)
    names = [f["name"] for f in m["files"]]
    assert len(set(names)) == 390 and len({f["sha256"] for f in m["files"]}) == 390                                  # no duplicate file and no duplicate content
    on_disk = sorted(p.name for p in (DATA / "recordings").glob("*.wav"))
    assert on_disk == sorted(names)                                                                                 # nothing extra, nothing missing
    for f in m["files"]:
        assert hashlib.sha256((DATA / "recordings" / f["name"]).read_bytes()).hexdigest() == f["sha256"] == O.sha256_of(f["name"]), f["name"]
    assert hashlib.sha256((DATA / "README_upstream_v1.0.10.md").read_bytes()).hexdigest() == m["upstream_readme_sha256"]
    assert "Attribution-ShareAlike 4.0" in (DATA / "README_upstream_v1.0.10.md").read_text(encoding="utf-8")
    assert m["format"] == {"sample_rate_hz": 8000, "channels": 1, "sample_width_bytes": 2, "encoding": "PCM 16-bit little-endian"}


def test_the_attribution_file_names_the_source_the_licence_the_changes_and_the_share_alike_duty():
    t = (DATA / "ATTRIBUTION.md").read_text(encoding="utf-8")
    for needle in ("Free Spoken Digit Dataset", "Zohar Jackson", "https://github.com/Jakobovski/free-spoken-digit-dataset", "v1.0.10", "d6938f9bf1545aa66d8489fc9f1385a7abd64282", "2026-10-28",
                   "Creative Commons Attribution-ShareAlike 4.0 International", "https://creativecommons.org/licenses/by-sa/4.0/", "byte-identical", "Share-alike", "No endorsement", "never collects or uploads learner audio"):
        assert needle in t, needle
    assert "version-specific DOI was not verified" in t and "not general speech recognition" in t


def test_the_split_follows_the_upstream_index_convention_and_is_balanced_and_disjoint():
    m = S.manifest()
    roles = {r: {f["name"] for f in S.clips(r)} for r in S.ROLES}
    assert not (roles["fit"] & roles["validation"]) and not (roles["fit"] & roles["test"]) and not (roles["validation"] & roles["test"])
    assert all(0 <= f["index"] <= 4 for f in S.clips("test")) and all(5 <= f["index"] <= 9 for f in S.clips("validation")) and all(10 <= f["index"] <= 49 for f in S.clips("fit"))
    assert {f["index"] for f in S.clips("test")} == {0, 1} and {f["index"] for f in S.clips("validation")} == {5, 6} and {f["index"] for f in S.clips("fit")} == set(range(10, 16))
    for role, per in (("fit", 6), ("validation", 2), ("test", 2)):
        for d in S.DIGITS:
            for sp in m["speakers"]:
                assert sum(1 for f in S.clips(role) if f["digit"] == d and f["speaker"] == sp) == per
    assert "not a held-out-speaker" in m["upstream_split_convention"] or "not by speaker" in m["upstream_split_convention"]
    assert {f["speaker"] for f in S.clips("test")} == {f["speaker"] for f in S.clips("fit")}                         # stated limit: the voices repeat across the groups


def test_every_recording_is_valid_8khz_mono_16bit_pcm_with_finite_samples():
    for f in S.manifest()["files"]:
        x = S.load_clip(f["name"])
        assert x.dtype == np.float64 and len(x) == f["frames"] and np.all(np.isfinite(x)) and np.max(np.abs(x)) <= 1.0 and np.max(np.abs(x)) > 0.01, f["name"]
    raw = (DATA / "recordings" / "0_jackson_0.wav").read_bytes()
    assert raw[:4] == b"RIFF" and struct.unpack("<HHIIHH", raw[20:36]) == (1, 1, 8000, 16000, 2, 16)


def test_a_damaged_replaced_or_missing_recording_is_refused_with_its_name(data_copy):
    name = S.clips("fit")[0]["name"]
    path = data_copy / "recordings" / name
    b = bytearray(path.read_bytes())
    b[100] ^= 0x01
    path.write_bytes(bytes(b))
    _clear_speech_caches()
    with pytest.raises(S.SpeechDataError, match=name):
        S.load_clip(name)
    path.unlink()
    _clear_speech_caches()
    with pytest.raises(S.SpeechDataError, match="missing"):
        S.load_clip(name)
    other = S.clips("validation")[0]["name"]
    shutil.copy(data_copy / "recordings" / other, path)                                                              # a real recording under the wrong name
    _clear_speech_caches()
    with pytest.raises(S.SpeechDataError, match="SHA-256"):
        S.load_clip(name)


def test_a_missing_or_malformed_manifest_is_refused(data_copy):
    man = json.loads((data_copy / "MANIFEST.json").read_text(encoding="utf-8"))

    def write(m):
        (data_copy / "MANIFEST.json").write_text(json.dumps(m), encoding="utf-8")
        _clear_speech_caches()

    bad_cases = {}
    m1 = copy.deepcopy(man); m1["manifest_version"] = 2; bad_cases["unknown version"] = m1
    m2 = copy.deepcopy(man); m2["files"][1]["sha256"] = m2["files"][0]["sha256"]; bad_cases["duplicate content"] = m2
    m3 = copy.deepcopy(man); m3["files"][1]["name"] = m3["files"][0]["name"]; bad_cases["duplicate or inconsistent name"] = m3
    m4 = copy.deepcopy(man); next(f for f in m4["files"] if f["role"] == "test")["index"] = 7; bad_cases["test clip with a training index"] = m4
    m5 = copy.deepcopy(man); next(f for f in m5["files"] if f["role"] == "fit")["role"] = "test"; bad_cases["role against the index rule"] = m5
    m6 = copy.deepcopy(man); m6["counts"]["fit"] = 179; bad_cases["wrong counts"] = m6
    m7 = copy.deepcopy(man); m7["files"] = [f for f in m7["files"] if not (f["role"] == "validation" and f["digit"] == 3)]; m7["counts"]["validation"] = 54; m7["counts"]["total"] = 294; bad_cases["empty class"] = m7
    m8 = copy.deepcopy(man); m8["files"][0]["extra"] = 1; bad_cases["unknown field"] = m8
    m9 = copy.deepcopy(man); m9["files"][0]["sha256"] = "zz"; bad_cases["bad hash"] = m9
    m10 = copy.deepcopy(man); del m10["license"]; bad_cases["no licence"] = m10
    for name, m in bad_cases.items():
        write(m)
        with pytest.raises(S.SpeechDataError):
            S.manifest()
        assert name
    (data_copy / "MANIFEST.json").unlink()
    _clear_speech_caches()
    with pytest.raises(S.SpeechDataError, match="manifest"):
        S.manifest()


def test_the_wav_decoder_refuses_unsupported_or_damaged_audio_and_accepts_silence_and_clipping():
    good = _wav_bytes([0, 1000, -1000] * 100)
    assert len(S.decode_wav(good)) == 300
    for name, raw in {"not a wav": b"hello", "empty": b"", "stereo": _wav_bytes([0] * 400, channels=2), "16 kHz": _wav_bytes([0] * 400, rate=16000), "8-bit": _wav_bytes([128] * 400, width=1),
                      "shorter than one frame": _wav_bytes([5] * 100), "no samples": _wav_bytes([])}.items():
        with pytest.raises(S.SpeechDataError):
            S.decode_wav(raw)
    with pytest.raises(S.SpeechDataError, match="truncated|manifest"):
        S.decode_wav(good[:-9])
    with pytest.raises(S.SpeechDataError, match="manifest says"):
        S.decode_wav(good, expect_frames=299)
    silence = S.decode_wav(_wav_bytes([0] * 1000))
    clipped = S.decode_wav(_wav_bytes([32767, -32768] * 500))
    s = S.frame_series(silence)
    assert np.allclose(s["log_energy"], math.log(1e-10)) and np.allclose(s["zcr"], 0.0)                                   # silence: the floor, no crossings, nothing non-finite
    c = S.frame_series(clipped)
    assert np.all(np.isfinite(c["log_energy"])) and np.allclose(c["zcr"], 1.0) and np.allclose(c["log_energy"], math.log(np.mean(clipped[:200] ** 2) + 1e-10))
    for fam in S.FAMILIES:
        for sig in (silence, clipped):
            assert np.all(np.isfinite(S.pool(S.per_frame(sig, fam, 16), 4)))


# ================================================================================================================================================================
#                                                       SPEECH: features and model against the independent oracle
# ================================================================================================================================================================
SAMPLE_CLIPS = ["0_jackson_10.wav", "3_nicolas_5.wav", "7_theo_0.wav", "9_jackson_15.wav", "5_theo_10.wav"]


def test_frame_counts_energies_and_zero_crossings_equal_the_oracle_and_hand_values():
    for name in SAMPLE_CLIPS:
        x = O.read_samples(name)
        assert S.n_frames(len(x)) == O.frame_count(len(x)) == len(O.frames(x))
        series = S.frame_series(S.load_clip(name))
        for j, fr in enumerate(O.frames(x)):
            e, z = O.log_energy_and_zcr(fr)
            assert series["log_energy"][j] == pytest.approx(e, abs=1e-9) and series["zcr"][j] == pytest.approx(z, abs=1e-12), (name, j)
    assert S.n_frames(200) == 1 and S.n_frames(279) == 1 and S.n_frames(280) == 2 and S.n_frames(199) == 0 and S.n_frames(2201) == 26      # 1 + floor((n - 200) / 80)
    sine = np.sin(2 * np.pi * 1000 * np.arange(400) / 8000)                                                           # 1 kHz at 8 kHz: 8 samples per cycle, 2 crossings per cycle
    s = S.frame_series(sine)
    assert s["log_energy"][0] == pytest.approx(math.log(0.5 + 1e-10), abs=1e-9) and s["zcr"][0] == pytest.approx(50 / 199, abs=0.02)


def test_the_fft_power_spectrum_is_the_dft_of_the_windowed_frame_and_the_window_is_hamming():
    x = O.read_samples("4_theo_11.wav")
    frame = x[160:360]
    assert list(np.hamming(200)) == pytest.approx([O.hamming(t) for t in range(200)], abs=1e-12)
    assert list(O.power(frame)) == pytest.approx(O.dft_power(frame), rel=1e-9, abs=1e-15)                           # the oracle's FFT call equals the DFT definition
    mine = S.power_spectrogram(S.load_clip("4_theo_11.wav"))
    y = [x[0]] + [x[t] - 0.97 * x[t - 1] for t in range(1, len(x))]
    assert list(mine[2]) == pytest.approx(O.power(y[160:360]), rel=1e-9, abs=1e-15)


@pytest.mark.parametrize("bands", S.BANDS)
def test_the_mel_filterbank_equals_the_oracle_and_covers_zero_to_four_khz(bands):
    fb = S.mel_filterbank(bands)
    assert fb.shape == (bands, 129) and fb.min() >= 0 and fb.max() <= 1.0 + 1e-12
    assert np.allclose(fb, np.array(O.mel_filters(bands)), atol=1e-9)
    assert np.all(fb.sum(axis=1) > 0) and fb[:, 0].sum() == pytest.approx(0.0, abs=1e-9)                              # every filter sees some bins; nothing at 0 Hz


@pytest.mark.parametrize("family,bands", [("energy_zcr", 16), ("logmel", 12), ("logmel", 24), ("mfcc", 16), ("mfcc", 24)])
def test_pooled_feature_vectors_equal_the_oracle_for_every_family_slice_count_and_band_count(family, bands):
    for name in SAMPLE_CLIPS[:3]:
        for k in S.SLICES:
            want = O.vector(name, family, k, bands)
            got = S.clip_features(name, family, k, bands)
            assert len(got) == S.feature_dim(family, k, bands) == len(want)
            assert list(got) == pytest.approx(want, abs=1e-8), (name, family, k, bands)
    with pytest.raises(ValueError):
        S.slice_bounds(30, 5)
    assert S.slice_bounds(26, 4) == [(0, 6), (6, 13), (13, 19), (19, 26)] and S.slice_bounds(10, 3) == [(0, 3), (3, 6), (6, 10)]


def test_standardisation_uses_the_fitting_clips_only_and_matches_the_oracle():
    mean, std = S.fit_statistics("mfcc", 4, 16)
    fit = [O.vector(f["name"], "mfcc", 4, 16) for f in O.role_names("fit")]
    omean, ostd = O.standardiser(fit)
    assert list(mean) == pytest.approx(omean, abs=1e-8) and list(std) == pytest.approx(ostd, abs=1e-8)
    z = S.feature_matrix({"family": "mfcc", "slices": 4, "bands": 16, "standardise": True, "classifier": "centroid"}, "fit")
    assert np.allclose(z.mean(axis=0), 0.0, atol=1e-9) and np.allclose(z.std(axis=0), 1.0, atol=1e-9)              # the fitting clips are exactly standardised ...
    zv = S.feature_matrix({"family": "mfcc", "slices": 4, "bands": 16, "standardise": True, "classifier": "centroid"}, "validation")
    assert not np.allclose(zv.mean(axis=0), 0.0, atol=1e-3)                                                          # ... the validation clips are not (their own statistics were not used)
    assert S.fit_statistics.__wrapped__.__code__.co_varnames[:3] == ("family", "k", "bands")                          # the statistics take no role argument: they cannot see another role
    flat = np.zeros((5, 3))
    assert np.all(np.where(flat.std(axis=0) < S.MIN_STD, 1.0, flat.std(axis=0)) == 1.0)                              # a constant feature is not divided by zero


@pytest.mark.parametrize("name", list(S.CONFIGS))
def test_predictions_confusion_and_recall_of_every_fixed_configuration_equal_the_oracle(name):
    cfg = S.CONFIGS[name]
    full = S.validate_config(cfg)
    for role in ("validation", "test"):
        o = O.run(full, role)
        p = S.evaluate(cfg, role)
        assert p["pred"] == o["pred"] and p["confusion"] == o["confusion"] and p["correct"] == o["correct"]
        assert p["recall"] == pytest.approx(o["recall"], abs=1e-12) and sum(map(sum, p["confusion"])) == 60
        assert p["correct"] == sum(p["confusion"][d][d] for d in range(10))


def test_the_classifiers_follow_their_definitions_on_hand_made_data_and_break_ties_as_documented():
    # nearest centroid: two clusters, the point is closer to the second; kNN: a 2-1 vote; vote tie -> the tied digit with the nearest member
    d = lambda a, b: math.dist(a, b)  # noqa: E731
    cent = {0: [0.0, 0.0], 1: [4.0, 0.0]}
    pt = [3.0, 0.0]
    assert min(cent, key=lambda c: (d(pt, cent[c]), c)) == 1
    fit_y = [0, 0, 1]
    fit_x = [[0.0, 0.0], [0.5, 0.0], [3.5, 0.0]]
    nearest = sorted(range(3), key=lambda j: (d(pt, fit_x[j]), j))[:3]
    votes = {}
    for j in nearest:
        votes[fit_y[j]] = votes.get(fit_y[j], 0) + 1
    assert votes == {1: 1, 0: 2}
    assert S.validate_config({}) == {"family": "mfcc", "slices": 4, "bands": 16, "standardise": True, "classifier": "centroid", "k": 3}
    for bad in ({"family": "x"}, {"slices": 5}, {"bands": 13}, {"standardise": "yes"}, {"classifier": "svm"}, {"k": 2}, {"k": True}, {"bogus": 1}, {"slices": True}, "text"):
        with pytest.raises(ValueError):
            S.validate_config(bad)
    o1 = O.run({"family": "mfcc", "slices": 4, "bands": 16, "standardise": True, "classifier": "knn", "k": 1}, "validation")
    p1 = S.evaluate({"family": "mfcc", "slices": 4, "bands": 16, "standardise": True, "classifier": "knn", "k": 1}, "validation")
    o5 = O.run({"family": "mfcc", "slices": 3, "bands": 12, "standardise": False, "classifier": "knn", "k": 5}, "test")
    p5 = S.evaluate({"family": "mfcc", "slices": 3, "bands": 12, "standardise": False, "classifier": "knn", "k": 5}, "test")
    assert p1["pred"] == o1["pred"] and p5["pred"] == o5["pred"]                                                     # k = 1 and k = 5 (vote ties occur at k = 5) agree with the oracle


def test_controls_change_the_computed_outcome_in_the_expected_direction():
    base = S.evaluate(S.CONFIGS["C"], "validation")["correct"]
    assert S.evaluate(S.CONFIGS["A"], "validation")["correct"] < base - 20                                           # two crude features cannot separate ten digits
    assert S.evaluate(S.CONFIGS["E"], "validation")["correct"] != base                                               # standardisation changes the outcome
    assert S.evaluate({**S.CONFIGS["C"], "slices": 3}, "validation")["correct"] != base and S.evaluate({**S.CONFIGS["C"], "slices": 6}, "validation")["correct"] != base      # the number of time slices changes the outcome
    assert S.feature_dim("mfcc", 4, 16) == 32 and S.feature_dim("logmel", 4, 16) == 64 and S.feature_dim("energy_zcr", 6, 16) == 12
    assert len(S.feature_names("mfcc", 4, 16)) == 32 and S.feature_names("energy_zcr", 2, 16)[0] == "log energy, slice 1/2"


def test_the_answer_keys_equal_the_oracle_depend_only_on_validation_clips_and_use_the_stated_rules(data_copy):
    k = S.answer_keys()
    runs = {n: O.run(S.validate_config(c), "validation") for n, c in S.CONFIGS.items() if n in "ACEDBF"}
    assert (k["val_A"], k["val_C"], k["std_gain"]) == (runs["A"]["correct"], runs["C"]["correct"], runs["C"]["correct"] - runs["E"]["correct"])
    dims = {n: S.config_dim(n) for n in S.CONFIGS}
    best = None
    for n in "ABCDEF":                                                                                                # the selection rule, written out again here
        if best is None or runs[n]["correct"] > runs[best]["correct"] or (runs[n]["correct"] == runs[best]["correct"] and dims[n] < dims[best]):
            best = n
    assert k["best"] == best and k["best_val"] == runs[best]["correct"]
    rec = runs[best]["recall"]
    assert k["worst_digit"] == next(d for d in range(10) if rec[d] == min(rec))
    assert k["fixed_frames"] == O.frame_count(len(O.read_samples(S.FIXED_CLIP))) == 26
    # the keys never read a test clip: remove every test recording and they are unchanged
    for f in S.clips("test"):
        (data_copy / "recordings" / f["name"]).unlink()
    _clear_speech_caches()
    k2 = S.answer_keys()
    assert {a: b for a, b in k2.items() if a != "table"} == {a: b for a, b in k.items() if a != "table"}
    with pytest.raises(S.SpeechDataError):
        S.evaluate(S.CONFIGS["C"], "test")                                                                           # ... while a test evaluation needs them
    assert 0 < k["best_val"] <= 60 and k["val_A"] < k["best_val"]


def test_no_accuracy_threshold_is_hard_coded_in_the_gate_or_the_keys():
    stage = next(s for s in ARC.content["stages"] if s["design_id"] == "CC15-M7-B1")
    g = ARC.content["gates"]["speech_judge"]
    text = " ".join([g["prompt"], g["worked"], " ".join(g["hints"]), stage["method"], stage["outcome"]])
    assert not any(w in text.lower() for w in ("at least 90", "above 90 %", "threshold of", "must reach"))
    src = (PKG / "ccbench_speech.py").read_text(encoding="utf-8")
    assert "accuracy >=" not in src and "correct >= " not in src


# ================================================================================================================================================================
#                                                       SPEECH: the gate and the rendered stage
# ================================================================================================================================================================
def _speech_answers() -> dict:
    return kit.speech_sheet()


def test_speech_gate_right_answers_pass_and_each_wrong_or_missing_answer_fails_by_field():
    jr = J.default_journal()
    answers = _speech_answers()
    assert G.check("speech_judge", answers, jr)["passed"]
    pub = {f["id"]: f for f in ARC.content["gates"]["speech_judge"]["fields"]}
    for fid in answers:
        gone = {a: v for a, v in answers.items() if a != fid}
        r = G.check("speech_judge", gone, jr)
        assert not r["passed"] and r["fields"][fid]["state"] == MISSING, fid
        if pub[fid]["kind"] == "number":
            wrong = answers[fid] + 1.0
        else:
            wrong = next(o for o in pub[fid]["options"] if o != answers[fid])
        r = G.check("speech_judge", {**answers, fid: wrong}, jr)
        assert not r["passed"] and r["fields"][fid]["state"] != OK and all(r["fields"][o]["state"] == OK for o in answers if o != fid), fid
        for st in r["fields"].values():
            assert str(answers[fid]) not in st["message"] or not st["message"]                                        # the feedback never states the value
    assert G.check("speech_judge", {**answers, "worst_digit": 7.5}, jr)["passed"] is False


def test_the_speech_gate_does_not_pass_when_the_recordings_cannot_be_used(data_copy):
    (data_copy / "MANIFEST.json").unlink()
    _clear_speech_caches()
    res = G.check("speech_judge", _speech_answers_safe(), J.default_journal())
    assert not res["passed"]


def _speech_answers_safe() -> dict:
    return {"val_A": 25.0, "val_C": 55.0, "std_gain": 5.0, "best": S.CONFIG_TEXT["D"], "best_val": 58.0, "worst_digit": 6.0, "fixed_frames": 26.0,
            "why_fit_only": ARC.content["gates"]["speech_judge"]["fields"][7]["options"][0], "limit": ARC.content["gates"]["speech_judge"]["fields"][8]["options"][0]}


def test_the_static_speech_keys_match_real_options_and_the_options_are_not_the_first_by_accident():
    pub = {f["id"]: f for f in ARC.content["gates"]["speech_judge"]["fields"]}
    for spec in KEYS["speech_judge"]["fields"]:
        f = pub[spec["id"]]
        if spec["mode"] == "str" and spec["key"] is not None:
            assert sum(1 for o in f["options"] if core.norm_str(o) == spec["key"]) == 1
    assert [o for o in pub["best"]["options"]] == [S.CONFIG_TEXT[k] for k in "ABCDEF"]
    for fid in ("why_fit_only", "limit"):
        assert len(pub[fid]["options"]) == 4 and len(set(pub[fid]["options"])) == 4


def test_the_speech_stage_defaults_hide_the_label_and_the_test_result_and_the_audio_and_spectrogram_are_real():
    at = kit.new_component("ccbench_speech_lab", SPEECH_CFG)
    t = _text(at)
    assert not at.exception and "**Label:** hidden" in t
    assert "The test clips are not used or shown yet" in t and "revealed because you passed" not in t and not any("test clips right" in m.label for m in at.metric)
    assert len(at.get("audio")) == 1
    figs = [json.loads(c.proto.spec) for c in at.get("plotly_chart")]
    kinds = [tr["type"] for f in figs for tr in f["data"]]
    assert "heatmap" in kinds and "scatter" in kinds                                                                  # a real time-frequency heatmap, not a table
    spec = next(tr for f in figs for tr in f["data"] if tr["type"] == "heatmap" and len(tr["y"]) == 129)
    from components.cognitive_computing.ccbench_speech_lab import _clip_choices
    assert max(spec["y"]) == 4000.0 and len(spec["x"]) == S.n_frames(len(S.load_clip(_clip_choices()[0]["name"])))


def test_changing_the_clip_label_toggle_family_and_classifier_changes_the_displayed_computation():
    at = kit.new_component("ccbench_speech_lab", SPEECH_CFG)
    iid = "t_sp"
    t0 = _text(at)
    at.checkbox(key=f"{iid}__w_reveal").set_value(True).run()
    assert "digit **" in _text(at) and "digit **" not in t0
    frames = []
    for n in (0, 1, 2, 3):
        at.slider(key=f"{iid}__w_clip").set_value(n).run()
        frames.append([m.value for m in at.metric if m.label.startswith("Frames")][0])
    assert len(set(frames)) > 1                                                                                        # different recordings have different lengths, hence different frame counts
    at.slider(key=f"{iid}__w_clip").set_value(0).run()
    val = lambda: [m.value for m in at.metric if m.label == "Validation clips right"][0]  # noqa: E731
    dim = lambda: int([m.value for m in at.metric if m.label == "Features per clip"][0])  # noqa: E731
    assert val() == "55 of 60" and dim() == 32                                                                         # the default: cepstral coefficients, 4 slices, centroid, standardised
    at.radio(key=f"{iid}__w_family").set_value("energy_zcr").run()
    assert val() == "25 of 60" and dim() == 8
    at.radio(key=f"{iid}__w_family").set_value("mfcc").run()
    at.radio(key=f"{iid}__w_classifier").set_value("knn").run()
    assert val() == "58 of 60"                                                                                         # k = 3 default
    at.checkbox(key=f"{iid}__w_standardise").set_value(False).run()
    at.radio(key=f"{iid}__w_classifier").set_value("centroid").run()
    assert val() == "50 of 60"
    assert not at.exception


def test_the_worked_frame_calculation_matches_the_oracle_and_changes_with_the_frame():
    at = kit.new_component("ccbench_speech_lab", SPEECH_CFG)
    iid = "t_sp"
    from components.cognitive_computing.ccbench_speech_lab import _clip_choices
    name = _clip_choices()[0]["name"]
    for j in (0, 5, 9):
        at.slider(key=f"{iid}__w_frame").set_value(j).run()
        fr = O.frames(O.read_samples(name))[j]
        e, z = O.log_energy_and_zcr(fr)
        t = _text(at)
        assert f"**{e:.3f}**" in t and f"{z:.4f}" in t and "Sanity check passed" in t
    assert not at.exception


def test_wrong_then_corrected_then_passed_reveals_the_test_result_persists_and_resumes():
    from components.cognitive_computing.aster_testkit import SHARED_BACKEND  # noqa: F401
    at = kit.new_component("ccbench_speech_lab", SPEECH_CFG, durable=True)
    iid = "t_sp"
    good = _speech_answers()
    kit.fill_gate(at, iid, "speech_judge", {**good, "val_A": good["val_A"] + 3})
    assert not at.exception and not any("Validated" in s.value for s in at.success) and "revealed because you passed" not in _text(at)
    kit.fill_gate(at, iid, "speech_judge", good)
    t = _text(at)
    assert any("Validated" in s.value for s in at.success) and "revealed because you passed" in t and any("Worked solution" in e.label for e in at.expander)
    best = S.answer_keys()["best"]
    assert f"Selected configuration {best}: test clips right" in t
    ev = at.session_state["ccbench_labbook_store"]["gate_evidence"]["speech_judge"]["answers"]
    assert "evidence" not in ev and not any(isinstance(v, (list, dict)) and len(str(v)) > 400 for v in ev.values())      # compact answers only: no waveform, no features
    again = kit.new_component("ccbench_speech_lab", SPEECH_CFG, durable=True)
    assert not again.exception and any("Validated" in s.value for s in again.success) and "revealed because you passed" in _text(again)
    rec = at.session_state["ccbench_labbook_store"]
    assert rec["completion_evidence"]["Speech analytics (spoken digits)"] is False                                    # the check now also needs the unseen-speaker stage (CC15-M7-B2)
    assert J.gate_passed(rec, "speech_judge") and not J.gate_passed(rec, "speaker_judge")


def test_the_stored_speech_record_is_compact_provenance_and_recomputed_not_trusted():
    jr, res = J.record_gate(J.default_journal(), "speech_judge", _speech_answers())
    assert res["passed"] and J.core_checks(jr)["Speech analytics (spoken digits)"] is False
    jr, res = J.record_gate(jr, "speaker_judge", kit.speaker_sheet())
    assert res["passed"] and J.core_checks(jr)["Speech analytics (spoken digits)"] is True
    r = jr["speech_record"]
    assert r["upstream_tag"] == "v1.0.10" and "CC BY-SA 4.0" in r["license"] and r["recordings"]["total"] == 390 and r["recordings"]["speaker_test"] == 90 and r["validation_of"] == 60 and r["test_of"] == 60
    sc = r["speaker_comparison"]
    assert sc["unseen_speakers"] == ["george", "lucas", "yweweler"] and sc["unseen_speakers_of"] == 90 and sc["recording_split_of"] == 60 and "not evidence about other voices" in sc["note"]
    assert r["selected_configuration"] == S.CONFIG_TEXT[S.select_config()] and r["test_correct"] == S.evaluate(S.CONFIGS[S.select_config()], "test")["correct"]
    assert len(json.dumps(jr["speech_record"])) < 2200 and len(J.export_json(jr)) < 40_000
    forged = json.loads(J.export_json(jr))
    forged["gate_evidence"]["speech_judge"]["answers"]["val_A"] = 99.0
    out = J.parse_import(json.dumps(forged))
    assert out["ok"] and out["artifact"]["completion_evidence"]["Speech analytics (spoken digits)"] is False and out["artifact"]["speech_record"] is None
    claim = json.loads(J.export_json(jr))
    claim["speech_record"] = {"test_correct": 60}
    claim["completion_evidence"]["Speech analytics (spoken digits)"] = True
    assert J.parse_import(json.dumps(claim))["artifact"] == jr


# ================================================================================================================================================================
#                                                       EDGE LATENCY: the script, the contract, the gate
# ================================================================================================================================================================
def _script():
    spec = importlib.util.spec_from_file_location("latency_script", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def ref_obj() -> dict:
    return json.loads(REFERENCE.read_text(encoding="utf-8"))


def _mut(ref_obj, fn) -> str:
    o = copy.deepcopy(ref_obj)
    fn(o)
    return json.dumps(o)


def test_the_script_fixture_equals_the_apps_and_is_built_from_the_pruning_and_quantization_fixtures():
    s = _script()
    assert s.fixture_sha256() == E.fixture_sha256() == "9f4feb2b33c0e28b14b57ba26c4405a4fcd850959eb3d5064f97aa841747ea5f"
    for name in ("W", "BH", "V", "C", "VZ", "QW", "SW", "QV", "SV"):
        assert getattr(s, name) == getattr(E, name), name
    t = PR.teacher()
    assert E.W == t["W"] and E.BH == t["bh"] and E.V == t["V"] and E.C == t["c"]
    q = QT.quantize_model(t, 8)
    assert E.QW == q["W"]["q"] and E.SW == q["W"]["scale"] and E.QV == q["V"]["q"] and E.SV == q["V"]["scale"]
    pruned = PR.prune_weights(t, 4)
    assert E.VZ == pruned["V"] and E.W == pruned["W"] and PR.retained_weights(pruned) == 12                           # the lab's own 25 % pruning (its documented safe level)
    assert s.inputs() == E.inputs() and len(E.inputs()) == 256 and E.inputs()[0] == -1.0 and E.inputs()[-1] == 1.0
    assert E.prune_k(4)["v"] == E.VZ and E.prune_k(4)["w"] == E.W


def test_the_five_implementations_agree_with_an_independent_evaluation_and_have_the_stated_fidelity():
    s = _script()
    fns = s.make_variants()
    xs = E.inputs()

    def ref_dense(x):                                                                                                  # written again here from the definition: y = c + sum_j v_j tanh(w_j x + b_j)
        return E.C + sum(E.V[j] * math.tanh(E.W[j] * x + E.BH[j]) for j in range(8))
    base = [ref_dense(x) for x in xs]
    for name in E.VARIANTS:
        script_out = [float(v) for v in fns[name]()]
        app_out = E.outputs(name)
        assert script_out == pytest.approx(app_out, abs=1e-12), name
        diff = max(abs(a - b) for a, b in zip(app_out, base))
        assert diff == pytest.approx(E.fidelity(name)["max_abs_error"], abs=1e-12)
    assert E.fidelity("dense_numpy_f64")["max_abs_error"] == 0.0 and E.fidelity("dense_python_f64")["max_abs_error"] < 1e-12
    assert 0.0 < E.fidelity("quant_python_int8")["max_abs_error"] < 0.05 and 0.05 < E.fidelity("zeroed_numpy_f64")["max_abs_error"] < 0.2
    assert E.outputs("sparse_python_f64") == pytest.approx(E.outputs("zeroed_numpy_f64"), abs=1e-12)                    # skipping the pruned weights changes speed, not the pruned network's outputs
    assert [E.facts(v)["size_bytes"] for v in E.VARIANTS] == [200, 200, 200, 104, 104] and [E.facts(v)["macs_per_example"] for v in E.VARIANTS] == [16, 16, 16, 16, 8]
    assert [E.nonzero_weights(v) for v in E.VARIANTS] == [16, 12, 16, 16, 12] and len(E.active_units()) == 4
    mse = sum((y - E.target(x)) ** 2 for x, y in zip(xs, base)) / 256
    assert E.fidelity("dense_numpy_f64")["mse_vs_target"] == pytest.approx(mse, abs=1e-12)


def test_the_pruning_explorer_matches_a_direct_count_and_collapses_when_every_output_weight_is_gone():
    prev = None
    for k in range(17):
        r = E.prune_k(k)
        zeros = sum(1 for v in r["w"] + r["v"] if v == 0.0)
        assert zeros == k and r["nonzero"] == 16 - k and r["macs"] == 2 * r["units_evaluated"]
        assert r["units_evaluated"] == sum(1 for j in range(8) if r["w"][j] != 0.0 and r["v"][j] != 0.0)
        if prev is not None:
            assert r["units_evaluated"] <= prev["units_evaluated"]
        prev = r
    assert E.prune_k(0)["max_abs_error"] == pytest.approx(0.0, abs=1e-12) and E.prune_k(8)["units_evaluated"] == 0 and E.prune_k(16)["max_abs_error"] == pytest.approx(E.prune_k(8)["max_abs_error"], abs=1e-12)
    for bad in (-1, 17, 2.5, True, "4", None):
        with pytest.raises(ValueError):
            E.prune_k(bad)


def test_the_summary_functions_match_hand_values_and_numpy_where_it_defines_the_same_thing():
    vals = list(E.SCENARIO_BLOCKS)
    assert E.percentile(vals, 0.5) == 119_850.0 and E.percentile(vals, 0.95) == pytest.approx(140_550.0) and E.percentile(vals, 0.0) == 118_000 and E.percentile(vals, 1.0) == 150_000
    rnd = random.Random(5)
    for _ in range(200):
        n = rnd.randint(2, 30)
        v = [rnd.randint(100, 10 ** 7) for _ in range(n)]
        for p in (0.0, 0.25, 0.5, 0.95, 1.0):
            assert E.percentile(v, p) == pytest.approx(float(np.percentile(v, p * 100)), rel=1e-12)
        s = E.summarise(v)
        assert s["min_ns"] == min(v) and s["max_ns"] == max(v) and s["median_ns"] == pytest.approx(float(np.median(v)), abs=0.06) and s["per_example_median_ns"] == pytest.approx(float(np.median(v)) / 256, abs=0.006)
        assert min(v) <= s["median_ns"] <= s["p95_ns"] <= max(v)
    k = E.scenario_keys()
    assert k["median_us"] == pytest.approx(119.85) and k["per_example_ns"] == pytest.approx(119_850 / 256) and k["p95_us"] == pytest.approx(140.55) and k["ratio"] == pytest.approx(119_850 / 61_000)
    sp = E.spread([100, 200, 300, 400, 500])
    assert sp["iqr_ns"] == pytest.approx(200.0) and sp["cv"] == pytest.approx(math.sqrt(20000) / 300)
    assert E.spread([5, 5, 5])["cv"] == 0.0


def test_the_reference_result_is_a_real_run_with_real_host_metadata_and_is_accepted(ref_obj):
    assert ref_obj["execution_mode"] == "reference_run" and ref_obj["environment"]["target"] == "host" and ref_obj["environment"]["system"] and ref_obj["environment"]["processor"]
    assert ref_obj["workload"]["blocks"] == 30 and ref_obj["workload"]["warmup"] == 5 and ref_obj["fixture_sha256"] == E.fixture_sha256()
    res = E.validate_result(json.dumps(ref_obj))
    assert res["ok"], res["errors"]
    for v in res["data"]["variants"]:
        assert len(v["samples"]) == 30 and v["summary"]["min_ns"] >= E.MIN_NS
    json.dumps(ref_obj)


def _edge_corpus(ref_obj: dict) -> dict:
    v0 = lambda o: o["variants"][0]  # noqa: E731
    return {
        "unknown top key": lambda o: o.update({"extra": 1}), "missing top key": lambda o: o.pop("workload"), "wrong schema": lambda o: o.update({"schema": "ccbench.edge.v2"}),
        "wrong lab": lambda o: o.update({"lab_id": "cc7_snn_tuning"}), "wrong task": lambda o: o.update({"task_id": "x"}), "wrong mode": lambda o: o.update({"execution_mode": "proctored"}),
        "wrong fixture hash": lambda o: o.update({"fixture_sha256": "0" * 64}), "examples wrong": lambda o: o["workload"].update({"examples": 255}), "blocks boolean": lambda o: o["workload"].update({"blocks": True}),
        "blocks too many": lambda o: o["workload"].update({"blocks": 31}), "blocks too few": lambda o: o["workload"].update({"blocks": 9}), "warmup zero": lambda o: o["workload"].update({"warmup": 0}),
        "wrong timer": lambda o: o["workload"].update({"timer": "time.time"}), "wrong unit": lambda o: o["workload"].update({"unit": "ms"}), "wrong order": lambda o: o["workload"].update({"order": "fixed"}),
        "python 2": lambda o: o["environment"].update({"python": "2.7.18"}), "host label with host target": lambda o: o["environment"].update({"target_label": "Raspberry Pi"}),
        "unknown target": lambda o: o["environment"].update({"target": "cloud"}), "control characters in host": lambda o: o["environment"].update({"processor": "a\nb"}),
        "cpu count negative": lambda o: o["environment"].update({"cpu_count": -1}), "cpu count boolean": lambda o: o["environment"].update({"cpu_count": True}),
        "thread env malformed": lambda o: o["environment"].update({"thread_env": "none"}), "extra environment key": lambda o: o["environment"].update({"gpu": "x"}),
        "negative overhead": lambda o: o.update({"timer_overhead_ns": -5}), "overhead is text": lambda o: o.update({"timer_overhead_ns": "0"}),
        "four variants": lambda o: o.update({"variants": o["variants"][:4]}), "variants reordered": lambda o: o["variants"].reverse(), "variant renamed": lambda o: v0(o).update({"id": "dense_numpy_f32"}),
        "variant extra key": lambda o: v0(o).update({"energy_joules": 1.0}), "samples too few": lambda o: v0(o).update({"samples": v0(o)["samples"][:-1]}),
        "samples reordered": lambda o: v0(o).update({"samples": v0(o)["samples"][::-1]}), "sample rep skipped": lambda o: v0(o)["samples"][3].update({"rep": 99}),
        "sample negative": lambda o: v0(o)["samples"][2].update({"ns": -10}), "sample zero": lambda o: v0(o)["samples"][2].update({"ns": 0}), "sample float": lambda o: v0(o)["samples"][2].update({"ns": 1234.5}),
        "sample boolean": lambda o: v0(o)["samples"][2].update({"ns": True}), "sample absurd": lambda o: v0(o)["samples"][2].update({"ns": 10 ** 12}), "sample is text": lambda o: v0(o)["samples"][2].update({"ns": "fast"}),
        "sample extra key": lambda o: v0(o)["samples"][2].update({"cycles": 5}),
        "fabricated median": lambda o: v0(o)["summary"].update({"median_ns": v0(o)["summary"]["median_ns"] * 0.5}), "fabricated p95": lambda o: v0(o)["summary"].update({"p95_ns": 1.0}),
        "fabricated min": lambda o: v0(o)["summary"].update({"min_ns": 100}), "fabricated per-example": lambda o: v0(o)["summary"].update({"per_example_median_ns": 1.0}),
        "summary missing key": lambda o: v0(o)["summary"].pop("max_ns"), "summary NaN-like text": lambda o: v0(o)["summary"].update({"median_ns": "NaN"}),
        "wrong size": lambda o: v0(o).update({"size_bytes": 1}), "wrong macs": lambda o: v0(o).update({"macs_per_example": 1}), "wrong fidelity": lambda o: o["variants"][3].update({"max_abs_error": 0.0}),
        "wrong mse": lambda o: o["variants"][3].update({"mse_vs_target": 0.5}), "fidelity boolean": lambda o: o["variants"][3].update({"max_abs_error": True}),
    }


def test_the_edge_contract_refuses_every_malformed_or_fabricated_file_with_a_named_reason(ref_obj):
    for name, fn in _edge_corpus(ref_obj).items():
        o = copy.deepcopy(ref_obj)
        fn(o)
        res = E.validate_result(json.dumps(o))
        assert not res["ok"] and res["errors"] and all(isinstance(x, str) and x for x in res["errors"]), name


def test_raw_text_attacks_on_the_edge_contract_are_refused(ref_obj):
    text = json.dumps(ref_obj)
    for bad in ("", "  ", "not json", "[]", "null", "7", '"x"', "{}", text[:-1], text + "x", text.replace('"schema"', '"schema": "a", "schema"', 1), text.replace('"ns": ', '"ns": NaN, "z": ', 1),
                text.replace("reference_run", "Infinity", 1), "[" * 3000 + "]" * 3000, "x" * 200_000):
        assert not E.validate_result(bad)["ok"], bad[:30]
    assert not E.validate_result(b"\xff\xfe\x00")["ok"] and not E.validate_result(None)["ok"] and not E.validate_result(5)["ok"]
    assert E.validate_result(text.encode("utf-8"))["ok"]                                                              # an uploaded file arrives as bytes
    snn = (ROOT / "labs" / "nengodl" / "reference" / "snn_tuning_reference.json").read_text(encoding="utf-8")
    assert not E.validate_result(snn)["ok"]                                                                            # another lab's file


def test_edge_evidence_round_trips_is_compact_and_cannot_be_forged(ref_obj):
    res = E.validate_result(json.dumps(ref_obj))
    ev = E.to_evidence(res["data"])
    assert 7 <= len(ev) <= 14 and all(len(x) <= 200 for x in ev) and sum(len(x) for x in ev) < 2500 and not any("{" in x or "schema" in x for x in ev)
    back = E.from_evidence(ev)
    assert back["ok"] and back["data"]["mode"] == "reference_run" and E.to_evidence(back["data"]) == ev
    assert [v["summary"] for v in back["data"]["variants"]] == [v["summary"] for v in res["data"]["variants"]]           # the summaries are recomputed from the stored block times
    for bad in (ev[:-1], ev[1:], list(reversed(ev)), ev + ["x"], [], None, "EB1", [7] * len(ev), [x + "x" * 300 for x in ev]):
        assert not E.from_evidence(bad)["ok"]
    t = next(i for i, x in enumerate(ev) if x.startswith("T|dense_python_f64|0"))
    for forged in (ev[:t] + [ev[t].replace("T|dense_python_f64|0", "T|dense_python_f64|1")] + ev[t + 1:], ev[:t] + [ev[t][: ev[t].rindex(",")]] + ev[t + 1:], ev[:t] + [ev[t] + ",5"] + ev[t + 1:],
                   ev[:t] + [ev[t].replace(ev[t].split("|")[3].split(",")[0], "0", 1)] + ev[t + 1:], [ev[0].replace("reference_run", "edge")] + ev[1:], [ev[0].replace("|b30|", "|b31|")] + ev[1:]):
        assert not E.from_evidence(forged)["ok"]
    edited = ev[:t] + [ev[t].replace(ev[t].split("|")[3].split(",")[0], str(int(ev[t].split("|")[3].split(",")[0]) + 1))] + ev[t + 1:]
    assert E.from_evidence(edited)["ok"] and E.from_evidence(edited)["data"]["variants"][2]["samples"][0] == back["data"]["variants"][2]["samples"][0] + 1       # an edit is a different, still self-consistent result


def test_edge_answer_keys_come_from_the_fixed_scenario_and_network_not_from_any_host(ref_obj):
    keys = E.answer_keys()
    assert keys["scn_median"][1] == pytest.approx(119.85) and keys["scn_p95"][1] == pytest.approx(140.55) and keys["scn_per_example"][1] == pytest.approx(468.1640625) and keys["scn_ratio"][1] == pytest.approx(1.96475, abs=1e-4)
    assert keys["units_kept"][1] == 4 and keys["int8_bytes"][1] == 104 and keys["quant_error"][1] == pytest.approx(0.013087, abs=1e-6) and keys["zeroed_error"][1] == pytest.approx(0.081009, abs=1e-6)
    stored = {f["id"]: f for f in KEYS["edge_judge"]["fields"]}
    for fid, (mode, key, tol) in keys.items():
        assert stored[fid]["key"] == pytest.approx(key, abs=1e-9) and stored[fid]["tol"] == tol
    # a result with wildly different timings gives exactly the same keys (and the same gate answers)
    slow = copy.deepcopy(ref_obj)
    for v in slow["variants"]:
        for s in v["samples"]:
            s["ns"] = s["ns"] * 10
        v["summary"] = E.summarise([s["ns"] for s in v["samples"]])
    assert E.validate_result(json.dumps(slow))["ok"] and E.answer_keys() == keys
    assert not any(w in json.dumps(ARC.content["gates"]["edge_judge"]["prompt"]) for w in ("your timings were", "your median"))


def _edge_answers(ref_obj, obj=None) -> dict:
    o = obj or ref_obj
    res = E.validate_result(json.dumps(o))
    assert res["ok"], res["errors"]
    return {**kit.edge_sheet(), "evidence": E.to_evidence(res["data"])}


def test_edge_gate_right_answers_pass_and_each_wrong_missing_or_unevidenced_answer_fails(ref_obj):
    jr = J.default_journal()
    answers = _edge_answers(ref_obj)
    assert G.check("edge_judge", answers, jr)["passed"]
    pub = {f["id"]: f for f in ARC.content["gates"]["edge_judge"]["fields"]}
    for fid in [a for a in answers if a != "evidence"]:
        gone = {a: v for a, v in answers.items() if a != fid}
        r = G.check("edge_judge", gone, jr)
        assert not r["passed"] and r["fields"][fid]["state"] == MISSING, fid
        kind = pub[fid]["kind"]
        wrong = answers[fid] + (3.0 if answers[fid] >= 1 else 0.37) if kind == "number" else (next(o for o in pub[fid]["options"] if o != answers[fid]) if kind == "choice" else answers[fid][:-1])
        r = G.check("edge_judge", {**answers, fid: wrong}, jr)
        assert not r["passed"] and r["fields"][fid]["state"] != OK and all(r["fields"][o]["state"] == OK for o in answers if o not in (fid, "evidence")), fid
    for ev in (None, [], ["junk"] * 12, answers["evidence"][:-1], list(reversed(answers["evidence"]))):
        r = G.check("edge_judge", {**answers, "evidence": ev}, jr)
        assert not r["passed"] and all(x["state"] == MISSING for f, x in r["fields"].items() if f != "evidence")
    assert not G.check("edge_judge", {a: v for a, v in answers.items() if a != "evidence"}, jr)["passed"]
    keys = E.answer_keys()
    assert G.check("edge_judge", {**answers, "scn_p95": keys["scn_p95"][1] + 0.04}, jr)["passed"] and not G.check("edge_judge", {**answers, "scn_p95": keys["scn_p95"][1] + 0.2}, jr)["passed"]
    assert G.check("edge_judge", {**answers, "quant_error": keys["quant_error"][1] + 0.0004}, jr)["passed"] and not G.check("edge_judge", {**answers, "quant_error": keys["quant_error"][1] + 0.002}, jr)["passed"]


def test_a_slower_or_different_host_result_passes_the_same_gate_with_the_same_answers(ref_obj):
    slow = copy.deepcopy(ref_obj)
    slow["execution_mode"] = "local_benchmark"
    slow["environment"].update({"target": "edge", "target_label": "Raspberry Pi 4", "system": "Linux", "machine": "aarch64", "processor": "unknown"})
    for v in slow["variants"]:
        for s in v["samples"]:
            s["ns"] = s["ns"] * 37 + 11
        v["summary"] = E.summarise([s["ns"] for s in v["samples"]])
    answers = _edge_answers(ref_obj, slow)
    assert G.check("edge_judge", answers, J.default_journal())["passed"]
    jr, res = J.record_gate(J.default_journal(), "edge_judge", answers)
    rec = jr["edge_record"]
    assert res["passed"] and "self-reported, not verified" in rec["credit"] and rec["target"] == "edge" and rec["target_label"] == "Raspberry Pi 4" and "unverified" not in rec["credit"]
    jr2, _ = J.record_gate(J.default_journal(), "edge_judge", _edge_answers(ref_obj))
    r2 = jr2["edge_record"]
    assert "interpretation credit" in r2["credit"] and "not credit for running the benchmark" in r2["credit"] and r2["target"] == "host" and r2["target_label"] == "general host"
    assert len(r2["implementations"]) == 5 and "not an energy measurement" in r2["limitation"] and J.core_checks(jr2)["Measured edge latency"] is True


def test_edge_record_import_and_tamper(ref_obj):
    jr, _ = J.record_gate(J.default_journal(), "edge_judge", _edge_answers(ref_obj))
    back = J.parse_import(J.export_json(jr))
    assert back["ok"] and back["artifact"] == jr
    forged = json.loads(J.export_json(jr))
    ev = forged["gate_evidence"]["edge_judge"]["answers"]["evidence"]
    ev[0] = ev[0].replace("reference_run", "edge")
    out = J.parse_import(json.dumps(forged))
    assert out["ok"] and out["artifact"]["completion_evidence"]["Measured edge latency"] is False and out["artifact"]["edge_record"] is None
    claim = json.loads(J.export_json(jr))
    claim["completion_evidence"]["Measured edge latency"] = True
    claim["edge_record"] = {"credit": "run reported by the learner", "target": "edge"}
    assert J.parse_import(json.dumps(claim))["artifact"] == jr
    swapped = json.loads(J.export_json(jr))
    swapped["gate_evidence"]["edge_judge"]["answers"]["evidence"] = ["x"] * 12
    assert J.parse_import(json.dumps(swapped))["artifact"]["completion_evidence"]["Measured edge latency"] is False


def test_the_eight_checks_are_all_built_the_record_keeps_older_evidence_and_the_commit_gate_still_cannot_pass():
    names = [c["name"] for c in ARC.content["checks"]]
    assert len(names) == 8 and not any("pending" in g or "not built" in json.dumps(ARC.content["gates"][g]) for c in ARC.content["checks"] for g in c["gates"])
    assert sorted(g for c in ARC.content["checks"] for g in c["gates"]) == sorted(g for g in ARC.content["gates"] if g != "bench_commit")      # every non-commit gate belongs to exactly one check
    jr = J.default_journal()
    sheets = {"prune_cut": kit.sheet("prune_cut"), "quant_round": kit.sheet("quant_round"), "extract_rules": kit.sheet("extract_rules"), "energy_proxy": kit.sheet("energy_proxy")}
    for g, a in sheets.items():
        jr, res = J.record_gate(jr, g, a)
        assert res["passed"], g
    jr, res = J.record_gate(jr, "speech_judge", _speech_answers())
    assert res["passed"]
    jr, res = J.record_gate(jr, "speaker_judge", kit.speaker_sheet())
    assert res["passed"]
    ev = jr["completion_evidence"]
    assert ev["Pruning"] and ev["Quantisation"] and ev["Knowledge extraction"] and ev["Energy proxy"] and ev["Speech analytics (spoken digits)"] and not ev["Measured edge latency"] and not ev[names[4]] and not ev[names[7]]
    assert not all(ev.values())                                                                                        # the bench is not complete while any check is open
    assert G.check("bench_commit", {}, jr)["passed"] is False


# ================================================================================================================================================================
#                                                       RENDERED STAGES, MIGRATION, ISOLATION, THE REAL SCRIPT
# ================================================================================================================================================================
def test_edge_defaults_show_model_facts_but_no_timings_and_run_to_run_numbers_wait_for_the_gate():
    at = kit.new_component("ccbench_edge_lab", EDGE_CFG)
    iid = "t_ed"
    t = _text(at)
    assert not at.exception and "No result accepted yet" in t and "Your result (revealed" not in t and len(at.dataframe) >= 1
    assert at.radio(key=f"{iid}__w_source").value.startswith("My own") and kit.EDGE_REFERENCE_CHOICE in at.radio(key=f"{iid}__w_source").options
    at.radio(key=f"{iid}__w_source").set_value(kit.EDGE_REFERENCE_CHOICE).run()
    t = _text(at)
    assert not at.exception and "maintainer reference result (analysis only)" in t and "Your result (revealed" not in t and "timings themselves are shown after you answer" in t
    assert not any("median block" in m.label.lower() and "your" in m.label.lower() for m in at.metric)
    assert len(at.get("plotly_chart")) == 0 or all("blocks" not in c.value.lower() for c in at.get("plotly_chart"))


def test_edge_explorers_change_the_computed_values_and_a_bad_paste_is_explained(ref_obj):
    at = kit.new_component("ccbench_edge_lab", EDGE_CFG)
    iid = "t_ed"
    metric = lambda label: [m.value for m in at.metric if m.label == label][0]  # noqa: E731
    assert metric("Non-zero weights") == "12" and metric("Hidden units still evaluated") == "4" and metric("Multiply-adds per example") == "8"
    at.slider(key=f"{iid}__w_prune").set_value(8).run()
    assert metric("Non-zero weights") == "8" and metric("Hidden units still evaluated") == "0"
    at.slider(key=f"{iid}__w_prune").set_value(0).run()
    assert metric("Hidden units still evaluated") == "8" and metric("Largest output change") == "0.0000"
    assert metric("Median block (us)") == "119.85"
    at.number_input(key=f"{iid}__w_blockval").set_value(1_000_000).run()
    assert metric("Median block (us)") == "119.85" and float(metric("Mean block (us)")) > 220 and float(metric("p95 of block times (us)")) > 500       # the median resists one slow block, the mean and p95 do not
    bad = copy.deepcopy(ref_obj)
    bad["variants"][0]["summary"]["median_ns"] = 5.0
    at.text_area(key=f"{iid}__w_paste").set_value(json.dumps(bad)).run()
    assert "This result was not accepted" in _text(at) and any("summary" in m.value for m in at.markdown)
    own = copy.deepcopy(ref_obj)
    own["execution_mode"] = "local_benchmark"
    at.text_area(key=f"{iid}__w_paste").set_value(json.dumps(own)).run()
    assert "run reported by you (self-reported, not verified by the course)" in _text(at) and "maintainer reference result" not in _text(at)


def test_edge_wrong_then_passed_reveals_results_persists_and_resumes_from_stored_evidence(ref_obj):
    at = kit.new_component("ccbench_edge_lab", EDGE_CFG, durable=True)
    iid = "t_ed"
    at.radio(key=f"{iid}__w_source").set_value(kit.EDGE_REFERENCE_CHOICE).run()
    sheet = kit.edge_sheet()
    kit.fill_gate(at, iid, "edge_judge", {**sheet, "scn_median": sheet["scn_median"] + 5})
    assert not at.exception and not any("Validated" in s.value for s in at.success) and "Your result (revealed" not in _text(at)
    kit.fill_gate(at, iid, "edge_judge", sheet)
    t = _text(at)
    assert any("Validated" in s.value for s in at.success) and "Your result (revealed" in t and any("Worked solution" in e.label for e in at.expander)
    assert len(at.get("plotly_chart")) == 3 and "median block (us)" in " ".join(str(d.value.columns.tolist()) for d in at.dataframe)
    store = at.session_state["ccbench_labbook_store"]["gate_evidence"]["edge_judge"]["answers"]
    assert store["evidence"] == E.to_evidence(E.validate_result(json.dumps(ref_obj))["data"]) and "samples" not in json.dumps(store)
    again = kit.new_component("ccbench_edge_lab", EDGE_CFG, durable=True)
    assert not again.exception and "Showing the accepted result stored when you passed this stage" in _text(again) and "Your result (revealed" in _text(again) and len(again.get("plotly_chart")) == 3


@pytest.mark.parametrize("mid,added", [("CC15-M7", [8, 9]), ("CC15-M8", [8, 9])])
def test_a_learner_who_finished_the_mission_before_the_stage_existed_is_not_credited_and_resumes_at_it(mid, added):
    ms = load_mission("cognitive_computing", mid)
    lay = layout_of(ms.stages)
    n = 9 + len(added)
    assert lay["added"] == added and lay["completion"] == n - 1 and len(ms.stages) == n and lay["ids"][8] == f"{mid}-B1"
    s = ms.stages[8]
    assert s["added_in"] == "lab-bench" and s["require_completion"] is True and s["config"]["stage"] == f"{mid}-B1" and s["component"] == ("ccbench_speech_lab" if mid == "CC15-M7" else "ccbench_edge_lab")
    legacy = {"schema_version": 1, "course_id": "cognitive_computing", "application": "Cognitive Computing",
              "progress": {"activities": {mid: {"stage_index": 8, "completed_stages": list(range(9)), "responses": {}}}}}
    out = ps.remap_payload(legacy, {mid: lay})["progress"]["activities"][mid]
    assert out["completed_stages"] == list(range(8)) and out["stage_index"] == 8 and not (set(added) & set(out["completed_stages"])) and lay["completion"] not in out["completed_stages"]


@pytest.mark.parametrize("mid,added", [("CC15-M7", [8, 9]), ("CC15-M8", [8, 9])])
def test_the_mission_engine_shows_the_notice_and_completion_returns_only_after_every_new_stage_passes(mid, added):
    from components.cognitive_computing import aster_testkit as tk
    at = tk.new_mission(mid, durable=True)
    states = at.session_state["mission_states"]
    states[mid] = {"stage_index": 8, "responses": {}, "completed_stages": set(range(8))}
    at.run()
    assert not at.exception and "New required lab stage" in " ".join(i.value for i in at.info)
    last = len(load_mission("cognitive_computing", mid).stages) - 1
    for idx in added:
        assert tk.stage_index(at, mid) == idx and last not in states[mid]["completed_stages"]
        assert tk.next_is_disabled(at, mid)                                                                            # Next stays locked until the gate has passed
        kit.solve_bench_stage(at, f"{mid}_{idx}", load_mission("cognitive_computing", mid).stages[idx])
        assert not at.exception, [e.message for e in at.exception]
        tk.click_next(at, mid)
    assert tk.stage_index(at, mid) == last and last in states[mid]["completed_stages"]


def test_courses_without_added_stages_are_byte_for_byte_unaffected_by_the_migration():
    for path in sorted((ROOT / "courses").glob("*/missions/*.yaml")):
        text = path.read_text(encoding="utf-8")
        if path.parts[-3] != "cognitive_computing":
            assert "added_in" not in text, path                                                                        # no other course declares an added stage: its layout is None
    for course in ("machine_learning", "computer_networks", "computer_architecture", "theory_of_computation", "compiler_construction"):
        payload = {"schema_version": 1, "course_id": course, "application": course, "progress": {"activities": {"X-M1": {"stage_index": 2, "completed_stages": [0, 1], "responses": {"a": 1}}}}}
        before = json.dumps(payload, sort_keys=True)
        assert json.dumps(ps.remap_payload(copy.deepcopy(payload), {}), sort_keys=True) == before
        assert json.dumps(ps.remap_payload(copy.deepcopy(payload), {"CC15-M7": layout_of(load_mission("cognitive_computing", "CC15-M7").stages)}), sort_keys=True) == before   # another course's layouts never touch it


def test_the_app_never_imports_the_audio_or_heavy_libraries_and_the_new_modules_are_clean():
    code = ("import sys; import components.visualization_registry as r; "
            "import components.cognitive_computing.ccbench_speech, components.cognitive_computing.ccbench_speech_lab, components.cognitive_computing.ccbench_edge, components.cognitive_computing.ccbench_edge_lab; "
            "bad = [m for m in ('nengo', 'nengo_dl', 'tensorflow', 'keras', 'torch', 'scipy', 'librosa', 'soundfile', 'sounddevice', 'pyaudio') if m in sys.modules]; print('IMPORTED:' + ','.join(bad))")
    out = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True, timeout=300)
    assert out.stdout.strip().endswith("IMPORTED:") or out.stdout.strip().split("IMPORTED:")[-1] in ("", "scipy"), (out.stdout[-300:], out.stderr[-300:])
    banned = {"subprocess", "pickle", "marshal", "socket", "urllib", "requests", "os", "scipy", "librosa", "soundfile", "sounddevice", "pyaudio", "torch", "tensorflow"}
    for name in ("ccbench_speech", "ccbench_speech_lab", "ccbench_edge", "ccbench_edge_lab"):
        tree = ast.parse((PKG / f"{name}.py").read_text(encoding="utf-8"))
        mods = {a.name.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names} | {(n.module or "").split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
        assert not mods & banned, (name, mods & banned)
        for n in ast.walk(tree):
            if isinstance(n, ast.Call):
                f = n.func
                if isinstance(f, ast.Name):
                    assert f.id not in {"eval", "exec", "compile", "__import__"}, (name, f.id)
                elif isinstance(f, ast.Attribute):
                    assert f.attr not in {"popen", "system", "loads", "load"} or (name in ("ccbench_speech", "ccbench_edge") and f.attr == "loads"), (name, f.attr)
    assert "from components.cognitive_computing import ccbench_edge as E" in (PKG / "ccbench_edge_lab.py").read_text(encoding="utf-8")


def test_the_edge_page_does_not_time_anything_itself():
    for name in ("ccbench_edge", "ccbench_edge_lab"):
        src = (PKG / f"{name}.py").read_text(encoding="utf-8")
        assert "perf_counter" not in src.replace("time.perf_counter_ns", "").replace("perf_counter_ns", "") and "import time" not in src and "timeit" not in src, name


def test_the_benchmark_script_imports_only_the_standard_library_and_numpy_and_does_nothing_dangerous():
    tree = ast.parse(SCRIPT.read_text(encoding="utf-8"))
    top = {a.name.split(".")[0] for n in tree.body if isinstance(n, ast.Import) for a in n.names} | {(n.module or "").split(".")[0] for n in tree.body if isinstance(n, ast.ImportFrom)}
    assert top <= {"__future__", "argparse", "gc", "hashlib", "json", "math", "os", "platform", "sys", "time", "numpy"}, top
    for n in ast.walk(tree):
        if isinstance(n, ast.Call):
            f = n.func
            if isinstance(f, ast.Name):
                assert f.id not in {"eval", "exec", "compile", "__import__"}
            elif isinstance(f, ast.Attribute):
                platform_call = isinstance(f.value, ast.Name) and f.value.id == "platform"                                  # platform.system() only names the operating system
                assert f.attr not in {"popen", "loads", "load"} and (f.attr != "system" or platform_call)
        if isinstance(n, (ast.Import, ast.ImportFrom)):
            assert not ({a.name.split(".")[0] for a in getattr(n, "names", [])} | {(getattr(n, "module", "") or "").split(".")[0]}) & {"subprocess", "socket", "urllib", "requests", "pickle", "tensorflow", "nengo", "nengo_dl"}
    src = SCRIPT.read_text(encoding="utf-8")
    run = src[src.index("def measure("):src.index("def environment(")]
    timed = run[run.index("t0 = time.perf_counter_ns()"):run.index("t1 = time.perf_counter_ns()")]
    assert timed.strip().splitlines()[1].strip() == "f()"                                                              # nothing but the call between the two clock reads
    assert "open(" not in run and "print(" not in run and "import " not in run


def test_the_script_options_are_validated_and_the_fixture_dump_needs_no_timing():
    out = subprocess.run([sys.executable, str(SCRIPT), "--dump-fixture"], capture_output=True, text=True, timeout=120)
    got = json.loads(out.stdout)
    assert out.returncode == 0 and got["fixture_sha256"] == E.fixture_sha256() and got["variants"] == list(E.VARIANTS) and got["examples"] == 256
    for args, msg in ((["--blocks", "9"], "blocks"), (["--blocks", "31"], "blocks"), (["--warmup", "0"], "warmup"), (["--warmup", "21"], "warmup"), (["--target", "edge"], "target-label"),
                      (["--target", "edge", "--target-label", "bad\x07"], "target-label"), (["--mode", "proctored"], "mode"), (["--target", "cloud"], "target")):
        bad = subprocess.run([sys.executable, str(SCRIPT), *args, "--dump-fixture"], capture_output=True, text=True, timeout=120)
        assert bad.returncode != 0 and msg in bad.stderr, args


def test_a_real_short_run_produces_a_valid_result_with_the_expected_shape_and_repeats_in_shape_not_in_value(tmp_path):
    outs = []
    for k in range(2):
        out = tmp_path / f"r{k}.json"
        proc = subprocess.run([sys.executable, str(SCRIPT), "--out", str(out), "--blocks", "10", "--warmup", "2", "--target", "edge", "--target-label", "Test Board"], capture_output=True, text=True, timeout=300)
        assert proc.returncode == 0, proc.stderr[-800:]
        raw = out.read_text(encoding="utf-8")
        res = E.validate_result(raw)
        assert res["ok"], res["errors"]
        outs.append(res["data"])
        o = json.loads(raw)
        assert o["execution_mode"] == "local_benchmark" and o["environment"]["target"] == "edge" and o["environment"]["target_label"] == "Test Board" and o["workload"]["blocks"] == 10 and o["environment"]["python"] == platform_python()
    a, b = outs
    assert [v["id"] for v in a["variants"]] == [v["id"] for v in b["variants"]] == list(E.VARIANTS)
    for v in a["variants"] + b["variants"]:
        assert len(v["samples"]) == 10 and v["summary"]["min_ns"] <= v["summary"]["median_ns"] <= v["summary"]["max_ns"] and v["summary"]["p95_ns"] >= v["summary"]["median_ns"]
    for va, vb in zip(a["variants"], b["variants"]):
        ratio = va["summary"]["median_ns"] / vb["summary"]["median_ns"]
        assert 0.2 < ratio < 5.0, (va["id"], ratio)                                                                  # two runs of the same code on one machine are the same order of magnitude (a shape check, not a speed claim)
    py = {v["id"]: v["summary"]["median_ns"] for v in a["variants"]}
    assert py["dense_python_f64"] > 0 and py["quant_python_int8"] > 0                                               # no claim is made about which is faster


def platform_python() -> str:
    import platform
    return platform.python_version()
