"""Lab bench, measured inference latency (CC15-M8-B1): the strict contract for the JSON that `labs/edge_ai/latency_benchmark.py` writes, compact evidence lines for the lab bench record, the fixed
network and its five implementations (recomputed here to check sizes and fidelity), and the answer keys of a FIXED scenario.

TRUST. A result file is self-reported: this module can check that it is well formed, that its fixture hash is the course's, that the raw per-block times are plausible and complete, and that every summary number
recomputes from them; it can NOT prove that the script ran, or ran on the machine named in the file. Timings are never used as answer keys, so the gate does not depend on the learner's host. Unknown keys, duplicate
keys, booleans where numbers belong, NaN / Infinity, negative or absurd times, missing or reordered repetitions, wrong counts, a wrong fixture hash and summaries that do not recompute are all refused with a named
reason. The lab bench record stores only short evidence lines (raw block times plus a few facts), validated again on every load.

UNITS. Block time = nanoseconds for one call that evaluates all 256 inputs. Per-example latency here is always the AVERAGE derived from block time (median block / 256), never a measured single-request latency; the
95th percentile is a percentile of block times (linear interpolation between order statistics), not of single requests. Energy is not measured anywhere: the energy-unit (EU) estimates of the energy lab are an assumed
teaching proxy and are unrelated to these timings."""

from __future__ import annotations

import hashlib
import json
import math
import re
from typing import Any

from components.cognitive_computing import ccbench_snn_contract as SC

def _match(pattern, text):
    """re.match with ASCII-only classes: digit and word classes must not accept other scripts' digits or letters in stored evidence."""
    return re.match(pattern, text, re.ASCII)


SCHEMA, LAB_ID, TASK_ID = "ccbench.edge.v1", "cc15_edge_latency", "fixed_inference_latency_v1"
MODES = ("local_benchmark", "reference_run")
N_EXAMPLES = 256
MIN_BLOCKS, MAX_BLOCKS, MIN_WARMUP, MAX_WARMUP = 10, 30, 1, 20
MAX_BYTES = 80_000
MIN_NS, MAX_NS = 100, 5_000_000_000
VARIANTS = ("dense_numpy_f64", "zeroed_numpy_f64", "dense_python_f64", "quant_python_int8", "sparse_python_f64")
VARIANT_TEXT = {"dense_numpy_f64": "Dense, NumPy, 64-bit", "zeroed_numpy_f64": "25 % of weights zeroed, NumPy (zeros still multiplied)", "dense_python_f64": "Dense, plain Python, 64-bit",
                "quant_python_int8": "8-bit integer weights, plain Python", "sparse_python_f64": "Pruned, plain Python, pruned weights skipped"}
SHORT = {"dense_numpy_f64": "NumPy dense", "zeroed_numpy_f64": "NumPy zeroed", "dense_python_f64": "Python dense", "quant_python_int8": "Python int8", "sparse_python_f64": "Python sparse"}
W = [0.4873737892177099, -1.5462217554582702, -1.2019469841486523, -7.32451545475094, 5.398741656539898, 3.4335222311611444, -0.9518391431472086, 2.3183479508476372]
BH = [0.32482638105366596, -0.5689644033745043, 0.9865890673623396, -0.29633166001452166, -0.34454038025985073, -0.7821488928707319, 0.4275642595914882, -0.09296109352036044]
V = [0.16724684634986464, 0.06839621876554197, 0.1892069182507021, -0.19886138173435478, 0.22959623119487252, -0.032393535178209136, 0.3374318338791863, -0.020231515514596912]
C = 0.2718694917615439
VZ = [0.0, 0.0, 0.1892069182507021, -0.19886138173435478, 0.22959623119487252, 0.0, 0.3374318338791863, 0.0]
QW = [8, -27, -21, -127, 94, 60, -17, 40]
SW = 0.05767335003740898
QV = [63, 26, 71, -75, 86, -12, 127, -8]
SV = 0.0026569435738518607
TOP_KEYS = {"schema", "lab_id", "task_id", "execution_mode", "fixture_sha256", "workload", "environment", "timer_overhead_ns", "variants"}
WORK_KEYS = {"examples", "blocks", "warmup", "timer", "unit", "order"}
ENV_KEYS = {"python", "numpy", "system", "machine", "processor", "platform", "cpu_count", "target", "target_label", "thread_env"}
VAR_KEYS = {"id", "samples", "summary", "size_bytes", "macs_per_example", "max_abs_error", "mse_vs_target"}
SUM_KEYS = {"median_ns", "p95_ns", "min_ns", "max_ns", "per_example_median_ns"}
PRINTABLE = r"^[ -~]{1,%d}$"
THREAD_RE = r"^OMP_NUM_THREADS=[!-~]{1,12},OPENBLAS_NUM_THREADS=[!-~]{1,12},MKL_NUM_THREADS=[!-~]{1,12}$"


