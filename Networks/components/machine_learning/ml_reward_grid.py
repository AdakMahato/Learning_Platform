"""ML-005 "The Reward Loop": a tiny grid the learner drives a delivery
robot around, feeling the state -> action -> reward -> new state loop
directly rather than reading about it.

This teaching environment's reward function - ONE possible design among
many an RL environment could use, not a universal law of reinforcement
learning - decomposes into four independently visible parts every step:

    step_cost         _STEP_COST, always applied - moving/waiting isn't free
    progress_reward    _PROGRESS_ALPHA * (distance_before - distance_after) -
                       positive for moving closer to the goal, negative
                       for moving farther, ~0 when a move doesn't change
                       position at all (a collision)
    collision_penalty  _COLLISION_PENALTY, only when the attempted move
                       hits an obstacle or the grid edge (position doesn't
                       change, so progress_reward is 0 that step - the
                       collision penalty is what makes the step clearly
                       bad, not an accidental side effect of progress math)
    goal_reward        _GOAL_REWARD, only on the step that reaches the
                       delivery - the single largest reward available,
                       always bigger than any one step's progress reward

A round trip (move closer, then back) nets negative (twice the step
cost, since the two progress contributions cancel) - the agent is never
better off oscillating near the goal than actually finishing.

Deliberately NOT a Q-learning/Q-table implementation - the robot has no
memory of past episodes and does not "get smarter." The learner is the
one making decisions; the point is to feel the loop, not to watch an
algorithm learn it.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel

_GRID_SIZE = 4
_START = (0, 0)
_GOAL = (3, 3)
_OBSTACLES = {(2, 1), (1, 2)}

_MOVES = {"UP": (-1, 0), "DOWN": (1, 0), "LEFT": (0, -1), "RIGHT": (0, 1)}

# This teaching environment's specific reward-design constants - see the
# module docstring for the decomposition these combine into. Chosen (not
# arbitrary) so that: the goal reward comfortably exceeds any single
# step's progress contribution (max distance change per step is 1 cell);
# the collision penalty makes a collision clearly worse than even a
# move-farther step; and the step cost is small enough to never swamp
# the directional progress signal.
_STEP_COST = -0.1
_PROGRESS_ALPHA = 1.0
_COLLISION_PENALTY = -2.0
_GOAL_REWARD = 10.0


def _manhattan(a: tuple[int, int], b: tuple[int, int]) -> int:
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def _state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("ml_reward_grid_instances", {})
    if instance_id not in all_instances:
        all_instances[instance_id] = {"pos": _START, "total_reward": 0, "log": [], "done": False}
    return all_instances[instance_id]


def is_complete(instance_id: str) -> bool:
    return st.session_state.get("ml_reward_grid_instances", {}).get(instance_id, {}).get("done", False)


def _render_grid(pos: tuple[int, int]) -> None:
    for r in range(_GRID_SIZE):
        cols = st.columns(_GRID_SIZE)
        for c in range(_GRID_SIZE):
            with cols[c]:
                if (r, c) == pos:
                    symbol = "🤖"
                elif (r, c) == _GOAL:
                    symbol = "📦"
                elif (r, c) in _OBSTACLES:
                    symbol = "🧱"
                else:
                    symbol = "·"
                st.markdown(f"<div style='text-align:center; font-size:1.6rem; border:1px solid #4443; border-radius:6px; padding:4px;'>{symbol}</div>", unsafe_allow_html=True)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    state = _state(instance_id)

    st.markdown("#### 🤖 Deliver the Package")
    guidance_panel.render_task_intro(
        "Move the robot (🤖) to the delivery (📦). Avoid the walls (🧱) - and notice how the reward "
        "responds to the DIRECTION you move, not just whether you moved.",
        why="This environment's reward function is designed to give you directional feedback toward "
        "the goal - a design choice for THIS teaching environment, not a universal rule of "
        "reinforcement learning. Other RL environments can and do use very different reward functions.",
    )

    _render_grid(state["pos"])
    st.markdown(f"**Total reward so far: {state['total_reward']:+.1f}**")

    col1, col2, col3, col4 = st.columns(4)
    buttons = {
        "UP": col1.button("⬆️ UP", key=f"{instance_id}_up", disabled=state["done"], use_container_width=True),
        "DOWN": col2.button("⬇️ DOWN", key=f"{instance_id}_down", disabled=state["done"], use_container_width=True),
        "LEFT": col3.button("⬅️ LEFT", key=f"{instance_id}_left", disabled=state["done"], use_container_width=True),
        "RIGHT": col4.button("➡️ RIGHT", key=f"{instance_id}_right", disabled=state["done"], use_container_width=True),
    }
    action = next((a for a, clicked in buttons.items() if clicked), None)

    if action and not state["done"]:
        dr, dc = _MOVES[action]
        r, c = state["pos"]
        attempted = (r + dr, c + dc)
        old_pos = state["pos"]

        collided = not (0 <= attempted[0] < _GRID_SIZE and 0 <= attempted[1] < _GRID_SIZE) or attempted in _OBSTACLES
        new_pos = old_pos if collided else attempted
        reached_goal = new_pos == _GOAL

        distance_before = _manhattan(old_pos, _GOAL)
        distance_after = _manhattan(new_pos, _GOAL)
        progress_reward = _PROGRESS_ALPHA * (distance_before - distance_after)
        collision_penalty = _COLLISION_PENALTY if collided else 0.0
        goal_reward = _GOAL_REWARD if reached_goal else 0.0
        total = _STEP_COST + progress_reward + collision_penalty + goal_reward

        if reached_goal:
            state["done"] = True
        state["pos"] = new_pos
        state["total_reward"] += total
        state["log"].append({
            "state": old_pos, "action": action, "new_state": new_pos,
            "distance_before": distance_before, "distance_after": distance_after,
            "step_cost": _STEP_COST, "progress_reward": progress_reward,
            "collision_penalty": collision_penalty, "goal_reward": goal_reward,
            "total": total, "collided": collided,
        })
        st.rerun()

    if state["log"]:
        last = state["log"][-1]
        st.markdown("###### 🧮 Last move's reward, broken down")
        with st.container(border=True):
            st.markdown(f"**Action:** {last['action']}  ·  **Distance to goal:** {last['distance_before']} → {last['distance_after']}")
            st.markdown(
                f"- Progress contribution: `{last['progress_reward']:+.1f}`\n"
                f"- Step cost: `{last['step_cost']:+.1f}`\n"
                f"- Collision penalty: `{last['collision_penalty']:+.1f}`\n"
                f"- Goal reward: `{last['goal_reward']:+.1f}`\n"
                f"- **Total reward: `{last['total']:+.1f}`**"
            )
        with st.expander("📜 Full state → action → reward → new state log", expanded=state["done"]):
            for step in state["log"][-6:]:
                st.markdown(
                    f"`{step['state']}` → **{step['action']}** → reward `{step['total']:+.1f}` "
                    f"(progress `{step['progress_reward']:+.1f}`, step `{step['step_cost']:+.1f}`, "
                    f"collision `{step['collision_penalty']:+.1f}`, goal `{step['goal_reward']:+.1f}`) "
                    f"→ `{step['new_state']}`"
                )

    if state["done"]:
        st.success(f"📦 Delivered! Final reward: {state['total_reward']:+.1f}")
        guidance_panel.render_explanation(
            "Notice you weren't told the correct path in advance - you tried actions, and the "
            "reward after each one told you whether it was a good idea. That trial-and-feedback "
            "loop is what makes this reinforcement learning, unlike supervised learning where "
            "you're simply handed the correct answer for every example. This particular reward "
            "function (progress toward the goal, a small cost per step, a penalty for collisions, "
            "a bonus for arriving) is one way to design that feedback - a different environment "
            "could reward entirely different things."
        )
        if st.button("🔄 Try again", key=f"{instance_id}_reset"):
            state["pos"] = _START
            state["total_reward"] = 0
            state["log"] = []
            state["done"] = False
            st.rerun()
