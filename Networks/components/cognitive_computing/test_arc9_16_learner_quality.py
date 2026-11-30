"""Learner-facing quality regression tests for Arcs 9-16 (parametrised over the arcs present; honours CC_ARCS like the sibling suites).

They guard the learner-quality pass: every gate has a task-specific prompt, learner-facing field labels are meaningful, no learner-visible passage is written in design-specification voice,
answers that the gates grade are not stated in the text shown before the gate is passed, hint text carries no author notes, and the assessment contracts (gate ids and order, field ids/kinds/
options, prerequisites, prediction/commit flags, boundary triggers, stage ids and wiring, server-side keys) are exactly what they were before the pass.

Contract fingerprints below were computed from the pre-pass `content/ccN.json` (contract view: gates and fields without any learner-facing wording, plus the stage/component/view/gate wiring)
and from the server-side `KEYS` of each arc. A deliberate change to an assessment contract must update them in the same change."""

from __future__ import annotations

import hashlib
import importlib
import json
import os
import pathlib
import re

import pytest
import yaml

from components.cognitive_computing import test_arc9_16_support as kit

PKG = pathlib.Path(__file__).resolve().parent
ROOT = PKG.parents[1]
MISSIONS = ROOT / "courses" / "cognitive_computing" / "missions"
ARC_NOS = [n for n in kit.ARCS if (not os.environ.get("CC_ARCS") or str(n) in os.environ["CC_ARCS"].split(",")) and (ROOT / "courses" / "cognitive_computing" / "content" / f"cc{n}.json").exists()]
pytestmark = pytest.mark.parametrize("n", ARC_NOS)

CONTRACT_SHA256 = {
    9: "a435b8fdfd27522d4bd503869092e0884f05653fafcfd01810255e0215bdcb8e", 10: "d5555b76624c98f46695562d4f0f76817e84a8bdcaa05d2a48dd92090660c382",
    11: "c2c99dfa42e7bf063ebd704c962fed364ece0d89a09edb7f30153460db0e4963", 12: "b8d19a797c5364b2525dba801b8994df55b91fd9257ccc3038e066e62fffdde9",
    13: "cab20e55ad13eb24648b69da05bb522c58270dd42a7365a43f63e5a3776847c1", 14: "130694592c4ac0b366add8471ca9318615b4c7530fdb3083668f7507aedbe199",
    15: "8e2019f61bc1e899855420c0fd71bcc53792ebcce3182d939f44ca590d485f7e", 16: "1392b09e9ec2b050bb08bc8ff2ea0a519348dcfb8cc02b0e2998029619c01684"}
KEYS_SHA256 = {
    9: "abd1d81d3427d79403ed6fcdd2d50e52426834ec60440407f4cf198c22011de8", 10: "c0db3fd53e6efde18981193119094d33e3ab7deda88091c57d6b649c164b9946",
    11: "ae4c917f407e2d8f4145e2a29ab03fdbb40915005901cc03cffd9324c07f8f8b", 12: "96323d00697bf1fe78997a608e3dc81b5272035955a182196f3bb2e1eee9883d",
    13: "1c6d2d3e3ecee2663883789103c7839ea60ff7b6001a6ae06d287aa20f0ef810", 14: "59b8647d4fd17a4655b56dd5d219b79725f02cc2a2addbfb348f756b5fd26724",
    15: "1a7a0fba5754ab6d8dc589188ae4ad18728606746146053893328319599093c0", 16: "dc8feb8ed19075715f863b72aec742c4aeb4f3550a8dc74a8579ce215b40652e"}

GENERIC = "Answer from the panel above"
# Student-directed design-specification voice: "the learner" / "the student" (the machine-learning sense is written "a learner" or "the learning algorithm" in this course).
SPEC_VOICE = re.compile(r"(?:^|\W)(?:the (?:learner|student)\b|learner-owned)", re.I)
# Author notes the content generator once left inside learner-visible hints.
HINT_ARTEFACT = re.compile(r"\(count only\)|\(names the field|never states which role|\(count of misplaced|^N of the |in N constraints|misclassifies N ")
# Labels that begin with lower-case technical notation (not internal ids).
NOTATION_PREFIXES = ("idf", "cos(", "z ", "context_norm")


