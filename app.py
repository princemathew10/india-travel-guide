"""India Travel Guide — Overview Dashboard (Multi-page Streamlit entry point)."""

from __future__ import annotations

import streamlit as st

from src.data_loader import (
    ALL_CATEGORIES,
    load_destinations,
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
def _load_all():
    return (
        load_destinations(),
        load_osm_pois(),
        load_official_state_tourism(),
        load_official_asi_monuments(),
        load_provenance_manifest(),
    )


df, osm_df, states_df, asi_df, manifest = _load_all()

render_hero(
    "India Travel Guide",
    "Explore 600+ destinations, top-rated stays, restaurants & nightlife across all 28 States and 8 Union Territories — powered by official statistics, OpenStreetMap, triangulated open-source reviews & complete official India maps.",
)

total_places = len(df)
dest_count = int((df["record_type"] == "destination").sum())
venue_count = int((df["record_type"] == "venue").sum())
official_ff = int((df["footfall_status"] == "official").sum())
tri_reviews = int((osm_df["rating_status"] == "triangulated").sum()) if "rating_status" in osm_df.columns else 0
states_cov = int(df["state"].nunique())
dtv_2025_cr = float(states_df["dtv_2025"].sum()) / 1e7
ftv_2025_cr = float(states_df["ftv_2025"].sum()) / 1e7

st.markdown(
    f"""
    <div class="kpi-grid">
        <div class="kpi-card">
            <div class="kpi-label">Places Mapped</div>
            <div class="kpi-value">{total_places:,}</div>
            <div class="kpi-sub">{dest_count} destinations · {venue_count} curated venues</div>
        </div>
        <div class="kpi-card teal">
            <div class="kpi-label">States &amp; UTs</div>
            <div class="kpi-value">{states_cov} / 36</div>
            <div class="kpi-sub">All {len(ALL_CATEGORIES)} categories covered</div>
        </div>
        <div class="kpi-card gold">
            <div class="kpi-label">Official Footfall</div>
            <div class="kpi-value">{official_ff}</div>
            <div class="kpi-sub">{len(asi_df)} ASI ticketed monuments archived</div>
        </div>
        <div class="kpi-card indigo">
            <div class="kpi-label">Venues &amp; Reviews</div>
            <div class="kpi-value">{len(osm_df):,}</div>
            <div class="kpi-sub">{tri_reviews} triangulated open-source ratings</div>
        </div>
        <div class="kpi-card">
            <div class="kpi-label">India DTV (2025)</div>
            <div class="kpi-value">{dtv_2025_cr:.1f} Cr</div>
            <div class="kpi-sub">{provenance_badge_html('official', '', 'MoT ITS 2026 Table 4.1.2')} FTV: {ftv_2025_cr:.2f} Cr</div>
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

# Navigation guide cards
st.subheader("Explore the Dashboard")
c1, c2, c3 = st.columns(3)
with c1:
    st.markdown(
        """<div class="travel-card accent">
            <h4>🗺️ 1. Explore</h4>
            <p class="travel-desc">Full-width OpenStreetMap with complete official India boundaries and pure visitor-volume heatmaps, plus rating-ordered restaurants, hotels &amp; nightlife with clickable Google Maps links.</p>
        </div>""",
        unsafe_allow_html=True,
    )
    st.page_link("pages/1_Explore.py", label="Open Explore →", icon="🗺️")
with c2:
    st.markdown(
        """<div class="travel-card">
            <h4>👥 2. Who Travels Where</h4>
            <p class="travel-desc">Compare visitor age-group heatmaps across categories and destinations alongside the official Ministry of Tourism national FTA age benchmark.</p>
        </div>""",
        unsafe_allow_html=True,
    )
    st.page_link("pages/2_Who_Travels_Where.py", label="Open Who Travels Where →", icon="👥")
with c3:
    st.markdown(
        """<div class="travel-card gold">
            <h4>🎒 3. My Travels</h4>
            <p class="travel-desc">Track places you have already visited (searchable multi-select + CSV save/upload) and get 5 tailored, explained recommendations for next month.</p>
        </div>""",
        unsafe_allow_html=True,
    )
    st.page_link("pages/3_My_Travels.py", label="Open My Travels →", icon="🎒")

c4, c5 = st.columns(2)
with c4:
    st.markdown(
        """<div class="travel-card">
            <h4>✨ 4. Find My Vibe</h4>
            <p class="travel-desc">Mix calm/party, crowds, terrain, legacy/offbeat, adventure/relaxation, group type, spiritual, food, nightlife, wildlife, weather, budget &amp; accessibility to see ranked match scores on the map.</p>
        </div>""",
        unsafe_allow_html=True,
    )
    st.page_link("pages/4_Find_My_Vibe.py", label="Open Find My Vibe →", icon="✨")
with c5:
    st.markdown(
        """<div class="travel-card accent">
            <h4>🧳 5. Trip Planner</h4>
            <p class="travel-desc">Pick destinations, start city, days, travellers &amp; luxury tier to generate an optimized route, pacing warnings, day-wise itinerary with Google Maps links, cost split &amp; CSV download.</p>
        </div>""",
        unsafe_allow_html=True,
    )
    st.page_link("pages/5_Trip_Planner.py", label="Open Trip Planner →", icon="🧳")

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
        Every footfall, rating, age-group, and cost figure in this dashboard carries a clear label:
        <br/><br/>
        {provenance_badge_html('official', '')} Directly published by Government of India sources — Ministry of Tourism
        (*India Tourism Statistics 2026*, *Data Compendium 2025*), Archaeological Survey of India (145 ticketed monuments FY 2024–25),
        J&amp;K Shrine Board reports, and OpenStreetMap geodata.
        <br/><br/>
        {provenance_badge_html('triangulated', '')} Verified open-source review consensus from Google Maps public listings,
        MakeMyTrip, Goibibo, Booking.com, Agoda, Asia's &amp; World's 50 Best 2026, India's 30 Best Bars 2026, TasteAtlas &amp; travel guides.
        <br/><br/>
        {provenance_badge_html('estimated', '')} Transparently modeled where official destination-level censuses or free review APIs do not exist —
        non-ticketed monthly visitor volumes, per-destination age shares (blended with official 2024 FTA brackets), unreviewed venue baselines, and tiered INR costs from `config/cost_assumptions.yaml`.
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
