"""Cached, deterministic engine runs for the Streamlit labs (pure; no Streamlit). Keys are hashable settings, so changing a control always gives a freshly computed
result and an unchanged one is not recomputed on every rerun."""

from __future__ import annotations

from functools import lru_cache

from components.cognitive_computing import cc4_cascade_model as M
from components.cognitive_computing import cc4_scenarios as S


@lru_cache(maxsize=8)
def dataset(dataset_id: str) -> dict:
    return S.build_dataset(dataset_id)


@lru_cache(maxsize=96)
def grow(dataset_id: str, max_units: int, patience: int, error_target: float, pool_size: int = S.POOL_DEFAULT, seed: int = S.SEED_DEFAULT, bound: float = S.BOUND_DEFAULT) -> dict:
    return M.grow(dataset(dataset_id), M.SearchConfig(pool_size=pool_size, seed=seed, bound=bound), M.GrowthConfig(max_units=max_units, patience=patience, error_target=error_target))


@lru_cache(maxsize=96)
def audition(dataset_id: str, snapshot: int, pool_size: int = S.POOL_DEFAULT, seed: int = S.SEED_DEFAULT, bound: float = S.BOUND_DEFAULT, max_units: int = 6) -> dict:
    """The pool, with the given search settings, for the model at `snapshot` of the default-settings run (so each stage has a stable, replayable active model)."""
    run = grow(dataset_id, max_units, 6, 0.0)
    return M.audition(run["snapshots"][snapshot]["model"], dataset(dataset_id), M.SearchConfig(pool_size=pool_size, seed=seed, bound=bound))
