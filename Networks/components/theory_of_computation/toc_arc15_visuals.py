"""Theory of Computation - Arc 15 visuals. Every visual is built from REAL engine data (a run, a race, a proof object, a search
frontier, an experiment, a placement); none is a drawing of a conclusion. Each `*_html` function returns markup (testable text),
and `show(html)` renders it. Colors are semi-transparent / `currentColor` so they hold in both themes.

  1 decision_behavior_trace       2 recognizer_decider_board      3 dovetailing_timeline        4 oracle_contradiction_map
  5 reduction_chain               6 reduction_direction_checker   7 pcp_alignment_board         8 pcp_search_frontier
  9 rice_microscope              10 computability_boundary_map   11 evidence_dossier
"""

from __future__ import annotations

import html as _html
from typing import Sequence

import streamlit as st

from components.theory_of_computation import toc_arc15_machines as am
from components.theory_of_computation import toc_computability_boundary as bd
from components.theory_of_computation import toc_diagonalization as dg
from components.theory_of_computation import toc_dovetailing as dv
from components.theory_of_computation import toc_pcp_model as pcp
from components.theory_of_computation import toc_reduction_model as red
from components.theory_of_computation import toc_rice_model as rice
from components.theory_of_computation import toc_tm_model as tm

VISUALS = ("decision_behavior_trace", "recognizer_decider_board", "dovetailing_timeline", "oracle_contradiction_map", "reduction_chain",
           "reduction_direction_checker", "pcp_alignment_board", "pcp_search_frontier", "rice_microscope", "computability_boundary_map", "evidence_dossier")

_E = _html.escape
_TABLE = "border-collapse:collapse;font-family:ui-monospace,Consolas,monospace;font-size:.84rem"
_TD = "border:1px solid rgba(127,127,127,.4);padding:.15rem .45rem;text-align:center"
_HEAD = "background:rgba(127,127,127,.18)"


def show(markup: str) -> None:
    st.markdown(markup, unsafe_allow_html=True)


def _td(text: str, extra: str = "") -> str:
    return f"<td style='{_TD};{extra}'>{_E(str(text))}</td>"


# ------------------------------------------------------------------------------------------------ 1
def decision_behavior_trace_html(machine: tm.TM, w: str, bound: int = 30, show_steps: int = 14) -> str:
    """A step table of the first steps of one run, then an ending banner that says what kind of statement it is."""
    cfg = tm.start_configuration(machine, w)
    rows = []
    ending, steps = am.observe(machine, w, bound)
    for i in range(min(show_steps, steps + 1)):
        sym = cfg.read_symbol()
        rows.append(f"<tr>{_td(i)}{_td(cfg.state)}{_td(cfg.head)}{_td(sym)}</tr>")
        res = tm.step_once(machine, cfg)
        if res.status != "stepped":
            break
        cfg = res.configuration
    more = "" if steps + 1 <= show_steps else f"<tr><td colspan=4 style='{_TD}'>… {steps + 1 - show_steps} more steps not shown …</td></tr>"
    if ending == am.STATUS_ACCEPT:
        banner = f"<span class='toc15-stamp'>ACCEPT</span> reached the accept state after {steps} steps - a verdict"
    elif ending == am.STATUS_REJECT:
        banner = f"<span class='toc15-stamp'>REJECT</span> halted without accepting after {steps} steps - a verdict"
    else:
        banner = f"<span class='toc15-stamp'>STEP LIMIT REACHED</span> BOUNDED OBSERVATION: no halt within {bound} steps; this does not show that the machine never halts"
    head = f"<tr style='{_HEAD}'><th style='{_TD}'>step</th><th style='{_TD}'>state</th><th style='{_TD}'>head</th><th style='{_TD}'>reads</th></tr>"
    return f"<table style='{_TABLE}'>{head}{''.join(rows)}{more}</table><div class='toc15-{'bounded' if ending == am.STATUS_NO_HALT else 'verdict'}'>{banner}</div>"


