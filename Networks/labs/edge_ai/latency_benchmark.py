"""CC15-M8 laboratory: measured inference latency of one small fixed network, in five implementations, on the machine that runs this script.

Run it with any Python 3.10+ that has NumPy (the course's own environment is fine; no NengoDL, no TensorFlow, nothing to install):

    python labs/edge_ai/latency_benchmark.py --out latency_result.json

WHAT IS TIMED. A fixed network (the Arc 5 teaching network: 1 input, 8 tanh hidden units, 1 linear output; 16 weights plus 9 biases) is evaluated on 256 fixed inputs x = -1 + 2 i / 255. One BLOCK is one
call that evaluates all 256 inputs. Each block is timed with two calls of `time.perf_counter_ns()` around the call, and only the difference means anything. Nothing else is inside the timed region: no imports, no
training, no file or console output, no conversion of the inputs (they are prepared before timing). The garbage collector is paused while blocks run. Every implementation first runs WARM-UP blocks (not
recorded), then BLOCKS recorded blocks; in recorded block r the implementations run in a rotated order (the first one moves by one place per block) so that slow drifts of the machine do not always hit the same one.

FIVE IMPLEMENTATIONS (same network, same inputs, same outputs up to the stated differences):
* `dense_numpy_f64`   - vectorised NumPy, 64-bit floats, every weight used.
* `zeroed_numpy_f64`  - the same NumPy code with the 4 smallest-magnitude weights set to zero (25 % pruned). Zeros are still stored and still multiplied: nothing is skipped.
* `dense_python_f64`  - plain Python loops, 64-bit floats, every weight used (the scalar baseline).
* `quant_python_int8` - plain Python loops with 8-bit integer weights and one scale per tensor (the quantization scheme of the course's quantization lab); the scales are applied on the fly.
* `sparse_python_f64` - plain Python loops over the pruned network that really skip pruned weights: a hidden unit whose output weight was pruned is never evaluated, and a unit whose input weight was pruned is
  folded into the output bias once, before timing.

WHAT IS REPORTED. For every implementation the raw per-block times (ns), the summary the course recomputes from them (median, 95th percentile by linear interpolation, minimum, maximum, and the median divided by
256 = the AVERAGE per-example latency derived from block time), the size in bytes of the numbers that must be stored, the multiply-adds per example, and the fidelity of its outputs (largest absolute difference
from `dense_numpy_f64`, and the mean squared error against the target 0.5 + 0.25 sin(pi x) + 0.08 cos(2 pi x)). The p95 is a percentile of BLOCK means, not of single-request latencies. The result also records
the host (operating system, machine, processor name, CPU count, Python and NumPy versions, thread environment variables) and the cost of the timer itself.

HONEST LIMITS. These are timings of this tiny network on THIS machine, in Python; they say nothing about another device, another model size or physical energy. A smaller file or fewer operations is not
a faster program, and a result file is self-reported evidence the course cannot verify. Say where you ran it with --target host (default) or --target edge --target-label "Raspberry Pi 4": the label is your
declaration, not a measurement."""

from __future__ import annotations

import argparse
import gc
import hashlib
import json
import math
import os
import platform
import sys
import time

import numpy as np

SCHEMA, LAB_ID, TASK_ID = "ccbench.edge.v1", "cc15_edge_latency", "fixed_inference_latency_v1"
N_EXAMPLES = 256
DEFAULT_BLOCKS, MIN_BLOCKS, MAX_BLOCKS = 30, 10, 30
DEFAULT_WARMUP, MIN_WARMUP, MAX_WARMUP = 5, 1, 20
VARIANTS = ("dense_numpy_f64", "zeroed_numpy_f64", "dense_python_f64", "quant_python_int8", "sparse_python_f64")
W = [0.4873737892177099, -1.5462217554582702, -1.2019469841486523, -7.32451545475094, 5.398741656539898, 3.4335222311611444, -0.9518391431472086, 2.3183479508476372]
BH = [0.32482638105366596, -0.5689644033745043, 0.9865890673623396, -0.29633166001452166, -0.34454038025985073, -0.7821488928707319, 0.4275642595914882, -0.09296109352036044]
V = [0.16724684634986464, 0.06839621876554197, 0.1892069182507021, -0.19886138173435478, 0.22959623119487252, -0.032393535178209136, 0.3374318338791863, -0.020231515514596912]
C = 0.2718694917615439
VZ = [0.0, 0.0, 0.1892069182507021, -0.19886138173435478, 0.22959623119487252, 0.0, 0.3374318338791863, 0.0]      # the 4 smallest-magnitude weights (all in V) set to zero
QW = [8, -27, -21, -127, 94, 60, -17, 40]
SW = 0.05767335003740898
QV = [63, 26, 71, -75, 86, -12, 127, -8]
SV = 0.0026569435738518607
ENV_VARS = ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")


