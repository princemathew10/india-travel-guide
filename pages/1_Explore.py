"""Page 1: Explore — Month selector, India footfall map, filters & nearby OSM venues."""

from __future__ import annotations

import streamlit as st
from streamlit_folium import st_folium

from src.config_loader import format_inr
from src.data_loader import (
    ALL_CATEGORIES,
    MONTHS,
    OSM_VENUE_CATEGORIES,
    get_monthly_footfall_col,
    load_destinations,
    load_osm_pois,
)
from src.osm_client import fetch_live_overpass_pois, get_nearby_osm_pois
from src.ui.charts import top_destinations_bar_chart
from src.ui.maps import build_explore_map, build_nearby_osm_map
from src.ui.styles import inject_global_css, provenance_badge_html, render_hero

st.set_page_config(page_title="Explore · India Travel Guide", page_icon="🗺️", layout="wide")
inject_global_css()


@st.cache_data(ttl=3600)
def _load():
    return load_destinations(), load_osm_pois()


df, osm_df = _load()

render_hero(
    "Explore India by Month",
    "Filter 500+ places across all 36 States/UTs and 14 categories, visualize monthly footfall intensity, and uncover nearby OpenStreetMap restaurants, hotels & nightlife.",
)

# Sidebar controls
with st.sidebar:
    st.header("🗺️ Explore Filters")
    selected_month = st.selectbox("Travel Month", MONTHS, index=10)  # Default Nov
    all_states = sorted(df["state"].unique().tolist())
    sel_states = st.multiselect("States / UTs", all_states, placeholder="All 36 States & UTs")
    sel_cats = st.multiselect("Categories", ALL_CATEGORIES, placeholder="All 14 categories")
    prov_filter = st.radio("Footfall Provenance", ["All", "Official only", "Estimated only"], index=0)
    show_heatmap = st.toggle("Show Footfall HeatMap", value=True)
    use_cluster = st.toggle("Cluster map markers", value=len(df) > 250)

# Apply filters
filtered = df.copy()
if sel_states:
    filtered = filtered[filtered["state"].isin(sel_states)]
if sel_cats:
    filtered = filtered[filtered["category"].isin(sel_cats)]
if prov_filter == "Official only":
    filtered = filtered[filtered["footfall_status"] == "official"]
elif prov_filter == "Estimated only":
    filtered = filtered[filtered["footfall_status"] == "estimated"]

ff_col = get_monthly_footfall_col(selected_month)
official_n = int((filtered["footfall_status"] == "official").sum())
avg_ff = float(filtered[ff_col].mean()) if not filtered.empty else 0.0

