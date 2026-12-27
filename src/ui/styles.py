"""Global editorial India travel theme CSS, mobile responsiveness, Google Maps & rating helpers."""

from __future__ import annotations

import html
import math
from urllib.parse import quote_plus

import streamlit as st

PALETTE = {
    "saffron": "#D9532F",
    "teal": "#0F6E6E",
    "deep_teal": "#134E4A",
    "marigold": "#F4A261",
    "gold": "#E9C46A",
    "indigo": "#1E3A46",
    "ivory": "#FAF7F2",
    "sand": "#F1ECE4",
    "slate": "#0F172A",
    "muted": "#64748B",
    "official_bg": "#DCFCE7",
    "official_fg": "#166534",
    "estimated_bg": "#FEF3C7",
    "estimated_fg": "#92400E",
    "triangulated_bg": "#E0F2FE",
    "triangulated_fg": "#075985",
}


def google_maps_url(
    name: str,
    state: str = "",
    lat: float | None = None,
    lon: float | None = None,
) -> str:
    """Build a direct, zero-key clickable Google Maps search URL for any place."""
    parts = [str(name).strip()]
    if state and str(state).strip():
        parts.append(str(state).strip())
    parts.append("India")
    query = ", ".join(p for p in parts if p)
    if query:
        return f"https://www.google.com/maps/search/?api=1&query={quote_plus(query)}"
    if lat is not None and lon is not None:
        return f"https://www.google.com/maps/search/?api=1&query={lat},{lon}"
    return "https://www.google.com/maps"


def google_maps_link_html(
    name: str,
    state: str = "",
    label: str = "Google Maps ↗",
    lat: float | None = None,
    lon: float | None = None,
) -> str:
    """Return a clean clickable Google Maps action pill HTML snippet."""
    url = html.escape(google_maps_url(name, state, lat, lon), quote=True)
    return (
        f'<a class="gmaps-link" href="{url}" target="_blank" rel="noopener noreferrer">'
        f'📍 {html.escape(label)}</a>'
    )


def _format_review_count(count: int | float) -> str:
    try:
        n = int(count or 0)
    except (TypeError, ValueError):
        return ""
    if n <= 0:
        return ""
    if n >= 100_000:
        return f"{n / 100_000:.1f}L"
    if n >= 1_000:
        return f"{n / 1_000:.1f}k" if n < 10_000 else f"{n // 1_000}k"
    return f"{n:,}"


def rating_pill_html(
    score: float | None,
    review_count: int = 0,
    status: str = "estimated",
    source: str = "",
) -> str:
    """Return a compact star rating pill showing rating, review volume (if real), and source tooltip."""
    if score is None or (isinstance(score, float) and math.isnan(score)):
        return ""
    val = float(score)
    st_low = str(status).strip().lower()
    cls = "rating-tri" if st_low == "triangulated" else "rating-est"
    cnt_txt = _format_review_count(review_count)
    cnt_span = f' <span class="rating-cnt">({cnt_txt})</span>' if cnt_txt else ""
    title_attr = html.escape(source or ("Verified open-source rating" if st_low == "triangulated" else "Estimated baseline"), quote=True)
    return f'<span class="rating-pill {cls}" title="{title_attr}">⭐ {val:.1f}{cnt_span}</span>'


