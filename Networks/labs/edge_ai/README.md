# Measured inference latency (CC15-M8-B1)

`latency_benchmark.py` times one small fixed network (the Arc 5 teaching network: 1 input, 8 tanh hidden units, 1 output) on 256 fixed inputs in five implementations, on the machine that runs it:

| Id | What it is |
|---|---|
| `dense_numpy_f64` | vectorised NumPy, 64-bit floats, every weight used |
| `zeroed_numpy_f64` | the same NumPy code with the 4 smallest-magnitude weights zeroed (25 % pruned); zeros are still multiplied |
| `dense_python_f64` | plain Python loops, every weight used |
| `quant_python_int8` | plain Python loops, 8-bit integer weights with one scale per tensor (the quantization lab's scheme) |
| `sparse_python_f64` | plain Python loops over the pruned network that really skip pruned weights |

Requirements: Python 3.10 or later and NumPy (the course's own environment is fine). Nothing to install, no network, no files read.

    python labs/edge_ai/latency_benchmark.py --out latency_result.json
    python labs/edge_ai/latency_benchmark.py --out latency_result.json --blocks 30 --warmup 5
    python labs/edge_ai/latency_benchmark.py --out latency_result.json --target edge --target-label "Raspberry Pi 4"

* One **block** is one call that evaluates all 256 inputs, timed by two `time.perf_counter_ns()` reads; only the difference means anything. Warm-up blocks are not recorded; the recorded blocks rotate the order of the implementations; the garbage collector is paused; nothing but the call is inside the timed region.
* The JSON holds every raw block time, the summary the course recomputes from them (median, 95th percentile by linear interpolation between sorted block times, min, max, and median / 256 = the *average* per-example latency derived from block time), size in stored bytes, multiply-adds per example, fidelity (largest difference from `dense_numpy_f64`; mean squared error against the target), the host (OS, machine, processor, CPU count, Python and NumPy versions, thread environment variables) and the timer's own overhead. The p95 is a percentile of **block** times, not of single requests.
* `--target edge --target-label "..."` is your **declaration** that you ran it on an edge device; the course cannot verify it. Without it the run is a general-host run.
* `--mode reference_run` is for the maintainer's reference result only; `reference/latency_reference.json` is the output of this script on the maintainer's machine (Windows, Python 3.11, NumPy 2.4.6) - a general host, not an edge device.

Honest limits: timings of one tiny network on one machine, in Python; they say nothing about another device, a larger model or compiled code, and nothing about energy. A smaller file or fewer multiply-adds is not by itself a faster program. A result file is self-reported evidence the course cannot verify.
