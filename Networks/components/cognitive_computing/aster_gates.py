"""Structured assessment gates for Cognitive Computing Arc 0. Pure (no Streamlit): a gate is data (fields, accepted answers, diagnostic
feedback, staged hints, worked path) plus a pure checker. The Streamlit renderer (aster_workbench) only displays a gate and calls
check_gate(); answer keys never enter YAML config or the learner-visible UI.

Design rules (spec section 10):
  * a wrong answer's message diagnoses the misconception - it never contains the correct answer;
  * hints escalate with attempts; the worked path is offered only after repeated attempts;
  * completion requires check_gate(...)["passed"], never a click or non-empty text.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from typing import Any, Callable

from components.cognitive_computing import aster_model as model
from components.cognitive_computing import aster_scenarios as sc

OK, WRONG, MISSING = "ok", "wrong", "missing"


@dataclass(frozen=True)
class Field:
    id: str
    label: str
    kind: str                                   # 'single' | 'multi' | 'number' | 'rows'
    options: tuple[tuple[str, str], ...] = ()   # ((value, label), ...)
    answer: Any = None                          # single: value or frozenset of accepted | multi: frozenset | number: float | rows: {row: value|frozenset}
    rows: tuple[tuple[str, str], ...] = ()      # for 'rows': ((row_id, row_label), ...)
    tol: float = 0.0
    feedback: dict = field(default_factory=dict)  # option value (or (row_id, value)) -> misconception message
    wrong: str = "Not quite - revisit this item."
    help: str = ""
    min_select: int = 0
    max_select: int = 99
    number_feedback: Callable[[float, dict], str | None] | None = None
    unit: str = ""
    any_of: bool = False                        # multi: ANY subset of the options within min/max is structurally valid (no single key)


@dataclass(frozen=True)
class Gate:
    id: str
    mission: str
    title: str
    prompt: str
    fields: tuple[Field, ...] = ()
    hints: tuple[str, ...] = ()
    worked: str = ""
    pass_message: str = "Validated."
    dynamic: Callable[[dict], tuple[Field, ...]] | None = None
    custom: Callable[[dict, dict | None], dict] | None = None   # (answers, artifact) -> {"ok": bool, "fields": {fid: {state,message}}, "messages": [...]}


def O(*pairs: tuple[str, str]) -> tuple[tuple[str, str], ...]:
    return tuple(pairs)


def _accepted(answer: Any) -> set:
    if isinstance(answer, (set, frozenset, list, tuple)):
        return set(answer)
    return {answer}


def _check_field(f: Field, answers: dict) -> dict:
    v = answers.get(f.id)
    if f.kind == "single":
        if v in (None, ""):
            return {"state": MISSING, "message": ""}
        if v in _accepted(f.answer):
            return {"state": OK, "message": ""}
        return {"state": WRONG, "message": f.feedback.get(v, f.wrong)}
    if f.kind == "multi":
        vals = set(v or [])
        if not vals:
            return {"state": MISSING, "message": ""}
        if f.any_of:
            ok = f.min_select <= len(vals) <= f.max_select and vals <= {o for o, _ in f.options}
            return {"state": OK if ok else WRONG, "message": "" if ok else f.wrong}
        if len(vals) < f.min_select or len(vals) > f.max_select:
            return {"state": WRONG, "message": f.wrong}
        target = set(f.answer)
        if vals == target:
            return {"state": OK, "message": ""}
        extra, lacking = vals - target, target - vals
        for x in sorted(extra):
            if x in f.feedback:
                return {"state": WRONG, "message": f.feedback[x]}
        return {"state": WRONG, "message": f.feedback.get("_missing", f.wrong) if lacking and not extra else f.wrong}
    if f.kind == "number":
        if v is None or v == "":
            return {"state": MISSING, "message": ""}
        try:
            x = float(v)
        except (TypeError, ValueError):
            return {"state": WRONG, "message": "Enter a number."}
        if abs(x - float(f.answer)) <= f.tol + 1e-9:
            return {"state": OK, "message": ""}
        custom = f.number_feedback(x, answers) if f.number_feedback else None
        return {"state": WRONG, "message": custom or f.wrong}
    if f.kind == "rows":
        got = v or {}
        row_res, any_missing, any_wrong = {}, False, False
        for rid, _label in f.rows:
            rv = got.get(rid)
            if rv in (None, ""):
                row_res[rid] = {"state": MISSING, "message": ""}
                any_missing = True
            elif rv in _accepted(f.answer[rid]):
                row_res[rid] = {"state": OK, "message": ""}
            else:
                row_res[rid] = {"state": WRONG, "message": f.feedback.get((rid, rv), f.feedback.get(rid, f.wrong))}
                any_wrong = True
        state = WRONG if any_wrong else (MISSING if any_missing else OK)
        return {"state": state, "message": "", "rows": row_res}
    raise ValueError(f"unknown field kind {f.kind!r}")


def gate_fields(gate: Gate, answers: dict) -> tuple[Field, ...]:
    return gate.dynamic(answers) if gate.dynamic else gate.fields


def check_gate(gate_id: str, answers: dict | None, artifact: dict | None = None) -> dict:
    """Pure validation. Returns {passed, fields: {fid: {state, message, rows?}}, messages, answered}. Missing answers never pass."""
    gate = GATES[gate_id]
    answers = dict(answers or {})
    results = {f.id: _check_field(f, answers) for f in gate_fields(gate, answers)}
    messages: list[str] = []
    ok = all(r["state"] == OK for r in results.values()) and bool(results)
    if gate.custom is not None:
        extra = gate.custom(answers, artifact)
        for fid, r in extra.get("fields", {}).items():
            results[fid] = r
        messages.extend(extra.get("messages", []))
        ok = ok and bool(extra.get("ok", True)) and all(r["state"] == OK for r in results.values())
    answered = any(r["state"] != MISSING for r in results.values())
    return {"passed": bool(ok), "fields": results, "messages": messages, "answered": answered}


# --- gate definitions -------------------------------------------------------------------------------------------------------------

GATES: dict[str, Gate] = {}


def _add(g: Gate) -> Gate:
    if isinstance(g.fields, Field):                 # tolerate fields=(Field(...)) written without a trailing comma
        g = replace(g, fields=(g.fields,))
    GATES[g.id] = g
    return g


# ---------------- Mission 1 ----------------

_add(Gate(
    id="m1_first_call", mission="CC0-M1", title="Make a first call",
    prompt="What is the most defensible next step with the information available right now?",
    fields=(Field("call", "Next step", "single",
                  options=O(("fire", "Declare a confirmed fire immediately."),
                            ("ignore", "Ignore the alert because the smoke reading is zero."),
                            ("verify", "Verify the discrepant temperature reading while keeping the situation under observation."),
                            ("disable", "Disable T07 and continue normal operation.")),
                  answer="verify",
                  feedback={
                      "fire": "The high reading is important, but one high reading does not establish the cause. What independent evidence would strengthen or weaken that conclusion?",
                      "ignore": "A zero from a fresh smoke detector is useful evidence, but it does not prove that every hazard is absent. What other signals disagree with the high temperature?",
                      "disable": "A sensor that may be wrong still needs investigation. Removing it without a replacement check could hide a developing problem."})),
    hints=("Think about what you can claim and what you cannot yet claim. A cautious decision does not need certainty.",),
    pass_message="Defensible: you did not claim certainty, and you did not discard evidence. A cautious decision can still be a clear one. What would you check first? You will record that in a moment."))

_STATEMENTS = (("s1", "“T07 reports 32.4 °C.”"), ("s2", "“There is a fire in the room.”"),
               ("s3", "“The alarm rule emitted an alert.”"), ("s4", "“Inspect the probe mount.”"))
_KINDS = O(("observation", "Observation"), ("interpretation", "Interpretation / hypothesis"),
           ("system_output", "System (model) output"), ("action", "Proposed action"))
_classify_fb = {
    ("s1", "interpretation"): "A reading is recorded by a sensor. Is it a proposed explanation, or something that was measured?",
    ("s1", "system_output"): "The sensor reports; the alarm rule has not been applied yet in this statement. Who produced this value?",
    ("s1", "action"): "A reading describes the world; it does not say what anyone should do.",
    ("s2", "observation"): "Nobody measured a fire here. Is this recorded by an instrument, or proposed to explain the readings?",
    ("s2", "system_output"): "No rule or model emitted this. Who is proposing it, and on what evidence?",
    ("s2", "action"): "It says what might be true, not what to do about it.",
    ("s3", "observation"): "The rule produced this from an input. Was it measured, or computed by a mechanism?",
    ("s3", "interpretation"): "An output states what the rule did, not why the world is the way it is.",
    ("s3", "action"): "Emitting an alert is the rule's output; choosing what to do about it is a separate step.",
    ("s4", "observation"): "Nothing here was measured. Is it describing what is, or what to do?",
    ("s4", "interpretation"): "It does not explain the readings; it proposes something to do.",
    ("s4", "system_output"): "The alarm rule did not emit this. It is a choice made by a person or a later layer.",
}
_add(Gate(
    id="m1_classify", mission="CC0-M1", title="Observation, conclusion, or action?",
    prompt="Classify each statement. Keep what was measured, what is proposed as an explanation, what a rule emitted, and what to do separate.",
    fields=(Field("rows", "Classify each statement", "rows", options=_KINDS, rows=_STATEMENTS,
                  answer={"s1": "observation", "s2": "interpretation", "s3": "system_output", "s4": "action"}, feedback=_classify_fb),),
    hints=("Ask of each statement: was it measured, proposed as an explanation, emitted by a rule, or a choice about what to do?",),
    pass_message="Each statement sits in the right place. The alarm result and the physical cause are separate questions."))

_EVIDENCE_OPTS = O(("A-T07", "T07 = 32.4 °C"), ("A-T03", "T03 = 25.1 °C"), ("A-smoke", "smoke = 0 (fresh)"), ("A-load", "load = 1.1 kW"),
                   ("A-trend", "T07 trend approximately flat"), ("A-report", "operator report: warm air near the east vent, no visible smoke"))
_CHECK_OPTS = O(("probe_position", "Verify where the T07 probe is mounted"), ("sensor_history", "Inspect recent history of both temperature sensors"),
                ("smoke_freshness", "Confirm the smoke reading is fresh"), ("core_temperature", "Take an independent reading in the core area"))


_add(Gate(
    id="m1_hypothesis", mission="CC0-M1", title="Record your hypothesis",
    prompt="This is a provisional record, not a grade. Later missions revisit it so you can see how your reasoning changes.",
    fields=(Field("status", "Current status", "single",
                  options=O(("confirmed_hazard", "Confirmed hazard"), ("no_hazard", "No hazard"), ("uncertain_verify", "Uncertain / verify")),
                  answer=frozenset({"confirmed_hazard", "no_hazard", "uncertain_verify"})),
            Field("evidence", "The two most relevant pieces of evidence", "multi", options=_EVIDENCE_OPTS,
                  answer=frozenset(v for v, _ in _EVIDENCE_OPTS), min_select=2, max_select=2, any_of=True,
                  wrong="Choose exactly two pieces of evidence."),
            Field("next_check", "The next measurement or check you would request", "single", options=_CHECK_OPTS,
                  answer=frozenset(v for v, _ in _CHECK_OPTS))),
    pass_message="Recorded as a provisional hypothesis. You will compare it with your final conclusion in Mission 8."))
# ---------------- Mission 2 ----------------

_CLAIMS = O(("detected", "Smoke was detected by that sensor at that time"),
            ("not_detected", "Smoke was not detected by that sensor at that time"),
            ("no_claim", "Nothing can be claimed about smoke either way"),
            ("room_safe", "The whole room is safe"))
_add(Gate(
    id="m2_states", mission="CC0-M2", title="Missing does not mean zero",
    prompt="For each smoke state, choose the strongest claim the engineer is entitled to make.",
    fields=(Field("rows", "What does each state allow?", "rows", options=_CLAIMS,
                  rows=(("fresh_zero", "0 - fresh reading, smoke not detected"), ("fresh_detected", "1 - fresh reading, smoke detected"),
                        ("unknown", "unknown - no fresh reading available")),
                  answer={"fresh_zero": "not_detected", "fresh_detected": "detected", "unknown": "no_claim"},
                  feedback={("fresh_zero", "room_safe"): "A fresh zero is evidence about one sensor at one time. Does it speak for the whole room?",
                            ("fresh_zero", "detected"): "Zero and one mean different things. Which does a zero report?",
                            ("fresh_zero", "no_claim"): "A fresh zero is a real measurement. It is evidence, even if limited.",
                            ("fresh_detected", "room_safe"): "Think about what a detection tells you.",
                            ("fresh_detected", "not_detected"): "Reread the state: which value means a detection?",
                            ("fresh_detected", "no_claim"): "A fresh detection is a real measurement; it supports a claim about that sensor.",
                            ("unknown", "not_detected"): "No fresh reading exists. Can 'not detected' be claimed without a measurement?",
                            ("unknown", "detected"): "No fresh reading exists. Can 'detected' be claimed without a measurement?",
                            ("unknown", "room_safe"): "With no fresh reading, what does the evidence say about smoke at all?"}),),
    hints=("A measured zero and a missing value are different kinds of evidence. Which rows involve a real, fresh measurement?",),
    pass_message="Right: a fresh zero is evidence about that measurement; unknown permits no claim either way."))

_add(Gate(
    id="m2_alignment", mission="CC0-M2", title="Align the clocks",
    prompt="Scenario B's T07 readings arrive as an unordered list. Put them in time order, then say what goes wrong without timestamps.",
    fields=(Field("order", "Chronological order of the readings (earliest first)", "rows",
                  options=O(("0212", "02:12 · 26.0 °C"), ("0214", "02:14 · 27.2 °C"), ("0216", "02:16 · 28.4 °C")),
                  rows=(("first", "First"), ("second", "Second"), ("third", "Third")),
                  answer={"first": "0212", "second": "0214", "third": "0216"},
                  wrong="Check the timestamps on each reading: which was taken earliest?"),
            Field("risk", "If the readings are combined without timestamps, what can go wrong?", "single",
                  options=O(("false_story", "The order and elapsed time are lost, so a rise can be misread as a fall or as noise"),
                            ("no_effect", "Nothing: the same values are present, so the story is the same"),
                            ("values_change", "The temperature values themselves change")),
                  answer="false_story",
                  feedback={"no_effect": "The values are the same, but a trend is about how they change over time. Can you compute that without order?",
                            "values_change": "The values stay the same. What is lost?"})),
    hints=("A trend needs both the values and when they were measured.",),
    pass_message="Correct chronology restored. Without timestamps the values survive but the story does not."))

_add(Gate(
    id="m2_conflict", mission="CC0-M2", title="Conflicting evidence",
    prompt="T07 is high; T03 is much lower; smoke is zero; load is normal; the operator saw warm air near the vent. Which statement is justified?",
    fields=(Field("verdict", "Justified statement", "single",
                  options=O(("ignore_t07", "The high T07 reading must be false, so it can be ignored."),
                            ("fire", "There is definitely a fire."),
                            ("investigate", "The signals disagree, so the discrepancy should be investigated; the cause is not yet known."),
                            ("safe", "Smoke is zero, so the room is safe.")),
                  answer="investigate",
                  feedback={"ignore_t07": "T07 is a real local measurement. Evidence that disagrees is a reason to investigate, not to delete it.",
                            "fire": "Several signals do not support a fire. What does the disagreement actually establish?",
                            "safe": "One fresh zero cannot settle the question while another signal is high."})),
    hints=("Which statement claims no more than the evidence supports?",),
    pass_message="You claimed only what the evidence supports: a discrepancy to investigate."))

_REQ_CHECKS = O(("probe_position", "Verify T07 probe placement"), ("sensor_history", "Inspect recent sensor history"),
                ("smoke_freshness", "Re-read the smoke channel's freshness"), ("core_temperature", "Inspect core-area temperature independently"),
                ("maintenance_record", "Obtain the later maintenance record"))
_UTILITY = O(("representative", "Tests whether T07 represents the room"), ("fresh", "Tests whether the smoke zero is current"),
             ("history", "Shows whether the high value is new or steady"), ("independent", "Gives an independent reading of the core area"),
             ("hindsight", "Explains the event only in hindsight"))
_UTIL_ANS = {"probe_position": "representative", "sensor_history": "history", "smoke_freshness": "fresh",
             "core_temperature": "independent", "maintenance_record": "hindsight"}
_CHECK_LABEL = dict(_REQ_CHECKS)


def _req_dynamic(answers: dict) -> tuple[Field, ...]:
    base = Field("checks", "Choose up to two checks to request now", "multi", options=_REQ_CHECKS,
                 answer=frozenset(v for v, _ in _REQ_CHECKS), min_select=1, max_select=2, any_of=True, wrong="Choose one or two checks.")
    fields = [base]
    for c in (answers.get("checks") or []):
        if c in _UTIL_ANS:
            fields.append(Field(f"util_{c}", f"What does '{_CHECK_LABEL[c]}' tell you?", "single", options=_UTILITY, answer=_UTIL_ANS[c],
                                wrong="That is not what this check provides. What question does it answer?"))
    return tuple(fields)


def _req_custom(answers: dict, artifact: dict | None) -> dict:
    checks = set(answers.get("checks") or [])
    msgs, ok, fields = [], True, {}
    if "maintenance_record" in checks:
        ok = False
        msgs.append("The maintenance record is a later record. It could explain the event in hindsight, but it was not available to the "
                    "duty engineer at 02:17. Choose a check that could be made at decision time.")
        fields["checks"] = {"state": WRONG, "message": ""}
    elif not checks:
        ok = False
    return {"ok": ok, "fields": fields, "messages": msgs}


_add(Gate(
    id="m2_requests", mission="CC0-M2", title="Request the next piece of evidence",
    prompt="Choose up to two checks and say what each one would tell you. Think about what could be done at 02:17.",
    dynamic=_req_dynamic, custom=_req_custom,
    hints=("Ask of each check: could it be done at decision time, and which uncertainty would it reduce?",),
    pass_message="Good requests: each could be made at decision time and each reduces a specific uncertainty."))

_ROLE_OPTS = O(("observation", "Observation"), ("derived", "Derived quantity"), ("hypothesis", "Interpretation / hypothesis"),
               ("model_output", "Model output"), ("action", "Action"), ("later_ground_truth", "Later ground truth"))
_LEDGER_ROWS = (("A-T07", "T07 = 32.4 °C at 02:17"), ("A-T03", "T03 = 25.1 °C at 02:17"), ("A-smoke", "smoke = 0, fresh, at 02:17"),
                ("A-report", "Operator: “Warm air near the east vent. No visible smoke.”"),
                ("A-delta", "ΔT = 32.4 - 25.1 = 7.3 °C"), ("A-rule", "Legacy rule output: alert emitted"),
                ("A-hyp", "“There is a fire in the equipment room.” (a proposed explanation)"),
                ("A-action", "“Verify T07 probe placement.”"), ("A-log", "A later service-log entry about T07 (written after the alert)"))
_LEDGER_ANS = {"A-T07": "observation", "A-T03": "observation", "A-smoke": "observation", "A-report": "observation", "A-delta": "derived",
               "A-rule": "model_output", "A-hyp": "hypothesis", "A-action": "action", "A-log": "later_ground_truth"}
_ROLE_FB = {
    "observation": "An observation is a value or report recorded from a source. Was this recorded directly, or calculated, emitted or proposed?",
    "derived": "A derived quantity is calculated from observations. Is this calculated, or recorded directly?",
    "hypothesis": "A hypothesis proposes an explanation. Does this item explain something, or record/emit/compute something?",
    "model_output": "A model output is what a computational mechanism emits. Which mechanism emitted this?",
    "action": "An action is a choice about what to do. Is this item a choice, or a description of the situation?",
    "later_ground_truth": "A later ground-truth record becomes known after the decision. Could the engineer have had this at 02:17?",
}
_add(Gate(
    id="m2_ledger", mission="CC0-M2", title="Build the evidence ledger",
    prompt="Assign each item its role. The ledger saved to your Blueprint keeps source, time, value, status, known limit and role together.",
    fields=(Field("rows", "Role of each item", "rows", options=_ROLE_OPTS, rows=_LEDGER_ROWS, answer=_LEDGER_ANS,
                  feedback={(r, o): _ROLE_FB[o] for r, _ in _LEDGER_ROWS for o in _ROLE_FB}),),
    hints=("Sort by origin: recorded by an instrument or person, calculated from recordings, emitted by a rule, proposed as an explanation, "
           "chosen as a next step, or learned only later.",),
    pass_message="Ledger complete. It will be saved to your Blueprint with its provenance."))

# ---------------- Mission 3 ----------------

_add(Gate(
    id="m3_trace", mission="CC0-M3", title="Trace the alarm, one step at a time",
    prompt="Scenario A, rule A(T07) = 1 if T07 ≥ τ, otherwise 0. Fill in each step of the trace.",
    fields=(Field("input", "1. Input: T07 (°C)", "single", options=O(("25.1", "25.1"), ("30.0", "30.0"), ("32.4", "32.4"), ("7.3", "7.3")),
                  answer="32.4", wrong="T07 is the reading from the east-exhaust probe in Scenario A."),
            Field("threshold", "2. Configured threshold τ (°C)", "single", options=O(("25.1", "25.1"), ("30.0", "30.0"), ("32.4", "32.4"), ("7.3", "7.3")),
                  answer="30.0", wrong="τ is the value the rule was configured with, not a reading."),
            Field("comparison", "3. Is T07 ≥ τ?", "single", options=O(("true", "True"), ("false", "False")), answer="true",
                  wrong="Compare your two numbers. Is the first at least as large as the second?"),
            Field("output", "4. Output A", "single", options=O(("1", "A = 1 (alert emitted)"), ("0", "A = 0 (no alert from this rule)")), answer="1",
                  wrong="Apply the rule to the result of your comparison."),
            Field("meaning", "5. What has this trace established?", "single",
                  options=O(("why_alerted", "Why the software alerted; the physical cause is not yet identified"),
                            ("fire", "That there is a fire"), ("room_hot", "That the whole room is hot"), ("sensor_bad", "That T07 is faulty")),
                  answer="why_alerted",
                  feedback={"fire": "The trace shows how a rule mapped an input to an output. Does it say anything about the cause?",
                            "room_hot": "T07 is one probe in one place. Does the rule know about the rest of the room?",
                            "sensor_bad": "The trace does not examine T07's placement or health."})),
    hints=("The rule compares one reading with one configured number. Which two numbers does it compare?",
           "Take the T07 reading and the configured threshold, then ask whether the reading is at least as large as the threshold."),
    worked="Input T07 = 32.4 °C. Threshold τ = 30.0 °C. Is 32.4 ≥ 30.0? True. So A = 1: the rule emits an alert. "
           "This explains why the software alerted; it does not identify the physical cause.",
    pass_message="Trace complete: 32.4 ≥ 30.0, so A = 1. You explained why the software alerted, which is not the same as knowing the cause."))


def _delta_fb(v: float, answers: dict) -> str | None:
    if abs(v + 7.3) < 0.06:
        return "Check the order of the subtraction: ΔT is T07 minus T03."
    if abs(v - 57.5) < 0.06:
        return "A difference comes from subtracting, not adding."
    return "That does not match the subtraction of the two readings."


_TEMP_PICK = O(("25.1", "25.1 °C"), ("32.4", "32.4 °C"), ("30.0", "30.0 °C"), ("1.1", "1.1 kW"))
_add(Gate(
    id="m3_delta", mission="CC0-M3", title="Sensor disagreement",
    prompt="ΔT = T07 - T03. Step 1: pick the two Scenario A temperature readings. Step 2: calculate the signed difference, with its unit.",
    fields=(Field("t07", "Step 1a - T07 reading", "single", options=_TEMP_PICK, answer="32.4", wrong="Pick the east-exhaust probe's reading."),
            Field("t03", "Step 1b - T03 reading", "single", options=_TEMP_PICK, answer="25.1", wrong="Pick the core-area probe's reading."),
            Field("delta", "Step 2a - ΔT (number)", "number", answer=7.3, tol=0.05, number_feedback=_delta_fb),
            Field("unit", "Step 2b - unit", "single", options=O(("c", "°C"), ("cpm", "°C/min"), ("kw", "kW")), answer="c",
                  wrong="A difference between two temperatures has the unit of temperature.")),
    hints=("ΔT = T07 - T03. Which two readings go in?", "Write T07 first, subtract T03, keep one decimal place, and keep the unit of the readings."),
    worked="ΔT = 32.4 - 25.1 = 7.3 °C. The sensors differ by 7.3 °C: a reason to investigate placement, timing and faults. "
           "It does not say which sensor is wrong or whether a hazard exists.",
    pass_message="ΔT = 7.3 °C. The two sensors disagree - a reason to investigate, not a verdict on which one is wrong."))

_RDG = O(("0212", "02:12 · 26.0 °C"), ("0214", "02:14 · 27.2 °C"), ("0216", "02:16 · 28.4 °C"))
_add(Gate(
    id="m3_rate", mission="CC0-M3", title="A trend can matter before a threshold is crossed",
    prompt="Scenario B, T07 over the window shown. r = (T_end - T_start) / (t_end - t_start). Work through the five steps.",
    fields=(Field("start", "Step 1a - start reading (earliest of the window)", "single", options=_RDG, answer="0212",
                  wrong="The window runs from its earliest to its latest reading."),
            Field("end", "Step 1b - end reading (latest of the window)", "single", options=_RDG, answer="0216",
                  wrong="The window runs from its earliest to its latest reading."),
            Field("change", "Step 2 - temperature change (°C) = end - start", "number", answer=2.4, tol=0.05,
                  number_feedback=lambda v, a: "Subtract the start reading from the end reading."),
            Field("elapsed", "Step 3 - elapsed time (minutes) = end time - start time", "number", answer=4.0, tol=0.0,
                  number_feedback=lambda v, a: "Subtract the start time from the end time, in minutes."),
            Field("rate", "Step 4a - rate (number) = change / elapsed", "number", answer=0.6, tol=0.005,
                  number_feedback=lambda v, a: "Divide the change by the elapsed time." if abs(v - 9.6) > 0.01 else "Divide the change by the time, not multiply."),
            Field("unit", "Step 4b - unit", "single", options=O(("c", "°C"), ("cpm", "°C/min"), ("cph", "°C/hour")), answer="cpm",
                  wrong="A rate is a change per unit of time."),
            Field("meaning", "Step 5 - interpretation", "single",
                  options=O(("below_but_rising", "28.4 °C is below the threshold, yet T07 has been rising over this window"),
                            ("safe", "28.4 °C is below the threshold, so nothing is developing"),
                            ("promise", "The temperature will keep rising at exactly this rate")),
                  answer="below_but_rising",
                  feedback={"safe": "A single reading below the threshold ignores how it got there. What does the rate say?",
                            "promise": "The rate describes one interval. Can it be promised to continue unchanged?"})),
    hints=("A rate compares how much something changed with how long it took. Which readings bound the window?",
           "Change = end - start. Elapsed time = end time - start time, in minutes. Then divide change by elapsed time."),
    worked="Change: 28.4 - 26.0 = 2.4 °C. Elapsed: 02:16 - 02:12 = 4 min. Rate: 2.4 / 4 = 0.6 °C/min. 28.4 °C is below the 30.0 °C "
           "threshold, but T07 has been rising by 0.6 °C/min over this window. The rate is an estimate for the interval, not a promise.",
    pass_message="r = 2.4 / 4 = 0.6 °C/min. Below the threshold but rising - and the rate is an estimate for this interval, not a promise."))

_add(Gate(
    id="m3_boundary", mission="CC0-M3", title="The boundary case",
    prompt="Set τ = 41.0 °C. Scenario D's T07 is exactly 41.0 °C. What does the rule output at exactly this threshold?",
    fields=(Field("out", "Rule output at T07 = τ", "single", options=O(("ALERT", "ALERT (A = 1)"), ("NO ALERT", "NO ALERT (A = 0)")), answer="ALERT",
                  wrong="Recall the rule's definition: is the comparison 'strictly greater than', or 'greater than or equal to'?"),),
    hints=("Reread the rule: A = 1 when T07 ≥ τ.",),
    pass_message="The comparison is inclusive (≥): equality alerts. Boundary behaviour is part of what a rule means."))

_IGN = O(("T03", "T03 (the other temperature sensor)"), ("smoke", "the smoke reading and its freshness"), ("load", "electrical load"),
         ("trend", "the recent trend"), ("report", "the operator report"), ("T07", "T07 itself"), ("tau", "the configured threshold"))
_add(Gate(
    id="m3_save", mission="CC0-M3", title="Save the baseline",
    prompt="Confirm the baseline rule, then name exactly what it ignores. Reset restores the canonical defaults without touching your other Blueprint content.",
    fields=(Field("threshold", "Baseline threshold τ (°C)", "single", options=O(("28.0", "28.0"), ("30.0", "30.0"), ("32.4", "32.4")), answer="30.0",
                  wrong="The legacy rule was configured with a different value; see the rule definition."),
            Field("ignores", "Which inputs does the legacy rule NOT use?", "multi", options=_IGN,
                  answer=frozenset({"T03", "smoke", "load", "trend", "report"}),
                  feedback={"T07": "T07 is the one input the rule does use.", "tau": "The threshold is the rule's configuration, which it does use.",
                            "_missing": "Something else is also unused. Recall M3-S7."},
                  wrong="Review the rule: A depends only on T07 and τ.")),
    custom=lambda answers, art: {"ok": bool(art) and all(_gate_passed(art, g) for g in ("m3_trace", "m3_delta", "m3_rate")),
                                 "fields": {}, "messages": [] if (art and all(_gate_passed(art, g) for g in ("m3_trace", "m3_delta", "m3_rate")))
                                 else ["Complete the threshold trace, the sensor difference and the rate calculation first."]},
    hints=("The rule's output is a function of two things only.",),
    pass_message="Baseline saved: threshold rule τ = 30.0 °C, ΔT = 7.3 °C, r = 0.6 °C/min - and a clear list of what the rule cannot see."))


def _gate_passed(artifact: dict | None, gate_id: str) -> bool:
    if not artifact:
        return False
    ans = artifact.get("gate_evidence", {}).get(gate_id)
    if not isinstance(ans, dict):
        return False
    return check_gate(gate_id, ans.get("answers"), artifact)["passed"]


gate_passed = _gate_passed

# ---------------- Mission 4 ----------------

_add(Gate(
    id="m4_predict", mission="CC0-M4", title="Predict before revealing",
    prompt="Scenario A, with only what was known at 02:17 (no later record). Commit a prediction first.",
    fields=(Field("legacy", "What does the legacy rule output?", "single", options=O(("ALERT", "ALERT (A = 1)"), ("NO ALERT", "NO ALERT (A = 0)")),
                  answer="ALERT", wrong="Apply the rule to T07 = 32.4 °C and τ = 30.0 °C."),
            Field("reading", "Which operational interpretation is justified now?", "single",
                  options=O(("confirmed", "A confirmed severe event"), ("verify", "An alert that justifies verification; the cause is not yet known"),
                            ("sensor_fault", "A proven sensor fault"), ("nothing", "Nothing needs checking")),
                  answer="verify",
                  feedback={"confirmed": "Severity needs more than one high reading. What else is known at 02:17?",
                            "sensor_fault": "A discrepancy suggests a fault is possible. Is it proven?",
                            "nothing": "The rule alerted and two sensors disagree. Can that be dismissed?"})),
    hints=("Separate the rule's output from what you can justify about the world.",),
    pass_message="Prediction committed. Now see what hindsight adds - and what it does not change about the 02:17 decision."))

_add(Gate(
    id="m4_reveal", mission="CC0-M4", title="Then and now",
    prompt="After the reveal: which statement was NOT known to the duty engineer at 02:17?",
    fields=(Field("later", "Not known at 02:17", "single",
                  options=O(("t07", "T07 read 32.4 °C"), ("smoke", "The smoke detector reported a fresh 0"),
                            ("bracket", "The T07 bracket had loosened and the probe had moved toward the exhaust path"),
                            ("report", "An operator reported warm air near the east vent")),
                  answer="bracket", wrong="Which of these is only known from the later service record?"),),
    custom=lambda answers, art: {"ok": _gate_passed(art, "m4_predict"), "fields": {},
                                 "messages": [] if _gate_passed(art, "m4_predict") else ["Commit your prediction before the reveal."]},
    pass_message="Yes - the service finding is later evidence. It explains the 02:17 reading; it was not available to inform it."))

_add(Gate(
    id="m4_missed", mission="CC0-M4", title="The missed development",
    prompt="Scenario B at 02:16, before any later diagnosis: T07 = 28.4 °C, τ = 30.0 °C.",
    fields=(Field("legacy", "Legacy rule output", "single", options=O(("ALERT", "ALERT (A = 1)"), ("NO ALERT", "NO ALERT (A = 0)")), answer="NO ALERT",
                  wrong="Compare 28.4 with the threshold."),
            Field("why", "Why does the rule stay silent despite the evidence?", "single",
                  options=O(("ignores_context", "T07 is below τ, and the rule ignores the trend, T03, load and the operator report"),
                            ("tau_high", "τ = 30.0 °C is simply too high for every case"),
                            ("t07_faulty", "T07 must be faulty"), ("no_evidence", "There is no other evidence")),
                  answer="ignores_context",
                  feedback={"tau_high": "Lowering one threshold for all cases would change other cases too. What information is the rule not using?",
                            "t07_faulty": "In this incident T07 was correctly positioned. What else is available?",
                            "no_evidence": "Look at the trend, load, T03 and the operator report."})),
    hints=("The rule takes one input. What other evidence exists in Scenario B?",),
    pass_message="The rule is silent because its one input is below τ - while the other evidence points to a developing problem."))

_add(Gate(
    id="m4_terms", mission="CC0-M4", title="Errors relative to an explicit label",
    prompt="Each row names its target label. Classify the legacy rule's output against that label.",
    fields=(Field("rows", "Outcome for each case", "rows",
                  options=O(("tp", "True positive"), ("fp", "False positive"), ("tn", "True negative"), ("fn", "False negative")),
                  rows=(("a_severe", "Scenario A - target: confirmed severe event (it was not)"),
                        ("b_inv", "Scenario B - target: needs investigation (it did)"),
                        ("c_inv", "Scenario C - target: needs investigation (it did not)"),
                        ("d_inv", "Scenario D - target: needs investigation (it did)")),
                  answer={"a_severe": "fp", "b_inv": "fn", "c_inv": "tn", "d_inv": "tp"},
                  wrong="Recall: the rule's output (alert / no alert) is compared with the stated label.",
                  feedback={"a_severe": "Did the rule alert? Was the target event actually present?",
                            "b_inv": "Did the rule alert? Was the target (investigation needed) actually present?",
                            "c_inv": "Did the rule alert? Was the target present?",
                            "d_inv": "Did the rule alert? Was the target present?"}),),
    hints=("Positive means the rule flags the target. Compare the flag with whether the label says the target is present.",),
    pass_message="Same legacy output, different words: whether A is a 'false alarm' depends on the target label. Four cases are not an accuracy estimate."))

_CASES = O(("A", "Scenario A - high T07 alone, no corroboration"), ("B", "Scenario B - below threshold but rising, with other concerns"),
           ("C", "Scenario C - an ordinary case"), ("D", "Scenario D - several corroborating severe signals"))
_ASSUME = O(("single_hot", "A single hot reading represents the room"), ("below_ok", "A reading below the threshold means nothing is developing"),
            ("ordinary_ok", "Ordinary cases produce no alert"), ("corroborated", "Several independent signals agree"))
_add(Gate(
    id="m4_counterexample", mission="CC0-M4", title="Find a counterexample",
    prompt="Choose the case that exposes a limitation of the threshold-only rule, and the assumption it challenges.",
    fields=(Field("case", "Case", "single", options=_CASES, answer=frozenset({"A", "B"}),
                  feedback={"C": "Does the rule give a wrong or unhelpful result here?",
                            "D": "In this case the alert agrees with hindsight. Which case shows the rule failing the task?"}),
            Field("assumption", "The assumption this case challenges", "single", options=_ASSUME, answer=frozenset({"single_hot", "below_ok"}),
                  wrong="Which assumption built into the rule does your case break?")),
    custom=lambda answers, art: ({"ok": (answers.get("case"), answers.get("assumption")) in (("A", "single_hot"), ("B", "below_ok")),
                                  "fields": {}, "messages": [] if (answers.get("case"), answers.get("assumption")) in (("A", "single_hot"), ("B", "below_ok"))
                                  or not (answers.get("case") and answers.get("assumption")) else ["Your case and assumption do not match each other."]}),
    hints=("A counterexample is a case where following the rule gives a wrong or unhelpful result.",),
    pass_message="A genuine counterexample, and the assumption it breaks."))

_BLANK1 = O(("corroboration", "independent corroboration (other sensors and signals)"), ("trend", "the trend and the other evidence"),
            ("units", "the temperature units"), ("labels", "the label names"))
_BLANK2 = O(("overalert", "raise an alert that does not indicate a severe event"), ("miss", "stay silent while a problem develops"),
            ("slow", "run too slowly"), ("crash", "stop working"))


def _commit_custom(answers: dict, art: dict | None) -> dict:
    ce = ((art or {}).get("gate_evidence", {}).get("m4_counterexample") or {}).get("answers") or {}
    if not _gate_passed(art, "m4_counterexample"):
        return {"ok": False, "fields": {}, "messages": ["Select a valid counterexample first."]}
    pair = (ce.get("case"), answers.get("blank1"), answers.get("blank2"))
    ok = pair in (("A", "corroboration", "overalert"), ("B", "trend", "miss"))
    msgs = [] if ok or not (answers.get("blank1") and answers.get("blank2")) else \
        ["Check that your sentence matches the counterexample you selected."]
    if not ce:
        return {"ok": False, "fields": {}, "messages": ["Select a counterexample first."]}
    return {"ok": ok, "fields": {}, "messages": msgs}


_add(Gate(
    id="m4_commit", mission="CC0-M4", title="Commit the lesson",
    prompt="Complete the sentence for the counterexample you selected: “The threshold-only rule fails to consider ___, so it can ___.”",
    fields=(Field("blank1", "fails to consider", "single", options=_BLANK1, answer=frozenset({"corroboration", "trend"}),
                  wrong="Which limitation does your counterexample show?"),
            Field("blank2", "so it can", "single", options=_BLANK2, answer=frozenset({"overalert", "miss"}), wrong="What goes wrong as a result?"),
            Field("revised", "Your revised hypothesis about Scenario A", "single",
                  options=O(("uncertain_verify", "Uncertain: verify the discrepant reading and keep monitoring"),
                            ("confirmed_hazard", "Confirmed hazard"), ("no_hazard", "No hazard")),
                  answer=frozenset({"uncertain_verify", "confirmed_hazard", "no_hazard"}))),
    custom=_commit_custom, pass_message="Recorded: the counterexample, the limitation it exposes, and your revised hypothesis."))

# ---------------- Mission 5 ----------------

_MECH = O(("pattern", "Learned pattern detector (neural)"), ("temporal", "Temporal / recurrent model"), ("retrieval", "Case-based retrieval"),
          ("probabilistic", "Probabilistic inference"), ("constraint", "Constraint reasoning"), ("language", "Language processing"),
          ("memory", "Memory / history record"), ("evaluation", "Evaluation / feedback"))
_NEEDS = (("n1", "Detect a pattern in numerical inputs"), ("n2", "Retain context across a sequence"), ("n3", "Recall a similar prior incident"),
          ("n4", "Update a belief from conditional evidence"), ("n5", "Reject an impossible configuration"),
          ("n6", "Extract structured information from a report"), ("n7", "Record what happened across events"),
          ("n8", "Judge whether the system's output was useful"))
_add(Gate(
    id="m5_match", mission="CC0-M5", title="Match the need to a mechanism",
    prompt="Choose a plausible fit for each need. Several problems admit more than one architecture; you are choosing a sensible match.",
    fields=(Field("rows", "Need -> mechanism", "rows", options=_MECH, rows=_NEEDS,
                  answer={"n1": "pattern", "n2": frozenset({"temporal", "memory"}), "n3": "retrieval", "n4": "probabilistic",
                          "n5": "constraint", "n6": "language", "n7": "memory", "n8": "evaluation"},
                  wrong="That is not a plausible fit for this need. What does the mechanism actually do?"),),
    hints=("Match what the mechanism does (detect, retain, recall, update, reject, extract, record, judge) with what the need asks for.",),
    pass_message="Plausible fits for all eight. A real system might combine these differently."))

_add(Gate(
    id="m5_conscious", mission="CC0-M5", title="“Cognitive” does not mean conscious",
    prompt="Which statement best describes “cognitive computing” in this course?",
    fields=(Field("meaning", "Best description", "single",
                  options=O(("engineered", "Engineered mechanisms for selected information-processing capabilities, whose scope and failures must be measured"),
                            ("conscious", "Machines that think and feel as humans do"),
                            ("human_copy", "A complete reproduction of human thought"),
                            ("single_algo", "One algorithm that understands everything")),
                  answer="engineered",
                  feedback={"conscious": "A system can be useful at one task and fail badly outside its assumptions. Does the word 'cognitive' establish experience?",
                            "human_copy": "These systems implement selected capabilities. Do they reproduce human thought in full?",
                            "single_algo": "Recall M5-S1: a system combines several specialized mechanisms."})),
    pass_message="Right: selected, engineered capabilities - not consciousness, and not human thought in full."))

_GAPS = O(("corroboration", "Comparing independent signals (corroboration)"), ("trend", "Using trend / recent history"),
          ("images", "Understanding camera images"), ("generation", "Generating natural-language essays"), ("planning", "Long-horizon route planning"))
_add(Gate(
    id="m5_gaps", mission="CC0-M5", title="Explain the architecture choice",
    prompt="Choose the two capabilities the legacy rule most obviously lacks, then name the evidence that supports each judgement.",
    fields=(Field("gaps", "Two capabilities the legacy rule lacks", "multi", options=_GAPS, answer=frozenset({"corroboration", "trend"}),
                  min_select=2, max_select=2,
                  feedback={"images": "Is there any camera evidence in these scenarios? Choose gaps supported by the cases you have seen.",
                            "generation": "Nothing in the cases needs generated text. Choose gaps supported by the cases you have seen.",
                            "planning": "Nothing in the cases needs route planning. Choose gaps supported by the cases you have seen."},
                  wrong="Choose the two gaps that the cases you have analysed actually demonstrate."),
            Field("ev_corroboration", "Evidence for the corroboration gap", "single",
                  options=O(("a_delta", "Scenario A: T07 = 32.4 °C while T03 = 25.1 °C"), ("b_rate", "Scenario B: 26.0 -> 28.4 °C while below τ"),
                            ("c_routine", "Scenario C: routine readings")), answer="a_delta",
                  wrong="Which case shows two sensors disagreeing?"),
            Field("ev_trend", "Evidence for the trend gap", "single",
                  options=O(("a_delta", "Scenario A: T07 = 32.4 °C while T03 = 25.1 °C"), ("b_rate", "Scenario B: 26.0 -> 28.4 °C while below τ"),
                            ("c_routine", "Scenario C: routine readings")), answer="b_rate",
                  wrong="Which case shows a problem developing below the threshold?")),
    pass_message="Both gaps are supported by cases you analysed: corroboration (Scenario A) and trend (Scenario B)."))

_REQS = O(("provenance", "Preserve evidence provenance (source and time)"), ("freshness", "Check signal quality and freshness"),
          ("trend", "Inspect trends"), ("independent", "Compare independent signals"), ("decisions", "Track decisions"),
          ("evaluate", "Support later evaluation"), ("replace", "Replace human operators"), ("zero", "Assume a zero for missing readings"))
_add(Gate(
    id="m5_save", mission="CC0-M5", title="Save a capability-gap list",
    prompt="Select the requirements for the preliminary architecture. Two of the options are not requirements at all.",
    fields=(Field("reqs", "Requirements", "multi", options=_REQS, answer=frozenset({"provenance", "freshness", "trend", "independent", "decisions", "evaluate"}),
                  feedback={"replace": "Nothing in the cases argues for removing human judgement. Which options come from the evidence you handled?",
                            "zero": "Mission 2 showed why missing is not zero. Is that a requirement or a mistake to avoid?",
                            "_missing": "One more requirement comes straight from the cases."},
                  wrong="Select the requirements that follow from the cases.")),
    pass_message="Capability-gap list saved to your Blueprint."))

# ---------------- Mission 6 (non-architecture gates) ----------------

_add(Gate(
    id="m6_trace_reason", mission="CC0-M6", title="Why refer to the discrepancy?",
    prompt="You followed the 32.4 °C reading through the pipeline. Why should the recommendation refer to the discrepancy rather than claim a known fire?",
    fields=(Field("why", "Reason", "single",
                  options=O(("evidence", "The pipeline's evidence shows T07 and T03 disagree and the cause is unknown; a fire is not established"),
                            ("rule", "The threshold rule outputs the word 'discrepancy'"),
                            ("fire", "The alert already proves a fire"), ("hide", "Discrepancies should be hidden from operators")),
                  answer="evidence",
                  feedback={"rule": "The rule only outputs 0 or 1. Where does the discrepancy come from?",
                            "fire": "An alert is an output. What does the rest of the evidence say?",
                            "hide": "A recommendation should expose the evidence, not hide it."})),
    pass_message="The recommendation reports what the evidence supports, with its trace."))

_FAULT_LOST = O(("time", "Time ordering and elapsed-time information"), ("unknown", "The distinction between 'not detected' and 'no fresh reading'"),
                ("layer", "The evidence and response layers that check a single reading"), ("none", "Nothing was lost"))
_add(Gate(
    id="m6_break", mission="CC0-M6", title="What did the fault remove?",
    prompt="For each fault you injected, say what safeguard or information disappeared.",
    fields=(Field("rows", "Fault -> what was lost", "rows", options=_FAULT_LOST,
                  rows=(("discard_timestamps", "Discard timestamps before combining signals"), ("unknown_to_zero", "Convert unknown smoke to zero"),
                        ("detector_direct_action", "Detector issues a severe action directly")),
                  answer={"discard_timestamps": "time", "unknown_to_zero": "unknown", "detector_direct_action": "layer"},
                  wrong="Look at the trace: which step changed, and what can it no longer do?"),),
    pass_message="Each fault removed something specific - and the trace showed it."))

_WHY_ROWS = (("keeps_timestamp", "Keeping timestamps"), ("preserves_unknown", "Preserving the unknown state"), ("response_layer", "A response / evidence layer"))
_WHY_OPTS = O(("trend", "Lets the system compute a trend and respect the order of events"), ("absence", "Stops 'no fresh reading' from being treated as 'not detected'"),
              ("single", "Stops one reading from triggering a severe action on its own"), ("speed", "Makes the system run faster"))
_add(Gate(
    id="m6_save", mission="CC0-M6", title="Save the architecture",
    prompt="Explain why each safeguard matters; the rationale is saved with your architecture.",
    fields=(Field("rows", "Safeguard -> why it matters", "rows", options=_WHY_OPTS, rows=_WHY_ROWS,
                  answer={"keeps_timestamp": "trend", "preserves_unknown": "absence", "response_layer": "single"},
                  wrong="Which problem from the faults does this safeguard prevent?"),),
    custom=lambda answers, art: {"ok": bool(art and art.get("architecture", {}).get("nodes")), "fields": {},
                                 "messages": [] if (art and art.get("architecture", {}).get("nodes")) else ["Build and validate your pipeline first."]},
    pass_message="Architecture saved with stable component IDs and your rationale."))

# ---------------- Mission 7 ----------------

_add(Gate(
    id="m7_predict", mission="CC0-M7", title="Predict the policy",
    prompt="Before running anything: using the five stated rules and Scenario B's evidence (T07 28.4 °C rising 0.6 °C/min, load 1.6 kW, smoke fresh 0, chemical-smell report), what does the starter policy return?",
    fields=(Field("response", "Predicted response", "single", options=O(("MONITOR", "MONITOR"), ("INSPECT / VERIFY", "INSPECT / VERIFY"),
                                                                        ("URGENT INVESTIGATION", "URGENT INVESTIGATION")),
                  answer="URGENT INVESTIGATION",
                  feedback={"MONITOR": "Several signals are anomalous even though T07 is below the threshold. Which rule looks at combinations?",
                            "INSPECT / VERIFY": "Check the rule about a corroborated combination of trend, load and report."}),),
    pass_message="Predicted before running. Now run it and see whether the trace agrees."))

_add(Gate(
    id="m7_compare", mission="CC0-M7", title="Read the comparison matrix",
    prompt="Use the legacy-vs-layered matrix on Scenarios A-D.",
    fields=(Field("catches", "Which scenario does the layered policy escalate although the legacy rule raised no alert?", "single",
                  options=O(("A", "Scenario A"), ("B", "Scenario B"), ("C", "Scenario C"), ("D", "Scenario D")), answer="B",
                  wrong="Look for a row where the legacy output is NO ALERT but the layered response is higher than MONITOR."),
            Field("softer", "Which scenario does the layered policy treat as a verification task rather than urgent, despite the legacy alert?", "single",
                  options=O(("A", "Scenario A"), ("B", "Scenario B"), ("C", "Scenario C"), ("D", "Scenario D")), answer="A",
                  wrong="Look for a row where the legacy output is ALERT but the layered response is INSPECT / VERIFY.")),
    pass_message="Layering changes both directions: it escalates what a single threshold misses, and routes a lone discrepant alert to verification. "
                 "This is a tiny designed set, not an accuracy estimate."))

_FAILS = O(("multi_channel", "Several sensors fail together and look like corroboration"), ("misleading_report", "A misleading operator report"),
           ("delayed_ts", "Delayed or wrong timestamps corrupt the trend"), ("unseen", "An unseen pattern that triggers no rule"),
           ("poor_threshold", "A poorly chosen threshold"))
_FAIL_RULES = O(("R2", "R2 - corroborated combination"), ("R5", "R5 - anomaly present"), ("R6", "R6 - no anomaly"))
_FAIL_VALID = {"multi_channel": {"R2", "R5"}, "misleading_report": {"R2", "R5"}, "delayed_ts": {"R2", "R5"}, "unseen": {"R6"}, "poor_threshold": {"R5"}}


def _fail_custom(answers: dict, art: dict | None) -> dict:
    f, r = answers.get("failure"), answers.get("rule")
    if not f or not r:
        return {"ok": False, "fields": {}, "messages": []}
    ok = r in _FAIL_VALID.get(f, set())
    return {"ok": ok, "fields": {}, "messages": [] if ok else ["That rule is not the one your failure mode defeats. Which rule's assumption would it break?"]}


_add(Gate(
    id="m7_counterexample", mission="CC0-M7", title="A scenario that could still fool the policy",
    prompt="Adding context helps but does not create certainty. Choose a failure mode and the rule whose assumption it defeats.",
    fields=(Field("failure", "Failure mode", "single", options=_FAILS, answer=frozenset(v for v, _ in _FAILS)),
            Field("rule", "Rule whose assumption it breaks", "single", options=_FAIL_RULES, answer=frozenset(v for v, _ in _FAIL_RULES))),
    custom=_fail_custom, pass_message="A limitation that remains, tied to a specific rule. The policy is better specified, not proven safe."))

_add(Gate(
    id="m7_save", mission="CC0-M7", title="Save the experiment record",
    prompt="Saved with your policy settings, scenario runs and conclusion. Runs are recomputed from the settings, never trusted from a file.",
    fields=(Field("conclusion", "What changed compared with the threshold-only rule, and what remains?", "single",
                  options=O(("better_specified", "It uses more evidence and keeps unknown as unknown, but it is still a teaching policy and not proven safe"),
                            ("proven", "It is proven safe because all four scenarios came out right"),
                            ("accuracy", "It has 100% accuracy"), ("same", "Nothing changed")),
                  answer="better_specified",
                  feedback={"proven": "Four designed scenarios cannot prove a system safe.", "accuracy": "Four designed cases do not support a general accuracy claim.",
                            "same": "Compare the matrix: some responses differ from the legacy output."}),),
    custom=lambda answers, art: {"ok": bool(art and {r.get("scenario_id") for r in art.get("policy_experiment", {}).get("scenario_runs", [])} >= {"A", "B", "C", "D"}),
                                 "fields": {}, "messages": [] if (art and {r.get("scenario_id") for r in art.get("policy_experiment", {}).get("scenario_runs", [])} >= {"A", "B", "C", "D"})
                                 else ["Run scenarios A-D in the policy lab first."]},
    pass_message="Experiment record saved."))

# ---------------- Mission 8 ----------------

_add(Gate(
    id="m8_basis", mission="CC0-M8", title="Inspect the current Blueprint",
    prompt="Confirm the Blueprint version you are handing over.",
    fields=(Field("confirm", "Use this version as the handover basis", "single", options=O(("yes", "Yes - this is the version I am defending")),
                  answer="yes"),),
    custom=lambda answers, art: {"ok": bool(art) and all(_has_section(art, s) for s in _REQUIRED_SECTIONS), "fields": {},
                                 "messages": [] if (art and all(_has_section(art, s) for s in _REQUIRED_SECTIONS))
                                 else ["Some Blueprint sections are still empty: " + ", ".join(s for s in _REQUIRED_SECTIONS if not (art and _has_section(art, s)))
                                       + ". Return to the mission that builds them."]},
    pass_message="Handover basis confirmed."))

_REQUIRED_SECTIONS = ("initial_hypothesis", "evidence_ledger", "baseline_rule", "calculations", "architecture", "policy_experiment", "limitations")


def _has_section(art: dict, name: str) -> bool:
    v = art.get(name)
    if name == "initial_hypothesis":
        return bool(v and v.get("recorded"))
    if name == "baseline_rule":
        return bool(v and v.get("recorded"))
    if name == "calculations":
        return bool(v and v.get("sensor_difference_c") is not None and v.get("temperature_rate_c_per_min") is not None)
    if name == "policy_experiment":
        return bool(v and v.get("scenario_runs"))
    if name == "architecture":
        return bool(v and v.get("nodes"))
    return bool(v)


_E_EVID = O(("t07", "High T07 reading (34.0 °C)"), ("delta", "Sensor discrepancy (T07 vs T03)"), ("trend", "Rising trend (about 1.2 °C/min)"),
            ("load", "Elevated load (1.7 kW)"), ("report", "Operator report (faint chemical smell)"), ("smoke_zero", "Smoke is 0, so no smoke exists"))
_E_RESP = O(("fire", "Declare a confirmed fire"), ("monitor", "MONITOR only"), ("inspect", "INSPECT / VERIFY and keep monitoring"),
            ("urgent", "URGENT INVESTIGATION while keeping monitoring"))
_E_NEXT = O(("smoke_fresh", "Re-read the smoke channel / obtain a fresh smoke reading"), ("independent_smoke", "Get an independent smoke or visual check of the compartment"),
            ("wait_log", "Wait for the later maintenance record"), ("assume_zero", "Assume smoke is 0 and proceed"))
_E_LIMIT = O(("unknown_unresolved", "The policy cannot resolve a stale smoke reading by itself"), ("illustrative", "Its thresholds are illustrative, not calibrated"),
             ("few_signals", "It reasons over only a few signals"), ("perfect", "It has no limitations"))
_E_JUST = O(("several", "Several independent concerns coexist"), ("retained", "Smoke is retained as unknown, not turned into 0"),
            ("proof", "The evidence proves a fire"), ("zero_safe", "Smoke 0 means safe"))


def _e_custom(answers: dict, art: dict | None) -> dict:
    resp = answers.get("response")
    just = set(answers.get("justification") or [])
    msgs, ok, fields = [], True, {}
    if just & {"proof", "zero_safe"}:
        ok = False
        msgs.append("Your justification claims more certainty than the evidence supports (or invents evidence about smoke). Revise it.")
    if resp in ("inspect", "urgent") and "retained" not in just:
        ok = False
        msgs.append("Your justification should state how the unknown smoke reading is handled.")
    if resp == "urgent" and "several" not in just:
        ok = False
        msgs.append("An urgent response needs a reason beyond the smoke reading. What supports escalating?")
    if resp == "fire":
        fields["response"] = {"state": WRONG, "message": "The evidence does not establish a confirmed fire. What does it establish?"}
    if resp == "monitor":
        fields["response"] = {"state": WRONG, "message": "Several independent concerns coexist with an unknown smoke state. Is passive monitoring enough?"}
    return {"ok": ok, "fields": fields, "messages": msgs}


_add(Gate(
    id="m8_unseen", mission="CC0-M8", title="Unseen case E",
    prompt="T07 34.0 °C · T03 25.8 °C · smoke UNKNOWN (stale) · load 1.7 kW · T07 rising about 1.2 °C/min · report: “Faint chemical smell; smoke status unavailable on the console.” "
           "No ground truth is revealed: you are graded on reasoning under uncertainty.",
    fields=(Field("smoke", "1. Classify the smoke signal", "single", options=O(("unknown", "unknown"), ("zero", "0 - not detected"), ("one", "1 - detected")),
                  answer="unknown", feedback={"zero": "The reading is stale. Can a stale value be treated as a fresh measurement of 0?",
                                              "one": "No detection was reported. Nothing supports claiming 1."}),
            Field("evidence", "2. Separate pieces of evidence that raise concern", "multi", options=_E_EVID,
                  answer=frozenset({"t07", "delta", "trend", "load", "report"}),
                  feedback={"smoke_zero": "Smoke is not 0 here; it is unknown. Which pieces of evidence actually raise concern?",
                            "_missing": "There are more separate pieces of evidence than you listed."},
                  wrong="Select each separate piece of evidence that raises concern."),
            Field("response", "3. Response", "single", options=_E_RESP, answer=frozenset({"inspect", "urgent"})),
            Field("justification", "   Justification", "multi", options=_E_JUST, answer=frozenset(v for v, _ in _E_JUST), min_select=1, max_select=4, any_of=True),
            Field("next_check", "4. The next check that would reduce uncertainty", "single", options=_E_NEXT,
                  answer=frozenset({"smoke_fresh", "independent_smoke"}),
                  feedback={"wait_log": "That record is only available later. What could be checked now?", "assume_zero": "Assuming a value is inventing evidence."}),
            Field("limitation", "5. One limitation of the current policy", "single", options=_E_LIMIT,
                  answer=frozenset({"unknown_unresolved", "illustrative", "few_signals"}), feedback={"perfect": "Every policy built on a few illustrative signals has limits."})),
    custom=_e_custom,
    hints=("Name what is known, what is unknown, and what each piece of evidence supports - without claiming the unknown.",),
    pass_message="You handled the missing evidence honestly: unknown stayed unknown, the concerns were separated, and no certainty was claimed."))

_add(Gate(
    id="m8_defense", mission="CC0-M8", title="Evidence-based defense",
    prompt="Answer each handover question from the cases you analysed.",
    fields=(Field("cause", "What caused the legacy rule to alert in Scenario A?", "single",
                  options=O(("threshold", "T07 = 32.4 °C was at or above τ = 30.0 °C"), ("fire", "A fire in the room"), ("t03", "T03 read too low"), ("smoke", "The smoke detector triggered")),
                  answer="threshold", wrong="The rule uses one input and one configured number. Which comparison did it make?"),
            Field("proves", "What does that output prove? (select all that apply)", "multi",
                  options=O(("emitted", "The rule emitted an alert"), ("exceeded", "T07 was at or above the threshold"), ("fire", "There was a fire"), ("core_hot", "The room core was hot"),
                            ("faulty", "T07 was faulty")),
                  answer=frozenset({"emitted", "exceeded"}),
                  feedback={"fire": "The output does not identify a cause.", "core_hot": "T07 is one probe; T03 disagreed.", "faulty": "Nothing in the output tests the probe.",
                            "_missing": "There is more the output does establish."},
                  wrong="Select only what the output itself establishes."),
            Field("blind", "Which case demonstrates a threshold blind spot?", "single", options=O(("A", "Scenario A"), ("B", "Scenario B"), ("C", "Scenario C"), ("D", "Scenario D")),
                  answer="B", wrong="Look for a case where the rule is silent while other evidence points to a developing problem."),
            Field("unknown_zero", "Why can 'unknown' not be treated as 0?", "single",
                  options=O(("invents", "A zero is a fresh measurement; unknown means no measurement, so treating it as 0 invents evidence"),
                            ("same", "They are the same thing"), ("speed", "It would slow the system down")),
                  answer="invents", feedback={"same": "Compare what a fresh zero lets you claim with what unknown lets you claim.", "speed": "This is about evidence, not speed."}),
            Field("roles", "Which part of the architecture does each job?", "rows",
                  options=O(("data_quality", "Data quality & time alignment"), ("evidence_ledger", "Evidence ledger / integration"), ("outcome_feedback", "Outcome feedback"),
                            ("response_policy", "Response policy")),
                  rows=(("context", "Preserves time and unknown state"), ("provenance", "Keeps evidence with its source"), ("feedback", "Lets decisions be evaluated later")),
                  answer={"context": "data_quality", "provenance": "evidence_ledger", "feedback": "outcome_feedback"},
                  wrong="Match the job with the component whose role description fits."),
            Field("future", "Which later capability best fits each need?", "rows",
                  options=O(("language_extractor", "Language extraction"), ("temporal_state", "Temporal state / memory"), ("belief_update", "Belief update"), ("pattern_detector", "Learned pattern detector")),
                  rows=(("reports", "Turn operator text into structured evidence"), ("sequence", "Keep context across a sequence of readings"), ("combine", "Combine uncertain evidence into a belief")),
                  answer={"reports": "language_extractor", "sequence": "temporal_state", "combine": "belief_update"},
                  wrong="Match the need with the mechanism family that addresses it.")),
    pass_message="Defended: each answer is tied to a case you analysed."))

_add(Gate(
    id="m8_dossier", mission="CC0-M8", title="Validate the handover package",
    prompt="Every element below is checked against your saved Blueprint.",
    fields=(Field("ack", "I have reviewed the dossier", "single", options=O(("yes", "Yes")), answer="yes"),),
    custom=lambda answers, art: {"ok": bool(art) and all(c["passed"] for c in dossier_checks(art)), "fields": {},
                                 "messages": [] if (art and all(c["passed"] for c in dossier_checks(art)))
                                 else ["Missing: " + "; ".join(c["label"] for c in dossier_checks(art or {}) if not c["passed"])]},
    pass_message="Handover package validated."))


def dossier_checks(art: dict) -> list[dict]:
    """The eight required dossier elements, each recomputed from the artifact (never a stored flag)."""
    from components.cognitive_computing import aster_architecture as arch

    calc = art.get("calculations", {}) or {}
    pe = art.get("policy_experiment", {}) or {}
    ledger = art.get("evidence_ledger", []) or []
    graph_ok = bool(art.get("architecture", {}).get("nodes")) and arch.pipeline_is_valid(arch.state_from_artifact(art["architecture"]))
    checks = [
        ("baseline", "Baseline rule and setting", bool((art.get("baseline_rule") or {}).get("recorded")) and (art.get("baseline_rule") or {}).get("threshold_c") is not None),
        ("numeric", "Worked numeric result with units (ΔT in °C, rate in °C/min)",
         calc.get("sensor_difference_c") is not None and calc.get("temperature_rate_c_per_min") is not None),
        ("ledger", "Evidence ledger with provenance and timestamps",
         len(ledger) >= 5 and all(r.get("source") and r.get("timestamp") for r in ledger)),
        ("architecture", "Coherent architecture graph", graph_ok),
        ("comparison", "Scenario comparison or trace", {r.get("scenario_id") for r in pe.get("scenario_runs", [])} >= {"A", "B", "C", "D"}),
        ("unknown_policy", "Unknown-data handling policy", (pe.get("settings") or {}).get("unknown_handling") == "preserve_unknown"),
        ("limitations", "Stated limitations", bool(art.get("limitations"))),
        ("next_check", "A next experiment or measurement",
         bool(((art.get("gate_evidence", {}).get("m8_unseen") or {}).get("answers") or {}).get("next_check"))),
    ]
    return [{"id": i, "label": label, "passed": bool(ok)} for i, label, ok in checks]


_IMPROVE = O(("add_trend", "Add a trend check"), ("preserve_stale", "Preserve a stale-data flag on every reading"),
             ("second_source", "Require a second-source comparison before escalating"), ("severity_map", "Keep the threshold but change the response severity"))
_IMPROVE_ADDRESSES = {"add_trend": {"threshold_blind_spot", "delayed_timestamps"}, "preserve_stale": {"unknown_handling", "policy_unknown_unresolved"},
                      "second_source": {"single_sensor_overalert", "multi_channel_failure", "few_signals"},
                      "severity_map": {"single_sensor_overalert", "poor_threshold", "illustrative_thresholds"}}
FAILURE_MODES = {
    "single_sensor_overalert": "A single discrepant sensor raises an unnecessary high-severity alert",
    "threshold_blind_spot": "A developing problem stays below the threshold",
    "unknown_handling": "Unknown evidence handled as if it were a measurement",
    "policy_unknown_unresolved": "The policy cannot resolve stale evidence by itself",
    "multi_channel_failure": "Several sensors fail together and look like corroboration",
    "misleading_report": "A misleading operator report",
    "delayed_timestamps": "Delayed or wrong timestamps corrupt a trend",
    "unseen_pattern": "An unseen pattern triggers no rule",
    "poor_threshold": "A poorly chosen threshold",
    "illustrative_thresholds": "Thresholds are illustrative, not calibrated",
    "few_signals": "The policy reasons over only a few signals",
}


def _improve_custom(answers: dict, art: dict | None) -> dict:
    change, mode = answers.get("change"), answers.get("failure_mode")
    if not change or not mode:
        return {"ok": False, "fields": {}, "messages": []}
    known = {l.get("id") for l in (art or {}).get("limitations", [])}
    msgs, ok = [], True
    if mode not in known:
        ok = False
        msgs.append("Choose a failure mode you identified earlier (your recorded limitations).")
    if mode not in _IMPROVE_ADDRESSES.get(change, set()):
        ok = False
        msgs.append("That change does not address the failure mode you selected.")
    return {"ok": ok, "fields": {}, "messages": msgs}


def _improve_dynamic(answers: dict) -> tuple[Field, ...]:
    return (Field("change", "Design change", "single", options=_IMPROVE, answer=frozenset(v for v, _ in _IMPROVE)),
            Field("failure_mode", "Failure mode it addresses (from your recorded limitations)", "single",
                  options=tuple(FAILURE_MODES.items()), answer=frozenset(FAILURE_MODES)),
            Field("tradeoff", "Trade-off you accept", "single",
                  options=O(("complexity", "More logic and more state to maintain and test"), ("cost", "More sensors or checks, so more cost"), ("delay", "Slower response while waiting for more evidence"),
                            ("none", "There is no trade-off")),
                  answer=frozenset({"complexity", "cost", "delay"}), feedback={"none": "Every added check costs something. What does yours cost?"}))


_add(Gate(
    id="m8_improve", mission="CC0-M8", title="Improve one design decision",
    prompt="Choose one change and the failure mode it addresses. The failure mode must be one you identified earlier.",
    dynamic=_improve_dynamic, custom=_improve_custom,
    pass_message="A change matched to a failure mode you found, with its cost named."))

_add(Gate(
    id="m8_reflect", mission="CC0-M8", title="Reflect on your initial hypothesis",
    prompt="Compare your Mission 1 hypothesis with where you ended up. What changed, and which evidence or calculation caused it?",
    fields=(Field("changed", "What changed?", "single",
                  options=O(("firmer", "My status stayed cautious but is now supported by specific evidence and calculations"),
                            ("moved", "I changed my status because new evidence or calculations pointed elsewhere"),
                            ("unsure", "I am not sure")), answer=frozenset({"firmer", "moved"}), wrong="Choose the description that matches your reasoning."),
            Field("causes", "What caused the change?", "multi",
                  options=O(("delta", "The 7.3 °C sensor difference"), ("rate", "The 0.6 °C/min rate"), ("hindsight", "The hindsight record for Scenario A"),
                            ("blind_spot", "Scenario B's threshold blind spot"), ("unknown", "Handling unknown smoke in Scenario E")),
                  answer=frozenset({"delta", "rate", "hindsight", "blind_spot", "unknown"}), min_select=1, max_select=5, any_of=True)),
    pass_message="Reflection recorded. Your reasoning changed because of specific evidence - exactly what the Blueprint is for."))

_add(Gate(
    id="m8_commit", mission="CC0-M8", title="Commit Arc 0",
    prompt="Write the versioned Arc 0 snapshot. Every gate below is recomputed from your Blueprint.",
    fields=(Field("ack", "I understand this is an Arc 0 baseline, not a finished cognitive system", "single",
                  options=O(("yes", "Yes")), answer="yes"),),
    custom=lambda answers, art: {"ok": bool(art) and all(c["passed"] for c in arc_checks(art)), "fields": {},
                                 "messages": [] if (art and all(c["passed"] for c in arc_checks(art)))
                                 else ["Not yet verified: " + "; ".join(c["label"] for c in arc_checks(art or {}) if not c["passed"])]},
    pass_message="Arc 0 snapshot committed as arc0_baseline."))


def arc_checks(art: dict) -> list[dict]:
    """The Arc 0 completion gate (spec section 7): every check is recomputed from stored answers and canonical data."""
    from components.cognitive_computing import aster_architecture as arch

    calc = art.get("calculations", {}) or {}
    s_a, s_b = sc.get_scenario("A"), sc.get_scenario("B")
    want_delta = model.sensor_difference(s_a["t07"], s_a["t03"])
    want_rate = model.history_rate(s_b["t07_history"])
    arch_ok = bool(art.get("architecture", {}).get("nodes")) and arch.pipeline_is_valid(arch.state_from_artifact(art["architecture"]))
    checks = [
        ("trace", "Threshold rule traced correctly", _gate_passed(art, "m3_trace")),
        ("mismatch", "Explained a mismatch between rule output and physical interpretation", _gate_passed(art, "m4_commit")),
        ("zero_unknown", "Distinguished fresh zero from unknown / stale data", _gate_passed(art, "m2_states") and _gate_passed(art, "m8_unseen")),
        ("calculations", "Sensor difference (7.3 °C) and rate (0.6 °C/min) calculated with units",
         _gate_passed(art, "m3_delta") and _gate_passed(art, "m3_rate")
         and calc.get("sensor_difference_c") == want_delta and calc.get("temperature_rate_c_per_min") == want_rate),
        ("architecture", "Valid architecture map", arch_ok),
        ("unseen", "Unseen case handled with correct uncertainty reasoning", _gate_passed(art, "m8_unseen")),
        ("limitation", "At least one limitation / counterexample identified", bool(art.get("limitations")) and _gate_passed(art, "m4_counterexample")),
        ("schema", "Blueprint has a valid schema",
         art.get("schema_version") == 1 and art.get("artifact_kind") == "aster_cognitive_system_blueprint" and art.get("course_id") == "cognitive_computing"),
    ]
    return [{"id": i, "label": label, "passed": bool(ok)} for i, label, ok in checks]
