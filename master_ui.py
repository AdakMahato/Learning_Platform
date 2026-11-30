"""
Master UI & Design System for the Unified Engineering Learning Platform.
Delivers executive-tier, responsive, dark glassmorphism aesthetic across all 5 disciplines.
"""

import streamlit as st
import streamlit.components.v1 as components
import markdown
import html
import re
import time
import functools
import os
import base64
from typing import Dict, Any, List, Optional
import runners
import unified_persistence as persistence
from core_loader import SUBJECT_REGISTRY, get_all_subject_metas

import numpy as np
if not hasattr(np, "exceptions"):
    class _NpExceptions:
        RankWarning = getattr(np, "RankWarning", UserWarning)
    np.exceptions = _NpExceptions()
elif not hasattr(np.exceptions, "RankWarning"):
    np.exceptions.RankWarning = getattr(np, "RankWarning", UserWarning)


@st.cache_data
def get_thapar_logo_b64() -> str:
    path = os.path.join(os.path.dirname(__file__), "assets", "thapar_logo_cropped.png")
    if os.path.exists(path):
        with open(path, "rb") as f:
            return base64.b64encode(f.read()).decode("utf-8")
    return ""

_LATEX_SYMBOLS = {
    "\\xrightarrow": "→",
    "\\rightarrow": "→",
    "\\leftarrow": "←",
    "\\implies": "⇒",
    "\\mapsto": "↦",
    "\\iff": "⇔",
    "\\to": "→",
    "\\neg": "¬",
    "\\land": "∧",
    "\\wedge": "∧",
    "\\lor": "∨",
    "\\forall": "∀",
    "\\exists": "∃",
    "\\models": "⊨",
    "\\notin": "∉",
    "\\in": "∈",
    "\\subseteq": "⊆",
    "\\subset": "⊂",
    "\\bigcup": "⋃",
    "\\cup": "∪",
    "\\setminus": "∖",
    "\\neq": "≠",
    "\\le": "≤",
    "\\ge": "≥",
    "\\approx": "≈",
    "\\equiv": "≡",
    "\\propto": "∝",
    "\\pm": "±",
    "\\times": "×",
    "\\cdot": "·",
    "\\circ": "∘",
    "\\odot": "⊙",
    "\\infty": "∞",
    "\\sum": "∑",
    "\\prod": "∏",
    "\\int": "∫",
    "\\partial": "∂",
    "\\nabla": "∇",
    "\\Delta": "Δ",
    "\\Sigma": "Σ",
    "\\Theta": "Θ",
    "\\Omega": "Ω",
    "\\alpha": "α",
    "\\beta": "β",
    "\\gamma": "γ",
    "\\delta": "δ",
    "\\epsilon": "ε",
    "\\eta": "η",
    "\\theta": "θ",
    "\\omega": "ω",
    "\\oplus": "⊕",
    "\\lfloor": "⌊",
    "\\rfloor": "⌋",
    "\\lceil": "⌈",
    "\\rceil": "⌉",
    "\\ll": "≪",
    "\\gg": "≫",
    "\\lambda": "λ",
    "\\mu": "μ",
    "\\nu": "ν",
    "\\pi": "π",
    "\\sigma": "σ",
    "\\phi": "φ",
    "\\dots": "…",
    "\\langle": "⟨",
    "\\rangle": "⟩",
    "\\parallel": "∥",
    "\\mid": "|",
    "\\bullet": "•",
    "\\blacktriangleright": "▶",
    "\\triangleright": "▷",
    "\\triangle": "△",
    "\\blacklozenge": "◆",
    "\\diamondsuit": "◊",
    "\\lozenge": "◊",
    "\\square": "□",
    "\\Box": "□",
    "\\multimap": "⊸",
    "\\succ": "≻",
    "\\cos": "cos",
    "\\exp": "exp",
    "\\ln": "ln",
    "\\log": "log",
    "\\lim": "lim",
    "\\max": "max",
    "\\min": "min",
    "\\arg": "arg",
    "\\quad": "  ",
    "\\left": "",
    "\\right": "",
}
_LATEX_SORTED_KEYS = sorted(_LATEX_SYMBOLS.keys(), key=len, reverse=True)

def _extract_braced(s: str, pos: int):
    if pos >= len(s) or s[pos] != "{":
        return None, pos
    depth = 0
    for i in range(pos, len(s)):
        if s[i] == "{":
            depth += 1
        elif s[i] == "}":
            depth -= 1
            if depth == 0:
                return s[pos + 1:i], i + 1
    return None, pos

def _replace_cmd_with_args(s: str, cmd: str, formatter) -> str:
    out = []
    i = 0
    n = len(s)
    while i < n:
        if s.startswith(cmd, i) and (i + len(cmd) >= n or not s[i + len(cmd)].isalpha()):
            j = i + len(cmd)
            while j < n and s[j] == " ":
                j += 1
            arg1, j1 = _extract_braced(s, j)
            if arg1 is not None:
                replaced, next_i = formatter(arg1, s, j1)
                out.append(replaced)
                i = next_i
                continue
        out.append(s[i])
        i += 1
    return "".join(out)

def _latex_to_html(expr: str) -> str:
    s = html.escape(expr.strip(), quote=False)
    for wrapper in ("\\overbrace", "\\underbrace", "\\hat", "\\bar", "\\dot", "\\norm", "\\text", "\\mathrm", "\\mathcal"):
        s = _replace_cmd_with_args(s, wrapper, lambda a, _s, j: (a, j))
    for bold_w in ("\\mathbf", "\\mathbb"):
        s = _replace_cmd_with_args(s, bold_w, lambda a, _s, j: (f"<b>{a}</b>", j))
    s = _replace_cmd_with_args(s, "\\xrightarrow", lambda a, _s, j: (f"→[{a}]", j))
    s = _replace_cmd_with_args(s, "\\sqrt", lambda a, _s, j: (f"√({a})", j))
    def _frac_fmt(num, full, pos):
        while pos < len(full) and full[pos] == " ":
            pos += 1
        den, pos2 = _extract_braced(full, pos)
        if den is not None:
            return f"({num}) / ({den})", pos2
        return num, pos
    s = _replace_cmd_with_args(s, "\\frac", _frac_fmt)
    for k in _LATEX_SORTED_KEYS:
        s = s.replace(k, _LATEX_SYMBOLS[k])
    s = re.sub(r"\^\{([^{}]+)\}", r"<sup>\1</sup>", s)
    s = re.sub(r"\^([A-Za-z0-9*′+−\-])", r"<sup>\1</sup>", s)
    s = re.sub(r"_\{([^{}]+)\}", r"<sub>\1</sub>", s)
    s = re.sub(r"_([A-Za-z0-9]+)", r"<sub>\1</sub>", s)
    s = s.replace("\\{", "{").replace("\\}", "}")
    s = s.replace("{", "").replace("}", "")
    return s

def _is_valid_inline_math(inner: str) -> bool:
    if not inner or "\n" in inner:
        return False
    # Avoid treating currency values like "$100, then trying to withdraw $100" as math
    if inner[0].isdigit() and re.search(r",\s+[A-Za-z]|[A-Za-z]{2,}\s+[A-Za-z]{2,}", inner):
        return False
    if len(inner.split()) >= 4 and not re.search(r"[\\=^_<>|+*]", inner):
        return False
    if inner[0].isdigit() and not re.search(r"[\\=^_<>|+*/]", inner):
        return False
    return True

def clean_newlines(text: str, convert_guillemets: bool = True) -> str:
    if not text or not isinstance(text, str):
        return text
    if convert_guillemets:
        text = text.replace("<<", "«").replace(">>", "»")
    latex_tokens = [
        "\\neg", "\\nabla", "\\neq", "\\notin", "\\norm", "\\nu", "\\natural", "\\ni"
    ]
    for i, tok in enumerate(latex_tokens):
        text = text.replace(tok, f"__LATEX_PLH_{i}__")
    text = text.replace("\\n", "\n")
    for i, tok in enumerate(latex_tokens):
        text = text.replace(f"__LATEX_PLH_{i}__", tok)
    return text

_ALERT_STYLES = {
    "NOTE": ("note", "NOTE"),
    "TIP": ("tip", "PRO TIP"),
    "IMPORTANT": ("important", "IMPORTANT"),
    "WARNING": ("warning", "ENGINEERING WARNING"),
    "CAUTION": ("caution", "CAUTION"),
}

def _convert_github_alerts(text: str, stash_fn) -> str:
    lines = text.splitlines()
    out = []
    i = 0
    while i < len(lines):
        m = re.match(r"^\s*>\s*\[!(NOTE|TIP|IMPORTANT|WARNING|CAUTION)\]\s*(.*)$", lines[i])
        if m:
            kind = m.group(1)
            body_lines = []
            if m.group(2).strip():
                body_lines.append(m.group(2).strip())
            i += 1
            while i < len(lines) and re.match(r"^\s*>", lines[i]):
                body_lines.append(re.sub(r"^\s*>\s?", "", lines[i]))
                i += 1
            css_cls, label = _ALERT_STYLES[kind]
            inner_html = markdown.markdown("\n".join(body_lines).strip(), extensions=["tables", "fenced_code"])
            alert_html = (
                f'<div class="gh-alert gh-alert-{css_cls}">'
                f'<div class="gh-alert-title">{label}</div>'
                f'<div class="gh-alert-body">{inner_html}</div>'
                f'</div>'
            )
            out.append(stash_fn(alert_html))
        else:
            out.append(lines[i])
            i += 1
    return "\n".join(out)

_SCRIPT_TAG_RE = re.compile(r"<\s*/?\s*(script|iframe|object|embed|meta|style|form)\b[^>]*>", re.IGNORECASE)
_EVENT_ATTR_RE = re.compile(r"\s+on[a-z]+\s*=\s*(?:\"[^\"]*\"|'[^']*'|[^\s>]+)", re.IGNORECASE)
_JS_URI_RE = re.compile(r"(href|src)\s*=\s*(['\"])\s*javascript:[^'\"]*\2", re.IGNORECASE)


def _sanitize_rendered_html(rendered: str) -> str:
    """Strips dangerous executable HTML/JS constructs from rendered markdown."""
    if not rendered:
        return ""
    cleaned = _SCRIPT_TAG_RE.sub("", rendered)
    cleaned = _EVENT_ATTR_RE.sub("", cleaned)
    cleaned = _JS_URI_RE.sub(r'\1=\2#\2', cleaned)
    return cleaned


@functools.lru_cache(maxsize=2048)
def _render_markdown_cached(text: str) -> str:
    text = clean_newlines(text, convert_guillemets=False)
    placeholders = {}

    def _stash(val: str) -> str:
        tok = f"XSTASHX{len(placeholders)}XENDX"
        placeholders[tok] = val
        return tok

    # Protect fenced and inline code spans before math parsing or stereotype formatting
    def _stash_fenced(m):
        code_html = markdown.markdown(m.group(0), extensions=["fenced_code"])
        return _stash(code_html)

    text = re.sub(r"```[\s\S]*?```", _stash_fenced, text)
    inline_codes = {}
    def _stash_inline_code(m):
        tok = f"XCODEX{len(inline_codes)}XENDX"
        inline_codes[tok] = f"<code>{html.escape(m.group(1))}</code>"
        return tok
    text = re.sub(r"`([^`\n]+)`", _stash_inline_code, text)

    # Convert display math $$...$$ and valid inline math $...$ before python-markdown mangles _ or *
    def _sub_display_math(m):
        return _stash(f'<div class="math-block">{_latex_to_html(m.group(1))}</div>')
    text = re.sub(r"\$\$([\s\S]*?)\$\$", _sub_display_math, text)

    def _sub_inline_math(m):
        inner = m.group(1)
        if not _is_valid_inline_math(inner):
            return m.group(0)
        return _stash(f'<span class="math-inline">{_latex_to_html(inner)}</span>')
    text = re.sub(r"\$([^\n$]+?)\$", _sub_inline_math, text)

    # Convert UML stereotype delimiters outside protected code/math spans
    text = text.replace("<<", "«").replace(">>", "»")

    # Convert GitHub alerts > [!NOTE], > [!WARNING], etc.
    text = _convert_github_alerts(text, _stash)

    # Standardize bullet symbols and strict indentation
    text = re.sub(r"^[ \t]*•[ \t]+", "- ", text, flags=re.MULTILINE)
    text = re.sub(r"^  ([-*]|\d+\.) ", r"    \1 ", text, flags=re.MULTILINE)
    text = re.sub(r"([^\n])\n([-*]|\d+\.) ", r"\1\n\n\2 ", text)

    rendered = markdown.markdown(text, extensions=["tables", "fenced_code"])
    for tok, val in reversed(list(placeholders.items())):
        rendered = rendered.replace(tok, val)
    for tok, code_html in inline_codes.items():
        rendered = rendered.replace(tok, code_html)
    return _sanitize_rendered_html(rendered)

def render_markdown_html(text: str) -> str:
    if not text:
        return ""
    return _render_markdown_cached(str(text))

def normalize_answer(s: str) -> str:
    if s is None:
        return ""
    s = str(s).strip().lower()
    s = s.strip("'\"`")
    s = s.rstrip(".,;:!? ")
    s = s.lstrip("-*• ")
    s = re.sub(r'\s+', ' ', s)
    return s

def check_answer_match(user_input: str, expected: str, alternatives: list = None) -> bool:
    norm_user = normalize_answer(user_input)
    norm_expected = normalize_answer(expected)
    
    if not norm_user:
        return False
        
    if norm_user == norm_expected:
        return True
        
    all_targets = [norm_expected]
    if "/" in str(expected):
        all_targets.extend([normalize_answer(p) for p in expected.split("/")])
    if "|" in str(expected):
        all_targets.extend([normalize_answer(p) for p in expected.split("|")])
    if alternatives and isinstance(alternatives, list):
        all_targets.extend([normalize_answer(a) for a in alternatives])
        
    if norm_user in all_targets:
        return True
        
    # Check without filler words
    clean_user = re.sub(r'^(the|a|an|it is|it)\s+', '', norm_user)
    for target in all_targets:
        if target:
            clean_target = re.sub(r'^(the|a|an|it is|it)\s+', '', target)
            if clean_user == clean_target:
                return True
                
    # Numeric match (e.g. 181440 == 181,440)
    user_num = re.sub(r'[^0-9.]', '', norm_user)
    expected_num = re.sub(r'[^0-9.]', '', norm_expected)
    if user_num and expected_num and user_num == expected_num:
        return True
        
    return False

MERMAID_KEYWORDS = (
    "graph", "flowchart", "sequencediagram", "classdiagram", 
    "statediagram", "erdiagram", "pie", "gantt", "gitgraph", 
    "journey", "mindmap", "quadrantchart", "xychart", "timeline", "architecture"
)

def is_mermaid_diagram(code: str) -> bool:
    if not code or not isinstance(code, str):
        return False
    stripped = code.strip().lower()
    return any(stripped.startswith(kw) for kw in MERMAID_KEYWORDS)

def render_ascii_diagram(text: str, title: str = "ARCHITECTURAL SCHEMATIC"):
    if not text:
        return
    clean_txt = clean_newlines(str(text), convert_guillemets=False).strip("\n")
    escaped = html.escape(clean_txt).replace("\n", "<br>")
    safe_title = html.escape(str(title))
    card = (
        '<div style="background: #0D0D10; border: 1px solid #222226; border-radius: 8px; overflow: hidden; margin: 14px 0 18px 0;">'
        '<div style="background: #141418; padding: 7px 14px; display: flex; align-items: center; justify-content: space-between; border-bottom: 1px solid #222226;">'
        f'<span style="font-family: \'SF Mono\', Menlo, monospace; font-size: 0.70rem; font-weight: 600; color: #71717A; letter-spacing: 0.08em; text-transform: uppercase;">{safe_title}</span>'
        '<span style="font-family: \'SF Mono\', Menlo, monospace; font-size: 0.68rem; color: #52525B;">TRACE</span>'
        '</div>'
        f'<div style="padding: 16px 20px; margin: 0; color: #D4D4D8; font-family: \'JetBrains Mono\', \'SF Mono\', Menlo, monospace; font-size: 0.86rem; line-height: 1.5; white-space: pre; overflow-x: auto;">{escaped}</div>'
        '</div>'
    )
    st.markdown(card, unsafe_allow_html=True)

def st_mermaid(code: str, height=None):
    if not code or not code.strip():
        return
    cleaned_code = code.strip()
    
    if not is_mermaid_diagram(cleaned_code):
        render_ascii_diagram(cleaned_code)
        return
    
    is_vertical = any(dir_token in cleaned_code for dir_token in ["graph TD", "graph TB", "flowchart TD", "flowchart TB"])
    has_subgraphs = "subgraph" in cleaned_code
    lines = [l for l in cleaned_code.splitlines() if l.strip() and not l.strip().startswith(('classDef', 'class ', 'style '))]
    
    if height is not None and height > 0:
        computed_height = height
    else:
        if is_vertical:
            connections = [l for l in lines if '-->' in l or '-.->' in l or '---' in l]
            tier_estimate = max(3, len(lines) if len(lines) <= 6 else len(connections) + 1)
            if has_subgraphs:
                computed_height = max(280, min(700, len(lines) * 38 + 100))
            else:
                computed_height = max(200, min(600, tier_estimate * 72 + 65))
        else:
            if has_subgraphs:
                computed_height = max(240, min(650, len(lines) * 32 + 90))
            else:
                computed_height = max(90, min(240, len(lines) * 22 + 45))
        
    safe_diagram = re.sub(
        r"<\s*/?\s*(div|script|iframe|object|embed|body|html)\b",
        lambda m: html.escape(m.group(0)),
        cleaned_code,
        flags=re.IGNORECASE,
    )
    htmlcode = f'''
    <!DOCTYPE html>
    <html>
    <head>
      <meta charset="utf-8">
      <style>
        * {{ box-sizing: border-box; }}
        body {{
          margin: 0;
          padding: 8px 12px;
          background-color: transparent;
          overflow-y: auto;
          overflow-x: auto;
        }}
        .mermaid {{
          width: 100%;
          display: flex;
          justify-content: center;
          align-items: center;
        }}
        .mermaid svg {{
          max-width: 100%;
          height: auto;
          max-height: 500px;
        }}
      </style>
      <script src="https://cdn.jsdelivr.net/npm/mermaid@10/dist/mermaid.min.js"></script>
    </head>
    <body>
      <div class="mermaid">
{safe_diagram}
      </div>
      <script>
        mermaid.initialize({{
          startOnLoad: true,
          theme: 'dark',
          flowchart: {{ useMaxWidth: false, htmlLabels: true }},
          themeVariables: {{
            darkMode: true,
            background: '#0D0D10',
            primaryColor: '#18181B',
            primaryTextColor: '#FAFAFA',
            primaryBorderColor: '#3F3F46',
            lineColor: '#71717A',
            secondaryColor: '#111114',
            tertiaryColor: '#18181B'
          }},
          securityLevel: 'strict'
        }});
      </script>
    </body>
    </html>
    '''
    components.html(htmlcode, height=computed_height, scrolling=True)