# ================================================================ the fixed network and its implementations ===============================================================
def inputs() -> list[float]:
    return [-1.0 + 2.0 * i / (N_EXAMPLES - 1) for i in range(N_EXAMPLES)]


def target(x: float) -> float:
    return 0.5 + 0.25 * math.sin(math.pi * x) + 0.08 * math.cos(2 * math.pi * x)


def fixture_text() -> str:
    parts = [f"{name}={','.join(repr(v) for v in vals)}" for name, vals in (("W", W), ("BH", BH), ("V", V), ("C", [C]), ("VZ", VZ), ("QW", QW), ("SW", [SW]), ("QV", QV), ("SV", [SV]))]
    return ";".join(parts) + f";N={N_EXAMPLES}"


def fixture_sha256() -> str:
    return hashlib.sha256(fixture_text().encode("ascii")).hexdigest()


def active_units() -> list[int]:
    return [j for j in range(8) if W[j] != 0.0 and VZ[j] != 0.0]


def outputs(name: str) -> list[float]:
    """The outputs of an implementation on the 256 fixed inputs (plain Python: the same arithmetic as the script's loops, so the sums are added in the same order)."""
    tanh = math.tanh
    xs = inputs()
    if name in ("dense_numpy_f64", "dense_python_f64"):
        return [sum([V[j] * tanh(W[j] * x + BH[j]) for j in range(8)], 0.0) + C for x in xs]
    if name == "zeroed_numpy_f64":
        return [sum([VZ[j] * tanh(W[j] * x + BH[j]) for j in range(8)], 0.0) + C for x in xs]
    if name == "quant_python_int8":
        out = []
        for x in xs:
            s = 0.0
            for j in range(8):
                s += QV[j] * tanh(SW * (QW[j] * x) + BH[j])
            out.append(SV * s + C)
        return out
    if name == "sparse_python_f64":
        act = active_units()
        folded = C + sum(VZ[j] * tanh(BH[j]) for j in range(8) if W[j] == 0.0 and VZ[j] != 0.0)
        out = []
        for x in xs:
            acc = folded
            for j in act:
                acc += VZ[j] * tanh(W[j] * x + BH[j])
            out.append(acc)
        return out
    raise KeyError(name)


def facts(name: str) -> dict[str, int]:
    """Size in bytes of the numbers that must be stored and multiply-adds per example (documented, not measured)."""
    n = len(active_units())
    return {"dense_numpy_f64": {"size_bytes": 200, "macs_per_example": 16}, "zeroed_numpy_f64": {"size_bytes": 200, "macs_per_example": 16}, "dense_python_f64": {"size_bytes": 200, "macs_per_example": 16},
            "quant_python_int8": {"size_bytes": 104, "macs_per_example": 16}, "sparse_python_f64": {"size_bytes": (3 * n + 1) * 8, "macs_per_example": 2 * n}}[name]


def fidelity(name: str) -> dict[str, float]:
    base, ys, xs = outputs("dense_numpy_f64"), outputs(name), inputs()
    return {"max_abs_error": max(abs(a - b) for a, b in zip(ys, base)), "mse_vs_target": sum((y - target(x)) ** 2 for x, y in zip(xs, ys)) / len(xs)}


