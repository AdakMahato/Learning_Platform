"""
Public Homepage & Landing Experience for Engineering Story Labs.
Delivers a calm, spacious, minimalist SaaS experience inspired by Linear, Vercel, Framer, and Brilliant.
Focuses strictly on platform capabilities, system architecture, methodology,
and sandboxing without cluttering the homepage with internal subjects or cases.
"""

import base64
import html
import os
from typing import Dict, Any, List, Callable, Tuple
import streamlit as st
import core_loader as loader
import unified_persistence as persistence
import master_ui

CAMPUS_IMAGES_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "campus_images")
_ALLOWED_IMAGE_EXTS = (".jpg", ".jpeg", ".png")


def _load_campus_images() -> List[Tuple[str, str, str]]:
    """Loads all .jpg/.jpeg/.png campus images from assets/campus_images/ as (mime, b64, label)."""
    if not os.path.isdir(CAMPUS_IMAGES_DIR):
        return []
    items: List[Tuple[str, str, str]] = []
    for fname in sorted(os.listdir(CAMPUS_IMAGES_DIR)):
        lower = fname.lower()
        if not lower.endswith(_ALLOWED_IMAGE_EXTS):
            continue
        fpath = os.path.join(CAMPUS_IMAGES_DIR, fname)
        if not os.path.isfile(fpath):
            continue
        mime = "image/png" if lower.endswith(".png") else "image/jpeg"
        try:
            with open(fpath, "rb") as f:
                b64 = base64.b64encode(f.read()).decode("ascii")
            label = os.path.splitext(fname)[0].replace("_", " ").replace("-", " ").strip().title()
            items.append((mime, b64, label or "Thapar Institute Campus"))
        except Exception:
            continue
    return items


