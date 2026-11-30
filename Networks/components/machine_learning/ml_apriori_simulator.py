"""Arc 7's centerpiece: a real, from-scratch Apriori engine (candidate
generation, subset pruning BEFORE support counting, and level-wise
frequent-itemset mining), stepped through manually by the learner -
the association-rules analog of Arc 6's ml_kmeans_simulator. No
shortcuts: candidate generation is real self-join + prune, support
counting scans the real transaction list, and termination is detected
exactly the way Apriori actually terminates (no surviving candidates).

Modes via config["mode"]:
    "explosion" - a non-interactive bar chart of 2^n - 1 (non-empty
                  subset count) across a range of n, purely to motivate
                  why brute-force search is infeasible. Always "complete"
                  once rendered - there's nothing to step through.
    "threshold" - a minimum-support slider over a fixed list of
                  precomputed itemset supports, showing live how many
                  itemsets survive as the threshold moves (MLX-7.2's
                  "what does raising/lowering minsup actually do?").
    "step"      - the full interactive simulator: Generate / Count /
                  Prune / Next Level / Run to Termination / Reset.

Config ("step" mode):
    instance_id: str
    transactions: [[str, ...], ...]   (each inner list = one transaction's items)
    min_support_count: int            (absolute count threshold, not a fraction -
                                        keeps the arithmetic transparent)

Config ("explosion" mode):
    instance_id: str
    n_range: [lo, hi] (default [2, 20])

Config ("threshold" mode):
    instance_id: str
    itemsets: [{"label": str, "support": float}, ...]
    default_minsup: float (default 0.20)

Honest scoping note (like ml_kmeans_simulator's Play/Pause): Streamlit
has no true animation loop, so "Run"/"Pause" from the spec is
implemented as a single "Run to termination" jump plus manual
Generate/Count/Prune/Next Level stepping - not frame-by-frame playback.
"""

from __future__ import annotations

from typing import Any

import plotly.graph_objects as go
import streamlit as st


def _fmt(itemset: frozenset) -> str:
    return "{" + ", ".join(sorted(itemset)) + "}"


def _support_count(itemset: frozenset, transactions: list[list[str]]) -> int:
    return sum(1 for t in transactions if itemset.issubset(set(t)))


def _gen_c1(transactions: list[list[str]]) -> list[frozenset]:
    items = sorted({i for t in transactions for i in t})
    return [frozenset([i]) for i in items]


def _join_prune(prev_L: list[frozenset], k: int) -> tuple[list[frozenset], list[tuple[frozenset, frozenset]]]:
    """Return (surviving candidates, [(pruned_candidate, missing_subset), ...])."""
    items = sorted(prev_L, key=lambda s: tuple(sorted(s)))
    joined: set[frozenset] = set()
    for i in range(len(items)):
        for j in range(i + 1, len(items)):
            union = items[i] | items[j]
            if len(union) == k:
                joined.add(union)

    L_set = set(prev_L)
    survivors: list[frozenset] = []
    pruned: list[tuple[frozenset, frozenset]] = []
    for c in sorted(joined, key=lambda s: tuple(sorted(s))):
        missing = None
        for x in c:
            subset = frozenset(c - {x})
            if subset not in L_set:
                missing = subset
                break
        if missing is None:
            survivors.append(c)
        else:
            pruned.append((c, missing))
    return survivors, pruned


def _state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("ml_apriori_simulator_instances", {})
    return all_instances.setdefault(instance_id, _fresh_state())


def _fresh_state() -> dict[str, Any]:
    return {
        "level": 1,
        "phase": "before_generate",  # before_generate -> generated -> counted -> pruned
        "candidates": [],
        "pruned_before_counting": [],
        "counts": {},
        "frequent": [],
        "history": [],
        "terminated": False,
    }


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("ml_apriori_simulator_instances", {}).get(instance_id, {})
    mode = state.get("_mode")
    if mode in ("explosion", "threshold"):
        return True
    return bool(state.get("terminated"))


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "step")
    if mode == "explosion":
        _render_explosion(instance_id, config)
    elif mode == "threshold":
        _render_threshold(instance_id, config)
    else:
        state = _state(instance_id)
        state["_mode"] = "step"
        _render_step(instance_id, state, config)