def nonzero_weights(name: str) -> int:
    """Non-zero weights among the 16 W and V entries."""
    if name == "sparse_python_f64" or name == "zeroed_numpy_f64":
        return sum(1 for v in W + VZ if v != 0.0)
    if name == "quant_python_int8":
        return sum(1 for v in QW + QV if v != 0)
    return sum(1 for v in W + V if v != 0.0)


# ================================================================ summaries (the one definition used by the page, the evidence and the tests) ===================================
def percentile(values: list[float], p: float) -> float:
    """Linear interpolation between order statistics: position (n - 1) p of the sorted values."""
    s = sorted(values)
    pos = (len(s) - 1) * p
    lo = int(math.floor(pos))
    hi = min(lo + 1, len(s) - 1)
    return s[lo] + (s[hi] - s[lo]) * (pos - lo)


def summarise(samples: list[int]) -> dict[str, float]:
    med = percentile(samples, 0.5)
    return {"median_ns": round(med, 1), "p95_ns": round(percentile(samples, 0.95), 1), "min_ns": min(samples), "max_ns": max(samples), "per_example_median_ns": round(med / N_EXAMPLES, 2)}


def spread(samples: list[int]) -> dict[str, float]:
    """Run-to-run variation across blocks: interquartile range and the coefficient of variation of the block times."""
    q1, q3 = percentile(samples, 0.25), percentile(samples, 0.75)
    mean = sum(samples) / len(samples)
    sd = math.sqrt(sum((v - mean) ** 2 for v in samples) / len(samples))
    return {"iqr_ns": q3 - q1, "cv": sd / mean if mean else 0.0}


# ================================================================ the result contract =====================================================================================
def _parse(raw: Any) -> Any:
    if isinstance(raw, (dict, list)):
        return raw
    data = raw if isinstance(raw, bytes) else str(raw).encode("utf-8")
    if len(data) > MAX_BYTES:
        raise ValueError(f"the file is too large (limit {MAX_BYTES // 1000} KB)")
    try:
        return json.loads(data.decode("utf-8"), object_pairs_hook=SC._pairs, parse_constant=lambda c: (_ for _ in ()).throw(ValueError(f"the number {c} is not allowed")))
    except SC._Dupes as e:
        raise ValueError(str(e)) from None
    except (UnicodeDecodeError, json.JSONDecodeError, RecursionError) as e:
        raise ValueError(f"this is not valid JSON ({type(e).__name__})") from None


def _text(v: Any, pattern: str, what: str, errs: list[str], n: int = 120) -> str | None:
    if not isinstance(v, str) or not _match(pattern % n if "%d" in pattern else pattern, v):
        errs.append(f"{what} must be printable text of 1 to {n} characters")
        return None
    return v


