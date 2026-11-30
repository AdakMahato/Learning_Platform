"""ML-032 "Your First DataFrame" and ML-033 "Ask the Dataset a
Question": a safe, real-pandas console. The learner predicts what a
line of code will show BEFORE it runs, then sees the real, genuine
output of that exact pandas call - never a hand-typed simulation of
what pandas "would" show.

Two sections via config["section"]:

    "inspect"  - df.head(), df.shape, df.columns, df.info()-equivalent
    "query"    - filter, count, mean, filter+mean, groupby+mean, plus
                 two guided-practice questions answered by picking the
                 correct code snippet (never by typing/executing
                 arbitrary code - see the module docstring on safety).

Reused in ML-034 with a different dataset (config["dataset"]), so the
learner runs the exact same real pandas operations on data they've
never seen phrased this way before.
"""

from __future__ import annotations

from typing import Any

import pandas as pd
import streamlit as st

from components import guidance_panel
from components.machine_learning._ml_arc2_data import deliveries_df, student_df


def _get_df(config: dict[str, Any]) -> pd.DataFrame:
    return student_df() if config.get("dataset") == "student" else deliveries_df()


def _state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("ml_dataframe_lab_instances", {})
    return all_instances.setdefault(instance_id, {"inspect_run": set(), "query_run": set(), "practice_correct": {}})


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("ml_dataframe_lab_instances", {}).get(instance_id, {})
    section = state.get("_last_section")
    if section == "inspect":
        return len(state.get("inspect_run", set())) >= 4
    if section == "query":
        return len(state.get("query_run", set())) >= 5 and len(state.get("practice_correct", {})) >= 2
    if section == "explore":
        return len(state.get("explore_run", [])) >= 2
    return False


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "inspect")
    state = _state(instance_id)
    state["_last_section"] = section
    df = _get_df(config)
    if section == "inspect":
        _render_inspect(instance_id, state, df)
    elif section == "query":
        _render_query(instance_id, state, df)
    elif section == "explore":
        _render_explore(instance_id, state, df, config)
    else:
        st.error(f"Unknown ml_dataframe_lab section: '{section}'")


def _command_block(instance_id: str, state: dict[str, Any], key: str, code: str, predict_options: list[str], reveal) -> None:
    st.code(code, language="python")
    guess = st.radio("What do you think this shows?", ["(choose)"] + predict_options, key=f"{instance_id}_{key}_predict", horizontal=False)
    if st.button(f"▶ Run", key=f"{instance_id}_{key}_run") and guess != "(choose)":
        state["inspect_run"].add(key)
        st.rerun()
    if key in state["inspect_run"]:
        reveal()