def _render_explosion(instance_id: str, config: dict[str, Any]) -> None:
    lo, hi = config.get("n_range", [2, 20])
    ns = list(range(lo, hi + 1))
    subset_counts = [2**n - 1 for n in ns]

    fig = go.Figure(go.Bar(x=[str(n) for n in ns], y=subset_counts, marker_color="#4C9AFF"))
    fig.update_layout(
        height=340, margin=dict(l=10, r=10, t=10, b=10),
        xaxis_title="Number of distinct items (n)", yaxis_title="Non-empty subsets (2^n - 1)",
        yaxis_type="log",
    )
    st.plotly_chart(fig, width="stretch")
    st.caption(f"At n = {hi}, that's {2**hi - 1:,} possible non-empty itemsets to test - and this is a LOG scale.")
    all_instances = st.session_state.setdefault("ml_apriori_simulator_instances", {})
    all_instances.setdefault(instance_id, {})["_mode"] = "explosion"


def _render_threshold(instance_id: str, config: dict[str, Any]) -> None:
    itemsets: list[dict[str, Any]] = config.get("itemsets", [])
    default_minsup = config.get("default_minsup", 0.20)
    all_instances = st.session_state.setdefault("ml_apriori_simulator_instances", {})
    all_instances.setdefault(instance_id, {})["_mode"] = "threshold"

    minsup = st.slider("Minimum support threshold", 0.0, 1.0, float(default_minsup), 0.01, key=f"{instance_id}_minsup")

    survivors = [i for i in itemsets if i["support"] >= minsup]
    discarded = [i for i in itemsets if i["support"] < minsup]

    c1, c2 = st.columns(2)
    c1.metric("Itemsets kept", len(survivors))
    c2.metric("Itemsets discarded", len(discarded))

    for i in sorted(itemsets, key=lambda x: -x["support"]):
        kept = i["support"] >= minsup
        st.markdown(f"{'✅' if kept else '⬜'} {i['label']} — support {i['support']:.0%}")


