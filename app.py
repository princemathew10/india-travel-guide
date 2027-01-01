"""India Travel Guide — Overview Dashboard (Multi-page Streamlit entry point)."""

from __future__ import annotations

import streamlit as st

from src.data_loader import (
    ALL_CATEGORIES,
    data_cache_key,
    load_destinations,
    load_movie_locations,
    load_official_asi_monuments,
    load_official_state_tourism,
    load_osm_pois,
    load_provenance_manifest,
)
from src.ui.charts import state_official_tourism_chart
from src.ui.styles import inject_global_css, provenance_badge_html, render_hero

st.set_page_config(
    page_title="India Travel Guide",
    page_icon="🧭",
    layout="wide",
    initial_sidebar_state="expanded",
)

inject_global_css()


@st.cache_data(ttl=3600)
def _load_all(cache_key):
    return (
        load_destinations(),
        load_osm_pois(),
        load_movie_locations(),
        load_official_state_tourism(),
        load_official_asi_monuments(),
        load_provenance_manifest(),
    )


df, osm_df, movies_df, states_df, asi_df, manifest = _load_all(
    data_cache_key(
        "destinations.csv",
        "osm_pois.csv",
        "movie_locations.csv",
        "official_state_tourism_2025.csv",
        "official_asi_monuments.csv",
        "provenance_manifest.json",
    )
)

render_hero(
    "India Travel Guide",
    "Explore 730+ active destinations, {movie_n} iconic movie filming locations (Reel Point), {insta_n} Instagram-trending spots, top-rated stays & nightlife across all 36 States & UTs — powered by official MoT/ASI stats, modeled congestion forecasts & complete official India maps.".format(
        movie_n=len(movies_df),
        insta_n=int(df["is_insta_trending"].sum()) if "is_insta_trending" in df.columns else 0,
    ),
)

total_places = len(df)
dest_count = int((df["record_type"] == "destination").sum())
venue_count = int((df["record_type"] == "venue").sum())
official_ff = int((df["footfall_status"] == "official").sum())
tri_reviews = int((osm_df["rating_status"] == "triangulated").sum()) if "rating_status" in osm_df.columns else 0
insta_n = int(df["is_insta_trending"].sum()) if "is_insta_trending" in df.columns else 0
movie_n = len(movies_df)
states_cov = int(df["state"].nunique())
dtv_2025_cr = float(states_df["dtv_2025"].sum()) / 1e7
ftv_2025_cr = float(states_df["ftv_2025"].sum()) / 1e7