def content(n: int) -> dict:
    return json.loads((ROOT / "courses" / "cognitive_computing" / "content" / f"cc{n}.json").read_text(encoding="utf-8"))


def keys(n: int) -> dict:
    return importlib.import_module(f"components.cognitive_computing.cc{n}_keys").KEYS


def contract_view(d: dict):
    gates = [[gid, g["mission"], g.get("requires"), bool(g.get("prediction")), bool(g.get("commit")), [b[0] for b in g.get("boundary", [])],
              [[f["id"], f["kind"], f.get("options"), [r[0] for r in f.get("rows", [])]] for f in g["fields"]]] for gid, g in d["gates"].items()]
    stages = [[s["design_id"], s["component"], s["view"], s["kind"], s.get("gate")] for m in d["missions"] for s in m["stages"]]
    return [gates, stages]


def test_assessment_contracts_are_unchanged(n):
    d = content(n)
    assert hashlib.sha256(json.dumps(contract_view(d), sort_keys=True).encode()).hexdigest() == CONTRACT_SHA256[n]
    assert hashlib.sha256(json.dumps(keys(n), sort_keys=True, default=str).encode()).hexdigest() == KEYS_SHA256[n]


def test_exactly_the_existing_gates_remain_in_order_and_join_the_server_side_keys(n):
    d, k = content(n), keys(n)
    assert len(d["gates"]) == 63 and list(d["gates"]) == list(k) and len({m["id"] for m in d["missions"]}) == 8
    stage_gates = [s["gate"] for m in d["missions"] for s in m["stages"] if s.get("gate")]
    assert stage_gates == list(d["gates"])                                                      # one gate per gated stage, in stage order
    for gid, g in d["gates"].items():
        assert [f["id"] for f in g["fields"]] == [f["id"] for f in k[gid]["fields"]], gid


def test_every_prompt_is_task_specific(n):
    d = content(n)
    prompts = [g["prompt"] for g in d["gates"].values()]
    for gid, g in d["gates"].items():
        p = g["prompt"].strip()
        assert p and GENERIC not in p and not p.lower().startswith("answer from"), gid
        assert len(p) >= 45 and re.search(r"[.?]$", p), (gid, p)
    assert len(set(prompts)) == len(prompts)                                                    # no prompt is a repeated template


def _meaningful(label: str, fid: str) -> bool:
    if not label.strip() or label in (fid, fid.replace("_", " ")):
        return False
    return not label[0].islower() or label.startswith(NOTATION_PREFIXES)


def test_field_and_row_labels_are_meaningful(n):
    for gid, g in content(n)["gates"].items():
        for f in g["fields"]:
            assert _meaningful(f["label"], f["id"]), (gid, f["id"], f["label"])
            for rid, rl in f.get("rows", []):
                assert rl.strip() and not (len(rl) == 1 and rl in "abcdefgh"), (gid, f["id"], rid, rl)       # bare a-h row labels pointed at text the learner could not see


def test_learner_visible_passages_address_the_learner(n):
    d = content(n)
    bad = []
    for m in d["missions"]:
        if SPEC_VOICE.search(m["beat"]):
            bad.append((m["id"], "beat"))
        for s in m["stages"]:
            for k in ("outcome", "method", "solution"):
                if SPEC_VOICE.search(s.get(k) or ""):
                    bad.append((s["design_id"], k))
            for c in s.get("controls", []):
                if SPEC_VOICE.search(" ".join(str(c.get(x)) for x in ("name", "range", "default", "drives"))):
                    bad.append((s["design_id"], "controls"))
    for gid, g in d["gates"].items():
        for k in ("prompt", "worked", "wrong", "pass_message"):
            if SPEC_VOICE.search(g.get(k) or ""):
                bad.append((gid, k))
        bad += [(gid, "hint") for h in g["hints"] if SPEC_VOICE.search(h)]
        bad += [(gid, "boundary") for b in g.get("boundary", []) if SPEC_VOICE.search(b[1])]
    for i in range(1, 9):
        y = yaml.safe_load((MISSIONS / f"CC{n}-M{i}.yaml").read_text(encoding="utf-8"))
        texts = [y.get("short_description", ""), *map(str, y.get("objectives", []))] + [str(s.get("content", "")) for s in y["stages"] if s["type"] == "completion"]
        bad += [(y["id"], "yaml") for t in texts if SPEC_VOICE.search(t)]
    assert not bad, bad


