"""Page 4: Find My Vibe — Multi-select preference matcher with ranked map & scores."""

from __future__ import annotations

import html

import streamlit as st
from streamlit_folium import st_folium

from src.config_loader import format_inr
from src.data_loader import MONTHS, data_cache_key, load_destinations
from src.ui.maps import build_vibe_map
from src.ui.styles import (
    google_maps_link_html,
    google_maps_url,
    inject_global_css,
    provenance_badge_html,
    rating_pill_html,
    render_hero,
    timing_note_html,
    tour_plan_link_html,
)
from src.vibe_matcher import VIBE_OPTIONS, match_vibes

st.set_page_config(page_title="Find My Vibe · India Travel Guide", page_icon="✨", layout="wide")
inject_global_css()


@st.cache_data(ttl=3600)
def _load(cache_key):
    return load_destinations()


df = _load(data_cache_key("destinations.csv"))

render_hero(
    "Find My Vibe",
    "Combine atmosphere, crowd preference, terrain, style, energy, travel group, interests, weather, budget & accessibility to rank your best-matched Indian places on OpenStreetMap with official India boundaries.",
)

with st.expander("🎛️ Choose Your Travel Vibes", expanded=True):
    r1c1, r1c2, r1c3, r1c4 = st.columns(4)
    atmosphere = r1c1.multiselect("Atmosphere", VIBE_OPTIONS["atmosphere"], default=["Calm"])
    crowd_pref = r1c2.multiselect("Crowd Level", VIBE_OPTIONS["crowd_pref"], default=["Less crowded"])
    terrain = r1c3.multiselect("Terrain", VIBE_OPTIONS["terrain"], default=["Mountain"])
    style = r1c4.multiselect("Style", VIBE_OPTIONS["style"], default=["Offbeat"])

    r2c1, r2c2, r2c3, r2c4 = st.columns(4)
    energy = r2c1.multiselect("Energy", VIBE_OPTIONS["energy"])
    travel_group = r2c2.multiselect("Travelling With", VIBE_OPTIONS["travel_group"])
    interests = r2c3.multiselect("Interests", VIBE_OPTIONS["interests"])
    weather = r2c4.multiselect("Weather", VIBE_OPTIONS["weather"])

    r3c1, r3c2, r3c3, r3c4 = st.columns(4)
    budget = r3c1.multiselect("Budget Tier", VIBE_OPTIONS["budget"])
    accessibility = r3c2.multiselect("Accessibility", VIBE_OPTIONS["accessibility"])
    month_choice = r3c3.selectbox("Travel Month (optional)", ["Any"] + MONTHS, index=11)
    include_venues = r3c4.checkbox("Include restaurants, hotels & nightlife", value=True)

preferences = {
    "atmosphere": atmosphere,
    "crowd_pref": crowd_pref,
    "terrain": terrain,
    "style": style,
    "energy": energy,
    "travel_group": travel_group,
    "interests": interests,
    "weather": weather,
    "budget": budget,
    "accessibility": accessibility,
}

month_arg = None if month_choice == "Any" else month_choice
ranked = match_vibes(df, preferences, month=month_arg, top_n=30, include_venues=include_venues)

active_dims = sum(1 for v in preferences.values() if v)
top_score = float(ranked["match_score"].max()) if not ranked.empty else 0.0
strong_matches = int((ranked["match_score"] >= 75.0).sum()) if not ranked.empty else 0

st.markdown(
    f"""
    <div class="kpi-grid">
        <div class="kpi-card">
            <div class="kpi-label">Active Vibe Filters</div>
            <div class="kpi-value">{active_dims}</div>
            <div class="kpi-sub">Across 10 preference dimensions</div>
        </div>
        <div class="kpi-card teal">
            <div class="kpi-label">Top Match Score</div>
            <div class="kpi-value">{top_score:.0f}%</div>
            <div class="kpi-sub">{html.escape(str(ranked.iloc[0]['name'])) if not ranked.empty else '—'}</div>
        </div>
        <div class="kpi-card gold">
            <div class="kpi-label">Strong Matches (≥75%)</div>
            <div class="kpi-value">{strong_matches}</div>
            <div class="kpi-sub">Shown on map &amp; cards below</div>
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

map_col, list_col = st.columns([1.2, 1.0])
with map_col:
    st.subheader("Ranked Vibe Matches Map")
    st_folium(build_vibe_map(ranked), height=540, width=None, use_container_width=True, returned_objects=[])
    st.caption("OpenStreetMap streets + official India boundaries. Marker colours: emerald ≥80% · teal 60–79% · amber 40–59% · slate <40%.")

with list_col:
    st.subheader("Top Ranked Matches")
    for rank_i, (_, r) in enumerate(ranked.head(10).iterrows(), start=1):
        badges = (
            provenance_badge_html(r["footfall_status"], "Footfall", str(r["footfall_source"]))
            + provenance_badge_html(r["cost_status"], "Cost", str(r["cost_source"]))
        )
        r_pill = rating_pill_html(
            r.get("rating_score"),
            int(r.get("review_count", 0) or 0),
            str(r.get("rating_status", "estimated")),
            str(r.get("rating_source", "")),
        )
        t_strip = timing_note_html(str(r.get("best_time_of_day", "")), str(r.get("least_crowded_time", "")))
        gmaps_btn = google_maps_link_html(str(r["name"]), str(r["state"]))
        plan_btn = tour_plan_link_html(str(r["name"]), label="+ Plan")
        sc = float(r["match_score"])
        st.markdown(
            f"""
            <div class="travel-card {'accent' if sc >= 80 else ''}">
                <h4>#{rank_i} {html.escape(str(r['name']))} <span class="score-pill" style="float:right;">{sc:.0f}%</span></h4>
                <div class="travel-meta">{html.escape(str(r['state']))} · {html.escape(str(r['category']).title())} · {r_pill} · {html.escape(str(r['weather_profile']))} · Mid: {format_inr(r['cost_mid_range'])}/day</div>
                <div class="travel-desc"><b>Matched:</b> {html.escape(str(r['matched_traits'] or '—'))} <br/><span style="color:#64748B;font-size:0.82rem;">{html.escape(str(r['score_summary']))}</span></div>
                {t_strip}
                <div class="card-actions">
                    <div>{badges}</div>
                    <span class="action-pills">{gmaps_btn}{plan_btn}</span>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

with st.expander("See full ranked table (Top 30)"):
    tbl = ranked.copy()
    tbl["gmaps_url"] = [google_maps_url(str(r["name"]), str(r["state"])) for _, r in tbl.iterrows()]
    show_cols = [
        "name", "state", "category", "match_score", "rating_score",
        "score_summary", "matched_traits", "crowd_level", "cost_mid_range", "gmaps_url",
    ]
    st.dataframe(
        tbl[show_cols],
        use_container_width=True,
        hide_index=True,
        column_config={
            "rating_score": st.column_config.NumberColumn("Rating ⭐", format="%.1f"),
            "match_score": st.column_config.NumberColumn("Match %", format="%.1f"),
            "cost_mid_range": st.column_config.NumberColumn("Mid/day (₹)", format="₹%d"),
            "gmaps_url": st.column_config.LinkColumn("Google Maps", display_text="Maps ↗"),
        },
    )
