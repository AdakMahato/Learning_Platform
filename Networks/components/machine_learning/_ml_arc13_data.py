"""Shared, deterministic PulseMart dataset generator for Arc 13 (The ML
Incident Room). Private module (leading underscore, not registered in
the visualization registry) - mirrors components/_ml_arc4_data.py's
role, but generates a full DataFrame (1200 rows) rather than plain
lists, since Arc 13's capstone scale needs a real dataset rather than a
handful of embeddable points.

PulseMart is a fictional subscription e-commerce company. The target,
cancellation_indicator, is driven by a real (if noisy) latent linear
combination of satisfaction, support contacts, recency, spend, and
subscription tier - genuinely learnable, not random, but not perfectly
separable either.

post_service_resolution_score is the arc's subtle leakage trap: it is
only populated for customers who had a support case, and its value/date
are recorded AT OR AFTER the customer's most recent support resolution
- for customers who cancelled, that resolution event is very often
their final interaction at or after the cancellation itself. It is
never named "leakage" or "outcome" and looks like a legitimately useful
customer-health signal.

Everything here is generated once per session via st.cache_data with a
fixed seed (13), so results are reproducible across reruns and across
every Arc 13 component that imports it.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import streamlit as st

FEATURE_NAMES_SAFE = [
    "monthly_spend", "order_count", "average_order_value", "support_contacts",
    "campaign_exposure", "days_since_last_order", "satisfaction_score",
    "region", "device_type", "subscription_tier",
]
NUMERIC_SAFE = [
    "monthly_spend", "order_count", "average_order_value", "support_contacts",
    "campaign_exposure", "days_since_last_order", "satisfaction_score",
]
CATEGORICAL = ["region", "device_type", "subscription_tier"]
SUSPICIOUS_FIELD = "post_service_resolution_score"
REDUNDANT_PAIR = ("monthly_spend", "spend_last_30_days")
TARGET = "cancellation_indicator"


@st.cache_data
def generate_pulsemart(seed: int = 13, n: int = 1200) -> pd.DataFrame:
    rng = np.random.RandomState(seed)

    customer_id = [f"PM-{i:05d}" for i in range(1, n + 1)]
    signup_days_ago = rng.uniform(30, 1000, n)
    signup_date = pd.Timestamp("2026-08-01") - pd.to_timedelta(signup_days_ago, unit="D")

    region_clean = rng.choice(["East", "West", "North", "South"], n, p=[0.3, 0.3, 0.2, 0.2])
    region = region_clean.copy()
    messy_idx = rng.choice(n, size=int(0.15 * n), replace=False)
    for i in messy_idx:
        region[i] = rng.choice([region[i].upper(), region[i].lower()])

    device_type = rng.choice(["Mobile", "Desktop", "Tablet"], n, p=[0.55, 0.35, 0.10])
    subscription_tier = rng.choice(["Basic", "Standard", "Premium"], n, p=[0.4, 0.4, 0.2])

    tier_spend_base = np.select(
        [subscription_tier == "Basic", subscription_tier == "Standard", subscription_tier == "Premium"],
        [25, 55, 110],
    )
    monthly_spend = np.maximum(5, tier_spend_base + rng.normal(0, 15, n))
    whale_idx = rng.choice(n, size=12, replace=False)
    monthly_spend[whale_idx] *= rng.uniform(4, 7, len(whale_idx))

    order_count = rng.poisson(lam=np.clip(monthly_spend / 12, 1, None), size=n).astype(float)
    average_order_value = np.where(order_count > 0, monthly_spend / np.maximum(order_count, 1), monthly_spend)
    average_order_value = np.maximum(average_order_value + rng.normal(0, 2, n), 1)

    spend_last_30_days = np.maximum(monthly_spend * rng.uniform(0.85, 1.15, n) + rng.normal(0, 3, n), 0)

    support_contacts = rng.poisson(lam=1.2, size=n).astype(float)
    campaign_exposure = rng.poisson(lam=2.0, size=n).astype(float)
    satisfaction_score = np.clip(rng.normal(7.0, 1.8, n) - 0.3 * support_contacts, 1, 10)
    days_since_last_order = np.maximum(0, rng.exponential(scale=25, size=n) + 0.5 * support_contacts * 3)

    z = (
        -0.55 * (satisfaction_score - 7.0)
        + 0.32 * (support_contacts - 1.2)
        + 0.018 * (days_since_last_order - 25)
        - 0.012 * (monthly_spend - 50)
        + 0.35 * (subscription_tier == "Basic").astype(float)
        + rng.normal(0, 0.9, n)
    )
    prob_cancel = 1 / (1 + np.exp(-(z - 2.0)))
    cancellation_indicator = (rng.uniform(0, 1, n) < prob_cancel).astype(int)

    has_support_case = rng.uniform(0, 1, n) < np.clip(0.25 + 0.15 * support_contacts, 0, 0.9)
    last_support_contact_date = [
        signup_date[i] + pd.to_timedelta(rng.uniform(1, signup_days_ago[i]), unit="D") if has_support_case[i] else pd.NaT
        for i in range(n)
    ]
    cancellation_date = [
        pd.Timestamp("2026-08-01") - pd.to_timedelta(rng.uniform(0, 60), unit="D") if cancellation_indicator[i] else pd.NaT
        for i in range(n)
    ]

    resolution_recorded_date = [pd.NaT] * n
    post_service_resolution_score = np.full(n, np.nan)
    for i in range(n):
        if has_support_case[i]:
            if cancellation_indicator[i] == 1:
                post_service_resolution_score[i] = np.clip(rng.normal(2.5, 1.3), 0, 10)
                base_date = cancellation_date[i] if pd.notna(cancellation_date[i]) else pd.Timestamp("2026-08-01")
                resolution_recorded_date[i] = base_date + pd.to_timedelta(rng.uniform(-3, 10), unit="D")
            else:
                post_service_resolution_score[i] = np.clip(rng.normal(7.5, 1.5), 0, 10)
                resolution_recorded_date[i] = last_support_contact_date[i] + pd.to_timedelta(rng.uniform(0, 5), unit="D")

    df = pd.DataFrame({
        "customer_id": customer_id,
        "signup_date": signup_date,
        "region": region,
        "device_type": device_type,
        "subscription_tier": subscription_tier,
        "monthly_spend": np.round(monthly_spend, 2),
        "spend_last_30_days": np.round(spend_last_30_days, 2),
        "order_count": order_count,
        "average_order_value": np.round(average_order_value, 2),
        "support_contacts": support_contacts,
        "campaign_exposure": campaign_exposure,
        "days_since_last_order": np.round(days_since_last_order, 1),
        "satisfaction_score": np.round(satisfaction_score, 2),
        "last_support_contact_date": last_support_contact_date,
        "resolution_recorded_date": resolution_recorded_date,
        "post_service_resolution_score": np.round(post_service_resolution_score, 2),
        "cancellation_date": cancellation_date,
        "cancellation_indicator": cancellation_indicator,
    })

    for col, frac in [("satisfaction_score", 0.05), ("support_contacts", 0.03)]:
        idx = rng.choice(n, size=int(frac * n), replace=False)
        df.loc[idx, col] = np.nan

    return df


def get_case() -> dict:
    """The single persistent case-state dict shared by every Arc 13
    component across all eight missions in this session. Session-state
    only (never a module-level dict), so it resets per browser session
    exactly like every other piece of learner progress.
    """
    return st.session_state.setdefault("arc13_case", {
        "budget_total": 20,
        "budget_spent": 0,
        "budget_log": [],
        "framing": {},
        "data_policy": {},
        "toolkit": {},
        "experiments": [],
        "models": {},
        "diagnosis": {},
        "interventions": [],
        "evidence": [],
        "hearing": {},
        "final": {},
    })


def spend_budget(case: dict, amount: int, reason: str) -> bool:
    """Attempt to spend budget; returns False (and spends nothing) if
    insufficient. Always leaves enough for a sound conclusion by never
    letting total spend exceed budget_total, and every mission's
    required actions are deliberately priced within the 20-token total.
    """
    remaining = case["budget_total"] - case["budget_spent"]
    if remaining < amount:
        return False
    case["budget_spent"] += amount
    case["budget_log"].append({"reason": reason, "cost": amount})
    return True


def log_experiment(case: dict, hypothesis: str, method: str, metric: str,
                    validation: str, result: str, decision: str) -> None:
    case["experiments"].append({
        "number": len(case["experiments"]) + 1,
        "hypothesis": hypothesis, "method": method, "metric": metric,
        "validation": validation, "result": result, "decision": decision,
    })


def log_evidence(case: dict, kind: str, title: str, detail: str) -> None:
    """kind is one of observation/hypothesis/experiment/result/decision/uncertainty."""
    case["evidence"].append({"kind": kind, "title": title, "detail": detail})


@st.cache_data
def get_splits(seed: int = 13, n: int = 1200):
    """Return (train_idx, val_idx, test_idx) - fixed, stratified on the target."""
    from sklearn.model_selection import train_test_split

    df = generate_pulsemart(seed, n)
    y = df[TARGET].values
    all_idx = np.arange(len(df))
    train_idx, test_idx = train_test_split(all_idx, test_size=0.2, random_state=42, stratify=y)
    train_idx, val_idx = train_test_split(train_idx, test_size=0.25, random_state=42, stratify=y[train_idx])
    return train_idx, val_idx, test_idx
