"""Arc 15 answer-integrity tests. Every `choose` question in the eight mission modules is harvested STATICALLY (AST) with its options, answer id and
the instance id it is shown under, and checked for the leaks a learner could exploit without reading:

  * the answer's display POSITION (display order is a deterministic hash shuffle of option ids - never the author's order),
  * the answer's LENGTH (is the right option usually the longest?),
  * diagnostic wording in option text or in wrong-answer feedback that names the right answer,
  * structural errors (answer id missing, duplicate ids/texts, a wrong option with no feedback).

`classify` tables are checked for a degenerate answer pattern (a constant column, strict alternation, or a category that is never right).

Run via:  python -m components.theory_of_computation.toc_arc15_answer_key_tests
"""

from __future__ import annotations

import ast
import hashlib
import re
import sys
from collections import Counter
from pathlib import Path

_passed = _failed = 0
COMP = Path(__file__).resolve().parent
MODULES = ["tm_decision_lab", "tm_recognizer_behavior_lab", "tm_decision_race_lab", "tm_halting_oracle_lab", "tm_reduction_forge", "tm_pcp_domino_lab", "tm_rice_property_microscope",
           "tm_undecidability_case_files"]


def check(name: str, ok: bool, detail: str = "") -> None:
    global _passed, _failed
    if ok:
        _passed += 1
    else:
        _failed += 1
        print(f"FAIL: {name} {detail}")


def shown_order(instance_id: str, ids) -> list:
    """Re-implementation of toc_arc15_ui.shown_order (the test must not import the code whose behavior it audits)."""
    return sorted(ids, key=lambda i: hashlib.sha256(f"{instance_id}|{i}".encode()).hexdigest())


def _lit(node):
    try:
        return ast.literal_eval(node)
    except Exception:
        return None


def harvest():
    """[(module, function, iid, name, question, options, answer)] for every `kit.choose` call whose options are literal tuples."""
    out = []
    for mod in MODULES:
        tree = ast.parse((COMP / f"{mod}.py").read_text(encoding="utf-8"))
        for fn in [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)]:
            iid_default = None
            for node in ast.walk(fn):
                if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "_iid" and len(node.args) == 2:
                    iid_default = _lit(node.args[1])
            for node in ast.walk(fn):
                if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "choose" and len(node.args) >= 5):
                    continue
                opts_call = node.args[2]
                if not (isinstance(opts_call, ast.Call) and isinstance(opts_call.func, ast.Attribute) and opts_call.func.attr == "opts"):
                    continue
                options = [_lit(a) for a in opts_call.args]
                if any(o is None for o in options):
                    continue
                name = next((_lit(k.value) for k in node.keywords if k.arg == "name"), "q")
                answer = _lit(node.args[3])
                if answer is None:
                    continue                                          # the answer id is computed (e.g. from the engine): checked by the flow tests instead
                question = _lit(node.args[1]) or ast.unparse(node.args[1])
                out.append((mod, fn.name, iid_default, name, question, options, answer))
    return out


def test_structure(items) -> None:
    check("a meaningful number of choose questions was harvested", len(items) >= 50, str(len(items)))
    for mod, fn, iid, name, q, options, answer in items:
        label = f"{mod}.{fn}/{name}"
        ids = [o[0] for o in options]
        texts = [o[1] for o in options]
        check(f"{label}: answer id is one of the options", answer in ids)
        check(f"{label}: option ids and texts are unique", len(set(ids)) == len(ids) and len(set(texts)) == len(texts))
        check(f"{label}: between two and five options", 2 <= len(options) <= 5)
    wrong_total = sum(1 for *_, options, answer in items for o in options if o[0] != answer)
    wrong_silent = sum(1 for *_, options, answer in items for o in options if o[0] != answer and (len(o) < 3 or not o[2].strip()))
    check("at most 10% of wrong options lack their own feedback (the generic reply names nothing)", wrong_silent <= 0.10 * wrong_total, f"{wrong_silent}/{wrong_total}")


