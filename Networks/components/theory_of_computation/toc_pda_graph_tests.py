"""Regression suite for pda_graph.py's self-loop label headroom (the Arc 12
stabilization pass's Phase 2 requirement) - exercises the ACTUAL rendering
path (render_figure -> a real Plotly figure's axis range and annotation
positions), never an isolated arithmetic check of _axis_half_range alone.

Background: pda_graph.py drew every self-loop's merged transition labels
("<br>"-joined, one line per transition sharing a (state, top) obligation)
vertically CENTERED on a fixed anchor point above the node, but the
figure's axis half-range was computed with no term for label height at
all. A loop with more than ~2-3 merged lines got its top clipped. This
went unnoticed through Arc 9-11 not because no self-loop ever merged many
transitions (palindrome_wwr's own self-loop merges 6 - see
test_existing_reference_pdas_no_worse_than_before below) but because that
particular high-line-count loop happened to sit on a state positioned away
from the plot's top edge, where the old fixed half-range still left enough
absolute slack by accident. Arc 12's CFG->NPDA construction for
S -> 0 S 1 | eps exposed the bug for real: a 4-line self-loop on a node
placed close enough to the top edge that the old formula's slack (~0.06
axis units) could not contain a 4-line label.

The fix - _axis_half_range(layout_radius, node_radius, max_self_loop_lines)
adding 0.16 axis units per merged line beyond 2 - is deliberately
POSITION-AGNOSTIC: it grows the half-range using the single largest
self-loop merge count found ANYWHERE in the graph, which conservatively
protects every node regardless of where it lands in the circular layout
(the worst case being a high-line-count loop at the very top or bottom).
This suite verifies that real construction pipelines (Arc 12's own
toc_cfg_to_pda) still produce this exact protected geometry, that the
protection scales correctly and monotonically as merge count grows, and
that it stays a strict improvement over the pre-fix formula (which this
suite reconstructs, deliberately, by calling _axis_half_range with only
its first two positional arguments - the exact call the pre-fix source
used, since the function did not have a third parameter at all).

Run via:

    python -m components.theory_of_computation.toc_pda_graph_tests
"""

import io
import sys

if sys.stdout.encoding is None or sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

from components.theory_of_computation import toc_pda_model as pm
from components.theory_of_computation import toc_cfg_model as cm
from components.theory_of_computation import toc_cfg_to_pda as c2p
from components.theory_of_computation import pda_graph as pg

passed = 0
failed: list[str] = []


def check(name: str, cond: bool) -> None:
    global passed
    if cond:
        passed += 1
    else:
        failed.append(name)
        print(f"FAIL: {name}")


def _loop_label_annotations(fig, pda: pm.PDA) -> list:
    """The merged self-loop text annotations in a rendered figure -
    identified by their EXACT expected text (computed the same way
    render_figure computes it: "<b>" + one transition_label per line,
    joined by "<br>", "</b>") so a same-state (s==t) self-loop label is
    never confused with an ordinary two-state edge's own bold mid-edge
    label, which the same showarrow=False + "<b>" heuristic would
    otherwise also match."""
    merged = pg._merged_edges(pda)
    expected_texts = {
        f"<b>{'<br>'.join(pg.transition_label(tr) for tr in transitions)}</b>"
        for (s, t), transitions in merged.items() if s == t
    }
    return [a for a in fig.layout.annotations if a.showarrow is False and a.text in expected_texts]


def _max_self_loop_lines(pda: pm.PDA) -> int:
    merged = pg._merged_edges(pda)
    return max((len(v) for k, v in merged.items() if k[0] == k[1]), default=0)


def _pre_fix_half_range(pda: pm.PDA) -> float:
    """Reconstructs exactly what the pre-fix formula would have produced
    for this PDA's geometry - the pre-fix _axis_half_range had no third
    parameter, so calling it with only the first two positional args
    reproduces that exact removed code path via the same live function
    (its default max_self_loop_lines=1 yields zero extra headroom)."""
    node_radius = pg._node_radius(pda.states)
    layout_radius = pg._layout_radius(max(len(pda.states), 1), node_radius)
    return pg._axis_half_range(layout_radius, node_radius)


# --- The real Arc 12 bug-reproduction case ---------------------------------
#
# S -> 0 S 1 | eps, built through the actual toc_cfg_to_pda construction -
# the exact grammar whose live browser rendering was clipped before the fix.

