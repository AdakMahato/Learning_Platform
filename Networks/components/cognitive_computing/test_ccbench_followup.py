"""Tests for the two follow-up stages: the speaker-disjoint speech comparison (CC15-M7-B2, gate `speaker_judge`) and the G4 data-effect lab (CC6-M7-B2, gate `spatune_judge`).

Independent oracles: `ccbench_speech_reference` (plain-Python features and classifiers over the RIFF bytes), `ccbench_reference` (task, split, selection rule, extra-training-sequence rule) and plain arithmetic here.
No assertion below fixes a test score as an answer: the gate keys of both stages are facts of the split or validation quantities."""

from __future__ import annotations

import ast
import copy
import hashlib
import importlib.util
import json
import os
import pathlib
import shutil
import subprocess
import sys

import numpy as np
import pytest

from components.cognitive_computing import ccbench_nengo as N
from components.cognitive_computing import ccbench_nengo_models as M
from components.cognitive_computing import ccbench_reference as R
from components.cognitive_computing import ccbench_speech as S
from components.cognitive_computing import ccbench_speech_reference as O
from components.cognitive_computing import test_ccbench_support as kit
from components.cognitive_computing.cclab_gates import MISSING, OK, WRONG
from components.cognitive_computing.ccbench_arc import ARC, COMMIT
from components.cognitive_computing.ccbench_keys import KEYS
from components.cognitive_computing.test_ccbench_nengo import _corpus, mutant, raw as ng_raw
from core import progress_schema as ps
from core.mission_loader import load_mission
from core.stage_layout import layout_of

ROOT = pathlib.Path(__file__).resolve().parents[2]
DATA = ROOT / "courses" / "cognitive_computing" / "data" / "fsdd"
LABS = ROOT / "labs" / "nengodl"
J, G = ARC.journal, ARC.gates
ENV_PY = os.environ.get("CC_NENGODL_PYTHON")
SPEAKER_CFG = {"stage": "CC15-M7-B2", "view": "speaker", "instance_id": "t_spk"}
TUNE_CFG = {"stage": "CC6-M7-B2", "view": "spatune", "instance_id": "t_dt"}
DEV_SPEAKERS = {"jackson", "nicolas", "theo"}
NEW_SPEAKERS = {"george", "lucas", "yweweler"}


@pytest.fixture(autouse=True)
def _fresh_storage():
    from components.cognitive_computing.aster_testkit import SHARED_BACKEND
    SHARED_BACKEND.reset()
    yield


def _clear() -> None:
    for fn in (S.manifest, S.load_clip, S._clip_features, S.matrix, S.fit_statistics, S._predict):
        fn.cache_clear()


@pytest.fixture
def data_copy(tmp_path, monkeypatch):
    dst = tmp_path / "fsdd"
    shutil.copytree(DATA, dst)
    monkeypatch.setattr(S, "DATA_DIR", dst)
    _clear()
    yield dst
    monkeypatch.undo()
    _clear()


def _text(at) -> str:
    parts = [m.value for m in at.markdown] + [c.value for c in at.caption] + [i.value for i in at.info] + [w.value for w in at.warning] + [s.value for s in at.success] + [e.value for e in at.error]
    parts += [f"{m.label} {m.value}" for m in at.metric]
    return "\n".join(parts)


# ================================================================================================================================================================
#                                                       A. SPEAKER-DISJOINT SPEECH EVALUATION
# ================================================================================================================================================================
def _manifest() -> dict:
    return json.loads((DATA / "MANIFEST.json").read_text(encoding="utf-8"))


def test_the_speaker_split_is_disjoint_complete_balanced_and_documented_in_the_manifest():
    m = _manifest()
    by_role = {}
    for f in m["files"]:
        by_role.setdefault(f["role"], []).append(f)
    assert {r: len(v) for r, v in by_role.items()} == {"fit": 180, "validation": 60, "test": 60, "speaker_test": 90} and m["counts"]["total"] == 390 == len(m["files"])
    sp = {r: {f["speaker"] for f in v} for r, v in by_role.items()}
    assert sp["fit"] == sp["validation"] == sp["test"] == DEV_SPEAKERS and sp["speaker_test"] == NEW_SPEAKERS
    assert not (sp["speaker_test"] & (sp["fit"] | sp["validation"] | sp["test"]))                                      # no speaker overlaps fit/validation (or the recording-split test) with the unseen speakers
    assert m["speaker_test_speakers"] == sorted(NEW_SPEAKERS) or set(m["speaker_test_speakers"]) == NEW_SPEAKERS
    new = by_role["speaker_test"]
    assert {f["index"] for f in new} == {0, 1, 2} and all(0 <= f["index"] <= 4 for f in new)                              # a subset of the upstream test indices
    for d in range(10):
        for s in NEW_SPEAKERS:
            assert sum(1 for f in new if f["digit"] == d and f["speaker"] == s) == 3
    assert {sum(1 for f in new if f["digit"] == d) for d in range(10)} == {9}
    # per-class and per-speaker counts are reported in the data layer too
    assert {r["speaker"]: r["speaker_test"] for r in S.speaker_table()} == {"george": 30, "lucas": 30, "yweweler": 30, "jackson": 0, "nicolas": 0, "theo": 0}
    assert "speaker_test_rule" in m and "never used to fit" in m["speaker_test_rule"] and "all six speakers are male" in m["speaker_test_rule"].lower() or "All six speakers are male" in m["speaker_test_rule"]
    assert "metadata_upstream_v1.0.10.py.txt" == m["speaker_metadata_file"]
    assert hashlib.sha256((DATA / m["speaker_metadata_file"]).read_bytes()).hexdigest() == m["speaker_metadata_sha256"]
    assert m["speaker_metadata"]["george"] == "male, GRC/Greek" and m["upstream_tag"] == "v1.0.10"