def inject_master_css():
    st.markdown("""
    <style>
    /* =========================================================================
       ENGINEERING STORY LABS — MINIMALIST INTERACTIVE ENGINEERING SAAS
       Linear + Vercel + Framer + Brilliant inspired tokens:
         Main Background:       #0B0F19
         Primary Surface:       #111827
         Secondary Surface:     #171F2E
         Elevated Surface:      #1C2638
         Primary Accent:        #8178E8
         Secondary Accent:      #A5A0F5
         Primary Text:          #F1F3F8
         Secondary Text:        #A1A8B7
         Muted Text:            #737D90
         Subtle Border:         rgba(255, 255, 255, 0.07)
         Border Hover:          rgba(255, 255, 255, 0.14)
         Success:               #55C69A
         Warning:               #F5B942
         Error:                 #EF6464
       ========================================================================= */

    *, *::before, *::after {
      box-sizing: border-box;
    }

    html, body, [class*="css"] {
      font-family: -apple-system, BlinkMacSystemFont, "Geist", "Inter", "SF Pro Text", "Segoe UI", Roboto, sans-serif;
      -webkit-font-smoothing: antialiased;
      -moz-osx-font-smoothing: grayscale;
      color: #F1F3F8;
    }

    /* Base Canvas — Deep backdrop so floating left dock, static header & main panel pop off the canvas */
    html, body {
      overflow: hidden !important;
      height: 100%;
    }
    .stApp {
      background-color: #070A12;
      background-image:
        radial-gradient(ellipse 75% 40% at 50% -4%, rgba(129, 120, 232, 0.12), transparent 65%),
        radial-gradient(ellipse 45% 35% at 12% 18%, rgba(85, 198, 154, 0.05), transparent 60%);
      color: #F1F3F8;
      height: 100dvh;
      overflow: clip !important;
    }

    [data-testid="stMain"] {
      background: transparent !important;
      padding: 16px 20px 16px 14px !important;
    }

    [data-testid="stMainBlockContainer"],
    .block-container {
      max-width: 1460px !important;
      width: 100% !important;
      background: linear-gradient(170deg, #141B2F 0%, #0E1424 100%) !important;
      border: 1px solid rgba(165, 180, 252, 0.16) !important;
      border-radius: 22px !important;
      padding: 2.0rem 2.4rem 3.2rem !important;
      margin: 0 auto !important;
      box-shadow:
        0 24px 60px -14px rgba(0, 0, 0, 0.80),
        0 0 36px rgba(129, 120, 232, 0.08),
        inset 0 1px 0 rgba(255, 255, 255, 0.08) !important;
      transition: border-color 260ms ease, box-shadow 260ms ease, padding 180ms ease !important;
    }
    [data-testid="stMainBlockContainer"]:hover {
      border-color: rgba(165, 160, 245, 0.30) !important;
      box-shadow:
        0 28px 68px -14px rgba(0, 0, 0, 0.86),
        0 0 46px rgba(129, 120, 232, 0.14),
        inset 0 1px 0 rgba(255, 255, 255, 0.12) !important;
    }

    /* =========================================================================
       FLOATING DETACHED HEADER + INDEPENDENT SCROLLING LOWER WORKSPACE PANEL
       ========================================================================= */
    [data-testid="stMain"]:has(.workspace-body-panel-anchor) {
      height: 100dvh !important;
      max-height: 100dvh !important;
      overflow: clip !important;
      display: flex !important;
      flex-direction: column !important;
      align-items: center !important;
      padding: 16px 20px 16px 14px !important;
    }

    [data-testid="stMainBlockContainer"]:has(.workspace-body-panel-anchor) {
      background: transparent !important;
      border: none !important;
      box-shadow: none !important;
      border-radius: 0 !important;
      padding: 0 !important;
      margin: 0 auto !important;
      height: 100% !important;
      max-height: 100% !important;
      min-height: 0 !important;
      flex: 1 1 0% !important;
      display: flex !important;
      flex-direction: column !important;
      overflow: visible !important;
    }
    [data-testid="stMainBlockContainer"]:has(.workspace-body-panel-anchor):hover {
      border-color: transparent !important;
      box-shadow: none !important;
    }

    [data-testid="stMainBlockContainer"]:has(.workspace-body-panel-anchor) > [data-testid="stVerticalBlock"] {
      display: flex !important;
      flex-direction: column !important;
      flex: 1 1 0% !important;
      height: 100% !important;
      max-height: 100% !important;
      min-height: 0 !important;
      gap: 0 !important;
      overflow: visible !important;
    }

    /* Hide zero-height CSS/anchor containers so they never create stray gaps */
    [data-testid="stMainBlockContainer"]:has(.workspace-body-panel-anchor) > [data-testid="stVerticalBlock"] > [data-testid="stElementContainer"]:has(style),
    [data-testid="stElementContainer"]:has(.workspace-body-panel-anchor),
    [data-testid="stElementContainer"]:has(.top-header-panel-anchor) {
      display: none !important;
      margin: 0 !important;
      padding: 0 !important;
      height: 0 !important;
    }

    /* Streamlit 1.67 stLayoutWrapper around Surface 1 & Surface 2 */
    [data-testid="stLayoutWrapper"]:has(> [data-testid="stVerticalBlock"] > [data-testid="stElementContainer"] .top-header-panel-anchor) {
      flex: 0 0 auto !important;
      width: 100% !important;
      margin: 0 0 14px 0 !important;
      overflow: visible !important;
      z-index: 10;
    }
    [data-testid="stLayoutWrapper"]:has(> [data-testid="stVerticalBlock"] > [data-testid="stElementContainer"] .workspace-body-panel-anchor) {
      flex: 1 1 0% !important;
      min-height: 0 !important;
      height: 100% !important;
      max-height: 100% !important;
      width: 100% !important;
      display: flex !important;
      flex-direction: column !important;
      overflow: visible !important;
      margin: 0 !important;
    }

    /* Surface 1: Static Detached Top Header */
    [data-testid="stVerticalBlock"]:has(> [data-testid="stElementContainer"] .top-header-panel-anchor) {
      flex: 0 0 auto !important;
      background: linear-gradient(165deg, #1A233A 0%, #12182B 100%) !important;
      border: 1px solid rgba(165, 180, 252, 0.22) !important;
      border-radius: 20px !important;
      padding: 16px 22px !important;
      margin: 0 !important;
      box-shadow:
        0 18px 40px -12px rgba(0, 0, 0, 0.72),
        0 0 26px rgba(129, 120, 232, 0.09),
        inset 0 1px 0 rgba(255, 255, 255, 0.10) !important;
      transition: border-color 240ms ease, box-shadow 240ms ease, transform 240ms cubic-bezier(0.34, 1.56, 0.64, 1) !important;
      z-index: 10;
    }
    [data-testid="stVerticalBlock"]:has(> [data-testid="stElementContainer"] .top-header-panel-anchor):hover {
      border-color: rgba(165, 160, 245, 0.44) !important;
      box-shadow:
        0 22px 48px -12px rgba(0, 0, 0, 0.80),
        0 0 32px rgba(129, 120, 232, 0.16),
        inset 0 1px 0 rgba(255, 255, 255, 0.14) !important;
    }
    [data-testid="stVerticalBlock"]:has(> [data-testid="stElementContainer"] .top-header-panel-anchor) [data-testid="stMarkdownContainer"] {
      margin-bottom: 0 !important;
    }

    /* Surface 2: Independent Lower Content Panel (Full 4-sided border + internal scroll) */
    [data-testid="stVerticalBlock"]:has(> [data-testid="stElementContainer"] .workspace-body-panel-anchor) {
      flex: 1 1 0% !important;
      min-height: 0 !important;
      height: 100% !important;
      max-height: 100% !important;
      overflow-y: auto !important;
      overflow-x: hidden !important;
      scroll-behavior: smooth !important;
      scrollbar-width: none !important;
      -ms-overflow-style: none !important;
      background: linear-gradient(170deg, #141C31 0%, #0E1424 100%) !important;
      border: 1px solid rgba(165, 180, 252, 0.18) !important;
      border-radius: 22px !important;
      padding: 24px 24px 32px 24px !important;
      margin: 0 !important;
      box-shadow:
        0 24px 58px -14px rgba(0, 0, 0, 0.82),
        0 0 36px rgba(129, 120, 232, 0.08),
        inset 0 1px 0 rgba(255, 255, 255, 0.08) !important;
      transition: border-color 260ms ease, box-shadow 260ms ease !important;
    }
    [data-testid="stVerticalBlock"]:has(> [data-testid="stElementContainer"] .workspace-body-panel-anchor)::-webkit-scrollbar {
      display: none !important;
      width: 0 !important;
      height: 0 !important;
    }
    [data-testid="stVerticalBlock"]:has(> [data-testid="stElementContainer"] .workspace-body-panel-anchor) > * {
      flex-shrink: 0 !important;
    }
    [data-testid="stVerticalBlock"]:has(> [data-testid="stElementContainer"] .workspace-body-panel-anchor):hover {
      border-color: rgba(165, 160, 245, 0.34) !important;
      box-shadow:
        0 28px 66px -14px rgba(0, 0, 0, 0.88),
        0 0 46px rgba(129, 120, 232, 0.14),
        inset 0 1px 0 rgba(255, 255, 255, 0.12) !important;
    }
    /* Symmetrical 24px outer, center, and row-to-row gaps for all card grids inside Surface 2 */
    [data-testid="stHorizontalBlock"]:has(.subject-card-body),
    [data-testid="stHorizontalBlock"]:has(.case-card-body),
    [data-testid="stHorizontalBlock"]:has(.quick-search-card-body),
    [data-testid="stHorizontalBlock"]:has(.pillar-card),
    [data-testid="stHorizontalBlock"]:has(.method-card) {
      gap: 24px !important;
    }
    [data-testid="stLayoutWrapper"]:has(.subject-card-body) + [data-testid="stLayoutWrapper"]:has(.subject-card-body),
    [data-testid="stLayoutWrapper"]:has(.case-card-body) + [data-testid="stLayoutWrapper"]:has(.case-card-body),
    [data-testid="stLayoutWrapper"]:has(.quick-search-card-body) + [data-testid="stLayoutWrapper"]:has(.quick-search-card-body) {
      margin-top: 8px !important;
    }

    @media (max-width: 900px) {
      [data-testid="stMain"]:has(.workspace-body-panel-anchor) {
        padding: 10px 12px !important;
      }
      [data-testid="stLayoutWrapper"]:has(> [data-testid="stVerticalBlock"] > [data-testid="stElementContainer"] .top-header-panel-anchor) {
        margin-bottom: 10px !important;
      }
      [data-testid="stVerticalBlock"]:has(> [data-testid="stElementContainer"] .top-header-panel-anchor) {
        padding: 12px 14px !important;
        border-radius: 16px !important;
      }
      [data-testid="stVerticalBlock"]:has(> [data-testid="stElementContainer"] .workspace-body-panel-anchor) {
        padding: 16px 18px 24px 18px !important;
        border-radius: 18px !important;
      }
    }

    /* Sidebar Chrome — Floating Elevated Dock (Streamlit 1.67 data-collapsed + legacy fallback) */
    section[data-testid="stSidebar"],
    [data-testid="stSidebar"] {
      background: transparent !important;
      background-color: transparent !important;
      border-right: none !important;
      box-shadow: none !important;
      transition: min-width 220ms cubic-bezier(0.34, 1.56, 0.64, 1), width 220ms cubic-bezier(0.34, 1.56, 0.64, 1);
    }
    [data-testid="stSidebarResizeHandle"] {
      background: transparent !important;
      border: none !important;
      opacity: 0 !important;
    }
    section[data-testid="stSidebar"][data-collapsed="false"],
    [data-testid="stSidebar"][aria-expanded="true"] {
      min-width: 304px !important;
      max-width: 326px !important;
      padding: 16px 6px 16px 16px !important;
    }
    section[data-testid="stSidebar"][data-collapsed="true"],
    [data-testid="stSidebar"][aria-expanded="false"] {
      min-width: 0 !important;
      width: 0 !important;
      margin-left: 0 !important;
      padding: 0 !important;
      border-right: none !important;
      overflow: hidden !important;
    }
    section[data-testid="stSidebar"][data-collapsed="false"] > [data-testid="stSidebarContent"],
    [data-testid="stSidebar"][aria-expanded="true"] > div:first-child,
    [data-testid="stSidebar"][aria-expanded="true"] [data-testid="stSidebarContent"] {
      background: linear-gradient(165deg, #1E2842 0%, #141C30 100%) !important;
      border: 1px solid rgba(165, 160, 245, 0.22) !important;
      border-radius: 20px !important;
      padding: 14px 16px 16px 16px !important;
      height: calc(100dvh - 32px) !important;
      overflow-y: auto !important;
      scrollbar-gutter: auto !important;
      scrollbar-width: none !important;
      -ms-overflow-style: none !important;
      box-shadow:
        0 24px 52px -12px rgba(0, 0, 0, 0.78),
        0 0 32px rgba(129, 120, 232, 0.10),
        inset 0 1px 0 rgba(255, 255, 255, 0.10) !important;
      transition:
        box-shadow 260ms ease,
        border-color 220ms ease;
    }
    [data-testid="stSidebarHeader"] {
      height: 22px !important;
      min-height: 0 !important;
      margin-bottom: 2px !important;
      padding: 0 !important;
    }
    [data-testid="stSidebarUserContent"] {
      padding: 0 !important;
    }
    [data-testid="stSidebarUserContent"] [data-testid="stVerticalBlock"] {
      gap: 8px !important;
    }
    [data-testid="stSidebarUserContent"] [data-testid="stElementContainer"]:not(:has(style)),
    [data-testid="stSidebarUserContent"] [data-testid="stMarkdown"],
    [data-testid="stSidebarUserContent"] [data-testid="stMarkdownContainer"],
    [data-testid="stSidebarUserContent"] [data-testid="stCaptionContainer"] {
      margin-bottom: 0 !important;
    }
    [data-testid="stSidebarUserContent"] hr {
      margin: 4px 0 !important;
      border-color: rgba(255, 255, 255, 0.08) !important;
    }
    section[data-testid="stSidebar"][data-collapsed="false"] > [data-testid="stSidebarContent"]::-webkit-scrollbar,
    [data-testid="stSidebar"] [data-testid="stSidebarContent"]::-webkit-scrollbar {
      display: none !important;
      width: 0 !important;
      height: 0 !important;
    }
    section[data-testid="stSidebar"][data-collapsed="false"] > [data-testid="stSidebarContent"]:hover,
    [data-testid="stSidebar"][aria-expanded="true"] > div:first-child:hover {
      border-color: rgba(165, 160, 245, 0.46) !important;
      box-shadow:
        0 28px 60px -12px rgba(0, 0, 0, 0.85),
        0 0 38px rgba(129, 120, 232, 0.20),
        inset 0 1px 0 rgba(255, 255, 255, 0.15) !important;
    }
    [data-testid="stSidebarNav"] { display: none; }
    header[data-testid="stHeader"],
    [data-testid="stToolbar"] {
      background: transparent !important;
      height: 0 !important;
      min-height: 0 !important;
      overflow: visible !important;
      pointer-events: none !important;
    }
    [data-testid="stToolbar"] > div {
      pointer-events: none !important;
    }
    [data-testid="stToolbar"] > div > div:not(:has([data-testid="stExpandSidebarButton"])),
    #MainMenu, footer, [data-testid="stMainMenu"], [data-testid="stAppDeployButton"],
    [data-testid="stToolbarActions"], [data-testid="stDecoration"], [data-testid="stStatusWidget"] {
      display: none !important;
    }
    [data-testid="stExpandSidebarButton"],
    [data-testid="collapsedControl"] button {
      pointer-events: auto !important;
      position: fixed !important;
      top: 16px !important;
      left: 14px !important;
      z-index: 100001 !important;
      width: 42px !important;
      height: 42px !important;
      border-radius: 14px !important;
      background: linear-gradient(165deg, #1E2842 0%, #141C30 100%) !important;
      border: 1px solid rgba(165, 160, 245, 0.30) !important;
      color: #E2E8F0 !important;
      display: flex !important;
      align-items: center !important;
      justify-content: center !important;
      box-shadow:
        0 14px 30px -8px rgba(0, 0, 0, 0.72),
        0 0 20px rgba(129, 120, 232, 0.14),
        inset 0 1px 0 rgba(255, 255, 255, 0.12) !important;
      transition: transform 240ms cubic-bezier(0.34, 1.56, 0.64, 1), border-color 200ms ease, box-shadow 220ms ease !important;
    }
    [data-testid="stExpandSidebarButton"]:hover,
    [data-testid="collapsedControl"] button:hover {
      transform: translateY(-2px) scale(1.04) !important;
      border-color: rgba(165, 160, 245, 0.60) !important;
      color: #FFFFFF !important;
      box-shadow:
        0 18px 36px -8px rgba(0, 0, 0, 0.80),
        0 0 26px rgba(129, 120, 232, 0.28),
        inset 0 1px 0 rgba(255, 255, 255, 0.16) !important;
    }
    .stApp:has(section[data-testid="stSidebar"][data-collapsed="true"]) [data-testid="stMain"]:has(.workspace-body-panel-anchor),
    .stApp:has([data-testid="stSidebar"][aria-expanded="false"]) [data-testid="stMain"]:has(.workspace-body-panel-anchor) {
      padding-left: 66px !important;
    }
    @media (max-width: 900px) {
      [data-testid="stExpandSidebarButton"],
      [data-testid="collapsedControl"] button {
        top: 10px !important;
        left: 10px !important;
        width: 38px !important;
        height: 38px !important;
        border-radius: 12px !important;
      }
      .stApp:has(section[data-testid="stSidebar"][data-collapsed="true"]) [data-testid="stMain"]:has(.workspace-body-panel-anchor),
      .stApp:has([data-testid="stSidebar"][aria-expanded="false"]) [data-testid="stMain"]:has(.workspace-body-panel-anchor) {
        padding-left: 56px !important;
      }
    }

    /* Keyframes for gentle ambient float and entrance */
    @keyframes softFloat {
      0%, 100% { transform: translateY(0px); }
      50% { transform: translateY(-5px); }
    }
    @keyframes cardRiseIn {
      from { opacity: 0; transform: translateY(8px); }
      to { opacity: 1; transform: translateY(0); }
    }

    /* Restrained Bordered Containers (Streamlit 1.67 + legacy fallback) */
    [data-testid="stVerticalBlockBorderWrapper"],
    [data-testid="stVerticalBlock"]:has(> [data-testid="stElementContainer"] .stage-vis-body) {
      background: linear-gradient(160deg, #1E2842 0%, #172035 100%) !important;
      border: 1px solid rgba(165, 180, 252, 0.16) !important;
      border-radius: 16px !important;
      padding: 22px 24px !important;
      box-shadow: 0 12px 28px -10px rgba(0, 0, 0, 0.45), inset 0 1px 0 rgba(255, 255, 255, 0.08) !important;
      transition:
        transform 280ms cubic-bezier(0.34, 1.56, 0.64, 1),
        border-color 220ms ease,
        box-shadow 220ms ease,
        background 220ms ease !important;
    }
    [data-testid="stVerticalBlock"]:has(> [data-testid="stElementContainer"] .stage-vis-body):hover {
      border-color: rgba(165, 160, 245, 0.42) !important;
      box-shadow: 0 18px 36px -10px rgba(0, 0, 0, 0.55), 0 0 18px rgba(129, 120, 232, 0.12), inset 0 1px 0 rgba(255, 255, 255, 0.11) !important;
    }

    /* Buttons — Springy Bouncy Hover & Tactile Feedback */
    .stButton > button,
    .stFormSubmitButton > button,
    [data-testid="stPopover"] > button,
    [data-testid="stPopoverButton"] {
      background: linear-gradient(180deg, #212B44 0%, #182035 100%);
      border: 1px solid rgba(165, 180, 252, 0.18);
      color: #F1F3F8;
      border-radius: 10px;
      font-weight: 500;
      font-size: 0.84rem;
      padding: 8px 16px;
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
      max-width: 100%;
      min-height: 40px;
      box-shadow: 0 4px 10px rgba(0, 0, 0, 0.25), inset 0 1px 0 rgba(255, 255, 255, 0.08);
      transition:
        transform 260ms cubic-bezier(0.34, 1.56, 0.64, 1),
        background 180ms ease,
        border-color 180ms ease,
        box-shadow 220ms ease;
    }
    .stButton > button:hover,
    .stFormSubmitButton > button:hover,
    [data-testid="stPopover"] > button:hover,
    [data-testid="stPopoverButton"]:hover {
      background: linear-gradient(180deg, #2A3656 0%, #1F2943 100%);
      border-color: rgba(165, 160, 245, 0.45);
      color: #FFFFFF;
      transform: translateY(-3px) scale(1.015);
      box-shadow: 0 10px 22px -4px rgba(0, 0, 0, 0.45), 0 0 14px rgba(129, 120, 232, 0.22);
    }
    .stButton > button:active,
    .stFormSubmitButton > button:active,
    [data-testid="stPopover"] > button:active,
    [data-testid="stPopoverButton"]:active {
      transform: translateY(0px) scale(0.975);
      transition-duration: 90ms;
    }
    [data-testid="stPopoverBody"] {
      background: linear-gradient(165deg, #1E2842 0%, #141C30 100%) !important;
      border: 1px solid rgba(165, 180, 252, 0.24) !important;
      border-radius: 14px !important;
      box-shadow: 0 22px 48px -12px rgba(0, 0, 0, 0.84) !important;
    }
    .stButton > button[kind="primary"],
    .stFormSubmitButton > button[kind="primary"] {
      background: linear-gradient(135deg, #8B82F2 0%, #7369E0 100%);
      border: 1px solid rgba(186, 180, 255, 0.45);
      color: #FFFFFF;
      font-weight: 600;
      box-shadow: 0 6px 16px -4px rgba(129, 120, 232, 0.42), inset 0 1px 0 rgba(255, 255, 255, 0.22);
    }
    .stButton > button[kind="primary"]:hover,
    .stFormSubmitButton > button[kind="primary"]:hover {
      background: linear-gradient(135deg, #9890F7 0%, #7F75EB 100%);
      border-color: #C4BFFA;
      color: #FFFFFF;
      transform: translateY(-3px) scale(1.02);
      box-shadow: 0 12px 26px -4px rgba(129, 120, 232, 0.55), inset 0 1px 0 rgba(255, 255, 255, 0.28);
    }
    .stButton > button[kind="primary"]:active,
    .stFormSubmitButton > button[kind="primary"]:active {
      transform: translateY(0px) scale(0.975);
    }

    /* Inputs, Selects & Textareas */
    [data-baseweb="input"], [data-baseweb="select"] {
      background-color: #111827 !important;
      border-color: rgba(255, 255, 255, 0.09) !important;
      border-radius: 8px !important;
      color: #F1F3F8 !important;
    }
    input, textarea {
      color: #F1F3F8 !important;
    }

    /* Floating Hover Card System */
    .floating-card,
    .pillar-card,
    .subject-deck-card,
    .case-catalog-card,
    .method-card {
      background: linear-gradient(160deg, #1E2842 0%, #172035 100%);
      border: 1px solid rgba(165, 180, 252, 0.16);
      border-radius: 14px;
      box-shadow: 0 10px 26px -8px rgba(0, 0, 0, 0.45), inset 0 1px 0 rgba(255, 255, 255, 0.08);
      transition:
        transform 280ms cubic-bezier(0.34, 1.56, 0.64, 1),
        box-shadow 260ms ease,
        border-color 220ms ease,
        background 220ms ease;
    }

    .floating-card:hover,
    .pillar-card:hover,
    .subject-deck-card:hover,
    .case-catalog-card:hover,
    .method-card:hover {
      transform: translateY(-7px) scale(1.012);
      background: linear-gradient(160deg, #273456 0%, #1D2844 100%);
      border-color: rgba(165, 160, 245, 0.52);
      box-shadow: 0 24px 44px -10px rgba(0, 0, 0, 0.6), 0 0 22px rgba(129, 120, 232, 0.18), inset 0 1px 0 rgba(255, 255, 255, 0.14);
    }

    @media (prefers-reduced-motion: reduce) {
      *, *::before, *::after {
        animation-duration: 0.01ms !important;
        animation-iteration-count: 1 !important;
        transition-duration: 0.01ms !important;
        transform: none !important;
      }
    }

    /* Top Navigation Shell */
    .top-nav-divider {
      height: 1px;
      width: 100%;
      background: rgba(255, 255, 255, 0.07);
      margin: 6px 0 8px 0;
    }
    .nav-xp-wrap {
      display: flex;
      justify-content: flex-end;
      align-items: center;
      width: 100%;
    }
    .master-brand,
    a.master-brand,
    a.master-brand:hover,
    [data-testid="stMarkdownContainer"] a.master-brand {
      display: flex;
      align-items: center;
      gap: 12px;
      text-decoration: none !important;
      cursor: pointer;
    }
    a.master-brand * {
      text-decoration: none !important;
    }
    .master-brand:hover .brand-title {
      color: #A5A0F5;
    }
    .thapar-brand-logo-wrap {
      width: 44px;
      height: 44px;
      border-radius: 9px;
      background: #FFFFFF;
      display: flex;
      align-items: center;
      justify-content: center;
      padding: 3px 5px;
      box-shadow: 0 2px 8px rgba(0, 0, 0, 0.25);
      flex-shrink: 0;
    }
    .thapar-brand-logo-img {
      max-width: 100%;
      max-height: 100%;
      object-fit: contain;
      display: block;
    }
    .brand-mark {
      width: 36px;
      height: 36px;
      border-radius: 8px;
      background: #111827;
      border: 1px solid rgba(255, 255, 255, 0.08);
      display: flex;
      align-items: center;
      justify-content: center;
      flex-shrink: 0;
    }
    .brand-title {
      font-weight: 600;
      font-size: 1.05rem;
      letter-spacing: -0.02em;
      color: #F1F3F8;
      line-height: 1.15;
    }
    .brand-subtitle {
      font-size: 0.75rem;
      font-weight: 400;
      color: #A1A8B7;
      letter-spacing: 0.01em;
      margin-top: 2px;
    }
    .nav-xp-badge {
      display: inline-flex;
      align-items: center;
      width: fit-content;
      gap: 10px;
      background: #111827;
      border: 1px solid rgba(255, 255, 255, 0.08);
      padding: 6px 14px;
      border-radius: 8px;
      white-space: nowrap;
      font-variant-numeric: tabular-nums;
    }
    .xp-points {
      color: #A5A0F5;
      font-family: 'JetBrains Mono', 'SF Mono', Menlo, monospace;
      font-weight: 600;
      font-size: 0.85rem;
      white-space: nowrap;
    }
    .xp-rank {
      color: #F1F3F8;
      font-size: 0.78rem;
      font-weight: 500;
      border-left: 1px solid rgba(255, 255, 255, 0.08);
      padding-left: 10px;
      white-space: nowrap;
    }
    .xp-user-tag {
      color: #737D90;
      font-family: 'JetBrains Mono', 'SF Mono', Menlo, monospace;
      font-size: 0.74rem;
      border-left: 1px solid rgba(255, 255, 255, 0.08);
      padding-left: 10px;
      white-space: nowrap;
    }

    /* Workspace Dashboard Header & Telemetry */
    .hub-header-strip {
      background: linear-gradient(160deg, #1E2842 0%, #172035 100%);
      border: 1px solid rgba(165, 180, 252, 0.16);
      border-radius: 16px;
      padding: 26px 30px;
      margin-bottom: 22px;
      display: flex;
      align-items: center;
      justify-content: space-between;
      flex-wrap: wrap;
      gap: 20px;
      box-shadow: 0 12px 30px -10px rgba(0, 0, 0, 0.45), inset 0 1px 0 rgba(255, 255, 255, 0.08);
      transition: transform 260ms cubic-bezier(0.34, 1.56, 0.64, 1), border-color 220ms ease, box-shadow 220ms ease;
    }
    .hub-header-strip:hover {
      border-color: rgba(165, 160, 245, 0.35);
    }
    .hub-header-title {
      font-size: 1.55rem;
      font-weight: 700;
      letter-spacing: -0.025em;
      color: #F1F3F8;
      margin: 0 0 4px 0;
    }
    .hub-header-sub {
      font-size: 0.90rem;
      color: #A1A8B7;
      margin: 0;
      max-width: 640px;
      line-height: 1.5;
    }
    .hub-stat-bar {
      display: flex;
      align-items: stretch;
      background: #0B0F19;
      border: 1px solid rgba(255, 255, 255, 0.07);
      border-radius: 8px;
      overflow: hidden;
      font-variant-numeric: tabular-nums;
    }
    .hub-stat-item {
      padding: 10px 18px;
      border-right: 1px solid rgba(255, 255, 255, 0.07);
      min-width: 108px;
    }
    .hub-stat-item:last-child {
      border-right: none;
    }
    .hub-stat-label {
      font-size: 0.68rem;
      font-weight: 600;
      color: #737D90;
      letter-spacing: 0.04em;
    }
    .hub-stat-value {
      font-family: 'JetBrains Mono', 'SF Mono', Menlo, monospace;
      font-size: 1.05rem;
      font-weight: 600;
      color: #F1F3F8;
      margin-top: 2px;
    }
      letter-spacing: 0.06em;
    }
    .hub-stat-value {
      font-family: 'JetBrains Mono', 'SF Mono', Menlo, monospace;
      font-size: 1.05rem;
      font-weight: 700;
      color: #F8FAFC;
      margin-top: 2px;
    }

    /* Rank Progress Strip */
    .rank-strip {
      background: linear-gradient(90deg, rgba(129, 120, 232, 0.12), rgba(17, 24, 39, 0.85) 60%);
      border: 1px solid rgba(255, 255, 255, 0.07);
      border-radius: 10px;
      padding: 14px 20px;
      margin: 0 0 16px 0;
      display: flex;
      align-items: center;
      justify-content: space-between;
      flex-wrap: wrap;
      gap: 14px;
    }
    .rank-meta {
      display: flex;
      align-items: center;
      gap: 10px;
      font-size: 0.86rem;
      color: #F1F3F8;
    }
    .rank-badge-pill {
      font-family: 'JetBrains Mono', 'SF Mono', Menlo, monospace;
      font-size: 0.72rem;
      font-weight: 700;
      color: #A5A0F5;
      background: rgba(129, 120, 232, 0.16);
      border: 1px solid rgba(165, 160, 245, 0.35);
      padding: 3px 9px;
      border-radius: 6px;
      text-transform: uppercase;
      letter-spacing: 0.04em;
    }
    .rank-bar-wrap {
      display: flex;
      align-items: center;
      gap: 10px;
      min-width: 240px;
      flex: 1 1 240px;
      max-width: 380px;
    }
    .rank-bar-outer {
      flex: 1;
      height: 6px;
      background: #1C2638;
      border-radius: 4px;
      overflow: hidden;
    }
    .rank-bar-fill {
      height: 100%;
      background: linear-gradient(90deg, #8178E8, #55C69A);
      border-radius: 4px;
      transition: width 350ms ease;
    }

    /* Multi-Track Live Mastery Ribbon */
    .mastery-ribbon {
      display: grid;
      grid-template-columns: repeat(auto-fill, minmax(118px, 1fr));
      gap: 8px;
      margin: 0 0 16px 0;
    }
    .mastery-seg {
      --seg-color: #8178E8;
      background: linear-gradient(160deg, #1E2842 0%, #172035 100%);
      border: 1px solid rgba(165, 180, 252, 0.16);
      border-radius: 10px;
      padding: 10px 12px;
      box-shadow: 0 4px 12px rgba(0, 0, 0, 0.25);
      transition: border-color 180ms ease, background 180ms ease, transform 240ms cubic-bezier(0.34, 1.56, 0.64, 1), box-shadow 200ms ease;
    }
    .mastery-seg:hover {
      border-color: color-mix(in srgb, var(--seg-color) 65%, rgba(255, 255, 255, 0.22));
      background: linear-gradient(160deg, #273456 0%, #1E2A45 100%);
      transform: translateY(-4px) scale(1.02);
      box-shadow: 0 12px 22px -6px rgba(0, 0, 0, 0.45);
    }
    .mastery-seg-top {
      display: flex;
      justify-content: space-between;
      align-items: center;
      font-size: 0.72rem;
      font-weight: 600;
      color: #F1F3F8;
      margin-bottom: 5px;
      white-space: nowrap;
      overflow: hidden;
    }
    .mastery-seg-bar {
      height: 3px;
      background: #1C2638;
      border-radius: 2px;
      overflow: hidden;
    }
    .mastery-seg-fill {
      height: 100%;
      background: var(--seg-color);
      border-radius: 2px;
    }

    /* Resume Investigation Card */
    .resume-box {
      background: linear-gradient(160deg, #1E2842 0%, #172035 100%);
      border: 1px solid rgba(165, 180, 252, 0.18);
      border-left: 3px solid #8178E8;
      border-radius: 14px;
      padding: 16px 22px;
      box-shadow: 0 10px 24px -8px rgba(0, 0, 0, 0.42);
      transition: transform 260ms cubic-bezier(0.34, 1.56, 0.64, 1), background 180ms ease, border-color 180ms ease, box-shadow 200ms ease;
    }
    .resume-box:hover {
      background: linear-gradient(160deg, #273456 0%, #1E2A45 100%);
      border-color: rgba(165, 160, 245, 0.45);
      transform: translateY(-3px);
      box-shadow: 0 16px 32px -8px rgba(0, 0, 0, 0.55);
    }
    .resume-label {
      font-family: 'JetBrains Mono', 'SF Mono', Menlo, monospace;
      font-size: 0.68rem;
      font-weight: 600;
      color: #A5A0F5;
      text-transform: uppercase;
      letter-spacing: 0.08em;
      margin-bottom: 3px;
    }
    .resume-title {
      font-size: 0.92rem;
      font-weight: 600;
      color: #F8FAFC;
      line-height: 1.35;
    }

    /* Unified Interactive Track Card Containers (Equal Size, Lighter Interior & Bouncy Hover Lift) */
    [data-testid="stVerticalBlockBorderWrapper"]:has(.subject-card-body),
    [data-testid="stVerticalBlock"]:has(> [data-testid="stElementContainer"] .subject-card-body) {
      background: linear-gradient(160deg, #1E2842 0%, #172035 100%) !important;
      border: 1px solid rgba(165, 180, 252, 0.18) !important;
      border-radius: 16px !important;
      padding: 26px 26px 22px 26px !important;
      display: flex !important;
      flex-direction: column !important;
      justify-content: space-between !important;
      min-height: 360px !important;
      height: 100% !important;
      box-shadow: 0 12px 30px -10px rgba(0, 0, 0, 0.48), inset 0 1px 0 rgba(255, 255, 255, 0.09) !important;
      transition:
        transform 280ms cubic-bezier(0.34, 1.56, 0.64, 1),
        box-shadow 260ms ease,
        border-color 220ms ease,
        background 220ms ease !important;
      position: relative !important;
      animation: cardRiseIn 360ms ease-out both;
    }
    [data-testid="stVerticalBlockBorderWrapper"]:has(.subject-card-body):hover,
    [data-testid="stVerticalBlock"]:has(> [data-testid="stElementContainer"] .subject-card-body):hover {
      transform: translateY(-7px) scale(1.012) !important;
      background: linear-gradient(160deg, #273456 0%, #1E2A45 100%) !important;
      border-color: rgba(165, 160, 245, 0.58) !important;
      box-shadow: 0 24px 46px -10px rgba(0, 0, 0, 0.62), 0 0 24px rgba(129, 120, 232, 0.20), inset 0 1px 0 rgba(255, 255, 255, 0.15) !important;
    }
    [data-testid="stVerticalBlockBorderWrapper"]:has(.subject-card-body):active,
    [data-testid="stVerticalBlock"]:has(> [data-testid="stElementContainer"] .subject-card-body):active {
      transform: translateY(-2px) scale(0.995) !important;
    }
    [data-testid="stVerticalBlockBorderWrapper"]:has(.subject-card-body) > div[data-testid="stVerticalBlock"] {
      display: flex !important;
      flex-direction: column !important;
      justify-content: space-between !important;
      height: 100% !important;
      gap: 16px !important;
      border: none !important;
      outline: none !important;
      box-shadow: none !important;
      background: transparent !important;
    }
    [data-testid="stVerticalBlockBorderWrapper"]:has(.subject-card-body) .stButton,
    [data-testid="stVerticalBlock"]:has(> [data-testid="stElementContainer"] .subject-card-body) .stButton {
      margin-top: auto !important;
      padding-top: 12px !important;
      width: 100% !important;
      min-width: 100% !important;
      display: block !important;
    }
    [data-testid="stVerticalBlockBorderWrapper"]:has(.subject-card-body) .stButton > button,
    [data-testid="stVerticalBlock"]:has(> [data-testid="stElementContainer"] .subject-card-body) .stButton > button {
      width: 100% !important;
      min-width: 100% !important;
      min-height: 42px !important;
      background: rgba(17, 24, 39, 0.72) !important;
      border: 1px solid rgba(165, 180, 252, 0.22) !important;
      color: #F8FAFC !important;
      font-weight: 600 !important;
      font-size: 0.84rem !important;
      border-radius: 10px !important;
      padding: 10px 14px !important;
      transition: transform 240ms cubic-bezier(0.34, 1.56, 0.64, 1), background 180ms ease, border-color 180ms ease, color 180ms ease, box-shadow 200ms ease !important;
    }
    [data-testid="stVerticalBlockBorderWrapper"]:has(.subject-card-body) .stButton > button:hover,
    [data-testid="stVerticalBlock"]:has(> [data-testid="stElementContainer"] .subject-card-body) .stButton > button:hover {
      background: linear-gradient(135deg, #8B82F2 0%, #7369E0 100%) !important;
      border-color: #B4AEFA !important;
      color: #FFFFFF !important;
      transform: translateY(-2px) scale(1.015) !important;
      box-shadow: 0 10px 22px -4px rgba(129, 120, 232, 0.45) !important;
    }

    .subject-card-body {
      display: flex;
      flex-direction: column;
      flex: 1;
      justify-content: space-between;
      min-height: 235px;
      gap: 12px;
      border: none !important;
      outline: none !important;
      box-shadow: none !important;
      background: transparent !important;
    }
    .subject-card-top {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
      margin-bottom: 12px;
    }
    .subject-card-xp {
      font-family: 'JetBrains Mono', 'SF Mono', Menlo, monospace;
      font-size: 0.74rem;
      font-weight: 600;
      color: #B9B4FA;
      background: rgba(129, 120, 232, 0.16);
      border: 1px solid rgba(165, 160, 245, 0.30);
      padding: 3px 9px;
      border-radius: 6px;
      white-space: nowrap;
    }
    .subject-track-meta {
      display: inline-flex;
      align-items: center;
      gap: 8px;
      font-family: 'JetBrains Mono', 'SF Mono', Menlo, monospace;
      font-size: 0.72rem;
      font-weight: 500;
      color: #94A3B8;
      letter-spacing: 0.04em;
    }
    .track-dot {
      width: 7px;
      height: 7px;
      border-radius: 50%;
      display: inline-block;
      flex-shrink: 0;
    }
    .subject-card-title {
      font-size: 1.18rem;
      font-weight: 600;
      letter-spacing: -0.02em;
      color: #F8FAFC;
      line-height: 1.35;
      margin: 4px 0 8px 0;
      min-height: 28px;
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
    }
    .subject-card-tagline {
      color: #BCC6DA;
      font-size: 0.87rem;
      line-height: 1.55;
      height: 44px;
      overflow: hidden;
      display: -webkit-box;
      -webkit-line-clamp: 2;
      -webkit-box-orient: vertical;
      margin-bottom: 12px;
    }
    .tag-container {
      display: flex;
      flex-wrap: wrap;
      gap: 7px;
      min-height: 28px;
      margin-bottom: 14px;
    }
    .tag-pill {
      background: rgba(11, 15, 25, 0.58);
      border: 1px solid rgba(255, 255, 255, 0.11);
      color: #CBD5E1;
      font-size: 0.70rem;
      font-weight: 500;
      padding: 3px 9px;
      border-radius: 6px;
      white-space: nowrap;
    }
    .card-progress-labels {
      display: flex;
      justify-content: space-between;
      align-items: center;
      font-size: 0.73rem;
      color: #94A3B8;
      font-family: 'JetBrains Mono', 'SF Mono', Menlo, monospace;
      margin-bottom: 6px;
    }
    .subject-meta-footer {
      border-top: 1px solid rgba(255, 255, 255, 0.09);
      padding-top: 14px;
      margin-top: auto;
    }

    /* Fallback Subject Deck Card (when container border not applied) */
    .subject-deck-card {
      --track-accent: #8178E8;
      background: #111827;
      border: 1px solid rgba(255, 255, 255, 0.07);
      border-radius: 12px;
      padding: 22px 22px;
      display: flex;
      flex-direction: column;
      justify-content: space-between;
      gap: 12px;
      min-height: 220px;
      height: auto;
      box-shadow: 0 4px 16px rgba(0, 0, 0, 0.2);
    }
    .subject-deck-card .subject-icon {
      font-size: 1.25rem;
      line-height: 1;
      display: inline-flex;
      align-items: center;
      justify-content: center;
      width: 38px;
      height: 38px;
      border-radius: 8px;
      background: #171F2E;
      border: 1px solid rgba(255, 255, 255, 0.08);
      flex-shrink: 0;
    }

    /* Discipline Catalog Header */
    .catalog-header {
      background: linear-gradient(160deg, #1E2842 0%, #172035 100%);
      border: 1px solid rgba(165, 180, 252, 0.18);
      border-radius: 16px;
      padding: 24px 28px;
      margin-bottom: 22px;
      display: flex;
      justify-content: space-between;
      align-items: center;
      flex-wrap: wrap;
      gap: 18px;
      box-shadow: 0 12px 28px -10px rgba(0, 0, 0, 0.45), inset 0 1px 0 rgba(255, 255, 255, 0.08);
    }
    .catalog-header-meta {
      display: inline-flex;
      align-items: center;
      gap: 8px;
      font-family: 'JetBrains Mono', 'SF Mono', Menlo, monospace;
      font-size: 0.71rem;
      font-weight: 500;
      color: #737D90;
      letter-spacing: 0.04em;
      margin-bottom: 6px;
    }
    .catalog-header-title {
      font-size: 1.48rem;
      font-weight: 700;
      letter-spacing: -0.02em;
      color: #F1F3F8;
      margin: 0 0 4px 0;
    }
    .catalog-header-sub {
      font-size: 0.90rem;
      color: #A1A8B7;
      margin: 0;
      max-width: 720px;
      line-height: 1.5;
    }

    /* Unified Case Catalog Cards (Equal Size, Lighter Interior, Spacious & Bouncy Hover) */
    [data-testid="stVerticalBlockBorderWrapper"]:has(.case-card-body),
    [data-testid="stVerticalBlock"]:has(> [data-testid="stElementContainer"] .case-card-body) {
      background: linear-gradient(160deg, #1E2842 0%, #172035 100%) !important;
      border: 1px solid rgba(165, 180, 252, 0.18) !important;
      border-radius: 16px !important;
      padding: 24px 26px 22px 26px !important;
      display: flex !important;
      flex-direction: column !important;
      justify-content: space-between !important;
      min-height: 312px !important;
      height: 100% !important;
      box-shadow: 0 12px 30px -10px rgba(0, 0, 0, 0.48), inset 0 1px 0 rgba(255, 255, 255, 0.09) !important;
      transition:
        transform 280ms cubic-bezier(0.34, 1.56, 0.64, 1),
        box-shadow 260ms ease,
        border-color 220ms ease,
        background 220ms ease !important;
      position: relative !important;
      animation: cardRiseIn 360ms ease-out both;
    }
    [data-testid="stVerticalBlockBorderWrapper"]:has(.case-card-body):hover,
    [data-testid="stVerticalBlock"]:has(> [data-testid="stElementContainer"] .case-card-body):hover {
      transform: translateY(-7px) scale(1.012) !important;
      background: linear-gradient(160deg, #273456 0%, #1E2A45 100%) !important;
      border-color: rgba(165, 160, 245, 0.58) !important;
      box-shadow: 0 24px 46px -10px rgba(0, 0, 0, 0.62), 0 0 24px rgba(129, 120, 232, 0.20), inset 0 1px 0 rgba(255, 255, 255, 0.15) !important;
    }
    [data-testid="stVerticalBlockBorderWrapper"]:has(.case-card-body):active,
    [data-testid="stVerticalBlock"]:has(> [data-testid="stElementContainer"] .case-card-body):active {
      transform: translateY(-2px) scale(0.995) !important;
    }
    [data-testid="stVerticalBlockBorderWrapper"]:has(.case-card-body) > div[data-testid="stVerticalBlock"] {
      display: flex !important;
      flex-direction: column !important;
      justify-content: space-between !important;
      height: 100% !important;
      gap: 16px !important;
      border: none !important;
      outline: none !important;
      box-shadow: none !important;
      background: transparent !important;
    }
    [data-testid="stVerticalBlockBorderWrapper"]:has(.case-card-body) .stButton,
    [data-testid="stVerticalBlock"]:has(> [data-testid="stElementContainer"] .case-card-body) .stButton {
      margin-top: auto !important;
      padding-top: 12px !important;
      width: 100% !important;
      min-width: 100% !important;
      display: block !important;
    }
    [data-testid="stVerticalBlockBorderWrapper"]:has(.case-card-body) .stButton > button,
    [data-testid="stVerticalBlock"]:has(> [data-testid="stElementContainer"] .case-card-body) .stButton > button {
      width: 100% !important;
      min-width: 100% !important;
      min-height: 42px !important;
      background: rgba(17, 24, 39, 0.72) !important;
      border: 1px solid rgba(165, 180, 252, 0.22) !important;
      color: #F8FAFC !important;
      font-weight: 600 !important;
      font-size: 0.84rem !important;
      border-radius: 10px !important;
      padding: 10px 14px !important;
      transition: transform 240ms cubic-bezier(0.34, 1.56, 0.64, 1), background 180ms ease, border-color 180ms ease, color 180ms ease, box-shadow 200ms ease !important;
    }
    [data-testid="stVerticalBlockBorderWrapper"]:has(.case-card-body) .stButton > button:hover,
    [data-testid="stVerticalBlock"]:has(> [data-testid="stElementContainer"] .case-card-body) .stButton > button:hover {
      background: linear-gradient(135deg, #8B82F2 0%, #7369E0 100%) !important;
      border-color: #B4AEFA !important;
      color: #FFFFFF !important;
      transform: translateY(-2px) scale(1.015) !important;
      box-shadow: 0 10px 22px -4px rgba(129, 120, 232, 0.45) !important;
    }
    [data-testid="stVerticalBlock"]:has(> [data-testid="stElementContainer"] .case-card-body) .stButton > button[kind="primary"] {
      background: linear-gradient(135deg, #8B82F2 0%, #7369E0 100%) !important;
      border-color: rgba(196, 191, 250, 0.48) !important;
      color: #FFFFFF !important;
      box-shadow: 0 6px 16px -4px rgba(129, 120, 232, 0.42), inset 0 1px 0 rgba(255, 255, 255, 0.22) !important;
    }
    [data-testid="stVerticalBlock"]:has(> [data-testid="stElementContainer"] .case-card-body) .stButton > button[kind="primary"]:hover {
      background: linear-gradient(135deg, #9B93FA 0%, #8178E8 100%) !important;
      border-color: #D4D0FC !important;
      box-shadow: 0 12px 26px -4px rgba(129, 120, 232, 0.58) !important;
    }

    /* Unified Quick Search Result Cards */
    [data-testid="stVerticalBlockBorderWrapper"]:has(.quick-search-card-body),
    [data-testid="stVerticalBlock"]:has(> [data-testid="stElementContainer"] .quick-search-card-body) {
      background: linear-gradient(160deg, #1E2842 0%, #172035 100%) !important;
      border: 1px solid rgba(165, 180, 252, 0.18) !important;
      border-radius: 14px !important;
      padding: 22px 24px 20px 24px !important;
      display: flex !important;
      flex-direction: column !important;
      justify-content: space-between !important;
      min-height: 245px !important;
      height: 100% !important;
      box-shadow: 0 10px 26px -8px rgba(0, 0, 0, 0.45), inset 0 1px 0 rgba(255, 255, 255, 0.08) !important;
      transition: transform 280ms cubic-bezier(0.34, 1.56, 0.64, 1), box-shadow 260ms ease, border-color 220ms ease, background 220ms ease !important;
    }
    [data-testid="stVerticalBlockBorderWrapper"]:has(.quick-search-card-body):hover,
    [data-testid="stVerticalBlock"]:has(> [data-testid="stElementContainer"] .quick-search-card-body):hover {
      transform: translateY(-6px) scale(1.012) !important;
      background: linear-gradient(160deg, #273456 0%, #1E2A45 100%) !important;
      border-color: rgba(165, 160, 245, 0.52) !important;
      box-shadow: 0 22px 42px -10px rgba(0, 0, 0, 0.6), 0 0 20px rgba(129, 120, 232, 0.18) !important;
    }
    [data-testid="stVerticalBlockBorderWrapper"]:has(.quick-search-card-body) > div[data-testid="stVerticalBlock"] {
      display: flex !important;
      flex-direction: column !important;
      justify-content: space-between !important;
      height: 100% !important;
      gap: 14px !important;
      border: none !important;
      outline: none !important;
      box-shadow: none !important;
      background: transparent !important;
    }
    [data-testid="stVerticalBlockBorderWrapper"]:has(.quick-search-card-body) .stButton,
    [data-testid="stVerticalBlock"]:has(> [data-testid="stElementContainer"] .quick-search-card-body) .stButton {
      margin-top: auto !important;
      padding-top: 10px !important;
      width: 100% !important;
      min-width: 100% !important;
      display: block !important;
    }

    .case-card-body {
      display: flex;
      flex-direction: column;
      flex: 1;
      justify-content: space-between;
      min-height: 196px;
      gap: 14px;
      border: none !important;
      outline: none !important;
      box-shadow: none !important;
      background: transparent !important;
    }

    /* Fallback Case Catalog Cards */
    .case-catalog-card {
      background: linear-gradient(160deg, #1E2842 0%, #172035 100%);
      border: 1px solid rgba(165, 180, 252, 0.16);
      border-radius: 14px;
      padding: 24px 26px;
      display: flex;
      flex-direction: column;
      justify-content: space-between;
      gap: 14px;
      min-height: 230px;
      height: auto;
      box-shadow: 0 10px 26px -8px rgba(0, 0, 0, 0.45);
    }
    .case-card-top {
      display: flex;
      align-items: center;
      justify-content: space-between;
      flex-wrap: wrap;
      gap: 8px;
      margin-bottom: 12px;
    }
    .case-num-pill {
      font-family: 'JetBrains Mono', 'SF Mono', Menlo, monospace;
      font-size: 0.72rem;
      font-weight: 600;
      color: #F8FAFC;
      background: rgba(11, 15, 25, 0.58);
      border: 1px solid rgba(255, 255, 255, 0.12);
      padding: 3px 10px;
      border-radius: 6px;
      letter-spacing: 0.04em;
    }
    .case-status-pill {
      font-family: 'JetBrains Mono', 'SF Mono', Menlo, monospace;
      font-size: 0.70rem;
      font-weight: 600;
      padding: 3px 10px;
      border-radius: 6px;
      letter-spacing: 0.04em;
    }
    .case-status-done {
      background: rgba(22, 199, 154, 0.16);
      border: 1px solid rgba(22, 199, 154, 0.42);
      color: #2CE2B2;
    }
    .case-status-open {
      background: rgba(11, 15, 25, 0.58);
      border: 1px solid rgba(255, 255, 255, 0.12);
      color: #CBD5E1;
    }
    .case-pinned-pill {
      font-family: 'JetBrains Mono', 'SF Mono', Menlo, monospace;
      font-size: 0.68rem;
      font-weight: 600;
      padding: 3px 8px;
      border-radius: 6px;
      background: rgba(245, 185, 66, 0.16);
      border: 1px solid rgba(245, 185, 66, 0.42);
      color: #F5B942;
    }
    .case-card-title {
      font-size: 1.08rem;
      font-weight: 700;
      color: #F8FAFC;
      letter-spacing: -0.015em;
      line-height: 1.4;
      margin-bottom: 10px;
      display: -webkit-box;
      -webkit-line-clamp: 2;
      -webkit-box-orient: vertical;
      overflow: hidden;
    }
    .case-card-meta {
      font-size: 0.87rem;
      color: #BCC6DA;
      line-height: 1.58;
      margin-bottom: 14px;
      display: -webkit-box;
      -webkit-line-clamp: 2;
      -webkit-box-orient: vertical;
      overflow: hidden;
    }
    .case-card-stats {
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      margin-top: auto;
      padding-top: 14px;
      margin-bottom: 10px;
      border-top: 1px solid rgba(255, 255, 255, 0.09);
    }
    .stat-pill {
      font-family: 'JetBrains Mono', 'SF Mono', Menlo, monospace;
      font-size: 0.70rem;
      color: #CBD5E1;
      background: rgba(11, 15, 25, 0.58);
      border: 1px solid rgba(255, 255, 255, 0.11);
      padding: 3px 10px;
      border-radius: 6px;
      white-space: nowrap;
    }

    /* Difficulty Chips */
    .diff-chip {
      font-family: 'JetBrains Mono', 'SF Mono', Menlo, monospace;
      font-size: 0.68rem;
      font-weight: 700;
      padding: 2px 8px;
      border-radius: 5px;
      text-transform: uppercase;
      letter-spacing: 0.04em;
    }
    .diff-beg, .diff-beginner {
      background: rgba(22, 199, 154, 0.12);
      border: 1px solid rgba(22, 199, 154, 0.35);
      color: #16C79A;
    }
    .diff-int, .diff-inter {
      background: rgba(56, 189, 248, 0.12);
      border: 1px solid rgba(56, 189, 248, 0.35);
      color: #38BDF8;
    }
    .diff-adv {
      background: rgba(245, 185, 66, 0.12);
      border: 1px solid rgba(245, 185, 66, 0.35);
      color: #F5B942;
    }
    .diff-exp, .diff-expert {
      background: rgba(239, 100, 100, 0.12);
      border: 1px solid rgba(239, 100, 100, 0.35);
      color: #EF6464;
    }

    /* Compact Case Row (List View) */
    .compact-case-row {
      background: #111827;
      border: 1px solid rgba(255, 255, 255, 0.07);
      border-radius: 8px;
      padding: 12px 16px;
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      transition: border-color 160ms ease, background-color 160ms ease;
    }
    .compact-case-row:hover {
      border-color: #3A4763;
      background: #1C2638;
    }

    /* Case Investigation Workspace */
    .case-header-bar {
      --track-accent: #7167F8;
      background:
        radial-gradient(circle at 96% 15%, color-mix(in srgb, var(--track-accent) 18%, transparent), transparent 55%),
        linear-gradient(160deg, #1E2842 0%, #172035 100%);
      border: 1px solid rgba(165, 180, 252, 0.18);
      border-left: 3px solid var(--track-accent);
      border-radius: 14px;
      padding: 22px 26px;
      margin: 12px 0 18px 0;
      box-shadow: 0 10px 26px -8px rgba(0, 0, 0, 0.45), inset 0 1px 0 rgba(255, 255, 255, 0.08);
    }
    .case-header-kicker {
      font-family: 'JetBrains Mono', 'SF Mono', Menlo, monospace;
      font-size: 0.70rem;
      font-weight: 600;
      color: #A5B4FC;
      text-transform: uppercase;
      letter-spacing: 0.08em;
      margin-bottom: 5px;
    }
    .case-header-title {
      font-size: 1.35rem;
      font-weight: 700;
      letter-spacing: -0.02em;
      color: #F8FAFC;
      margin: 0 0 6px 0;
    }
    .case-header-meta {
      font-size: 0.88rem;
      color: #9CA3AF;
    }
    .topic-chip-row {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 6px;
      margin-top: 10px;
    }
    .topic-chip {
      font-family: 'JetBrains Mono', 'SF Mono', Menlo, monospace;
      font-size: 0.68rem;
      color: #9CA3AF;
      background: #111827;
      border: 1px solid rgba(255, 255, 255, 0.07);
      padding: 2px 8px;
      border-radius: 5px;
    }

    /* Editorial Cards */
    .card-kicker {
      display: inline-block;
      font-family: 'JetBrains Mono', 'SF Mono', Menlo, monospace;
      font-size: 0.69rem;
      font-weight: 600;
      letter-spacing: 0.08em;
      text-transform: uppercase;
      margin-bottom: 6px;
      padding: 0;
      background: transparent;
      border: none;
    }
    .kicker-briefing { color: #38BDF8; }
    .kicker-objective { color: #16C79A; }
    .kicker-theory { color: #A5B4FC; }
    .kicker-incident { color: #EF6464; }
    .kicker-scenario { color: #F5B942; }
    .kicker-concept { color: #A5B4FC; }

    .card-heading {
      font-size: 1.16rem;
      font-weight: 700;
      letter-spacing: -0.015em;
      margin: 0 0 10px 0;
      line-height: 1.35;
      color: #F8FAFC;
    }
    .heading-briefing,
    .heading-objective,
    .heading-theory,
    .heading-scenario,
    .heading-concept { color: #F8FAFC; }
    .heading-incident { color: #FEE2E2; }

    .briefing-card,
    .objective-card,
    .theory-card,
    .incident-card,
    .scenario-card,
    .concept-card {
      background: linear-gradient(160deg, #1E2842 0%, #172035 100%);
      border: 1px solid rgba(165, 180, 252, 0.15);
      border-radius: 12px;
      padding: 22px 26px;
      margin: 16px 0;
      box-shadow: 0 8px 22px -8px rgba(0, 0, 0, 0.4), inset 0 1px 0 rgba(255, 255, 255, 0.07);
      transition:
        transform 260ms cubic-bezier(0.34, 1.56, 0.64, 1),
        border-color 200ms ease,
        background 200ms ease,
        box-shadow 220ms ease;
    }
    .briefing-card:hover,
    .objective-card:hover,
    .theory-card:hover,
    .scenario-card:hover,
    .concept-card:hover {
      transform: translateY(-3px);
      border-color: rgba(165, 160, 245, 0.42);
      background: linear-gradient(160deg, #24304E 0%, #1B253E 100%);
      box-shadow: 0 16px 32px -10px rgba(0, 0, 0, 0.55);
    }
    .incident-card:hover {
      border-color: #4A2830;
      background: #1A1520;
    }
    .briefing-card { border-left: 3px solid #38BDF8; }
    .objective-card { border-left: 3px solid #16C79A; }
    .theory-card { border-left: 3px solid #7167F8; }
    .incident-card { border-left: 3px solid #EF6464; background: #181422; }
    .scenario-card { border-left: 3px solid #F5B942; }
    .concept-card { border-left: 3px solid #A5B4FC; }

    .theory-tech-box {
      background: #111827;
      border: 1px solid rgba(255, 255, 255, 0.07);
      border-left: 2px solid #7167F8;
      border-radius: 6px;
      padding: 12px 16px;
      margin: 14px 0 4px 0;
    }
    .theory-tech-label {
      color: #A5B4FC;
      font-family: 'JetBrains Mono', 'SF Mono', Menlo, monospace;
      font-weight: 600;
      font-size: 0.72rem;
      letter-spacing: 0.06em;
      text-transform: uppercase;
    }

    .card-body {
      font-size: 0.96rem;
      line-height: 1.65;
      color: #F8FAFC;
    }
    .incident-card .card-body { color: #FECACA; }
    .card-body p { margin: 0 0 10px 0; }
    .card-body p:last-child { margin-bottom: 0; }
    .card-body strong { color: #FFFFFF; font-weight: 600; }
    .card-body ul, .card-body ol {
      margin: 8px 0 10px 0;
      padding-left: 22px;
    }
    .card-body li {
      margin-bottom: 6px;
      line-height: 1.6;
      color: #D4D4D8;
    }
    .card-body code {
      background: #111827;
      border: 1px solid rgba(255, 255, 255, 0.07);
      color: #A5B4FC;
      padding: 1px 6px;
      border-radius: 4px;
      font-family: 'JetBrains Mono', 'SF Mono', Menlo, monospace;
      font-size: 0.88em;
    }

    /* GitHub-style Alerts */
    .gh-alert {
      border-radius: 8px;
      padding: 13px 18px;
      margin: 14px 0;
      border: 1px solid rgba(255, 255, 255, 0.07);
      border-left: 3px solid #7167F8;
      background: #111827;
    }
    .gh-alert-title {
      font-family: 'JetBrains Mono', 'SF Mono', Menlo, monospace;
      font-size: 0.72rem;
      font-weight: 700;
      text-transform: uppercase;
      letter-spacing: 0.06em;
      margin-bottom: 5px;
      color: #A5B4FC;
    }
    .gh-alert-body p:last-child { margin-bottom: 0; }
    .gh-alert-tip { border-left-color: #16C79A; }
    .gh-alert-tip .gh-alert-title { color: #16C79A; }
    .gh-alert-important { border-left-color: #A5B4FC; }
    .gh-alert-important .gh-alert-title { color: #A5B4FC; }
    .gh-alert-warning { border-left-color: #F5B942; }
    .gh-alert-warning .gh-alert-title { color: #F5B942; }
    .gh-alert-caution { border-left-color: #EF6464; }
    .gh-alert-caution .gh-alert-title { color: #EF6464; }

    /* Math Rendering */
    .math-inline {
      font-family: 'JetBrains Mono', 'SF Mono', Menlo, monospace;
      font-size: 0.88em;
      color: #F8FAFC;
      background: #111827;
      border: 1px solid rgba(255, 255, 255, 0.07);
      border-radius: 4px;
      padding: 1px 6px;
      white-space: nowrap;
    }
    .math-block {
      font-family: 'JetBrains Mono', 'SF Mono', Menlo, monospace;
      font-size: 0.94rem;
      color: #F8FAFC;
      background: #0E1428;
      border: 1px solid rgba(255, 255, 255, 0.07);
      border-radius: 7px;
      padding: 12px 18px;
      margin: 12px 0;
      text-align: center;
      overflow-x: auto;
    }

    /* Comparison Tables */
    table {
      width: 100%;
      border-collapse: collapse;
      margin: 12px 0;
      background: #111827;
      border: 1px solid rgba(255, 255, 255, 0.07);
      border-radius: 8px;
      overflow: hidden;
    }
    th {
      background: #111827;
      color: #F8FAFC;
      font-size: 0.78rem;
      font-weight: 600;
      text-transform: uppercase;
      letter-spacing: 0.04em;
      padding: 10px 14px;
      text-align: left;
      border-bottom: 1px solid rgba(255, 255, 255, 0.07);
    }
    td {
      padding: 9px 14px;
      color: #D4D4D8;
      font-size: 0.90rem;
      border-bottom: 1px solid #1C2638;
    }
    tr:last-child td { border-bottom: none; }

    /* DSA Online Judge Studio */
    .dsa-judge-card {
      background: #111827;
      border: 1px solid rgba(255, 255, 255, 0.07);
      border-left: 3px solid #06B6D4;
      border-radius: 8px;
      padding: 20px 24px;
      margin: 14px 0 18px 0;
      transition: border-color 200ms ease, background-color 200ms ease;
    }
    .dsa-judge-card:hover {
      border-color: #3A4763;
      background: #19223A;
    }
    .dsa-meta-bar {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 8px;
      margin-bottom: 14px;
    }
    .dsa-example-box {
      background: #0E1428;
      border: 1px solid rgba(255, 255, 255, 0.07);
      border-left: 2px solid #7167F8;
      border-radius: 6px;
      padding: 12px 16px;
      margin: 8px 0;
      font-family: 'JetBrains Mono', 'SF Mono', Menlo, monospace;
      font-size: 0.85rem;
      color: #F8FAFC;
    }
    .dsa-constraint-box {
      background: #111827;
      border: 1px solid rgba(255, 255, 255, 0.07);
      border-radius: 6px;
      padding: 12px 16px;
      margin-top: 12px;
      font-size: 0.88rem;
      color: #D4D4D8;
    }
    .dsa-verdict-banner {
      border-radius: 7px;
      padding: 12px 16px;
      margin: 14px 0 10px 0;
      font-weight: 600;
      display: flex;
      justify-content: space-between;
      align-items: center;
    }
    .verdict-accepted { background: rgba(22, 199, 154, 0.14); border: 1px solid rgba(22, 199, 154, 0.38); color: #16C79A; }
    .verdict-wa { background: rgba(245, 185, 66, 0.14); border: 1px solid rgba(245, 185, 66, 0.38); color: #F5B942; }
    .verdict-err { background: rgba(239, 100, 100, 0.14); border: 1px solid rgba(239, 100, 100, 0.38); color: #EF6464; }
    .dsa-tc-card {
      background: #0E1428;
      border: 1px solid rgba(255, 255, 255, 0.07);
      border-radius: 7px;
      padding: 10px 14px;
      margin: 6px 0;
      font-size: 0.85rem;
    }
    .dsa-tc-pass { border-left: 3px solid #16C79A; }
    .dsa-tc-fail { border-left: 3px solid #EF6464; }

    /* Memory Grid Visualizer */
    .memory-grid {
      display: flex;
      flex-wrap: wrap;
      gap: 10px;
      margin: 12px 0;
    }
    .memory-cell {
      min-width: 115px;
      flex: 1 1 115px;
      background: #111827;
      border: 1px solid rgba(255, 255, 255, 0.07);
      border-radius: 7px;
      padding: 10px 12px;
      text-align: center;
      font-family: 'JetBrains Mono', 'SF Mono', Menlo, monospace;
    }
    .memory-addr { color: #38BDF8; font-size: 0.72rem; margin-bottom: 4px; }
    .memory-val { color: #F8FAFC; font-size: 1.02rem; font-weight: 700; margin-bottom: 4px; }
    .memory-lbl { color: #687386; font-size: 0.74rem; }

    /* Sidebar Profile Card */
    .sidebar-profile-card {
      background: linear-gradient(155deg, #25304D 0%, #1B233A 100%);
      border: 1px solid rgba(165, 160, 245, 0.22);
      border-radius: 12px;
      padding: 13px 15px;
      margin-bottom: 0;
      box-shadow: 0 8px 20px -6px rgba(0, 0, 0, 0.42), inset 0 1px 0 rgba(255, 255, 255, 0.09);
      transition: transform 260ms cubic-bezier(0.34, 1.56, 0.64, 1), border-color 200ms ease, box-shadow 220ms ease;
    }
    .sidebar-profile-card:hover {
      transform: translateY(-3px);
      border-color: rgba(165, 160, 245, 0.48);
      box-shadow: 0 14px 28px -8px rgba(0, 0, 0, 0.55), 0 0 14px rgba(129, 120, 232, 0.16);
    }
    .sidebar-section-label {
      font-family: 'JetBrains Mono', 'SF Mono', Menlo, monospace;
      font-size: 0.68rem;
      font-weight: 600;
      color: #687386;
      text-transform: uppercase;
      letter-spacing: 0.08em;
      margin: 4px 0 0 0;
    }
    .progress-track-outer {
      width: 100%;
      height: 5px;
      background: #1C2638;
      border-radius: 3px;
      overflow: hidden;
      margin-top: 6px;
    }
    .progress-track-fill {
      height: 100%;
      background: #7167F8;
      border-radius: 3px;
    }

    /* Solved Badges */
    .solved-pill {
      display: inline-block;
      background: rgba(22, 199, 154, 0.14);
      border: 1px solid rgba(22, 199, 154, 0.38);
      color: #16C79A;
      font-family: 'JetBrains Mono', 'SF Mono', Menlo, monospace;
      font-size: 0.68rem;
      font-weight: 700;
      padding: 2px 8px;
      border-radius: 5px;
      margin-left: 8px;
      vertical-align: middle;
    }

    /* Auth Gate Card */
    .auth-gate-card {
      background: #111827;
      border: 1px solid rgba(255, 255, 255, 0.07);
      border-radius: 10px;
      padding: 26px 30px;
      max-width: 520px;
      margin: 32px auto 18px auto;
    }
    .auth-gate-kicker {
      font-family: 'JetBrains Mono', 'SF Mono', Menlo, monospace;
      font-size: 0.70rem;
      font-weight: 600;
      color: #A5B4FC;
      text-transform: uppercase;
      letter-spacing: 0.08em;
      margin-bottom: 6px;
    }
    .auth-gate-title {
      font-size: 1.35rem;
      font-weight: 700;
      color: #F8FAFC;
      margin: 0 0 6px 0;
    }
    .auth-gate-sub {
      font-size: 0.88rem;
      color: #9CA3AF;
      margin: 0;
      line-height: 1.5;
    }

    /* =========================================================================
       PUBLIC HOMEPAGE STYLING
       ========================================================================= */

    .landing-nav {
      display: flex;
      justify-content: space-between;
      align-items: center;
      padding: 14px 20px;
      background: #111827;
      border: 1px solid rgba(255, 255, 255, 0.07);
      border-radius: 10px;
      margin-bottom: 24px;
    }
    /* =========================================================================
       PUBLIC HOMEPAGE & INTERACTIVE COMPONENTS — MINIMALIST SAAS
       ========================================================================= */

    .landing-nav-brand {
      display: flex;
      align-items: center;
      gap: 12px;
    }
    .thapar-nav-logo-box {
      height: 44px;
      width: 44px;
      border-radius: 9px;
      background: #FFFFFF;
      display: flex;
      align-items: center;
      justify-content: center;
      padding: 3px 5px;
      box-shadow: 0 2px 8px rgba(0, 0, 0, 0.25);
      flex-shrink: 0;
    }
    .thapar-nav-logo-img {
      max-width: 100%;
      max-height: 100%;
      object-fit: contain;
      display: block;
    }
    .footer-dev-credit {
      margin-top: 10px;
      padding-top: 8px;
      border-top: 1px solid rgba(255, 255, 255, 0.06);
    }
    .visualizer-header-card {
      background: #111827;
      border: 1px solid rgba(255, 255, 255, 0.08);
      border-radius: 12px;
      padding: 16px 20px;
      margin: 22px 0 16px 0;
      box-shadow: 0 4px 14px rgba(0, 0, 0, 0.2);
    }
    .visualizer-kicker {
      display: inline-flex;
      align-items: center;
      gap: 7px;
      font-family: 'JetBrains Mono', 'SF Mono', Menlo, monospace;
      font-size: 0.72rem;
      font-weight: 700;
      color: #55C69A;
      letter-spacing: 0.08em;
      text-transform: uppercase;
      margin-bottom: 4px;
    }
    .visualizer-dot {
      width: 6px;
      height: 6px;
      border-radius: 50%;
      background: #55C69A;
      box-shadow: 0 0 6px rgba(85, 198, 154, 0.6);
      display: inline-block;
    }
    .visualizer-title {
      font-size: 1.05rem;
      font-weight: 600;
      color: #F1F3F8;
      letter-spacing: -0.015em;
    }
    .landing-brand-icon {
      width: 36px;
      height: 36px;
      border-radius: 8px;
      background: #111827;
      border: 1px solid rgba(255, 255, 255, 0.08);
      display: flex;
      align-items: center;
      justify-content: center;
    }
    .landing-brand-title {
      font-size: 1.10rem;
      font-weight: 600;
      letter-spacing: -0.02em;
      color: #F1F3F8;
      line-height: 1.2;
    }
    .landing-brand-sub {
      font-size: 0.76rem;
      color: #737D90;
      letter-spacing: 0.01em;
    }

    /* Hero Section */
    .landing-hero-left {
      padding-right: 16px;
    }
    .landing-hero-badge {
      display: inline-block;
      font-size: 0.78rem;
      font-weight: 500;
      color: #A5A0F5;
      letter-spacing: 0.02em;
      margin-bottom: 14px;
    }
    .landing-hero-headline {
      font-size: 2.55rem;
      font-weight: 700;
      letter-spacing: -0.03em;
      line-height: 1.15;
      color: #F1F3F8;
      margin: 0 0 16px 0;
    }
    .headline-accent {
      color: #8178E8;
    }
    .landing-hero-sub {
      font-size: 1.05rem;
      font-weight: 400;
      color: #A1A8B7;
      line-height: 1.6;
      margin: 0 0 24px 0;
      max-width: 520px;
    }
    .landing-hero-specs {
      display: flex;
      flex-wrap: wrap;
      gap: 16px;
      margin-top: 18px;
      font-size: 0.78rem;
      color: #737D90;
    }

    /* Hero Forensic Verification Inspector Visual (Authentic & 100% Bug-Free) */
    .hero-inspector-card {
      background: linear-gradient(160deg, #1E2842 0%, #172035 100%);
      border: 1px solid rgba(165, 180, 252, 0.2);
      border-radius: 16px;
      overflow: hidden;
      box-shadow: 0 24px 52px -12px rgba(0, 0, 0, 0.65), 0 0 32px rgba(129, 120, 232, 0.12);
      animation: softFloat 5.5s ease-in-out infinite;
      transition: transform 280ms cubic-bezier(0.34, 1.56, 0.64, 1), border-color 220ms ease, box-shadow 260ms ease;
    }
    .hero-inspector-card:hover {
      border-color: rgba(165, 160, 245, 0.5);
      box-shadow: 0 28px 60px -12px rgba(0, 0, 0, 0.72), 0 0 38px rgba(129, 120, 232, 0.22);
    }
    .inspector-header {
      background: #171F2E;
      border-bottom: 1px solid rgba(255, 255, 255, 0.07);
      padding: 12px 18px;
      display: flex;
      align-items: center;
      justify-content: space-between;
    }
    .inspector-title {
      font-size: 0.82rem;
      font-weight: 600;
      color: #F1F3F8;
      display: flex;
      align-items: center;
      gap: 8px;
    }
    .inspector-status-pill {
      font-family: 'JetBrains Mono', monospace;
      font-size: 0.68rem;
      font-weight: 500;
      color: #55C69A;
      background: rgba(85, 198, 154, 0.12);
      border: 1px solid rgba(85, 198, 154, 0.3);
      padding: 2px 8px;
      border-radius: 4px;
    }
    .inspector-body {
      padding: 18px 20px;
      background: #0B0F19;
      font-size: 0.82rem;
    }
    .inspector-code-block {
      font-family: 'JetBrains Mono', monospace;
      font-size: 0.74rem;
      line-height: 1.6;
      color: #A1A8B7;
      background: #111827;
      border: 1px solid rgba(255, 255, 255, 0.06);
      border-radius: 8px;
      padding: 10px 14px;
      margin-bottom: 12px;
      overflow-x: auto;
    }
    .inspector-code-kw { color: #8178E8; font-weight: 600; }
    .inspector-code-fn { color: #55C69A; }
    .inspector-code-str { color: #F5B942; }
    .inspector-code-comment { color: #737D90; font-style: italic; }
    .inspector-trace-row {
      display: flex;
      flex-direction: column;
      gap: 8px;
      margin-top: 12px;
      padding-top: 12px;
      border-top: 1px solid rgba(255, 255, 255, 0.06);
    }
    .inspector-trace-item {
      display: flex;
      justify-content: space-between;
      align-items: center;
      font-size: 0.75rem;
      color: #A1A8B7;
    }
    .inspector-trace-step {
      font-family: 'JetBrains Mono', monospace;
      color: #F1F3F8;
      font-weight: 500;
    }

    /* Integrated Platform Metrics Strip */
    .metrics-strip {
      display: grid;
      grid-template-columns: repeat(3, 1fr);
      gap: 18px;
      padding: 10px 0;
      margin: 44px 0 52px 0;
    }
    @media (max-width: 720px) {
      .metrics-strip {
        grid-template-columns: 1fr;
      }
    }
    .metric-item {
      text-align: left;
      background: linear-gradient(160deg, #1E2842 0%, #172035 100%);
      border: 1px solid rgba(165, 180, 252, 0.16);
      border-radius: 14px;
      padding: 20px 22px;
      box-shadow: 0 10px 24px -8px rgba(0, 0, 0, 0.42), inset 0 1px 0 rgba(255, 255, 255, 0.08);
      transition: transform 260ms cubic-bezier(0.34, 1.56, 0.64, 1), border-color 200ms ease, background 200ms ease, box-shadow 220ms ease;
    }
    .metric-item:hover {
      transform: translateY(-6px) scale(1.015);
      background: linear-gradient(160deg, #273456 0%, #1E2A45 100%);
      border-color: rgba(165, 160, 245, 0.50);
      box-shadow: 0 20px 38px -10px rgba(0, 0, 0, 0.58), 0 0 20px rgba(129, 120, 232, 0.18);
    }
    .metric-val {
      font-size: 1.6rem;
      font-weight: 700;
      letter-spacing: -0.02em;
      color: #F1F3F8;
      line-height: 1.1;
    }
    .metric-lbl {
      font-size: 0.82rem;
      color: #737D90;
      margin-top: 4px;
      font-weight: 400;
    }

    /* Section Headers */
    .landing-section-header {
      margin-bottom: 24px;
    }
    .section-kicker {
      font-size: 0.75rem;
      font-weight: 600;
      color: #8178E8;
      letter-spacing: 0.04em;
      margin-bottom: 6px;
    }
    .section-title {
      font-size: 1.65rem;
      font-weight: 700;
      color: #F1F3F8;
      letter-spacing: -0.025em;
      margin: 0 0 6px 0;
    }
    .section-sub {
      font-size: 0.92rem;
      color: #A1A8B7;
      max-width: 660px;
      margin: 0;
      line-height: 1.55;
    }

    /* Core Pedagogical Pillar Cards */
    .pillar-card {
      background: linear-gradient(160deg, #1E2842 0%, #172035 100%);
      border: 1px solid rgba(165, 180, 252, 0.16);
      border-radius: 14px;
      padding: 26px 28px;
      min-height: 192px;
      display: flex;
      flex-direction: column;
      justify-content: space-between;
      box-shadow: 0 10px 26px -8px rgba(0, 0, 0, 0.45), inset 0 1px 0 rgba(255, 255, 255, 0.08);
      transition:
        transform 280ms cubic-bezier(0.34, 1.56, 0.64, 1),
        box-shadow 260ms ease,
        border-color 220ms ease,
        background 220ms ease;
    }
    .pillar-card:hover {
      transform: translateY(-7px) scale(1.012);
      background: linear-gradient(160deg, #273456 0%, #1D2844 100%);
      border-color: rgba(165, 160, 245, 0.52);
      box-shadow: 0 24px 44px -10px rgba(0, 0, 0, 0.6), 0 0 22px rgba(129, 120, 232, 0.18), inset 0 1px 0 rgba(255, 255, 255, 0.14);
    }
    .pillar-kicker {
      font-family: 'JetBrains Mono', monospace;
      font-size: 0.70rem;
      font-weight: 600;
      color: #8178E8;
      letter-spacing: 0.04em;
      margin-bottom: 8px;
    }
    .pillar-title {
      font-size: 1.15rem;
      font-weight: 600;
      color: #F1F3F8;
      letter-spacing: -0.015em;
      margin-bottom: 8px;
    }
    .pillar-desc {
      font-size: 0.88rem;
      color: #A1A8B7;
      line-height: 1.55;
    }

    /* Methodology Cards */
    .method-card {
      background: linear-gradient(160deg, #1E2842 0%, #172035 100%);
      border: 1px solid rgba(165, 180, 252, 0.16);
      border-radius: 14px;
      padding: 24px 26px;
      min-height: 168px;
      display: flex;
      flex-direction: column;
      justify-content: space-between;
      box-shadow: 0 10px 26px -8px rgba(0, 0, 0, 0.45), inset 0 1px 0 rgba(255, 255, 255, 0.08);
      transition:
        transform 280ms cubic-bezier(0.34, 1.56, 0.64, 1),
        box-shadow 260ms ease,
        border-color 220ms ease,
        background 220ms ease;
    }
    .method-card:hover {
      transform: translateY(-7px) scale(1.012);
      background: linear-gradient(160deg, #273456 0%, #1D2844 100%);
      border-color: rgba(165, 160, 245, 0.52);
      box-shadow: 0 24px 44px -10px rgba(0, 0, 0, 0.6), 0 0 22px rgba(129, 120, 232, 0.18), inset 0 1px 0 rgba(255, 255, 255, 0.14);
    }
    .method-num {
      font-family: 'JetBrains Mono', monospace;
      font-size: 1.05rem;
      font-weight: 600;
      color: #8178E8;
      margin-bottom: 6px;
    }
    .method-title {
      font-size: 1.02rem;
      font-weight: 600;
      color: #F1F3F8;
      margin-bottom: 6px;
    }
    .method-desc {
      font-size: 0.85rem;
      color: #A1A8B7;
      line-height: 1.5;
    }

    /* Comparison Matrix — Linear / Brilliant Inspired */
    .landing-comparison-container {
      background: linear-gradient(160deg, #1E2842 0%, #172035 100%);
      border: 1px solid rgba(165, 180, 252, 0.18);
      border-radius: 16px;
      overflow: hidden;
      margin: 28px 0 44px 0;
      box-shadow: 0 14px 34px -10px rgba(0, 0, 0, 0.5), inset 0 1px 0 rgba(255, 255, 255, 0.08);
      transition: transform 280ms cubic-bezier(0.34, 1.56, 0.64, 1), border-color 220ms ease, box-shadow 240ms ease;
    }
    .landing-comparison-container:hover {
      transform: translateY(-4px);
      border-color: rgba(165, 160, 245, 0.42);
      box-shadow: 0 22px 46px -10px rgba(0, 0, 0, 0.62), 0 0 24px rgba(129, 120, 232, 0.15);
    }
    .comparison-table {
      width: 100%;
      border-collapse: collapse;
      text-align: left;
      margin: 0 !important;
      border: none !important;
      border-radius: 0 !important;
      background: transparent !important;
    }
    .comparison-table th {
      padding: 16px 22px;
      font-size: 0.78rem;
      font-weight: 600;
      letter-spacing: 0.04em;
      text-transform: uppercase;
      border-bottom: 1px solid rgba(255, 255, 255, 0.07);
    }
    .comparison-table th.th-feature {
      width: 32%;
      color: #94A3B8;
      background: transparent;
    }
    .comparison-table th.th-trad {
      width: 34%;
      color: #EF6464;
      background: rgba(239, 100, 100, 0.04);
      font-family: 'JetBrains Mono', monospace;
    }
    .comparison-table th.th-esl {
      width: 34%;
      color: #55C69A;
      background: rgba(85, 198, 154, 0.06);
      border-left: 1px solid rgba(85, 198, 154, 0.15);
      font-family: 'JetBrains Mono', monospace;
    }
    .comparison-table td {
      padding: 15px 22px;
      font-size: 0.88rem;
      border-bottom: 1px solid rgba(255, 255, 255, 0.05);
      line-height: 1.5;
    }
    .comparison-table tr:last-child td {
      border-bottom: none;
    }
    .comparison-table td.td-feature {
      font-weight: 500;
      color: #F1F3F8;
      background: transparent;
    }
    .comparison-table td.td-trad {
      color: #A1A8B7;
      background: rgba(239, 100, 100, 0.015);
    }
    .comparison-table td.td-esl {
      color: #F1F3F8;
      background: rgba(85, 198, 154, 0.03);
      border-left: 1px solid rgba(85, 198, 154, 0.15);
    }
    .badge-esl-tag {
      display: inline-block;
      font-family: 'JetBrains Mono', monospace;
      font-size: 0.72rem;
      color: #55C69A;
      font-weight: 600;
      margin-right: 6px;
    }
    .badge-trad-tag {
      display: inline-block;
      font-family: 'JetBrains Mono', monospace;
      font-size: 0.72rem;
      color: #EF6464;
      font-weight: 600;
      margin-right: 6px;
    }

    /* Refined Conversion Banner */
    .landing-cta-banner {
      background: linear-gradient(160deg, #1E2842 0%, #172035 100%);
      border: 1px solid rgba(165, 180, 252, 0.20);
      border-radius: 18px;
      padding: 44px 32px 38px 32px;
      text-align: center;
      margin: 56px 0 24px 0;
      box-shadow: 0 16px 38px -10px rgba(0, 0, 0, 0.52), inset 0 1px 0 rgba(255, 255, 255, 0.09);
      transition: transform 280ms cubic-bezier(0.34, 1.56, 0.64, 1), border-color 220ms ease, box-shadow 240ms ease;
    }
    .landing-cta-banner:hover {
      transform: translateY(-5px);
      border-color: rgba(165, 160, 245, 0.48);
      box-shadow: 0 24px 50px -10px rgba(0, 0, 0, 0.65), 0 0 28px rgba(129, 120, 232, 0.20);
    }
    .cta-banner-title {
      font-size: 1.75rem;
      font-weight: 700;
      color: #F1F3F8;
      letter-spacing: -0.025em;
      margin: 0 0 10px 0;
    }
    .cta-banner-sub {
      font-size: 0.96rem;
      color: #A1A8B7;
      max-width: 580px;
      margin: 0 auto 24px auto;
      line-height: 1.6;
    }

    /* Footer */
    .landing-footer {
      border-top: 1px solid rgba(255, 255, 255, 0.07);
      padding: 36px 0 24px 0;
      margin-top: 60px;
    }
    .footer-top {
      display: flex;
      justify-content: space-between;
      align-items: flex-start;
      flex-wrap: wrap;
      gap: 32px;
      margin-bottom: 24px;
    }
    .footer-brand strong {
      font-size: 1.0rem;
      font-weight: 600;
      color: #F1F3F8;
    }
    .footer-copy {
      font-size: 0.80rem;
      color: #737D90;
      margin-top: 3px;
    }
    .footer-nav-grid {
      display: grid;
      grid-template-columns: repeat(3, minmax(120px, auto));
      gap: 20px 44px;
    }
    .footer-nav-col {
      display: flex;
      flex-direction: column;
      gap: 8px;
    }
    .footer-nav-heading {
      font-family: 'JetBrains Mono', monospace;
      font-size: 0.70rem;
      font-weight: 600;
      text-transform: uppercase;
      letter-spacing: 0.08em;
      color: #737D90;
      margin-bottom: 2px;
    }
    .footer-nav-col a {
      font-size: 0.82rem;
      color: #A1A8B7;
      text-decoration: none;
      transition: color 160ms ease, transform 160ms ease;
    }
    .footer-nav-col a:hover {
      color: #A5A0F5;
      transform: translateX(2px);
    }
    @media (max-width: 720px) {
      .footer-nav-grid {
        grid-template-columns: repeat(2, minmax(120px, 1fr));
        width: 100%;
        gap: 20px 24px;
      }
    }
    .footer-bottom {
      display: flex;
      justify-content: space-between;
      align-items: center;
      flex-wrap: wrap;
      gap: 10px;
      font-size: 0.76rem;
      color: #737D90;
      border-top: 1px solid rgba(255, 255, 255, 0.05);
      padding-top: 16px;
    }
    .footer-tech {
      font-family: 'JetBrains Mono', monospace;
    }

    /* Custom Scrollbar */
    ::-webkit-scrollbar {
      width: 6px;
      height: 6px;
    }
    ::-webkit-scrollbar-track {
      background: #0B0F19;
    }
    ::-webkit-scrollbar-thumb {
      background: rgba(255, 255, 255, 0.07);
      border-radius: 3px;
    }
    ::-webkit-scrollbar-thumb:hover {
      background: #3A4763;
    }
    </style>
    """, unsafe_allow_html=True)