def _render_campus_showcase_visual(total_labs: int, total_modules: int) -> str:
    """
    Renders the floating, softly glowing Thapar Institute Campus Showcase box
    with automatic pure-CSS rotation across all uploaded .jpg/.jpeg/.png images.
    """
    images = _load_campus_images()
    n = len(images)

    if n == 0:
        media_html = """
        <div class="campus-empty-stage">
          <div style="font-family:'JetBrains Mono',monospace;font-size:0.74rem;color:#A51E32;font-weight:700;letter-spacing:0.06em;">
            THAPAR CAMPUS SHOWCASE
          </div>
          <div style="font-size:1.02rem;font-weight:700;color:#292929;margin-top:6px;">
            Thapar Institute of Engineering &amp; Technology
          </div>
          <div style="font-size:0.82rem;color:#777D84;margin-top:6px;max-width:340px;line-height:1.5;">
            Add <code>.jpg</code>, <code>.jpeg</code>, or <code>.png</code> campus photos into
            <code>assets/campus_images/</code> to display them here on automatic rotation.
          </div>
        </div>
        """
        anim_css = ""
    elif n == 1:
        mime, b64, label = images[0]
        media_html = f"""
        <div class="campus-stage">
          <div class="campus-slide" style="opacity:1;">
            <img src="data:{mime};base64,{b64}" alt="" aria-hidden="true" class="campus-slide-bg" />
            <img src="data:{mime};base64,{b64}" alt="{html.escape(label)}" class="campus-slide-fg" />
          </div>
          <div class="campus-caption-pill">{html.escape(label)}</div>
        </div>
        """
        anim_css = ""
    else:
        hold_sec = 4.5
        total_sec = hold_sec * n
        slot_pct = 100.0 / n
        fade_pct = min(6.0, slot_pct * 0.25)
        anim_css = f"""
        @keyframes campusRotate_{n} {{
          0% {{ opacity: 1; }}
          {max(1.0, slot_pct - fade_pct):.2f}% {{ opacity: 1; }}
          {slot_pct:.2f}% {{ opacity: 0; }}
          {max(slot_pct + 0.1, 100.0 - fade_pct):.2f}% {{ opacity: 0; }}
          100% {{ opacity: 1; }}
        }}
        .campus-slide-rot {{
          animation: campusRotate_{n} {total_sec:.1f}s infinite ease-in-out;
        }}
        """
        slides_parts: List[str] = []
        for idx, (mime, b64, label) in enumerate(images):
            delay = idx * hold_sec
            init_op = "1" if idx == 0 else "0"
            slides_parts.append(
                f'<div class="campus-slide campus-slide-rot" style="opacity:{init_op};animation-delay:{delay:.2f}s;">'
                f'<img src="data:{mime};base64,{b64}" alt="" aria-hidden="true" class="campus-slide-bg" />'
                f'<img src="data:{mime};base64,{b64}" alt="{html.escape(label)}" class="campus-slide-fg" />'
                f'</div>'
            )
        media_html = f'<div class="campus-stage">{"".join(slides_parts)}</div>'

    return f"""
    <style>
      @keyframes campusFloat {{
        0%, 100% {{ transform: translateY(0px); }}
        50% {{ transform: translateY(-7px); }}
      }}
      .campus-showcase-card {{
        background: linear-gradient(145deg, #FFFFFF 0%, #F7F8FB 100%);
        border: 1px solid rgba(229, 231, 233, 0.92);
        border-radius: 22px;
        overflow: hidden;
        animation: campusFloat 5.5s ease-in-out infinite;
        box-shadow:
          0 0 26px rgba(165, 30, 50, 0.11),
          0 0 18px rgba(255, 255, 255, 0.90),
          0 16px 38px -8px rgba(15, 23, 42, 0.10),
          inset 0 1px 0 rgba(255, 255, 255, 0.96);
        transition: border-color 200ms ease, box-shadow 220ms ease;
      }}
      .campus-showcase-card:hover {{
        border-color: rgba(165, 30, 50, 0.28);
        box-shadow:
          0 0 34px rgba(165, 30, 50, 0.16),
          0 0 20px rgba(255, 255, 255, 0.95),
          0 20px 44px -8px rgba(15, 23, 42, 0.13);
      }}
      .campus-stage {{
        position: relative;
        width: 100%;
        height: 290px;
        background: #F3F4F5;
        overflow: hidden;
      }}
      .campus-empty-stage {{
        width: 100%;
        height: 290px;
        background: linear-gradient(135deg, #F9FAFB 0%, #F3F4F5 100%);
        display: flex;
        flex-direction: column;
        align-items: center;
        justify-content: center;
        text-align: center;
        padding: 24px;
      }}
      .campus-slide {{
        position: absolute;
        inset: 0;
        width: 100%;
        height: 100%;
        display: flex;
        align-items: center;
        justify-content: center;
        overflow: hidden;
      }}
      .campus-slide-bg {{
        position: absolute;
        inset: 0;
        width: 100%;
        height: 100%;
        object-fit: cover;
        filter: blur(18px) brightness(0.92) saturate(1.1);
        transform: scale(1.14);
        opacity: 0.62;
      }}
      .campus-slide-fg {{
        position: relative;
        z-index: 1;
        max-width: 100%;
        max-height: 100%;
        width: auto;
        height: auto;
        object-fit: contain;
        object-position: center;
        border-radius: 6px;
        box-shadow: 0 8px 24px rgba(15, 23, 42, 0.18);
      }}
      .campus-caption-pill {{
        position: absolute;
        left: 14px;
        bottom: 14px;
        background: rgba(255, 255, 255, 0.92);
        color: #292929;
        font-size: 0.76rem;
        font-weight: 600;
        padding: 4px 10px;
        border-radius: 999px;
        border: 1px solid #E5E7E9;
      }}
      .campus-card-footer {{
        padding: 12px 18px;
        background: #FFFFFF;
        border-top: 1px solid #E5E7E9;
        display: flex;
        justify-content: center;
        align-items: center;
        text-align: center;
        font-size: 0.78rem;
        color: #292929;
      }}
      {anim_css}
    </style>
    <div class="campus-showcase-card">
      {media_html}
      <div class="campus-card-footer">
        <span style="font-weight:600;color:#292929;">Thapar Institute of Engineering and Technology, Patiala, Punjab</span>
      </div>
    </div>
    """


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
                <style>
                  @import url('https://fonts.googleapis.com/css2?family=Dancing+Script:wght@600&display=swap');
                  .landing-motto-cursive {
                    text-align: right;
                    font-family: 'Dancing Script', 'Snell Roundhand', 'Apple Chancery', 'Brush Script MT', cursive;
                    font-size: 1.45rem;
                    font-weight: 600;
                    color: #A51E32;
                    letter-spacing: 0.01em;
                    white-space: nowrap;
                    line-height: 1.2;
                  }
                </style>
                <div class="landing-motto-cursive">
                  Seeking Excellence Together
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
        st.markdown(_render_campus_showcase_visual(total_labs, total_modules), unsafe_allow_html=True)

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