def test_mission_card_text_is_the_same_in_the_yaml_and_the_content(n):
    beats = {m["id"]: m["beat"] for m in content(n)["missions"]}
    for i in range(1, 9):
        y = yaml.safe_load((MISSIONS / f"CC{n}-M{i}.yaml").read_text(encoding="utf-8"))
        assert y["short_description"] == beats[y["id"]], y["id"]


def test_hints_carry_no_author_notes(n):
    for gid, g in content(n)["gates"].items():
        assert g["hints"], gid
        assert not HINT_ARTEFACT.search(g.get("wrong") or "") and not ((g.get("wrong") or "").rstrip().endswith("'") and g["wrong"].count("'") % 2 == 1), (gid, g.get("wrong"))   # the message shown after a wrong answer
        for h in g["hints"]:
            assert not HINT_ARTEFACT.search(h), (gid, h)
            assert not (h.rstrip().endswith("'") and h.count("'") % 2 == 1), (gid, h)                  # a stray closing quote left by the generator


# --- no answer is stated before it is earned --------------------------------------------------------------------------------------------------------------------------------------------
NUM = re.compile(r"(?<![\w.])(\d{1,3}(?:[   ]\d{3})+|\d+)(?:\.(\d+))?(?:\s*/\s*(\d{1,3}(?:[   ]\d{3})+|\d+))?(\s*%)?")
# Reviewed coincidences: a number in a control range / option list / dataset name that equals a key without stating the answer: (gate, field, where).
ALLOWED_COINCIDENCES = {
    ("m1_counts", "sentences", "controls"),        # CC14 sentence picker 1-10 (the picker's range, not a count the learner derives)
    ("m1_facts", "distinct", "outcome"),           # CC15 'STREAM-20' is the name of the stream
    ("m1_facts", "distinct", "prompt"),
    ("m4_rank", "last", "controls"),               # CC14 the control caption names the matrix shape, not the last-ranked sentence
    ("m5_overlap", "mmr_matches", "labels"),       # CC14 option list 1..10 of a different field
    ("m5_sweeplam", "chosen", "controls"),         # CC14 the lambda radio lists its three options
}


def _values(text: str):
    out = []
    for m in NUM.finditer(text):
        a = re.sub(r"[   ]", "", m.group(1))
        v = float(a + ("." + m.group(2) if m.group(2) else ""))
        if m.group(3):
            den = float(re.sub(r"[   ]", "", m.group(3)))
            if den:
                out.append(v / den)
        elif m.group(4):
            out += [v / 100, v]
        else:
            out.append(v)
    return out


def test_numeric_answers_are_not_stated_before_the_gate_is_passed(n):
    d, k = content(n), keys(n)
    hits = []
    for m in d["missions"]:
        for s in m["stages"]:
            gid = s.get("gate")
            if not gid:
                continue
            g = d["gates"][gid]
            pre = {"outcome": s.get("outcome", ""), "method": s.get("method", ""), "hints": " ".join(g["hints"]), "wrong": g.get("wrong", ""),
                   "controls": " ".join(f"{c['name']} {c['range']} {c['default']} {c['drives']}" for c in s.get("controls", [])),
                   "labels": " ".join(f["label"] + " " + f.get("hint", "") + " " + " ".join(f.get("options", [])) for f in g["fields"])}
            for fk in k[gid]["fields"]:
                if fk["mode"] != "num":
                    continue
                key = float(fk["key"])
                tol = max(float(fk.get("tol", 0)), 1e-9)
                if key == int(key) and abs(key) < 10:
                    continue                                                                   # small integers occur in every sentence; their gates are covered by the phrase list below
                for where, text in pre.items():
                    if any(abs(v - key) <= tol for v in _values(text)) and (gid, fk["id"], where) not in ALLOWED_COINCIDENCES:
                        hits.append((gid, fk["id"], where, key))
    assert not hits, hits