def _render_explore(instance_id: str, state: dict[str, Any], df: pd.DataFrame, config: dict[str, Any]) -> None:
    """Ask the dataset YOUR OWN question - fully generic, driven by
    whatever numeric/categorical columns this DataFrame actually has
    (never a hardcoded per-dataset question set), so the exact same
    filter -> aggregate -> (optional) group toolkit from Ask the
    Dataset a Question works unmodified on an unfamiliar dataset.
    """
    id_like = {c for c in df.columns if "id" in c.lower()}
    numeric_cols = [c for c in df.select_dtypes(include="number").columns if c not in id_like]
    category_cols = [c for c in df.columns if df[c].dtype == object and df[c].nunique() <= 8 and c not in id_like]

    state.setdefault("explore_run", [])

    st.markdown("#### 🔍 Ask This Dataset Your Own Question")
    st.caption("Build a real filter and aggregate over this exact dataset - your choices, your question.")

    col1, col2, col3 = st.columns(3)
    with col1:
        filter_col = st.selectbox("Filter where...", numeric_cols, key=f"{instance_id}_ex_col")
    with col2:
        direction = st.selectbox("is...", ["greater than", "less than"], key=f"{instance_id}_ex_dir")
    with col3:
        lo, hi = float(df[filter_col].min()), float(df[filter_col].max())
        threshold = st.slider("this value", lo, hi, (lo + hi) / 2, key=f"{instance_id}_ex_thresh")

    agg_col = st.selectbox("Then show the average of...", [c for c in numeric_cols if c != filter_col] or numeric_cols, key=f"{instance_id}_ex_agg")
    group_col = None
    if category_cols:
        group_choice = st.selectbox("Optionally, group by...", ["(no grouping)"] + category_cols, key=f"{instance_id}_ex_group")
        group_col = None if group_choice == "(no grouping)" else group_choice

    if st.button("▶ Run my question", key=f"{instance_id}_ex_run"):
        mask = df[filter_col] > threshold if direction == "greater than" else df[filter_col] < threshold
        filtered = df[mask]
        query_desc = f"{filter_col} {'>' if direction == 'greater than' else '<'} {threshold:.1f}, avg({agg_col})" + (f" grouped by {group_col}" if group_col else "")
        if query_desc not in state["explore_run"]:
            state["explore_run"].append(query_desc)
        state["last_result"] = {"filtered": filtered, "agg_col": agg_col, "group_col": group_col, "desc": query_desc}
        st.rerun()

    result = state.get("last_result")
    if result is not None:
        code_str = f'df[df["{filter_col}"] {">" if direction == "greater than" else "<"} {threshold:.1f}]'
        if result["group_col"]:
            code_str += f'.groupby("{result["group_col"]}")["{result["agg_col"]}"].mean()'
            st.code(code_str, language="python")
            st.dataframe(result["filtered"].groupby(result["group_col"])[result["agg_col"]].mean().reset_index(), width="stretch", hide_index=True)
        else:
            code_str = f'{code_str}["{result["agg_col"]}"].mean()'
            st.code(code_str, language="python")
            st.metric(f"Average {result['agg_col']}", f"{result['filtered'][result['agg_col']].mean():.2f}")
        st.caption(f"{len(result['filtered'])} rows matched your filter.")

    st.caption(f"Questions asked so far: {len(state['explore_run'])} of 2 needed.")
    if is_complete(instance_id):
        st.success("You've asked at least two original questions of this dataset.")


def _render_inspect(instance_id: str, state: dict[str, Any], df: pd.DataFrame) -> None:
    st.markdown("#### 🐼 Your First DataFrame")
    st.markdown(
        "You already know: **rows = observations, columns = variables.** A **DataFrame** is a "
        "table-like data structure that lets us work with rows and columns using Python."
    )
    st.code('import pandas as pd\ndf = pd.read_csv("deliveries.csv")', language="python")
    st.caption("This reads the CSV file into a DataFrame called `df`, the table you'll work with below.")

    st.divider()
    st.markdown("**Command 1**")
    _command_block(
        instance_id, state, "head", "df.head()",
        ["The first few rows", "Every row", "Just the column names"],
        lambda: st.dataframe(df.head(), width="stretch"),
    )

    st.divider()
    st.markdown("**Command 2**")
    _command_block(
        instance_id, state, "shape", "df.shape",
        [f"({len(df)}, {df.shape[1]}) — rows, columns", "Just the number of rows", "The column names"],
        lambda: (st.code(str(df.shape), language=None), st.caption(f"{df.shape[0]} observations, {df.shape[1]} columns.")),
    )

    st.divider()
    st.markdown("**Command 3**")
    _command_block(
        instance_id, state, "columns", "df.columns",
        ["The names of every variable", "The first row's values", "The number of rows"],
        lambda: st.code(str(list(df.columns)), language=None),
    )

    st.divider()
    st.markdown("**Command 4**")
    def _reveal_info():
        info_table = pd.DataFrame({"column": df.columns, "non_null_count": df.notna().sum().values, "dtype": [str(t) for t in df.dtypes]})
        st.dataframe(info_table, width="stretch", hide_index=True)
        st.caption("For each column: its name, how many non-missing values it has, and its data type.")
    _command_block(
        instance_id, state, "info", "df.info()",
        ["Column names, non-missing counts, and data types", "Only the mean of every column", "A chart"],
        _reveal_info,
    )

    if is_complete(instance_id):
        st.success("You've inspected the DataFrame with all four commands.")


