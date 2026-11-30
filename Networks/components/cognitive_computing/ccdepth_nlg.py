"""Depth stage CC14-M6-D1: controlled language generation with executable constraints.

The facts come from the Arc 14 extraction pipeline run on report R15 (`cc14_model.fill` and `cc14_model.extract`), each with the span it was read from. A draft is a short status message. Four
constraints are *executable* and checked by `check`: every required fact appears, no claim is made that no fact supports, the draft is within a word limit, and it has the required format.
The generator builds a draft from a plan (which facts, which style, optional unsupported extras) and records a trace from each phrase back to the fact and the source characters. Everything is rule-based:
the checker reads surface forms from small word lists, so it can miss a claim it has no word for, and a draft that passes is not thereby true."""

from __future__ import annotations

import re

from components.cognitive_computing import cc14_model as M
from components.cognitive_computing import cc14_scenarios as S

REPORT = S.R15
REQUIRED = ("incident", "device", "time")
MAX_WORDS = 20
PREFIX = "ALERT:"
CAUSE_MARKERS = ("because", "caused by", "due to", "root cause")
SEVERITY_WORDS = ("critical", "catastrophic", "severe", "minor", "serious", "dangerous")
STATUS_WORDS = ("safe", "unresolved", "resolved", "stable")
EXTRAS = {"cause": "caused by a worn bearing", "severity": "critical"}
SLOT_LABEL = {"incident": "incident", "device": "device", "time": "time", "person": "person who reported", "status": "latest status", "alarms": "alarm count"}


def facts(report: list[str] | None = None) -> dict[str, dict]:
    """Represented facts: slot -> {value, evidence} with evidence like 's1:3-8' (sentence, characters), read by the Arc 14 extractor from report R15 (or from another list of sentences)."""
    report = REPORT if report is None else report
    res = M.fill(report)
    out = {slot: {"value": value, "evidence": ev[0] if ev else None} for slot, value, ev in res["claims"]}
    times = []
    for i, sentence in enumerate(report):
        ex = M.extract(sentence)
        if any(inc[0] == "alarm sounded" for inc in ex["incident"]) and ex["time"]:
            times.append((ex["time"][0][0], f"s{i + 1}:{ex['time'][0][1]}-{ex['time'][0][2]}"))
    out["alarms"] = {"value": f"{len(times)} alarms, the last at {times[-1][0]}", "evidence": times[-1][1], "count": len(times), "times": [t for t, _ in times]}
    return out


def sentence_of(evidence: str | None) -> int | None:
    m = re.match(r"s(\d+):", evidence or "")
    return int(m.group(1)) if m else None


def realise(plan: list[str], style: str = "alert", extras: tuple[str, ...] = (), report: list[str] | None = None) -> dict:
    """Build a draft from a plan. Returns {text, trace}; trace rows are (phrase, slot or 'extra', evidence)."""
    f = facts(report)
    parts: list[tuple[str, str, str | None]] = []
    first = None
    if "incident" in plan and "device" in plan:
        parts.append((f"{str(f['incident']['value']).capitalize()} near {f['device']['value']}", "incident+device", f["incident"]["evidence"]))
    elif "incident" in plan:
        parts.append((str(f["incident"]["value"]).capitalize(), "incident", f["incident"]["evidence"]))
    elif "device" in plan:
        parts.append((f"Report about the {f['device']['value']}", "device", f["device"]["evidence"]))
    if "time" in plan:
        parts.append((f"at {f['time']['value']}", "time", f["time"]["evidence"]))
    if "person" in plan:
        parts.append((f"reported by {f['person']['value']}", "person", f["person"]["evidence"]))
    for e in extras:
        parts.append((EXTRAS[e], "extra: " + e + " (no fact supports it)", None))
    head = " ".join(p[0] for p in parts[:2]) if len(parts) >= 2 else (parts[0][0] if parts else "")
    pieces = ([head] if head else []) + [p[0] for p in parts[2:]]
    text = ", ".join(pieces)
    sentences = [text + "."] if text else []
    if "status" in plan:
        sentences.append(f"Status: {f['status']['value']}.")
    if "alarms" in plan:
        sentences.append(f"{f['alarms']['count']} alarms so far, the last at {f['alarms']['times'][-1]}.")
    out = " ".join(sentences)
    if style == "alert":
        out = f"{PREFIX} {out}"
    trace = [{"phrase": p, "source": slot, "evidence": ev} for p, slot, ev in parts]
    if "status" in plan:
        trace.append({"phrase": f"Status: {f['status']['value']}", "source": "status", "evidence": f["status"]["evidence"]})
    if "alarms" in plan:
        trace.append({"phrase": f"{f['alarms']['count']} alarms so far", "source": "alarms", "evidence": f["alarms"]["evidence"]})
    return {"text": out, "trace": trace}


