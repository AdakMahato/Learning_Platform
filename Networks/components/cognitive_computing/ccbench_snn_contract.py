"""Lab bench, CLO3 spiking classifier: the strict contract for the result JSON that `labs/nengodl/snn_temporal_order.py` writes, and the compact evidence lines that the lab bench record stores.

TRUST. A result file is self-reported: this module can check that the file is well formed, internally consistent and consistent with the course's own fixture, and it recomputes every metric from the
predictions; it cannot prove that NengoDL ran, or ran on the learner's machine. The course text says so. Nothing in the file is ever executed or opened as a path; the file holds no code and no
binary traces. Unknown keys, unknown versions, booleans where numbers belong, NaN / Infinity, duplicate keys, impossible counts and inconsistent summaries are all refused, and each refusal names
what is wrong.

The record stores only EVIDENCE LINES (a handful of short strings built from validated values), never the uploaded text; on every load the lines are parsed and validated again, so a forged or edited
line cannot add credit (`from_evidence` repeats the same range and consistency checks)."""

from __future__ import annotations

import json
import math
import re
from typing import Any

from components.cognitive_computing import ccbench_snn as S

def _match(pattern, text):
    """re.match with ASCII-only classes: digit and word classes must not accept other scripts' digits or letters in stored evidence."""
    return re.match(pattern, text, re.ASCII)


MAX_BYTES = 40_000
MODES = ("local_nengodl", "reference_run")
APPROVED = {"python": "3.10.", "numpy": "1.23.", "tensorflow": "2.10.", "nengo": "3.2.0", "nengo_dl": "3.6.0"}
TOP_KEYS = {"schema", "lab_id", "task_id", "execution_mode", "seed", "fixture_sha256", "split", "versions", "run", "configs"}
CFG_KEYS = {"name", "neurons_per_channel", "epochs", "learning_rate", "gain", "bias", "untrained_train_accuracy", "train_accuracy", "loss", "mean_test_spikes", "test_correct", "confusion", "predictions"}
ROW_KEYS = {"id", "pred", "margin"}
N_TRAIN, N_TEST = len(S.split_ids()[0]), len(S.split_ids()[1])
MAX_MARGIN = 50.0
MARGIN_TIE = 0.05
MAX_EPOCHS = 12
NAME_RE = r"^[A-Za-z0-9]{1,12}$"
VERSION_RE = r"^[0-9][0-9A-Za-z.+\-]{0,23}$"
HOST_RE = r"^[ -~]{1,200}$"


class _Dupes(Exception):
    pass


def _pairs(pairs):
    keys = [k for k, _ in pairs]
    if len(keys) != len(set(keys)):
        raise _Dupes("a key appears twice in the same object")
    return dict(pairs)


def _num(v: Any, lo: float, hi: float, what: str, errs: list[str]) -> float | None:
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        errs.append(f"{what} must be a number (a boolean or text was found)")
        return None
    if not math.isfinite(v):
        errs.append(f"{what} must be finite")
        return None
    if not lo <= v <= hi:
        errs.append(f"{what} must be between {lo:g} and {hi:g}")
        return None
    return float(v)


def _int(v: Any, lo: int, hi: int, what: str, errs: list[str]) -> int | None:
    if isinstance(v, bool) or not isinstance(v, int):
        errs.append(f"{what} must be a whole number")
        return None
    if not lo <= v <= hi:
        errs.append(f"{what} must be between {lo} and {hi}")
        return None
    return int(v)


def _count(frac: Any, n: int, what: str, errs: list[str]) -> int | None:
    x = _num(frac, 0.0, 1.0, what, errs)
    if x is None:
        return None
    k = round(x * n)
    if abs(x * n - k) > 0.02:
        errs.append(f"{what} must be a whole number of cases out of {n}")
        return None
    return k


def _keys(obj: Any, allowed: set[str], where: str, errs: list[str]) -> bool:
    if not isinstance(obj, dict):
        errs.append(f"{where} must be an object")
        return False
    extra, missing = sorted(set(obj) - allowed), sorted(allowed - set(obj))
    if extra:
        errs.append(f"{where} has unknown key(s): {', '.join(map(str, extra[:4]))}")
    if missing:
        errs.append(f"{where} is missing key(s): {', '.join(missing[:4])}")
    return not extra and not missing


