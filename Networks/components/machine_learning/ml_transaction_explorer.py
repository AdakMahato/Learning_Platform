"""Arc 7's transaction/basket viewer - reused across MLX-7.1 (raw
discovery of baskets, before any formal term exists), MLX-7.2 (support -
highlighting which transactions contain a given itemset), and MLX-7.7's
capstone (data inspection + looking up support evidence for a specific
itemset). One component, three display modes, rather than three
near-identical basket-rendering components.

Modes via config["mode"]:
    "browse"       - display every transaction as a card. No
                     interaction beyond looking - lets the learner see
                     the raw data before any formal term is introduced.
    "highlight"    - the learner picks one of a fixed list of candidate
                     itemsets; matching transactions light up, with a
                     live count and support fraction (count / total).
    "cooccurrence" - a pairwise item x item matrix: for every unordered
                     pair of items, how many transactions contain both -
                     the concrete counts a learner would otherwise have
                     to tally by hand.

Config:
    instance_id: str
    mode: "browse" | "highlight" | "cooccurrence"
    transactions: [{"id": str, "items": [str, ...]}, ...]

    # "highlight"
    itemsets: [[str, ...], ...] - candidate itemsets the learner can pick
    require_all: bool (default True) - complete once every itemset in
        `itemsets` has been inspected at least once
"""

from __future__ import annotations

from typing import Any

import pandas as pd
import streamlit as st


def _state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("ml_transaction_explorer_instances", {})
    return all_instances.setdefault(instance_id, {"inspected": set()})


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("ml_transaction_explorer_instances", {}).get(instance_id, {})
    mode = state.get("_mode")
    if mode == "highlight":
        if not state.get("_require_all", True):
            return len(state.get("inspected", set())) >= 1
        return len(state.get("inspected", set())) >= state.get("_n_itemsets", 999)
    return True


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "browse")
    state = _state(instance_id)
    state["_mode"] = mode
    if mode == "browse":
        _render_browse(config)
    elif mode == "highlight":
        _render_highlight(instance_id, state, config)
    elif mode == "cooccurrence":
        _render_cooccurrence(config)
    else:
        st.error(f"Unknown ml_transaction_explorer mode: '{mode}'")


def _render_browse(config: dict[str, Any]) -> None:
    transactions: list[dict[str, Any]] = config.get("transactions", [])
    st.caption(f"{len(transactions)} transactions")
    cols = st.columns(min(len(transactions), 4) or 1)
    for i, txn in enumerate(transactions):
        with cols[i % len(cols)]:
            with st.container(border=True):
                st.markdown(f"**{txn['id']}**")
                for item in txn["items"]:
                    st.markdown(f"- {item}")


def _render_highlight(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    transactions: list[dict[str, Any]] = config.get("transactions", [])
    itemsets: list[list[str]] = config.get("itemsets", [])
    require_all = config.get("require_all", True)
    state["_require_all"] = require_all
    state["_n_itemsets"] = len(itemsets)
    total = len(transactions)

    labels = [" + ".join(iset) for iset in itemsets]
    chosen_label = st.radio("Itemset to check:", labels, key=f"{instance_id}_pick", horizontal=True)
    chosen = itemsets[labels.index(chosen_label)]
    state["inspected"].add(chosen_label)

    matching_ids = {
        txn["id"] for txn in transactions if set(chosen).issubset(set(txn["items"]))
    }
    count = len(matching_ids)
    support = count / total if total else 0.0

    cols = st.columns(min(total, 5) or 1)
    for i, txn in enumerate(transactions):
        with cols[i % len(cols)]:
            hit = txn["id"] in matching_ids
            with st.container(border=True):
                st.markdown(f"**{txn['id']}** {'✅' if hit else ''}")
                for item in txn["items"]:
                    marked = item in chosen
                    st.markdown(f"- {'**' + item + '**' if marked else item}")

    st.divider()
    c1, c2, c3 = st.columns(3)
    c1.metric("Matching transactions", count)
    c2.metric("Total transactions", total)
    c3.metric("Support", f"{support:.0%}")
    st.caption(f"Support({' + '.join(chosen)}) = {count} / {total} = {support:.2f} = {support:.0%}")

    if is_complete(instance_id):
        st.success(f"You've checked support for every listed itemset ({len(itemsets)}).")


def _render_cooccurrence(config: dict[str, Any]) -> None:
    transactions: list[dict[str, Any]] = config.get("transactions", [])
    items = sorted({item for txn in transactions for item in txn["items"]})

    matrix = pd.DataFrame(0, index=items, columns=items)
    for txn in transactions:
        present = [i for i in items if i in txn["items"]]
        for a in present:
            for b in present:
                matrix.loc[a, b] += 1

    st.caption("Each cell: number of transactions containing BOTH the row item and the column item (the diagonal is just how often that single item appears).")
    st.dataframe(matrix, width="stretch")