def test_the_first_batchs_development_files_and_hashes_are_unchanged_and_every_new_file_matches_its_hash():
    m = _manifest()
    dev = sorted((f["name"], f["sha256"]) for f in m["files"] if f["role"] != "speaker_test")
    assert len(dev) == 300
    assert hashlib.sha256("\n".join(f"{a}:{b}" for a, b in dev).encode()).hexdigest() == _dev_digest()
    for f in m["files"]:
        assert hashlib.sha256((DATA / "recordings" / f["name"]).read_bytes()).hexdigest() == f["sha256"] == O.sha256_of(f["name"]), f["name"]
    assert sorted(p.name for p in (DATA / "recordings").glob("*.wav")) == sorted(f["name"] for f in m["files"])
    txt = (DATA / "ATTRIBUTION.md").read_text(encoding="utf-8")
    for needle in ("george", "lucas", "yweweler", "390 recordings", "byte-identical", "Share-alike", "ShareAlike 4.0"):
        assert needle in txt, needle
    assert "version-specific DOI was not verified" in txt


def _dev_digest() -> str:
    """Digest of the 300 development (name, sha256) pairs, pinned at the first batch: the extension must not have touched them."""
    return "26ddad517f661a1bc754a4d25fa67f1ab7683578c887a4459bfa4461bd796288"


def test_a_tampered_or_inconsistent_speaker_manifest_is_refused(data_copy):
    man = json.loads((data_copy / "MANIFEST.json").read_text(encoding="utf-8"))

    def write(m):
        (data_copy / "MANIFEST.json").write_text(json.dumps(m), encoding="utf-8")
        _clear()

    first_new = next(f for f in man["files"] if f["role"] == "speaker_test")
    cases = {}
    m = copy.deepcopy(man); next(f for f in m["files"] if f["role"] == "speaker_test")["speaker"] = "jackson"; cases["a development speaker among the unseen clips"] = m
    m = copy.deepcopy(man); next(f for f in m["files"] if f["role"] == "fit")["speaker"] = "george"; cases["an unseen speaker among the fitting clips"] = m
    m = copy.deepcopy(man); next(f for f in m["files"] if f["role"] == "speaker_test")["index"] = 7; cases["an unseen clip with a non-test index"] = m
    m = copy.deepcopy(man); m["counts"]["speaker_test"] = 89; cases["wrong unseen count"] = m
    m = copy.deepcopy(man); m["counts"]["total"] = 300; cases["wrong total"] = m
    m = copy.deepcopy(man); m["files"] = [f for f in m["files"] if f["role"] != "speaker_test"]; m["counts"]["speaker_test"] = 0; m["counts"]["total"] = 300; cases["no unseen clips"] = m
    m = copy.deepcopy(man); m["files"] = [f for f in m["files"] if not (f["role"] == "speaker_test" and f["digit"] == 4)]; m["counts"]["speaker_test"] = 81; m["counts"]["total"] = 381; cases["an empty unseen class"] = m
    m = copy.deepcopy(man); next(f for f in m["files"] if f["role"] == "speaker_test")["sha256"] = next(f for f in m["files"] if f["role"] == "fit")["sha256"]; cases["duplicate content"] = m
    m = copy.deepcopy(man); next(f for f in m["files"] if f["role"] == "validation")["speaker"] = "lucas"; cases["a validation speaker that is not a fitting speaker"] = m
    for name, mm in cases.items():
        write(mm)
        with pytest.raises(S.SpeechDataError):
            S.manifest()
        assert name
    write(man)
    S.manifest()
    path = data_copy / "recordings" / first_new["name"]
    b = bytearray(path.read_bytes())
    b[200] ^= 1
    path.write_bytes(bytes(b))
    _clear()
    with pytest.raises(S.SpeechDataError, match="SHA-256"):
        S.evaluate(S.CONFIGS["D"], "speaker_test")
    path.unlink()
    _clear()
    with pytest.raises(S.SpeechDataError, match="missing"):
        S.evaluate(S.CONFIGS["D"], "speaker_test")


def test_the_selection_is_frozen_on_development_validation_and_never_reads_an_unseen_clip(data_copy):
    keys = S.answer_keys()
    best = S.select_config()
    assert best == keys["best"] == "D" and keys["best_val"] == 58                                                      # the first batch's frozen choice, unchanged by the new clips
    for f in S.clips(S.SPEAKER_ROLE):
        (data_copy / "recordings" / f["name"]).unlink()
    _clear()
    again = S.answer_keys()
    assert {a: b for a, b in again.items() if a != "table"} == {a: b for a, b in keys.items() if a != "table"} and S.select_config() == "D"
    assert S.speaker_answer_keys()["new_clips"] == 90.0                                                                # facts of the split come from the manifest, not from the files
    with pytest.raises(S.SpeechDataError):
        S.compare_modes()                                                                                              # only the reporting step needs the unseen clips
    assert S.compare_modes.__code__.co_names.count("select_config") >= 1                                               # the compared configuration is the frozen rule's choice


