"""Arc 13's Evidence Board (MLX-13.7) - assembles the learner's OWN real
case history (from components.machine_learning._ml_arc13_data.get_case()) into
typed evidence cards, a logical-chain exercise, a real conflicting-
evidence pair, and a red-team rebuttal.

Modes via config["mode"]:
    "cards"    - auto-generated evidence cards from the real case
                 (data issues, experiments, diagnosis), each tagged by
                 type.
    "chain"    - learner orders five real case items into
                 observation -> hypothesis -> experiment -> evidence ->
                 decision, with a written justification.
    "conflict" - a real conflicting pair pulled from the case's own
                 experiment log (falls back to a guaranteed built-in
                 pair if the learner's own log doesn't contain one yet).
    "redteam"  - one opposing claim; learner must rebut it with
                 specific evidence from their own case.

Config:
    instance_id: str
    mode: one of the above
    redteam_claim: str  ("redteam" only)
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components.machine_learning._ml_arc13_data import get_case

_CARD_TYPES = ["observation", "hypothesis", "experiment", "result", "decision", "uncertainty"]
_CHAIN_STAGES = ["Observation", "Hypothesis", "Experiment", "Evidence", "Decision"]


def _state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("ml_evidence_board_lab_instances", {})
    return all_instances.setdefault(instance_id, {})


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("ml_evidence_board_lab_instances", {}).get(instance_id, {})
    mode = state.get("_mode")
    if mode == "cards":
        return bool(state.get("viewed"))
    if mode == "chain":
        return bool(state.get("submitted"))
    if mode == "conflict":
        return bool(state.get("explained"))
    if mode == "redteam":
        return bool(state.get("rebutted"))
    return False


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "cards")
    state = _state(instance_id)
    state["_mode"] = mode
    case = get_case()
    if mode == "cards":
        _render_cards(instance_id, state, case)
    elif mode == "chain":
        _render_chain(instance_id, state, case)
    elif mode == "conflict":
        _render_conflict(instance_id, state, case)
    elif mode == "redteam":
        _render_redteam(instance_id, state, config, case)
    else:
        st.error(f"Unknown ml_evidence_board_lab mode: '{mode}'")


def _build_cards(case: dict) -> list[dict]:
    cards = []
    for k, v in case.get("data_policy", {}).items():
        cards.append({"type": "decision", "title": k, "detail": v})
    for e in case.get("experiments", []):
        cards.append({"type": "experiment", "title": f"Experiment #{e['number']}: {e['method']}", "detail": e["result"]})
        cards.append({"type": "decision", "title": f"Decision on #{e['number']}", "detail": e["decision"]})
    if case.get("diagnosis", {}).get("audit_gap"):
        cards.append({"type": "result", "title": "Audit finding", "detail": case["diagnosis"]["audit_gap"]})
    if case.get("framing", {}).get("key_uncertainty"):
        cards.append({"type": "uncertainty", "title": "Key uncertainty", "detail": case["framing"]["key_uncertainty"]})
    if not cards:
        cards.append({"type": "observation", "title": "No case history yet", "detail": "Complete earlier missions to populate real evidence here."})
    return cards


def _render_cards(instance_id: str, state: dict[str, Any], case: dict) -> None:
    cards = _build_cards(case)
    cols = st.columns(3)
    for i, card in enumerate(cards):
        with cols[i % 3]:
            with st.container(border=True):
                st.markdown(f"**[{card['type'].upper()}]**")
                st.markdown(f"**{card['title']}**")
                st.caption(card["detail"])

    state["viewed"] = True
    if is_complete(instance_id):
        st.success(f"You've reviewed {len(cards)} real evidence cards drawn from your own investigation.")


def _render_chain(instance_id: str, state: dict[str, Any], case: dict) -> None:
    cards = _build_cards(case)
    st.markdown("Arrange a real chain: pick one card for each stage, in order.")
    picks = {}
    for stage in _CHAIN_STAGES:
        labels = [f"{c['title']}" for c in cards]
        picks[stage] = st.selectbox(stage, labels, key=f"{instance_id}_{stage}")

    justification = st.text_area("Why does this chain hold together as a logical argument?", key=f"{instance_id}_just", height=100)
    if st.button("Submit chain", key=f"{instance_id}_submit", disabled=not justification.strip()):
        state["submitted"] = True
        state["chain"] = picks
        st.rerun()

    if state.get("submitted"):
        st.success("Chain recorded.")
        st.table([{"stage": s, "evidence": picks[s]} for s in _CHAIN_STAGES])

    if is_complete(instance_id):
        st.success("You've constructed and justified a logical evidence chain.")


def _render_conflict(instance_id: str, state: dict[str, Any], case: dict) -> None:
    experiments = case.get("experiments", [])
    conflict_pair = None
    for e in experiments:
        if "train AUC" in e["result"] and "val AUC" in e["result"]:
            try:
                train_v = float(e["result"].split("train AUC=")[1].split(",")[0])
                val_v = float(e["result"].split("val AUC=")[1].split(",")[0].split(")")[0])
                if train_v - val_v > 0.15:
                    conflict_pair = (f"{e['method']} looked strong in training (AUC={train_v:.3f})", f"but validation AUC was only {val_v:.3f}")
                    break
            except (IndexError, ValueError):
                continue

    if conflict_pair is None:
        conflict_pair = ("A model reached 0.995 training AUC", "but only 0.72 validation AUC")

    st.markdown(f"**Favorable-looking result:** {conflict_pair[0]}")
    st.markdown(f"**Weakening result:** {conflict_pair[1]}")
    explanation = st.text_area("Explain the conflict - what does it actually tell you?", key=f"{instance_id}_explain", height=100)
    if st.button("Submit explanation", key=f"{instance_id}_submit", disabled=not explanation.strip()):
        state["explained"] = True
        st.rerun()

    if state.get("explained"):
        st.success("Recorded. (The gap between a strong training number and a weaker validation number is a classic overfitting signature, not two independent facts to average together.)")

    if is_complete(instance_id):
        st.success("You've explained a real conflicting-evidence pair from the investigation.")


_REDTEAM_CLAIMS = [
    "Random Forest had a perfectly reasonable validation score, so why not deploy it instead of worrying about which model is 'best'?",
    "The PCA representation retained most of the variance, so it must be the better representation to use.",
    "Accuracy on this dataset would look very high just by predicting 'will not cancel' every time - so accuracy alone proves the model works.",
]


def _render_redteam(instance_id: str, state: dict[str, Any], config: dict[str, Any], case: dict) -> None:
    claim = config.get("redteam_claim") or _REDTEAM_CLAIMS[0]
    st.error(f"**Opposing analyst claims:** \"{claim}\"")
    rebuttal = st.text_area("Your rebuttal, using specific evidence from your own investigation:", key=f"{instance_id}_rebuttal", height=120)
    if st.button("Submit rebuttal", key=f"{instance_id}_submit", disabled=not rebuttal.strip()):
        state["rebutted"] = True
        case["evidence"].append({"kind": "decision", "title": "Red-team rebuttal", "detail": rebuttal.strip()[:200]})
        st.rerun()

    if state.get("rebutted"):
        st.success("Rebuttal recorded in the case file.")

    if is_complete(instance_id):
        st.success("You've challenged an opposing claim with your own evidence.")
