"""
Public Homepage & Landing Experience for Engineering Story Labs.
Delivers a calm, spacious, minimalist SaaS experience inspired by Linear, Vercel, Framer, and Brilliant.
Focuses strictly on platform capabilities, system architecture, methodology,
and sandboxing without cluttering the homepage with internal subjects or cases.
"""

import html
from typing import Dict, Any, List, Callable
import streamlit as st
import core_loader as loader
import unified_persistence as persistence
import master_ui


def _render_hero_inspector_visual(total_labs: int, total_modules: int) -> str:
    """
    Renders an authentic, sophisticated visual representation of an active forensic investigation
    (Case 01 · Database Concurrency Anomaly) with real code and verified execution trace.
    Pure HTML & CSS — 100% immune to Streamlit/KaTeX JavaScript DOM errors.
    """
    return f"""
    <div class="hero-inspector-card">
      <div class="inspector-header">
        <div class="inspector-title">
          <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="#8178E8" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">
            <rect x="2" y="3" width="20" height="14" rx="2" ry="2"></rect>
            <line x1="8" y1="21" x2="16" y2="21"></line>
            <line x1="12" y1="17" x2="12" y2="21"></line>
          </svg>
          <span>Case 01 &middot; Concurrency Isolation Anomaly</span>
        </div>
        <span class="inspector-status-pill">● ACTIVE INVESTIGATION</span>
      </div>
      <div class="inspector-body">
        <div class="inspector-code-block">
          <div><span class="inspector-code-comment"># Replay incident: dirty read check</span></div>
          <div><span class="inspector-code-kw">with</span> db.transaction(isolation=<span class="inspector-code-str">"STRICT"</span>):</div>
          <div>    bal = account.<span class="inspector-code-fn">lock_row</span>(<span class="inspector-code-str">"balance"</span>)</div>
          <div>    <span class="inspector-code-kw">if</span> bal &gt;= amount:</div>
          <div>        account.<span class="inspector-code-fn">debit</span>(amount=amount)</div>
        </div>
        <div class="inspector-trace-row">
          <div class="inspector-trace-item">
            <span class="inspector-trace-step">T1: EXCLUSIVE LOCK</span>
            <span style="color:#55C69A;">Acquired &middot; Row #4092</span>
          </div>
          <div class="inspector-trace-item">
            <span class="inspector-trace-step">T2: CONCURRENT READ</span>
            <span style="color:#A5A0F5;">Queued &middot; 2PL Strict Wait</span>
          </div>
          <div class="inspector-trace-item">
            <span class="inspector-trace-step">T1: COMMIT TRANSACTION</span>
            <span style="color:#55C69A;">Committed &middot; Lock Released</span>
          </div>
        </div>
        <div style="margin-top:14px;padding-top:10px;border-top:1px solid rgba(255,255,255,0.06);font-size:0.75rem;">
          <div style="color:#55C69A;font-weight:500;display:flex;align-items:center;gap:6px;">
            <span>✓ Invariant Verified</span>
            <span style="color:#737D90;">&middot;</span>
            <span style="color:#A1A8B7;">Zero Lost Updates</span>
          </div>
          <div style="color:#737D90;font-family:'JetBrains Mono',monospace;font-size:0.72rem;margin-top:3px;">
            {total_labs} Forensic Labs &middot; {total_modules} Guided Modules
          </div>
        </div>
      </div>
    </div>
    """