def test_new_speaker_metrics_equal_the_independent_oracle_for_every_fixed_configuration():
    for name, cfg in S.CONFIGS.items():
        full = S.validate_config(cfg)
        o = O.run(full, "speaker_test")
        p = S.evaluate(cfg, "speaker_test")
        assert p["pred"] == o["pred"] and p["confusion"] == o["confusion"] and p["correct"] == o["correct"], name
        assert p["recall"] == pytest.approx(o["recall"], abs=1e-12) and sum(map(sum, p["confusion"])) == 90 and all(sum(r) == 9 for r in p["confusion"])
    cmp_ = S.compare_modes()
    o_rec, o_spk = O.run(S.validate_config(S.CONFIGS["D"]), "test"), O.run(S.validate_config(S.CONFIGS["D"]), "speaker_test")
    assert cmp_["name"] == "D" and cmp_["record"]["correct"] == o_rec["correct"] and cmp_["speaker"]["correct"] == o_spk["correct"]
    assert cmp_["speaker"]["wilson"] == pytest.approx(R.wilson_interval(o_spk["correct"], 90), abs=1e-12) and cmp_["record"]["wilson"] == pytest.approx(R.wilson_interval(o_rec["correct"], 60), abs=1e-12)
    assert [(r["speaker"], r["correct"], r["n"]) for r in cmp_["speaker"]["per_speaker"]] == [(sp, sum(1 for t, q, f in zip(o_spk["truth"], o_spk["pred"], O.role_names("speaker_test")) if f["speaker"] == sp and t == q), 30)
                                                                                           for sp in sorted(NEW_SPEAKERS)]
    # the unseen speakers use the FITTING clips' standardisation statistics: the transformed fitting clips have mean 0 while the unseen ones do not
    z_fit = S.feature_matrix(S.CONFIGS["D"], "fit")
    z_new = S.feature_matrix(S.CONFIGS["D"], "speaker_test")
    assert np.allclose(z_fit.mean(axis=0), 0.0, atol=1e-9) and not np.allclose(z_new.mean(axis=0), 0.0, atol=1e-2)


def test_the_speaker_gate_keys_are_facts_of_the_split_and_no_result_can_change_them(monkeypatch):
    keys = S.speaker_answer_keys()
    m = _manifest()
    fit_sp = {f["speaker"] for f in m["files"] if f["role"] == "fit"}
    assert keys == {"overlap_record": float(len(fit_sp & {f["speaker"] for f in m["files"] if f["role"] == "test"})), "overlap_new": 0.0, "new_clips": 90.0, "new_per_digit": 9.0, "new_speakers": 3.0}
    assert keys["overlap_record"] == 3.0
    def boom(*a, **k):
        raise AssertionError("a recognition result was computed while checking the gate")
    monkeypatch.setattr(S, "evaluate", boom)
    monkeypatch.setattr(S, "predict_matrix", boom)
    res = G.check("speaker_judge", kit.speaker_sheet(), J.default_journal())
    assert res["passed"], res                                                                                          # the gate passes without any model being built or scored


def test_speaker_gate_right_wrong_and_missing_answers():
    jr = J.default_journal()
    answers = kit.speaker_sheet()
    assert G.check("speaker_judge", answers, jr)["passed"]
    pub = {f["id"]: f for f in ARC.content["gates"]["speaker_judge"]["fields"]}
    assert set(pub) == set(answers) and all(len(o) <= 200 for f in pub.values() for o in f["options"])
    for fid in answers:
        r = G.check("speaker_judge", {a: v for a, v in answers.items() if a != fid}, jr)
        assert not r["passed"] and r["fields"][fid]["state"] == MISSING, fid
        wrong = answers[fid] + 1.0 if pub[fid]["kind"] == "number" else next(o for o in pub[fid]["options"] if o != answers[fid])
        r = G.check("speaker_judge", {**answers, fid: wrong}, jr)
        assert not r["passed"] and r["fields"][fid]["state"] == WRONG and all(r["fields"][o]["state"] == OK for o in answers if o != fid), fid
    text = json.dumps(ARC.content["gates"]["speaker_judge"]["prompt"]) + json.dumps(pub["selection"]["options"][:0])
    assert "55 of 90" not in text and "lower" in ARC.content["gates"]["speaker_judge"]["prompt"] and "no unseen-speaker clip has been scored" in ARC.content["gates"]["speaker_judge"]["prompt"]