st.markdown(
    f"""
    <div class="kpi-grid">
        <div class="kpi-card">
            <div class="kpi-label">Matching Places</div>
            <div class="kpi-value">{len(filtered)}</div>
            <div class="kpi-sub">{filtered['state'].nunique() if not filtered.empty else 0} States/UTs shown</div>
        </div>
        <div class="kpi-card teal">
            <div class="kpi-label">{selected_month} Avg Footfall</div>
            <div class="kpi-value">{avg_ff:.1f} / 5</div>
            <div class="kpi-sub">1 = quiet · 5 = peak congestion</div>
        </div>
        <div class="kpi-card gold">
            <div class="kpi-label">Official Footfall</div>
            <div class="kpi-value">{official_n}</div>
            <div class="kpi-sub">ASI / Shrine Board verified</div>
        </div>
        <div class="kpi-card indigo">
            <div class="kpi-label">Estimated Footfall</div>
            <div class="kpi-value">{len(filtered) - official_n}</div>
            <div class="kpi-sub">MoT state baseline + seasonality</div>
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

if filtered.empty:
    st.warning("No places match the current filters. Try clearing a State/UT or Category filter.")
    st.stop()

# Map + chart row
map_col, chart_col = st.columns([1.35, 1.0])
with map_col:
    st.subheader(f"Footfall Intensity Map — {selected_month}")
    fmap = build_explore_map(filtered, selected_month, show_heatmap=show_heatmap, use_cluster=use_cluster)
    st_folium(fmap, height=490, width=None, use_container_width=True, returned_objects=[])
    st.caption("Marker colour: teal (1/5 quiet) → green (2) → amber (3) → orange (4) → crimson (5/5 peak). Complete India boundaries (incl. J&K & Ladakh) over borderless Esri terrain.")

with chart_col:
    st.subheader(f"Top Places in {selected_month}")
    st.plotly_chart(top_destinations_bar_chart(filtered, selected_month, top_n=12), use_container_width=True)

# Top destination cards
st.subheader(f"Featured Highlights for {selected_month}")
top_cards = filtered.assign(_off=filtered["annual_visitors_official"].fillna(0)).sort_values(
    [ff_col, "_off", "name"], ascending=[False, False, True]
).head(6)
cols = st.columns(3)
for i, (_, r) in enumerate(top_cards.iterrows()):
    with cols[i % 3]:
        badges = (
            provenance_badge_html(r["footfall_status"], "Footfall", str(r["footfall_source"]))
            + provenance_badge_html(r["cost_status"], "Cost", str(r["cost_source"]))
        )
        off_txt = (
            f" · {int(r['annual_visitors_official']):,}/yr official"
            if str(r["footfall_status"]) == "official" and r["annual_visitors_official"] == r["annual_visitors_official"]
            else ""
        )
        st.markdown(
            f"""
            <div class="travel-card {'accent' if i % 2 == 0 else ''}">
                <h4>{r['name']}</h4>
                <div class="travel-meta">{r['state']} · {str(r['category']).title()} · {selected_month}: <b>{int(r[ff_col])}/5</b>{off_txt}</div>
                <div class="travel-desc">{r['description']}</div>
                <div>{badges}</div>
                <div class="source-note">Mid-range/day: <b>{format_inr(r['cost_mid_range'])}</b> · Best: {str(r['best_months']).replace('|', ', ')}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

st.divider()

# Nearby Restaurants, Hotels & Nightlife (OpenStreetMap)
st.subheader("🍽️ Nearby Restaurants, Hotels & Nightlife (OpenStreetMap)")
dest_choices = sorted(filtered[filtered["record_type"] == "destination"]["name"].unique().tolist())
if not dest_choices:
    dest_choices = sorted(filtered["name"].unique().tolist())

default_anchor_idx = 0
for pref in ("Taj Mahal", "Agra Fort", "Amber Fort, Jaipur"):
    if pref in dest_choices:
        default_anchor_idx = dest_choices.index(pref)
        break

nc1, nc2, nc3, nc4 = st.columns([2.0, 1.0, 1.4, 0.9])
with nc1:
    anchor_name = st.selectbox("Select a place to inspect nearby venues", dest_choices, index=default_anchor_idx)
with nc2:
    radius_km = st.slider("Search radius (km)", min_value=5, max_value=60, value=20, step=5)
with nc3:
    venue_cats = st.multiselect("Venue types", OSM_VENUE_CATEGORIES, default=OSM_VENUE_CATEGORIES)
with nc4:
    st.write("")
    live_btn = st.button("Query Live OSM", help="Fetch fresh venues directly from the free Overpass API (falls back gracefully if rate-limited).")

anchor_row = filtered[filtered["name"] == anchor_name].iloc[0]

nearby_df = get_nearby_osm_pois(
    float(anchor_row["latitude"]),
    float(anchor_row["longitude"]),
    osm_df,
    radius_km=float(radius_km),
    categories=venue_cats or None,
    limit=30,
)
source_caption = "Showing cached real OpenStreetMap records from data/osm_pois.csv (ODbL)."

if live_btn:
    with st.spinner("Querying free OpenStreetMap Overpass API..."):
        live_df, live_err = fetch_live_overpass_pois(
            float(anchor_row["latitude"]),
            float(anchor_row["longitude"]),
            radius_m=min(15000, int(radius_km * 1000)),
        )
    if live_err:
        st.warning(f"Live Overpass unavailable right now ({live_err}). Showing cached OpenStreetMap dataset instead.")
    elif not live_df.empty:
        if venue_cats:
            live_df = live_df[live_df["category"].isin(venue_cats)]
        nearby_df = live_df.head(30)
        source_caption = "Showing live results from OpenStreetMap Overpass API."
    else:
        st.info("Live Overpass returned 0 matches for that radius; retaining cached results.")

if nearby_df.empty:
    st.info(f"No OpenStreetMap venues cached within {radius_km} km of {anchor_name} (remote area coverage varies). Try increasing the radius or clicking 'Query Live OSM'.")
else:
    nm_col, nt_col = st.columns([1.2, 1.0])
    with nm_col:
        st_folium(build_nearby_osm_map(anchor_row, nearby_df), height=390, width=None, use_container_width=True, returned_objects=[])
        st.caption(source_caption)
    with nt_col:
        display_near = nearby_df[["name", "category", "distance_km", "cuisine_or_type", "source", "osm_url"]].copy()
        display_near["category"] = display_near["category"].str.title()
        st.dataframe(
            display_near,
            use_container_width=True,
            hide_index=True,
            height=390,
            column_config={
                "osm_url": st.column_config.LinkColumn("OSM", display_text="Open ↗"),
                "distance_km": st.column_config.NumberColumn("Dist (km)", format="%.1f"),
            },
        )