def validate_result(raw: Any) -> dict[str, Any]:
    errs: list[str] = []
    try:
        obj = _parse(raw)
    except ValueError as e:
        return {"ok": False, "errors": [str(e)], "data": None}
    if not SC._keys(obj, TOP_KEYS, "the file", errs):
        return {"ok": False, "errors": errs[:8], "data": None}
    if obj["schema"] != SCHEMA:
        errs.append(f"schema must be {SCHEMA!r}")
    if obj["lab_id"] != LAB_ID:
        errs.append(f"lab_id must be {LAB_ID!r}: this file belongs to a different lab")
    if obj["task_id"] != TASK_ID:
        errs.append(f"task_id must be {TASK_ID!r}")
    if obj["execution_mode"] not in MODES:
        errs.append(f"execution_mode must be one of {', '.join(MODES)}")
    if obj["fixture_sha256"] != fixture_sha256():
        errs.append("fixture_sha256 is not the hash of the course's network and inputs: this file was produced for a different fixture")
    wl, blocks, warmup = obj["workload"], None, None
    if SC._keys(wl, WORK_KEYS, "workload", errs):
        if wl["examples"] != N_EXAMPLES or isinstance(wl["examples"], bool):
            errs.append(f"workload.examples must be {N_EXAMPLES}")
        blocks = SC._int(wl["blocks"], MIN_BLOCKS, MAX_BLOCKS, "workload.blocks", errs)
        warmup = SC._int(wl["warmup"], MIN_WARMUP, MAX_WARMUP, "workload.warmup", errs)
        for k, want in (("timer", "time.perf_counter_ns"), ("unit", "ns"), ("order", "rotating")):
            if wl[k] != want:
                errs.append(f"workload.{k} must be {want!r}")
    env = obj["environment"]
    env_out: dict[str, Any] = {}
    if SC._keys(env, ENV_KEYS, "environment", errs):
        for k, pat, n in (("python", r"^3\.\d{1,2}\.\d{1,3}$", 12), ("numpy", r"^\d{1,2}\.\d{1,2}\.\d{1,3}$", 12), ("system", PRINTABLE, 30), ("machine", PRINTABLE, 30), ("processor", PRINTABLE, 60),
                          ("platform", PRINTABLE, 120), ("target_label", PRINTABLE, 40)):
            env_out[k] = _text(env[k], pat, f"environment.{k}", errs, n)
        env_out["cpu_count"] = SC._int(env["cpu_count"], 0, 4096, "environment.cpu_count", errs)
        if env["target"] not in ("host", "edge"):
            errs.append("environment.target must be 'host' or 'edge'")
        elif env["target"] == "host" and env["target_label"] != "this host":
            errs.append("environment.target_label must be 'this host' when target is 'host'")
        env_out["target"] = env["target"]
        env_out["thread_env"] = env["thread_env"] if isinstance(env["thread_env"], str) and _match(THREAD_RE, env["thread_env"]) else None
        if env_out["thread_env"] is None:
            errs.append("environment.thread_env must list OMP_NUM_THREADS, OPENBLAS_NUM_THREADS and MKL_NUM_THREADS")
    overhead = SC._int(obj["timer_overhead_ns"], 0, 1_000_000, "timer_overhead_ns", errs)
    rows = obj["variants"]
    out_variants = []
    if not isinstance(rows, list) or len(rows) != len(VARIANTS):
        errs.append(f"variants must list exactly {len(VARIANTS)} implementations, in the fixed order")
    elif blocks is not None:
        for idx, (row, vid) in enumerate(zip(rows, VARIANTS)):
            where = f"variants[{idx}]"
            if not SC._keys(row, VAR_KEYS, where, errs):
                continue
            if row["id"] != vid:
                errs.append(f"{where}.id must be {vid!r} (the order and the names are fixed)")
                continue
            smp = row["samples"]
            if not isinstance(smp, list) or len(smp) != blocks:
                errs.append(f"{where}.samples must hold exactly {blocks} block times (workload.blocks)")
                continue
            vals, ok = [], True
            for r, s in enumerate(smp):
                if not SC._keys(s, {"rep", "ns"}, f"{where}.samples[{r}]", errs):
                    ok = False
                    break
                if isinstance(s["rep"], bool) or s["rep"] != r:
                    errs.append(f"{where}.samples[{r}].rep must be {r}: the repetitions must be complete and in run order")
                    ok = False
                    break
                v = SC._int(s["ns"], MIN_NS, MAX_NS, f"{where}.samples[{r}].ns", errs)
                if v is None:
                    ok = False
                    break
                vals.append(v)
            if not ok:
                continue
            want = summarise(vals)
            sm = row["summary"]
            if SC._keys(sm, SUM_KEYS, f"{where}.summary", errs):
                for k, tol in (("median_ns", 0.06), ("p95_ns", 0.06), ("per_example_median_ns", 0.006), ("min_ns", 0), ("max_ns", 0)):
                    got = sm[k]
                    if isinstance(got, bool) or not isinstance(got, (int, float)) or not math.isfinite(got) or abs(got - want[k]) > tol:
                        errs.append(f"{where}.summary.{k} does not match the block times in the file (the course recomputes it)")
            fa, fi = facts(vid), fidelity(vid)
            for k in ("size_bytes", "macs_per_example"):
                if isinstance(row[k], bool) or row[k] != fa[k]:
                    errs.append(f"{where}.{k} is not what the fixed network needs for this implementation")
            for k in ("max_abs_error", "mse_vs_target"):
                got = row[k]
                if isinstance(got, bool) or not isinstance(got, (int, float)) or not math.isfinite(got) or abs(got - fi[k]) > 1e-9:
                    errs.append(f"{where}.{k} does not match the outputs of the fixed network (the course recomputes it)")
            out_variants.append({"id": vid, "samples": vals, "summary": want, "spread": spread(vals)})
    if errs:
        return {"ok": False, "errors": errs[:10], "data": None}
    return {"ok": True, "errors": [], "data": {"mode": obj["execution_mode"], "blocks": blocks, "warmup": warmup, "overhead": overhead, "env": env_out, "variants": out_variants}}