def parse_json(raw: Any) -> Any:
    if isinstance(raw, (dict, list)):
        return raw
    data = raw if isinstance(raw, bytes) else str(raw).encode("utf-8")
    if len(data) > MAX_BYTES:
        raise ValueError(f"the file is too large (limit {MAX_BYTES // 1000} KB)")
    try:
        return json.loads(data.decode("utf-8"), object_pairs_hook=_pairs, parse_constant=lambda c: (_ for _ in ()).throw(ValueError(f"the number {c} is not allowed")))
    except _Dupes as e:
        raise ValueError(str(e)) from None
    except (UnicodeDecodeError, json.JSONDecodeError, RecursionError) as e:
        raise ValueError(f"this is not valid JSON ({type(e).__name__})") from None


def _check_versions(v: Any, errs: list[str]) -> dict | None:
    if not _keys(v, set(APPROVED), "versions", errs):
        return None
    out = {}
    for k, want in APPROVED.items():
        s = v[k]
        if not isinstance(s, str) or not _match(VERSION_RE, s):
            errs.append(f"versions.{k} must be a version string")
            continue
        ok = s == want if want.count(".") == 2 and not want.endswith(".") else s.startswith(want)
        if not ok:
            errs.append(f"versions.{k} is {s!r}: this lab is specified for the approved environment ({k} {want}{'x' if want.endswith('.') else ''}); other versions are not accepted")
        out[k] = s
    return out


def _check_config(c: Any, idx: int, seed: int, labels: dict[int, int], test_ids: list[int], errs: list[str]) -> dict | None:
    where = f"configs[{idx}]"
    if not _keys(c, CFG_KEYS, where, errs):
        return None
    start = len(errs)
    name = c["name"]
    if not isinstance(name, str) or not _match(NAME_RE, name):
        errs.append(f"{where}.name must be 1-12 letters or digits")
    neurons = _int(c["neurons_per_channel"], 1, 64, f"{where}.neurons_per_channel", errs)
    epochs = _int(c["epochs"], 1, MAX_EPOCHS, f"{where}.epochs", errs)
    lr = _num(c["learning_rate"], 1e-6, 1.0, f"{where}.learning_rate", errs)
    gain = _num(c["gain"], 0.1, 10.0, f"{where}.gain", errs)
    bias = _num(c["bias"], 0.0, 0.95, f"{where}.bias", errs)
    untrained = _count(c["untrained_train_accuracy"], N_TRAIN, f"{where}.untrained_train_accuracy", errs)
    train = _count(c["train_accuracy"], N_TRAIN, f"{where}.train_accuracy", errs)
    spikes = _num(c["mean_test_spikes"], 0.0, 5000.0, f"{where}.mean_test_spikes", errs)
    loss = c["loss"]
    losses: list[float] = []
    if not isinstance(loss, list) or (epochs is not None and len(loss) != epochs):
        errs.append(f"{where}.loss must be a list with one value per epoch")
    else:
        for k, v in enumerate(loss):
            x = _num(v, 0.0, 100.0, f"{where}.loss[{k}]", errs)
            if x is not None:
                losses.append(x)
    rows = c["predictions"]
    preds: dict[int, int] = {}
    margins: dict[int, float] = {}
    if not isinstance(rows, list) or len(rows) != N_TEST:
        errs.append(f"{where}.predictions must hold exactly {N_TEST} rows, one per held-out case")
    else:
        seen = []
        for k, r in enumerate(rows):
            if not _keys(r, ROW_KEYS, f"{where}.predictions[{k}]", errs):
                continue
            i = _int(r["id"], 0, S.N_CASES - 1, f"{where}.predictions[{k}].id", errs)
            p = _int(r["pred"], 0, 1, f"{where}.predictions[{k}].pred", errs)
            m = _num(r["margin"], -MAX_MARGIN, MAX_MARGIN, f"{where}.predictions[{k}].margin", errs)
            if i is None or p is None or m is None:
                continue
            seen.append(i)
            if (1 if m > 0 else 0) != p:
                errs.append(f"{where}.predictions[{k}]: pred {p} does not match the sign of margin {m:g} (pred is 1 exactly when the margin is positive)")
            preds[i], margins[i] = p, round(m, 4)
        if sorted(seen) != sorted(test_ids) or len(set(seen)) != len(seen):
            errs.append(f"{where}.predictions must cover each held-out case exactly once (duplicate, missing or training ids found)")
        elif seen != test_ids:
            errs.append(f"{where}.predictions must list the held-out cases in id order")
    if len(errs) > start:
        return None
    summary = S.summarise(preds, margins, labels)
    claimed = c["confusion"]
    ok_shape = isinstance(claimed, list) and len(claimed) == 2 and all(isinstance(r, list) and len(r) == 2 and all(isinstance(v, int) and not isinstance(v, bool) for v in r) for r in claimed)
    if not ok_shape:
        errs.append(f"{where}.confusion must be a 2 x 2 list of whole numbers")
        return None
    if claimed != summary["confusion"]:
        errs.append(f"{where}.confusion {claimed} disagrees with the predictions, which give {summary['confusion']}")
    tc = _int(c["test_correct"], 0, N_TEST, f"{where}.test_correct", errs)
    if tc is not None and tc != summary["correct"]:
        errs.append(f"{where}.test_correct is {tc} but the predictions give {summary['correct']}")
    if len(errs) > start:
        return None
    return {"name": name, "neurons": neurons, "epochs": epochs, "lr": lr, "gain": gain, "bias": bias, "untrained": untrained, "train": train, "loss": [round(x, 4) for x in losses],
            "spikes": round(spikes, 3), "preds": preds, "margins": margins}