# Phrases that stated the answer of a gate in the text shown before the gate (found by the audit's string/fraction scan); they must never come back.
FORBIDDEN_BEFORE_THE_GATE = {
    9: ["190/1 170", "1 048 576", "The final edge list must equal NET-1", "For NET-1 the order is O, F, A, T", "parents(F)={O}", "= 7 free parameters", "Valid assumptions:", "The validator reports the cycle {A,F}"],
    10: ["29/30 exactly", "trust 2/3 → 3/4", "C5 fails and is removed", "the first applicable case is C1", "Decision set: retain new, revise C8, retire C6", "With k = 3 the set is {C1, C7, C9}",
         "Resolution: *keep both*", "archive C2 (duplicate) → 8", "Follow WX10.1"],
    11: ["Solutions: 7", "Minimum cost 6 at (1,2,1,2)", "remaining total 12 − 2 = 10", "Tries: [P1, P2, P4, P5, P2] = 5", "The sixth revise, (V,S), removes both", "CSP-1 reversed: plain 8 nodes", "Repair A: add slot 4 (domain {1,2,3,4}) → 1 solution",
         "Decision set: retain new"],
    12: ["5 of 48 instances are labelled (10.4 %)", "Conflict pair (L1, L4)", "covers E1, E2, E5 (positives) and neither", "Valid statements:", "Misclassified set {E3}", "Rule A: 4 of 4 covered instances are positives", "Union = 12 − 5 + 1 = 8", "The rules A, B, C together cover 8"],
    13: ["s3 reads Det N V Det N P Det N", "NP 'the operator' (tokens 0–2)", "unknown token 'gizmo' at index 4", "Verdicts: 'the pump sounded' yes", "Without P5: s2 → 0", "That is 7 sentential forms and 6 steps", "Tries 3; matches 3; fails 0", "first reading found: NP attachment"],
    14: ["After lower-casing it finds 0", "Sentence 1 ('… reported a leak …') = −1", "dangerous −2 × 1.5 = −3", "Pick 1: sentence 1", "8 nodes, 10 edges, 3 endings", "Path N1 → N2 → N4 → N5 → N8", "ST-1 passes all four", "Mentions found: 31 (6 time"],
    15: ["50 × 10 × 24 = 12 000 B/s", "there are 5 inversions", "Verdicts: 150 events ok", "Policy: DD1 (first arrival kept)", "Median/MAD w6: TP 3, FP 0, FN 0", "tolerance 0 → 0 matches", "8 000 samples/s for 1 s = 8 000 samples", "(d) recognise spoken words — **no**"],
    16: ["(1) P5 shares more weighted words with the question than P4 - **yes**", "For D1 the gold evidence is {P5}", "Exact duplicates 0; near-duplicates 1", "Mehta' (P5), 'Mehta' (P4), 'Rao' (P3): 3 spans -> 2 candidates",
         "Rule A with tau = 0.7805: answers D1-D5; correct 4", "every threshold in (0.5610, 1.0] gives the same decisions", "Mehta (coverage 1.0000) correct", "shift +8 s"],
}


def test_previously_leaked_phrases_never_return_to_pre_gate_text(n):
    d = content(n)
    blob = []
    for m in d["missions"]:
        for s in m["stages"]:
            blob += [s.get("outcome", ""), s.get("method", "")] + [str(c) for c in s.get("controls", [])]
    for g in d["gates"].values():
        blob += [g["prompt"]] + [h for h in g["hints"]] + [g.get("wrong", "")] + [f["label"] + " " + f.get("hint", "") for f in g["fields"]]
    text = "\n".join(blob)
    assert [p for p in FORBIDDEN_BEFORE_THE_GATE[n] if p in text] == []


def test_the_example_fraction_in_number_hints_is_not_a_real_answer(n):
    d, k = content(n), keys(n)
    for gid, g in d["gates"].items():
        for f, fk in zip(g["fields"], k[gid]["fields"]):
            if "such as" in f.get("hint", "") and fk["mode"] == "num":
                frac = re.search(r"such as (\d+)/(\d+)", f["hint"])
                assert frac and abs(int(frac[1]) / int(frac[2]) - float(fk["key"])) > max(float(fk.get("tol", 0)), 1e-9), (gid, f["id"])