# ================================================================ evidence lines ==========================================================================================
def to_evidence(data: dict) -> list[str]:
    e = data["env"]
    lines = [f"EB1|edge|{data['mode']}|b{data['blocks']}|w{data['warmup']}|o{data['overhead']}|py{e['python']}|np{e['numpy']}|c{e['cpu_count']}|{e['target']}",
             "H|" + "|".join(re.sub(r"[|]", "/", str(e[k]))[:34] for k in ("system", "machine", "processor", "target_label"))]
    for v in data["variants"]:
        for part, chunk in enumerate((v["samples"][:15], v["samples"][15:])):
            if chunk:
                lines.append(f"T|{v['id']}|{part}|" + ",".join(str(x) for x in chunk))
    return lines


def from_evidence(lines: Any) -> dict[str, Any]:
    bad = lambda msg: {"ok": False, "errors": [msg], "data": None}  # noqa: E731
    if not isinstance(lines, list) or not 7 <= len(lines) <= 14 or not all(isinstance(x, str) and len(x) <= 200 for x in lines):
        return bad("the stored result evidence is missing or malformed")
    m = _match(r"^EB1\|edge\|(local_benchmark|reference_run)\|b(\d{1,2})\|w(\d{1,2})\|o(\d{1,7})\|py(3\.\d{1,2}\.\d{1,3})\|np(\d{1,2}\.\d{1,2}\.\d{1,3})\|c(\d{1,4})\|(host|edge)$", lines[0])
    if not m:
        return bad("the stored result header is malformed")
    mode, blocks, warmup, overhead, py, npv, cpus, target = m.group(1), int(m.group(2)), int(m.group(3)), int(m.group(4)), m.group(5), m.group(6), int(m.group(7)), m.group(8)
    if not (MIN_BLOCKS <= blocks <= MAX_BLOCKS and MIN_WARMUP <= warmup <= MAX_WARMUP):
        return bad("the stored block or warm-up count is out of range")
    h = _match(r"^H\|([ -~]{1,34})\|([ -~]{1,34})\|([ -~]{1,34})\|([ -~]{1,34})$", lines[1])
    if not h or (target == "host" and h.group(4) != "this host"):
        return bad("the stored host line is malformed")
    expect = 2 + len(VARIANTS) * (1 if blocks <= 15 else 2)
    if len(lines) != expect:
        return bad("the stored evidence does not hold the block times of every implementation")
    pos, variants = 2, []
    for vid in VARIANTS:
        vals = []
        for part in range(1 if blocks <= 15 else 2):
            t = _match(rf"^T\|{vid}\|{part}\|([0-9,]+)$", lines[pos])
            if not t:
                return bad(f"the stored block times of {vid} are malformed")
            vals += [int(x) for x in t.group(1).split(",") if x != ""]
            pos += 1
        if len(vals) != blocks or not all(MIN_NS <= x <= MAX_NS for x in vals):
            return bad(f"the stored block times of {vid} are incomplete or out of range")
        variants.append({"id": vid, "samples": vals, "summary": summarise(vals), "spread": spread(vals)})
    env = {"python": py, "numpy": npv, "cpu_count": cpus, "target": target, "system": h.group(1), "machine": h.group(2), "processor": h.group(3), "target_label": h.group(4)}
    return {"ok": True, "errors": [], "data": {"mode": mode, "blocks": blocks, "warmup": warmup, "overhead": overhead, "env": env, "variants": variants}}