def validate_result(raw: Any) -> dict[str, Any]:
    """Validate an uploaded or pasted result. Returns {"ok", "errors", "data"}; `data` is the normalised result (or None)."""
    errs: list[str] = []
    try:
        obj = parse_json(raw)
    except ValueError as e:
        return {"ok": False, "errors": [str(e)], "data": None}
    if not _keys(obj, TOP_KEYS, "the file", errs):
        return {"ok": False, "errors": errs[:8], "data": None}
    if obj["schema"] != S.SCHEMA:
        errs.append(f"schema must be {S.SCHEMA!r}")
    if obj["lab_id"] != S.LAB_ID:
        errs.append(f"lab_id must be {S.LAB_ID!r}: this file belongs to a different lab")
    if obj["task_id"] != S.TASK_ID:
        errs.append(f"task_id must be {S.TASK_ID!r}")
    if obj["execution_mode"] not in MODES:
        errs.append(f"execution_mode must be one of {', '.join(MODES)}")
    seed = _int(obj["seed"], 0, 999, "seed", errs)
    versions = _check_versions(obj["versions"], errs)
    split = obj["split"]
    if _keys(split, {"train_n", "test_n"}, "split", errs) and (split["train_n"], split["test_n"]) != (N_TRAIN, N_TEST):
        errs.append(f"split must be train_n {N_TRAIN} and test_n {N_TEST}")
    run = obj["run"]
    seconds, host = None, None
    if _keys(run, {"seconds", "host"}, "run", errs):
        seconds = _num(run["seconds"], 0.001, 3600.0, "run.seconds", errs)
        host = run["host"]
        if not isinstance(host, str) or not _match(HOST_RE, host):
            errs.append("run.host must be short printable text")
    if seed is None or errs:
        return {"ok": False, "errors": errs[:8], "data": None}
    cases = S.make_cases(seed)
    if obj["fixture_sha256"] != S.fixture_sha256(cases):
        errs.append("fixture_sha256 does not match this course's fixture for that seed: the file was produced for a different task or seed")
        return {"ok": False, "errors": errs[:8], "data": None}
    labels = {c["id"]: c["label"] for c in cases}
    test_ids = S.split_ids()[1]
    cfgs = obj["configs"]
    if not isinstance(cfgs, list) or len(cfgs) != 2:
        return {"ok": False, "errors": errs + ["configs must hold exactly two configurations (the lab compares two designs)"], "data": None}
    out = []
    for k, c in enumerate(cfgs):
        d = _check_config(c, k, seed, labels, test_ids, errs)
        out.append(d)
    if not errs and len({d["name"] for d in out}) != 2:
        errs.append("the two configurations must have different names")
    if errs:
        return {"ok": False, "errors": errs[:8], "data": None}
    return {"ok": True, "errors": [], "data": {"mode": obj["execution_mode"], "seed": seed, "versions": versions, "seconds": round(seconds, 2), "host": host, "configs": out}}


