"""Arc 15, Mission 15.6 ("Play the Dominoes") - dispatched by config["mode"]. Also serves the `toc_pcp_domino_lab` Sandbox tool through
mode "sandbox_explore" and the `toc_pcp_reduction_microscope` Sandbox tool through mode "sandbox_microscope" (open experiments; neither
completes Learn).

The learner builds matches on a domino board, finds the first mismatch, repairs a dead prefix, runs bounded searches and learns what a
search that finds nothing does and does not show, then simulates a real machine run with dominoes and validates the match in both
directions (`toc_pcp_reduction`).

SCOPE (documented, not hidden): what is BUILT here is the computation-history construction A_TM ≤m MPCP for real machines, with both
directions checked by code. The step MPCP ≤m PCP (markers on every symbol) is explained and cited, not rebuilt.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import case_file
from components.theory_of_computation import toc_arc15_machines as am
from components.theory_of_computation import toc_arc15_ui as ui
from components.theory_of_computation import toc_arc15_visuals as vis
from components.theory_of_computation import toc_pcp_model as pcp
from components.theory_of_computation import toc_pcp_reduction as pr
from components.theory_of_computation import toc_pumping_model as tpm
from components.theory_of_computation import toc_tm_model as tm

_NAMESPACE = "tm_pcp_domino_lab"
_CASE = tpm.CASE_ZERO_N_ONE_N_TWO_N
kit = ui.Kit(_NAMESPACE)
O = ui.Option
GAME = pcp.small_solvable_instance()           # shortest match has 5 dominoes; nothing is found at depth <= 4
LONG = pcp.long_solution_instance()            # shortest match has 8 dominoes; nothing is found at depth <= 7


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode", "meet_dominoes")
    dispatch = {
        "meet_dominoes": _meet, "build_match": _build_match, "top_against_bottom": _top_against_bottom, "first_mismatch": _first_mismatch, "repair_prefix": _repair_prefix,
        "short_search": _short_search, "none_found_yet": _none_found_yet, "bounded_not_proof": _bounded_not_proof, "search_frontier": _search_frontier,
        "longer_match": _longer_match, "encode_computation": _encode_computation, "history_to_dominoes": _history_to_dominoes, "carrier": _carrier,
        "sandbox_explore": _sandbox_explore, "sandbox_microscope": _sandbox_microscope,
    }
    renderer = dispatch.get(mode)
    if renderer is None:
        st.error(f"Unknown tm_pcp_domino_lab mode: '{mode}'")
        return
    ui.inject_css()
    case_file.ensure_case(_CASE, arc_label="Arc 15")
    renderer(config)


def _iid(config: dict[str, Any], default: str) -> str:
    return config.get("instance_id", default)


def _show_set(instance: pcp.PCPInstance) -> None:
    st.code("\n".join(f"{i}:  top {d.top!r:>6}   bottom {d.bottom!r:>6}" for i, d in enumerate(instance.dominoes)), language="text")


def _alive(instance: pcp.PCPInstance, seq: list) -> bool:
    t, b = pcp.build_sequence_strings(instance, seq)
    return t.startswith(b) or b.startswith(t)


def _builder(iid: str, instance: pcp.PCPInstance, *, name: str = "seq", preload: tuple = (), hint: bool = False) -> list:
    """A domino board: add dominoes one at a time, undo, clear. Returns the current sequence (stored per instance)."""
    stt = ui.state(iid)
    seq: list = stt.setdefault(name, list(preload))
    cols = st.columns(len(instance.dominoes) + 2) if len(instance.dominoes) <= 6 else st.columns(6)
    for i in range(len(instance.dominoes)):
        c = cols[i % len(cols)]
        if c.button(f"Add {i}", key=ui.wkey(iid, f"add{i}")):
            seq.append(i)
            stt["moves"] = stt.get("moves", 0) + 1
    c1, c2 = st.columns(2)
    if c1.button("Undo last", key=ui.wkey(iid, "undo")) and seq:
        seq.pop()
        stt["undos"] = stt.get("undos", 0) + 1
    if c2.button("Clear", key=ui.wkey(iid, "clear")):
        seq.clear()
    vis.show(vis.pcp_alignment_board_html(instance, seq))
    if hint and st.button("Which next dominoes keep the match alive?", key=ui.wkey(iid, "hint")):
        stt["hint"] = True
    if hint and stt.get("hint"):
        ok = [i for i in range(len(instance.dominoes)) if _alive(instance, seq + [i])]
        st.caption("These next dominoes keep one side a prefix of the other: " + (", ".join(map(str, ok)) or "none: this prefix is a dead end"))
    return seq


# ---------------------------------------------------------------------------------------------------- 1
def _meet(config: dict[str, Any]) -> None:
    iid = _iid(config, "toc156_meet_dominoes")
    ui.case_header("Case 015 · Dominoes", "Meet the dominoes.")
    st.markdown("A PCP instance is a set of dominoes, each with a string on top and a string on the bottom. You may use any domino any number of times, in any order. "
                "A **match** is a nonempty sequence whose top strings, joined, equal its bottom strings, joined. Place a few dominoes and watch the board.")
    _show_set(GAME)
    seq = _builder(iid, GAME)
    if len(seq) < 3:
        st.caption("Place at least three dominoes.")
        return
    if kit.choose(iid, "While you build, one side of the board is usually longer than the other. What must stay true for a match to still be possible?",
                  ui.opts(("prefix", "The shorter side must be the beginning (a prefix) of the longer side", ""),
                          ("equal", "Both sides must always be equal after every domino, so that the board is a match at each step", "Then the first domino would have to match by itself; usually the sides differ along the way."),
                          ("len", "Both sides must always have the same length after each domino, even when the symbols differ", "They are only equal in length at the end of a match.")),
                  "prefix", "If neither side starts the other, the first difference can never be repaired by adding more dominoes.", name="q1"):
        kit.mark(iid)
    kit.finished(iid, "You placed dominoes and watched the two strings grow.")


# ---------------------------------------------------------------------------------------------------- 2
def _build_match(config: dict[str, Any]) -> None:
    iid = _iid(config, "toc156_build_match")
    ui.case_header("Case 015 · Dominoes", "Build a match.")
    st.markdown("Find a sequence whose top and bottom strings are equal. Use the board; the set is below.")
    _show_set(GAME)
    seq = _builder(iid, GAME, hint=True)
    t, b = pcp.build_sequence_strings(GAME, seq)
    if seq and t == b:
        ui.verdict_box(f"A match: dominoes {', '.join(map(str, seq))} give the same string {t!r} on top and on bottom.")
        kit.mark(iid)
    kit.finished(iid, "You built a real match.")


# ---------------------------------------------------------------------------------------------------- 3
def _top_against_bottom(config: dict[str, Any]) -> None:
    iid = _iid(config, "toc156_top_against_bottom")
    ui.case_header("Case 015 · Dominoes", "Top against bottom.")
    seq = [1, 0]
    t, b = pcp.build_sequence_strings(GAME, seq)
    st.markdown("This partial match uses dominoes 1 and 0.")
    vis.show(vis.pcp_alignment_board_html(GAME, seq))
    if not kit.choose(iid, "Which side is longer?", ui.opts(("top", "The top"), ("bottom", "The bottom"), ("same", "They have the same length")), "bottom" if len(b) > len(t) else "top", "Compare the two strings.", name="q1"):
        return
    if kit.numeric(iid, "How many symbols are pending (the part of the longer side that the shorter side has not matched yet)?", abs(len(b) - len(t)), "That pending part is what the next dominoes must supply on the shorter side.", name="n2", hi=50):
        kit.mark(iid)
    kit.finished(iid, "You read the pending part of an unfinished match.")


# ---------------------------------------------------------------------------------------------------- 4
def _first_mismatch(config: dict[str, Any]) -> None:
    iid = _iid(config, "toc156_first_mismatch")
    ui.case_header("Case 015 · Dominoes", "Find the first mismatch.")
    seq = [1, 2]
    t, b = pcp.build_sequence_strings(GAME, seq)
    st.markdown("This partial match uses dominoes 1 and 2.")
    vis.show(vis.pcp_alignment_board_html(GAME, seq))
    pos = pcp.first_mismatch(t, b)
    if pos is None:
        st.error("Internal error: this sequence has no mismatch.")
        return
    if not kit.numeric(iid, "At which position (1 = the first symbol) do the top and bottom first differ?", pos + 1, "That is the first position where both strings have a symbol and the symbols differ.", name="n1", lo=1, hi=50):
        return
    if kit.choose(iid, "Can adding more dominoes ever repair this mismatch?",
                  ui.opts(("no", "No: dominoes only add symbols at the end, so the differing position stays", ""),
                          ("yes", "Yes: a long enough sequence of further dominoes can replace the symbol that differs", "The strings only grow at their ends; the earlier symbols never change."),
                          ("some", "Only if the very next domino is chosen to overwrite the position where the two sides differ", "No domino changes a symbol that is already on the board.")),
                  "no", "A mismatch inside the common length is permanent: the prefix is a dead end.", name="q2"):
        kit.mark(iid)
    kit.finished(iid, "You located a mismatch that cannot be repaired.")


# ---------------------------------------------------------------------------------------------------- 5
def _repair_prefix(config: dict[str, Any]) -> None:
    iid = _iid(config, "toc156_repair_prefix")
    ui.case_header("Case 015 · Dominoes", "Repair the prefix.")
    st.markdown("The board starts with a dead end: dominoes 1 and 2. Repair it - remove dominoes until the match is alive again, then keep going from a prefix that can still be extended.")
    seq = _builder(iid, GAME, preload=(1, 2))
    stt = ui.state(iid)
    if _alive(GAME, seq) and stt.get("undos", 0) >= 1:
        ui.verdict_box("Alive again: one side is a prefix of the other.")
        kit.mark(iid)
    else:
        st.caption("Still a dead end." if not _alive(GAME, seq) else "Undo at least one domino of the original dead end.")
    kit.finished(iid, "You backed out of a dead end.")


# ---------------------------------------------------------------------------------------------------- 6
def _short_search(config: dict[str, Any]) -> None:
    iid = _iid(config, "toc156_short_search")
    ui.case_header("Case 015 · Search", "Search for a short match.")
    _show_set(GAME)
    st.markdown("Let the computer search for you: it tries every sequence up to a depth (number of dominoes), dropping any that is already a dead end. Raise the depth until it finds a match.")
    stt = ui.state(iid)
    tried = stt.setdefault("tried", {})
    d = st.slider("Depth bound", 1, 8, 2, key=ui.wkey(iid, "d"))
    if st.button("Search", key=ui.wkey(iid, "go")):
        tried[d] = pcp.explore(GAME, d)
    if tried:
        vis.show(vis.pcp_search_frontier_html(GAME, max(tried)))
    found = [k for k, o in tried.items() if o.status == pcp.SOLUTION_FOUND]
    if not found:
        st.caption("No match found yet at the depths tried.")
        return
    best = tried[min(found)]
    ui.verdict_box(f"SOLUTION_FOUND at depth {min(found)}: dominoes {' '.join(map(str, best.sequence))}, after exploring {best.explored_count} partial matches.")
    if kit.numeric(iid, "How many dominoes does the SHORTEST match use?", len(best.sequence), "The search is breadth-first, so the first match it reports is a shortest one.", name="n1", lo=1, hi=20):
        kit.mark(iid)
    kit.finished(iid, "You searched until you found a shortest match.")


# ---------------------------------------------------------------------------------------------------- 7
def _none_found_yet(config: dict[str, Any]) -> None:
    iid = _iid(config, "toc156_none_found_yet")
    ui.case_header("Case 015 · Search", "No match found yet.")
    st.markdown("A new instance. Search it at several depth bounds.")
    _show_set(LONG)
    stt = ui.state(iid)
    tried = stt.setdefault("tried", {})
    d = st.slider("Depth bound", 1, 7, 3, key=ui.wkey(iid, "d"))
    if st.button("Search", key=ui.wkey(iid, "go")):
        tried[d] = pcp.explore(LONG, d)
    for k in sorted(tried):
        o = tried[k]
        ui.evidence(f"depth ≤ {k}: {o.status} - explored {o.explored_count} partial matches")
    if len(tried) < 3:
        st.caption(f"{len(tried)}/3 depths searched.")
        return
    if kit.choose(iid, "The searches above found nothing. What does the report 'NO_SOLUTION_FOUND_WITHIN_BOUND' say?",
                  ui.opts(("bound", "No match uses that many dominoes or fewer; nothing is said about longer sequences", ""),
                          ("none", "This instance has no match at all, because the search covered all the sequences that were possible", "A bound speaks only about the sequences it covered."),
                          ("hard", "The instance is undecidable, because a search that finds nothing cannot be made to find anything", "Undecidability is a statement about all instances, not about one search.")),
                  "bound", "The search was exhaustive within its bound and says nothing beyond it.", name="q1"):
        kit.mark(iid)
    kit.finished(iid, "You read a negative search result for what it says.")


# ---------------------------------------------------------------------------------------------------- 8
def _bounded_not_proof(config: dict[str, Any]) -> None:
    iid = _iid(config, "toc156_bounded_not_proof")
    ui.case_header("Case 015 · Search", "Why bounded search is not proof.")
    st.markdown("Remember the long instance, where searches up to depth 7 found nothing:")
    _show_set(LONG)
    stt = ui.state(iid)
    if st.button("Search the same instance up to depth 8", key=ui.wkey(iid, "go")):
        stt["o"] = pcp.explore(LONG, 8)
    o = stt.get("o")
    if not o:
        return
    vis.show(vis.pcp_search_frontier_html(LONG, 8))
    if o.status != pcp.SOLUTION_FOUND:
        st.error("Internal error: the long instance must have a match at depth 8.")
        return
    st.markdown(f"The instance that gave nothing at depth 7 has a match with **{len(o.sequence)}** dominoes: {' '.join(map(str, o.sequence))}.")
    st.markdown("A second instance, for comparison:")
    _show_set(pcp.small_unsolvable_within_bound_instance())
    rows = [("a", "A search of the first instance up to depth 7 found no match."), ("b", "In the second instance, every top is strictly longer than its bottom, in every domino."),
            ("c", "A search found a match and the top and bottom strings are equal."), ("d", "A search stopped because its node budget ran out.")]
    cats = ui.opts(("proof", "settles the question"), ("evid", "does not settle the question"))
    answers = {"a": "evid", "b": "proof", "c": "proof", "d": "evid"}
    uns, _ = pcp.structurally_unsolvable(pcp.small_unsolvable_within_bound_instance())
    if not uns:
        st.error("Internal error: the structural instance should be provably unsolvable.")
        return
    if ui.classify_rows(kit, iid, "Which statements settle whether a match exists?", rows, cats, answers,
                        "A found match is a witness that anyone can check. A reason like 'tops always longer' covers every length. A bounded search that finds nothing, or stops early, does not.", name="c1"):
        kit.mark(iid)
    kit.finished(iid, "You separated searches that settle the question from those that do not.")


# ---------------------------------------------------------------------------------------------------- 9
def _search_frontier(config: dict[str, Any]) -> None:
    iid = _iid(config, "toc156_search_frontier")
    ui.case_header("Case 015 · Search", "Explore the search frontier.")
    st.markdown("The **frontier** is the set of partial matches that are still alive at each depth. Move the controls and watch it, on the long instance:")
    _show_set(LONG)
    stt = ui.state(iid)
    depth = st.slider("Depth", 2, 9, 5, key=ui.wkey(iid, "d"))
    budget = st.select_slider("Node budget", options=[20, 60, 200, 1000, 20000], value=20000, key=ui.wkey(iid, "b"))
    vis.show(vis.pcp_search_frontier_html(LONG, depth, budget))
    live, explored, trunc = pcp.frontier(LONG, 5)
    if budget < 60 and "trunc" not in stt:
        out = pcp.explore(LONG, depth, budget)
        if out.status == pcp.SEARCH_TRUNCATED:
            stt["trunc"] = True
    if not stt.get("trunc"):
        st.caption("Set a node budget small enough that the search is TRUNCATED, and read the report.")
        return
    if not kit.numeric(iid, "At depth 5, how many partial matches are still alive?", len(live), "That is the height of the depth-5 bar.", name="n1", hi=500):
        return
    if kit.choose(iid, "A search ended as SEARCH_TRUNCATED. What does that say?",
                  ui.opts(("none", "Nothing about the instance: the budget ended before the bound was searched", ""),
                          ("nomatch", "There is no match: the search ran out of budget only after checking everything that was alive", "A truncated search has not even covered its own bound."),
                          ("match", "A match exists, and it is longer than the part of the space the budget allowed the search to cover", "Nothing was found.")),
                  "none", "Truncation is weaker than a completed bounded search: it did not finish its own bound.", name="q2"):
        kit.mark(iid)
    kit.finished(iid, "You watched the frontier and met a truncated search.")


# ---------------------------------------------------------------------------------------------------- 10
def _longer_match(config: dict[str, Any]) -> None:
    iid = _iid(config, "toc156_longer_match")
    ui.case_header("Case 015 · Search", "A longer match.")
    st.markdown("Now build the match for the long instance yourself. It needs 8 dominoes; the hint button lists which next dominoes keep the board alive.")
    _show_set(LONG)
    seq = _builder(iid, LONG, hint=True)
    t, b = pcp.build_sequence_strings(LONG, seq)
    if seq and t == b:
        ui.verdict_box(f"A match with {len(seq)} dominoes: {', '.join(map(str, seq))}.")
        kit.mark(iid)
    kit.finished(iid, "You built the 8-domino match.")


# ---------------------------------------------------------------------------------------------------- 11
def _encode_computation(config: dict[str, Any]) -> None:
    iid = _iid(config, "toc156_encode_computation")
    ui.case_header("Case 015 · Computation", "Encode a computation.")
    machine = am.machine("scan_accept_ones")
    w = "11"
    red = pr.build_instance_for_input(machine, w)
    st.markdown("A machine's run can be written as a chain of configurations, each a string with the state placed just before the scanned cell. "
                "The dominoes below are built from the machine's rules and the input - without running the machine. Pick, for each step of the real run, the domino that performs that step.")
    cfg = tm.start_configuration(machine, w)
    stt = ui.state(iid)
    ok = stt.setdefault("ok", {})
    for step in range(3):
        res = tm.step_once(machine, cfg)
        if res.status != "stepped":
            break
        t = res.transition
        key = (t.from_state, t.read_symbol)
        table = red.move_right_indices if t.direction == tm.RIGHT else red.move_stay_indices
        correct = table[key]
        opts = [i for i, d in enumerate(red.instance.dominoes) if d.top.startswith(("q",)) and not d.top.startswith("q_acc")]
        choice = st.selectbox(f"Step {step + 1}: the machine is in state {cfg.state}, reading {cfg.read_symbol()!r}. Which domino performs this step?", ["—"] + [f"{i}: {red.instance.dominoes[i].label()}" for i in opts], key=ui.wkey(iid, f"s{step}"))
        if choice != "—":
            if int(choice.split(":")[0]) == correct:
                ok[step] = True
                st.success("That domino rewrites the configuration exactly as this step does.")
            else:
                st.warning("This domino's top does not match the state and symbol being read.")
        cfg = res.configuration
    if len(ok) < 3:
        st.caption(f"{len(ok)}/3 steps matched.")
        return
    if kit.choose(iid, "Which part of the construction needed the machine to be RUN?",
                  ui.opts(("none", "None: the dominoes come from the machine's rules and the input alone", ""),
                          ("all", "All of it: the dominoes are built from the configurations that a run of the machine produces", "You picked dominoes from a set that was built before any run."),
                          ("start", "The start domino, which has to be read off the first configuration of the run of the machine", "The start domino only writes the initial configuration, which is known at once.")),
                  "none", "That is why this can be a reduction: building the instance never has to decide whether the machine accepts.", name="q1"):
        kit.mark(iid)
    kit.finished(iid, "You matched real steps to dominoes.")


# ---------------------------------------------------------------------------------------------------- 12
def _history_to_dominoes(config: dict[str, Any]) -> None:
    iid = _iid(config, "toc156_history_to_dominoes")
    ui.case_header("Case 015 · Computation", "From machine history to dominoes.")
    st.markdown("The dominoes for the block-of-1s machine on the input <code>11</code> were built without running it. Now run the machine for real, derive the match that its accepting run predicts, and decode the match back into configurations.", unsafe_allow_html=True)
    machine = am.machine("scan_accept_ones")
    w = "11"
    stt = ui.state(iid)
    if st.button("Derive the match from the machine's accepting run", key=ui.wkey(iid, "derive")):
        d = pr.derive_accepting_solution(machine, w)
        stt["sol"] = list(d[1]) if d else None
    sol = stt.get("sol")
    if not sol:
        return
    red = pr.build_instance_for_input(machine, w)
    top, bottom = pcp.build_sequence_strings(red.instance, sol)
    res = pr.decode_and_validate(machine, w, red, sol)
    st.markdown(f"The match uses **{len(sol)}** dominoes; top and bottom are both `{top}` (equal: {top == bottom}).")
    st.markdown("Decoding the string back into configurations:")
    st.code("\n".join(res.decoded_configurations), language="text")
    ui.verdict_box(res.reason)
    st.markdown("Now tamper with the match: replace one domino and see whether it is still a computation.")
    pos = st.number_input("Position to replace (0 = first)", 0, len(sol) - 1, 3, key=ui.wkey(iid, "pos"))
    new = st.selectbox("Replace it with domino", range(len(red.instance.dominoes)), format_func=lambda i: f"{i}: {red.instance.dominoes[i].label()}", key=ui.wkey(iid, "new"))
    if st.button("Validate the tampered match", key=ui.wkey(iid, "tamper")):
        bad = list(sol)
        bad[int(pos)] = int(new)
        stt["bad"] = (int(pos), int(new), pr.decode_and_validate(machine, w, red, bad).valid, pr.decode_and_validate(machine, w, red, bad).reason, bad == list(sol))
    bad = stt.get("bad")
    if bad:
        if bad[4]:
            st.info("That is the original domino: nothing changed.")
        elif bad[2]:
            st.info("The tampered sequence still decodes to a legal computation (another domino did the same job).")
        else:
            ui.verdict_box(f"Rejected: {bad[3]}", bounded=True)
            if kit.choose(iid, "What does the rejection show about the dominoes?",
                          ui.opts(("check", "A match is a computation only if every step is a legal move of the machine, which can be checked from the strings alone", ""),
                                  ("any", "Any match is a computation, since the top and bottom strings agree and therefore every step in between must have been legal", "The tampered sequence is not one."),
                                  ("nothing", "Nothing about the dominoes: the rejection only means that tampering with a match is not allowed by the program", "It shows the check works in the reverse direction too.")),
                          "check", "Both directions hold: an accepting run gives a match, and a match decodes into an accepting run.", name="q1"):
                kit.mark(iid)
    kit.finished(iid, "You validated a match and a tampered match.")


# ---------------------------------------------------------------------------------------------------- 13
def _carrier(config: dict[str, Any]) -> None:
    iid = _iid(config, "toc156_carrier")
    ui.case_header("Case 015 · Computation", "PCP as an undecidability carrier.")
    st.markdown("**What this mission built:** the construction A_TM ≤m MPCP for real machines - the dominoes, the derived match, and the decoding back into a legal computation. "
                "MPCP is PCP with one change: the match must BEGIN with a designated start domino (without it, any single copy domino 'matches' by itself). "
                "The step MPCP ≤m PCP (marking every symbol so the start domino is forced) is explained here and cited, not rebuilt.")
    pieces = ui.opts(("src", "Start from A_TM, known undecidable."), ("mpcp", "Reduce A_TM to MPCP: a machine accepts w exactly when its dominoes have a match starting with the start domino."),
                     ("pcp", "Reduce MPCP to PCP by adding markers that force the start domino."), ("hard", "Conclude: a decider for PCP would decide A_TM, so PCP is undecidable."))
    if not ui.order_steps(kit, iid, "Order the chain of the undecidability proof.", pieces, ["src", "mpcp", "pcp", "hard"], "Hardness flows from A_TM, through MPCP, into PCP.", name="o1"):
        return
    rows = [("a", "Dominoes built from a real machine's rules and an input"), ("b", "The decoding of a match back into legal configurations"), ("c", "The marker construction that turns MPCP into PCP"),
            ("d", "The claim that no algorithm decides PCP")]
    cats = ui.opts(("built", "built and checked by code in this mission"), ("argued", "argued in the text, not built here"))
    answers = {"a": "built", "b": "built", "c": "argued", "d": "argued"}
    if ui.classify_rows(kit, iid, "Be honest about scope: which parts were built, and which are argued?", rows, cats, answers,
                        "The reduction machinery for real machines was built; the marker step and the final impossibility claim are arguments.", name="c1"):
        case_file.set_arc15_section(_CASE.id, "pcp", {"instance": "5-domino game and 8-domino long instance", "status": pcp.SOLUTION_FOUND, "depth_bound": 8, "explored": 54,
                                                      "note": "shortest matches found; a bounded search that finds nothing is not a proof"})
        case_file.set_arc15_pcp(_CASE.id, "dominoes: 5-domino game, 8-domino long instance, and a computation-history instance built from a real machine", "matches built and validated; bounded searches reported honestly")
        case_file.record_arc15_claim(_CASE.id, "15.6 carrier", "PCP carries computation: an accepting run gives a match, and a match decodes to an accepting run", "TESTED")
        kit.mark(iid)
    kit.finished(iid, "Domino evidence filed in the Case File.")


# ---------------------------------------------------------------------------------------------------- sandbox (never completes Learn)
def _sandbox_explore(config: dict[str, Any]) -> None:
    iid = config.get("instance_id", "sandbox_toc15_pcp")
    st.markdown("#### 🁢 PCP Domino Lab")
    which = st.radio("Instance", ["five-domino game", "eight-domino long instance"], key=ui.wkey(iid, "which"), horizontal=True)
    inst = GAME if which.startswith("five") else LONG
    _show_set(inst)
    depth = st.slider("Depth bound", 1, 9, 4, key=ui.wkey(iid, "d"))
    budget = st.select_slider("Node budget", options=[20, 60, 200, 1000, 20000], value=20000, key=ui.wkey(iid, "b"))
    vis.show(vis.pcp_search_frontier_html(inst, depth, budget))
    st.caption("A search that finds nothing, or is truncated, does not show that no match exists.")


def _sandbox_microscope(config: dict[str, Any]) -> None:
    iid = config.get("instance_id", "sandbox_toc15_microscope")
    st.markdown("#### 🔬 PCP Reduction Microscope")
    w = st.text_input("Input for the block-of-1s machine (binary)", value="11", key=ui.wkey(iid, "w"), max_chars=6)
    if set(w) - {"0", "1"}:
        st.error("An input must use only the symbols 0 and 1.")
        return
    machine = am.machine("scan_accept_ones")
    d = pr.derive_accepting_solution(machine, w)
    if d is None:
        st.info("The machine does not accept this input, so no accepting computation exists to encode (the instance is still built from the machine and input).")
        return
    res = pr.decode_and_validate(machine, w, d[0], d[1])
    st.markdown(f"Match with {len(d[1])} dominoes: {res.reason}.")
    st.code("\n".join(res.decoded_configurations), language="text")