# ================================================================ the fixed scenario of the gate ==========================================================================
# Hypothetical timings, printed in the gate's prompt: 8 block times (ns) of one implementation, and the median of another. They are NOT from any host; no answer key reads a learner's file.
SCENARIO_BLOCKS = (118_000, 121_000, 119_500, 150_000, 118_800, 120_200, 119_000, 123_000)
SCENARIO_OTHER_MEDIAN_NS = 61_000.0


def scenario_keys() -> dict[str, float]:
    med = percentile(list(SCENARIO_BLOCKS), 0.5)
    return {"median_us": med / 1000.0, "per_example_ns": med / N_EXAMPLES, "p95_us": percentile(list(SCENARIO_BLOCKS), 0.95) / 1000.0, "ratio": med / SCENARIO_OTHER_MEDIAN_NS}


def model_keys() -> dict[str, float]:
    """Deterministic facts of the fixed network that the gate asks about (no timing involved)."""
    return {"nonzero_pruned": float(nonzero_weights("sparse_python_f64")), "int8_bytes": float(facts("quant_python_int8")["size_bytes"]), "quant_max_err": fidelity("quant_python_int8")["max_abs_error"],
            "sparse_units": float(len(active_units())), "zeroed_max_err": fidelity("zeroed_numpy_f64")["max_abs_error"]}


def answer_keys() -> dict[str, tuple]:
    """{field id: (mode, key, tolerance)} for the numeric fields of the gate: all from the fixed scenario and the fixed network."""
    s, m = scenario_keys(), model_keys()
    return {"scn_median": ("num", s["median_us"], 0.0005), "scn_per_example": ("num", s["per_example_ns"], 0.5), "scn_p95": ("num", s["p95_us"], 0.05), "scn_ratio": ("num", s["ratio"], 0.01),
            "units_kept": ("num", m["sparse_units"], 0.0), "int8_bytes": ("num", m["int8_bytes"], 0.0), "quant_error": ("num", m["quant_max_err"], 0.0005), "zeroed_error": ("num", m["zeroed_max_err"], 0.0005)}


# ================================================================ the pruning explorer (no timing) ========================================================================
def prune_k(k: int) -> dict[str, Any]:
    """Zero the k smallest-magnitude entries of W and V (ties: W before V, then by index), as the pruning lab does; report what a loop that skips them still has to do, and the outputs' error against the dense network."""
    if isinstance(k, bool) or not isinstance(k, int) or not 0 <= k <= 16:
        raise ValueError("k must be a whole number from 0 to 16")
    items = sorted([(abs(v), 0, i) for i, v in enumerate(W)] + [(abs(v), 1, i) for i, v in enumerate(V)])
    zero = {(layer, i) for _a, layer, i in items[:k]}
    w = [0.0 if (0, i) in zero else W[i] for i in range(8)]
    v = [0.0 if (1, i) in zero else V[i] for i in range(8)]
    active = [j for j in range(8) if w[j] != 0.0 and v[j] != 0.0]
    folded = C + sum(v[j] * math.tanh(BH[j]) for j in range(8) if w[j] == 0.0 and v[j] != 0.0)
    out = []
    for x in inputs():
        acc = folded
        for j in active:
            acc += v[j] * math.tanh(w[j] * x + BH[j])
        out.append(acc)
    base = outputs("dense_numpy_f64")
    return {"k": k, "nonzero": 16 - k, "units_evaluated": len(active), "macs": 2 * len(active), "max_abs_error": max(abs(a - b) for a, b in zip(out, base)),
            "mse_vs_target": sum((y - target(x)) ** 2 for x, y in zip(inputs(), out)) / N_EXAMPLES, "w": w, "v": v}
