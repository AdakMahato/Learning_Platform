"""Race Condition Lab: the Arc 12 engine for Experience 12.3.

    race_prediction         - counter=0, both cores do counter+1. Will
                            it always finish at 2?
    micro_operations_reveal - READ/ADD/WRITE, connecting to Arc 3/4.
    interleaving_lab        - the CENTERPIECE: the learner picks, one
                            step at a time, which core executes next -
                            using step_interleaving directly, so the bad
                            final value is a genuine consequence of
                            their own choices, never scripted.
    safe_interleaving_demo  - run one core fully, then the other -> 2.
    race_definition         - the formal definition, given only AFTER
                            the learner has already produced the bug.
    generalize_example      - A=10; core0 A=A+5; core1 A=A-3. Learner
                            builds at least two different interleavings.
    interleaving_count_numerical - C(6,3) = 20, via count_interleavings.
    race_vs_parallel_distinction - parallel execution != a race.
    free_explore            - Sandbox: Race / Interleaving Lab.

    Arc 12 experience 12.3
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
    create_increment_program, create_program, step_interleaving, count_interleavings,
)

_NAMESPACE = "racelab"


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "interleaving_lab")
    renderer = {
        "race_prediction": _render_race_prediction,
        "micro_operations_reveal": _render_micro_ops,
        "interleaving_lab": _render_interleaving_lab,
        "safe_interleaving_demo": _render_safe_demo,
        "race_definition": _render_race_definition,
        "generalize_example": _render_generalize,
        "interleaving_count_numerical": _render_count_numerical,
        "race_vs_parallel_distinction": _render_distinction,
        "free_explore": _render_free_explore,
    }.get(mode)
    if renderer is None:
        st.error(f"Unknown race_condition_lab mode: '{mode}'")
        return
    renderer(instance_id, config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def _render_race_prediction(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### ❓ Will It Always Finish at 2?")
    key = f"{_NAMESPACE}_{instance_id}_predict"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Shared `counter = 0`. Core 0 runs `counter = counter + 1`. Core 1 runs `counter = counter + 1`. "
            "Predict: will the final value always be 2?",
            why="This looks obviously true. It is not always true - you're about to find out why yourself.",
        )
    st.session_state[key] = True

    guess = st.radio("Will the final counter value always be 2?", ["Yes - two increments always give 2", "Not necessarily - it depends on something"], index=None, key=f"{key}_guess")
    if guess is not None and st.button("Reveal", key=f"{key}_reveal"):
        st.session_state[f"{key}_revealed"] = True
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()

    if st.session_state.get(f"{key}_revealed"):
        if guess.startswith("Not necessarily"):
            guidance_panel.render_success("Correct - and you're about to construct the case yourself.")
        else:
            guidance_panel.render_think_again("It is not guaranteed. Keep going - you'll build the exact schedule that breaks it.")
        guidance_panel.render_explanation("Don't take this on faith yet. The next step breaks the increment into its real underlying operations.")


def _render_micro_ops(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🔬 `counter = counter + 1` Is Not One Operation")
    key = f"{_NAMESPACE}_{instance_id}_micro"
    if key not in st.session_state:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    st.session_state[key] = True

    st.markdown("Recall from Arc 3/4: a high-level statement decomposes into real datapath steps.")
    c1, c2 = st.columns(2)
    with c1:
        st.markdown("**Core 0**")
        st.code("READ counter\nADD 1\nWRITE counter", language=None)
    with c2:
        st.markdown("**Core 1**")
        st.code("READ counter\nADD 1\nWRITE counter", language=None)
    guidance_panel.render_explanation(
        "Each core's single line of code is actually three separate steps. Nothing says these six steps, across two "
        "cores, have to happen in the order you'd assume - and that gap is exactly where the bug lives."
    )


def _render_interleaving_lab(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🎛️ Build the Schedule Yourself")
    key = f"{_NAMESPACE}_{instance_id}_lab"
    if f"{key}_prog" not in st.session_state:
        st.session_state[f"{key}_prog"] = create_increment_program(num_cores=2, initial_value=0)

    prog = st.session_state[f"{key}_prog"]
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Choose which core executes its NEXT operation, one step at a time. Try to make the final counter value "
            "come out WRONG (not 2).",
            why="Every click here calls the real interleaving engine - the final value is a genuine consequence of your choices.",
        )
    st.session_state[key] = True

    c0, c1 = prog["cores"][0], prog["cores"][1]
    st.markdown(f"**Core 0** - next op: `{c0['ops'][c0['pc']] if c0['pc'] < 3 else 'done'}` (reg={c0['reg']})")
    st.markdown(f"**Core 1** - next op: `{c1['ops'][c1['pc']] if c1['pc'] < 3 else 'done'}` (reg={c1['reg']})")
    st.markdown(f"**Shared counter:** `{prog['shared']['counter']}`")

    col0, col1 = st.columns(2)
    with col0:
        if c0["pc"] < 3 and st.button("Run Core 0's next op", key=f"{key}_c0"):
            step_interleaving(prog, 0)
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.rerun()
    with col1:
        if c1["pc"] < 3 and st.button("Run Core 1's next op", key=f"{key}_c1"):
            step_interleaving(prog, 1)
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.rerun()

    if prog["history"]:
        st.code("\n".join(f"{h['core']}: {h['op']} -> reg={h['reg_after']}, counter={h['shared_after']['counter']}" for h in prog["history"]), language=None)

    if c0["pc"] == 3 and c1["pc"] == 3:
        final = prog["shared"]["counter"]
        if final == 1:
            st.error(f"⚠️ Final counter = {final}. You just built a real race condition - one increment was silently lost.")
        elif final == 2:
            st.success(f"✅ Final counter = {final}. This particular schedule happened to give the right answer.")
        else:
            st.info(f"Final counter = {final}.")
        if st.button("Try a different schedule", key=f"{key}_restart"):
            st.session_state[f"{key}_prog"] = create_increment_program(num_cores=2, initial_value=0)
            st.rerun()
        st.caption("Try to get BOTH a wrong (1) and a right (2) result before moving on.")


def _render_safe_demo(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### ✅ A Safe Interleaving")
    key = f"{_NAMESPACE}_{instance_id}_safe"
    if f"{key}_prog" not in st.session_state:
        st.session_state[f"{key}_prog"] = create_increment_program(num_cores=2, initial_value=0)
    prog = st.session_state[f"{key}_prog"]

    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Run Core 0's three operations completely, then Core 1's three operations completely - no interleaving "
            "between them at all.",
            why="Comparing this against the broken schedule you just built is the point.",
        )
    st.session_state[key] = True

    remaining = sum(3 - c["pc"] for c in prog["cores"].values())
    if remaining > 0:
        next_core = 0 if prog["cores"][0]["pc"] < 3 else 1
        if st.button(f"Run Core {next_core}'s next op", key=f"{key}_step"):
            step_interleaving(prog, next_core)
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.rerun()
        st.code("\n".join(f"{h['core']}: {h['op']} -> counter={h['shared_after']['counter']}" for h in prog["history"]), language=None)
    else:
        st.success(f"✅ Final counter = {prog['shared']['counter']}.")
        guidance_panel.render_explanation(
            "The machine was not 'wrong' in either case - not here, and not in the broken schedule you built earlier. "
            "The program's correctness depended on an execution ordering that it never controlled."
        )


def _render_race_definition(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 📖 Now, the Definition")
    key = f"{_NAMESPACE}_{instance_id}_def"
    if key not in st.session_state:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    st.session_state[key] = True

    st.markdown(
        "**Race condition** - concurrent execution accesses shared state, and the final behavior depends on the "
        "relative ordering/interleaving of those operations."
    )
    st.caption(
        "Notice what's absent from that definition: CPU speed. Nothing about the schedule you built depended on "
        "how fast either core was - it depended entirely on the ORDER of READ/ADD/WRITE steps. A race condition is "
        "caused by uncontrolled interleaving, not by 'fast CPUs' - the exact same bug would occur on arbitrarily "
        "slow cores if the ordering were the same."
    )
    guidance_panel.render_explanation(
        "You already produced this exact phenomenon yourself two steps ago - this definition is naming something "
        "you've already seen happen, not introducing something new."
    )


def _render_generalize(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🔁 Generalize: A = A + 5 and A = A - 3")
    key = f"{_NAMESPACE}_{instance_id}_gen"
    if f"{key}_prog" not in st.session_state:
        st.session_state[f"{key}_prog"] = create_program(
            {0: [("READ", "A"), ("ADD", 5), ("WRITE", "A")], 1: [("READ", "A"), ("ADD", -3), ("WRITE", "A")]},
            {"A": 10},
        )
        st.session_state[f"{key}_results"] = []
    prog = st.session_state[f"{key}_prog"]

    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "A = 10. Core 0 computes A = A + 5. Core 1 computes A = A - 3. Build at least TWO different schedules "
            "and compare the final values of A.",
            why="A race condition isn't unique to a shared counter - any read-modify-write on shared state has this shape.",
        )
    st.session_state[key] = True

    c0, c1 = prog["cores"][0], prog["cores"][1]
    st.markdown(f"**Core 0** (A=A+5) - next: `{c0['ops'][c0['pc']] if c0['pc'] < 3 else 'done'}` · **Core 1** (A=A-3) - next: `{c1['ops'][c1['pc']] if c1['pc'] < 3 else 'done'}`")
    st.markdown(f"**Shared A:** `{prog['shared']['A']}`")

    col0, col1 = st.columns(2)
    with col0:
        if c0["pc"] < 3 and st.button("Run Core 0's next op", key=f"{key}_c0"):
            step_interleaving(prog, 0)
            st.rerun()
    with col1:
        if c1["pc"] < 3 and st.button("Run Core 1's next op", key=f"{key}_c1"):
            step_interleaving(prog, 1)
            st.rerun()

    if c0["pc"] == 3 and c1["pc"] == 3:
        final = prog["shared"]["A"]
        if final not in st.session_state[f"{key}_results"]:
            st.session_state[f"{key}_results"].append(final)
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.success(f"This schedule finished with A = {final}.")
        if st.button("Try another schedule", key=f"{key}_restart"):
            st.session_state[f"{key}_prog"] = create_program(
                {0: [("READ", "A"), ("ADD", 5), ("WRITE", "A")], 1: [("READ", "A"), ("ADD", -3), ("WRITE", "A")]},
                {"A": 10},
            )
            st.rerun()

    results = st.session_state[f"{key}_results"]
    if results:
        st.markdown(f"**Distinct final values you've produced so far:** {sorted(set(results))}")
        if len(set(results)) >= 2:
            guidance_panel.render_explanation(
                "Different schedules genuinely produce different final values for the SAME two operations - the "
                "model isn't choosing an outcome, YOUR chosen ordering is."
            )


def _render_count_numerical(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🧮 How Many Different Schedules Even Exist?")
    key = f"{_NAMESPACE}_{instance_id}_count"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Two cores, each with a 3-step program (READ, ADD, WRITE), interleaved in every order that preserves "
            "each core's own internal order. Predict how many distinct valid schedules exist.",
            why="This turns 'many possible orderings' into a precise, countable number.",
        )
    st.session_state[key] = True

    guess = st.number_input("Predict the number of valid interleavings:", min_value=0, step=1, key=f"{key}_guess")
    if st.button("Reveal", key=f"{key}_reveal"):
        st.session_state[f"{key}_revealed"] = True
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()

    if st.session_state.get(f"{key}_revealed"):
        n = count_interleavings([3, 3])
        st.code(f"C(6,3) = 6! / (3! x 3!) = {n}", language=None)
        if int(guess) == n:
            guidance_panel.render_success(f"Correct: {n} distinct valid interleavings.")
        else:
            guidance_panel.render_think_again(f"You predicted {int(guess)}; there are {n}.")
        guidance_panel.render_explanation(
            "Choosing 3 of the 6 total slots for Core 0's steps (the rest go to Core 1, in order) gives C(6,3)=20 - "
            "a finite, countable bridge from 'abstract concurrency' to 'a concrete set of execution orderings.'"
        )


def _render_distinction(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### ❗ Parallel Execution Is Not Itself a Race")
    key = f"{_NAMESPACE}_{instance_id}_dist"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Predict: does two cores executing at the same time automatically mean a race condition exists?",
            why="This is one of the most common conflations in this material.",
        )
    st.session_state[key] = True

    guess = st.radio(
        "Does simultaneous execution automatically mean a race?",
        ["Yes - two cores running at once is exactly what a race condition means", "No - a race specifically requires unsafe, uncontrolled shared-state interaction; independent parallel work has no race at all"],
        index=None, key=f"{key}_guess",
    )
    if guess is not None and st.button("Reveal", key=f"{key}_reveal"):
        st.session_state[f"{key}_revealed"] = True
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()

    if st.session_state.get(f"{key}_revealed"):
        if guess.startswith("No"):
            guidance_panel.render_success("Correct.")
        else:
            guidance_panel.render_think_again("Two cores computing entirely independent results in parallel have no shared state to race over - no race exists.")
        guidance_panel.render_explanation(
            "Experience 12.1's Task A / Task B running on separate cores was parallel execution with NO shared "
            "state - no race. This experience's counter has shared state with an uncontrolled ordering - THAT is "
            "what makes it a race, not the mere fact that two cores ran at once."
        )


def _render_free_explore(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🧪 Race / Interleaving Lab")
    st.caption("Build any schedule across up to 3 cores and a shared variable; watch the real final value.")
    key = f"{_NAMESPACE}_{instance_id}_free"
    num_cores = st.slider("Core count", 2, 3, 2, key=f"{key}_cores")
    delta = st.slider("Increment amount per core", 1, 5, 1, key=f"{key}_delta")

    if f"{key}_prog" not in st.session_state or st.session_state.get(f"{key}_cores_used") != num_cores:
        st.session_state[f"{key}_prog"] = create_increment_program(num_cores=num_cores, initial_value=0, delta=delta)
        st.session_state[f"{key}_cores_used"] = num_cores

    prog = st.session_state[f"{key}_prog"]
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)

    cols = st.columns(num_cores)
    for i, col in enumerate(cols):
        c = prog["cores"][i]
        with col:
            st.markdown(f"**Core {i}** - {c['ops'][c['pc']] if c['pc'] < len(c['ops']) else 'done'}")
            if c["pc"] < len(c["ops"]) and st.button(f"Step Core {i}", key=f"{key}_step{i}"):
                step_interleaving(prog, i)
                st.rerun()

    st.markdown(f"**Shared counter:** `{prog['shared']['counter']}`  (race-free expected = {num_cores * delta})")
    if all(c["pc"] == len(c["ops"]) for c in prog["cores"].values()):
        final = prog["shared"]["counter"]
        expected = num_cores * delta
        if final == expected:
            st.success(f"Final = {final} (matches race-free expectation of {expected}).")
        else:
            st.error(f"Final = {final} - a race caused a lost update (race-free expectation was {expected}).")
        if st.button("Reset", key=f"{key}_reset"):
            st.session_state[f"{key}_prog"] = create_increment_program(num_cores=num_cores, initial_value=0, delta=delta)
            st.rerun()