def _render_query(instance_id: str, state: dict[str, Any], df: pd.DataFrame) -> None:
    st.markdown("#### ❓ Ask the Dataset a Question")

    st.markdown("**Question 1: Which deliveries took more than 60 minutes?**")
    st.code('df[df["delivery_time"] > 60]', language="python")
    if st.button("▶ Run", key=f"{instance_id}_q1"):
        state["query_run"].add("q1")
        st.rerun()
    if "q1" in state["query_run"]:
        st.dataframe(df[df["delivery_time"] > 60], width="stretch")
        st.caption("`df[condition]` keeps only the rows where the condition is True - here, delivery_time > 60.")

    st.divider()
    st.markdown("**Question 2: How many deliveries took more than 60 minutes?**")
    st.code('len(df[df["delivery_time"] > 60])', language="python")
    if st.button("▶ Run", key=f"{instance_id}_q2"):
        state["query_run"].add("q2")
        st.rerun()
    if "q2" in state["query_run"]:
        result = len(df[df["delivery_time"] > 60])
        st.code(str(result), language=None)
        st.caption(f"`len(...)` counts the rows in the filtered result - {result} deliveries matched.")

    st.divider()
    st.markdown("**Question 3: What is the average delivery time?**")
    st.code('df["delivery_time"].mean()', language="python")
    if st.button("▶ Run", key=f"{instance_id}_q3"):
        state["query_run"].add("q3")
        st.rerun()
    if "q3" in state["query_run"]:
        result = df["delivery_time"].mean()
        st.code(f"{result:.2f}", language=None)
        st.caption("You are now asking Python to perform a calculation you already learned to do by hand.")

    st.divider()
    st.markdown("**Question 4: What is the average delivery time in rainy conditions?**")
    st.code('df[df["weather"] == "Rain"]["delivery_time"].mean()', language="python")
    if st.button("▶ Run", key=f"{instance_id}_q4"):
        state["query_run"].add("q4")
        st.rerun()
    if "q4" in state["query_run"]:
        result = df[df["weather"] == "Rain"]["delivery_time"].mean()
        st.code(f"{result:.2f}", language=None)
        st.caption("Two operations happened: first **filter** to rainy rows, then **calculate** the mean of just those rows.")

    st.divider()
    st.markdown("**Question 5: Which vehicle type has the highest average delivery time?**")
    st.code('df.groupby("vehicle_type")["delivery_time"].mean()', language="python")
    if st.button("▶ Run", key=f"{instance_id}_q5"):
        state["query_run"].add("q5")
        st.rerun()
    if "q5" in state["query_run"]:
        result = df.groupby("vehicle_type")["delivery_time"].mean()
        st.dataframe(result.reset_index().rename(columns={"delivery_time": "avg_delivery_time"}), width="stretch", hide_index=True)
        st.caption("`groupby()` splits the rows into groups (one per vehicle type), then the mean is calculated separately within each group.")

    if len(state["query_run"]) < 5:
        return

    st.divider()
    st.markdown("#### 🧩 Guided Practice")
    st.caption("Pick the correct code for each question - no typing required.")

    q6 = st.radio(
        "Which code finds deliveries with order_value over 30?",
        ['df[df["order_value"] > 30]', 'df["order_value"] > 30', 'df.mean("order_value")'],
        key=f"{instance_id}_practice1",
    )
    if st.button("Check", key=f"{instance_id}_practice1_check"):
        state["practice_correct"]["p1"] = q6 == 'df[df["order_value"] > 30]'
        st.rerun()
    if "p1" in state["practice_correct"]:
        st.success("Correct!") if state["practice_correct"]["p1"] else st.error('Not quite — `df[df["order_value"] > 30]` filters the rows where the condition is true.')

    q7 = st.radio(
        "Which code finds the average order_value for each traffic level?",
        ['df.groupby("traffic")["order_value"].mean()', 'df["traffic"].mean()', 'df[df["traffic"]]'],
        key=f"{instance_id}_practice2",
    )
    if st.button("Check", key=f"{instance_id}_practice2_check"):
        state["practice_correct"]["p2"] = q7 == 'df.groupby("traffic")["order_value"].mean()'
        st.rerun()
    if "p2" in state["practice_correct"]:
        st.success("Correct!") if state["practice_correct"]["p2"] else st.error('Not quite — grouping by traffic, then taking the mean of order_value within each group, is `df.groupby("traffic")["order_value"].mean()`.')

    if is_complete(instance_id):
        st.success("You've built and used filters and a grouped summary.")
        guidance_panel.render_explanation(
            "Notice the pattern behind every question: filter narrows down to the rows you care "
            "about; aggregate (like mean) summarizes them into one number; groupby repeats that "
            "summary separately for each category. That's the same toolkit for almost any question "
            "you'll ever ask a dataset."
        )
