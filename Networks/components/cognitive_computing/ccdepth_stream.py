"""Depth stage CC15-M1-D1: the same analytics in one batch and in chunks, with memory and work counters and a numerical agreement check.

A deterministic generator produces N synthetic sensor rows (an integer reading in thousandths of a unit, for one of eight sensors; a few rows are anomalies). `batch_stats` loads every row
into memory and computes the statistics in two passes. `stream_stats` reads the rows chunk by chunk, keeps one chunk in memory at a time and merges each chunk's summary into running totals
(the pairwise merge of Chan, Golub and LeVeque for the variance). A third, naive variance (mean of squares minus square of the mean) shows why a streaming update must be numerically stable.
Counters are exact and deterministic: rows held at once, passes, row visits, merges. They are not timings and not bytes. This is a teaching-scale demonstration of the *method*; it is not
a distributed platform, and it says nothing about disk, network, fault tolerance or throughput at production scale."""

from __future__ import annotations

import math
from functools import lru_cache
from typing import Iterator

N_ROWS = 60_000
SENSORS = 8
CHUNKS = (500, 2_000, 10_000, 60_000)
OFFSETS = (0, 1_000, 1_000_000, 1_000_000_000)
ANOMALY_MILLI = 40_000                       # a reading more than 40 units above the offset counts as an anomaly
METHODS = ("stable", "naive")
_A, _C, _M = 1103515245, 12345, 2 ** 31


def rows(n: int = N_ROWS, offset: int = 0) -> Iterator[tuple[int, int]]:
    """(sensor, reading in thousandths of a unit). Deterministic: the same arguments always give the same rows."""
    state = 20240601
    for i in range(n):
        state = (_A * state + _C) % _M
        noise = ((state >> 8) % 24001) - 12000
        bias = (i % SENSORS - 3) * 500
        spike = 60_000 if (state >> 4) % 400 == 0 else 0
        yield i % SENSORS, offset * 1000 + noise + bias + spike


def _summary(chunk: list[tuple[int, int]]) -> tuple[int, float, float]:
    """(count, mean, sum of squared deviations) of one chunk by two passes in memory."""
    n = len(chunk)
    mean = sum(v for _, v in chunk) / (1000.0 * n)
    m2 = sum((v / 1000.0 - mean) ** 2 for _, v in chunk)
    return n, mean, m2


def _merge(a: tuple[int, float, float], b: tuple[int, float, float]) -> tuple[int, float, float]:
    na, ma, m2a = a
    nb, mb, m2b = b
    if na == 0:
        return b
    n = na + nb
    d = mb - ma
    return n, ma + d * nb / n, m2a + m2b + d * d * na * nb / n


def _finish(total: tuple[int, float, float], per_sensor: list[list[int]], anomalies: int, offset: int) -> dict:
    n, mean, m2 = total
    return {"n": n, "mean": mean, "variance": m2 / (n - 1), "anomalies": anomalies, "sensor_count": [c for c, _ in per_sensor],
            "sensor_mean": [s / (1000.0 * c) for c, s in per_sensor]}


def batch_stats(n: int = N_ROWS, offset: int = 0) -> dict:
    data = list(rows(n, offset))                       # every row held at once
    total = _summary(data)
    per = [[0, 0] for _ in range(SENSORS)]
    anomalies = 0
    for sensor, v in data:
        per[sensor][0] += 1
        per[sensor][1] += v
        if v - offset * 1000 > ANOMALY_MILLI:
            anomalies += 1
    out = _finish(total, per, anomalies, offset)
    out["counters"] = {"peak_rows_held": len(data), "passes": 2, "row_visits": 3 * len(data), "merges": 0, "chunks": 1}
    return out


def stream_stats(chunk_size: int, n: int = N_ROWS, offset: int = 0) -> dict:
    if chunk_size < 1:
        raise ValueError("chunk size must be at least 1")
    total = (0, 0.0, 0.0)
    per = [[0, 0] for _ in range(SENSORS)]
    anomalies = merges = chunks = peak = 0
    chunk: list[tuple[int, int]] = []

    def flush() -> None:
        nonlocal total, merges, chunks, peak, anomalies
        if not chunk:
            return
        peak = max(peak, len(chunk))
        chunks += 1
        if total[0]:
            merges += 1
        total = _merge(total, _summary(chunk))
        for sensor, v in chunk:
            per[sensor][0] += 1
            per[sensor][1] += v
            if v - offset * 1000 > ANOMALY_MILLI:
                anomalies += 1
        chunk.clear()

    for r in rows(n, offset):
        chunk.append(r)
        if len(chunk) == chunk_size:
            flush()
    flush()
    out = _finish(total, per, anomalies, offset)
    out["counters"] = {"peak_rows_held": peak, "passes": 1, "row_visits": 3 * n, "merges": merges, "chunks": chunks}
    return out


def naive_variance(n: int = N_ROWS, offset: int = 0) -> float:
    """One pass keeping only the running sum and sum of squares: variance = (sum x^2 - (sum x)^2 / n) / (n - 1). Cheap, and numerically unsafe when the mean is large next to the spread."""
    s = s2 = 0.0
    for _, v in rows(n, offset):
        x = v / 1000.0
        s += x
        s2 += x * x
    return (s2 - s * s / n) / (n - 1)


@lru_cache(maxsize=64)
def compare(chunk_size: int, offset: int) -> dict:
    b = batch_stats(N_ROWS, offset)
    s = stream_stats(chunk_size, N_ROWS, offset)
    nv = naive_variance(N_ROWS, offset)
    rel = lambda x, y: abs(x - y) / max(abs(y), 1e-300)                    # noqa: E731
    return {"batch": b, "stream": s, "naive_variance": nv,
            "agree": {"count_exact": b["n"] == s["n"] and b["sensor_count"] == s["sensor_count"] and b["anomalies"] == s["anomalies"],
                      "mean_rel": rel(s["mean"], b["mean"]), "variance_rel": rel(s["variance"], b["variance"]), "naive_variance_rel": rel(nv, b["variance"]),
                      "sensor_mean_rel": max(rel(x, y) for x, y in zip(s["sensor_mean"], b["sensor_mean"]))}}


def ratio_held(chunk_size: int) -> float:
    return N_ROWS / min(chunk_size, N_ROWS)