def _solved_badge(challenge_key: str) -> str:
    if persistence.has_solved_challenge(challenge_key):
        return '<span class="solved-pill">SOLVED</span>'
    return ""

def _award_xp_with_feedback(subject_id: str, amount: int, challenge_key: str):
    if persistence.award_challenge_xp(subject_id, amount, challenge_key=challenge_key):
        st.toast(f"+{amount} XP Earned")

def _check_exec_cooldown(cooldown_sec: float = 0.6) -> bool:
    """Rate-limits interactive sandbox execution per user session."""
    now = time.monotonic()
    last = st.session_state.get("_last_exec_ts", 0.0)
    if now - last < cooldown_sec:
        st.warning("Sandbox rate limit: please wait a moment before running again.")
        return False
    st.session_state["_last_exec_ts"] = now
    return True

def _render_ace_or_textarea(state_key: str, default_code: str, language: str, height: int = 260, allow_solution: str = None):
    ver_key = f"{state_key}_ver"
    if state_key not in st.session_state:
        st.session_state[state_key] = default_code
    if ver_key not in st.session_state:
        st.session_state[ver_key] = 0

    cols = st.columns([1.2, 1.3, 3.5] if allow_solution else [1.2, 4.8])
    with cols[0]:
        if st.button("Reset Starter", key=f"reset_{state_key}", use_container_width=True):
            st.session_state[state_key] = default_code
            st.session_state[ver_key] += 1
            st.rerun()
    if allow_solution:
        with cols[1]:
            if st.button("Load Solution", key=f"sol_load_{state_key}", use_container_width=True):
                st.session_state[state_key] = allow_solution
                st.session_state[ver_key] += 1
                st.rerun()

    ace_widget_key = f"ace_{state_key}_{st.session_state[ver_key]}"
    try:
        from streamlit_ace import st_ace
        edited = st_ace(
            value=st.session_state[state_key],
            language=language,
            theme="tomorrow_night",
            font_size=14,
            tab_size=4,
            height=height,
            key=ace_widget_key,
        )
    except Exception:
        edited = st.text_area("Code Editor:", value=st.session_state[state_key], height=height, key=f"ta_{ace_widget_key}")
    if edited is not None:
        st.session_state[state_key] = edited
    return st.session_state[state_key]

