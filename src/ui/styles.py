"""Global Gen-Z aura travel theme CSS, mobile responsiveness, Maps/Plan/Timing/Rating helpers."""

from __future__ import annotations

import html
import math
from urllib.parse import quote_plus

import streamlit as st

PALETTE = {
    "violet": "#7C3AED",
    "indigo": "#6366F1",
    "magenta": "#EC4899",
    "coral": "#F43F5E",
    "mint": "#14B8A6",
    "cyan": "#06B6D4",
    "midnight": "#13112B",
    "lavender": "#F8F7FF",
    "lilac": "#F1EEFF",
    "slate": "#111827",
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


def tour_plan_link_html(place_name: str, label: str = "+ Tour Plan") -> str:
    """Return a clickable link that opens Trip Planner with place queued via ?add=."""
    href = f"Trip_Planner?add={quote_plus(str(place_name).strip())}"
    return (
        f'<a class="tour-add-link" href="{html.escape(href, quote=True)}" '
        f'target="_blank" rel="noopener noreferrer">✈️ {html.escape(label)}</a>'
    )


def youtube_scene_url(movie_name: str, scene_tag: str = "", song_or_quote: str = "") -> str:
    """Build a zero-key YouTube search link for a movie scene, song, or trailer."""
    parts = [str(movie_name).strip()]
    if song_or_quote and str(song_or_quote).strip():
        parts.append(str(song_or_quote).replace('"', "").strip())
    elif scene_tag and str(scene_tag).strip():
        parts.append(str(scene_tag).strip())
    parts.append("official scene")
    return f"https://www.youtube.com/results?search_query={quote_plus(' '.join(p for p in parts if p))}"


def movie_stills_url(movie_name: str, location_name: str = "") -> str:
    """Build a zero-key Google Images search link for movie filming stills."""
    q = f"{str(movie_name).strip()} {str(location_name).strip()} movie scene shooting location".strip()
    return f"https://www.google.com/search?tbm=isch&q={quote_plus(q)}"


_IG_HASHTAG_OVERRIDES: dict[str, list[str]] = {
    "Double Decker Living Root Bridge, Nongriat": ["LivingRootBridge", "Nongriat", "Meghalaya"],
    "Radhanagar Beach, Havelock (Swaraj Dweep)": ["RadhanagarBeach", "HavelockIsland", "Andaman"],
    "Udaipur Lake Pichola & City Palace": ["LakePichola", "Udaipur", "Rajasthan"],
    "Hawa Mahal & Pink City, Jaipur": ["HawaMahal", "PinkCity", "Jaipur"],
    "Golden Temple (Sri Harmandir Sahib)": ["GoldenTemple", "Amritsar", "Punjab"],
    "Rann of Kutch (White Desert)": ["RannOfKutch", "WhiteRann", "Gujarat"],
    "Alleppey (Alappuzha) Backwaters": ["AlleppeyBackwaters", "Alleppey", "Kerala"],
    "Srinagar (Dal Lake & Mughal Gardens)": ["DalLake", "Srinagar", "Kashmir"],
    "Spiti Valley (Kaza & Key Monastery)": ["SpitiValley", "KeyMonastery", "HimachalPradesh"],
    "Ooty (Udhagamandalam) & Coonoor": ["Ooty", "Coonoor", "Nilgiris"],
    "Aru & Betaab Valley, Pahalgam": ["BetaabValley", "Pahalgam", "Kashmir"],
    "Gateway of India & Marine Drive, Mumbai": ["MarineDrive", "GatewayOfIndia", "Mumbai"],
    "Victoria Memorial & Park Street, Kolkata": ["VictoriaMemorial", "Kolkata", "WestBengal"],
    "Rameswaram & Dhanushkodi": ["Dhanushkodi", "Rameswaram", "TamilNadu"],
    "Cherrapunji (Sohra) & Nohkalikai Falls": ["NohkalikaiFalls", "Cherrapunji", "Meghalaya"],
    "Dawki & Umngot River": ["Dawki", "UmngotRiver", "Meghalaya"],
    "Fort Kochi & Mattancherry": ["FortKochi", "Kochi", "Kerala"],
    "Tirthan Valley & Jibhi": ["TirthanValley", "Jibhi", "HimachalPradesh"],
    "Nubra Valley & Hunder Dunes": ["NubraValley", "Hunder", "Ladakh"],
    "Turtuk Village (Balti Frontier)": ["Turtuk", "NubraValley", "Ladakh"],
    "Neil Island (Shaheed Dweep) Reefs": ["NeilIsland", "ShaheedDweep", "Andaman"],
    "Diglipur & Ross and Smith Islands": ["RossAndSmithIsland", "Diglipur", "Andaman"],
    "Udupi & Malpe St. Mary's Island": ["StMarysIsland", "Udupi", "Karnataka"],
    "Kaas Plateau (Valley of Flowers)": ["KaasPlateau", "Satara", "Maharashtra"],
    "Dong Valley (India's First Sunrise)": ["DongValley", "ArunachalPradesh", "NortheastIndia"],
    "Wei Sawdong Three-Tier Waterfall": ["WeiSawdong", "Cherrapunji", "Meghalaya"],
    "Indira Gandhi Tulip Festival, Srinagar": ["TulipGardenSrinagar", "Srinagar", "Kashmir"],
    "Sula Vineyards & Nashik Wine Country": ["SulaVineyards", "Nashik", "Maharashtra"],
    "Statue of Unity, Ekta Nagar": ["StatueOfUnity", "Kevadia", "Gujarat"],
    "Rajgir Glass Bridge & Vulture Peak": ["RajgirGlassBridge", "Rajgir", "Bihar"],
    "White Town & Promenade Beach": ["WhiteTownPondicherry", "Pondicherry", "Puducherry"],
    "Fontainhas Latin Quarter, Panaji": ["Fontainhas", "Panjim", "Goa"],
    "Hampi Group of Monuments": ["Hampi", "HampiRuins", "Karnataka"],
    "Munnar Tea Hills": ["Munnar", "MunnarDiaries", "Kerala"],
    "Varkala Cliff & Beach": ["VarkalaCliff", "Varkala", "Kerala"],
    "Gandikota Grand Canyon": ["Gandikota", "GrandCanyonOfIndia", "AndhraPradesh"],
    "Krang Suri Falls, Jaintia Hills": ["KrangSuriFalls", "Meghalaya", "NortheastIndia"],
    "Valley of Flowers National Park": ["ValleyOfFlowers", "Uttarakhand", "Himalayas"],
    "Patratu Valley & Dam": ["PatratuValley", "Jharkhand", "IncredibleIndia"],
    "Meenakshi Amman Temple, Madurai": ["MeenakshiTemple", "Madurai", "TamilNadu"],
    "Jaisalmer Golden Fort & Sam Dunes": ["JaisalmerFort", "SamSandDunes", "Rajasthan"],
    "Mehrangarh Fort, Jodhpur": ["MehrangarhFort", "Jodhpur", "Rajasthan"],
    "Chand Baori Stepwell, Abhaneri": ["ChandBaori", "Abhaneri", "Rajasthan"],
    "Amber Fort, Jaipur": ["AmberFort", "Jaipur", "Rajasthan"],
    "Charminar & Laad Bazaar": ["Charminar", "Hyderabad", "Telangana"],
    "Coorg (Kodagu)": ["Coorg", "Kodagu", "Karnataka"],
    "Keylong & Sissu (Lahaul)": ["Sissu", "Lahaul", "HimachalPradesh"],
    "Dalhousie & Khajjiar": ["Khajjiar", "Dalhousie", "HimachalPradesh"],
    "Lotus Temple & Sunder Nursery": ["LotusTemple", "SunderNursery", "Delhi"],
    "Rumi Darwaza & Chota Imambara": ["RumiDarwaza", "Lucknow", "UttarPradesh"],
    "Bekal Fort & Kasaragod Coast": ["BekalFort", "Kasaragod", "Kerala"],
    "Mahabalipuram Shore Temple & Monuments": ["Mahabalipuram", "ShoreTemple", "TamilNadu"],
    "Bhedaghat Marble Rocks, Jabalpur": ["Bhedaghat", "MarbleRocks", "MadhyaPradesh"],
    "Papikondalu Godavari Gorge": ["Papikondalu", "Godavari", "AndhraPradesh"],
    "Murudeshwar & Netrani Island": ["Murudeshwar", "NetraniIsland", "Karnataka"],
    "Gangtok & Rumtek Monastery": ["Gangtok", "RumtekMonastery", "Sikkim"],
    "Gurudongmar Lake, North Sikkim": ["GurudongmarLake", "NorthSikkim", "Sikkim"],
    "Zuluk & Silk Route Loops": ["Zuluk", "OldSilkRoute", "Sikkim"],
    "Tawang Monastery & Sela Pass": ["Tawang", "SelaPass", "ArunachalPradesh"],
    "Shillong Cherry Blossom Festival": ["ShillongCherryBlossom", "Shillong", "Meghalaya"],
    "Hornbill Festival, Kisama": ["HornbillFestival", "Nagaland", "NortheastIndia"],
    "Dev Deepawali, Varanasi": ["DevDeepawali", "Varanasi", "UttarPradesh"],
    "Durga Puja, Kolkata": ["DurgaPuja", "Kolkata", "WestBengal"],
    "Rann Utsav, Dhordo": ["RannUtsav", "Dhordo", "Gujarat"],
}

_STATE_TAG_MAP: dict[str, str] = {
    "Jammu & Kashmir": "Kashmir",
    "Andaman & Nicobar Islands": "Andaman",
    "Dadra & Nagar Haveli and Daman & Diu": "DamanAndDiu",
}


def _to_hashtag_token(raw: str, max_len: int = 24) -> str:
    """Convert free text into a clean CamelCase alphanumeric Instagram hashtag (no #)."""
    import re

    norm = re.sub(r"['’]", "", str(raw or ""))
    words = [w for w in re.split(r"[^A-Za-z0-9]+", norm) if w]
    if not words:
        return ""
    built = ""
    for w in words:
        part = w[:1].upper() + w[1:]
        if not built:
            built = part
        elif len(built) + len(part) <= max_len:
            built += part
        else:
            break
    cleaned = re.sub(r"[^A-Za-z0-9]", "", built)[:max_len]
    return cleaned if len(cleaned) >= 3 else ""


def instagram_hashtag_url(tag: str) -> str:
    """Return direct Instagram hashtag explore page URL for a given tag."""
    import re

    slug = re.sub(r"[^a-z0-9]", "", str(tag or "").lower())
    return f"https://www.instagram.com/explore/tags/{slug}/" if slug else "https://www.instagram.com/"


def instagram_hashtags_for_place(name: str, state: str = "") -> list[str]:
    """Return 2-3 clean, clickable CamelCase location hashtags for an Instagram Trending card."""
    import re

    nm = str(name or "").strip()
    if nm in _IG_HASHTAG_OVERRIDES:
        return list(_IG_HASHTAG_OVERRIDES[nm])

    base = re.sub(r"\([^)]*\)", "", nm).strip()
    pieces = [p.strip() for p in re.split(r"[,&/]", base) if p.strip()]
    tags: list[str] = []
    seen_low: set[str] = set()

    def _add(cand: str) -> None:
        tok = _to_hashtag_token(cand, max_len=24)
        if tok and tok.lower() not in seen_low and len(tags) < 3:
            tags.append(tok)
            seen_low.add(tok.lower())

    for pc in pieces[:2]:
        _add(pc)
    st_clean = str(state or "").strip()
    if st_clean:
        _add(_STATE_TAG_MAP.get(st_clean, st_clean))
    if len(tags) < 2:
        _add("IncredibleIndia")
    return tags


def instagram_hashtags_html(name: str, state: str = "") -> str:
    """Render clickable Instagram hashtag pills linking straight to instagram.com/explore/tags/<tag>/."""
    tags = instagram_hashtags_for_place(name, state)
    pills = [
        f'<a class="ig-hashtag-pill" href="{html.escape(instagram_hashtag_url(t), quote=True)}" '
        f'target="_blank" rel="noopener noreferrer">#{html.escape(t)} ↗</a>'
        for t in tags
    ]
    return f'<div class="ig-hashtag-row">{"".join(pills)}</div>'


def compact_html(snippet: str) -> str:
    """Strip line indentation so CommonMark never wraps HTML blocks inside <pre><code>."""
    return "".join(line.strip() for line in snippet.splitlines())



def timing_note_html(best_time: str = "", quiet_time: str = "") -> str:
    """Render a compact two-part timing strip (Best time of day · Quietest)."""
    bt = str(best_time or "").strip()
    qt = str(quiet_time or "").strip()
    if not bt and not qt:
        return ""
    parts = []
    if bt:
        parts.append(f'<span>⏰ <strong>Best:</strong> {html.escape(bt)}</span>')
    if qt:
        parts.append(f'<span>🤫 <strong>Quietest:</strong> {html.escape(qt)}</span>')
    return f'<div class="timing-strip">{" · ".join(parts)}</div>'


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
    """Inject Gen-Z pastel aura mesh theme, midnight-violet sidebar, and Explore/Card components."""
    st.markdown(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Plus+Jakarta+Sans:wght@600;700;800&family=Space+Grotesk:wght@600;700&display=swap');

        /* Pastel aura mesh canvas background */
        html, body, [data-testid="stAppViewContainer"], .stApp {
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif !important;
            color: #111827;
            background-color: #F8F7FF;
            background-image:
                radial-gradient(circle at 12% 10%, rgba(167, 139, 250, 0.24) 0%, rgba(167, 139, 250, 0.0) 40%),
                radial-gradient(circle at 88% 12%, rgba(103, 232, 249, 0.22) 0%, rgba(103, 232, 249, 0.0) 42%),
                radial-gradient(circle at 80% 88%, rgba(251, 207, 232, 0.26) 0%, rgba(251, 207, 232, 0.0) 45%),
                radial-gradient(circle at 18% 82%, rgba(110, 231, 183, 0.16) 0%, rgba(110, 231, 183, 0.0) 42%),
                radial-gradient(rgba(99, 102, 241, 0.045) 1px, transparent 1px),
                linear-gradient(155deg, #FAF9FF 0%, #F5F3FF 50%, #F0FDFA 100%) !important;
            background-size: auto, auto, auto, auto, 22px 22px, auto !important;
            background-attachment: fixed !important;
        }
        [data-testid="stHeader"] {
            background: rgba(248, 247, 255, 0.72) !important;
            backdrop-filter: blur(14px);
            -webkit-backdrop-filter: blur(14px);
            border-bottom: 1px solid rgba(124, 58, 237, 0.08);
        }
        h1, h2, h3, h4 {
            font-family: 'Space Grotesk', 'Plus Jakarta Sans', 'Inter', sans-serif !important;
            letter-spacing: -0.022em;
            color: #111827;
        }

        /* Layout container */
        .block-container {
            padding-top: 3.6rem;
            padding-bottom: 2.8rem;
            max-width: 1380px;
        }

        /* Midnight-indigo to electric-violet sidebar */
        [data-testid="stSidebar"] {
            background: linear-gradient(185deg, #13112B 0%, #24194A 52%, #4C1D95 100%) !important;
            box-shadow: 4px 0 24px rgba(19, 17, 43, 0.22);
        }
        [data-testid="stSidebar"] * {
            color: #F5F3FF !important;
        }
        [data-testid="stSidebar"] .stSelectbox label,
        [data-testid="stSidebar"] .stMultiSelect label,
        [data-testid="stSidebar"] .stSlider label,
        [data-testid="stSidebar"] .stRadio label,
        [data-testid="stSidebar"] .stCheckbox label {
            color: #5EEAD4 !important;
            font-weight: 600;
        }
        [data-testid="stSidebar"] input,
        [data-testid="stSidebar"] [data-baseweb="select"] > div {
            color: #111827 !important;
            background-color: rgba(255, 255, 255, 0.96) !important;
            border-radius: 12px !important;
        }
        [data-testid="stSidebar"] [data-baseweb="select"] span {
            color: #111827 !important;
        }
        [data-testid="stSidebar"] [data-baseweb="tag"] {
            background: linear-gradient(95deg, #F43F5E, #EC4899) !important;
            color: #FFFFFF !important;
            border-radius: 999px !important;
        }
        [data-testid="stSidebar"] [data-baseweb="tag"] span {
            color: #FFFFFF !important;
        }

        /* Electric Violet-Magenta-Coral Hero Banner */
        .hero-banner {
            position: relative;
            overflow: hidden;
            background:
                radial-gradient(circle at 88% 18%, rgba(103, 232, 249, 0.34) 0%, transparent 40%),
                radial-gradient(circle at 14% 90%, rgba(244, 63, 94, 0.34) 0%, transparent 44%),
                linear-gradient(122deg, #4F46E5 0%, #7C3AED 45%, #EC4899 82%, #F43F5E 100%);
            border-radius: 22px;
            padding: 1.75rem 2.15rem;
            color: #FFFFFF;
            margin-bottom: 1.25rem;
            box-shadow: 0 16px 36px rgba(124, 58, 237, 0.24), inset 0 1px 0 rgba(255, 255, 255, 0.22);
            border: 1px solid rgba(255, 255, 255, 0.20);
        }
        .hero-banner h1 {
            margin: 0 0 0.38rem 0;
            font-size: 2.1rem;
            font-weight: 700;
            color: #FFFFFF !important;
            letter-spacing: -0.028em;
        }
        .hero-banner p {
            margin: 0;
            font-size: 1.0rem;
            line-height: 1.5;
            color: rgba(255, 255, 255, 0.95);
            max-width: 840px;
        }

        /* Frosted KPI cards (used on Home/Overview) */
        .kpi-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
            gap: 0.85rem;
            margin: 0.8rem 0 1.35rem 0;
        }
        .kpi-card {
            background: rgba(255, 255, 255, 0.88);
            backdrop-filter: blur(12px);
            border: 1px solid rgba(124, 58, 237, 0.12);
            border-top: 4px solid #7C3AED;
            border-radius: 18px;
            padding: 1.0rem 1.12rem;
            box-shadow: 0 8px 22px rgba(99, 102, 241, 0.08);
            transition: transform 0.18s ease, box-shadow 0.18s ease;
        }
        .kpi-card:hover {
            transform: translateY(-2px);
            box-shadow: 0 14px 28px rgba(124, 58, 237, 0.13);
        }
        .kpi-card.teal { border-top-color: #14B8A6; }
        .kpi-card.gold { border-top-color: #EC4899; }
        .kpi-card.indigo { border-top-color: #6366F1; }
        .kpi-label {
            font-size: 0.72rem;
            text-transform: uppercase;
            letter-spacing: 0.07em;
            color: #64748B;
            font-weight: 700;
            margin-bottom: 0.25rem;
        }
        .kpi-value {
            font-family: 'Space Grotesk', 'Plus Jakarta Sans', sans-serif !important;
            font-size: 1.56rem;
            font-weight: 700;
            color: #111827;
            line-height: 1.18;
        }
        .kpi-sub {
            font-size: 0.77rem;
            color: #64748B;
            margin-top: 0.22rem;
        }

        /* Screenshot-inspired Top Horizontal Month Bar */
        .month-bar-wrap,
        .st-key-month_bar {
            background: rgba(255, 255, 255, 0.92);
            backdrop-filter: blur(14px);
            border: 1px solid rgba(124, 58, 237, 0.14);
            border-radius: 18px;
            padding: 0.45rem 0.62rem;
            box-shadow: 0 8px 24px rgba(79, 70, 229, 0.08);
            margin-bottom: 0.92rem;
        }
        .month-bar-wrap [data-testid="stHorizontalBlock"],
        .st-key-month_bar [data-testid="stHorizontalBlock"] {
            gap: 0.28rem !important;
            align-items: center !important;
        }
        .month-bar-wrap button,
        .st-key-month_bar button {
            padding: 0.32rem 0.12rem !important;
            min-height: 46px !important;
            border-radius: 13px !important;
            font-size: 0.72rem !important;
            font-weight: 700 !important;
            line-height: 1.2 !important;
            white-space: pre-line !important;
            transition: all 0.15s ease !important;
            border: 1px solid rgba(15, 23, 42, 0.07) !important;
            background: #F8F7FF !important;
            color: #1E1B4B !important;
        }
        .month-bar-wrap button p,
        .st-key-month_bar button p {
            font-size: 0.71rem !important;
            line-height: 1.18 !important;
            margin: 0 !important;
            text-align: center !important;
        }
        .month-bar-wrap button:hover,
        .st-key-month_bar button:hover {
            border-color: #7C3AED !important;
            background: #EDE9FE !important;
            color: #4C1D95 !important;
        }
        .month-bar-wrap button[kind="primary"],
        .st-key-month_bar button[kind="primary"] {
            background: linear-gradient(135deg, #1E1B4B 0%, #4C1D95 100%) !important;
            color: #FFFFFF !important;
            border-color: transparent !important;
            box-shadow: 0 6px 14px rgba(76, 29, 149, 0.28) !important;
        }
        .month-bar-wrap button[kind="primary"] p,
        .st-key-month_bar button[kind="primary"] p {
            color: #FFFFFF !important;
        }
        .play-btn-wrap button,
        .st-key-play_btn button {
            background: linear-gradient(135deg, #F43F5E 0%, #EC4899 100%) !important;
            color: #FFFFFF !important;
            border: none !important;
            font-size: 0.76rem !important;
            white-space: nowrap !important;
            box-shadow: 0 6px 16px rgba(244, 63, 94, 0.28) !important;
        }
        .play-btn-wrap button p,
        .st-key-play_btn button p {
            color: #FFFFFF !important;
            white-space: nowrap !important;
        }

        /* Explore Right-hand Monthly Pulse Panel */
        .pulse-panel {
            background: rgba(255, 255, 255, 0.90);
            backdrop-filter: blur(16px);
            border: 1px solid rgba(124, 58, 237, 0.13);
            border-radius: 22px;
            padding: 1.18rem 1.25rem;
            box-shadow: 0 12px 32px rgba(79, 70, 229, 0.09);
        }
        .season-pill {
            display: inline-block;
            padding: 0.16rem 0.62rem;
            border-radius: 999px;
            font-size: 0.68rem;
            font-weight: 800;
            letter-spacing: 0.08em;
            text-transform: uppercase;
            margin-bottom: 0.36rem;
        }
        .season-peak { background: #FCE7F3; color: #BE185D; border: 1px solid #F9A8D4; }
        .season-shoulder { background: #EDE9FE; color: #6D28D9; border: 1px solid #C4B5FD; }
        .season-monsoon { background: #CCFBF1; color: #0F766E; border: 1px solid #5EEAD4; }
        .pulse-title {
            font-family: 'Space Grotesk', 'Plus Jakarta Sans', sans-serif;
            font-size: 1.48rem;
            font-weight: 700;
            color: #111827;
            margin: 0;
            line-height: 1.18;
        }
        .pulse-weather {
            font-size: 0.82rem;
            color: #64748B;
            margin: 0.22rem 0 0.72rem 0;
        }
        .pulse-stats {
            display: grid;
            grid-template-columns: repeat(3, 1fr);
            gap: 0.45rem;
            background: #F5F3FF;
            border: 1px solid rgba(124, 58, 237, 0.12);
            border-radius: 14px;
            padding: 0.65rem 0.6rem;
            margin-bottom: 0.78rem;
        }
        .pulse-stat-val {
            font-family: 'Space Grotesk', sans-serif;
            font-size: 1.05rem;
            font-weight: 700;
            color: #1E1B4B;
            line-height: 1.2;
        }
        .pulse-stat-lbl {
            font-size: 0.66rem;
            color: #64748B;
            text-transform: uppercase;
            letter-spacing: 0.04em;
            font-weight: 600;
        }
        .pulse-subhdr {
            font-size: 0.68rem;
            font-weight: 800;
            letter-spacing: 0.08em;
            text-transform: uppercase;
            color: #64748B;
            margin: 0.58rem 0 0.3rem 0;
        }
        .fest-chip {
            display: inline-block;
            background: #FDF2F8;
            color: #9D174D;
            border: 1px solid #FBCFE8;
            border-radius: 999px;
            padding: 0.14rem 0.55rem;
            font-size: 0.71rem;
            font-weight: 600;
            margin: 0 0.25rem 0.24rem 0;
        }
        .spot-row {
            background: rgba(248, 247, 255, 0.85);
            border: 1px solid rgba(124, 58, 237, 0.10);
            border-radius: 13px;
            padding: 0.55rem 0.68rem;
            margin-bottom: 0.48rem;
        }
        .spot-row-top {
            display: flex;
            justify-content: space-between;
            align-items: baseline;
            gap: 0.4rem;
        }
        .spot-name {
            font-size: 0.86rem;
            font-weight: 700;
            color: #111827;
        }
        .spot-score {
            font-family: 'Space Grotesk', sans-serif;
            font-size: 0.78rem;
            font-weight: 700;
            color: #7C3AED;
            white-space: nowrap;
        }
        .spot-meta {
            font-size: 0.71rem;
            color: #64748B;
            margin: 0.12rem 0 0.28rem 0;
        }
        .heat-bar-track {
            width: 100%;
            height: 6px;
            background: #E2E8F0;
            border-radius: 999px;
            overflow: hidden;
            margin-bottom: 0.28rem;
        }
        .heat-bar-fill {
            height: 100%;
            border-radius: 999px;
            background: linear-gradient(90deg, #6366F1 0%, #EC4899 60%, #F43F5E 100%);
        }
        .spot-actions {
            display: flex;
            justify-content: space-between;
            align-items: center;
            gap: 0.35rem;
            flex-wrap: wrap;
        }

        /* Instagram Trending Cards */
        .insta-card {
            background: rgba(255, 255, 255, 0.92);
            backdrop-filter: blur(12px);
            border: 1px solid rgba(236, 72, 153, 0.22);
            border-top: 4px solid #EC4899;
            border-radius: 18px;
            padding: 0.95rem 1.05rem;
            margin-bottom: 0.6rem;
            box-shadow: 0 8px 22px rgba(236, 72, 153, 0.08);
            transition: transform 0.18s ease, box-shadow 0.18s ease;
        }
        .insta-card:hover {
            transform: translateY(-2px);
            box-shadow: 0 14px 28px rgba(124, 58, 237, 0.14);
        }
        .insta-badge {
            display: inline-block;
            background: linear-gradient(95deg, #F58529, #DD2A7B, #8134AF);
            color: #FFFFFF;
            padding: 0.12rem 0.54rem;
            border-radius: 999px;
            font-size: 0.67rem;
            font-weight: 800;
            letter-spacing: 0.03em;
            margin-bottom: 0.28rem;
        }
        .insta-title {
            font-family: 'Space Grotesk', 'Plus Jakarta Sans', sans-serif;
            font-size: 0.98rem;
            font-weight: 700;
            color: #111827;
            margin: 0.08rem 0 0.18rem 0;
            line-height: 1.25;
        }
        .insta-hook {
            font-size: 0.80rem;
            color: #374151;
            line-height: 1.4;
            margin: 0.25rem 0 0.34rem 0;
        }
        .insta-spot {
            font-size: 0.72rem;
            color: #6D28D9;
            font-weight: 600;
            margin-bottom: 0.30rem;
        }
        .ig-hashtag-row {
            display: flex;
            flex-wrap: wrap;
            gap: 0.30rem;
            margin: 0.22rem 0 0.34rem 0;
        }
        a.ig-hashtag-pill {
            display: inline-flex;
            align-items: center;
            background: linear-gradient(135deg, #FDF2F8 0%, #F5F3FF 100%);
            color: #BE185D !important;
            border: 1px solid rgba(236, 72, 153, 0.30);
            border-radius: 999px;
            padding: 0.14rem 0.50rem;
            font-size: 0.68rem;
            font-weight: 700;
            text-decoration: none !important;
            transition: background 0.15s ease, transform 0.15s ease, border-color 0.15s ease;
            white-space: nowrap;
        }
        a.ig-hashtag-pill:hover {
            background: linear-gradient(135deg, #FCE7F3 0%, #EDE9FE 100%);
            border-color: #EC4899;
            color: #9D174D !important;
            transform: translateY(-1px);
        }

        /* 7-day Congestion Outlook Tiles */
        .outlook-strip {
            display: grid;
            grid-template-columns: repeat(7, 1fr);
            gap: 0.45rem;
            margin-top: 0.55rem;
        }
        .outlook-day {
            background: rgba(255, 255, 255, 0.90);
            border: 1px solid rgba(15, 23, 42, 0.08);
            border-radius: 13px;
            padding: 0.5rem 0.35rem;
            text-align: center;
        }
        .outlook-day-name {
            font-size: 0.72rem;
            font-weight: 700;
            color: #334155;
        }
        .outlook-day-date {
            font-size: 0.66rem;
            color: #64748B;
            margin-bottom: 0.22rem;
        }
        .outlook-score {
            font-family: 'Space Grotesk', sans-serif;
            font-size: 1.0rem;
            font-weight: 700;
            line-height: 1.15;
        }
        .outlook-lbl {
            font-size: 0.64rem;
            font-weight: 700;
            text-transform: uppercase;
            letter-spacing: 0.04em;
        }

        /* Destination / venue cards */
        .travel-card {
            background: rgba(255, 255, 255, 0.91);
            backdrop-filter: blur(10px);
            border: 1px solid rgba(124, 58, 237, 0.11);
            border-left: 5px solid #7C3AED;
            border-radius: 18px;
            padding: 1.08rem 1.24rem;
            margin-bottom: 0.9rem;
            box-shadow: 0 8px 22px rgba(79, 70, 229, 0.06);
            transition: transform 0.18s ease, box-shadow 0.18s ease, border-color 0.18s ease;
        }
        .travel-card:hover {
            transform: translateY(-2px);
            box-shadow: 0 14px 30px rgba(124, 58, 237, 0.12);
            border-color: rgba(124, 58, 237, 0.28);
        }
        .travel-card.accent { border-left-color: #EC4899; }
        .travel-card.gold { border-left-color: #14B8A6; }
        .travel-card h4 {
            margin: 0 0 0.24rem 0;
            color: #111827;
            font-size: 1.06rem;
            font-weight: 700;
            line-height: 1.3;
        }
        .travel-meta {
            color: #475569;
            font-size: 0.83rem;
            margin-bottom: 0.36rem;
        }
        .travel-desc {
            color: #334155;
            font-size: 0.90rem;
            line-height: 1.48;
            margin: 0.32rem 0 0.45rem 0;
        }
        .timing-strip {
            background: rgba(245, 243, 255, 0.9);
            border: 1px dashed rgba(124, 58, 237, 0.25);
            border-radius: 10px;
            padding: 0.28rem 0.56rem;
            font-size: 0.72rem;
            color: #4C1D95;
            margin: 0.30rem 0 0.42rem 0;
            line-height: 1.38;
        }
        .card-actions {
            display: flex;
            flex-wrap: wrap;
            align-items: center;
            justify-content: space-between;
            gap: 0.42rem;
            margin-top: 0.5rem;
            padding-top: 0.46rem;
            border-top: 1px solid rgba(15, 23, 42, 0.06);
        }
        .action-pills {
            display: inline-flex;
            flex-wrap: wrap;
            gap: 0.35rem;
            align-items: center;
        }

        /* Action link pills */
        a.gmaps-link {
            display: inline-flex;
            align-items: center;
            gap: 0.2rem;
            background: #ECFEFF;
            color: #0E7490 !important;
            border: 1px solid #67E8F9;
            padding: 0.20rem 0.58rem;
            border-radius: 999px;
            font-size: 0.72rem;
            font-weight: 700;
            text-decoration: none !important;
            transition: background 0.16s ease, transform 0.16s ease;
            white-space: nowrap;
        }
        a.gmaps-link:hover {
            background: #CFFAFE;
            transform: translateY(-1px);
        }
        a.tour-add-link {
            display: inline-flex;
            align-items: center;
            gap: 0.2rem;
            background: linear-gradient(95deg, #7C3AED, #EC4899);
            color: #FFFFFF !important;
            border: none;
            padding: 0.22rem 0.64rem;
            border-radius: 999px;
            font-size: 0.72rem;
            font-weight: 700;
            text-decoration: none !important;
            box-shadow: 0 3px 10px rgba(124, 58, 237, 0.22);
            transition: opacity 0.15s ease, transform 0.15s ease;
            white-space: nowrap;
        }
        a.tour-add-link:hover {
            opacity: 0.92;
            transform: translateY(-1px);
        }

        /* Star rating pill */
        .rating-pill {
            display: inline-flex;
            align-items: center;
            gap: 0.18rem;
            padding: 0.14rem 0.48rem;
            border-radius: 999px;
            font-size: 0.72rem;
            font-weight: 700;
            margin-right: 0.26rem;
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
        .rating-cnt { font-weight: 500; opacity: 0.85; }

        /* Provenance badges */
        .prov-badge {
            display: inline-block;
            padding: 0.14rem 0.52rem;
            border-radius: 999px;
            font-size: 0.69rem;
            font-weight: 700;
            letter-spacing: 0.02em;
            margin-right: 0.28rem;
            margin-top: 0.14rem;
            vertical-align: middle;
        }
        .prov-official { background: #DCFCE7; color: #166534; border: 1px solid #86EFAC; }
        .prov-estimated { background: #FEF3C7; color: #92400E; border: 1px solid #FCD34D; }
        .prov-triangulated { background: #E0F2FE; color: #075985; border: 1px solid #7DD3FC; }
        .prov-modeled { background: #EDE9FE; color: #5B21B6; border: 1px solid #C4B5FD; }

        .tag-chip {
            display: inline-block;
            background: #F1EEFF;
            color: #4C1D95;
            border-radius: 999px;
            padding: 0.11rem 0.48rem;
            font-size: 0.70rem;
            font-weight: 600;
            margin: 0.14rem 0.22rem 0 0;
        }
        .score-pill {
            display: inline-block;
            background: linear-gradient(95deg, #6366F1, #EC4899);
            color: #FFFFFF;
            padding: 0.18rem 0.62rem;
            border-radius: 999px;
            font-size: 0.76rem;
            font-weight: 700;
        }
        .source-note {
            font-size: 0.75rem;
            color: #64748B;
            margin-top: 0.30rem;
            line-height: 1.4;
        }

        /* Section kicker header */
        .section-kicker {
            display: flex;
            align-items: center;
            gap: 0.5rem;
            margin: 1.35rem 0 0.55rem 0;
            font-family: 'Space Grotesk', 'Plus Jakarta Sans', sans-serif;
            font-size: 1.24rem;
            font-weight: 700;
            color: #1E1B4B;
        }
        .section-pill-tag {
            background: #EDE9FE;
            color: #6D28D9;
            font-size: 0.68rem;
            font-weight: 800;
            padding: 0.14rem 0.54rem;
            border-radius: 999px;
            text-transform: uppercase;
            letter-spacing: 0.06em;
        }

        /* Surface framing */
        [data-testid="stExpander"] details {
            background: rgba(255, 255, 255, 0.88);
            border: 1px solid rgba(124, 58, 237, 0.11);
            border-radius: 16px;
            box-shadow: 0 5px 16px rgba(79, 70, 229, 0.05);
        }
        iframe[title*="streamlit_folium"] {
            border-radius: 20px;
            box-shadow: 0 12px 32px rgba(79, 70, 229, 0.11);
            border: 1px solid rgba(124, 58, 237, 0.14);
        }

        /* Reel Point / Movie Booth components */
        .industry-strip {
            display: flex;
            flex-wrap: wrap;
            gap: 0.44rem;
            align-items: center;
            margin: 0.25rem 0 0.85rem 0;
        }
        .industry-chip {
            display: inline-flex;
            align-items: center;
            gap: 0.34rem;
            background: rgba(255, 255, 255, 0.92);
            border: 1px solid rgba(124, 58, 237, 0.14);
            border-radius: 999px;
            padding: 0.22rem 0.72rem;
            font-size: 0.76rem;
            font-weight: 700;
            color: #1E1B4B;
            box-shadow: 0 3px 10px rgba(79, 70, 229, 0.06);
        }
        .ind-dot {
            width: 9px;
            height: 9px;
            border-radius: 50%;
            display: inline-block;
            flex-shrink: 0;
        }
        .industry-legend {
            display: flex;
            flex-wrap: wrap;
            gap: 0.65rem;
            align-items: center;
            background: rgba(255, 255, 255, 0.85);
            border: 1px solid rgba(124, 58, 237, 0.10);
            border-radius: 12px;
            padding: 0.42rem 0.78rem;
            margin-top: 0.42rem;
            font-size: 0.74rem;
            font-weight: 600;
            color: #334155;
        }
        .reel-spotlight {
            background: rgba(255, 255, 255, 0.94);
            backdrop-filter: blur(16px);
            border: 1px solid rgba(124, 58, 237, 0.18);
            border-top: 8px solid #1E1B4B;
            border-radius: 20px;
            padding: 1.05rem 1.15rem 1.0rem 1.15rem;
            box-shadow: 0 14px 34px rgba(76, 29, 149, 0.12);
            position: relative;
        }
        .filmstrip-bar {
            display: flex;
            justify-content: space-between;
            align-items: center;
            background: repeating-linear-gradient(
                90deg,
                #1E1B4B 0px,
                #1E1B4B 10px,
                #4C1D95 10px,
                #4C1D95 14px
            );
            color: #FFFFFF;
            padding: 0.24rem 0.70rem;
            border-radius: 10px;
            font-size: 0.67rem;
            font-weight: 800;
            letter-spacing: 0.08em;
            text-transform: uppercase;
            margin-bottom: 0.72rem;
        }
        .reel-media-grid {
            display: grid;
            grid-template-columns: 0.92fr 1.28fr;
            gap: 0.65rem;
            margin-bottom: 0.72rem;
        }
        .reel-poster-box, .reel-place-box {
            border-radius: 14px;
            overflow: hidden;
            position: relative;
            background: linear-gradient(135deg, #1E1B4B 0%, #5B21B6 60%, #EC4899 100%);
            border: 1px solid rgba(124, 58, 237, 0.16);
            display: flex;
            align-items: center;
            justify-content: center;
        }
        .reel-poster-box { height: 188px; }
        .reel-place-box { height: 188px; }
        .reel-poster-box img {
            width: 100%;
            height: 100%;
            object-fit: cover;
            object-position: center top;
            display: block;
        }
        .reel-place-box img {
            width: 100%;
            height: 100%;
            object-fit: cover;
            object-position: center;
            display: block;
        }
        .media-fallback-lbl {
            color: rgba(255, 255, 255, 0.92);
            font-family: 'Space Grotesk', sans-serif;
            font-size: 0.76rem;
            font-weight: 700;
            text-align: center;
            padding: 0.6rem;
            line-height: 1.3;
        }
        .media-cap {
            position: absolute;
            left: 6px;
            bottom: 6px;
            background: rgba(17, 24, 39, 0.76);
            color: #FFFFFF;
            padding: 0.12rem 0.48rem;
            border-radius: 999px;
            font-size: 0.62rem;
            font-weight: 700;
            letter-spacing: 0.04em;
        }
        .reel-hero-photo {
            width: 100%;
            height: 235px;
            border-radius: 15px;
            overflow: hidden;
            position: relative;
            margin-bottom: 0.72rem;
            background: linear-gradient(135deg, #1E1B4B 0%, #5B21B6 55%, #EC4899 100%);
            border: 1px solid rgba(124, 58, 237, 0.16);
            display: flex;
            align-items: center;
            justify-content: center;
        }
        .reel-hero-photo img {
            width: 100%;
            height: 100%;
            object-fit: cover;
            object-position: center;
            display: block;
        }
        .reel-hero-scrim {
            position: absolute;
            left: 0;
            right: 0;
            bottom: 0;
            padding: 1.5rem 0.82rem 0.62rem 0.82rem;
            background: linear-gradient(180deg, rgba(17,24,39,0) 0%, rgba(17,24,39,0.78) 100%);
            color: #FFFFFF;
        }
        .reel-hero-scrim-title {
            font-family: 'Space Grotesk', sans-serif;
            font-size: 1.06rem;
            font-weight: 700;
            line-height: 1.18;
        }
        .reel-hero-scrim-sub {
            font-size: 0.73rem;
            color: rgba(255,255,255,0.92);
            margin-top: 0.12rem;
        }
        .reel-card {
            background: rgba(255, 255, 255, 0.94);
            backdrop-filter: blur(12px);
            border: 1px solid rgba(124, 58, 237, 0.14);
            border-top: 5px solid #7C3AED;
            border-radius: 18px;
            overflow: hidden;
            margin-bottom: 0.45rem;
            box-shadow: 0 8px 22px rgba(79, 70, 229, 0.07);
            transition: transform 0.18s ease, box-shadow 0.18s ease;
        }
        .reel-card:hover {
            transform: translateY(-2px);
            box-shadow: 0 14px 28px rgba(124, 58, 237, 0.14);
        }
        .reel-card-banner {
            width: 100%;
            height: 162px;
            position: relative;
            overflow: hidden;
            background: linear-gradient(135deg, #1E1B4B 0%, #6D28D9 60%, #EC4899 100%);
            display: flex;
            align-items: center;
            justify-content: center;
        }
        .reel-card-banner img {
            width: 100%;
            height: 100%;
            object-fit: cover;
            object-position: center;
            display: block;
        }
        .banner-overlay-top {
            position: absolute;
            top: 8px;
            left: 8px;
            right: 8px;
            display: flex;
            justify-content: space-between;
            align-items: center;
            gap: 0.3rem;
        }
        .banner-pill-dark {
            background: rgba(17, 24, 39, 0.72);
            backdrop-filter: blur(6px);
            color: #FFFFFF;
            padding: 0.14rem 0.52rem;
            border-radius: 999px;
            font-size: 0.65rem;
            font-weight: 700;
            letter-spacing: 0.02em;
        }
        .reel-card-body {
            padding: 0.78rem 0.96rem 0.88rem 0.96rem;
        }
        .also-chip {
            font-size: 0.69rem;
            color: #475569;
            background: #F1F5F9;
            border: 1px solid #E2E8F0;
            border-radius: 8px;
            padding: 0.18rem 0.48rem;
            margin: 0.22rem 0 0.28rem 0;
            line-height: 1.32;
        }
        .hub-chip {
            display: inline-flex;
            align-items: center;
            gap: 0.26rem;
            background: rgba(255, 255, 255, 0.92);
            border: 1px solid rgba(124, 58, 237, 0.18);
            border-radius: 999px;
            padding: 0.20rem 0.66rem;
            font-size: 0.75rem;
            font-weight: 700;
            color: #1E1B4B;
            margin: 0 0.38rem 0.35rem 0;
        }
        .ind-pill {
            display: inline-block;
            padding: 0.12rem 0.52rem;
            border-radius: 999px;
            font-size: 0.66rem;
            font-weight: 800;
            letter-spacing: 0.03em;
            color: #FFFFFF;
            margin-right: 0.25rem;
            vertical-align: middle;
        }
        .ind-bollywood { background: linear-gradient(95deg, #DB2777, #EC4899); }
        .ind-kollywood { background: linear-gradient(95deg, #EA580C, #F97316); }
        .ind-tollywood { background: linear-gradient(95deg, #CA8A04, #EAB308); }
        .ind-mollywood { background: linear-gradient(95deg, #0D9488, #14B8A6); }
        .ind-sandalwood { background: linear-gradient(95deg, #6D28D9, #7C3AED); }
        .ind-other { background: linear-gradient(95deg, #0284C7, #0EA5E9); }
        .trend-pill {
            display: inline-block;
            background: #FEE2E2;
            color: #B91C1C;
            border: 1px solid #FCA5A5;
            border-radius: 999px;
            padding: 0.10rem 0.48rem;
            font-size: 0.64rem;
            font-weight: 800;
            margin-right: 0.24rem;
            vertical-align: middle;
        }
        .year-pill {
            display: inline-block;
            background: #EEF2FF;
            color: #3730A3;
            border-radius: 999px;
            padding: 0.10rem 0.46rem;
            font-size: 0.65rem;
            font-weight: 700;
            margin-right: 0.22rem;
            vertical-align: middle;
        }
        .reel-movie-title {
            font-family: 'Space Grotesk', 'Plus Jakarta Sans', sans-serif;
            font-size: 1.02rem;
            font-weight: 700;
            color: #111827;
            margin: 0.22rem 0 0.12rem 0;
            line-height: 1.24;
        }
        .reel-loc-meta {
            font-size: 0.77rem;
            color: #475569;
            font-weight: 600;
            line-height: 1.32;
        }
        .scene-tag-box {
            background: #FDF2F8;
            border: 1px solid #FBCFE8;
            border-left: 3px solid #EC4899;
            border-radius: 10px;
            padding: 0.28rem 0.56rem;
            font-size: 0.74rem;
            font-weight: 700;
            color: #9D174D;
            margin: 0.34rem 0 0.32rem 0;
        }
        .reel-scene-desc {
            font-size: 0.80rem;
            color: #334155;
            line-height: 1.42;
            margin: 0 0 0.34rem 0;
        }
        .song-chip {
            display: inline-block;
            background: #F5F3FF;
            color: #6D28D9;
            border: 1px solid #DDD6FE;
            border-radius: 999px;
            padding: 0.11rem 0.50rem;
            font-size: 0.68rem;
            font-weight: 600;
            margin: 0 0 0.30rem 0;
        }
        a.yt-link {
            display: inline-flex;
            align-items: center;
            gap: 0.2rem;
            background: #FEF2F2;
            color: #B91C1C !important;
            border: 1px solid #FECACA;
            padding: 0.19rem 0.56rem;
            border-radius: 999px;
            font-size: 0.71rem;
            font-weight: 700;
            text-decoration: none !important;
            white-space: nowrap;
        }
        a.yt-link:hover { background: #FEE2E2; transform: translateY(-1px); }
        a.stills-link {
            display: inline-flex;
            align-items: center;
            gap: 0.2rem;
            background: #F5F3FF;
            color: #6D28D9 !important;
            border: 1px solid #DDD6FE;
            padding: 0.19rem 0.56rem;
            border-radius: 999px;
            font-size: 0.71rem;
            font-weight: 700;
            text-decoration: none !important;
            white-space: nowrap;
        }
        a.stills-link:hover { background: #EDE9FE; transform: translateY(-1px); }

        /* Mobile tweaks */
        @media (max-width: 900px) {
            .outlook-strip {
                grid-template-columns: repeat(4, 1fr);
            }
        }
        @media (max-width: 768px) {
            .block-container {
                padding-left: 0.7rem !important;
                padding-right: 0.7rem !important;
                padding-top: 3.2rem !important;
            }
            .hero-banner {
                padding: 1.2rem 1.25rem;
                border-radius: 16px;
            }
            .hero-banner h1 { font-size: 1.48rem; }
            .hero-banner p { font-size: 0.9rem; }
            .kpi-grid {
                grid-template-columns: repeat(2, 1fr);
                gap: 0.55rem;
            }
            .kpi-value { font-size: 1.25rem; }
            .pulse-title { font-size: 1.25rem; }
            .travel-card { padding: 0.88rem 0.98rem; }
            .outlook-strip { grid-template-columns: repeat(2, 1fr); }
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
    """Return colour-coded Official, Triangulated, Modeled, or Estimated pill badge."""
    st_low = str(status).strip().lower()
    if st_low == "official":
        cls, status_txt = "prov-official", "Official"
    elif st_low == "triangulated":
        cls, status_txt = "prov-triangulated", "Triangulated"
    elif st_low == "modeled":
        cls, status_txt = "prov-modeled", "Modeled"
    else:
        cls, status_txt = "prov-estimated", "Estimated"
    full_label = f"{label}: {status_txt}" if label else status_txt
    title_attr = html.escape(source, quote=True) if source else status_txt
    return f'<span class="prov-badge {cls}" title="{title_attr}">{html.escape(full_label)}</span>'


def tag_chips_html(tags: list[str], max_tags: int = 5) -> str:
    return "".join(f'<span class="tag-chip">{html.escape(str(t).replace("_", " "))}</span>' for t in tags[:max_tags])