# ------------------------------------------------------------------------------------------------ 2
def recognizer_decider_board_html(rows: Sequence, titles: dict | None = None) -> str:
    """One row per candidate machine: what it did on the SAME inputs. Counts only; whether a machine is a decider is the learner's call."""
    head = "".join(f"<th style='{_TD}'>{h}</th>" for h in ("machine", "members accepted", "nonmembers rejected", "nonmembers accepted", "no halt observed"))
    body = []
    for r in rows:
        title = (titles or {}).get(r.key) or am.MACHINE_FACTS[r.key].title
        flag = "background:rgba(180,83,9,.18)" if r.no_halt else ""
        body.append(f"<tr>{_td(title)}{_td(f'{r.members_accepted}/{r.members_total}')}{_td(f'{r.nonmembers_rejected}/{r.nonmembers_total}')}{_td(r.nonmembers_accepted)}{_td(r.no_halt, flag)}</tr>")
    return f"<table style='{_TABLE}'><tr style='{_HEAD}'>{head}</tr>{''.join(body)}</table><div class='toc15-evidence'>'no halt observed' counts runs that had not stopped at the step bound: a bound, not a verdict.</div>"


# ------------------------------------------------------------------------------------------------ 3
def dovetailing_timeline_html(result: dv.RaceResult, width: int = 560) -> str:
    """Two lanes of machine steps in the order the schedule gave them; the winner's last step is marked."""
    n = max(len(result.events), 1)
    cell = max(6, min(22, (width - 90) // n))
    lanes = {"A": 28, "B": 62}
    parts = [f"<svg width='{90 + n * cell}' height='96' role='img' aria-label='Dovetailing timeline for schedule {_E(result.schedule)}'>"]
    for who, y in lanes.items():
        parts.append(f"<text x='4' y='{y + 12}' font-size='12' fill='currentColor'>machine {who}</text>")
        parts.append(f"<line x1='84' y1='{y + 16}' x2='{84 + n * cell}' y2='{y + 16}' stroke='currentColor' opacity='.25'/>")
    for ev in result.events:
        x = 84 + (ev.tick - 1) * cell
        y = lanes[ev.who]
        retired = (ev.state_a is None) if ev.who == "A" else (ev.state_b is None)
        fill = "rgba(127,127,127,.25)" if retired else ("rgba(21,128,61,.6)" if ev.who == "A" else "rgba(30,64,175,.6)")
        parts.append(f"<rect x='{x}' y='{y}' width='{cell - 2}' height='16' fill='{fill}'/>")
        if result.winner == ev.who and ev.tick == result.ticks:
            parts.append(f"<text x='{x}' y='{y - 3}' font-size='13' fill='currentColor'>✔ accepts</text>")
    parts.append("</svg>")
    verdict = {"A_ACCEPTS": "machine A accepted first", "B_ACCEPTS": "machine B accepted first", dv.OUTCOME_NO_ANSWER: f"no machine had accepted when the budget of {result.budget} steps ran out (this is not a verdict)",
               dv.OUTCOME_BOTH_RETIRED: "both machines halted without accepting"}[result.outcome]
    fair = "fair: both machines keep getting steps" if result.fair else "UNFAIR: one machine can be starved forever"
    return "".join(parts) + f"<div class='toc15-evidence'>schedule {_E(result.schedule)} - {fair}<br>steps taken: A {result.steps_a}, B {result.steps_b} - {verdict}</div>"


# ------------------------------------------------------------------------------------------------ 4
def oracle_contradiction_map_html(proofs: Sequence[dg.DiagonalProof]) -> str:
    """For each assumed answer of the oracle about D(D): the construction's reaction, D's actual behavior, and whether they disagree."""
    cols = []
    for p in proofs:
        mark = "✗ contradiction" if p.contradiction else "consistent"
        cols.append(f"<td style='{_TD};vertical-align:top'><b>H says D(D) {_E(p.oracle_prediction)}</b><br>↓ D's rule<br>D {_E(p.construction_rule)}<br>↓ actual run<br>D(D) {_E(p.actual_behavior)}<br><b>{mark}</b></td>")
    return f"<table style='{_TABLE}'><tr>{''.join(cols)}</tr></table>"


# ------------------------------------------------------------------------------------------------ 5
def reduction_chain_html(mapping_key: str, instance) -> str:
    """x in A?  --f-->  f(x)  --in B?   for ONE instance, computed from the problems' own membership functions."""
    m = red.MAPPINGS[mapping_key]
    src, tgt = red.PROBLEMS[m.source], red.PROBLEMS[m.target]
    in_a = bool(src.member(instance))
    if m.computable and m.apply is not None:
        fx = m.apply(instance)
        in_b = bool(tgt.member(fx))
        mid = f"f(x) = {_E(str(fx))}"
        right = f"{_E(m.target)}: {'yes' if in_b else 'no'}"
        ok = "membership preserved" if in_a == in_b else "MEMBERSHIP NOT PRESERVED"
    else:
        mid, right, ok = "f(x) cannot be computed", "-", "the mapping needs an answer nobody can compute"
    shown = "(machine, input) = " + _E(str(instance)) if isinstance(instance, tuple) else "x = " + _E(repr(instance))
    return (f"<table style='{_TABLE}'><tr>{_td(shown)}{_td('→ f →')}{_td(mid)}{_td('→')}{_td(right)}</tr>"
            f"<tr>{_td(f'{m.source}: ' + ('yes' if in_a else 'no'))}<td></td>{_td(ok)}<td></td><td></td></tr></table>")


# ------------------------------------------------------------------------------------------------ 6
def reduction_direction_checker_html(verdict: red.ReductionVerdict, claim_source: str, claim_target: str, conclusion: str) -> str:
    rows = [("direction", verdict.direction_ok), ("mapping is computable", verdict.computable_ok), ("membership preserved on every checked instance", verdict.membership_ok)]
    cells = "".join(f"<tr>{_td(name)}{_td('—' if ok is None else ('✔' if ok else '✘'))}</tr>" for name, ok in rows)
    arrow = f"{_E(claim_source)} ≤m {_E(claim_target)}"
    flow = f"hardness flows from {_E(claim_source)} to {_E(claim_target)}; it never flows back"
    return (f"<div class='toc15-evidence'>claimed: {arrow} → conclusion “{_E(conclusion)}”<br>{flow}</div><table style='{_TABLE}'>{cells}</table>"
            f"<div class='toc15-{'verdict' if verdict.status == red.VALID_REDUCTION else 'bounded'}'><span class='toc15-stamp'>{_E(verdict.status)}</span> {_E(verdict.first_problem)}</div>")


# ------------------------------------------------------------------------------------------------ 7
def pcp_alignment_board_html(instance: pcp.PCPInstance, sequence: Sequence[int]) -> str:
    top, bottom = pcp.build_sequence_strings(instance, list(sequence))
    k = 0
    while k < min(len(top), len(bottom)) and top[k] == bottom[k]:
        k += 1
    mism = pcp.first_mismatch(top, bottom)

    def line(label: str, s: str) -> str:
        cells = []
        for i, ch in enumerate(s):
            style = "background:rgba(21,128,61,.35)" if i < k else ("background:rgba(185,28,28,.4)" if mism == i else "background:rgba(180,83,9,.25)")
            cells.append(f"<span style='{style};padding:0 .22rem;border:1px solid rgba(127,127,127,.4)'>{_E(ch)}</span>")
        return f"<div style='font-family:ui-monospace,Consolas,monospace'>{label} " + "".join(cells) + "</div>"

    tiles = " ".join(f"[{i}: {_E(instance.domino(i).top)}/{_E(instance.domino(i).bottom)}]" for i in sequence) or "(no domino chosen yet)"
    if top == bottom and sequence:
        status = "<b>MATCH</b>: top and bottom are identical"
    elif mism is not None:
        status = f"<b>DEAD END</b>: position {mism + 1} differs, so no extension can repair it"
    else:
        pend = top[k:] or bottom[k:]
        status = f"alive: one side is a prefix of the other; the longer side has {len(pend)} unmatched symbol(s) pending"
    return f"<div class='toc15-evidence'>{tiles}</div>{line('top   ', top)}{line('bottom', bottom)}<div>{status}</div>"


# ------------------------------------------------------------------------------------------------ 8
def pcp_search_frontier_html(instance: pcp.PCPInstance, depth_bound: int, node_budget: int = 200000) -> str:
    """Live partial matches per depth (the frontier), and where a solution first appears."""
    counts = []
    explored_total = 0
    for d in range(1, depth_bound + 1):
        live, explored, trunc = pcp.frontier(instance, d, node_budget=node_budget)
        counts.append(len(live))
        explored_total = explored
        if trunc:
            break
    out = pcp.explore(instance, depth_bound, node_budget)
    peak = max(counts + [1])
    bars = []
    for i, c in enumerate(counts, start=1):
        w = int(220 * c / peak)
        sol = " ◀ shortest match ends here" if out.status == pcp.SOLUTION_FOUND and len(out.sequence) == i else ""
        bars.append(f"<div style='font-family:ui-monospace,Consolas,monospace;font-size:.84rem'>depth {i:>2} <span style='display:inline-block;height:.7rem;width:{w}px;background:rgba(30,64,175,.55)'></span> {c} live{sol}</div>")
    if out.status == pcp.SOLUTION_FOUND:
        msg = f"SOLUTION_FOUND: {' '.join(map(str, out.sequence))}"
    elif out.status == pcp.NO_SOLUTION_FOUND_WITHIN_BOUND:
        msg = f"NO_SOLUTION_FOUND_WITHIN_BOUND (depth ≤ {depth_bound}): a statement about the bound, not about all lengths"
    else:
        msg = "SEARCH_TRUNCATED: the node budget ran out before the bound was searched"
    return "".join(bars) + f"<div class='toc15-{'verdict' if out.status == pcp.SOLUTION_FOUND else 'bounded'}'>{_E(msg)} - explored {out.explored_count} partial matches</div>"


# ------------------------------------------------------------------------------------------------ 9
def rice_microscope_html(exp: rice.RiceExperiment) -> str:
    def yn(v):
        return "n/a" if v is None else ("holds" if v else "fails")
    lens = [("Positive machine", yn(exp.positive_holds)), ("Negative machine", yn(exp.negative_holds)),
            ("Same language, new description", "same answer" if exp.invariant_under_rewrites else "answer CHANGES"),
            ("Two machines, same language", "n/a" if exp.invariant_across_same_language is None else ("same answer" if exp.invariant_across_same_language else "answers DIFFER"))]
    cells = "".join(f"<tr>{_td(a)}{_td(b)}</tr>" for a, b in lens)
    return (f"<table style='{_TABLE}'><tr style='{_HEAD}'>{_td('lens')}{_td('what the experiment shows')}</tr>{cells}</table>"
            f"<div class='toc15-{'verdict' if exp.rice_applies else 'bounded'}'><span class='toc15-stamp'>{'RICE APPLIES' if exp.rice_applies else 'RICE DOES NOT APPLY'}</span> {_E(exp.verdict)}</div>")


# ------------------------------------------------------------------------------------------------ 10
def chomsky_lens_html(chomsky: dict) -> str:
    """Second lens: nested Chomsky classes Type-3 ⊂ Type-2 ⊂ Type-1 ⊂ Type-0. `chomsky` maps a language key (toc_computability_boundary.CHOMSKY_LANGUAGES)
    to the class the learner chose; a choice that disagrees with the established class is marked ✘."""
    inner = ""
    for cls in bd.CHOMSKY_ORDER:                                   # smallest first, so the largest ends up outermost
        mine = [k for k, v in chomsky.items() if v == cls]
        items = " ".join(f"<code>{_E(bd.CHOMSKY_LANGUAGES[k][0])}{'' if bd.CHOMSKY_LANGUAGES[k][1] == cls else ' ✘'}</code>" for k in mine)
        inner = (f"<div style='border:2px solid rgba(127,127,127,.6);border-radius:10px;padding:.4rem .6rem;margin:.3rem'><b>{_E(bd.CHOMSKY_NAMES[cls])}</b> "
                 f"<span style='opacity:.7'>({_E(bd.CHOMSKY_MODEL[cls].split(' (')[0])})</span> {items}{inner}</div>")
    return inner


def computability_boundary_map_html(placements: dict | None = None, chomsky: dict | None = None) -> str:
    """Nested regions REGULAR ⊂ CONTEXT_FREE ⊂ DECIDABLE ⊂ RECOGNIZABLE, NOT_RECOGNIZABLE outside. `placements`: problem key -> level the
    learner chose (shown in that region, marked wrong if it disagrees with the argument-backed level)."""
    placements = placements or {}
    names = {"REGULAR": "regular", "CONTEXT_FREE": "context-free", "DECIDABLE": "decidable", "RECOGNIZABLE": "recognizable (semi-decidable)", "NOT_RECOGNIZABLE": "not recognizable"}
    regions = []
    for lvl in reversed(bd.ALL_LEVELS[:4]):
        mine = [k for k, v in placements.items() if v == lvl]
        items = " ".join(f"<code>{_E(k)}{'' if bd.PROBLEMS_15_8[k].level == lvl else ' ✘'}</code>" for k in mine)
        regions.append((lvl, items))
    inner = ""
    for lvl, items in regions:
        inner = (f"<div style='border:2px solid rgba(127,127,127,.6);border-radius:10px;padding:.4rem .6rem;margin:.3rem'><b>{names[lvl]}</b> {items}{inner}</div>")
    outside = " ".join(f"<code>{_E(k)}{'' if bd.PROBLEMS_15_8[k].level == bd.NOT_RECOGNIZABLE else ' ✘'}</code>" for k, v in placements.items() if v == bd.NOT_RECOGNIZABLE)
    first = f"<div><b>Lens 1 - what machines can decide or recognize</b>{inner}<div style='border:2px dashed rgba(185,28,28,.7);border-radius:10px;padding:.4rem .6rem;margin:.3rem'><b>{names['NOT_RECOGNIZABLE']}</b> (outside every recognizable language) {outside}</div></div>"
    if chomsky is None:
        return first
    return first + f"<div style='margin-top:.6rem'><b>Lens 2 - the Chomsky hierarchy of grammars and languages (a different classification)</b>{chomsky_lens_html(chomsky)}</div>"


# ------------------------------------------------------------------------------------------------ 11
def evidence_dossier_html(inv: dict) -> str:
    rows = []
    for key, label in (("decision_contract", "Decision contract"), ("recognizer", "Recognizer finding"), ("race", "Dovetailing race"), ("oracle", "Oracle proof"), ("pcp", "PCP record"), ("boundary", "Boundary map")):
        if inv.get(key):
            rows.append(f"<tr>{_td(label)}{_td(', '.join(f'{k}={v}' for k, v in inv[key].items()))}</tr>")
    for key, label in (("reductions", "Reductions"), ("rice", "Rice classifications"), ("claims", "Claim history")):
        if inv.get(key):
            rows.append(f"<tr>{_td(label)}{_td(len(inv[key]))}</tr>")
    if not rows:
        return "<div class='toc15-evidence'>The dossier is empty: complete Arc 15 stages to file evidence.</div>"
    return f"<table style='{_TABLE}'>{''.join(rows)}</table>"