def test_the_speaker_stage_hides_every_unseen_result_until_the_gate_passes_then_reveals_both_modes_and_persists():
    cmp_ = S.compare_modes()
    spk_text, rec_text = f"{cmp_['speaker']['correct']} of {cmp_['speaker']['n']}", f"{cmp_['record']['correct']} of {cmp_['record']['n']}"
    at = kit.new_component("ccbench_speech_lab", SPEAKER_CFG, durable=True)
    iid = "t_spk"
    t0 = _text(at)
    assert not at.exception and "not scored or shown yet" in t0 and spk_text not in t0 and "revealed because you passed" not in t0
    assert any("george" in str(d.value.to_dict()) for d in at.dataframe)                                              # the split table is shown: the unseen speakers are named, their scores are not
    good = kit.speaker_sheet()
    kit.fill_gate(at, iid, "speaker_judge", {**good, "overlap_new": 3.0})
    assert not any("Validated" in s.value for s in at.success) and spk_text not in _text(at) and "revealed" not in " ".join(m.value for m in at.markdown if "Both evaluations" in m.value)
    # a real control changes the development validation count
    val = lambda: [m.value for m in at.metric if m.label == "Validation clips right"][0]  # noqa: E731
    assert val() == "55 of 60"
    at.radio(key=f"{iid}__w_family").set_value("energy_zcr").run()
    assert val() == "25 of 60" and spk_text not in _text(at)
    at.radio(key=f"{iid}__w_family").set_value("mfcc").run()
    kit.fill_gate(at, iid, "speaker_judge", good)
    t = _text(at)
    assert any("Validated" in s.value for s in at.success) and "revealed because you passed" in t and spk_text in t and rec_text in t and "Wilson intervals" in t
    assert "You expected: about the same" in t and any("Worked solution" in e.label for e in at.expander)
    assert len(at.get("plotly_chart")) >= 5
    store = at.session_state["ccbench_labbook_store"]
    assert "speaker_judge" in store["gate_evidence"] and set(store["gate_evidence"]["speaker_judge"]["answers"]) == set(good)
    again = kit.new_component("ccbench_speech_lab", SPEAKER_CFG, durable=True)
    assert not again.exception and any("Validated" in s.value for s in again.success) and spk_text in _text(again)


def test_the_speech_check_needs_both_stages_the_record_adds_the_comparison_and_an_older_commit_must_be_redone():
    full = kit.full_bench_journal()
    done = J.record_gate(full, COMMIT, kit.commit_sheet(full))[0]
    assert done["current_stage"] == J.STAGE_FINAL and done["speech_record"]["speaker_comparison"]["unseen_speakers_of"] == 90
    sc = done["speech_record"]["speaker_comparison"]
    cmp_ = S.compare_modes()
    assert sc["unseen_speakers_correct"] == cmp_["speaker"]["correct"] and sc["recording_split_correct"] == cmp_["record"]["correct"] and sc["configuration"] == S.CONFIG_TEXT["D"]
    # a record exported before these stages existed (no speaker_judge, no spatune_judge): the speech and G2-G4 checks are not awarded, so neither is the commit - the effect is explicit and tested
    old = json.loads(J.export_json(done))
    for gid in ("speaker_judge", "spatune_judge"):
        old["gate_evidence"].pop(gid)
    back = J.parse_import(json.dumps(old))["artifact"]
    ce = back["completion_evidence"]
    assert ce["Speech analytics (spoken digits)"] is False and ce["NengoDL laboratories G2 to G4"] is False and ce[J.CHECK_SAVED] is False and back["current_stage"] == J.STAGE_IN_PROGRESS
    assert all(v for k, v in ce.items() if k not in ("Speech analytics (spoken digits)", "NengoDL laboratories G2 to G4", J.CHECK_SAVED))     # every other earned check keeps its credit
    forged = json.loads(J.export_json(done))
    forged["speech_record"]["speaker_comparison"]["unseen_speakers_correct"] = 90
    assert J.parse_import(json.dumps(forged))["artifact"]["speech_record"]["speaker_comparison"]["unseen_speakers_correct"] == cmp_["speaker"]["correct"]     # recomputed, never trusted


def test_the_speaker_stage_is_not_completed_by_legacy_progress_and_migration_still_works():
    ms = load_mission("cognitive_computing", "CC15-M7")
    lay = layout_of(ms.stages)
    assert lay["added"] == [8, 9] and lay["ids"][8:10] == ["CC15-M7-B1", "CC15-M7-B2"] and lay["completion"] == 10 and len(ms.stages) == 11
    s = ms.stages[9]
    assert s["added_in"] == "lab-bench" and s["config"]["view"] == "speaker" and s["component"] == "ccbench_speech_lab" and s["require_completion"] is True
    legacy = {"schema_version": 1, "course_id": "cognitive_computing", "application": "Cognitive Computing", "progress": {"activities": {"CC15-M7": {"stage_index": 8, "completed_stages": list(range(9)), "responses": {}}}}}
    out = ps.remap_payload(legacy, {"CC15-M7": lay})["progress"]["activities"]["CC15-M7"]
    assert out["completed_stages"] == list(range(8)) and out["stage_index"] == 8 and not ({8, 9, 10} & set(out["completed_stages"]))
    after_b1 = {"schema_version": 1, "course_id": "cognitive_computing", "application": "Cognitive Computing",
                "progress": {"activities": {"CC15-M7": {"stage_index": 9, "completed_stages": list(range(9)), "responses": {}, "stage_ids": lay["ids"]}}}}
    out = ps.remap_payload(after_b1, {"CC15-M7": lay})["progress"]["activities"]["CC15-M7"]
    assert out["stage_index"] == 9 and 9 not in out["completed_stages"] and 8 in out["completed_stages"]            # progress saved with the new layout is read by stage identity
    for course in ("machine_learning", "computer_networks", "computer_architecture", "theory_of_computation", "compiler_construction"):
        payload = {"schema_version": 1, "course_id": course, "application": course, "progress": {"activities": {"X-M1": {"stage_index": 2, "completed_stages": [0, 1], "responses": {"a": 1}}}}}
        assert json.dumps(ps.remap_payload(copy.deepcopy(payload), {"CC15-M7": lay}), sort_keys=True) == json.dumps(payload, sort_keys=True)