def inputs() -> list[float]:
    return [-1.0 + 2.0 * i / (N_EXAMPLES - 1) for i in range(N_EXAMPLES)]


def target(x: float) -> float:
    return 0.5 + 0.25 * math.sin(math.pi * x) + 0.08 * math.cos(2 * math.pi * x)


def fixture_text() -> str:
    parts = [f"{name}={','.join(repr(v) for v in vals)}" for name, vals in (("W", W), ("BH", BH), ("V", V), ("C", [C]), ("VZ", VZ), ("QW", QW), ("SW", [SW]), ("QV", QV), ("SV", [SV]))]
    return ";".join(parts) + f";N={N_EXAMPLES}"


def fixture_sha256() -> str:
    return hashlib.sha256(fixture_text().encode("ascii")).hexdigest()


# ------------------------------------------------------------------------------------------------------------------------------------------------ the five implementations
def make_variants():
    w, bh, v, c = np.array(W), np.array(BH), np.array(V), C
    vz = np.array(VZ)
    xs_np = np.array(inputs())
    xs = inputs()
    tanh = math.tanh
    active = [j for j in range(8) if W[j] != 0.0 and VZ[j] != 0.0]
    folded = C + sum(VZ[j] * tanh(BH[j]) for j in range(8) if W[j] == 0.0 and VZ[j] != 0.0)
    sparse_w = [W[j] for j in active]
    sparse_b = [BH[j] for j in active]
    sparse_v = [VZ[j] for j in active]
    n_active = len(active)

    def dense_numpy_f64():
        return np.tanh(xs_np[:, None] * w[None, :] + bh[None, :]) @ v + c

    def zeroed_numpy_f64():
        return np.tanh(xs_np[:, None] * w[None, :] + bh[None, :]) @ vz + c

    def dense_python_f64():
        out = []
        for x in xs:
            acc = C
            for j in range(8):
                acc += V[j] * tanh(W[j] * x + BH[j])
            out.append(acc)
        return out

    def quant_python_int8():
        out = []
        for x in xs:
            s = 0.0
            for j in range(8):
                s += QV[j] * tanh(SW * (QW[j] * x) + BH[j])
            out.append(SV * s + C)
        return out

    def sparse_python_f64():
        out = []
        for x in xs:
            acc = folded
            for j in range(n_active):
                acc += sparse_v[j] * tanh(sparse_w[j] * x + sparse_b[j])
            out.append(acc)
        return out
    return {"dense_numpy_f64": dense_numpy_f64, "zeroed_numpy_f64": zeroed_numpy_f64, "dense_python_f64": dense_python_f64, "quant_python_int8": quant_python_int8, "sparse_python_f64": sparse_python_f64}


def facts() -> dict[str, dict]:
    """Size in bytes of the numbers that must be stored, and multiply-adds per example, for each implementation (documented, not measured)."""
    n_active = sum(1 for j in range(8) if W[j] != 0.0 and VZ[j] != 0.0)
    return {
        "dense_numpy_f64": {"size_bytes": 25 * 8, "macs_per_example": 16},
        "zeroed_numpy_f64": {"size_bytes": 25 * 8, "macs_per_example": 16},
        "dense_python_f64": {"size_bytes": 25 * 8, "macs_per_example": 16},
        "quant_python_int8": {"size_bytes": 16 * 1 + 2 * 8 + 9 * 8, "macs_per_example": 16},
        "sparse_python_f64": {"size_bytes": (3 * n_active + 1) * 8, "macs_per_example": 2 * n_active},       # kept units: input weight, output weight, bias; plus the folded output bias
    }


def fidelity(outputs: dict) -> dict[str, dict]:
    base = [float(v) for v in outputs["dense_numpy_f64"]]
    xs = inputs()
    out = {}
    for name, ys in outputs.items():
        ys = [float(v) for v in ys]
        out[name] = {"max_abs_error": max(abs(a - b) for a, b in zip(ys, base)), "mse_vs_target": sum((y - target(x)) ** 2 for x, y in zip(xs, ys)) / len(xs)}
    return out


# ------------------------------------------------------------------------------------------------------------------------------------------------ the measurement
def summarise(samples: list[int]) -> dict:
    s = sorted(samples)
    n = len(s)

    def pct(p):
        pos = (n - 1) * p
        lo = int(math.floor(pos))
        hi = min(lo + 1, n - 1)
        return s[lo] + (s[hi] - s[lo]) * (pos - lo)
    return {"median_ns": round(pct(0.5), 1), "p95_ns": round(pct(0.95), 1), "min_ns": s[0], "max_ns": s[-1], "per_example_median_ns": round(pct(0.5) / N_EXAMPLES, 2)}