def inject_global_css() -> None:
    """Inject modern daylight editorial travel theme styles and mobile responsiveness."""
    st.markdown(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Plus+Jakarta+Sans:wght@600;700;800&display=swap');

        /* Atmospheric layered travel canvas background */
        html, body, [data-testid="stAppViewContainer"], .stApp {
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif !important;
            color: #0F172A;
            background-color: #FAF7F2;
            background-image:
                radial-gradient(circle at 88% 8%, rgba(244, 162, 97, 0.18) 0%, rgba(244, 162, 97, 0.0) 42%),
                radial-gradient(circle at 12% 86%, rgba(15, 110, 110, 0.14) 0%, rgba(15, 110, 110, 0.0) 46%),
                radial-gradient(circle at 52% 28%, rgba(233, 196, 106, 0.10) 0%, rgba(233, 196, 106, 0.0) 48%),
                radial-gradient(rgba(15, 23, 42, 0.032) 1px, transparent 1px),
                linear-gradient(165deg, #FDFBF7 0%, #F7F2EA 52%, #EFF5F4 100%) !important;
            background-size: auto, auto, auto, 24px 24px, auto !important;
            background-attachment: fixed !important;
        }
        [data-testid="stHeader"] {
            background: rgba(250, 247, 242, 0.72) !important;
            backdrop-filter: blur(12px);
            -webkit-backdrop-filter: blur(12px);
            border-bottom: 1px solid rgba(15, 23, 42, 0.05);
        }
        h1, h2, h3, h4 {
            font-family: 'Plus Jakarta Sans', 'Inter', -apple-system, sans-serif !important;
            letter-spacing: -0.02em;
            color: #0F172A;
        }

        /* Layout & container */
        .block-container {
            padding-top: 1.5rem;
            padding-bottom: 2.8rem;
            max-width: 1320px;
        }

        /* Deep coastal teal sidebar */
        [data-testid="stSidebar"] {
            background: linear-gradient(185deg, #0F2F38 0%, #134E4A 52%, #0F6E6E 100%) !important;
            box-shadow: 4px 0 22px rgba(15, 47, 56, 0.14);
        }
        [data-testid="stSidebar"] * {
            color: #F8FAFC !important;
        }
        [data-testid="stSidebar"] .stSelectbox label,
        [data-testid="stSidebar"] .stMultiSelect label,
        [data-testid="stSidebar"] .stSlider label,
        [data-testid="stSidebar"] .stRadio label {
            color: #FDE68A !important;
            font-weight: 600;
        }
        [data-testid="stSidebar"] input,
        [data-testid="stSidebar"] [data-baseweb="select"] > div {
            color: #0F172A !important;
            background-color: rgba(255, 255, 255, 0.96) !important;
            border-radius: 10px !important;
        }
        [data-testid="stSidebar"] [data-baseweb="select"] span {
            color: #0F172A !important;
        }
        [data-testid="stSidebar"] [data-baseweb="tag"] {
            background-color: #D9532F !important;
            color: #FFFFFF !important;
        }
        [data-testid="stSidebar"] [data-baseweb="tag"] span {
            color: #FFFFFF !important;
        }

        /* Elevated Hero Banner */
        .hero-banner {
            position: relative;
            overflow: hidden;
            background:
                radial-gradient(circle at 86% 22%, rgba(244, 162, 97, 0.36) 0%, transparent 46%),
                linear-gradient(125deg, #134E4A 0%, #0F6E6E 48%, #D9532F 100%);
            border-radius: 20px;
            padding: 1.85rem 2.2rem;
            color: #FFFFFF;
            margin-bottom: 1.35rem;
            box-shadow: 0 14px 34px rgba(19, 78, 74, 0.22), inset 0 1px 0 rgba(255, 255, 255, 0.18);
            border: 1px solid rgba(255, 255, 255, 0.16);
        }
        .hero-banner h1 {
            margin: 0 0 0.4rem 0;
            font-size: 2.12rem;
            font-weight: 800;
            color: #FFFFFF !important;
            letter-spacing: -0.025em;
        }
        .hero-banner p {
            margin: 0;
            font-size: 1.02rem;
            line-height: 1.5;
            color: rgba(255, 255, 255, 0.94);
            max-width: 820px;
        }

        /* Frosted KPI cards */
        .kpi-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
            gap: 0.85rem;
            margin: 0.8rem 0 1.35rem 0;
        }
        .kpi-card {
            background: rgba(255, 255, 255, 0.92);
            backdrop-filter: blur(8px);
            border: 1px solid rgba(15, 23, 42, 0.08);
            border-top: 4px solid #D9532F;
            border-radius: 16px;
            padding: 1.0rem 1.12rem;
            box-shadow: 0 6px 18px rgba(15, 23, 42, 0.055);
            transition: transform 0.18s ease, box-shadow 0.18s ease;
        }
        .kpi-card:hover {
            transform: translateY(-2px);
            box-shadow: 0 12px 24px rgba(15, 23, 42, 0.085);
        }
        .kpi-card.teal { border-top-color: #0F6E6E; }
        .kpi-card.gold { border-top-color: #D97706; }
        .kpi-card.indigo { border-top-color: #1E3A46; }
        .kpi-label {
            font-size: 0.74rem;
            text-transform: uppercase;
            letter-spacing: 0.06em;
            color: #64748B;
            font-weight: 700;
            margin-bottom: 0.28rem;
        }
        .kpi-value {
            font-family: 'Plus Jakarta Sans', 'Inter', sans-serif !important;
            font-size: 1.56rem;
            font-weight: 800;
            color: #0F172A;
            line-height: 1.18;
        }
        .kpi-sub {
            font-size: 0.78rem;
            color: #64748B;
            margin-top: 0.24rem;
        }

        /* Destination / venue cards */
        .travel-card {
            background: rgba(255, 255, 255, 0.94);
            backdrop-filter: blur(8px);
            border: 1px solid rgba(15, 23, 42, 0.08);
            border-left: 5px solid #0F6E6E;
            border-radius: 16px;
            padding: 1.12rem 1.26rem;
            margin-bottom: 0.92rem;
            box-shadow: 0 6px 20px rgba(15, 23, 42, 0.055);
            transition: transform 0.18s ease, box-shadow 0.18s ease, border-color 0.18s ease;
        }
        .travel-card:hover {
            transform: translateY(-2px);
            box-shadow: 0 12px 28px rgba(15, 23, 42, 0.09);
            border-color: rgba(15, 110, 110, 0.22);
        }
        .travel-card.accent { border-left-color: #D9532F; }
        .travel-card.gold { border-left-color: #D97706; }
        .travel-card h4 {
            margin: 0 0 0.28rem 0;
            color: #0F172A;
            font-size: 1.06rem;
            font-weight: 700;
            line-height: 1.3;
        }
        .travel-meta {
            color: #475569;
            font-size: 0.84rem;
            margin-bottom: 0.42rem;
        }
        .travel-desc {
            color: #334155;
            font-size: 0.91rem;
            line-height: 1.5;
            margin: 0.35rem 0 0.58rem 0;
        }
        .card-actions {
            display: flex;
            flex-wrap: wrap;
            align-items: center;
            justify-content: space-between;
            gap: 0.45rem;
            margin-top: 0.55rem;
            padding-top: 0.5rem;
            border-top: 1px solid rgba(15, 23, 42, 0.06);
        }

        /* Google Maps action link pill */
        a.gmaps-link {
            display: inline-flex;
            align-items: center;
            gap: 0.22rem;
            background: #EFF6FF;
            color: #1D4ED8 !important;
            border: 1px solid #BFDBFE;
            padding: 0.22rem 0.62rem;
            border-radius: 999px;
            font-size: 0.74rem;
            font-weight: 700;
            text-decoration: none !important;
            transition: background 0.16s ease, border-color 0.16s ease, transform 0.16s ease;
            white-space: nowrap;
        }
        a.gmaps-link:hover {
            background: #DBEAFE;
            border-color: #60A5FA;
            transform: translateY(-1px);
        }

        /* Star rating pill */
        .rating-pill {
            display: inline-flex;
            align-items: center;
            gap: 0.18rem;
            padding: 0.16rem 0.52rem;
            border-radius: 999px;
            font-size: 0.74rem;
            font-weight: 700;
            margin-right: 0.3rem;
            vertical-align: middle;
        }
        .rating-tri {
            background: #FEF9C3;
            color: #854D0E;
            border: 1px solid #FACC15;
        }
        .rating-est {
            background: #F1F5F9;
            color: #475569;
            border: 1px solid #CBD5E1;
        }
        .rating-cnt {
            font-weight: 500;
            opacity: 0.85;
        }

        /* Provenance badges */
        .prov-badge {
            display: inline-block;
            padding: 0.15rem 0.55rem;
            border-radius: 999px;
            font-size: 0.71rem;
            font-weight: 700;
            letter-spacing: 0.02em;
            margin-right: 0.32rem;
            margin-top: 0.18rem;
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
        .prov-triangulated {
            background: #E0F2FE;
            color: #075985;
            border: 1px solid #7DD3FC;
        }
        .tag-chip {
            display: inline-block;
            background: #F1ECE4;
            color: #1E3A46;
            border-radius: 999px;
            padding: 0.12rem 0.5rem;
            font-size: 0.72rem;
            font-weight: 600;
            margin: 0.15rem 0.24rem 0 0;
        }
        .score-pill {
            display: inline-block;
            background: linear-gradient(95deg, #0F6E6E, #D9532F);
            color: #FFFFFF;
            padding: 0.18rem 0.62rem;
            border-radius: 999px;
            font-size: 0.78rem;
            font-weight: 700;
        }
        .source-note {
            font-size: 0.77rem;
            color: #64748B;
            margin-top: 0.35rem;
            line-height: 1.4;
        }

        /* Subtle map/chart/expander surface framing */
        [data-testid="stExpander"] details {
            background: rgba(255, 255, 255, 0.88);
            border: 1px solid rgba(15, 23, 42, 0.08);
            border-radius: 14px;
            box-shadow: 0 4px 14px rgba(15, 23, 42, 0.04);
        }
        iframe[title*="streamlit_folium"] {
            border-radius: 16px;
            box-shadow: 0 8px 26px rgba(15, 23, 42, 0.09);
            border: 1px solid rgba(15, 23, 42, 0.08);
        }

        /* Mobile-friendly tweaks */
        @media (max-width: 768px) {
            .block-container {
                padding-left: 0.8rem !important;
                padding-right: 0.8rem !important;
                padding-top: 0.8rem !important;
            }
            .hero-banner {
                padding: 1.2rem 1.25rem;
                border-radius: 15px;
            }
            .hero-banner h1 { font-size: 1.48rem; }
            .hero-banner p { font-size: 0.9rem; }
            .kpi-grid {
                grid-template-columns: repeat(2, 1fr);
                gap: 0.58rem;
            }
            .kpi-value { font-size: 1.26rem; }
            .travel-card { padding: 0.9rem 1rem; }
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
    """Return colour-coded Official (green), Triangulated (sky-blue), or Estimated (amber) pill badge."""
    st_low = str(status).strip().lower()
    if st_low == "official":
        cls, status_txt = "prov-official", "Official"
    elif st_low == "triangulated":
        cls, status_txt = "prov-triangulated", "Triangulated"
    else:
        cls, status_txt = "prov-estimated", "Estimated"
    full_label = f"{label}: {status_txt}" if label else status_txt
    title_attr = html.escape(source, quote=True) if source else status_txt
    return f'<span class="prov-badge {cls}" title="{title_attr}">{html.escape(full_label)}</span>'


def tag_chips_html(tags: list[str], max_tags: int = 5) -> str:
    return "".join(f'<span class="tag-chip">{html.escape(str(t).replace("_", " "))}</span>' for t in tags[:max_tags])
