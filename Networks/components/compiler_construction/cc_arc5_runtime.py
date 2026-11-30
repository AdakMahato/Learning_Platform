"""Compiler Construction Arc 5's shared, instance-scoped run cache.

A parser trace/tree/recursive-descent run is built ONCE per (instance_id,
source, start_symbol) key and cached in session state - never rebuilt
fresh on every Streamlit rerun. This is the exact mitigation Arc 3's own
tree explorer already uses for its node-id counter (Part 12/37's hard
requirement: no learner-visible widget identity may depend on a value that
changes across reruns for the same logical state).
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components.compiler_construction import cc_arc3_syntax_model as sm3
from components.compiler_construction import cc_arc4_syntax_model as sx
from components.compiler_construction import cc_arc5_parser_model as pmod
from components.compiler_construction import cc_arc5_tree_execution as te
from components.compiler_construction import cc_arc5_recursive_descent_model as rdm


def _key(instance_id: str, source: str, start_symbol: str | None) -> str:
    return f"{instance_id}::{source}::{start_symbol or ''}"


def cached_run(instance_id: str, source: str, start_symbol: str | None = None) -> tuple[pmod.ParserTrace, tuple[Any, ...], tuple[str, ...]]:
    cache = st.session_state.setdefault("cc_arc5_run_cache", {})
    key = _key(instance_id, source, start_symbol)
    if key not in cache:
        tokens = sm3.tokenize_syntax(source)
        terms = sm3.terminals_of(tokens)
        trace = pmod.run_parser(sx.GRAMMAR, sx.TABLE, terms, tokens=tokens, start_symbol=start_symbol)
        cache[key] = (trace, tokens, terms)
    return cache[key]


def cached_tree(instance_id: str, source: str, start_symbol: str | None = None) -> te.TreeExecutionResult:
    cache = st.session_state.setdefault("cc_arc5_tree_cache", {})
    key = _key(instance_id, source, start_symbol)
    if key not in cache:
        trace, _tokens, _terms = cached_run(instance_id, source, start_symbol)
        cache[key] = te.build_tree_from_parser_trace(sx.GRAMMAR, trace, start_symbol=start_symbol)
    return cache[key]


def cached_recursive_descent(instance_id: str, source: str, start_symbol: str | None = None) -> rdm.RecursiveDescentTrace:
    cache = st.session_state.setdefault("cc_arc5_rd_cache", {})
    key = _key(instance_id, source, start_symbol)
    if key not in cache:
        _trace, _tokens, terms = cached_run(instance_id, source, start_symbol)
        cache[key] = rdm.run_recursive_descent(sx.GRAMMAR, sx.TABLE, terms, start_symbol=start_symbol)
    return cache[key]