def _render_step(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    transactions: list[list[str]] = config.get("transactions", [])
    min_support_count: int = config.get("min_support_count", 2)

    st.caption(f"{len(transactions)} transactions · minimum support count = {min_support_count}")

    # --- History of completed levels -----------------------------------
    for h in state["history"]:
        with st.expander(f"Level {h['level']}: C{h['level']} → L{h['level']}", expanded=False):
            st.markdown(f"**C{h['level']}** ({len(h['candidates'])} candidates): " + ", ".join(_fmt(c) for c in h["candidates"]) if h["candidates"] else f"**C{h['level']}**: (none generated)")
            if h["pruned_before_counting"]:
                st.markdown("**Pruned before counting** (a required subset wasn't frequent):")
                for c, missing in h["pruned_before_counting"]:
                    st.markdown(f"- {_fmt(c)} ✗ — subset {_fmt(missing)} is not in L{h['level']-1}")
            if h["counts"]:
                st.markdown("**Support counts:** " + ", ".join(f"{_fmt(c)} = {n}" for c, n in h["counts"].items()))
            st.markdown(f"**L{h['level']}** ({len(h['frequent'])} frequent): " + (", ".join(_fmt(c) for c in h["frequent"]) if h["frequent"] else "(none survived)"))

    # --- Current level ----------------------------------------------------
    k = state["level"]
    st.markdown(f"#### Level {k}: building C{k} → L{k}")

    phase = state["phase"]
    cols = st.columns(5)

    if cols[0].button(f"Generate C{k}", key=f"{instance_id}_gen", disabled=phase != "before_generate"):
        if k == 1:
            state["candidates"] = _gen_c1(transactions)
            state["pruned_before_counting"] = []
        else:
            prev_L = state["history"][-1]["frequent"] if state["history"] else []
            survivors, pruned = _join_prune(prev_L, k)
            state["candidates"] = survivors
            state["pruned_before_counting"] = pruned
        state["phase"] = "generated"
        st.rerun()

    if cols[1].button(f"Count support", key=f"{instance_id}_count", disabled=phase != "generated"):
        state["counts"] = {c: _support_count(c, transactions) for c in state["candidates"]}
        state["phase"] = "counted"
        st.rerun()

    if cols[2].button(f"Prune → L{k}", key=f"{instance_id}_prune", disabled=phase != "counted"):
        state["frequent"] = [c for c in state["candidates"] if state["counts"][c] >= min_support_count]
        state["phase"] = "pruned"
        st.rerun()

    can_advance = phase == "pruned" and len(state["frequent"]) > 0
    if cols[3].button("Next level →", key=f"{instance_id}_next", disabled=not can_advance):
        state["history"].append({
            "level": k, "candidates": state["candidates"],
            "pruned_before_counting": state["pruned_before_counting"],
            "counts": state["counts"], "frequent": state["frequent"],
        })
        state["level"] = k + 1
        state["phase"] = "before_generate"
        state["candidates"], state["pruned_before_counting"] = [], []
        state["counts"], state["frequent"] = {}, []
        st.rerun()

    if cols[4].button("Run to termination", key=f"{instance_id}_run"):
        _run_to_termination(state, transactions, min_support_count)
        st.rerun()

    if st.button("↺ Reset", key=f"{instance_id}_reset"):
        st.session_state["ml_apriori_simulator_instances"][instance_id] = _fresh_state()
        st.session_state["ml_apriori_simulator_instances"][instance_id]["_mode"] = "step"
        st.rerun()

    # --- Show current level's work so far ---------------------------------
    if state["candidates"] or phase != "before_generate":
        st.markdown(f"**C{k}** ({len(state['candidates'])} candidates): " + (", ".join(_fmt(c) for c in state["candidates"]) if state["candidates"] else "(none survived pruning-before-counting)"))
        if state["pruned_before_counting"]:
            with st.container(border=True):
                st.markdown("🚫 **Pruned BEFORE support counting** (Apriori principle: a superset of an infrequent itemset cannot be frequent):")
                for c, missing in state["pruned_before_counting"]:
                    st.markdown(f"- {_fmt(c)} — required subset {_fmt(missing)} is not in L{k-1}")
    if state["counts"]:
        st.markdown("**Support counts:** " + ", ".join(f"{_fmt(c)} = {n}" for c, n in state["counts"].items()))
    if phase == "pruned":
        st.markdown(f"**L{k}** ({len(state['frequent'])} frequent, count ≥ {min_support_count}): " + (", ".join(_fmt(c) for c in state["frequent"]) if state["frequent"] else "(none survived — Apriori terminates here)"))
        if not state["frequent"]:
            state["terminated"] = True

    if state["terminated"]:
        st.success(f"Apriori terminated at level {k}: no itemsets of size {k} meet the minimum support count. Every frequent itemset found is in the levels above.")


def _run_to_termination(state: dict[str, Any], transactions: list[list[str]], min_support_count: int) -> None:
    for _ in range(50):
        if state["terminated"]:
            return
        k = state["level"]
        if state["phase"] == "before_generate":
            if k == 1:
                state["candidates"], state["pruned_before_counting"] = _gen_c1(transactions), []
            else:
                prev_L = state["history"][-1]["frequent"] if state["history"] else []
                state["candidates"], state["pruned_before_counting"] = _join_prune(prev_L, k)
            state["phase"] = "generated"
        elif state["phase"] == "generated":
            state["counts"] = {c: _support_count(c, transactions) for c in state["candidates"]}
            state["phase"] = "counted"
        elif state["phase"] == "counted":
            state["frequent"] = [c for c in state["candidates"] if state["counts"][c] >= min_support_count]
            state["phase"] = "pruned"
        elif state["phase"] == "pruned":
            if not state["frequent"]:
                state["terminated"] = True
                return
            state["history"].append({
                "level": k, "candidates": state["candidates"],
                "pruned_before_counting": state["pruned_before_counting"],
                "counts": state["counts"], "frequent": state["frequent"],
            })
            state["level"] = k + 1
            state["phase"] = "before_generate"
            state["candidates"], state["pruned_before_counting"] = [], []
            state["counts"], state["frequent"] = {}, []
