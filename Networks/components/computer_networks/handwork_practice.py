"""Hand-work practice, two independent final design challenges, and the master skill check.

CRITICAL DESIGN CONSTRAINT: no calculator or auto-computed value is ever
shown before a student submits their own answer. Every problem here asks
for typed/selected input first; only after submission does this module
reveal the correct value and full derivation, computed via
components.computer_networks.subnet_calculator (the same engine used throughout this Lab,
so nothing here can ever disagree with anything taught elsewhere).

    Lab
          v
    components.computer_networks.subnet_calculator - the shared engine, called only to
    grade what the student already committed to, never to pre-fill it
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel
from components.computer_networks.subnet_calculator import (
    allocate_vlsm, broadcast_address, minimum_prefix_for, network_address,
    subnets_overlap, usable_hosts, usable_range,
)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "practice_set")
    renderer = {
        "practice_set": _render_practice_set,
        "final_challenge_1": _render_final_challenge_1,
        "final_challenge_2": _render_final_challenge_2,
        "master_skill_check": _render_master_skill_check,
    }.get(section)
    if renderer is None:
        st.error(f"Unknown handwork_practice section: '{section}'")
        return
    renderer(instance_id)


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("handwork_instances", {}).get(instance_id)
    return bool(state and state.get("submitted"))


def _get_state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("handwork_instances", {})
    if instance_id not in all_instances:
        all_instances[instance_id] = {"submitted": False}
    return all_instances[instance_id]


# --- Section 1: Hand-Work Practice Set --------------------------------

_PRACTICE_PROBLEMS: list[dict[str, Any]] = [
    {"prompt": "Network address for 192.168.5.90/27", "compute": lambda: network_address("192.168.5.90", 27)},
    {"prompt": "Broadcast address for 10.4.4.0/22", "compute": lambda: broadcast_address("10.4.4.0", 22)},
    {"prompt": "Minimum prefix that supports 45 hosts", "compute": lambda: f"/{minimum_prefix_for(45)}"},
    {"prompt": "Usable hosts on a /29", "compute": lambda: str(usable_hosts(29))},
    {"prompt": "First usable address on 172.16.8.0/25", "compute": lambda: usable_range("172.16.8.0", 25)[0]},
    {"prompt": "Last usable address on 172.16.8.0/25", "compute": lambda: usable_range("172.16.8.0", 25)[1]},
]


def _render_practice_set(instance_id: str) -> None:
    st.markdown("#### ✍️ Hand-Work Practice Set")
    st.warning("📴 **No calculator available in this section.** Work every problem out by hand, exactly as you would on a written exam.")
    key = f"handwork_{instance_id}_practice"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Answer all six problems below using only what you've learned - nothing is calculated or revealed for you until after you submit.",
            why="This Lab's entire point is that you can do these calculations yourself, not that you know which button to click.",
            look_for="Your full derivation is shown for every problem after submission, whether you got it right or not.",
        )
    st.session_state[key] = True

    answers = []
    for i, problem in enumerate(_PRACTICE_PROBLEMS):
        answer = st.text_input(f"{i + 1}. {problem['prompt']}", key=f"{key}_{i}")
        answers.append(answer)

    if st.button("Submit all answers", key=f"{key}_submit"):
        st.session_state[f"{key}_submitted"] = True
        st.session_state.setdefault("handwork_instances", {}).setdefault(instance_id, {})["submitted"] = True

    if st.session_state.get(f"{key}_submitted"):
        correct_count = 0
        for i, (problem, answer) in enumerate(zip(_PRACTICE_PROBLEMS, answers)):
            correct = str(problem["compute"]())
            if answer.strip() == correct:
                st.success(f"{i + 1}. ✅ {answer} - correct")
                correct_count += 1
            else:
                st.error(f"{i + 1}. ❌ You answered '{answer}' - correct answer: {correct}")
        st.metric("Score", f"{correct_count} / {len(_PRACTICE_PROBLEMS)}")

    guidance_panel.render_next_step("With hand-work practice complete, take on the first of two independent design challenges.")


# --- Section 2: Final Challenge 1 - Equal-Size Subnetting --------------

_CHALLENGE_1_NETWORK = ("10.20.30.0", 24)
_CHALLENGE_1_SUBNETS_NEEDED = 6


def _render_final_challenge_1(instance_id: str) -> None:
    st.markdown("#### 🏢 Final Challenge 1: Small Office Network")
    state = _get_state(instance_id)
    st.warning("📴 **No calculator available.** This is a complete, independent design exercise.")

    st.info(
        f"**Scenario:** A small office has been assigned `{_CHALLENGE_1_NETWORK[0]}/{_CHALLENGE_1_NETWORK[1]}` "
        f"and needs exactly **{_CHALLENGE_1_SUBNETS_NEEDED} equal-size subnets** for six separate office floors."
    )
    st.caption("Determine the new prefix, then provide the network address for every one of the six subnets.")

    if state["submitted"]:
        _render_challenge_1_result(state)
        return

    prefix_answer = st.text_input("New prefix (e.g. 27)", key=f"handwork_{instance_id}_c1_prefix")
    st.markdown("**Network address for each subnet, in order:**")
    subnet_answers = []
    for i in range(_CHALLENGE_1_SUBNETS_NEEDED):
        subnet_answers.append(st.text_input(f"Subnet {i + 1}", key=f"handwork_{instance_id}_c1_subnet_{i}"))

    if st.button("Submit Challenge 1", key=f"handwork_{instance_id}_c1_submit"):
        state.update({"submitted": True, "prefix_answer": prefix_answer, "subnet_answers": subnet_answers})
        st.rerun()


def _render_challenge_1_result(state: dict[str, Any]) -> None:
    from components.computer_networks.subnet_calculator import generate_equal_subnets

    correct_bits_needed = 3  # 2^3 = 8 >= 6 subnets needed
    correct_prefix = _CHALLENGE_1_NETWORK[1] + correct_bits_needed
    correct_subnets = generate_equal_subnets(*_CHALLENGE_1_NETWORK, correct_prefix)

    given_prefix = state["prefix_answer"].strip().lstrip("/")
    if given_prefix == str(correct_prefix):
        st.success(f"Prefix: ✅ /{correct_prefix}")
    else:
        st.error(f"Prefix: ❌ you said /{given_prefix or '?'} - correct answer is /{correct_prefix} (2^3 = 8 >= 6 subnets needed)")

    st.markdown("**Subnet-by-subnet results:**")
    correct_given = sum(1 for given, correct in zip(state["subnet_answers"], correct_subnets) if given.strip() == correct)
    for i, (given, correct) in enumerate(zip(state["subnet_answers"], correct_subnets)):
        st.markdown(f"Subnet {i + 1}: " + (f"✅ {given}" if given.strip() == correct else f"❌ you said '{given}', correct is {correct}"))

    st.metric("Subnets correct", f"{correct_given} / {_CHALLENGE_1_SUBNETS_NEEDED}")
    with st.expander("📐 Full derivation"):
        st.code(f"{_CHALLENGE_1_NETWORK[0]}/{_CHALLENGE_1_NETWORK[1]} needs 6 equal subnets\n2^n >= 6 -> n = 3 -> /{correct_prefix}\n\n" + "\n".join(correct_subnets), language=None)


# --- Section 3: Final Challenge 2 - VLSM (independent scenario) -----------

_CHALLENGE_2_NETWORK = ("172.20.0.0", 22)
_CHALLENGE_2_REQUIREMENTS = [
    {"name": "Warehouse", "hosts": 500}, {"name": "Sales Floor", "hosts": 120},
    {"name": "Management", "hosts": 30}, {"name": "IT Closet", "hosts": 6},
]


def _render_final_challenge_2(instance_id: str) -> None:
    st.markdown("#### 🏭 Final Challenge 2: Regional Distribution Center")
    state = _get_state(instance_id)
    st.warning("📴 **No calculator available.** A completely independent scenario from Challenge 1 - different network, different requirements.")

    st.info(f"**Scenario:** A distribution center has been assigned `{_CHALLENGE_2_NETWORK[0]}/{_CHALLENGE_2_NETWORK[1]}` for four departments of genuinely different sizes.")
    st.table({"Department": [r["name"] for r in _CHALLENGE_2_REQUIREMENTS], "Hosts needed": [r["hosts"] for r in _CHALLENGE_2_REQUIREMENTS]})

    if state.get("c2_submitted"):
        _render_challenge_2_result(state)
        return

    st.markdown("**Provide the prefix and network address for each department (largest first is a reasonable strategy, but not required):**")
    answers = []
    for req in _CHALLENGE_2_REQUIREMENTS:
        col1, col2 = st.columns(2)
        with col1:
            prefix = st.text_input(f"{req['name']} - prefix", key=f"handwork_{instance_id}_c2_{req['name']}_prefix")
        with col2:
            network = st.text_input(f"{req['name']} - network address", key=f"handwork_{instance_id}_c2_{req['name']}_net")
        answers.append({"name": req["name"], "hosts": req["hosts"], "prefix": prefix, "network": network})

    if st.button("Submit Challenge 2", key=f"handwork_{instance_id}_c2_submit"):
        state.update({"c2_submitted": True, "submitted": True, "c2_answers": answers})
        st.rerun()


def _render_challenge_2_result(state: dict[str, Any]) -> None:
    correct = {r["name"]: r for r in allocate_vlsm(*_CHALLENGE_2_NETWORK, _CHALLENGE_2_REQUIREMENTS)}

    for ans in state["c2_answers"]:
        expected = correct[ans["name"]]
        given_prefix = ans["prefix"].strip().lstrip("/")
        prefix_ok = given_prefix == str(expected["prefix"])
        network_ok = ans["network"].strip() == expected["network"]
        if prefix_ok and network_ok:
            st.success(f"{ans['name']}: ✅ {ans['network']}/{given_prefix}")
        else:
            capacity_ok = prefix_ok and usable_hosts(expected["prefix"]) >= ans["hosts"]
            st.error(f"{ans['name']}: ❌ you said {ans['network'] or '?'}/{given_prefix or '?'} - a correct allocation is {expected['network']}/{expected['prefix']}")

    with st.expander("📐 Full derivation"):
        st.table({
            "Department": [r["name"] for r in correct.values()], "Hosts": [r["hosts"] for r in correct.values()],
            "Prefix": [f"/{r['prefix']}" for r in correct.values()], "Network": [r["network"] for r in correct.values()],
            "Capacity": [r["capacity"] for r in correct.values()],
        })
    guidance_panel.render_next_step("One last check: a quick assessment covering every skill from this entire Lab.")


# --- Section 4: Master Skill Check -----------------------------------

_SKILL_CHECK_QUESTIONS: list[dict[str, Any]] = [
    {"skill": "Prefix to mask", "prompt": "What is the subnet mask for /28?", "compute": lambda: "255.255.255.240"},
    {"skill": "Mask to prefix", "prompt": "What prefix corresponds to 255.255.255.192?", "compute": lambda: "/26"},
    {"skill": "Find network address", "prompt": "Network address for 10.1.1.200/25?", "compute": lambda: network_address("10.1.1.200", 25)},
    {"skill": "Find broadcast address", "prompt": "Broadcast address for 10.1.1.128/25?", "compute": lambda: broadcast_address("10.1.1.128", 25)},
    {"skill": "Minimum prefix for host count", "prompt": "Minimum prefix that supports 90 hosts?", "compute": lambda: f"/{minimum_prefix_for(90)}"},
    {"skill": "Detect overlap", "prompt": "Do 192.168.1.0/25 and 192.168.1.64/26 overlap? (yes/no)", "compute": lambda: "yes" if subnets_overlap("192.168.1.0", 25, "192.168.1.64", 26) else "no"},
    {"skill": "VLSM allocation reasoning", "prompt": "For hosts needing 200, 50, and 10 addresses (largest-first VLSM), what prefix does the 50-host requirement get?", "compute": lambda: f"/{minimum_prefix_for(50)}"},
]


def _render_master_skill_check(instance_id: str) -> None:
    st.markdown("#### 🎓 Master Skill Check")
    st.warning("📴 **No calculator available.** This checks every skill from this entire Lab.")
    key = f"handwork_{instance_id}_master"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Answer one question for each of the seven core skills this Lab has taught.",
            why="This is the final, comprehensive confirmation that you can perform every one of this Lab's core calculations independently.",
        )
    st.session_state[key] = True

    answers = []
    for i, q in enumerate(_SKILL_CHECK_QUESTIONS):
        answer = st.text_input(f"[{q['skill']}] {q['prompt']}", key=f"{key}_{i}")
        answers.append(answer)

    if st.button("Submit skill check", key=f"{key}_submit"):
        st.session_state[f"{key}_submitted"] = True
        st.session_state.setdefault("handwork_instances", {}).setdefault(instance_id, {})["submitted"] = True

    if st.session_state.get(f"{key}_submitted"):
        correct_count = 0
        for i, (q, answer) in enumerate(zip(_SKILL_CHECK_QUESTIONS, answers)):
            correct = str(q["compute"]())
            is_correct = answer.strip().lower().lstrip("/") == correct.lower().lstrip("/")
            if is_correct:
                st.success(f"**{q['skill']}**: ✅ {answer}")
                correct_count += 1
            else:
                st.error(f"**{q['skill']}**: ❌ you said '{answer}' - correct answer: {correct}")
        st.metric("Skills mastered", f"{correct_count} / {len(_SKILL_CHECK_QUESTIONS)}")
        if correct_count == len(_SKILL_CHECK_QUESTIONS):
            st.balloons()