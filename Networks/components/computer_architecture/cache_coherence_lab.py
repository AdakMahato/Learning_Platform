"""Cache Coherence Lab: the Arc 12 engine for Experiences 12.5 and 12.6.

Experience 12.5 - "Now Give Each CPU a Cache":
    private_cache_intro      - why give each core a private cache
                             (Arc 7 locality/latency callback).
    replicated_data_demo     - both cores read X; predict what Core 1's
                             cache holds after Core 0 writes.
    naive_write_reveal       - the real stale copy, via
                             cache_write(..., coherent=False).
    shared_memory_logical_model - shared memory is a logical model;
                             private caches genuinely replicate data.

Experience 12.6 - "The Two Caches Disagree" (coherence centerpiece):
    coherence_states_intro   - SHARED / OWNED / INVALID.
    write_scenario_prediction - can Core 0 just change its own copy?
    invalidation_reveal      - real invalidation via coherent write.
    coherence_timeline       - step-by-step trace via
                             simulate_coherence_trace - the visual is
                             driven by real model state, never a
                             hand-authored table.
    write_invalidate_vs_update - the two conceptual approaches.
    sync_vs_coherence_matching - required matching exercise.
    coherence_traffic_numerical - 1000 writes x 16 bytes = 16,000 bytes.
    false_sharing_enrichment - brief, optional.
    modern_bridge_mesi       - real-world reference, not taught in depth.
    free_explore             - Sandbox: Cache Coherence Lab.

    Arc 12 experiences 12.5 / 12.6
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
    new_cache, new_memory, cache_read, cache_write, invalidate_line, update_line,
    coherence_write, simulate_coherence_trace, compute_coherence_traffic,
)

_NAMESPACE = "coherencelab"


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "coherence_timeline")
    renderer = {
        "private_cache_intro": _render_private_cache_intro,
        "replicated_data_demo": _render_replicated_data,
        "naive_write_reveal": _render_naive_write,
        "shared_memory_logical_model": _render_logical_model,
        "coherence_states_intro": _render_states_intro,
        "write_scenario_prediction": _render_write_prediction,
        "invalidation_reveal": _render_invalidation_reveal,
        "coherence_timeline": _render_coherence_timeline,
        "write_invalidate_vs_update": _render_invalidate_vs_update,
        "sync_vs_coherence_matching": _render_matching,
        "coherence_traffic_numerical": _render_traffic_numerical,
        "false_sharing_enrichment": _render_false_sharing,
        "modern_bridge_mesi": _render_modern_bridge,
        "free_explore": _render_free_explore,
    }.get(mode)
    if renderer is None:
        st.error(f"Unknown cache_coherence_lab mode: '{mode}'")
        return
    renderer(instance_id, config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def _render_private_cache_intro(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🗃️ Why Give Each Core Its Own Cache?")
    key = f"{_NAMESPACE}_{instance_id}_pc"
    if key not in st.session_state:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    st.session_state[key] = True
    st.code("Core 0 -> Memory\n\nCore 0 -> L1\nCore 1 -> L1\n        \\-> Memory", language=None)
    st.markdown("Recall from Arc 7: locality means recently/nearby-accessed data is likely to be reused soon, and a private cache serves it at much lower latency than shared memory.")
    guidance_panel.render_explanation("Giving each core its own private cache is a direct, well-motivated performance win - which is exactly why the problem about to appear is worth the cost of solving.")


def _render_replicated_data(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🔀 Both Cores Read X. Then Core 0 Writes.")
    key = f"{_NAMESPACE}_{instance_id}_rep"
    if f"{key}_c0" not in st.session_state:
        st.session_state[f"{key}_c0"] = new_cache()
        st.session_state[f"{key}_c1"] = new_cache()
        st.session_state[f"{key}_mem"] = new_memory(0)
        cache_read(st.session_state[f"{key}_c0"], st.session_state[f"{key}_mem"])
        cache_read(st.session_state[f"{key}_c1"], st.session_state[f"{key}_mem"])

    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Memory X=0. Both Core 0 and Core 1 have read it into their own caches. Core 0 now writes X=1 to its "
            "OWN cache. Predict: what does Core 1's cache contain right after that?",
            why="This is the exact moment the private-cache win from the last step creates a new problem.",
        )
    st.session_state[key] = True

    st.code(f"Cache 0: X = {st.session_state[f'{key}_c0']['value']}\nCache 1: X = {st.session_state[f'{key}_c1']['value']}\nMemory:  X = {st.session_state[f'{key}_mem']['value']}", language=None)
    guess = st.radio("What does Core 1's cache contain after Core 0 writes X=1 (no coordination mechanism yet)?", ["X = 1 (automatically updated)", "X = 0 (still the old value)"], index=None, key=f"{key}_guess")
    if guess is not None and st.button("Core 0 writes X = 1", key=f"{key}_reveal"):
        cache_write(st.session_state[f"{key}_c0"], st.session_state[f"{key}_mem"], 1, coherent=False)
        st.session_state[f"{key}_revealed"] = True
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()

    if st.session_state.get(f"{key}_revealed"):
        c1_val = st.session_state[f"{key}_c1"]["value"]
        st.code(f"Cache 0: X = {st.session_state[f'{key}_c0']['value']}\nCache 1: X = {c1_val}\nMemory:  X = {st.session_state[f'{key}_mem']['value']}", language=None)
        if guess.startswith("X = 0"):
            guidance_panel.render_success("Correct.")
        else:
            guidance_panel.render_think_again(f"Cache 1 genuinely still holds X = {c1_val} - nothing told it the value changed.")
        guidance_panel.render_explanation("Without a coherence mechanism, Core 1's cached copy is now stale - and Core 1 has no way to know that.")


def _render_naive_write(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🚨 The Stale Copy, Visualized")
    key = f"{_NAMESPACE}_{instance_id}_naive"
    if key not in st.session_state:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    st.session_state[key] = True
    st.code(
        "CPU 0 Cache        CPU 1 Cache\n"
        "   X = 1              X = 0\n"
        "       \\               /\n"
        "        \\             /\n"
        "            Memory\n"
        "            X = 1",
        language=None,
    )
    st.markdown("**Important:** did the cores stop sharing memory just because each has a cache?")
    st.markdown("No. They still share the same logical memory system; the caches are local copies that require coordination.")
    st.markdown("**Cache coherence** - the set of mechanisms that keep cached copies of shared data consistent according to the machine's coherence rules.")
    guidance_panel.render_explanation("So what actually happens to Core 1's cached copy when Core 0 writes? That's the next experience.")


def _render_logical_model(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🧠 Shared Memory Is a Logical Model")
    key = f"{_NAMESPACE}_{instance_id}_logical"
    if key not in st.session_state:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    st.session_state[key] = True
    st.markdown(
        "A shared-memory PROGRAMMING model does not imply every cache and storage structure holds only one physical "
        "copy of the data. Private caches intentionally replicate data - shared memory is a logical abstraction that "
        "coherence has to actively maintain underneath."
    )


def _render_states_intro(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🏷️ Three Simplified Cache States")
    key = f"{_NAMESPACE}_{instance_id}_states"
    if key not in st.session_state:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    st.session_state[key] = True
    st.markdown(
        "**SHARED** - multiple cores may hold clean copies.\n\n"
        "**OWNED** - one core currently has the copy that can be written, in this simplified model.\n\n"
        "**INVALID** - the local cached copy must not be used."
    )
    guidance_panel.render_explanation("These are a teaching simplification, not a named commercial protocol yet - that reference comes later.")


def _render_write_prediction(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### ❓ Can Core 0 Just Change Its Own Copy?")
    key = f"{_NAMESPACE}_{instance_id}_wp"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Cache 0: X=0, SHARED. Cache 1: X=0, SHARED. Core 0 wants to write X=1. Predict: can it simply change "
            "its own cached copy and move on?",
            why="If it could, you'd have exactly the stale-copy problem from 12.5 all over again.",
        )
    st.session_state[key] = True
    guess = st.radio("Can Core 0 just write its own cached copy and move on?", ["Yes - it's Core 0's own cache", "No - it must first ensure other cached copies won't be read as if they were still valid"], index=None, key=f"{key}_guess")
    if guess is not None and st.button("Reveal", key=f"{key}_reveal"):
        st.session_state[f"{key}_revealed"] = True
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()
    if st.session_state.get(f"{key}_revealed"):
        if guess.startswith("No"):
            guidance_panel.render_success("Correct.")
        else:
            guidance_panel.render_think_again("A silent local write is exactly what created the stale-copy problem in 12.5 - a coherence action is required first.")
        guidance_panel.render_explanation("A coherence mechanism must act BEFORE (or as part of) the write, not after.")


def _render_invalidation_reveal(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🔨 Invalidation, For Real")
    key = f"{_NAMESPACE}_{instance_id}_inval"
    if f"{key}_c0" not in st.session_state:
        st.session_state[f"{key}_c0"] = new_cache()
        st.session_state[f"{key}_c1"] = new_cache()
        st.session_state[f"{key}_mem"] = new_memory(0)
        cache_read(st.session_state[f"{key}_c0"], st.session_state[f"{key}_mem"])
        cache_read(st.session_state[f"{key}_c1"], st.session_state[f"{key}_mem"])

    if key not in st.session_state:
        guidance_panel.render_task_intro("Trigger Core 0's coherent write and watch what happens to Cache 1's state.", why="This calls the real coherence_write function - the invalidation is a genuine state transition.")
    st.session_state[key] = True

    c0, c1, mem = st.session_state[f"{key}_c0"], st.session_state[f"{key}_c1"], st.session_state[f"{key}_mem"]
    st.markdown(f"Cache 0: X={c0['value']} {c0['state']} · Cache 1: X={c1['value']} {c1['state']} · Memory: X={mem['value']}")

    if c1["state"] != "INVALID":
        if st.button("Core 0 writes X=1 (coherent)", key=f"{key}_write"):
            r = coherence_write(c0, mem, [c1], 1, mode="invalidate")
            st.session_state[f"{key}_result"] = r
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.rerun()
    else:
        st.success(f"Cache 1 is now INVALID (invalidated {st.session_state[f'{key}_result']['invalidated_count']} cache).")
        if st.button("Core 1 reads X (miss/refill)", key=f"{key}_refill"):
            val = cache_read(c1, mem)
            st.session_state[f"{key}_refilled"] = val
            st.rerun()
        if st.session_state.get(f"{key}_refilled") is not None:
            st.code(f"Core 1 miss -> refill -> Cache 1: X={c1['value']} {c1['state']}", language=None)
            guidance_panel.render_explanation("Core 1's next read is a genuine miss (because it was invalidated) that refills with the CURRENT value - not the stale one.")


def _render_coherence_timeline(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 📽️ The Full Coherence Timeline")
    key = f"{_NAMESPACE}_{instance_id}_timeline"
    if key not in st.session_state:
        guidance_panel.render_task_intro("Step through a full read/read/write/read sequence and watch every cache and memory value at each step.", why="Every row below is computed live by simulate_coherence_trace - never a hand-authored table.")
    st.session_state[key] = True

    caches = {0: new_cache(), 1: new_cache()}
    mem = new_memory(0)
    events = [("read", 0, None), ("read", 1, None), ("write", 0, 1), ("read", 1, None)]
    trace = simulate_coherence_trace(caches, mem, events)
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)

    rows = ["Step | Event | Cache0 | Cache1 | Memory"]
    for t in trace:
        c0, c1 = t["caches"][0], t["caches"][1]
        rows.append(f"{t['step']} | {t['event']} | X={c0['value']} {c0['state']} | X={c1['value']} {c1['state']} | X={t['memory']['value']}")
    st.code("\n".join(rows), language=None)
    guidance_panel.render_explanation("Notice step 3: Core 0's write invalidates Cache 1 as a real transition; step 4 shows Core 1's read genuinely refilling with the current value.")


def _render_invalidate_vs_update(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🆚 Write-Invalidate vs. Write-Update")
    key = f"{_NAMESPACE}_{instance_id}_wivu"
    if key not in st.session_state:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    st.session_state[key] = True
    st.markdown(
        "**Write-invalidate** - obtaining write ownership invalidates other cached copies (what you just traced).\n\n"
        "**Write-update** - the new value is instead propagated directly to other cached copies."
    )
    c0, c1, mem = new_cache(), new_cache(), new_memory(0)
    cache_read(c0, mem)
    cache_read(c1, mem)
    coherence_write(c0, mem, [c1], 7, mode="update")
    st.code(f"After write-update: Cache 1 -> X={c1['value']} {c1['state']} (no invalidation needed)", language=None)
    guidance_panel.render_explanation("Both are real coherence mechanisms with different tradeoffs (invalidation traffic vs. propagation traffic) - the shared lesson is that SOME mechanism must manage the replicas.")


def _render_matching(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🧩 Synchronization vs. Coherence - Match the Question")
    key = f"{_NAMESPACE}_{instance_id}_match"
    if key not in st.session_state:
        guidance_panel.render_task_intro("Match each mechanism to the question it actually answers.", why="These get conflated constantly - this is a required, explicit check.")
    st.session_state[key] = True

    q1 = st.radio("'Who is allowed to access shared state now?' is answered by:", ["Synchronization", "Coherence"], index=None, key=f"{key}_q1")
    q2 = st.radio("'How are multiple cached copies of shared data kept consistent?' is answered by:", ["Synchronization", "Coherence"], index=None, key=f"{key}_q2")
    if q1 is not None and q2 is not None and st.button("Check answers", key=f"{key}_check"):
        st.session_state[f"{key}_revealed"] = True
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()

    if st.session_state.get(f"{key}_revealed"):
        correct = q1 == "Synchronization" and q2 == "Coherence"
        if correct:
            guidance_panel.render_success("Correct on both.")
        else:
            guidance_panel.render_think_again("'Who may access now' = Synchronization. 'How are cached copies kept consistent' = Coherence.")
        st.markdown("| Mechanism | Question |\n|---|---|\n| Synchronization | Who may access shared state now? |\n| Coherence | What should happen to cached copies of shared state? |")
        guidance_panel.render_explanation("These are different mechanisms solving different problems - a system can have coherent caches and still have a race condition if it has no synchronization, and vice versa.")


def _render_traffic_numerical(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🧮 Coherence Itself Costs Bandwidth")
    key = f"{_NAMESPACE}_{instance_id}_traffic"
    writes = config.get("writes", 1000)
    messages_per_write = config.get("messages_per_write", 1)
    message_size = config.get("message_size_bytes", 16)

    if key not in st.session_state:
        guidance_panel.render_task_intro(
            f"{writes:,} shared writes, {messages_per_write} invalidation message per write, {message_size} bytes per message. "
            "Predict the total coherence traffic in bytes.",
            why="Coherence isn't free - it consumes real interconnect bandwidth.",
        )
    st.session_state[key] = True

    guess = st.number_input("Predict total coherence traffic (bytes):", min_value=0.0, step=1000.0, key=f"{key}_guess")
    if st.button("Reveal", key=f"{key}_reveal"):
        st.session_state[f"{key}_revealed"] = True
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()

    if st.session_state.get(f"{key}_revealed"):
        total = compute_coherence_traffic(writes, messages_per_write, message_size)
        st.code(f"{writes:,} x {messages_per_write} x {message_size} = {total:,.0f} bytes", language=None)
        if abs(guess - total) < 1:
            guidance_panel.render_success(f"Correct: {total:,.0f} bytes.")
        else:
            guidance_panel.render_think_again(f"You predicted {guess:,.0f}; it's {total:,.0f} bytes.")
        guidance_panel.render_explanation("Coherence traffic is real interconnect traffic - it competes with data traffic for the same finite bandwidth from Experience 12.2.")
        st.caption(
            "Notice this bottleneck isn't fixed by adding more cache. A bigger private cache doesn't reduce how "
            "often cores WRITE to shared data - it doesn't touch the sharing pattern at all. More cache always "
            "solving a multicore bottleneck is a false universal; sometimes the fix is reducing sharing itself."
        )


def _render_false_sharing(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🧩 Enrichment: False Sharing")
    key = f"{_NAMESPACE}_{instance_id}_fs"
    if key not in st.session_state:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    st.session_state[key] = True
    st.code("Cache line: [A][B][C][D]\n\nCore 0 modifies A.\nCore 1 modifies D.", language=None)
    st.markdown("**False sharing** - A and D are logically different variables, but they occupy the same cache line, so repeated writes to either can generate unnecessary coherence traffic as if they were the same shared variable.")
    guidance_panel.render_explanation("This is a brief, controlled enrichment - not a separate major experience.")


def _render_modern_bridge(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🌉 Modern Bridge")
    key = f"{_NAMESPACE}_{instance_id}_modern"
    if key not in st.session_state:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    st.session_state[key] = True
    st.markdown("Real multicore processors often use richer coherence protocols (commonly referenced by names like **MESI** or **MOESI**) and more elaborate interconnect mechanisms. This course deliberately stops before implementing those full state machines - the SHARED/OWNED/INVALID model captures the same core idea at a teachable depth.")


def _render_free_explore(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🧪 Cache Coherence Lab")
    st.caption("Set cache values, read/write, and toggle coherence on or off; watch real per-core cache and memory state.")
    key = f"{_NAMESPACE}_{instance_id}_free"

    if f"{key}_c0" not in st.session_state:
        st.session_state[f"{key}_c0"] = new_cache()
        st.session_state[f"{key}_c1"] = new_cache()
        st.session_state[f"{key}_mem"] = new_memory(0)
    c0, c1, mem = st.session_state[f"{key}_c0"], st.session_state[f"{key}_c1"], st.session_state[f"{key}_mem"]
    coherent = st.checkbox("Coherence mechanism enabled", value=True, key=f"{key}_coherent")
    mode = st.selectbox("Coherence mode (if enabled)", ["invalidate", "update"], key=f"{key}_mode")
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)

    st.markdown(f"Cache 0: X={c0['value']} {c0['state']} · Cache 1: X={c1['value']} {c1['state']} · Memory: X={mem['value']}")
    c1_, c2_, c3_ = st.columns(3)
    with c1_:
        if st.button("Core 0 reads", key=f"{key}_r0"):
            cache_read(c0, mem)
            st.rerun()
        if st.button("Core 1 reads", key=f"{key}_r1"):
            cache_read(c1, mem)
            st.rerun()
    with c2_:
        new_val = st.number_input("New value", value=1, step=1, key=f"{key}_val")
    with c3_:
        if st.button("Core 0 writes", key=f"{key}_w0"):
            if coherent:
                coherence_write(c0, mem, [c1], new_val, mode=mode)
            else:
                cache_write(c0, mem, new_val, coherent=False)
            st.rerun()
        if st.button("Core 1 writes", key=f"{key}_w1"):
            if coherent:
                coherence_write(c1, mem, [c0], new_val, mode=mode)
            else:
                cache_write(c1, mem, new_val, coherent=False)
            st.rerun()
    if st.button("Reset", key=f"{key}_reset"):
        st.session_state[f"{key}_c0"] = new_cache()
        st.session_state[f"{key}_c1"] = new_cache()
        st.session_state[f"{key}_mem"] = new_memory(0)
        st.rerun()