def words(text: str) -> list[str]:
    return text.split()


def claims_in(text: str, report: list[str] | None = None) -> list[dict]:
    """Every claim the checker can recognise in a draft, each with the fact slot that would support it (None for cause and severity claims, which no fact supports)."""
    f = facts(report)
    low = text.lower()
    found: list[dict] = []
    for d in S.DEVICES:
        if re.search(r"\b" + d + r"\b", low):
            found.append({"claim": d, "kind": "device", "supported": d == f["device"]["value"]})
    for m in re.finditer(r"\b([01]\d|2[0-3]):([0-5]\d)\b", text):
        t = m.group(0)
        found.append({"claim": t, "kind": "time", "supported": t == f["time"]["value"] or t in f["alarms"]["times"]})
    for m in M.PERSON_RE.finditer(text):
        found.append({"claim": m.group(2), "kind": "person", "supported": m.group(2) == f["person"]["value"]})
    for m in re.finditer(r"\breported by ([A-Z][a-z]+)", text):
        found.append({"claim": m.group(1), "kind": "person", "supported": m.group(1) == f["person"]["value"]})
    for w in STATUS_WORDS:
        if re.search(r"\b" + w + r"\b", low):
            found.append({"claim": w, "kind": "status", "supported": w == f["status"]["value"]})
    for c in CAUSE_MARKERS:
        if c in low:
            found.append({"claim": c, "kind": "cause", "supported": False})
    for w in SEVERITY_WORDS:
        if re.search(r"\b" + w + r"\b", low):
            found.append({"claim": w, "kind": "severity", "supported": False})
    seen, out = set(), []
    for c in found:                                                         # report each distinct claim once
        k = (c["kind"], c["claim"])
        if k not in seen:
            seen.add(k)
            out.append(c)
    return out


def check(text: str, required: tuple[str, ...] = REQUIRED, max_words: int = MAX_WORDS, report: list[str] | None = None) -> dict:
    f = facts(report)
    low = text.lower()
    missing = []
    for slot in required:
        v = str(f[slot]["value"]).lower()
        if not re.search(r"(?<![\w:])" + re.escape(v) + r"(?![\w:])", low):
            missing.append(slot)
    unsupported = [c for c in claims_in(text, report) if not c["supported"]]
    n = len(words(text))
    fmt = text.startswith(PREFIX) and text.rstrip().endswith(".") and "\n" not in text
    results = {"required": {"pass": not missing, "detail": ("missing: " + ", ".join(missing)) if missing else "all required facts present"},
               "unsupported": {"pass": not unsupported, "detail": ("unsupported: " + ", ".join(f"{c['kind']} '{c['claim']}'" for c in unsupported)) if unsupported else "every recognised claim is supported by a fact"},
               "length": {"pass": n <= max_words, "detail": f"{n} words (limit {max_words})"},
               "format": {"pass": fmt, "detail": "starts with ALERT: and ends with a full stop" if fmt else "must start with ALERT: and end with a full stop"}}
    return {"results": results, "passed": all(r["pass"] for r in results.values()), "words": n, "missing": missing, "unsupported": unsupported}


def primary_violation(res: dict) -> str:
    for k in ("required", "unsupported", "length", "format"):
        if not res["results"][k]["pass"]:
            return k
    return "none"


DRAFTS = {
    "D1": "ALERT: Fault near compressor at 21:05, reported by Iyer. Status: safe.",
    "D2": "ALERT: Fault near compressor, reported by Iyer. Status: safe.",
    "D3": "ALERT: Fault near compressor at 21:05, caused by a worn bearing. Status: safe.",
    "D4": "ALERT: Fault near compressor at 21:05, reported by Iyer, and logged again and again for the record so the whole shift can read every detail of it twice. Status: safe.",
    "D5": "Fault near compressor at 21:05, reported by Iyer. Status: safe.",
}
