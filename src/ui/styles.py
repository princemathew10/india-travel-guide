"""Global colourful India travel theme CSS, mobile responsiveness, and provenance badge helpers."""

from __future__ import annotations

import html

import streamlit as st

PALETTE = {
    "saffron": "#E05A2B",
    "teal": "#0F6E6E",
    "marigold": "#F4A261",
    "gold": "#E9C46A",
    "indigo": "#264653",
    "ivory": "#FAF8F5",
    "sand": "#F2ECE4",
    "slate": "#1E293B",
    "muted": "#64748B",
    "official_bg": "#DCFCE7",
    "official_fg": "#166534",
    "estimated_bg": "#FEF3C7",
    "estimated_fg": "#92400E",
}


def inject_global_css() -> None:
    """Inject responsive, colourful India travel dashboard styles."""
    st.markdown(
        """
        <style>
        /* Layout & typography */
        .block-container {
            padding-top: 1.4rem;
            padding-bottom: 2.5rem;
            max-width: 1280px;
        }
        [data-testid="stSidebar"] {
            background: linear-gradient(180deg, #1E3A46 0%, #0F6E6E 100%);
        }
        [data-testid="stSidebar"] * {
            color: #F8FAFC !important;
        }
        [data-testid="stSidebar"] .stSelectbox label,
        [data-testid="stSidebar"] .stMultiSelect label,
        [data-testid="stSidebar"] .stSlider label {
            color: #FDE68A !important;
            font-weight: 600;
        }
        [data-testid="stSidebar"] input,
        [data-testid="stSidebar"] [data-baseweb="select"] > div {
            color: #1E293B !important;
            background-color: #FFFFFF !important;
        }
        [data-testid="stSidebar"] [data-baseweb="select"] span {
            color: #1E293B !important;
        }
        [data-testid="stSidebar"] [data-baseweb="tag"] {
            background-color: #E05A2B !important;
            color: #FFFFFF !important;
        }
        [data-testid="stSidebar"] [data-baseweb="tag"] span {
            color: #FFFFFF !important;
        }

        /* Hero banner */
        .hero-banner {
            background: linear-gradient(120deg, #E05A2B 0%, #D97706 42%, #0F6E6E 100%);
            border-radius: 18px;
            padding: 1.7rem 2rem;
            color: #FFFFFF;
            margin-bottom: 1.25rem;
            box-shadow: 0 10px 26px rgba(15, 110, 110, 0.16);
        }
        .hero-banner h1 {
            margin: 0 0 0.35rem 0;
            font-size: 2.05rem;
            font-weight: 800;
            color: #FFFFFF;
            letter-spacing: -0.02em;
        }
        .hero-banner p {
            margin: 0;
            font-size: 1.02rem;
            color: rgba(255, 255, 255, 0.94);
            max-width: 780px;
        }

        /* KPI cards */
        .kpi-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(170px, 1fr));
            gap: 0.85rem;
            margin: 0.75rem 0 1.25rem 0;
        }
        .kpi-card {
            background: #FFFFFF;
            border: 1px solid #EAE2D6;
            border-top: 4px solid #E05A2B;
            border-radius: 14px;
            padding: 0.95rem 1.05rem;
            box-shadow: 0 4px 12px rgba(30, 41, 59, 0.05);
        }
        .kpi-card.teal { border-top-color: #0F6E6E; }
        .kpi-card.gold { border-top-color: #D97706; }
        .kpi-card.indigo { border-top-color: #264653; }
        .kpi-label {
            font-size: 0.78rem;
            text-transform: uppercase;
            letter-spacing: 0.04em;
            color: #64748B;
            font-weight: 700;
            margin-bottom: 0.25rem;
        }
        .kpi-value {
            font-size: 1.55rem;
            font-weight: 800;
            color: #1E293B;
            line-height: 1.2;
        }
        .kpi-sub {
            font-size: 0.78rem;
            color: #64748B;
            margin-top: 0.2rem;
        }

        /* Destination / recommendation cards */
        .travel-card {
            background: #FFFFFF;
            border: 1px solid #EAE2D6;
            border-left: 5px solid #0F6E6E;
            border-radius: 14px;
            padding: 1.05rem 1.2rem;
            margin-bottom: 0.85rem;
            box-shadow: 0 4px 14px rgba(30, 41, 59, 0.05);
        }
        .travel-card.accent { border-left-color: #E05A2B; }
        .travel-card.gold { border-left-color: #D97706; }
        .travel-card h4 {
            margin: 0 0 0.25rem 0;
            color: #1E293B;
            font-size: 1.08rem;
            font-weight: 700;
        }
        .travel-meta {
            color: #64748B;
            font-size: 0.85rem;
            margin-bottom: 0.45rem;
        }
        .travel-desc {
            color: #334155;
            font-size: 0.92rem;
            line-height: 1.48;
            margin: 0.35rem 0 0.55rem 0;
        }

        /* Badges */
        .prov-badge {
            display: inline-block;
            padding: 0.16rem 0.56rem;
            border-radius: 999px;
            font-size: 0.72rem;
            font-weight: 700;
            letter-spacing: 0.02em;
            margin-right: 0.35rem;
            margin-top: 0.2rem;
            vertical-align: middle;
        }
        .prov-official {
            background: #DCFCE7;
            color: #166534;
            border: 1px solid #86EFAC;
        }
        .prov-estimated {
            background: #FEF3C7;
            color: #92400E;
            border: 1px solid #FCD34D;
        }
        .tag-chip {
            display: inline-block;
            background: #F2ECE4;
            color: #264653;
            border-radius: 999px;
            padding: 0.12rem 0.5rem;
            font-size: 0.73rem;
            font-weight: 600;
            margin: 0.15rem 0.25rem 0 0;
        }
        .score-pill {
            display: inline-block;
            background: linear-gradient(90deg, #0F6E6E, #E05A2B);
            color: #FFFFFF;
            padding: 0.2rem 0.65rem;
            border-radius: 999px;
            font-size: 0.8rem;
            font-weight: 700;
        }
        .source-note {
            font-size: 0.77rem;
            color: #64748B;
            margin-top: 0.35rem;
            line-height: 1.38;
        }

        /* Mobile-friendly tweaks */
        @media (max-width: 768px) {
            .block-container {
                padding-left: 0.8rem !important;
                padding-right: 0.8rem !important;
                padding-top: 0.8rem !important;
            }
            .hero-banner {
                padding: 1.15rem 1.2rem;
                border-radius: 14px;
            }
            .hero-banner h1 { font-size: 1.45rem; }
            .hero-banner p { font-size: 0.89rem; }
            .kpi-grid {
                grid-template-columns: repeat(2, 1fr);
                gap: 0.55rem;
            }
            .kpi-value { font-size: 1.25rem; }
            .travel-card { padding: 0.85rem 0.95rem; }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_hero(title: str, subtitle: str) -> None:
    st.markdown(
        f"""
        <div class="hero-banner">
            <h1>{html.escape(title)}</h1>
            <p>{html.escape(subtitle)}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def provenance_badge_html(status: str, label: str = "", source: str = "") -> str:
    """Return colour-coded Official (green) or Estimated (amber) pill badge HTML."""
    is_official = str(status).strip().lower() == "official"
    cls = "prov-official" if is_official else "prov-estimated"
    status_txt = "Official" if is_official else "Estimated"
    full_label = f"{label}: {status_txt}" if label else status_txt
    title_attr = html.escape(source, quote=True) if source else status_txt
    return f'<span class="prov-badge {cls}" title="{title_attr}">{html.escape(full_label)}</span>'


def tag_chips_html(tags: list[str], max_tags: int = 5) -> str:
    return "".join(f'<span class="tag-chip">{html.escape(str(t).replace("_", " "))}</span>' for t in tags[:max_tags])