def _render_mcq_challenge(
    block: Dict[str, Any],
    subject_id: str,
    case_id: int,
    module_idx: int,
    block_idx: int,
    *,
    form_prefix: str,
    icon: str,
    title: str,
    xp_reward: int = 15,
    submit_label: str = "Submit Answer",
    guide_title: str = "Reveal Explanation",
    explanation_key: str = "explanation",
    preamble_html: str = "",
    radio_label: str = "Select your answer:",
    is_strategic: bool = False,
):
    ckey = f"{subject_id}_{case_id}_m{module_idx}_b{block_idx}"
    safe_title = html.escape(str(title))
    st.markdown(f'<h3 style="margin-top:16px;margin-bottom:8px;">{safe_title}{_solved_badge(ckey)}</h3>', unsafe_allow_html=True)
    if preamble_html:
        st.markdown(preamble_html, unsafe_allow_html=True)

    q = block.get("question") or block.get("content", "")
    if q:
        st.markdown(render_markdown_html(f"**{q}**"), unsafe_allow_html=True)

    options = block.get("options", [])
    exp_text = block.get(explanation_key) or block.get("explanation") or ""

    if not options:
        if exp_text:
            st.markdown(render_markdown_html(exp_text), unsafe_allow_html=True)
        return

    with st.form(key=f"{form_prefix}_form_{ckey}"):
        chosen = st.radio(radio_label, options, key=f"{form_prefix}_radio_{ckey}")
        submitted = st.form_submit_button(submit_label)
        if submitted and chosen is not None:
            idx = options.index(chosen)
            ans = block.get("answer", -1)
            is_correct = False
            correct_str = ""
            if isinstance(ans, int) and 0 <= ans < len(options):
                is_correct = (idx == ans)
                correct_str = str(options[ans])
            elif isinstance(ans, str):
                if ans.isdigit() and 0 <= int(ans) < len(options):
                    is_correct = (idx == int(ans))
                    correct_str = str(options[int(ans)])
                else:
                    is_correct = check_answer_match(chosen, ans)
                    correct_str = ans

            if is_correct:
                if is_strategic:
                    st.success(f"**Optimal Decision:** `{chosen}` balances technical integrity with business constraints.")
                else:
                    st.success(f"**Correct:** `{chosen}` is the right answer.")
                _award_xp_with_feedback(subject_id, xp_reward, ckey)
            else:
                clean_corr = correct_str.rstrip(".").strip()
                if is_strategic:
                    st.warning(f"**Suboptimal Path Selected:** `{chosen}` introduces higher risk or debt. Recommended: **`{clean_corr}`**.")
                else:
                    st.error(f"**Incorrect:** You selected `{chosen}`. Correct answer: **`{clean_corr}`**.")

            if exp_text:
                with st.container(border=True):
                    st.markdown(render_markdown_html(exp_text), unsafe_allow_html=True)

    if exp_text:
        with st.expander(guide_title):
            st.markdown(render_markdown_html(exp_text), unsafe_allow_html=True)