def test_the_new_speech_code_keeps_the_isolation_and_hygiene_rules():
    code = ("import sys; import components.visualization_registry as r; import components.cognitive_computing.ccbench_speech, components.cognitive_computing.ccbench_speech_lab, components.cognitive_computing.ccbench_nengo_lab; "
            "bad = [m for m in ('nengo', 'nengo_dl', 'tensorflow', 'keras', 'torch', 'scipy', 'librosa', 'soundfile') if m in sys.modules]; print('IMPORTED:' + ','.join(bad))")
    out = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True, timeout=300)
    assert out.stdout.strip().split("IMPORTED:")[-1] in ("", "scipy"), (out.stdout[-300:], out.stderr[-300:])
    for name in ("ccbench_speech", "ccbench_speech_lab"):
        tree = ast.parse((ROOT / "components" / "cognitive_computing" / f"{name}.py").read_text(encoding="utf-8"))
        mods = {a.name.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names} | {(n.module or "").split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
        assert not mods & {"subprocess", "pickle", "socket", "urllib", "requests", "os", "scipy", "librosa", "nengo", "tensorflow"}, (name, mods)


# ================================================================================================================================================================
#                                                       B. G4 DATA EFFECT (spatune)
# ================================================================================================================================================================
REF_PATH = LABS / "reference" / "spa_temporal_tuning_reference.json"
LAB = N.LABS["spatune"]
SCRIPT = LABS / "spa_temporal_tuning.py"


def _ref() -> dict:
    return json.loads(REF_PATH.read_text(encoding="utf-8"))


def _accepted(obj=None) -> dict:
    res = N.validate_result(LAB, json.dumps(obj or _ref()))
    assert res["ok"], res["errors"]
    return res["data"]


def _data(obj=None) -> dict:
    back = N.from_evidence(LAB, N.to_evidence(LAB, _accepted(obj)))
    assert back["ok"], back["errors"]
    return back["data"]


def _script():
    sys.path.insert(0, str(LABS))
    spec = importlib.util.spec_from_file_location("spa_temporal_tuning_script", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_the_reference_result_is_a_real_run_accepted_by_the_app_and_the_oracle_and_the_diagnosis_is_written_down():
    o = _ref()
    assert o["execution_mode"] == "reference_run" and R.nengo_result_ok("spatune", o) and o["versions"]["nengo_dl"] == "3.6.0" and o["fixture_sha256"] == "fb1db20d017c43d21794c01ae8b2142274d294f8b3c0ca84051e74f7c88f8d71"
    d = _accepted()
    assert [c["params"]["extra_cases"] for c in d["candidates"]] == [0, 288, 288] and d["candidates"][0]["params"]["tau_ms"] == d["candidates"][1]["params"]["tau_ms"] == 30
    assert all(c["umse"] > c["vmse"] > 0 for c in d["candidates"])                                                       # the optimised quantity fell for every candidate (reported, not recomputable)
    doc = _script().__doc__
    assert "HYPOTHESIS, written before this script was tuned" in doc and "data-starved" in doc and "Nothing was tuned on the test sequences" in doc
    stage = next(s for s in ARC.content["stages"] if s["design_id"] == "CC6-M7-B2")
    assert "Hypothesis, written before the lab was tuned" in stage["method"] and "Prediction:" in stage["method"] and "Nothing is tuned on the test sequences" in stage["method"]


def test_the_extra_training_sequences_never_duplicate_a_validation_or_test_sequence_and_equal_the_oracle():
    s = _script()
    extra = s.extra_cases(288)
    keys = [(c["a"], c["b"], c["c"], c["q"], c["delay"], c["distractor"]) for c in extra]
    assert len(extra) == 288 and len(set(keys)) == 288 and [(a, b, c, q, d, int(x)) for a, b, c, q, d, x in keys] == [tuple(k[:5]) + (k[5],) for k in R.extra_training_keys(288)] or [tuple(map(int, k)) for k in keys] == [tuple(map(int, k)) for k in R.extra_training_keys(288)]
    rows = R.spatime_rows(13)
    train, val, test = R.spatime_split()
    held = {(rows[i][1], rows[i][2], rows[i][3], rows[i][4], rows[i][5], rows[i][6]) for i in val + test}
    assert not (set(tuple(map(int, k)) for k in keys) & {tuple(map(int, k)) for k in held})                           # no validation or test sequence is duplicated into the training data
    assert s.extra_cases(288)[:50] == s.extra_cases(50)                                                                # deterministic and prefix-stable
    assert s.fixture_sha256(s.make_cases()) == N.time_hash(N.time_cases(13)) == R.spatime_sha(rows)


@pytest.mark.parametrize("name", [n for n in ("unknown mse key", "mse out of range", "mse negative", "mse boolean", "mse text", "mse missing", "pair broken: C1 has extra", "pair broken: C2 other tau", "pair broken: C2 no extra",
                                              "complexity wrong")])
def test_the_data_effect_contract_refuses_malformed_mse_pair_and_complexity_cases(name):
    o = _ref()
    c0, c1 = o["candidates"][0], o["candidates"][1]
    mut = {"unknown mse key": lambda: c0.update({"untrained_val_mse_x": 0.1}), "mse out of range": lambda: c0.update({"val_mse": 9.0}), "mse negative": lambda: c0.update({"val_mse": -0.1}),
           "mse boolean": lambda: c0.update({"val_mse": True}), "mse text": lambda: c0.update({"untrained_val_mse": "low"}), "mse missing": lambda: c0.pop("val_mse"),
           "pair broken: C1 has extra": lambda: c0["params"].update({"extra_cases": 96}), "pair broken: C2 other tau": lambda: c1["params"].update({"tau_ms": 10}),
           "pair broken: C2 no extra": lambda: c1["params"].update({"extra_cases": 0}), "complexity wrong": lambda: c0.update({"complexity": 12})}[name]
    mut()
    res = N.validate_result(LAB, json.dumps(o))
    assert not res["ok"] and res["errors"]
    if name.startswith("pair") or name.startswith("complexity"):
        assert not R.nengo_result_ok("spatune", o)                                                                     # the oracle refuses the structural ones too


def test_the_generic_corpus_of_malformed_results_is_refused_for_the_data_effect_lab():
    for name, fn in _corpus("spatune").items():
        res = N.validate_result(LAB, mutant("spatune", fn))
        assert not res["ok"] and res["errors"], name
    for bad in ("", "not json", "[]", "{}", json.dumps(_ref())[:-1], "[" * 3000 + "]" * 3000):
        assert not N.validate_result(LAB, bad)["ok"]
    assert not N.validate_result(LAB, ng_raw("spatime"))["ok"] and not N.validate_result(N.LABS["spatime"], json.dumps(_ref()))["ok"]      # another lab's file


def test_evidence_round_trips_carries_the_reported_errors_and_refuses_edits():
    ev = N.to_evidence(LAB, _accepted())
    assert all(len(x) <= 200 for x in ev) and any("|m0." in x and "|v0." in x for x in ev if x.startswith("K|")) and len(ev) <= 20
    back = N.from_evidence(LAB, ev)
    assert back["ok"] and N.to_evidence(LAB, back["data"]) == ev and back["data"]["candidates"][1]["vmse"] < back["data"]["candidates"][0]["vmse"]
    k0 = next(i for i, x in enumerate(ev) if x.startswith("K|C1|"))
    for bad in (ev[:k0] + [ev[k0].split("|m")[0]] + ev[k0 + 1:], ev[:k0] + [ev[k0].replace("|v0.", "|v9.", 1)] + ev[k0 + 1:], ev[:k0] + [ev[k0].replace("|m0.", "|m-", 1)] + ev[k0 + 1:]):
        assert not N.from_evidence(LAB, bad)["ok"]
    swapped = [x.replace("|C1|extra_cases=0;", "|C1|extra_cases=96;", 1) for x in ev]
    assert not N.from_evidence(LAB, swapped)["ok"]                                                                     # the stored pair rule is re-checked
    for other in ("tune", "lmu", "spa", "spatime"):
        assert not N.from_evidence(N.LABS[other], ev)["ok"]
    spatime_ev = N.to_evidence(N.LABS["spatime"], N.validate_result(N.LABS["spatime"], ng_raw("spatime"))["data"])
    assert not N.from_evidence(LAB, spatime_ev)["ok"]                                                                  # a G4 evidence set cannot stand in for this lab (no squared errors, other lab key)


def _oracle_keys(obj: dict) -> dict:
    truth = R.LAB_SPEC["spatune"]["truth"]()
    cands = obj["candidates"]
    scores = [R.count_right({r["id"]: r["pred"] for r in c["val_rows"]}, truth) for c in cands]
    sel = cands[R.choose("choice", [(sc, c["complexity"]) for sc, c in zip(scores, cands)])]
    return {"val_best": max(scores), "selected_extra": sel["params"]["extra_cases"], "selected_tau": sel["params"]["tau_ms"], "gain": sel["val_score"] - sel["untrained_val_score"], "val_c1": scores[0],
            "data_effect": scores[1] - scores[0]}


def test_the_answer_keys_equal_an_independent_recomputation_follow_the_result_and_never_read_the_test_outcome():
    obj = _ref()
    keys = N.answer_keys(LAB, _data(obj))
    for fid, want in _oracle_keys(obj).items():
        assert keys[fid][0] == "num" and keys[fid][1] == pytest.approx(want, abs=1e-9), fid
    assert (keys["val_best"][1], keys["data_effect"][1], keys["gain"][1]) == (32.0, 1.0, 1.0)
    d = _data(obj)
    base = N.answer_keys(LAB, d)
    d2 = copy.deepcopy(d)
    for i in d2["final"]["preds"]:
        d2["final"]["preds"][i] = (d2["final"]["preds"][i] + 1) % 8
    d2["final"]["score"] = 0.0
    assert N.answer_keys(LAB, d2) == base                                                                              # no key depends on the test result
    # the other maintainer runs (seeds 4 and 5) give other keys; the keys follow the evidence (validation numbers recorded in the report; checked here only for self-consistency)
    assert set(N.answer_keys(LAB, d)) == {f["id"] for f in KEYS["spatune_judge"]["fields"] if f["key"] is None and f["mode"] != "shape"}


def _answers(obj=None) -> dict:
    d = _data(obj)
    return {**kit.nengo_sheet("spatune_judge", d), "evidence": N.to_evidence(LAB, _accepted(obj))}


def test_the_data_effect_gate_right_wrong_missing_and_foreign_evidence():
    jr = J.default_journal()
    a = _answers()
    assert G.check("spatune_judge", a, jr)["passed"]
    pub = {f["id"]: f for f in ARC.content["gates"]["spatune_judge"]["fields"]}
    assert all(len(o) <= 200 for g in ARC.content["gates"].values() for f in g["fields"] for o in f["options"])        # stored answers are clipped at 200 characters: every option must fit
    for fid in [x for x in a if x != "evidence"]:
        r = G.check("spatune_judge", {k: v for k, v in a.items() if k != fid}, jr)
        assert not r["passed"] and r["fields"][fid]["state"] == MISSING, fid
        wrong = a[fid] + 1.0 if pub[fid]["kind"] == "number" else next(o for o in pub[fid]["options"] if o != a[fid])
        r = G.check("spatune_judge", {**a, fid: wrong}, jr)
        assert not r["passed"] and r["fields"][fid]["state"] == WRONG and all(r["fields"][o]["state"] == OK for o in a if o not in (fid, "evidence")), fid
    for ev in (None, [], ["x"] * 14, a["evidence"][:2] + a["evidence"][3:], list(reversed(a["evidence"]))):
        r = G.check("spatune_judge", {**a, "evidence": ev}, jr)
        assert not r["passed"] and all(x["state"] == MISSING for f, x in r["fields"].items() if f != "evidence")
    spatime = {**kit.nengo_sheet("spatime_judge"), "evidence": kit.nengo_lines("spatime_judge")}
    assert not G.check("spatune_judge", {**a, "evidence": spatime["evidence"]}, jr)["passed"]
    jr2, res = J.record_gate(jr, "spatune_judge", a)
    assert res["passed"] and jr2["gate_evidence"]["spatune_judge"]["answers"]["evidence"] == a["evidence"]
    ef = json.loads(J.export_json(jr2))
    ef["gate_evidence"]["spatune_judge"]["answers"]["evidence"][1] = ef["gate_evidence"]["spatune_judge"]["answers"]["evidence"][1].replace("e8", "e9", 1)
    assert not J.gate_passed(J.parse_import(json.dumps(ef))["artifact"], "spatune_judge")


def test_the_overfitting_demonstration_equals_an_independent_least_squares_fit_and_shows_the_mechanism():
    for n, deg in ((8, 7), (8, 3), (40, 7), (12, 1), (30, 9), (12, 9)):
        r = M.overfit_demo(n, deg)
        rs = np.random.RandomState(4)
        x = (np.arange(n) + 0.5) / n + rs.uniform(-0.25, 0.25, n) / n
        y = np.sin(2 * np.pi * x) + 0.25 * rs.randn(n)
        coef, *_ = np.linalg.lstsq(np.vander(x, min(deg, n - 1) + 1), y, rcond=None)                                   # the same fit by the normal-equation route
        assert r["train_mse"] == pytest.approx(float(np.mean((np.vander(x, len(coef)) @ coef - y) ** 2)), abs=1e-6)
    few, many = M.overfit_demo(8, 7), M.overfit_demo(60, 7)
    assert few["train_mse"] < 0.02 < few["val_mse"] and few["val_mse"] > 5 * few["train_mse"] and many["val_mse"] < few["val_mse"]
    assert M.overfit_demo(8, 3)["val_mse"] < few["val_mse"]
    for bad in ((2, 3), (201, 3), (8, -1), (8, 13), (8.5, 3), (True, 3), (8, None)):
        with pytest.raises(ValueError):
            M.overfit_demo(*bad)


def test_the_data_effect_stage_defaults_reference_labelling_reveal_order_persistence_and_resume():
    at = kit.new_component("ccbench_nengo_lab", TUNE_CFG, durable=True)
    iid = "t_dt"
    t = _text(at)
    assert not at.exception and "No result accepted yet" in t and "revealed because you passed" not in t and "tiny overfitting demonstration" in t
    errs0 = [m.value for m in at.metric if "training points" in m.label.lower() or "error on" in m.label.lower()]
    assert len(errs0) == 2
    at.slider(key=f"{iid}__w_odeg").set_value(2).run()
    errs1 = [m.value for m in at.metric if "error on" in m.label.lower()]
    assert errs1 != errs0 and not at.exception                                                                         # a real control changes the computed errors
    at.radio(key=f"{iid}__w_source").set_value(kit.REFERENCE_CHOICE).run()
    t = _text(at)
    assert "maintainer reference result (analysis only)" in t and "not shown yet" in t and "revealed because you passed" not in t
    assert any("reported by the script" in " ".join(d.value.columns.astype(str)) for d in at.dataframe)
    good = kit.nengo_sheet("spatune_judge")
    kit.fill_gate(at, iid, "spatune_judge", {**good, "data_effect": good["data_effect"] + 2})
    assert not any("Validated" in s.value for s in at.success) and "revealed because you passed" not in _text(at)
    kit.fill_gate(at, iid, "spatune_judge", good)
    t = _text(at)
    assert any("Validated" in s.value for s in at.success) and "revealed because you passed" in t and any("Worked solution" in e.label for e in at.expander)
    again = kit.new_component("ccbench_nengo_lab", TUNE_CFG, durable=True)
    assert not again.exception and "Showing the accepted result stored when you passed this stage" in _text(again) and "revealed because you passed" in _text(again)


def test_the_data_effect_lab_joins_the_g2_to_g4_check_and_the_commit_counts_seven_result_labs():
    names = ARC.content["checks"][7]
    assert names["name"] == "NengoDL laboratories G2 to G4" and names["gates"] == ["lmu_judge", "spa_judge", "spatime_judge", "spatune_judge"]
    ms = load_mission("cognitive_computing", "CC6-M7")
    lay = layout_of(ms.stages)
    assert lay["added"] == [8, 9] and lay["ids"][8:10] == ["CC6-M7-B1", "CC6-M7-B2"] and len(ms.stages) == 11
    full = kit.full_bench_journal()
    sheet = kit.commit_sheet(full)
    assert "of seven" in json.dumps(ARC.content["gates"][COMMIT]["fields"][0]) and sheet["own_runs"] == 0.0
    local = copy.deepcopy(full)
    obj = _ref()
    obj["execution_mode"] = "local_nengodl"
    local["gate_evidence"]["spatune_judge"]["answers"]["evidence"] = N.to_evidence(LAB, N.validate_result(LAB, json.dumps(obj))["data"])
    local = J.recompute(local)
    assert J.gate_passed(local, "spatune_judge") and kit.commit_sheet(local)["own_runs"] == 1.0
    rec = J.record_gate(local, COMMIT, kit.commit_sheet(local))[0]["bench_record"]
    assert rec["own_self_reported_runs"] == 1 and any("own run reported" in r["basis"] for r in rec["labs"] if "effect of training data" in r["lab"])


def test_the_data_effect_script_is_safe_validates_its_options_and_dumps_its_fixture_without_nengodl():
    tree = ast.parse(SCRIPT.read_text(encoding="utf-8"))
    top = {a.name.split(".")[0] for n in tree.body if isinstance(n, ast.Import) for a in n.names} | {(n.module or "").split(".")[0] for n in tree.body if isinstance(n, ast.ImportFrom)}
    assert top <= {"__future__", "json", "sys", "pathlib", "lab_common", "spa_temporal_memory"}, top
    src = SCRIPT.read_text(encoding="utf-8")
    assert "import nengo_dl" in src and src.index("import nengo_dl") > src.index("def run(")
    for n in ast.walk(tree):
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name):
            assert n.func.id not in {"eval", "exec", "compile", "__import__"}
    out = subprocess.run([sys.executable, str(SCRIPT), "--dump-fixture"], capture_output=True, text=True, timeout=120)
    got = json.loads(out.stdout)
    assert out.returncode == 0 and got["fixture_sha256"] == "fb1db20d017c43d21794c01ae8b2142274d294f8b3c0ca84051e74f7c88f8d71" and got["test_ids"] == list(N.LABS["spatune"].split()[2])
    for args in (["--candidates", "5@30,288@30"], ["--candidates", "0@30,0@30"], ["--candidates", "0@30,288@10"], ["--candidates", "0@30"], ["--candidates", "0@30,600@30"], ["--epochs", "99"], ["--candidates", "0@3,96@3"]):
        bad = subprocess.run([sys.executable, str(SCRIPT), *args, "--dump-fixture"], capture_output=True, text=True, timeout=120)
        assert bad.returncode != 0, args


@pytest.mark.skipif(not ENV_PY, reason="CC_NENGODL_PYTHON is not set: the real NengoDL runs need the optional Python 3.10 environment")
def test_a_real_nengodl_run_of_the_data_effect_lab_is_accepted_by_the_app_and_the_oracle_and_the_gate(tmp_path):
    out = tmp_path / "tuning.json"
    proc = subprocess.run([ENV_PY, str(SCRIPT), "--out", str(out), "--candidates", "0@30,96@30", "--epochs", "3", "--seed", "3"], capture_output=True, text=True, timeout=900, cwd=ROOT)
    assert proc.returncode == 0, proc.stderr[-1500:]
    text = out.read_text(encoding="utf-8")
    o = json.loads(text)
    assert o["execution_mode"] == "local_nengodl" and o["versions"]["nengo_dl"] == "3.6.0" and len(o["candidates"]) == 2 and o["candidates"][1]["params"]["extra_cases"] == 96
    res = N.validate_result(LAB, text)
    assert res["ok"], res["errors"]
    assert R.nengo_result_ok("spatune", o)
    for c in o["candidates"]:
        assert 0 < c["untrained_val_mse"] < 1 and 0 < c["val_mse"] < 1 and len(c["loss"]) == 3
    d = N.from_evidence(LAB, N.to_evidence(LAB, res["data"]))["data"]
    answers = {**kit.nengo_sheet("spatune_judge", d), "evidence": N.to_evidence(LAB, res["data"])}
    jr, rec = J.record_gate(J.default_journal(), "spatune_judge", answers)
    assert rec["passed"] and "self-reported, not verified" in jr["nengodl_record"]["spatune"]["credit"]
    print(f"\n[real run] spatune: selected {o['selected']}, validation {[c['val_score'] for c in o['candidates']]}, squared error {[(c['untrained_val_mse'], c['val_mse']) for c in o['candidates']]}, {o['run']['seconds']} s")