def timer_overhead_ns(repeats: int = 2001) -> int:
    d = []
    for _ in range(repeats):
        a = time.perf_counter_ns()
        b = time.perf_counter_ns()
        d.append(b - a)
    d.sort()
    return int(d[len(d) // 2])


def measure(blocks: int, warmup: int) -> dict:
    fns = make_variants()
    names = list(VARIANTS)
    outputs = {n: fns[n]() for n in names}                                              # one untimed call each: the outputs used for the fidelity figures
    for _ in range(warmup):
        for n in names:
            fns[n]()
    samples = {n: [] for n in names}
    was = gc.isenabled()
    gc.collect()
    gc.disable()
    try:
        for r in range(blocks):
            order = names[r % len(names):] + names[:r % len(names)]
            for n in order:
                f = fns[n]
                t0 = time.perf_counter_ns()
                f()
                t1 = time.perf_counter_ns()
                samples[n].append(t1 - t0)
    finally:
        if was:
            gc.enable()
    return {"samples": samples, "outputs": outputs}


def environment(args) -> dict:
    return {"python": platform.python_version(), "numpy": np.__version__, "system": platform.system()[:30], "machine": platform.machine()[:30], "processor": (platform.processor() or "unknown")[:60],
            "platform": platform.platform()[:120], "cpu_count": os.cpu_count() or 0, "target": args.target, "target_label": (args.target_label if args.target == "edge" else "this host")[:40],
            "thread_env": ",".join(f"{k}={os.environ.get(k, 'unset')}" for k in ENV_VARS)[:120]}


def build(args, m: dict, overhead: int) -> dict:
    fac, fid = facts(), fidelity(m["outputs"])
    variants = []
    for n in VARIANTS:
        smp = [int(v) for v in m["samples"][n]]
        variants.append({"id": n, "samples": [{"rep": i, "ns": v} for i, v in enumerate(smp)], "summary": summarise(smp), "size_bytes": fac[n]["size_bytes"], "macs_per_example": fac[n]["macs_per_example"],
                         "max_abs_error": round(fid[n]["max_abs_error"], 12), "mse_vs_target": round(fid[n]["mse_vs_target"], 12)})
    return {"schema": SCHEMA, "lab_id": LAB_ID, "task_id": TASK_ID, "execution_mode": args.mode, "fixture_sha256": fixture_sha256(),
            "workload": {"examples": N_EXAMPLES, "blocks": args.blocks, "warmup": args.warmup, "timer": "time.perf_counter_ns", "unit": "ns", "order": "rotating"}, "environment": environment(args),
            "timer_overhead_ns": overhead, "variants": variants}


def parse(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--out", default="latency_result.json")
    p.add_argument("--blocks", type=int, default=DEFAULT_BLOCKS, help=f"recorded blocks per implementation ({MIN_BLOCKS}..{MAX_BLOCKS})")
    p.add_argument("--warmup", type=int, default=DEFAULT_WARMUP, help=f"warm-up blocks per implementation ({MIN_WARMUP}..{MAX_WARMUP})")
    p.add_argument("--mode", default="local_benchmark", choices=("local_benchmark", "reference_run"), help="reference_run is for the maintainer's reference result only")
    p.add_argument("--target", default="host", choices=("host", "edge"), help="where you are running: a general host, or an edge device that you declare")
    p.add_argument("--target-label", default="", help="your name for the edge device (required with --target edge); a declaration, not a measurement")
    p.add_argument("--dump-fixture", action="store_true", help="print the fixture hash and the outputs' summary and exit (no timing)")
    a = p.parse_args(argv)
    if not MIN_BLOCKS <= a.blocks <= MAX_BLOCKS:
        p.error(f"blocks must be between {MIN_BLOCKS} and {MAX_BLOCKS}")
    if not MIN_WARMUP <= a.warmup <= MAX_WARMUP:
        p.error(f"warmup must be between {MIN_WARMUP} and {MAX_WARMUP}")
    if a.target == "edge" and not (a.target_label and all(32 <= ord(ch) < 127 for ch in a.target_label) and len(a.target_label) <= 40):
        p.error("--target edge needs --target-label with 1 to 40 printable ASCII characters")
    return a


def main(argv=None) -> int:
    a = parse(argv)
    if a.dump_fixture:
        print(json.dumps({"fixture_sha256": fixture_sha256(), "examples": N_EXAMPLES, "variants": list(VARIANTS), "facts": facts()}))
        return 0
    overhead = timer_overhead_ns()
    result = build(a, measure(a.blocks, a.warmup), overhead)
    with open(a.out, "w", encoding="utf-8") as fh:
        json.dump(result, fh, indent=1)
        fh.write("\n")
    rows = "; ".join(f"{v['id']}: median {v['summary']['median_ns'] / 1000:.1f} us per block ({v['summary']['per_example_median_ns']:.0f} ns per example)" for v in result["variants"])
    print(f"wrote {a.out}: {rows}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