def _render_sql_sandbox(block: Dict[str, Any], subject_id: str, case_id: int, module_idx: int, block_idx: int):
    ckey = f"{subject_id}_{case_id}_m{module_idx}_b{block_idx}"
    safe_title = html.escape(str(block.get("title", "Query Lab")))
    st.markdown(f'<h3 style="margin-top:16px;margin-bottom:8px;">SQL Sandbox: {safe_title}{_solved_badge(ckey)}</h3>', unsafe_allow_html=True)
    if block.get("context"):
        st.markdown(render_markdown_html(block["context"]), unsafe_allow_html=True)

    init_script = block.get("init_script", "")
    sol_query = block.get("solution_query", "")

    if init_script.strip():
        tables = runners.inspect_sql_schema(init_script)
        if tables:
            with st.expander(f"Schema & Seed Rows ({len(tables)} table{'s' if len(tables) != 1 else ''})", expanded=True):
                t_cols = st.columns(min(len(tables), 2))
                for idx_t, (tname, df) in enumerate(tables.items()):
                    with t_cols[idx_t % min(len(tables), 2)]:
                        st.markdown(f"**Table `{tname}`** — `{len(df)}` rows × `{len(df.columns)}` cols")
                        st.dataframe(df, use_container_width=True, hide_index=True)

    editor_key = f"sql_editor_{ckey}"
    starter_sql = block.get("starter_query") or "-- Write your SQL query below\n"
    user_sql = _render_ace_or_textarea(editor_key, starter_sql, language="sql", height=180, allow_solution=sol_query or None)

    c_run, c_hint = st.columns([1.3, 4.7])
    with c_run:
        run_sql_btn = st.button("Execute SQL", type="primary", key=f"run_sql_{ckey}", use_container_width=True)
    if block.get("hint"):
        with st.expander("Query Hint"):
            st.markdown(render_markdown_html(block["hint"]), unsafe_allow_html=True)

    if run_sql_btn and _check_exec_cooldown():
        ok, res, err = runners.run_sql(user_sql, schema_ddl=init_script)
        if not ok:
            st.error(f"**SQL Execution Error:**\n\n`{err}`")
        else:
            if hasattr(res, "columns"):
                st.success(f"**Query Executed** — Returned {len(res)} row(s).")
                st.dataframe(res, use_container_width=True, hide_index=True)
            else:
                st.success(f"**{res}**")

            if sol_query.strip():
                check = runners.verify_sql_sandbox(user_sql, sol_query, schema_ddl=init_script)
                if check.get("passed"):
                    st.success("**Verified!** Your query output & database state match the target solution.")
                    _award_xp_with_feedback(subject_id, 25, ckey)
                else:
                    detail = check.get("error") or "Output or resulting database schema differs from target solution."
                    st.warning(f"**Query ran cleanly, but check mismatch:** {detail}")
                    exp_df = check.get("expected_df")
                    if exp_df is not None and hasattr(exp_df, "columns"):
                        with st.expander("Expected Output Preview"):
                            st.dataframe(exp_df, use_container_width=True, hide_index=True)
            else:
                _award_xp_with_feedback(subject_id, 25, ckey)

    if block.get("explanation"):
        with st.expander("Architectural Breakdown & Query Explanation"):
            st.markdown(render_markdown_html(block["explanation"]), unsafe_allow_html=True)