def render_homepage(
    all_subjects: List[Dict[str, Any]],
    global_stats: Dict[str, Any],
    on_explore_tracks: Callable[[], None],
    on_enter_workspace: Callable[[], None],
    on_select_track: Callable[[str], None],
) -> None:
    """Renders the comprehensive Public Homepage with Linear/Vercel/Brilliant polish."""
    total_labs = global_stats.get("total_cases", 0)
    total_modules = sum(
        len(loader.get_case_modules(s["meta"]["id"], st_item["id"]))
        for s in all_subjects
        for st_item in s["stories"]
    )
    total_subjects_count = len(loader.SUBJECT_REGISTRY)
    logo_b64 = master_ui.get_thapar_logo_b64()

    # 1. Detached Static Top Public Header (Surface 1)
    with st.container(border=True):
        st.markdown('<div class="top-header-panel-anchor" style="display:none;"></div>', unsafe_allow_html=True)
        nav_c1, nav_c2 = st.columns([3.0, 2.2], vertical_alignment="center")

        with nav_c1:
            st.markdown(
                f"""
                <div class="landing-nav-brand">
                  <div class="thapar-nav-logo-box">
                    <img src="data:image/png;base64,{logo_b64}" alt="Thapar Institute of Engineering &amp; Technology" class="thapar-nav-logo-img" />
                  </div>
                  <div>
                    <div class="landing-brand-title">Engineering Story Labs</div>
                    <div class="landing-brand-sub">Thapar Institute of Engineering &amp; Technology</div>
                  </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

        with nav_c2:
            st.markdown(
                """
                <div style="text-align:right;font-family:'JetBrains Mono',monospace;font-size:0.74rem;color:#737D90;letter-spacing:0.04em;white-space:nowrap;">
                  SYSTEMS &middot; ARCHITECTURE &middot; ALGORITHMS
                </div>
                """,
                unsafe_allow_html=True,
            )

    # 2. Independent Scrollable Lower Landing Body (Surface 2)
    with st.container(border=True):
        st.markdown('<div class="workspace-body-panel-anchor" style="display:none;"></div>', unsafe_allow_html=True)
        _render_landing_body(total_labs, total_modules, total_subjects_count, logo_b64, on_enter_workspace)


def _render_landing_body(
    total_labs: int,
    total_modules: int,
    total_subjects_count: int,
    logo_b64: str,
    on_enter_workspace: Callable[[], None],
) -> None:
    """Renders the scrollable landing page sections inside the lower rounded surface."""

    # 2. Hero Section (Headline & Forensic Verification Inspector Visual)
    h_col1, h_col2 = st.columns([1.15, 1.05], gap="large", vertical_alignment="center")

    with h_col1:
        st.markdown(
            """
            <div class="landing-hero-left">
              <span class="landing-hero-badge">Interactive Systems &amp; Architecture Workbench</span>
              <h1 class="landing-hero-headline">
                Engineering is better when you <span class="headline-accent">build, break</span>, and understand.
              </h1>
              <p class="landing-hero-sub">
                Interactive forensic labs that turn complex computer science concepts into practical investigations, memory simulations, and real-world post-mortem analysis.
              </p>
            </div>
            """,
            unsafe_allow_html=True,
        )

        cta_col1, _ = st.columns([1.8, 1.2])
        with cta_col1:
            if st.button("Enter Learning Workspace →", key="hero_start_cta", type="primary", use_container_width=True):
                on_enter_workspace()

    with h_col2:
        st.markdown(_render_hero_inspector_visual(total_labs, total_modules), unsafe_allow_html=True)

    # 3. Integrated Platform Metrics Strip (Minimalist, Integrated, Non-Bulky)
    st.markdown(
        f"""
        <div class="metrics-strip">
          <div class="metric-item">
            <div class="metric-val">{total_labs}</div>
            <div class="metric-lbl">Forensic Case Studies</div>
          </div>
          <div class="metric-item">
            <div class="metric-val">{total_modules}</div>
            <div class="metric-lbl">Interactive Modules</div>
          </div>
          <div class="metric-item">
            <div class="metric-val">{total_subjects_count}</div>
            <div class="metric-lbl">Core Disciplines</div>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # 4. Core Engineering Pillars (Floating Cards with translateY(-6px) hover effect)
    st.markdown(
        """
        <div id="core-capabilities" class="landing-section-header">
          <div class="section-kicker">CORE CAPABILITIES</div>
          <h2 class="section-title">Designed for Deep Systems Understanding</h2>
          <p class="section-sub">
            Moving beyond surface-level syntax to teach how complex software behaves under failure conditions.
          </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    pil_cols = st.columns(2, gap="medium")
    with pil_cols[0]:
        st.markdown(
            """
            <div class="pillar-card">
              <div>
                <div class="pillar-kicker">01 &middot; ROOT-CAUSE ANALYSIS</div>
                <div class="pillar-title">Production Incident Forensics</div>
                <div class="pillar-desc">
                  Every scenario begins with an actual failure mode: transaction isolation anomalies, race conditions, memory leaks, and distributed split-brains with realistic logs and SLA breaches.
                </div>
              </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with pil_cols[1]:
        st.markdown(
            """
            <div class="pillar-card">
              <div>
                <div class="pillar-kicker">02 &middot; ISOLATED RUNTIME</div>
                <div class="pillar-title">Sandboxed Code Execution</div>
                <div class="pillar-desc">
                  Execute code securely. Every submission is validated by an AST inspection gate blocking forbidden calls, executed in POSIX sub-processes with strict CPU, file size, and file descriptor limits.
                </div>
              </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.markdown('<div style="height:14px;"></div>', unsafe_allow_html=True)
    pil_cols2 = st.columns(2, gap="medium")
    with pil_cols2[0]:
        st.markdown(
            """
            <div class="pillar-card">
              <div>
                <div class="pillar-kicker">03 &middot; SYSTEM TOPOLOGY</div>
                <div class="pillar-title">Runtime Topology Diagnostics</div>
                <div class="pillar-desc">
                  Inspect what happens under the hood. Manipulate B+ Tree page splits, trace C++ vtable dynamic dispatch pointers, and visualize Raft consensus in real time.
                </div>
              </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with pil_cols2[1]:
        st.markdown(
            """
            <div class="pillar-card">
              <div>
                <div class="pillar-kicker">04 &middot; AUTOMATED VERIFICATION</div>
                <div class="pillar-title">Dual-Compiler Verification</div>
                <div class="pillar-desc">
                  Verify algorithmic correctness and space-time complexity with automated test suites running against native Python 3 and modern C++17 compilation engines.
                </div>
              </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    # 5. The 6-Step Forensic Investigation Cycle
    st.markdown(
        """
        <div id="investigation-cycle" class="landing-section-header" style="margin-top:54px;">
          <div class="section-kicker">PEDAGOGY</div>
          <h2 class="section-title">The Forensic Investigation Cycle</h2>
          <p class="section-sub">
            A structured 6-step loop modeled after senior engineering post-mortem practices.
          </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    steps = [
        ("01", "Discover", "Investigate a production incident post-mortem with actual error logs, stack traces, and SLA breaches.", "#8178E8"),
        ("02", "Deconstruct", "Break down the foundational computer science theory, invariant proofs, and architectural topologies.", "#A5A0F5"),
        ("03", "Experiment", "Manipulate interactive sliders, memory grids, execution plans, and capacity models in real time.", "#55C69A"),
        ("04", "Isolate", "Identify race conditions, vtable memory leaks, cache stampedes, and algorithmic bottlenecks.", "#F5B942"),
        ("05", "Resolve", "Author verified Python, C++17, or SQL implementations inside hardened execution sandboxes.", "#8178E8"),
        ("06", "Verify", "Pass automated Online Judge test suites, claim earned XP, and progress toward Principal Architect rank.", "#55C69A"),
    ]

    m_cols = st.columns(3, gap="medium")
    for idx, (num, step_name, desc, step_col) in enumerate(steps[:3]):
        with m_cols[idx]:
            st.markdown(
                f"""
                <div class="method-card">
                  <div class="method-num" style="color:{step_col};">{num} &middot; {step_name}</div>
                  <div class="method-desc">{desc}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

    st.markdown('<div style="height:14px;"></div>', unsafe_allow_html=True)
    m_cols2 = st.columns(3, gap="medium")
    for idx, (num, step_name, desc, step_col) in enumerate(steps[3:]):
        with m_cols2[idx]:
            st.markdown(
                f"""
                <div class="method-card">
                  <div class="method-num" style="color:{step_col};">{num} &middot; {step_name}</div>
                  <div class="method-desc">{desc}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

    # 6. Architectural Comparison (Traditional Courses vs Engineering Story Labs)
    st.markdown(
        """
        <div id="active-comparison" class="landing-section-header" style="margin-top:54px;">
          <div class="section-kicker">THE DIFFERENCE</div>
          <h2 class="section-title">Active Investigation vs Passive Consumption</h2>
          <p class="section-sub">
            The difference between watching someone code and diagnosing real hyperscale outages yourself.
          </p>
        </div>

        <div class="landing-comparison-container">
          <table class="comparison-table">
            <thead>
              <tr>
                <th class="th-feature">Dimension</th>
                <th class="th-trad">Traditional CS Courses &amp; Videos</th>
                <th class="th-esl">Engineering Story Labs</th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <td class="td-feature">Problem Framing</td>
                <td class="td-trad"><span class="badge-trad-tag">PASSIVE</span> 45-minute slide lectures &amp; toy trivia questions</td>
                <td class="td-esl"><span class="badge-esl-tag">ACTIVE</span> Production incident post-mortems with real logs &amp; SLA breaches</td>
              </tr>
              <tr>
                <td class="td-feature">Execution Model</td>
                <td class="td-trad"><span class="badge-trad-tag">SIMULATED</span> Toy browser pseudo-consoles or local setup hell</td>
                <td class="td-esl"><span class="badge-esl-tag">HARDENED</span> Sandboxed POSIX kernel, SQLite WAL, and live g++17 compilation</td>
              </tr>
              <tr>
                <td class="td-feature">Evaluation</td>
                <td class="td-trad"><span class="badge-trad-tag">MULTIPLE CHOICE</span> Memorization quizzes and syntax multiple-choice</td>
                <td class="td-esl"><span class="badge-esl-tag">ONLINE JUDGE</span> Dual Python &amp; C++ judges verifying asymptotic proofs &amp; edge cases</td>
              </tr>
              <tr>
                <td class="td-feature">System Visualization</td>
                <td class="td-trad"><span class="badge-trad-tag">STATIC</span> Static 2D PNG diagrams and hand-drawn whiteboard images</td>
                <td class="td-esl"><span class="badge-esl-tag">INTERACTIVE</span> Live memory grid, VTable dispatch maps, and execution query plans</td>
              </tr>
              <tr>
                <td class="td-feature">Depth</td>
                <td class="td-trad"><span class="badge-trad-tag">SURFACE</span> High-level syntax definitions and happy-path tutorials</td>
                <td class="td-esl"><span class="badge-esl-tag">FORENSIC</span> Race conditions, phantom reads, cache stampedes, and memory leaks</td>
              </tr>
            </tbody>
          </table>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # 7. Comprehensive Platform Footer
    st.markdown(
        f"""
        <div class="landing-footer">
          <div class="footer-top">
            <div class="footer-brand">
              <div style="display:flex;align-items:center;gap:12px;margin-bottom:8px;">
                <div class="thapar-nav-logo-box" style="height:38px;width:38px;padding:2px 4px;">
                  <img src="data:image/png;base64,{logo_b64}" alt="Thapar Institute" class="thapar-nav-logo-img" />
                </div>
                <div>
                  <strong>Engineering Story Labs</strong>
                  <div class="footer-copy">Thapar Institute of Engineering &amp; Technology</div>
                </div>
              </div>
              <div class="footer-dev-credit">
                <span style="color:#737D90;font-size:0.75rem;font-family:'JetBrains Mono',monospace;">Developed by</span><br/>
                <strong style="color:#F1F3F8;font-size:0.88rem;">Aadarsha Mahato</strong> &amp; <strong style="color:#F1F3F8;font-size:0.88rem;">Manish Joshi (Regmi)</strong>
              </div>
            </div>
            <div class="footer-nav-grid">
              <div class="footer-nav-col">
                <div class="footer-nav-heading">Platform</div>
                <a href="?view=landing" target="_self">Overview</a>
                <a href="?subject=home" target="_self">All Tracks Hub</a>
                <a href="#core-capabilities">Core Capabilities</a>
                <a href="#investigation-cycle">Investigation Cycle</a>
              </div>
              <div class="footer-nav-col">
                <div class="footer-nav-heading">Core Tracks</div>
                <a href="?subject=dbms" target="_self">DBMS &amp; Storage</a>
                <a href="?subject=dsa" target="_self">Algorithms (DSA)</a>
                <a href="?subject=sd" target="_self">System Design</a>
                <a href="?subject=cn" target="_self">Computer Networks</a>
              </div>
              <div class="footer-nav-col">
                <div class="footer-nav-heading">Systems &amp; AI</div>
                <a href="#active-comparison">Active vs Passive</a>
                <a href="?subject=ca" target="_self">Computer Architecture</a>
                <a href="?subject=cc" target="_self">Compiler Design</a>
                <a href="?subject=ml" target="_self">Machine Learning</a>
              </div>
            </div>
          </div>
          <div class="footer-bottom">
            <div>&copy; 2026 Engineering Story Labs &middot; Thapar Institute of Engineering &amp; Technology. All rights reserved.</div>
            <div class="footer-tech">Engineered for rigorous systems engineering education.</div>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
