"""Depth stage CC16-M8-D1: choosing and combining the analytics tools of the course, with numbers from their own engines.

Five workloads from Arcs 14 and 15, each with two candidate tools that the learner has already operated in earlier stages: spike detection in a sensor stream (median/MAD rule or mean +- 3 sigma),
a one-step and a six-step forecast (last value or linear trend), a lamp-panel image pipeline on an edge camera (the stage CC15-M6-D1 pipelines) and the choice of evidence modules under a compute
budget (the Arc 15 fusion engine). Each result is computed by the course's engine on its fixed teaching data; nothing is a measurement of a real device and no tool is best in general."""

from __future__ import annotations

from components.cognitive_computing import cc15_model as M15
from components.cognitive_computing import ccdepth_image as IMG

SPIKES = {13, 14, 15}                           # the true anomalies in the sensor stream `cc15_model.BASE`
TOOLS = {"mad": "median/MAD rule", "sigma": "mean ± 3σ rule", "naive": "naive last value", "linear": "linear trend",
         "p1": "raw bright threshold (P1)", "p3": "background-subtracted dark threshold (P3)", "stream+image": "stream + image", "stream+audio": "stream + audio"}
WORKLOADS = {"w1": "Find a run of three spike readings in the temperature stream", "w2": "Forecast the next reading, one step ahead", "w3": "Forecast six steps ahead",
             "w4": "Read the lamp panel on the edge camera (2 operations per pixel)", "w5": "Choose the evidence modules to run within a budget of 35 compute units"}
BUDGET = 35


def spikes(window: int = 6) -> dict:
    """Both detectors on the stream: indices flagged, true spikes found (of 3) and false alarms."""
    rf, _ = M15.robust_flags(M15.BASE, w=window)
    mf = M15.mean_sigma_flags(M15.BASE, w=window)
    out = {}
    for key, flags in (("mad", rf), ("sigma", mf)):
        idx = {i for i, f in enumerate(flags) if f}
        out[key] = {"flagged": sorted(idx), "found": len(idx & SPIKES), "false_alarms": len(idx - SPIKES)}
    return out


def forecasts(horizon: int) -> dict:
    """Mean absolute error of the two forecasters on the fixed series: one step ahead (targets 29 to 38) or six steps ahead from origin 28 (targets 29 to 34)."""
    if horizon == 1:
        return {"naive": M15.forecast_mae(M15.SERIES, "naive", 29, 39, 1), "linear": M15.forecast_mae(M15.SERIES, "lin", 29, 39, 1)}
    if horizon == 6:
        return {"naive": M15.six_step_mae(M15.SERIES, "naive", 28, 29, 35), "linear": M15.six_step_mae(M15.SERIES, "lin", 28, 29, 35)}
    raise ValueError("horizon must be 1 or 6")


def forecast_gain_percent() -> float:
    f = forecasts(6)
    return (f["naive"] - f["linear"]) / f["naive"] * 100.0


def images() -> dict:
    out = {}
    for key, name in (("p1", "p1"), ("p3", "p3")):
        p = IMG.NAMED[name]
        ev = IMG.evaluate("A", "tune", p)
        out[key] = {"errors": ev["errors"], "cost": IMG.COST[p["pre"]], "within_budget": ev["cost"] <= IMG.APPS["A"]["budget"]}
    return out


def modules(budget: int) -> dict:
    key, sub, cost, gain = M15.best_subset(budget)
    return {"modules": sub, "cost": cost, "gain": gain}


def answers() -> dict[str, str]:
    """The tool a sensible analyst picks for each workload, derived from the engines' numbers (not typed)."""
    s = spikes()
    f1, f6 = forecasts(1), forecasts(6)
    im = images()
    m = modules(BUDGET)
    ok_images = [k for k, v in im.items() if v["errors"] == 0 and v["within_budget"]]
    assert len(ok_images) == 1
    return {"w1": "mad" if s["mad"]["found"] > s["sigma"]["found"] else "sigma",
            "w2": "naive" if f1["naive"] < f1["linear"] else "linear",
            "w3": "naive" if f6["naive"] < f6["linear"] else "linear",
            "w4": ok_images[0],
            "w5": "+".join(m["modules"])}
