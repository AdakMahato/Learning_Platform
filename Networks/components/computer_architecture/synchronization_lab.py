"""Synchronization Lab: the Arc 12 engine for Experience 12.4.

    critical_section_intro   - define the critical section from 12.3's
                             READ/ADD/WRITE sequence.
    naive_idea_reveal        - "just don't overlap" needs a mechanism.
    lock_model_intro         - interactive real lock: acquire/release.
    atomicity_demo           - the broken NON-atomic sequence, built
                             from real read_lock_state/write_lock_state
                             calls - a genuine double-acquisition, not a
                             description of one.
    test_and_set_intro       - atomic_test_and_set as ONE call.
    compare_and_swap_intro   - conceptual CAS.
    race_repair_trace        - lock-protected increment -> 2, via
                             simulate_synchronized_update.
    busy_waiting_callback    - a spinning lock is Arc 11's busy-waiting.
    lock_contention_lab      - core count / critical-section duration up
                             -> waiting increases, useful work drops.
    synchronization_numerical - 300/500 = 60% waiting.
    atomic_not_fast_misconception - atomic != fast.
    free_explore             - Sandbox: Synchronization Lab.

    Arc 12 experience 12.4
          v
    components.computer_architecture.multicore_model
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel, interaction_tracking
from components.computer_architecture.multicore_model import (
    new_lock, acquire_lock, release_lock, atomic_test_and_set, compare_and_swap,
    read_lock_state, write_lock_state, create_increment_program, simulate_synchronized_update,
)

_NAMESPACE = "synclab"


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "lock_model_intro")
    renderer = {
        "critical_section_intro": _render_critical_section,
        "naive_idea_reveal": _render_naive_idea,
        "lock_model_intro": _render_lock_model,
        "atomicity_demo": _render_atomicity_demo,
        "test_and_set_intro": _render_tas_intro,
        "compare_and_swap_intro": _render_cas_intro,
        "race_repair_trace": _render_race_repair,
        "busy_waiting_callback": _render_busy_waiting_callback,
        "lock_contention_lab": _render_contention_lab,
        "synchronization_numerical": _render_sync_numerical,
        "atomic_not_fast_misconception": _render_atomic_not_fast,
        "free_explore": _render_free_explore,
    }.get(mode)
    if renderer is None:
        st.error(f"Unknown synchronization_lab mode: '{mode}'")
        return
    renderer(instance_id, config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def _render_critical_section(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🔒 The Critical Section")
    key = f"{_NAMESPACE}_{instance_id}_cs"
    if key not in st.session_state:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    st.session_state[key] = True
    st.code("READ counter\nADD 1\nWRITE counter", language=None)
    st.markdown("**Critical section** - the part of concurrent execution that accesses shared state and must satisfy a correctness constraint.")
    guidance_panel.render_explanation("This is exactly the three-step sequence that broke in the previous experience - now it has a name.")


def _render_naive_idea(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🤔 What If We Just Told Them Not to Overlap?")
    key = f"{_NAMESPACE}_{instance_id}_naive"
    if key not in st.session_state:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    st.session_state[key] = True
    st.markdown("Simply agreeing 'don't overlap' isn't a mechanism - nothing enforces it. Hardware/software synchronization needs a real mechanism that GUARANTEES mutual exclusion.")
    st.markdown("**Mutual exclusion** - at most one execution stream may be in the critical section at a time.")
    guidance_panel.render_explanation("The mechanism that provides this guarantee is the **lock**.")


def _render_lock_model(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🔐 A Real Lock")
    key = f"{_NAMESPACE}_{instance_id}_lock"
    if f"{key}_lock" not in st.session_state:
        st.session_state[f"{key}_lock"] = new_lock()
    lock = st.session_state[f"{key}_lock"]

    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Acquire the lock as Core 0, then try to acquire it as Core 1 while Core 0 still holds it.",
            why="These buttons call the real lock model - what you see is the model's actual state, not a description.",
        )
    st.session_state[key] = True

    st.markdown(f"**Lock state:** `held={lock['held']}` · `owner={lock['owner']}`")
    c0, c1 = st.columns(2)
    with c0:
        if st.button("Core 0: acquire", key=f"{key}_acq0"):
            got = acquire_lock(lock, 0)
            st.session_state[f"{key}_last"] = f"Core 0 acquire -> {'SUCCESS' if got else 'BLOCKED'}"
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.rerun()
        if st.button("Core 0: release", key=f"{key}_rel0"):
            try:
                release_lock(lock, 0)
                st.session_state[f"{key}_last"] = "Core 0 release -> OK"
            except ValueError as e:
                st.session_state[f"{key}_last"] = f"Core 0 release -> ERROR: {e}"
            st.rerun()
    with c1:
        if st.button("Core 1: acquire", key=f"{key}_acq1"):
            got = acquire_lock(lock, 1)
            st.session_state[f"{key}_last"] = f"Core 1 acquire -> {'SUCCESS' if got else 'BLOCKED'}"
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.rerun()
        if st.button("Core 1: release", key=f"{key}_rel1"):
            try:
                release_lock(lock, 1)
                st.session_state[f"{key}_last"] = "Core 1 release -> OK"
            except ValueError as e:
                st.session_state[f"{key}_last"] = f"Core 1 release -> ERROR: {e}"
            st.rerun()

    if st.session_state.get(f"{key}_last"):
        st.code(st.session_state[f"{key}_last"], language=None)
    guidance_panel.render_explanation("Notice: Core 1's acquire attempt while Core 0 holds the lock is genuinely BLOCKED by real state, not merely described as blocked.")


def _render_atomicity_demo(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### ⚠️ Why the Acquisition Itself Must Be Atomic")
    key = f"{_NAMESPACE}_{instance_id}_atomic"
    if f"{key}_lock" not in st.session_state:
        st.session_state[f"{key}_lock"] = new_lock()
        st.session_state[f"{key}_step"] = 0
    lock = st.session_state[f"{key}_lock"]
    step = st.session_state[f"{key}_step"]

    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "What if acquiring the lock were two SEPARATE steps - a read, then a write - instead of one indivisible "
            "operation? Step through what happens when both cores' reads happen before either core's write.",
            why="This is the actual mechanism by which a broken, non-atomic lock produces two owners - not just a warning about it.",
        )
    st.session_state[key] = True

    steps = [
        ("Core 0 reads lock state", lambda: read_lock_state(lock)),
        ("Core 1 reads lock state (before Core 0 writes!)", lambda: read_lock_state(lock)),
        ("Core 0 writes: claims ownership", lambda: write_lock_state(lock, 0)),
        ("Core 1 writes: claims ownership", lambda: write_lock_state(lock, 1)),
    ]
    st.code("\n".join(f"{'-> ' if i == step else '   '}{i+1}. {label}" for i, (label, _) in enumerate(steps)), language=None)

    if step < len(steps):
        if st.button(f"Run step {step + 1}: {steps[step][0]}", key=f"{key}_go"):
            result = steps[step][1]()
            log = st.session_state.get(f"{key}_log", [])
            log.append(f"{steps[step][0]} -> {result if result is not None else lock}")
            st.session_state[f"{key}_log"] = log
            st.session_state[f"{key}_step"] += 1
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.rerun()
    for line in st.session_state.get(f"{key}_log", []):
        st.markdown(f"- {line}")

    if step == len(steps):
        st.error(f"Both cores read 'free' before either wrote. Final lock owner is `{lock['owner']}`, but BOTH cores believed they had acquired it - a genuine double-acquisition.")
        guidance_panel.render_explanation(
            "This is the atomicity gap: two separate function calls (read, then write) leave a window where another "
            "core can act between them. `atomic_test_and_set` closes that window by combining both into ONE call."
        )
        if st.button("Reset", key=f"{key}_reset"):
            st.session_state[f"{key}_lock"] = new_lock()
            st.session_state[f"{key}_step"] = 0
            st.session_state[f"{key}_log"] = []
            st.rerun()


def _render_tas_intro(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### ⚛️ Test-and-Set: One Atomic Call")
    key = f"{_NAMESPACE}_{instance_id}_tas"
    if f"{key}_lock" not in st.session_state:
        st.session_state[f"{key}_lock"] = new_lock()
    lock = st.session_state[f"{key}_lock"]

    if key not in st.session_state:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    st.session_state[key] = True

    st.code("old = read current value\nset value = held\nreturn old   (all as ONE indivisible step)", language=None)
    c0, c1 = st.columns(2)
    with c0:
        if st.button("Core 0: atomic_test_and_set", key=f"{key}_c0"):
            got = atomic_test_and_set(lock, 0)
            st.session_state[f"{key}_last"] = f"Core 0 -> {'acquired' if got else 'already held, blocked'}"
            st.rerun()
    with c1:
        if st.button("Core 1: atomic_test_and_set", key=f"{key}_c1"):
            got = atomic_test_and_set(lock, 1)
            st.session_state[f"{key}_last"] = f"Core 1 -> {'acquired' if got else 'already held, blocked'}"
            st.rerun()
    if st.session_state.get(f"{key}_last"):
        st.code(st.session_state[f"{key}_last"] + f"\nlock = {lock}", language=None)
    guidance_panel.render_explanation("Even if both cores call this at what feels like 'the same time', the model guarantees only one can see `old=False` - there is no window for a second success.")


def _render_cas_intro(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🔁 Compare-and-Swap")
    key = f"{_NAMESPACE}_{instance_id}_cas"
    if f"{key}_cell" not in st.session_state:
        st.session_state[f"{key}_cell"] = {"value": 5}
    cell = st.session_state[f"{key}_cell"]

    if key not in st.session_state:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    st.session_state[key] = True

    st.code("if current == expected:\n    replace with new; succeed\nelse:\n    no change; fail", language=None)
    st.markdown(f"**Current value:** `{cell['value']}`")
    expected = st.number_input("Expected value:", value=5, step=1, key=f"{key}_exp")
    new_val = st.number_input("New value if it matches:", value=10, step=1, key=f"{key}_new")
    if st.button("Attempt compare-and-swap", key=f"{key}_go"):
        ok = compare_and_swap(cell, "value", expected, new_val)
        st.session_state[f"{key}_last"] = "SUCCESS - value replaced" if ok else "FAILED - current value did not match 'expected'"
        st.rerun()
    if st.session_state.get(f"{key}_last"):
        st.code(st.session_state[f"{key}_last"], language=None)
    guidance_panel.render_explanation("Compare-and-swap is a second common atomic primitive: it only makes the change if nothing else changed the value first.")


def _render_race_repair(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### ✅ The Race, Repaired")
    key = f"{_NAMESPACE}_{instance_id}_repair"
    if f"{key}_prog" not in st.session_state:
        st.session_state[f"{key}_prog"] = create_increment_program(num_cores=2, initial_value=0)
        st.session_state[f"{key}_lock"] = new_lock()
        st.session_state[f"{key}_schedule"] = [
            (0, "acquire"), (0, "step"), (0, "step"), (0, "step"), (0, "release"),
            (1, "acquire"), (1, "step"), (1, "step"), (1, "step"), (1, "release"),
        ]

    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Run the SAME counter program from before, but every increment is now wrapped in acquire-lock / "
            "increment / release-lock.",
            why="This traces the exact repair mechanism against real lock and interleaving state.",
        )
    st.session_state[key] = True

    if st.button("Run synchronized schedule", key=f"{key}_run"):
        result = simulate_synchronized_update(
            st.session_state[f"{key}_prog"], st.session_state[f"{key}_lock"], st.session_state[f"{key}_schedule"]
        )
        st.session_state[f"{key}_result"] = result
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()

    if st.session_state.get(f"{key}_result"):
        result = st.session_state[f"{key}_result"]
        st.code(f"final counter = {result['final_shared']['counter']}\nmutual-exclusion violations = {result['violations']}", language=None)
        guidance_panel.render_success(f"Final = {result['final_shared']['counter']}, with zero mutual-exclusion violations.")
        guidance_panel.render_explanation("The lock forces Core 1 to wait until Core 0 fully finishes its critical section - the same three steps as before, now with a guaranteed non-overlapping order.")


def _render_busy_waiting_callback(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🔄 A Spinning Lock Is Still Busy-Waiting")
    key = f"{_NAMESPACE}_{instance_id}_spin"
    if key not in st.session_state:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    st.session_state[key] = True
    st.code("while lock.held:\n    pass  # keep checking\nacquire()", language=None)
    guidance_panel.render_explanation(
        "A core repeatedly checking 'is the lock free yet?' is executing real instructions the whole time it "
        "waits - this is the exact busy-waiting concept from Arc 11's polling, now applied to a lock instead of a device."
    )


def _render_contention_lab(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 📈 Lock Contention")
    key = f"{_NAMESPACE}_{instance_id}_contention"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Increase core count and critical-section duration below, and watch what happens to waiting time.",
            why="More cores competing for the same lock, or longer critical sections, both increase contention.",
        )
    st.session_state[key] = True

    cores = st.slider("Core count competing for the lock", 2, 16, 4, key=f"{key}_cores")
    cs_duration = st.slider("Critical-section duration (ns)", 50, 1000, 200, key=f"{key}_cs")
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)

    total_wait = (cores - 1) * cs_duration
    st.code(f"cores = {cores}\ncritical-section duration = {cs_duration} ns\napproximate worst-case wait for the last core = {total_wait} ns", language=None)
    st.progress(min(1.0, total_wait / 5000))
    guidance_panel.render_explanation("As core count or critical-section duration grows, the queue of waiting cores grows too - useful parallel work shrinks relative to time spent waiting.")


def _render_sync_numerical(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🧮 What Fraction of Time Is Spent Waiting?")
    key = f"{_NAMESPACE}_{instance_id}_num"
    cs_time = config.get("critical_section_ns", 200)
    wait_time = config.get("average_wait_ns", 300)

    if key not in st.session_state:
        guidance_panel.render_task_intro(
            f"A simplified critical-section/wait period: {cs_time} ns doing real work, {wait_time} ns waiting. "
            "Predict what fraction of the total is spent waiting.",
            why="This is a controlled, simplified metric - not a universal formula for every system.",
        )
    st.session_state[key] = True

    guess = st.number_input("Predict the waiting fraction (%):", min_value=0.0, max_value=100.0, step=1.0, key=f"{key}_guess")
    if st.button("Reveal", key=f"{key}_reveal"):
        st.session_state[f"{key}_revealed"] = True
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()

    if st.session_state.get(f"{key}_revealed"):
        total = cs_time + wait_time
        frac = wait_time / total
        st.code(f"waiting fraction = {wait_time} / {total} = {frac:.2f} = {frac*100:.0f}%", language=None)
        if abs(guess - frac * 100) < 1:
            guidance_panel.render_success(f"Correct: {frac*100:.0f}%.")
        else:
            guidance_panel.render_think_again(f"You predicted {guess}%; it's {frac*100:.0f}%.")
        guidance_panel.render_explanation("High waiting means synchronization is limiting useful parallel progress IN THIS simplified model - don't over-generalize this toy metric to every real system.")


def _render_atomic_not_fast(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### ❗ Atomic ≠ Fast")
    key = f"{_NAMESPACE}_{instance_id}_notfast"
    if key not in st.session_state:
        guidance_panel.render_task_intro("Predict: does 'atomic' mean an operation is fast?", why="This word gets misread constantly.")
    st.session_state[key] = True

    guess = st.radio("Does atomic mean fast?", ["Yes - atomic operations are always low-latency", "No - atomic means indivisible/uninterruptible under the model, not necessarily quick"], index=None, key=f"{key}_guess")
    if guess is not None and st.button("Reveal", key=f"{key}_reveal"):
        st.session_state[f"{key}_revealed"] = True
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()

    if st.session_state.get(f"{key}_revealed"):
        if guess.startswith("No"):
            guidance_panel.render_success("Correct.")
        else:
            guidance_panel.render_think_again("Atomic means other processors cannot observe the operation as an invalid partial/interleaved state - it says nothing about speed.")
        guidance_panel.render_explanation("A lock-protected critical section can be atomic in this sense and still be slow if many cores contend for it - correctness and speed are separate properties.")


def _render_free_explore(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🧪 Synchronization Lab")
    st.caption("Toggle atomic vs. non-atomic acquisition, core count, and critical-section length; watch correctness and waiting.")
    key = f"{_NAMESPACE}_{instance_id}_free"

    atomic = st.checkbox("Atomic acquisition", value=True, key=f"{key}_atomic")
    cores = st.slider("Core count", 2, 8, 2, key=f"{key}_cores")
    cs_length = st.slider("Critical-section length (ns)", 50, 500, 200, key=f"{key}_cslen")
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)

    lock = new_lock()
    if atomic:
        results = [acquire_lock(lock, i) for i in range(cores)]
        acquired_count = sum(results)
        st.code(f"atomic acquire attempts by {cores} cores -> {acquired_count} succeeded (exactly 1 expected)", language=None)
        if acquired_count == 1:
            st.success("Correct mutual exclusion: exactly one owner.")
    else:
        reads = [read_lock_state(lock) for _ in range(cores)]
        for i in range(cores):
            write_lock_state(lock, i)
        st.code(f"non-atomic: all {cores} cores read 'free'={all(r is False for r in reads)} before any write\nfinal owner = {lock['owner']} (but ALL {cores} cores believed they acquired)", language=None)
        st.error(f"Mutual exclusion violated: all {cores} cores proceeded believing they held the lock.")

    approx_wait = (cores - 1) * cs_length
    st.markdown(f"Approximate worst-case wait for the last core: **{approx_wait} ns**")