_grammar = cm.Grammar(
    terminals=frozenset({"0", "1"}),
    nonterminals=frozenset({"S"}),
    productions=(cm.Production("S", ("0", "S", "1")), cm.Production("S", ())),
    start="S",
)
_construction, _errors = c2p.construct_npda_from_cfg(_grammar)
check("bug-reproduction grammar constructs a real NPDA with no scope errors", not _errors)
_bug_pda = _construction.pda

_bug_max_lines = _max_self_loop_lines(_bug_pda)
check("bug-reproduction construction merges exactly 4 transitions onto one self-loop (q_loop)", _bug_max_lines == 4)

_bug_fig = pg.render_figure(_bug_pda)
_bug_half_range = _bug_fig.layout.yaxis.range[1]
_bug_labels = _loop_label_annotations(_bug_fig, _bug_pda)
check("bug-reproduction figure has exactly one merged self-loop label", len(_bug_labels) == 1)
_bug_anchor_y = _bug_labels[0].y
_bug_headroom_fixed = _bug_half_range - _bug_anchor_y

check("fixed formula's real render_figure output leaves positive top-edge headroom for the 4-line label",
      _bug_headroom_fixed > 0)
check("fixed formula's headroom for the real 4-line bug case is at least 0.35 axis units "
      "(regression floor set from the live-browser-verified fix, 0.3802 measured at fix time)",
      _bug_headroom_fixed >= 0.35)

_bug_pre_fix_half_range = _pre_fix_half_range(_bug_pda)
_bug_headroom_pre_fix = _bug_pre_fix_half_range - _bug_anchor_y
check("pre-fix formula genuinely under-served this exact case (headroom below 0.1, matching the "
      "diagnosed ~0.06-unit clip at fix time) - proves this suite is discriminating, not vacuous",
      _bug_headroom_pre_fix < 0.1)
check("the fix strictly increases headroom for the real bug case versus the pre-fix formula",
      _bug_headroom_fixed > _bug_headroom_pre_fix)


# --- Systematic sweep across merge counts 1..7, same fixed geometry -------
#
# Holds the PDA's states/positions constant (a 5-state ring, one state's
# self-loop transition count varied) so headroom differences are caused
# ONLY by the changing line count, isolating the label-height term.


def _make_ring_pda(loop_lines: int) -> pm.PDA:
    states = ["q0", "q1", "q2", "q3", "q4"]
    transitions = [pm.PDATransition("q0", "x", "Z0", "q1", ("Z0",))]
    # q2 sits near the top of the circular layout (angle = 2*pi*i/n - pi/2);
    # for n=5, i=3 lands closest to the greatest-y position - the riskiest
    # spot for a self-loop to have its top clipped.
    for i in range(loop_lines):
        transitions.append(pm.PDATransition("q2", f"s{i}", "Z0", "q2", ("Z0",)))
    return pm.PDA(states=states, input_alphabet=["x"] + [f"s{i}" for i in range(loop_lines)],
                   stack_alphabet=["Z0"], start="q0", accept={"q2"}, transitions=transitions)


_sweep_results = {}
for n in range(1, 8):
    ring_pda = _make_ring_pda(n)
    fig = pg.render_figure(ring_pda)
    half_range = fig.layout.yaxis.range[1]
    labels = _loop_label_annotations(fig, ring_pda)
    check(f"sweep n={n}: exactly one merged self-loop label rendered", len(labels) == 1)
    anchor_y = labels[0].y
    # Symmetric label growth means the binding edge is whichever is nearer;
    # for this ring layout q2 sits in the upper half, so it is the top edge.
    headroom = half_range - anchor_y
    _sweep_results[n] = (half_range, anchor_y, headroom)
    check(f"sweep n={n}: self-loop label leaves positive top-edge headroom", headroom > 0)

for n in range(3, 8):
    prev_headroom = _sweep_results[n - 1][2]
    this_headroom = _sweep_results[n][2]
    check(f"sweep n={n}: headroom strictly grows versus n={n - 1} once merge count exceeds 2 "
          f"(measured: {prev_headroom:.4f} -> {this_headroom:.4f})",
          this_headroom > prev_headroom)
    check(f"sweep n={n}: headroom growth matches the documented +0.16-per-line-beyond-2 formula "
          f"to within floating-point tolerance",
          abs((this_headroom - prev_headroom) - 0.16) < 1e-9)

check("sweep: headroom is identical for n=1 and n=2 (both contribute zero extra headroom by design)",
      abs(_sweep_results[1][2] - _sweep_results[2][2]) < 1e-9)


# --- Existing frozen Arc 9-12 reference/construction geometry is at least
#     as safe under the fixed formula as it was before ---------------------

