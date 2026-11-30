"""Depth stage CC14-M8-D1: a local language-agent workflow with provenance.

A rule-based *router* reads a request, plans which of the course's language tools to run, runs them in a fixed order and assembles an answer in which every line names the tool that produced it
and the report sentences it rests on. The tools are the ones built in Arc 14: the extractor (`cc14_model.extract` / `fill`), the lexicon sentiment scorer (`sentence_score`), the centroid TF-IDF
summariser (`tfidf`, `centroid_scores`, `rank_desc`) and the controlled generator with its constraint checker (`ccdepth_nlg`). Everything is deterministic and local: no language model, no network, no
deployment outside this app. The router is a keyword table; it does not understand the request, and a wrong route or a wrong tool output flows downstream unless something checks it."""

from __future__ import annotations

from components.cognitive_computing import cc14_model as M
from components.cognitive_computing import ccdepth_nlg as N

TOOLS = ("extract", "sentiment", "summarise", "generate", "check")
TOOL_TEXT = {"extract": "extractor", "sentiment": "sentiment scorer", "summarise": "summariser", "generate": "controlled generator", "check": "constraint checker"}
RULES = (("extract", ("table", "who", "when", "which device", "list", "reported")),
         ("sentiment", ("bad night", "mood", "tone", "worried", "feel")),
         ("summarise", ("summar", "digest", "overview")),
         ("generate", ("alert", "message", "write", "draft")))
ALL_WORDS = ("handover",)
REQUESTS = {"r1": "Give me the incident table.", "r2": "Was it a bad night, and who reported the fault?", "r3": "Write the alert for the day shift.", "r4": "Prepare the handover note.",
            "r5": "Summarise the night in two sentences."}
REPORT = N.REPORT
RECEIVED = {"complete": "complete (all 8 sentences)", "truncated": "first sentence lost in transfer (7 sentences received)"}
SUMMARY_K = 2


def plan(request: str) -> list[str]:
    """The tools to run, in the fixed order extract, sentiment, summarise, generate, check. A tool is added when a keyword of its rule occurs in the request; 'handover' adds them all; the generator needs the
    extractor's facts, and the checker always follows the generator."""
    low = request.lower()
    want = {tool for tool, words in RULES if any(w in low for w in words)}
    if any(w in low for w in ALL_WORDS):
        want |= set(TOOLS)
    if "generate" in want:
        want |= {"extract", "check"}
    return [t for t in TOOLS if t in want]


def received(kind: str) -> list[str]:
    if kind not in RECEIVED:
        raise ValueError("unknown report version")
    return list(REPORT) if kind == "complete" else list(REPORT[1:])


def _sid(evidence: str | None) -> str | None:
    n = N.sentence_of(evidence)
    return f"s{n}" if n else None


def execute(request: str, kind: str = "complete", k: int = SUMMARY_K) -> dict:
    """Execute the planned tools on the received report. Returns {plan, steps, lines, sentences}; every step and line carries its provenance."""
    sentences = received(kind)
    steps: list[dict] = []
    tools = plan(request)
    facts = None
    gen_text = None
    for tool in tools:
        sid = f"t{len(steps) + 1}"
        if tool == "extract":
            facts = N.facts(sentences)
            src = sorted({_sid(v["evidence"]) for v in facts.values() if _sid(v["evidence"])}, key=lambda x: int(x[1:]))
            steps.append({"id": sid, "tool": tool, "inputs": ["report"], "output": {slot: v["value"] for slot, v in facts.items()}, "sources": src, "params": "regular expressions and keyword lists of Arc 14"})
        elif tool == "sentiment":
            scores = [M.sentence_score(s)[0] for s in sentences]
            total = sum(scores)
            mood = M.label(total / len(scores))
            src = [f"s{i + 1}" for i, v in enumerate(scores) if v != 0]
            steps.append({"id": sid, "tool": tool, "inputs": ["report"], "output": {"sum": round(total, 6), "mean": round(total / len(scores), 6), "label": mood}, "sources": src, "params": "lexicon sum, label threshold +/-0.5 on the mean"})
        elif tool == "summarise":
            _, _, mat, _ = M.tfidf(sentences)
            sc = M.centroid_scores(mat)
            chosen = sorted(M.rank_desc(sc)[:k])
            steps.append({"id": sid, "tool": tool, "inputs": ["report"], "output": {"sentences": [f"s{i + 1}" for i in chosen], "text": " ".join(sentences[i] for i in chosen)},
                          "sources": [f"s{i + 1}" for i in chosen], "params": f"centroid TF-IDF ranking, top {k}, shown in report order"})
        elif tool == "generate":
            ex = next(s for s in steps if s["tool"] == "extract")
            draft = N.realise(["incident", "device", "time", "person", "status"], "alert", (), sentences)
            gen_text = draft["text"]
            used = sorted({_sid(t["evidence"]) for t in draft["trace"] if _sid(t["evidence"])}, key=lambda x: int(x[1:]))
            steps.append({"id": sid, "tool": tool, "inputs": [ex["id"]], "output": {"text": gen_text}, "sources": used, "params": "template over the extractor's facts, ALERT: style, no extras"})
        elif tool == "check":
            res = N.check(gen_text, report=sentences)
            gen = next(s for s in steps if s["tool"] == "generate")
            steps.append({"id": sid, "tool": tool, "inputs": [gen["id"]], "output": {"passed": res["passed"], "detail": {k2: v["detail"] for k2, v in res["results"].items()}}, "sources": [],
                          "params": "required facts, no unsupported claim, 20 words, ALERT: format - against the extractor's facts"})
    by = {s["tool"]: s for s in steps}
    lines: list[dict] = []
    if "extract" in by and "generate" not in by:
        o = by["extract"]["output"]
        lines.append({"text": "; ".join(f"{slot}: {v}" for slot, v in o.items()), "tool": "extract", "step": by["extract"]["id"], "sources": by["extract"]["sources"]})
    if "generate" in by:
        lines.append({"text": by["generate"]["output"]["text"], "tool": "generate", "step": by["generate"]["id"], "sources": by["generate"]["sources"]})
    if "sentiment" in by:
        o = by["sentiment"]["output"]
        lines.append({"text": f"Tone of the night: {o['label']} (sentence scores sum to {o['sum']:+g})", "tool": "sentiment", "step": by["sentiment"]["id"], "sources": by["sentiment"]["sources"]})
    if "summarise" in by:
        lines.append({"text": "Summary: " + by["summarise"]["output"]["text"], "tool": "summarise", "step": by["summarise"]["id"], "sources": by["summarise"]["sources"]})
    if "check" in by:
        o = by["check"]["output"]
        lines.append({"text": "Constraint check: " + ("every constraint passes" if o["passed"] else "a constraint fails"), "tool": "check", "step": by["check"]["id"], "sources": []})
    return {"plan": tools, "steps": steps, "lines": lines, "sentences": sentences}


def plan_text(tools: list[str]) -> str:
    return " + ".join(tools) if tools else "no tool"
