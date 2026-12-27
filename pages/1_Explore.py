"""Page 1: Explore — Full-width visitor-volume heatmap, OpenStreetMap + official India borders & rating-sorted venues."""

from __future__ import annotations

import html

import pandas as pd
import streamlit as st
from streamlit_folium import st_folium

from src.config_loader import format_inr
from src.data_loader import (
    ALL_CATEGORIES,
    MONTHS,
    OSM_VENUE_CATEGORIES,
    format_visitors,
    get_monthly_footfall_col,
    get_monthly_visitors_col,
    load_destinations,
    load_osm_pois,
)
from src.osm_client import fetch_live_overpass_pois, get_nearby_osm_pois
from src.ui.maps import build_explore_map, build_nearby_osm_map
from src.ui.styles import (
    google_maps_link_html,
    google_maps_url,
    inject_global_css,
    provenance_badge_html,
    rating_pill_html,
    render_hero,
)

st.set_page_config(page_title="Explore · India Travel Guide", page_icon="🗺️", layout="wide")
inject_global_css()


@st.cache_data(ttl=3600)
def _load():
    return load_destinations(), load_osm_pois()


df, osm_df = _load()

render_hero(
    "Explore India by Month",
    "Visualize pure visitor-volume intensity on OpenStreetMap with complete official India boundaries across 600+ places, 36 States/UTs & 14 categories — and discover top-rated places to stay, eat & unwind.",
)

# Sidebar controls
with st.sidebar:
    st.header("🗺️ Explore Filters")
    selected_month = st.selectbox("Travel Month", MONTHS, index=10)  # Default Nov
    all_states = sorted(df["state"].unique().tolist())
    sel_states = st.multiselect("States / UTs", all_states, placeholder="All 36 States & UTs")
    sel_cats = st.multiselect("Categories", ALL_CATEGORIES, placeholder="All 14 categories")
    prov_filter = st.radio("Footfall Provenance", ["All", "Official only", "Estimated only"], index=0)
    show_heatmap = st.toggle("Show Visitor HeatMap", value=True)
    show_markers = st.toggle("Show Place Markers", value=False, help="Keep unchecked for the clean heatmap view; toggle on (or use the map layer menu) to inspect individual pins.")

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
vis_col = get_monthly_visitors_col(selected_month)
has_vis = vis_col in filtered.columns

total_vis = float(filtered[vis_col].sum()) if (not filtered.empty and has_vis) else 0.0
official_n = int((filtered["footfall_status"] == "official").sum())
tri_rating_n = int((filtered["rating_status"] == "triangulated").sum()) if "rating_status" in filtered.columns else 0