for name, ref_pda in pm.ALL_REFERENCE_PDAS.items():
    lines = _max_self_loop_lines(ref_pda)
    fig = pg.render_figure(ref_pda)
    half_range = fig.layout.yaxis.range[1]
    labels = _loop_label_annotations(fig, ref_pda)
    pre_fix_half_range = _pre_fix_half_range(ref_pda)
    worst_headroom_fixed = min(half_range - a.y for a in labels) if labels else None
    worst_headroom_pre_fix = min(pre_fix_half_range - a.y for a in labels) if labels else None
    if labels:
        check(f"reference PDA '{name}' (max self-loop merge {lines}): fixed formula's worst-case "
              f"top-edge headroom stays positive", worst_headroom_fixed > 0)
        check(f"reference PDA '{name}': fixed formula never leaves LESS headroom than the pre-fix "
              f"formula did for the same geometry", worst_headroom_fixed >= worst_headroom_pre_fix - 1e-9)

# palindrome_wwr specifically merges 6 transitions onto one self-loop - the
# largest of any frozen Arc 9-12 specimen, larger even than the Arc 12 bug
# case - yet was never visibly clipped, precisely because of the
# position-dependent slack this suite's docstring explains. Assert this
# explicitly so the explanation stays checked, not merely narrated.
check("palindrome_wwr's own self-loop already merges 6 transitions (larger than the Arc 12 bug "
      "case) - confirms the pre-fix bug was already latent in Arc 9, not first introduced by Arc 12",
      _max_self_loop_lines(pm.ALL_REFERENCE_PDAS["palindrome_wwr"]) == 6)


# --- Rerun stability: identical input produces an identical layout --------

_fig_a = pg.render_figure(_bug_pda)
_fig_b = pg.render_figure(_bug_pda)
check("render_figure is deterministic across repeated calls on the same PDA (identical axis range)",
      _fig_a.layout.xaxis.range == _fig_b.layout.xaxis.range
      and _fig_a.layout.yaxis.range == _fig_b.layout.yaxis.range)
_labels_a = sorted((a.x, a.y, a.text) for a in _loop_label_annotations(_fig_a, _bug_pda))
_labels_b = sorted((a.x, a.y, a.text) for a in _loop_label_annotations(_fig_b, _bug_pda))
check("render_figure places self-loop labels identically across repeated calls",
      _labels_a == _labels_b)


# --- Varying label lengths and epsilon styling still render through the
#     real path without raising -------------------------------------------

_long_name_pda = pm.PDA(
    states=["a_very_long_descriptive_state_name", "q1"],
    input_alphabet=["0"], stack_alphabet=["Z0"],
    start="a_very_long_descriptive_state_name", accept={"q1"},
    transitions=[
        pm.PDATransition("a_very_long_descriptive_state_name", None, "Z0",
                          "a_very_long_descriptive_state_name", ("Z0", "Z0")),
        pm.PDATransition("a_very_long_descriptive_state_name", "0", "Z0", "q1", ()),
    ],
)
try:
    _long_fig = pg.render_figure(_long_name_pda, show_formal_labels=False)
    _long_ok = True
except Exception as exc:  # pragma: no cover - failure path only
    _long_ok = False
    print(f"  exception: {exc}")
check("a long state name and an epsilon/multi-symbol-replacement self-loop render without raising",
      _long_ok)
if _long_ok:
    _eps_labels = _loop_label_annotations(_long_fig, _long_name_pda)
    check("the epsilon self-loop's merged label is present and non-empty", len(_eps_labels) == 1 and _eps_labels[0].text)


# --- Node overlap: circular layout keeps every pair of nodes far enough
#     apart that their circles never visually overlap ---------------------

import math

for n in [2, 3, 5, 8, 12]:
    states = [f"q{i}" for i in range(n)]
    node_radius = pg._node_radius(states)
    layout_radius = pg._layout_radius(n, node_radius)
    positions = pg._positions(
        pm.PDA(states=states, start=states[0]), layout_radius,
    )
    coords = list(positions.values())
    min_dist = min(
        math.hypot(x1 - x2, y1 - y2)
        for i, (x1, y1) in enumerate(coords)
        for j, (x2, y2) in enumerate(coords)
        if i < j
    )
    check(f"n={n} states: closest pair of node centers is at least 2*node_radius apart (no overlap)",
          min_dist >= 2 * node_radius - 1e-9)


print(f"\n{passed}/{passed + len(failed)} checks passed.")
if failed:
    print(f"\n{len(failed)} FAILURES:")
    for f in failed:
        print("  ", f)
    sys.exit(1)