def _render_code_lab(block: Dict[str, Any], subject_id: str, case_id: int, module_idx: int, block_idx: int):
    ckey = f"{subject_id}_{case_id}_m{module_idx}_b{block_idx}"
    explicit_lang = (block.get("language") or "").strip().lower()
    is_cpp = (explicit_lang in ("cpp", "c++", "c_cpp")) if explicit_lang else (subject_id == "oop")
    editor_lang = "c_cpp" if is_cpp else "python"
    sol_code = block.get("solution_code") or block.get("solution") or ""

    safe_title = html.escape(str(block.get("title", "Interactive Implementation Lab")))
    st.markdown(f'<h3 style="margin-top:16px;margin-bottom:8px;">{safe_title}{_solved_badge(ckey)}</h3>', unsafe_allow_html=True)
    instr = block.get("instructions") or block.get("instruction") or ""
    if instr:
        st.markdown(render_markdown_html(instr), unsafe_allow_html=True)

    tab_code, tab_why, tab_alternatives, tab_edge_cases = st.tabs([
        "Code Editor & Execution",
        "Why It Works & Complexity",
        "Alternatives & Trade-offs",
        "Edge Cases & Failure Modes"
    ])

    with tab_code:
        starter = block.get("starter_code", "// Write C++ code here\n" if is_cpp else "# Write Python code here\n")
        user_code = _render_ace_or_textarea(f"code_editor_{ckey}", starter, language=editor_lang, height=280, allow_solution=sol_code or None)

        default_stdin = block.get("stdin_input", "")
        stdin_data = default_stdin
        if default_stdin or any(tok in (starter + sol_code) for tok in ("std::cin", "cin >>", "getline(", "input(")):
            stdin_data = st.text_input(
                "Program Stdin Input:",
                value=default_stdin,
                key=f"stdin_{ckey}",
                help="Standard input passed to std::cin / input()."
            )

        if block.get("hint"):
            with st.expander("Implementation Hint"):
                st.markdown(render_markdown_html(block["hint"]), unsafe_allow_html=True)

        run_pressed = st.button("Run & Verify Code", type="primary", key=f"run_btn_{ckey}")
        if run_pressed and _check_exec_cooldown():
            with st.spinner("Compiling & executing in isolated sandbox..."):
                if is_cpp:
                    success, stdout, stderr = runners.run_cpp(user_code, input_data=stdin_data)
                else:
                    test_code = block.get("test_code", "")
                    success, stdout, stderr = runners.run_py(user_code, input_data=stdin_data, extra_code=test_code)

                if not success:
                    st.error("**Execution Error Encountered:**")
                    st.code(stderr if stderr else stdout, language="text")
                else:
                    st.success("**Code Executed Successfully**")
                    if stdout and stdout.strip():
                        st.code(stdout, language="text")
                    else:
                        st.info("(Program finished cleanly with no console output)")

                    expected_out = (block.get("expected_output") or "").strip()
                    if expected_out:
                        actual_norm = "\n".join(ln.rstrip() for ln in (stdout or "").strip().splitlines())
                        exp_norm = "\n".join(ln.rstrip() for ln in expected_out.splitlines())
                        if actual_norm == exp_norm:
                            st.success("**Exact Expected Output Matched**")
                            _award_xp_with_feedback(subject_id, 30, ckey)
                        else:
                            st.warning("**Output Mismatch:** Compare your actual output against expected output below.")
                            c_e1, c_e2 = st.columns(2)
                            with c_e1:
                                st.markdown("**Expected Output:**")
                                st.code(expected_out, language="text")
                            with c_e2:
                                st.markdown("**Your Output:**")
                                st.code((stdout or "").strip() or "(empty)", language="text")
                    else:
                        _award_xp_with_feedback(subject_id, 30, ckey)

    with tab_why:
        why_text = block.get("why_it_works") or block.get("why_works") or block.get("explanation") or ""
        comp_text = block.get("complexity") or ""
        if why_text:
            st.markdown(render_markdown_html(why_text), unsafe_allow_html=True)
        if comp_text:
            st.markdown("#### Time & Space Complexity")
            st.markdown(render_markdown_html(comp_text), unsafe_allow_html=True)
        if not why_text and not comp_text:
            st.info("Ensure strict type contracts, clean modularity, and deterministic state transitions.")

    with tab_alternatives:
        alts = block.get("alternatives")
        if isinstance(alts, list) and alts:
            for item in alts:
                if isinstance(item, dict):
                    st.markdown(render_markdown_html(f"- **{item.get('title', 'Alternative')}**: {item.get('desc', '')}"), unsafe_allow_html=True)
                else:
                    st.markdown(render_markdown_html(f"- {item}"), unsafe_allow_html=True)
        elif isinstance(alts, str) and alts.strip():
            st.markdown(render_markdown_html(alts), unsafe_allow_html=True)
        else:
            st.info("Evaluate memory vs CPU trade-offs and synchronous vs decoupled execution paths.")

    with tab_edge_cases:
        ec = block.get("edge_cases")
        if isinstance(ec, list) and ec:
            for item in ec:
                if isinstance(item, dict):
                    st.markdown(
                        f'<div class="gh-alert gh-alert-warning">'
                        f'<div class="gh-alert-title">{html.escape(str(item.get("title", "Edge Case")))}</div>'
                        f'<div class="gh-alert-body">{render_markdown_html(str(item.get("desc", "")))}</div>'
                        f'</div>',
                        unsafe_allow_html=True,
                    )
                else:
                    st.markdown(render_markdown_html(f"- {item}"), unsafe_allow_html=True)
        elif isinstance(ec, str) and ec.strip():
            st.markdown(render_markdown_html(ec), unsafe_allow_html=True)
        else:
            st.info("Test for empty inputs, null boundaries, concurrency races, and integer overflow/precision limits.")