st.markdown(
    f"""
    <div class="kpi-grid">
        <div class="kpi-card">
            <div class="kpi-label">Active Places</div>
            <div class="kpi-value">{total_places:,}</div>
            <div class="kpi-sub">{dest_count} destinations · {venue_count} venues</div>
        </div>
        <div class="kpi-card teal">
            <div class="kpi-label">States &amp; UTs</div>
            <div class="kpi-value">{states_cov} / 36</div>
            <div class="kpi-sub">All {len(ALL_CATEGORIES)} categories · min 8/state</div>
        </div>
        <div class="kpi-card gold">
            <div class="kpi-label">Insta Trending</div>
            <div class="kpi-value">{insta_n}</div>
            <div class="kpi-sub">1-click Add to Tour Plan</div>
        </div>
        <div class="kpi-card indigo">
            <div class="kpi-label">Reel Point Places</div>
            <div class="kpi-value">{movie_n}</div>
            <div class="kpi-sub">Iconic spots · 6 film industries</div>
        </div>
        <div class="kpi-card">
            <div class="kpi-label">Verified Signals</div>
            <div class="kpi-value">{official_ff} + {tri_reviews}</div>
            <div class="kpi-sub">Official footfall · open-source ratings</div>
        </div>
        <div class="kpi-card teal">
            <div class="kpi-label">India DTV (2025)</div>
            <div class="kpi-value">{dtv_2025_cr:.1f} Cr</div>
            <div class="kpi-sub">{provenance_badge_html('official', '', 'MoT ITS 2026 Table 4.1.2')} FTV: {ftv_2025_cr:.2f} Cr</div>
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

# Navigation guide cards (clean 3 + 2 grid)
st.subheader("Explore the Dashboard")
c1, c2, c3 = st.columns(3)
with c1:
    st.markdown(
        f"""<div class="travel-card accent">
            <h4>🗺️ 1. Explore</h4>
            <p class="travel-desc">Interactive 12-month Play Year bar, pure visitor heatmap, Monthly Pulse panel, {insta_n} Instagram-trending reel picks with 1-click Tour Plan links, Predictive Congestion Forecaster &amp; active nearby venues.</p>
        </div>""",
        unsafe_allow_html=True,
    )
    st.page_link("pages/1_Explore.py", label="Open Explore →", icon="🗺️")
with c2:
    st.markdown(
        """<div class="travel-card">
            <h4>👥 2. Who Travels Where</h4>
            <p class="travel-desc">Compare generational cohorts (Gen Z, Millennials, Gen X, Boomers &amp; Seniors, Families &amp; Kids) alongside the official Ministry of Tourism national FTA benchmark.</p>
        </div>""",
        unsafe_allow_html=True,
    )
    st.page_link("pages/2_Who_Travels_Where.py", label="Open Who Travels Where →", icon="👥")
with c3:
    st.markdown(
        """<div class="travel-card gold">
            <h4>✨ 3. Find My Vibe</h4>
            <p class="travel-desc">Mix calm/party, crowds, terrain, legacy/offbeat, adventure/relaxation, group type, spiritual, food, nightlife, wildlife, weather, budget &amp; accessibility with ranked scores on the map.</p>
        </div>""",
        unsafe_allow_html=True,
    )
    st.page_link("pages/4_Find_My_Vibe.py", label="Open Find My Vibe →", icon="✨")

c4, c5 = st.columns(2)
with c4:
    st.markdown(
        """<div class="travel-card accent">
            <h4>🧳 4. Trip Planner</h4>
            <p class="travel-desc">Realistic India routing (flight/ferry/hill-cab logic, round-trip return legs, hotel base nights), seasonal &amp; altitude warnings, distinct day-wise itineraries, cost splits &amp; CSV export.</p>
        </div>""",
        unsafe_allow_html=True,
    )
    st.page_link("pages/5_Trip_Planner.py", label="Open Trip Planner →", icon="🧳")
with c5:
    st.markdown(
        f"""<div class="travel-card gold">
            <h4>🎬 5. Reel Point (Movie Booth)</h4>
            <p class="travel-desc">Discover {movie_n} unique iconic Indian filming places with real location photography, associated movie scenes, YouTube clip links &amp; 1-click Tour Plan buttons across 6 film industries.</p>
        </div>""",
        unsafe_allow_html=True,
    )
    st.page_link("pages/6_Reel_Point.py", label="Open Reel Point →", icon="🎬")

st.divider()

# Official state tourism overview
left, right = st.columns([1.45, 1.0])
with left:
    metric_choice = st.radio(
        "Official Ministry of Tourism Metric (2025)",
        options=["Domestic Tourist Visits (DTV)", "Foreign Tourist Visits (FTV)"],
        horizontal=True,
    )
    col_key = "dtv_2025" if "Domestic" in metric_choice else "ftv_2025"
    st.plotly_chart(state_official_tourism_chart(states_df, metric=col_key, top_n=15), use_container_width=True)

with right:
    st.markdown("### Data Transparency & Provenance")
    st.markdown(
        f"""
        Every footfall, rating, cohort, forecast, and cost figure carries a clear provenance badge:
        <br/><br/>
        {provenance_badge_html('official', '')} Directly published by Government of India sources — Ministry of Tourism
        (*India Tourism Statistics 2026*, *Data Compendium 2025*), Archaeological Survey of India ({len(asi_df)} ticketed monuments FY 2024–25),
        J&amp;K Shrine Board reports, and OpenStreetMap geodata.
        <br/><br/>
        {provenance_badge_html('triangulated', '')} Verified open-source review consensus from Google Maps public listings,
        MakeMyTrip, Goibibo, Booking.com, Agoda, Asia's &amp; World's 50 Best 2026, India's 30 Best Bars 2026, TasteAtlas &amp; travel guides.
        <br/><br/>
        {provenance_badge_html('modeled', '')} Predictive hourly &amp; 7-day congestion forecasts combining seasonality, category curves,
        weekends, Indian holidays &amp; optional free Open-Meteo weather (zero paid cellular telemetry APIs).
        <br/><br/>
        {provenance_badge_html('estimated', '')} Transparently modeled where official censuses or free review APIs do not exist —
        non-ticketed monthly visitor volumes, cohort shares (blended with MoT 2024 FTA brackets), unreviewed baselines &amp; tiered INR costs from `config/cost_assumptions.yaml`.
        """,
        unsafe_allow_html=True,
    )
    with st.expander("View known limitations & data notes"):
        for lim in manifest.get("limitations", []):
            st.markdown(f"- {lim}")
    with st.expander("Inspect all 36 States/UTs official MoT table"):
        st.dataframe(
            states_df[["state", "dtv_2024", "ftv_2024", "dtv_2025", "ftv_2025", "status", "notes"]],
            use_container_width=True,
            hide_index=True,
            height=300,
        )

st.caption("Built with Python, Streamlit, pandas, Plotly, Folium & OpenStreetMap · Complete official India boundaries · Zero paid API keys required.")
