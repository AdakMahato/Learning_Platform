"""UCS619 course-owned gate graders (pure Python, no Streamlit).

Contract (assessment supplement section 3): exact semantic grading, no substring-only grading, wrong first
submission names the failed concept (Hint 1), second incorrect submission adds Hint 2, reveal never passes.
Grader kinds: order, multiselect, classify, choice, numeric, composite (all parts must pass).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping, Sequence

ABS_TOL = 1e-9


class GateSpecError(ValueError):
    """A gate definition in course data is malformed (names the gate id and what was expected)."""


@dataclass(frozen=True)
class GateResult:
    passed: bool
    failed: tuple[str, ...] = ()
    confirmed: tuple[str, ...] = ()
    message: str = ""


def _need(spec: Mapping[str, Any], key: str, gate_id: str):
    if key not in spec:
        raise GateSpecError(f"gate {gate_id}: missing key {key!r}")
    return spec[key]


def grade_order(spec: Mapping[str, Any], answer: Sequence[str], gate_id: str = "?") -> GateResult:
    key = list(_need(spec, "key", gate_id))
    ans = list(answer)
    if sorted(ans) != sorted(key):
        return GateResult(False, ("incomplete",), (), "Place every card exactly once.")
    if spec.get("report") == "links":
        # relationship feedback: name the unsupported links (a>b) without revealing the intended order
        supported = set(zip(key, key[1:]))
        links = list(zip(ans, ans[1:]))
        bad = tuple(f"{a}>{b}" for a, b in links if (a, b) not in supported)
        good = tuple(f"{a}>{b}" for a, b in links if (a, b) in supported)
        if ans == key:
            return GateResult(True, (), good, "Every link is supported.")
        return GateResult(False, bad or ("order",), good, f"{len(bad)} link(s) in your chain are not supported by the definitions.")
    broken = next((key[i] for i in range(len(key)) if ans[i] != key[i]), None)
    if broken is None:
        return GateResult(True, (), tuple(key), "Correct order.")
    first_wrong = next(i for i in range(len(key)) if ans[i] != key[i])
    return GateResult(False, (key[first_wrong],), tuple(key[:first_wrong]), f"Position {first_wrong + 1} is the first broken dependency.")


def grade_multiselect(spec: Mapping[str, Any], answer: Sequence[str], gate_id: str = "?") -> GateResult:
    """correct = ids that are genuinely omitted/correct; decoy = ids that must NOT be chosen; min_true = required count."""
    true_ids, false_ids = set(_need(spec, "correct", gate_id)), set(spec.get("decoy", ()))
    need = int(spec.get("min_true", len(true_ids)))
    chosen = set(answer)
    unknown = chosen - true_ids - false_ids
    if unknown:
        raise GateSpecError(f"gate {gate_id}: answer contains unknown option ids {sorted(unknown)}")
    wrong, right = chosen & false_ids, chosen & true_ids
    required = set(spec.get("required", ()))
    missing_required = required - chosen
    if wrong:
        return GateResult(False, tuple(sorted(wrong)), tuple(sorted(right)), "A selected item is not an omission.")
    if len(right) < need or missing_required:
        return GateResult(False, tuple(sorted(missing_required)) or ("too_few",), tuple(sorted(right)), f"Select at least {need} true omissions.")
    return GateResult(True, (), tuple(sorted(right)), "Correct selection.")


def grade_classify(spec: Mapping[str, Any], answer: Mapping[str, str], gate_id: str = "?") -> GateResult:
    key = dict(_need(spec, "key", gate_id))
    unanswered = [k for k in key if not answer.get(k)]
    if unanswered:
        return GateResult(False, tuple(unanswered), (), "Classify every item.")
    bad = [k for k in key if answer[k] != key[k]]
    good = [k for k in key if answer[k] == key[k]]
    if "min_correct" in spec:
        # criterion grading: at least min_correct items right AND every `required` item right
        req_bad = [k for k in spec.get("required", ()) if answer[k] != key[k]]
        ok = len(good) >= int(spec["min_correct"]) and not req_bad
        return GateResult(ok, () if ok else tuple(req_bad or bad), tuple(good), f"{len(good)} of {len(key)} correct." + ("" if ok else f" At least {spec['min_correct']} are needed, including the required item(s)."))
    return GateResult(not bad, tuple(bad), tuple(good), "Correct." if not bad else "Some items are in the wrong category.")


def grade_choice(spec: Mapping[str, Any], answer: str | None, gate_id: str = "?") -> GateResult:
    key = _need(spec, "key", gate_id)
    if not answer:
        return GateResult(False, ("unanswered",), (), "Choose an option.")
    return GateResult(answer == key, () if answer == key else ("choice",), (answer,) if answer == key else (), "")


IRRATIONAL_DECIMAL_TOL = 5e-5


def numeric_limit(spec: Mapping[str, Any], want: float) -> float:
    """Acceptance radius for one numeric field. Default 1e-9 (relative above magnitude 1 unless mode=absolute). If the KEY has no short decimal form
    (it is irrational, e.g. (4+sqrt3)/8), a learner can only type a rounded decimal, so the radius is at least 5e-5: a 4-decimal rounding such as 0.7071
    for 0.70710678 passes, while any genuinely different quantity (differences are >= 1e-3 in every course key) still fails. Exact keys keep the strict radius."""
    tol = float(spec.get("tol", ABS_TOL))
    limit = max(tol, tol * abs(want)) if (abs(want) > 1 and spec.get("mode") != "absolute") else tol
    if abs(float(want) - round(float(want), 6)) > 1e-10:
        limit = max(limit, IRRATIONAL_DECIMAL_TOL)
    return limit


def grade_numeric(spec: Mapping[str, Any], answer: Mapping[str, Any], gate_id: str = "?") -> GateResult:
    """key: {field: number}; tol default 1e-9 (absolute; also relative 1e-9 when |value|>1). Non-finite or missing fails."""
    key = dict(_need(spec, "key", gate_id))
    tol = float(spec.get("tol", ABS_TOL))
    bad, good = [], []
    for f, want in key.items():
        got = answer.get(f)
        try:
            g = float(got)
        except (TypeError, ValueError):
            bad.append(f)
            continue
        if g != g or g in (float("inf"), float("-inf")):
            bad.append(f)
            continue
        limit = numeric_limit(spec, float(want))
        (good if abs(g - float(want)) <= limit else bad).append(f)
    return GateResult(not bad, tuple(bad), tuple(good), "Correct." if not bad else "Check the highlighted fields.")


def grade_composite(spec: Mapping[str, Any], answer: Mapping[str, Any], gate_id: str = "?") -> GateResult:
    """All named parts must pass. parts: {name: sub-gate spec}; answer: {name: sub-answer}. Failed fields are reported as 'part:field'."""
    parts = dict(_need(spec, "parts", gate_id))
    failed, good = [], []
    for name, sub in parts.items():
        if name not in answer:
            failed.append(f"{name}:unanswered")
            continue
        r = grade({**sub, "id": f"{gate_id}.{name}"}, answer[name])
        failed += [f"{name}:{f}" for f in r.failed] or ([] if r.passed else [f"{name}:wrong"])
        good += [f"{name}:{f}" for f in r.confirmed]
    return GateResult(not failed, tuple(failed), tuple(good), "Correct." if not failed else "Some parts need another look.")


def grade_rubric(spec: Mapping[str, Any], answer: Mapping[str, str], gate_id: str = "?") -> GateResult:
    """Analytic rubric over structured slots (no keyword matching). slots: {name: {correct: id, critical: [ids]}}.
    Pass = at least min_score slots correct AND no critical-misconception tile chosen in any slot. Unanswered slots score 0 but are not critical."""
    slots = dict(_need(spec, "slots", gate_id))
    need = int(spec.get("min_score", len(slots)))
    good, miss, crit = [], [], []
    for name, sl in slots.items():
        pick = answer.get(name)
        if pick == sl["correct"]:
            good.append(name)
        else:
            miss.append(name)
            if pick in sl.get("critical", ()):
                crit.append(name)
    failed = tuple(f"{n}:critical" for n in crit) + tuple(n for n in miss if n not in crit)
    passed = len(good) >= need and not crit
    return GateResult(passed, () if passed else failed, tuple(good), f"Rubric score {len(good)} of {len(slots)}" + (f" (pass needs {need}, and no critical misconception)" if not passed else "."))


def diagnose_numeric(spec: Mapping[str, Any], answer: Mapping[str, Any]) -> dict[str, str]:
    """Targeted feedback for a WRONG numeric field, inferred from the value the learner entered (never reveals the key).
    Detected patterns: sign error; the square or square root of the key; the complement 1 - key; a factor-of-two slip; a probability entered where a
    count is wanted (and vice versa); another field's answer entered here (swap); an off-by-small rounding slip. Returns {field: message}."""
    key = dict(spec.get("key", {}))
    tol = float(spec.get("tol", ABS_TOL))
    out: dict[str, str] = {}
    for f, want in key.items():
        try:
            g = float(answer.get(f))
        except (TypeError, ValueError):
            continue
        if g != g or g in (float("inf"), float("-inf")):
            continue
        want = float(want)
        if abs(g - want) <= numeric_limit(spec, want):
            continue
        others = {k: float(v) for k, v in key.items() if k != f}
        msg = None
        if want != 0 and abs(g + want) <= 1e-6 * max(1.0, abs(want)):
            msg = "The size is right but the sign is wrong: re-check which sign each term carries."
        elif any(abs(g - v) <= max(tol, 1e-9) for v in others.values()) and g != want:
            who = next(k for k, v in others.items() if abs(g - v) <= max(tol, 1e-9))
            msg = f"This number is the answer to a different field here ({who}): check that the right quantity went into the right field."
        elif want != 0 and abs(g - want ** 2) <= 1e-6 * max(1.0, abs(want ** 2)) and abs(want) not in (0.0, 1.0):
            msg = "This looks like the square of the required value: check whether the quantity asks for a length (square root) or a squared length."
        elif want > 0 and abs(g ** 2 - want) <= 1e-6 * max(1.0, want) and abs(g) not in (0.0, 1.0):
            msg = "This looks like the square root of the required value: you may have stopped one step early or taken one root too many."
        elif abs(g - (1 - want)) <= 1e-6 and want not in (0.5,):
            msg = "This looks like the complementary value (1 minus the answer): check which outcome the question names."
        elif want != 0 and abs(g - 2 * want) <= 1e-6 * max(1.0, abs(want)):
            msg = "This is twice the required value: look for a factor 2 that was added or not halved."
        elif want != 0 and abs(g - want / 2) <= 1e-6 * max(1.0, abs(want)):
            msg = "This is half the required value: look for a factor 2 that was dropped."
        elif want > 1 and abs(g) <= 1 and abs(g * 100 - want) < 1e-6 * want:
            msg = "A probability or frequency was entered where a count is wanted: multiply by N."
        elif want != 0 and 0 < abs(g - want) / abs(want) < 5e-3:
            msg = "Very close: check rounding. Use more digits or an exact fraction."
        if msg:
            out[f] = msg
    return out