def _render_dsa_problem(block: Dict[str, Any], subject_id: str, case_id: int, module_idx: int, block_idx: int):
    ckey = f"{subject_id}_{case_id}_m{module_idx}_b{block_idx}"
    title = html.escape(str(block.get("title", "DSA Coding Challenge")))
    diff = str(block.get("difficulty", "Medium")).strip()
    diff_cls = {"easy": "diff-easy", "medium": "diff-medium", "hard": "diff-hard"}.get(diff.lower(), "diff-medium")
    pattern = html.escape(str(block.get("pattern", "Algorithm Design")))
    t_time = html.escape(str(block.get("target_time", "O(N)")))
    t_space = html.escape(str(block.get("target_space", "O(N)")))
    source_tag = html.escape(str(block.get("platform_style", "Online Judge Problem")))

    stmt_html = render_markdown_html(block.get("statement", ""))

    examples_html = ""
    for ex_idx, ex in enumerate(block.get("examples", []), 1):
        ex_in = html.escape(str(ex.get("input", "")))
        ex_out = html.escape(str(ex.get("output", "")))
        ex_exp = render_markdown_html(str(ex.get("explanation", ""))) if ex.get("explanation") else ""
        exp_line = f'<div style="color:#D4D4D8;font-family:inherit;margin-top:6px;"><strong>Explanation:</strong> {ex_exp}</div>' if ex_exp else ""
        examples_html += (
            f'<div class="dsa-example-box">'
            f'<div style="color:#A5B4FC;font-weight:700;font-size:0.72rem;text-transform:uppercase;margin-bottom:4px;">Example {ex_idx}</div>'
            f'<div><strong style="color:#71717A;">Input:</strong> <code>{ex_in}</code></div>'
            f'<div><strong style="color:#71717A;">Output:</strong> <code style="color:#34D399;">{ex_out}</code></div>'
            f'{exp_line}</div>'
        )

    constraints = block.get("constraints", [])
    cons_html = ""
    if constraints:
        items_li = "".join(f"<li>{render_markdown_html(str(c))}</li>" for c in constraints)
        cons_html = (
            f'<div class="dsa-constraint-box">'
            f'<div style="color:#71717A;font-weight:700;font-size:0.72rem;text-transform:uppercase;margin-bottom:6px;">Constraints &amp; Bounds</div>'
            f'<ul style="margin:0;padding-left:20px;">{items_li}</ul></div>'
        )

    st.markdown(
        f'<div class="dsa-judge-card">'
        f'<div class="card-kicker" style="color:#38BDF8;">{source_tag}</div>'
        f'<div class="card-heading" style="color:#FAFAFA;font-size:1.30rem;margin-bottom:10px;">{title}{_solved_badge(ckey)}</div>'
        f'<div class="dsa-meta-bar">'
        f'<span class="diff-pill {diff_cls}">{html.escape(diff)}</span>'
        f'<span class="pattern-pill">Pattern: {pattern}</span>'
        f'<span class="complexity-pill">Time: {t_time}</span>'
        f'<span class="complexity-pill">Space: {t_space}</span>'
        f'</div>'
        f'<div class="card-body">{stmt_html}</div>'
        f'{examples_html}{cons_html}</div>',
        unsafe_allow_html=True,
    )

    tab_solve, tab_approach, tab_dry, tab_edges = st.tabs([
        "Code & Online Judge",
        "Approach Ladder",
        "Dry Run & Complexity",
        "Edge Cases & Follow-ups",
    ])

    with tab_solve:
        lang_choice = st.radio(
            "Select Judge Language:",
            ["Python 3", "C++17 (STL)"],
            horizontal=True,
            key=f"dsa_lang_{ckey}",
        )
        is_cpp = ("C++" in lang_choice)
        lang_suffix = "cpp" if is_cpp else "py"
        starter = block.get("starter_cpp" if is_cpp else "starter_py", "")
        sol_code = block.get("solution_cpp" if is_cpp else "solution_py", "")
        harness = block.get("harness_cpp" if is_cpp else "harness_py", "")
        preamble = block.get("preamble_cpp" if is_cpp else "preamble_py", "")

        user_code = _render_ace_or_textarea(
            f"dsa_editor_{ckey}_{lang_suffix}",
            starter,
            language="c_cpp" if is_cpp else "python",
            height=330,
            allow_solution=sol_code or None,
        )

        if block.get("hint"):
            with st.expander("Algorithm Hint"):
                st.markdown(render_markdown_html(block["hint"]), unsafe_allow_html=True)

        c_run, c_sub, _ = st.columns([1.4, 1.6, 2.0])
        with c_run:
            run_samples = st.button("Run Sample Tests", key=f"dsa_sample_{ckey}", use_container_width=True)
        with c_sub:
            submit_all = st.button("Submit Solution", type="primary", key=f"dsa_submit_{ckey}", use_container_width=True)

        if (run_samples or submit_all) and _check_exec_cooldown():
            sample_only = bool(run_samples and not submit_all)
            with st.spinner("Compiling & judging against test cases..."):
                res = runners.run_dsa_judge(
                    "cpp" if is_cpp else "python",
                    user_code,
                    harness,
                    preamble_code=preamble,
                    sample_only=sample_only,
                    timeout=8,
                )
            st.session_state[f"dsa_res_{ckey}"] = (sample_only, lang_choice, res)
            if not sample_only and res.get("verdict") == "Accepted":
                _award_xp_with_feedback(subject_id, 35, ckey)

        saved_res = st.session_state.get(f"dsa_res_{ckey}")
        if saved_res:
            is_sample_mode, used_lang, res = saved_res
            verdict = res.get("verdict", "Runtime Error")
            passed_cnt = res.get("passed_count", 0)
            total_cnt = res.get("total_count", 0)
            mode_lbl = "Sample Run" if is_sample_mode else "Full Judge Submission"

            if verdict == "Accepted":
                v_cls = "verdict-accepted"
                v_msg = f"{verdict} — {passed_cnt}/{total_cnt} Test Cases Passed"
            elif verdict == "Wrong Answer":
                v_cls = "verdict-wa"
                v_msg = f"Wrong Answer — {passed_cnt}/{total_cnt} Test Cases Passed"
            else:
                v_cls = "verdict-err"
                v_msg = f"{verdict}"

            st.markdown(
                f'<div class="dsa-verdict-banner {v_cls}">'
                f'<span>{html.escape(v_msg)}</span>'
                f'<span style="font-size:0.78rem;opacity:0.9;">{html.escape(used_lang)} · {mode_lbl}</span>'
                f'</div>',
                unsafe_allow_html=True,
            )

            if res.get("error_detail"):
                st.code(res["error_detail"], language="text")

            for tc in res.get("cases", []):
                tc_ok = bool(tc.get("passed"))
                tc_cls = "dsa-tc-pass" if tc_ok else "dsa-tc-fail"
                tc_badge = "PASS" if tc_ok else "FAIL"
                tc_color = "#34D399" if tc_ok else "#F87171"
                err_html = f'<div style="color:#FCA5A5;margin-top:4px;"><strong>Error:</strong> <code>{html.escape(str(tc["error"]))}</code></div>' if tc.get("error") else ""
                st.markdown(
                    f'<div class="dsa-tc-card {tc_cls}">'
                    f'<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:4px;">'
                    f'<strong style="color:#FAFAFA;">{html.escape(str(tc.get("name", "Test")))}</strong>'
                    f'<span style="color:{tc_color};font-weight:700;font-family:\'JetBrains Mono\',monospace;">{tc_badge} <span style="color:#71717A;font-weight:500;margin-left:8px;">{tc.get("time_ms", 0)} ms</span></span>'
                    f'</div>'
                    f'<div style="font-family:\'JetBrains Mono\',Menlo,monospace;color:#D4D4D8;font-size:0.82rem;">'
                    f'<div><span style="color:#71717A;">Input:</span> {html.escape(str(tc.get("input", "")))}</div>'
                    f'<div><span style="color:#71717A;">Expected:</span> <span style="color:#93C5FD;">{html.escape(str(tc.get("expected", "")))}</span></div>'
                    f'<div><span style="color:#71717A;">Output:</span> <span style="color:{tc_color};">{html.escape(str(tc.get("actual", "")))}</span></div>'
                    f'{err_html}</div></div>',
                    unsafe_allow_html=True,
                )

            if res.get("debug_stdout"):
                with st.expander("Console Stdout / Debug Output", expanded=True):
                    st.code(res["debug_stdout"], language="text")

    with tab_approach:
        ladder = block.get("approach_ladder", {})
        if isinstance(ladder, dict) and ladder:
            steps_meta = [
                ("brute", "Step 1: Brute Force Baseline", "#F87171"),
                ("better", "Step 2: Intermediate Optimization", "#FBBF24"),
                ("optimal", "Step 3: Optimal Production Solution", "#34D399"),
            ]
            for k_step, label_step, col_step in steps_meta:
                if ladder.get(k_step):
                    st.markdown(
                        f'<div class="trace-step" style="border-left-color:{col_step};">'
                        f'<strong style="color:{col_step};">{label_step}</strong>'
                        f'<div style="margin-top:6px;">{render_markdown_html(str(ladder[k_step]))}</div>'
                        f'</div>',
                        unsafe_allow_html=True,
                    )
        else:
            st.info("Analyze the bottleneck in nested brute-force scans and replace O(N) lookups with O(1)/O(log N) structures or monotonic invariants.")

    with tab_dry:
        if block.get("dry_run"):
            st.markdown(render_markdown_html(block["dry_run"]), unsafe_allow_html=True)
        if block.get("complexity_analysis"):
            st.markdown(render_markdown_html(block["complexity_analysis"]), unsafe_allow_html=True)
        elif not block.get("dry_run"):
            st.markdown(f"**Target Time:** `{block.get('target_time', 'O(N)')}` · **Target Space:** `{block.get('target_space', 'O(N)')}`")

    with tab_edges:
        edges = block.get("edge_cases", [])
        if isinstance(edges, list) and edges:
            for item in edges:
                if isinstance(item, dict):
                    st.markdown(
                        f'<div class="gh-alert gh-alert-warning">'
                        f'<div class="gh-alert-title">{html.escape(str(item.get("title", "Edge Case")))}</div>'
                        f'<div class="gh-alert-body">{render_markdown_html(str(item.get("desc", "")))}</div></div>',
                        unsafe_allow_html=True,
                    )
                else:
                    st.markdown(render_markdown_html(f"- {item}"), unsafe_allow_html=True)
        elif isinstance(edges, str) and edges.strip():
            st.markdown(render_markdown_html(edges), unsafe_allow_html=True)
        if block.get("follow_ups"):
            st.markdown("#### Follow-up Variations")
            st.markdown(render_markdown_html(block["follow_ups"]), unsafe_allow_html=True)