# --- compact evidence lines ----------------------------------------------------------------------------------------------------------------------------------
def _f(x: float) -> str:
    return f"{x:g}"


def to_evidence(data: dict) -> list[str]:
    v = data["versions"]
    lines = [f"SNN1|{data['mode']}|s{data['seed']}|py{v['python']}|np{v['numpy']}|ne{v['nengo']}|nd{v['nengo_dl']}|tf{v['tensorflow']}|{_f(data['seconds'])}s"]
    for c in data["configs"]:
        bits = "".join(str(c["preds"][i]) for i in S.split_ids()[1])
        lines.append(f"C|{c['name']}|n{c['neurons']}|e{c['epochs']}|lr{_f(c['lr'])}|g{_f(c['gain'])}|b{_f(c['bias'])}|tr{c['train']}|ut{c['untrained']}|sp{_f(c['spikes'])}|p{bits}")
        lines.append(f"L|{c['name']}|" + ",".join(f"{x:.3f}" for x in c["loss"]))
        lines.append(f"M|{c['name']}|" + ",".join(f"{c['margins'][i]:.2f}" for i in S.split_ids()[1]))
    return lines


_HEAD = (r"^SNN1\|(local_nengodl|reference_run)\|s(\d{1,3})\|py([0-9A-Za-z.+\-]+)\|np([0-9A-Za-z.+\-]+)\|ne([0-9A-Za-z.+\-]+)\|nd([0-9A-Za-z.+\-]+)\|tf([0-9A-Za-z.+\-]+)\|([0-9.e+\-]+)s$")
_CFG = (r"^C\|([A-Za-z0-9]{1,12})\|n(\d+)\|e(\d+)\|lr([0-9.e+\-]+)\|g([0-9.e+\-]+)\|b([0-9.e+\-]+)\|tr(\d+)\|ut(\d+)\|sp([0-9.e+\-]+)\|p([01]{24})$")