GRADERS = {"order": grade_order, "multiselect": grade_multiselect, "classify": grade_classify, "choice": grade_choice, "numeric": grade_numeric, "composite": grade_composite, "rubric": grade_rubric}


def grade(gate: Mapping[str, Any], answer: Any) -> GateResult:
    gid = str(gate.get("id", "?"))
    kind = gate.get("kind")
    if kind not in GRADERS:
        raise GateSpecError(f"gate {gid}: unknown grader kind {kind!r}; expected one of {sorted(GRADERS)}")
    return GRADERS[kind](gate, answer, gid)


@dataclass
class GateAttempts:
    """Retry/hint/reveal state for one gate (UI-independent). Revealing never marks the gate passed."""
    gate: Mapping[str, Any]
    submissions: int = 0
    passed: bool = False
    revealed: bool = False
    last: GateResult | None = None
    last_answer: Any = None
    history: list[bool] = field(default_factory=list)

    def submit(self, answer: Any) -> GateResult:
        res = grade(self.gate, answer)
        self.submissions += 1
        self.history.append(res.passed)
        self.last = res
        self.last_answer = answer
        if res.passed:
            self.passed = True
        return res

    def hints_visible(self) -> list[str]:
        """Hint 1 after the first incorrect submission, Hint 2 after the second; none once passed is irrelevant to correctness."""
        wrong = sum(1 for h in self.history if not h)
        hints = list(self.gate.get("hints", ()))
        return hints[: min(wrong, len(hints))]

    def can_reveal(self) -> bool:
        return self.submissions >= 1

    def reveal(self) -> bool:
        if not self.can_reveal():
            return False
        self.revealed = True
        return True