def render_block(block: Dict[str, Any], subject_id: str, case_id: int, module_idx: int, block_idx: int):
    btype = block.get("type")
    
    if btype in ("story", "markdown", "narrative", "text"):
        raw_text = block.get("text") or block.get("content", "")
        html_content = render_markdown_html(raw_text)
        title = block.get("title", "")
        title_html = f'<div class="card-heading heading-briefing">{html.escape(str(title))}</div>' if title else ""
        card_html = (
            f'<div class="briefing-card">\n'
            f'<div class="card-kicker kicker-briefing">MISSION BRIEFING</div>\n'
            f'{title_html}\n'
            f'<div class="card-body">{html_content}</div>\n'
            f'</div>'
        )
        st.markdown(card_html, unsafe_allow_html=True)
        
    elif btype == "objective":
        raw_content = block.get("explanation") or block.get("content", "")
        html_content = render_markdown_html(raw_content)
        title = block.get("title", "")
        title_html = ""
        if title and title.strip().lower() not in ("module objective", "learning objective", "objective"):
            title_html = f'<div class="card-heading heading-objective">{html.escape(str(title))}</div>'
        card_html = (
            f'<div class="objective-card">\n'
            f'<div class="card-kicker kicker-objective">LEARNING OBJECTIVE</div>\n'
            f'{title_html}\n'
            f'<div class="card-body">{html_content}</div>\n'
            f'</div>'
        )
        st.markdown(card_html, unsafe_allow_html=True)
        
    elif btype in ("concept", "theory"):
        raw_content = block.get("explanation") or block.get("content", "")
        html_content = render_markdown_html(raw_content)
        title = html.escape(str(block.get("title", "Core Architecture & Theory")))
        title_html = f'<div class="card-heading heading-theory">{title}</div>'
        tech_html_box = ""
        if "technical_explanation" in block:
            tech_inner = render_markdown_html(block["technical_explanation"])
            tech_html_box = (
                f'<div class="theory-tech-box">\n'
                f'<span class="theory-tech-label">Architectural Invariants &amp; Mechanics</span>\n'
                f'<div class="card-body" style="margin-top: 6px; font-size: 0.93rem; color: #D4D4D8;">{tech_inner}</div>\n'
                f'</div>'
            )
        card_html = (
            f'<div class="theory-card">\n'
            f'<div class="card-kicker kicker-theory">ARCHITECTURE &amp; THEORY</div>\n'
            f'{title_html}\n'
            f'<div class="card-body">{html_content}</div>\n'
            f'{tech_html_box}\n'
            f'</div>'
        )
        st.markdown(card_html, unsafe_allow_html=True)
        if "analogy" in block:
            st.info(f"**Analogy:** {block['analogy']}")
            
    elif btype == "problem":
        raw_text = block.get("text") or block.get("content", "")
        html_content = render_markdown_html(raw_text)
        title = html.escape(str(block.get("title", "Architectural Incident")))
        card_html = (
            f'<div class="incident-card">\n'
            f'<div class="card-kicker kicker-incident">INCIDENT REPORT</div>\n'
            f'<div class="card-heading heading-incident">{title}</div>\n'
            f'<div class="card-body">{html_content}</div>\n'
            f'</div>'
        )
        st.markdown(card_html, unsafe_allow_html=True)

    elif btype in ("mermaid_diagram", "visual"):
        if "title" in block: st.markdown(f"#### {block['title']}")
        if "explanation" in block: st.markdown(clean_newlines(block["explanation"]))
        diag_code = block.get("code") or block.get("data") or block.get("mermaid", "")
        v_type = block.get("visual_type")
        if v_type == "text" or not is_mermaid_diagram(diag_code):
            render_ascii_diagram(diag_code, title=block.get("title", "ARCHITECTURAL SCHEMATIC"))
        else:
            st_mermaid(diag_code, height=block.get("height"))

    elif btype == "visualization":
        comp_name = block.get("component")
        cfg = block.get("config", {})
        title = html.escape(str(block.get("title", "Interactive Lab")))
        with st.container(border=True):
            st.markdown(
                f'<div class="stage-vis-body visualizer-title" style="margin-bottom:12px;padding-bottom:10px;border-bottom:1px solid rgba(255,255,255,0.09);">{title}</div>',
                unsafe_allow_html=True,
            )
            if comp_name:
                try:
                    import sys
                    networks_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "Networks")
                    if networks_dir not in sys.path:
                        sys.path.insert(0, networks_dir)

                    # Establish course context if needed
                    active_subj_key = subject_id or st.session_state.get("nav_subject", "")
                    smeta = SUBJECT_REGISTRY.get(active_subj_key, {})
                    c_id = smeta.get("course_id", smeta.get("id"))
                    if c_id:
                        try:
                            from core.course_context import set_active_course
                            from core.course_loader import load_course
                            set_active_course(load_course(c_id))
                        except Exception:
                            st.session_state["_active_course_id"] = c_id

                    from components.visualization_registry import render_visualization
                    run_cfg = dict(cfg) if isinstance(cfg, dict) else {}
                    run_cfg.setdefault("instance_id", f"{subject_id}_{case_id}_m{module_idx}_b{block_idx}")
                    _orig_plotly = st.plotly_chart
                    _chart_seq = [0]
                    _vis_iid = run_cfg["instance_id"]

                    def _scoped_plotly_chart(figure_or_data, *args, **kwargs):
                        if kwargs.get("key") is None:
                            _chart_seq[0] += 1
                            kwargs["key"] = f"__vis_chart_{_vis_iid}_{_chart_seq[0]}"
                        return _orig_plotly(figure_or_data, *args, **kwargs)

                    st.plotly_chart = _scoped_plotly_chart
                    try:
                        render_visualization(comp_name, config=run_cfg)
                    finally:
                        st.plotly_chart = _orig_plotly
                except Exception as e:
                    import logging
                    import traceback
                    logging.getLogger("learning_platform").error(
                        f"Visualization component {comp_name} render failed: {e}\n{traceback.format_exc()}"
                    )
                    st.warning(f"Interactive component `{comp_name}` could not be loaded: {e}")

    elif btype == "visual_stepper":
        if "title" in block: st.markdown(f"#### {block['title']}")
        steps = block.get("steps", [])
        if steps:
            step_key = f"stepper_{subject_id}_{case_id}_{module_idx}_{block_idx}"
            if step_key not in st.session_state:
                st.session_state[step_key] = 0
            
            step_idx = max(0, min(int(st.session_state[step_key]), len(steps) - 1))
            step = steps[step_idx]
            
            c_prev, c_center, c_next = st.columns([1, 2, 1])
            with c_prev:
                if st.button("Prev Step", key=f"btn_prev_{step_key}", disabled=(step_idx <= 0), use_container_width=True):
                    st.session_state[step_key] = max(0, step_idx - 1)
                    st.rerun()
            with c_center:
                selected_num = st.selectbox(
                    "Jump to step",
                    options=list(range(1, len(steps) + 1)),
                    index=step_idx,
                    key=f"select_{step_key}",
                    label_visibility="collapsed",
                    format_func=lambda x: f"Step {x} of {len(steps)}"
                )
                if selected_num - 1 != step_idx:
                    st.session_state[step_key] = selected_num - 1
                    st.rerun()
            with c_next:
                if st.button("Next Step", key=f"btn_next_{step_key}", disabled=(step_idx >= len(steps) - 1), use_container_width=True):
                    st.session_state[step_key] = min(len(steps) - 1, step_idx + 1)
                    st.rerun()
            
            step_html = (
                f'<div class="trace-step" style="border-left-width:3px;padding:12px 16px;margin:10px 0 14px 0;">\n'
                f'<span style="color: #A5B4FC; font-family: \'JetBrains Mono\', monospace; font-weight: 600; font-size: 0.78rem; text-transform: uppercase;">Step {step_idx + 1} of {len(steps)}</span>\n'
                f'<div style="color: #FAFAFA; margin-top: 4px; font-size: 0.96rem; line-height: 1.55;">{render_markdown_html(step.get("explanation", ""))}</div>\n'
                f'</div>'
            )
            st.markdown(step_html, unsafe_allow_html=True)
            st_mermaid(step.get("mermaid_code", ""), height=block.get("height"))

    elif btype == "header":
        meta = block.get("metadata", {}) or {}
        diff = html.escape(str(meta.get("difficulty", "Core")))
        dur = html.escape(str(meta.get("time", "15m")))
        chips = "".join(f'<span class="concept-chip">{html.escape(str(c))}</span>' for c in meta.get("concepts", []))
        banner = (
            f'<div class="oop-header-banner">'
            f'<div class="card-kicker kicker-objective">MODULE BRIEFING · {diff.upper()} · {dur}</div>'
            f'<div style="font-size:1.25rem;font-weight:700;color:#FAFAFA;margin-bottom:4px;">{html.escape(str(block.get("title", "")))}</div>'
            f'<div style="color:#A1A1AA;font-size:0.92rem;margin-bottom:8px;">{html.escape(str(block.get("subtitle", "")))}</div>'
            f'<div>{chips}</div>'
            f'</div>'
        )
        st.markdown(banner, unsafe_allow_html=True)

    elif btype == "worked_example":
        title = html.escape(str(block.get("title", "Worked Walkthrough")))
        steps = block.get("steps", [])
        rows_html = ""
        for idx_s, s_item in enumerate(steps, 1):
            txt_s = s_item.get("text") or str(s_item) if isinstance(s_item, dict) else str(s_item)
            txt_s = re.sub(r"^\d+\.\s*", "", txt_s.strip())
            rows_html += f'<div class="trace-step"><strong>Step {idx_s}:</strong> {render_markdown_html(txt_s)}</div>'
        st.markdown(
            f'<div class="concept-card"><div class="card-kicker kicker-concept">WORKED EXAMPLE</div>'
            f'<div class="card-heading heading-concept">{title}</div>{rows_html}</div>',
            unsafe_allow_html=True,
        )

    elif btype == "reflection":
        ckey = f"{subject_id}_{case_id}_m{module_idx}_b{block_idx}"
        q_html = render_markdown_html(block.get("question", ""))
        st.markdown(
            f'<div class="scenario-card"><div class="card-kicker kicker-scenario">ENGINEERING REFLECTION</div>'
            f'<div class="card-body">{q_html}</div></div>',
            unsafe_allow_html=True,
        )
        note_key = f"refl_{ckey}"
        note = st.text_area("Jot down your engineering hypothesis (optional):", key=note_key, height=85, placeholder="Write your reasoning before advancing...")
        if st.button("Save Reflection Note", key=f"refl_btn_{ckey}"):
            if note.strip():
                st.success("Reflection captured in your active investigation session.")
            else:
                st.info("Write a brief thought above to record your synthesis.")

    elif btype == "data_explorer":
        st.markdown(f"### Interactive Data Explorer: {block.get('title', '')}")
        if block.get("context"):
            st.markdown(render_markdown_html(block["context"]), unsafe_allow_html=True)
        if block.get("scenario") == "update_anomaly":
            import pandas as pd
            c1, c2 = st.columns(2)
            with c1:
                st.markdown("**Payroll Department Ledger (Stale)**")
                st.dataframe(pd.DataFrame({"Name": ["John Smith"], "Address": ["Sector A"], "Salary": [50000]}), use_container_width=True, hide_index=True)
            with c2:
                st.markdown("**Housing Department Ledger (Updated)**")
                st.dataframe(pd.DataFrame({"Name": ["John Smith"], "Address": ["Sector B"], "Rent": [1200]}), use_container_width=True, hide_index=True)
            if st.button("Attempt Cross-File Synchronization", key=f"sync_{subject_id}_{case_id}_{module_idx}_{block_idx}"):
                st.error("Synchronization Failed: Flat file silos lack foreign keys or atomic transactions — permanent update anomaly detected.")

    elif btype == "mental_model":
        title = block.get("title", "Mental Model")
        data = str(block.get("data") or block.get("content") or "")
        if is_mermaid_diagram(data):
            st.markdown(f"#### {title}")
            st_mermaid(data)
        else:
            render_ascii_diagram(data, title=title)

    elif btype == "annotated_code":
        st.markdown(f"#### Code Dissection: {block.get('title', 'Annotated Implementation')}")
        code_txt = block.get("code", "")
        lang = block.get("language") or ("cpp" if subject_id == "oop" else "python")
        st.code(code_txt, language=lang)
        for ann in block.get("annotations", []):
            line_ref = html.escape(str(ann.get("line", "")))
            ann_txt = render_markdown_html(str(ann.get("text", "")))
            st.markdown(
                f'<div class="trace-step"><code style="color:#A5B4FC;">{line_ref}</code><div style="margin-top:4px;">{ann_txt}</div></div>',
                unsafe_allow_html=True,
            )

    elif btype == "execution_trace":
        st.markdown(f"#### Execution Trace: {block.get('title', '')}")
        lang = block.get("language") or ("cpp" if subject_id == "oop" else "python")
        if block.get("code"):
            st.code(block["code"], language=lang)
        for idx_t, step_t in enumerate(block.get("trace", []), 1):
            st.markdown(f'<div class="trace-step"><strong>Trace #{idx_t}:</strong> {render_markdown_html(str(step_t))}</div>', unsafe_allow_html=True)

    elif btype == "memory_layout":
        st.markdown(f"#### RAM & Memory Layout: {block.get('title', '')}")
        if block.get("explanation"):
            st.markdown(render_markdown_html(block["explanation"]), unsafe_allow_html=True)
        cells_html = "".join(
            f'<div class="memory-cell">'
            f'<div class="memory-addr">{html.escape(str(c.get("address", "")))}</div>'
            f'<div class="memory-val">{html.escape(str(c.get("value", "")))}</div>'
            f'<div class="memory-lbl">{html.escape(str(c.get("label", "")))}</div>'
            f'</div>'
            for c in block.get("cells", [])
        )
        st.markdown(f'<div class="memory-grid">{cells_html}</div>', unsafe_allow_html=True)

    elif btype in ("wrong_approach", "correct_approach"):
        is_bad = (btype == "wrong_approach")
        cls = "approach-wrong" if is_bad else "approach-correct"
        kicker = "ANTIPATTERN / FRAGILE APPROACH" if is_bad else "IDIOMATIC ENGINEERING APPROACH"
        st.markdown(
            f'<div class="{cls}"><div class="card-kicker" style="color:{"#F87171" if is_bad else "#34D399"};">{kicker}</div>'
            f'<div class="card-heading" style="color:#FAFAFA;">{html.escape(str(block.get("title", "")))}</div></div>',
            unsafe_allow_html=True,
        )
        if block.get("code"):
            st.code(block["code"], language=block.get("language") or ("cpp" if subject_id == "oop" else "python"))
        if block.get("explanation"):
            st.markdown(render_markdown_html(block["explanation"]), unsafe_allow_html=True)

    elif btype == "comparison_table":
        st.markdown(f"#### {block.get('title', 'Technical Comparison')}")
        headers = block.get("headers", [])
        rows = block.get("rows", [])
        th = "".join(f"<th>{html.escape(str(h))}</th>" for h in headers)
        tb = "".join(
            "<tr>" + "".join(f"<td>{html.escape(str(cell))}</td>" for cell in row) + "</tr>"
            for row in rows
        )
        st.markdown(f"<table><thead><tr>{th}</tr></thead><tbody>{tb}</tbody></table>", unsafe_allow_html=True)

    elif btype == "real_world_analogy":
        title = html.escape(str(block.get("title", "Real-World Analogy")))
        body = render_markdown_html(block.get("content", ""))
        st.markdown(
            f'<div class="analogy-card"><div class="card-kicker" style="color:#FBBF24;">REAL-WORLD ANALOGY</div>'
            f'<div class="card-heading" style="color:#FAFAFA;">{title}</div><div class="card-body">{body}</div></div>',
            unsafe_allow_html=True,
        )

    elif btype == "common_mistakes":
        st.markdown(f"#### Common Pitfalls: {block.get('title', '')}")
        for m in block.get("mistakes", []):
            m_title = html.escape(str(m.get("title", "Pitfall"))) if isinstance(m, dict) else "Pitfall"
            m_desc = render_markdown_html(str(m.get("desc", ""))) if isinstance(m, dict) else render_markdown_html(str(m))
            st.markdown(
                f'<div class="gh-alert gh-alert-caution"><div class="gh-alert-title">{m_title}</div>'
                f'<div class="gh-alert-body">{m_desc}</div></div>',
                unsafe_allow_html=True,
            )

    elif btype in ("micro_challenge", "mastery_challenge", "interactive"):
        _render_mcq_challenge(
            block, subject_id, case_id, module_idx, block_idx,
            form_prefix="mc", icon="", title=block.get("title", "Concept Check"), xp_reward=15,
        )

    elif btype == "think_first":
        _render_mcq_challenge(
            block, subject_id, case_id, module_idx, block_idx,
            form_prefix="tf", icon="", title=block.get("title", "Think First: Predict the Outcome"), xp_reward=15,
            submit_label="Check Prediction",
        )

    elif btype == "debugger":
        scen_html = (
            f'<div class="gh-alert gh-alert-warning">'
            f'<div class="gh-alert-title">SYSTEM BUG SCENARIO</div>'
            f'<div class="gh-alert-body">{render_markdown_html(block.get("scenario", ""))}</div>'
            f'</div>'
        )
        _render_mcq_challenge(
            block, subject_id, case_id, module_idx, block_idx,
            form_prefix="dbg", icon="", title=f"Root-Cause Debugger: {block.get('title', '')}",
            xp_reward=20, submit_label="Diagnose Bug", preamble_html=scen_html,
            radio_label="Select the root cause:",
        )

    elif btype in ("scenario_decision", "dilemma", "tradeoff_dilemma"):
        scenario_html = render_markdown_html(block.get("scenario") or block.get("content", ""))
        title = block.get("title", "Engineering Decision Dilemma")
        scen_card = (
            f'<div class="scenario-card">\n'
            f'<div class="card-kicker kicker-scenario">ARCHITECTURAL TRADE-OFF</div>\n'
            f'<div class="card-heading heading-scenario">{html.escape(str(title))}</div>\n'
            f'<div class="card-body">{scenario_html}</div>\n'
            f'</div>'
        )
        _render_mcq_challenge(
            block, subject_id, case_id, module_idx, block_idx,
            form_prefix="scen", icon="", title=title, xp_reward=25,
            submit_label="Submit Strategic Decision",
            guide_title="Reveal Trade-off Breakdown & Best Practice",
            explanation_key="rationale", preamble_html=scen_card,
            radio_label="Choose your course of action:", is_strategic=True,
        )

    elif btype in ("calculation_challenge", "metric_challenge"):
        ckey = f"{subject_id}_{case_id}_m{module_idx}_b{block_idx}"
        safe_title = html.escape(str(block.get("title", "Engineering Metric Calculation")))
        st.markdown(f'<h3 style="margin-top:16px;margin-bottom:8px;">{safe_title}{_solved_badge(ckey)}</h3>', unsafe_allow_html=True)
        if block.get("formula"):
            st.markdown(
                f'<div style="background: #111114; border: 1px solid #222226; border-left: 3px solid #3B82F6; border-radius: 8px; padding: 12px 16px; margin-bottom: 12px;">'
                f'<span style="color: #60A5FA; font-family: \'JetBrains Mono\', monospace; font-weight: 600; font-size: 0.74rem; text-transform: uppercase; letter-spacing: 0.05em;">Governing Formula &amp; Invariants</span>'
                f'<div style="color: #FAFAFA; margin-top: 6px; font-size: 1.00rem;">{render_markdown_html(block["formula"])}</div>'
                f'</div>',
                unsafe_allow_html=True,
            )

        p = block.get("problem") or block.get("question", "")
        st.markdown(f'<div class="card-body" style="margin-bottom: 12px;">{render_markdown_html(p)}</div>', unsafe_allow_html=True)

        with st.form(key=f"calc_form_{ckey}"):
            user_val = st.text_input("Calculated Metric Value:", key=f"calc_input_{ckey}")
            submitted = st.form_submit_button("Verify Metric")
            if submitted:
                expected_val = str(block.get("answer", ""))
                alts = block.get("alternatives", [])
                if check_answer_match(user_val, expected_val, alts):
                    st.success(f"**Exact Calculation!** `{user_val.strip()}` is mathematically correct.")
                    _award_xp_with_feedback(subject_id, 20, ckey)
                else:
                    st.error(f"**Calculation Mismatch.** You computed `{user_val.strip()}`. Expected value: **`{expected_val}`**.")

                if block.get("step_by_step") or block.get("explanation"):
                    with st.container(border=True):
                        st.markdown("#### Step-by-Step Derivation")
                        st.markdown(render_markdown_html(block.get("step_by_step") or block.get("explanation")), unsafe_allow_html=True)

        if block.get("step_by_step") or block.get("explanation"):
            with st.expander("Reveal Full Mathematical Derivation"):
                st.markdown(render_markdown_html(block.get("step_by_step") or block.get("explanation")), unsafe_allow_html=True)

    elif btype in ("diagram_critique", "spot_the_flaw"):
        st.markdown(f"### {block.get('title', 'Diagram Review & Flaw Detection')}")
        if block.get("scenario"):
            st.markdown(f'<div class="card-body" style="margin-bottom: 12px;">{render_markdown_html(block["scenario"])}</div>', unsafe_allow_html=True)
        if block.get("code"):
            st_mermaid(block["code"], height=block.get("height"))
        _render_mcq_challenge(
            block, subject_id, case_id, module_idx, block_idx,
            form_prefix="crit", icon="", title="Identify the Flaw", xp_reward=25,
            submit_label="Submit Diagnostic Review",
            guide_title="Reveal Flaw Analysis & Correction",
            explanation_key="remedy", radio_label="Select detected defect:",
        )

    elif btype == "fill_in_the_blank":
        ckey = f"{subject_id}_{case_id}_m{module_idx}_b{block_idx}"
        safe_title = html.escape(str(block.get("title", "Fill in the Blank Challenge")))
        st.markdown(f'<h3 style="margin-top:16px;margin-bottom:8px;">{safe_title}{_solved_badge(ckey)}</h3>', unsafe_allow_html=True)
        q = block.get("question", "")

        with st.form(key=f"fib_form_{ckey}"):
            st.markdown(render_markdown_html(q.replace("_____", "___")), unsafe_allow_html=True)
            user_ans = st.text_input("Your Answer:", key=f"fib_input_{ckey}")
            submitted = st.form_submit_button("Submit Answer")
            if submitted:
                ans = block.get("answer", "")
                alts = block.get("alternatives", [])
                if check_answer_match(user_ans, ans, alts):
                    st.success(f"**Correct:** `{user_ans.strip()}` is the right answer.")
                    _award_xp_with_feedback(subject_id, 20, ckey)
                else:
                    clean_disp = str(ans).rstrip(".").strip()
                    st.error(f"**Incorrect.** You entered `{user_ans.strip()}`. Expected answer: **`{clean_disp}`**.")

                if block.get("explanation"):
                    with st.container(border=True):
                        st.markdown(render_markdown_html(block.get("explanation")), unsafe_allow_html=True)

        if block.get("explanation"):
            with st.expander("Reveal Answer Explanation"):
                st.markdown(render_markdown_html(block.get("explanation")), unsafe_allow_html=True)

    elif btype == "sql_sandbox":
        _render_sql_sandbox(block, subject_id, case_id, module_idx, block_idx)

    elif btype == "dsa_problem":
        _render_dsa_problem(block, subject_id, case_id, module_idx, block_idx)

    elif btype in ("code_lab", "code_experiment"):
        _render_code_lab(block, subject_id, case_id, module_idx, block_idx)

    else:
        fallback_title = block.get("title") or str(btype or "Note").replace("_", " ").title()
        fallback_body = block.get("content") or block.get("text") or block.get("explanation") or ""
        if fallback_body:
            st.markdown(
                f'<div class="briefing-card"><div class="card-heading heading-briefing">{html.escape(str(fallback_title))}</div>'
                f'<div class="card-body">{render_markdown_html(str(fallback_body))}</div></div>',
                unsafe_allow_html=True,
            )