def from_evidence(lines: Any) -> dict[str, Any]:
    """Parse and re-validate stored evidence lines. Returns {"ok", "errors", "data"} with the same normalised shape as `validate_result` (margins at two decimals)."""
    errs: list[str] = []
    if not isinstance(lines, list) or not 4 <= len(lines) <= 20 or not all(isinstance(x, str) and len(x) <= 200 for x in lines):
        return {"ok": False, "errors": ["the stored result evidence is missing or malformed"], "data": None}
    m = _match(_HEAD, lines[0])
    if not m:
        return {"ok": False, "errors": ["the stored result header is malformed"], "data": None}
    mode, seed = m.group(1), int(m.group(2))
    versions = dict(zip(("python", "numpy", "nengo", "nengo_dl", "tensorflow"), m.groups()[2:7]))
    for k, want in APPROVED.items():
        s = versions[k]
        ok = s == want if want.count(".") == 2 and not want.endswith(".") else s.startswith(want)
        if not ok:
            errs.append(f"stored version {k} {s!r} is not an approved version")
    try:
        seconds = float(m.group(8))
    except ValueError:
        seconds = -1.0
    if not 0.001 <= seconds <= 3600 or not math.isfinite(seconds):
        errs.append("stored run time is out of range")
    labels = {c["id"]: c["label"] for c in S.make_cases(seed)}
    test_ids = S.split_ids()[1]
    rest = lines[1:]
    if len(rest) != 6:
        return {"ok": False, "errors": errs + ["the stored evidence must describe exactly two configurations"], "data": None}
    cfgs = []
    for k in (0, 1):
        cm, lm, mm = _match(_CFG, rest[3 * k]), rest[3 * k + 1], rest[3 * k + 2]
        if not cm:
            return {"ok": False, "errors": errs + [f"stored configuration line {k + 1} is malformed"], "data": None}
        name, neurons, epochs, lr, gain, bias, tr, ut, sp, bits = cm.groups()
        if not lm.startswith(f"L|{name}|") or not mm.startswith(f"M|{name}|"):
            return {"ok": False, "errors": errs + [f"stored loss or margin line {k + 1} does not belong to configuration {name}"], "data": None}
        try:
            loss = [float(x) for x in lm.split("|", 2)[2].split(",")]
            margins_l = [float(x) for x in mm.split("|", 2)[2].split(",")]
            vals = dict(lr=float(lr), gain=float(gain), bias=float(bias), sp=float(sp))
        except ValueError:
            return {"ok": False, "errors": errs + [f"stored numbers of configuration {name} are malformed"], "data": None}
        e2: list[str] = []
        _int(int(neurons), 1, 64, "neurons", e2)
        _int(int(epochs), 1, MAX_EPOCHS, "epochs", e2)
        _num(vals["lr"], 1e-6, 1.0, "lr", e2)
        _num(vals["gain"], 0.1, 10.0, "gain", e2)
        _num(vals["bias"], 0.0, 0.95, "bias", e2)
        _num(vals["sp"], 0.0, 5000.0, "spikes", e2)
        if not (0 <= int(tr) <= N_TRAIN and 0 <= int(ut) <= N_TRAIN):
            e2.append("train counts out of range")
        if len(loss) != int(epochs) or not all(math.isfinite(x) and 0 <= x <= 100 for x in loss):
            e2.append("loss values are out of range")
        if len(margins_l) != N_TEST or not all(math.isfinite(x) and abs(x) <= MAX_MARGIN for x in margins_l):
            e2.append("margins are out of range")
        preds = {i: int(b) for i, b in zip(test_ids, bits)}
        margins = dict(zip(test_ids, [round(x, 2) for x in margins_l]))
        if not e2 and any((1 if margins[i] > 0 else 0) != preds[i] and abs(margins[i]) >= 0.01 for i in test_ids):
            e2.append("a stored margin disagrees with its prediction")
        if e2:
            return {"ok": False, "errors": errs + [f"configuration {name}: " + "; ".join(e2)], "data": None}
        cfgs.append({"name": name, "neurons": int(neurons), "epochs": int(epochs), "lr": vals["lr"], "gain": vals["gain"], "bias": vals["bias"], "untrained": int(ut), "train": int(tr),
                     "loss": [round(x, 4) for x in loss], "spikes": round(vals["sp"], 3), "preds": preds, "margins": margins})
    if len({c["name"] for c in cfgs}) != 2:
        errs.append("the two stored configurations must have different names")
    if errs:
        return {"ok": False, "errors": errs, "data": None}
    return {"ok": True, "errors": [], "data": {"mode": mode, "seed": seed, "versions": versions, "seconds": round(seconds, 2), "host": "", "configs": cfgs, "labels": labels}}


# --- the numbers the gate asks for, recomputed from the evidence ------------------------------------------------------------------------------------------------
def config_summary(data: dict, k: int) -> dict:
    labels = {c["id"]: c["label"] for c in S.make_cases(data["seed"])}
    c = data["configs"][k]
    return S.summarise(c["preds"], c["margins"], labels)


MARGIN_OPTIONS = {"first": "The first configuration (A)", "second": "The second configuration (B)", "equal": "They are equal within 0.05"}


def margin_better(data: dict) -> str:
    d = config_summary(data, 1)["mean_margin"] - config_summary(data, 0)["mean_margin"]
    return "second" if d > MARGIN_TIE else "first" if d < -MARGIN_TIE else "equal"


def answer_keys(data: dict) -> dict[str, Any]:
    """The accepted value of every result-dependent gate field (the learner's own result decides the answers)."""
    a, b = config_summary(data, 0), config_summary(data, 1)
    spikes_a, spikes_b = data["configs"][0]["spikes"], data["configs"][1]["spikes"]
    return {"correct_first": float(a["correct"]), "correct_second": float(b["correct"]), "missed_class1_first": float(a["confusion"][1][0]), "wilson_low_second": b["wilson"][0],
            "margin_better": margin_better(data), "spike_ratio": (spikes_b / spikes_a) if spikes_a > 0 else None}
