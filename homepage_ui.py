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
          <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="#A51E32" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">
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
            <span style="color:#347653;font-weight:600;">Acquired &middot; Row #4092</span>
          </div>
          <div class="inspector-trace-item">
            <span class="inspector-trace-step">T2: CONCURRENT READ</span>
            <span style="color:#A51E32;font-weight:600;">Queued &middot; 2PL Strict Wait</span>
          </div>
          <div class="inspector-trace-item">
            <span class="inspector-trace-step">T1: COMMIT TRANSACTION</span>
            <span style="color:#347653;font-weight:600;">Committed &middot; Lock Released</span>
          </div>
        </div>
        <div style="margin-top:14px;padding-top:10px;border-top:1px solid #E5E7E9;font-size:0.75rem;">
          <div style="color:#347653;font-weight:600;display:flex;align-items:center;gap:6px;">
            <span>✓ Invariant Verified</span>
            <span style="color:#777D84;">&middot;</span>
            <span style="color:#292929;">Zero Lost Updates</span>
          </div>
          <div style="color:#777D84;font-family:'JetBrains Mono',monospace;font-size:0.72rem;margin-top:3px;">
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
    totals = loader.get_static_curriculum_totals()
    total_labs = global_stats.get("total_cases", totals["total_cases"])
    total_modules = totals["total_modules"]
    total_subjects_count = totals["total_subjects"]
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
                <div style="text-align:right;font-family:'JetBrains Mono',monospace;font-size:0.74rem;color:#777D84;letter-spacing:0.04em;white-space:nowrap;">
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

    # 4. Compact Platform Footer
    st.markdown(
        f"""
        <div class="landing-footer">
          <div class="footer-top">
            <div class="footer-brand">
              <div style="display:flex;align-items:center;gap:12px;">
                <div class="thapar-nav-logo-box" style="height:36px;width:36px;padding:2px 4px;">
                  <img src="data:image/png;base64,{logo_b64}" alt="Thapar Institute" class="thapar-nav-logo-img" />
                </div>
                <div>
                  <strong>Engineering Story Labs</strong>
                  <div class="footer-copy">Thapar Institute of Engineering &amp; Technology</div>
                </div>
              </div>
            </div>
            <div class="footer-dev-credit" style="text-align:right;">
              <span style="color:#777D84;font-size:0.74rem;font-family:'JetBrains Mono',monospace;">Developed by</span><br/>
              <strong style="color:#292929;font-size:0.86rem;">Aadarsha Mahato</strong> &amp; <strong style="color:#292929;font-size:0.86rem;">Manish Joshi (Regmi)</strong>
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