st.markdown(
    f"""
    <div class="kpi-grid">
        <div class="kpi-card">
            <div class="kpi-label">Matching Places</div>
            <div class="kpi-value">{len(filtered):,}</div>
            <div class="kpi-sub">{filtered['state'].nunique() if not filtered.empty else 0} States/UTs shown</div>
        </div>
        <div class="kpi-card teal">
            <div class="kpi-label">{selected_month} Est. Visitors</div>
            <div class="kpi-value">{format_visitors(total_vis)}</div>
            <div class="kpi-sub">Combined monthly visitor volume</div>
        </div>
        <div class="kpi-card gold">
            <div class="kpi-label">Official Footfall</div>
            <div class="kpi-value">{official_n}</div>
            <div class="kpi-sub">ASI / Shrine Board verified</div>
        </div>
        <div class="kpi-card indigo">
            <div class="kpi-label">Triangulated Reviews</div>
            <div class="kpi-value">{tri_rating_n}</div>
            <div class="kpi-sub">Verified open-source ratings</div>
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

if filtered.empty:
    st.warning("No places match the current filters. Try clearing a State/UT or Category filter.")
    st.stop()

# Full-width India Footfall Intensity Map (no right-hand bar chart)
st.subheader(f"Visitor Intensity Map — {selected_month}")
fmap = build_explore_map(
    filtered,
    selected_month,
    show_heatmap=show_heatmap,
    use_cluster=True,
    show_markers=show_markers,
)
st_folium(fmap, height=540, width=None, use_container_width=True, returned_objects=[])
st.caption(
    "Heat intensity reflects monthly visitor volume only (teal = lower volume → emerald → amber → crimson = peak visitor hubs). "
    "Default view: OpenStreetMap streets with complete official India boundaries (incl. J&K & Ladakh); toggle 'Places (Clustered)' in the layer switcher to inspect individual pins."
)

# Featured highlights cards with Google Maps links and optional sort mode
hdr_left, hdr_right = st.columns([2.2, 1.0])
with hdr_left:
    st.subheader(f"Featured Highlights for {selected_month}")
with hdr_right:
    hosp_only = bool(sel_cats) and set(sel_cats).issubset(set(OSM_VENUE_CATEGORIES))
    sort_mode = st.radio(
        "Sort highlights by",
        ["Most Visitors", "Highest Rated"],
        index=1 if hosp_only else 0,
        horizontal=True,
        label_visibility="collapsed",
    )

work_cards = filtered.copy()
if sort_mode == "Highest Rated" and "rating_score" in work_cards.columns:
    top_cards = work_cards.sort_values(
        ["rating_score", "review_count", vis_col if has_vis else ff_col, "name"],
        ascending=[False, False, False, True],
    ).head(6)
else:
    sort_col = vis_col if has_vis else ff_col
    top_cards = work_cards.sort_values([sort_col, "rating_score", "name"], ascending=[False, False, True]).head(6)

cols = st.columns(3)
for i, (_, r) in enumerate(top_cards.iterrows()):
    with cols[i % 3]:
        badges = (
            provenance_badge_html(r["footfall_status"], "Footfall", str(r["footfall_source"]))
            + provenance_badge_html(r.get("rating_status", "estimated"), "Rating", str(r.get("rating_source", "")))
        )
        r_pill = rating_pill_html(
            r.get("rating_score"),
            int(r.get("review_count", 0) or 0),
            str(r.get("rating_status", "estimated")),
            str(r.get("rating_source", "")),
        )
        vis_txt = f"~{format_visitors(r[vis_col])}/mo" if has_vis else f"{int(r[ff_col])}/5"
        off_txt = (
            f" · {format_visitors(r['annual_visitors_official'])}/yr official"
            if str(r["footfall_status"]) == "official" and r["annual_visitors_official"] == r["annual_visitors_official"]
            else ""
        )
        gmaps_btn = google_maps_link_html(str(r["name"]), str(r["state"]))
        st.markdown(
            f"""
            <div class="travel-card {'accent' if i % 2 == 0 else ''}">
                <h4>{html.escape(str(r['name']))}</h4>
                <div class="travel-meta">{html.escape(str(r['state']))} · {html.escape(str(r['category']).title())} · {r_pill} · <b>{vis_txt}</b>{off_txt}</div>
                <div class="travel-desc">{html.escape(str(r['description']))}</div>
                <div>{badges}</div>
                <div class="card-actions">
                    <span class="source-note" style="margin:0;">Mid: <b>{format_inr(r['cost_mid_range'])}/day</b> · Best: {html.escape(str(r['best_months']).replace('|', ', '))}</span>
                    {gmaps_btn}
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

st.divider()

# Nearby Restaurants, Hotels & Nightlife — ordered by review/rating score!
st.subheader("🍽️ Top-Rated Nearby Restaurants, Hotels & Nightlife")
dest_choices = sorted(filtered[filtered["record_type"] == "destination"]["name"].unique().tolist())
if not dest_choices:
    dest_choices = sorted(filtered["name"].unique().tolist())

default_anchor_idx = 0
for pref in ("Taj Mahal", "Agra Fort", "Amber Fort, Jaipur", "Gateway of India & Marine Drive, Mumbai"):
    if pref in dest_choices:
        default_anchor_idx = dest_choices.index(pref)
        break

nc1, nc2, nc3, nc4, nc5 = st.columns([1.8, 0.9, 1.3, 0.9, 0.9])
with nc1:
    anchor_name = st.selectbox("Select a place to inspect nearby venues", dest_choices, index=default_anchor_idx)
with nc2:
    radius_km = st.slider("Radius (km)", min_value=5, max_value=60, value=25, step=5)
with nc3:
    venue_cats = st.multiselect("Venue types", OSM_VENUE_CATEGORIES, default=OSM_VENUE_CATEGORIES)
with nc4:
    sort_choice = st.selectbox("Order by", ["Rating score", "Distance"], index=0)
with nc5:
    st.write("")
    live_btn = st.button("Query Live OSM", help="Fetch fresh venues from free Overpass API (falls back gracefully if rate-limited).")

anchor_row = filtered[filtered["name"] == anchor_name].iloc[0]

nearby_df = get_nearby_osm_pois(
    float(anchor_row["latitude"]),
    float(anchor_row["longitude"]),
    osm_df,
    radius_km=float(radius_km),
    categories=venue_cats or None,
    limit=30,
    sort_by="rating" if sort_choice == "Rating score" else "distance",
)
source_caption = (
    "Ordered by triangulated open-source review scores (Google Maps, MakeMyTrip, Booking.com, Asia's 50 Best, 30 Best Bars India & travel guides) "
    "paired with cached OpenStreetMap venues."
)

if live_btn:
    with st.spinner("Querying free OpenStreetMap Overpass API..."):
        live_df, live_err = fetch_live_overpass_pois(
            float(anchor_row["latitude"]),
            float(anchor_row["longitude"]),
            radius_m=min(15000, int(radius_km * 1000)),
        )
    if live_err:
        st.warning(f"Live Overpass unavailable right now ({live_err}). Showing cached venues instead.")
    elif not live_df.empty:
        if venue_cats:
            live_df = live_df[live_df["category"].isin(venue_cats)]
        nearby_df = live_df.head(30)
        source_caption = "Showing live results from OpenStreetMap Overpass API."
    else:
        st.info("Live Overpass returned 0 matches for that radius; retaining cached results.")

if nearby_df.empty:
    st.info(f"No venues cached within {radius_km} km of {anchor_name}. Try increasing the radius or clicking 'Query Live OSM'.")
else:
    nm_col, nt_col = st.columns([1.15, 1.1])
    with nm_col:
        st_folium(build_nearby_osm_map(anchor_row, nearby_df), height=400, width=None, use_container_width=True, returned_objects=[])
        st.caption(source_caption)
    with nt_col:
        display_near = nearby_df.copy()
        display_near["Place"] = display_near["name"]
        display_near["Type"] = display_near["category"].str.title()
        display_near["Rating"] = pd.to_numeric(display_near.get("rating_score", 3.6), errors="coerce").fillna(3.6)
        display_near["Reviews"] = pd.to_numeric(display_near.get("review_count", 0), errors="coerce").fillna(0).astype(int)
        display_near["Status"] = display_near.get("rating_status", "estimated").astype(str).str.title()
        display_near["gmaps_url"] = [
            google_maps_url(str(r["name"]), str(r.get("state") or anchor_row["state"]))
            for _, r in display_near.iterrows()
        ]
        st.dataframe(
            display_near[["Place", "Type", "Rating", "Reviews", "distance_km", "Status", "gmaps_url"]],
            use_container_width=True,
            hide_index=True,
            height=400,
            column_config={
                "Rating": st.column_config.NumberColumn("Rating ⭐", format="%.1f"),
                "Reviews": st.column_config.NumberColumn("Reviews", format="%d"),
                "distance_km": st.column_config.NumberColumn("Dist (km)", format="%.1f"),
                "gmaps_url": st.column_config.LinkColumn("Google Maps", display_text="Maps ↗"),
            },
        )

    # Top 6 highest-rated nearby venue cards with clickable Google Maps links & zero OSM IDs
    st.markdown("#### Best-Rated Picks Nearby")
    vc = st.columns(3)
    for i, (_, vr) in enumerate(nearby_df.head(6).iterrows()):
        with vc[i % 3]:
            v_state = str(vr.get("state") or anchor_row["state"])
            v_cat = str(vr["category"]).title()
            r_pill = rating_pill_html(
                vr.get("rating_score"),
                int(vr.get("review_count", 0) or 0),
                str(vr.get("rating_status", "estimated")),
                str(vr.get("rating_source", "")),
            )
            r_badge = provenance_badge_html(
                str(vr.get("rating_status", "estimated")),
                "Rating",
                str(vr.get("rating_source", "")),
            )
            highlight = str(vr.get("review_highlights", "") or "").strip()
            if not highlight or highlight.lower() == "nan":
                cuisine_txt = str(vr.get("cuisine_or_type") or v_cat).replace("_", " ").title()
                highlight = f"{v_cat} serving {cuisine_txt}, {vr['distance_km']:.1f} km from {anchor_name}."
            gmaps_btn = google_maps_link_html(str(vr["name"]), v_state)
            st.markdown(
                f"""
                <div class="travel-card {'gold' if str(vr.get('rating_status')) == 'triangulated' else ''}">
                    <h4>{html.escape(str(vr['name']))}</h4>
                    <div class="travel-meta">{r_pill} · {html.escape(v_cat)} · {vr['distance_km']:.1f} km away</div>
                    <div class="travel-desc">{html.escape(highlight)}</div>
                    <div class="card-actions">
                        {r_badge}
                        {gmaps_btn}
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