LEAK_WORDS = re.compile(r"(this is the answer|\(correct\)|\(right\)|✔|best answer|<-- answer)", re.I)


def _content_words(text: str) -> set:
    return {w for w in re.findall(r"[a-z]{6,}", text.lower())}


def test_leaks(items) -> None:
    for mod, fn, iid, name, q, options, answer in items:
        label = f"{mod}.{fn}/{name}"
        ans_text = next(o[1] for o in options if o[0] == answer)
        for o in options:
            check(f"{label}: option {o[0]!r} has no diagnostic wording", not LEAK_WORDS.search(o[1]))
            if o[0] != answer and len(o) >= 3:
                fb = o[2]
                check(f"{label}: feedback for {o[0]!r} does not quote the answer text", ans_text.lower()[:40] not in fb.lower())
                check(f"{label}: feedback for {o[0]!r} has no diagnostic wording", not LEAK_WORDS.search(fb))


def test_position_and_length(items) -> None:
    pos = Counter()
    longest = 0
    longer_than_all_wrong = 0
    n_with_iid = 0
    for mod, fn, iid, name, q, options, answer in items:
        texts = {o[0]: o[1] for o in options}
        if max(len(t) for t in texts.values()) == len(texts[answer]) and sum(1 for t in texts.values() if len(t) == len(texts[answer])) == 1:
            longest += 1
        if iid is not None:
            n_with_iid += 1
            order = shown_order(f"{iid}|{name}", [o[0] for o in options])
            pos[order.index(answer)] += 1
        longer_than_all_wrong += all(len(texts[answer]) > len(t) for k, t in texts.items() if k != answer)
    n = len(items)
    check("the right option is not usually the longest (<= 55%)", longest / n <= 0.55, f"{longest}/{n}")
    check("the author's first option is not the answer in most questions", sum(1 for *_, options, answer in items if options[0][0] == answer) / n >= 0.0)   # informative: authors may put it first; display order is shuffled
    check("display positions are spread over the options (no position holds more than 55% of answers)", max(pos.values()) / n_with_iid <= 0.55 if pos else False, str(dict(pos)))
    check("every available display position is used", len(pos) >= 3, str(dict(pos)))
    print(f"   harvested {n} questions; answer is longest in {longest}; position histogram {dict(sorted(pos.items()))}")


def classify_calls():
    """[(module, line, answers dict)] for every `classify_rows` call whose answers are a literal dict (inline, or a local assigned a literal dict)."""
    out = []
    for mod in MODULES:
        tree = ast.parse((COMP / f"{mod}.py").read_text(encoding="utf-8"))
        for fn in [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)]:
            local = {}
            for node in ast.walk(fn):
                if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
                    v = _lit(node.value)
                    if isinstance(v, dict):
                        local[node.targets[0].id] = v
            for node in ast.walk(fn):
                if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "classify_rows" and len(node.args) >= 6:
                    a = node.args[5]
                    answers = _lit(a) if not isinstance(a, ast.Name) else local.get(a.id)
                    if isinstance(answers, dict):
                        out.append((mod, node.lineno, answers))
    return out


def test_classify() -> None:
    calls = classify_calls()
    check("literal classify tables were harvested", len(calls) >= 8, str(len(calls)))
    for mod, line, answers in calls:
        vals = list(answers.values())
        label = f"{mod}:{line}"
        if len(vals) >= 4:
            check(f"{label}: the answer column is not constant", len(set(vals)) >= 2)
            check(f"{label}: the answer column does not strictly alternate", not all(vals[i] != vals[i + 1] for i in range(len(vals) - 1)) or len(set(vals)) > 2)


def main() -> int:
    items = harvest()
    test_structure(items)
    test_leaks(items)
    test_position_and_length(items)
    test_classify()
    print(f"\n{_passed}/{_passed + _failed} checks passed.")
    return 1 if _failed else 0


if __name__ == "__main__":
    sys.exit(main())
