"""Page 1: Explore — Month bar, visitor heatmap, Monthly Pulse panel, Instagram Trending & Congestion Forecaster."""

from __future__ import annotations

import datetime as dt
import html
import time

import pandas as pd
import streamlit as st
from streamlit_folium import st_folium

from src.congestion import (
    fetch_open_meteo_weather,
    forecast_7day_outlook,
    forecast_hourly_congestion,
)
from src.data_loader import (
    ALL_CATEGORIES,
    MONTHS,
    MONTH_FULL_NAMES,
    OSM_VENUE_CATEGORIES,
    data_cache_key,
    filter_insta_trending,
    format_indian_compact,
    format_visitors,
    get_monthly_footfall_col,
    get_monthly_visitors_col,
    load_destinations,
    load_official_state_tourism,
    load_osm_pois,
)
from src.osm_client import fetch_live_overpass_pois, get_nearby_osm_pois
from src.ui.charts import congestion_hourly_chart
from src.ui.maps import build_explore_map, build_nearby_osm_map
from src.ui.styles import (
    google_maps_link_html,
    google_maps_url,
    inject_global_css,
    instagram_hashtags_html,
    provenance_badge_html,
    rating_pill_html,
    timing_note_html,
    tour_plan_link_html,
)

st.set_page_config(page_title="Explore · India Travel Guide", page_icon="🗺️", layout="wide")
inject_global_css()

MONTH_META: dict[str, dict[str, object]] = {
    "Jan": {"season": "PEAK", "cls": "season-peak", "weather": "12–28°C · Crisp Winter & Coastal Sun", "anchors": ["Makar Sankranti / Pongal", "Republic Day", "Rann Utsav", "Jaipur Lit Fest"]},
    "Feb": {"season": "PEAK", "cls": "season-peak", "weather": "15–30°C · Pleasant & Golden", "anchors": ["Jaisalmer Desert Fest", "Taj Mahotsav", "Goa Carnival", "Khajuraho Dance Fest"]},
    "Mar": {"season": "SHOULDER", "cls": "season-shoulder", "weather": "20–34°C · Warm & Festive", "anchors": ["Holi / Barsana", "Int'l Yoga Festival", "Spring Blossoms (Kashmir)"]},
    "Apr": {"season": "SHOULDER", "cls": "season-shoulder", "weather": "22–38°C · Hills & Coast Escapes", "anchors": ["Bihu", "Baisakhi", "Tulip Festival", "Himalayan Springs"]},
    "May": {"season": "SHOULDER", "cls": "season-shoulder", "weather": "16–40°C · Peak Himalayas & Ladakh", "anchors": ["Summer Hill Season", "Spiti & Ladakh Open", "Darjeeling & Sikkim"]},
    "Jun": {"season": "MONSOON", "cls": "season-monsoon", "weather": "20–33°C · First Rains & High Passes", "anchors": ["Hemis Festival (Ladakh)", "Valley of Flowers Opens", "Rath Yatra"]},
    "Jul": {"season": "MONSOON", "cls": "season-monsoon", "weather": "22–31°C · Lush Ghats & Waterfalls", "anchors": ["Meghalaya Waterfalls", "Western Ghats Mist", "Ladakh High Season"]},
    "Aug": {"season": "MONSOON", "cls": "season-monsoon", "weather": "22–31°C · Emerald Backwaters", "anchors": ["Nehru Trophy Boat Race", "Independence Day Weekend", "Onam Prep"]},
    "Sep": {"season": "SHOULDER", "cls": "season-shoulder", "weather": "20–31°C · Post-Monsoon Glow", "anchors": ["Ziro Music Festival", "Onam", "Ganesh Chaturthi"]},
    "Oct": {"season": "SHOULDER", "cls": "season-shoulder", "weather": "18–31°C · Festival Kickoff", "anchors": ["Durga Puja", "Dussehra / Mysuru", "Bastar Dussehra", "Wildlife Parks Open"]},
    "Nov": {"season": "PEAK", "cls": "season-peak", "weather": "14–29°C · Ideal Pan-India Weather", "anchors": ["Diwali", "Pushkar Fair", "Dev Deepawali", "Goa Season Kickoff"]},
    "Dec": {"season": "PEAK", "cls": "season-peak", "weather": "10–27°C · Festive Peak Season", "anchors": ["Hornbill Festival", "Sunburn / Goa Peak", "Christmas & NYE", "Snowfalls in North"]},
}


@st.cache_data(ttl=3600)
def _load(cache_key):
    return load_destinations(), load_osm_pois(), load_official_state_tourism()


df, osm_df, state_stats_df = _load(
    data_cache_key("destinations.csv", "osm_pois.csv", "official_state_tourism_2025.csv")
)

# Session state for month bar + Tour Plan queue
if "explore_month" not in st.session_state:
    st.session_state["explore_month"] = "Nov"
if "play_year" not in st.session_state:
    st.session_state["play_year"] = False
if "trip_plan_picks" not in st.session_state:
    st.session_state["trip_plan_picks"] = []

# Sidebar filters
with st.sidebar:
    st.header("🗺️ Explore Filters")
    all_states = sorted(df["state"].unique().tolist())
    sel_states = st.multiselect("States / UTs", all_states, placeholder="All 36 States & UTs")
    sel_cats = st.multiselect("Categories", ALL_CATEGORIES, placeholder="All 14 categories")
    prov_filter = st.radio("Footfall Provenance", ["All", "Official only", "Estimated only"], index=0)
    show_heatmap = st.toggle("Show Visitor HeatMap", value=True)
    show_markers = st.toggle(
        "Show Place Markers",
        value=False,
        help="Keep unchecked for the clean heatmap view; toggle on (or use the map layer menu) to inspect individual pins.",
    )
    if st.session_state["trip_plan_picks"]:
        st.divider()
        st.markdown(f"**✈️ Queued for Tour Plan ({len(st.session_state['trip_plan_picks'])})**")
        for p in st.session_state["trip_plan_picks"][:6]:
            st.caption(f"• {p}")
        st.page_link("pages/5_Trip_Planner.py", label="Open Trip Planner →", icon="🧳")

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

# ───────────────────────── TOP HORIZONTAL MONTH BAR (NO KPI CARDS!) ─────────────────────────
month_totals = {
    m: float(filtered[get_monthly_visitors_col(m)].sum()) if (not filtered.empty and get_monthly_visitors_col(m) in filtered.columns) else 0.0
    for m in MONTHS
}
selected_month = st.session_state["explore_month"]

with st.container(key="month_bar"):
    bar_cols = st.columns([1.45] + [1.0] * 12)
    with bar_cols[0]:
        with st.container(key="play_btn"):
            btn_lbl = "⏸ Stop" if st.session_state["play_year"] else "▶ Play Year"
            if st.button(btn_lbl, key="toggle_play_year", use_container_width=True):
                st.session_state["play_year"] = not st.session_state["play_year"]
                st.rerun()
    for idx, m in enumerate(MONTHS):
        with bar_cols[idx + 1]:
            is_active = m == selected_month
            tile_lbl = f"{m}\n{format_indian_compact(month_totals[m])}"
            if st.button(
                tile_lbl,
                key=f"month_tile_{m}",
                type="primary" if is_active else "secondary",
                use_container_width=True,
            ):
                st.session_state["explore_month"] = m
                st.session_state["play_year"] = False
                st.rerun()

selected_month = st.session_state["explore_month"]
ff_col = get_monthly_footfall_col(selected_month)
vis_col = get_monthly_visitors_col(selected_month)
has_vis = vis_col in filtered.columns

if filtered.empty:
    st.warning("No places match the current filters. Try clearing a State/UT or Category filter.")
    st.stop()

# ───────────────────────── MAIN 2-COL SPLIT: MAP (LEFT) + PULSE PANEL (RIGHT) ─────────────────────────
map_col, pulse_col = st.columns([1.72, 1.0], gap="medium")

def _compact_html(snippet: str) -> str:
    """Strip line indentation so CommonMark never wraps HTML blocks inside <pre><code>."""
    return "".join(line.strip() for line in snippet.splitlines())


with map_col:
    fmap = build_explore_map(
        filtered,
        selected_month,
        show_heatmap=show_heatmap,
        use_cluster=True,
        show_markers=show_markers,
    )
    st_folium(
        fmap,
        height=585,
        width=None,
        use_container_width=True,
        returned_objects=[],
        key=f"explore_main_map_{selected_month}",
    )
    st.caption(
        "Heat intensity reflects monthly visitor volume only (teal → emerald → amber → crimson). "
        "Default layer: OpenStreetMap streets + official 36 State/UT India boundaries (incl. J&K & Ladakh); toggle 'Places (Clustered)' inside the layer control for pins."
    )

with pulse_col:
    meta = MONTH_META[selected_month]
    region_label = sel_states[0] if len(sel_states) == 1 else (f"{len(sel_states)} States/UTs" if sel_states else "India")
    full_month = MONTH_FULL_NAMES[selected_month]
    month_vis_sum = month_totals[selected_month]

    # Official 2025 MoT Domestic & Foreign totals scoped to selected state(s)
    st_scope = state_stats_df[state_stats_df["state"].isin(sel_states)] if sel_states else state_stats_df
    dom_2025 = float(st_scope["dtv_2025"].sum()) if not st_scope.empty else 0.0
    forn_2025 = float(st_scope["ftv_2025"].sum()) if not st_scope.empty else 0.0
    official_n = int((filtered["footfall_status"] == "official").sum())
    tri_n = int((filtered["rating_status"] == "triangulated").sum()) if "rating_status" in filtered.columns else 0

    anchors_html = "".join(f'<span class="fest-chip">{html.escape(str(a))}</span>' for a in meta["anchors"])

    # Top Favorite Spots for the selected month (with XX/100 heat bar, timing & tour-plan link)
    sort_col = vis_col if has_vis else ff_col
    top_spots = filtered.sort_values([sort_col, "rating_score", "name"], ascending=[False, False, True]).head(5)
    max_spot_vis = max(1.0, float(top_spots[sort_col].max()))

    spots_html_parts = []
    for _, sr in top_spots.iterrows():
        s_name = str(sr["name"])
        s_state = str(sr["state"])
        s_cat = str(sr["category"]).title()
        s_vis = float(sr[sort_col])
        heat_score = int(max(32, min(100, round(38 + 62 * ((s_vis / max_spot_vis) ** 0.52)))))
        r_val = sr.get("rating_score")
        r_txt = f" · ⭐ {float(r_val):.1f}" if pd.notna(r_val) else ""
        bt_short = str(sr.get("best_time_of_day", "")).split("(")[0].strip()
        qt_short = str(sr.get("least_crowded_time", "")).strip()
        maps_a = google_maps_link_html(s_name, s_state, label="Maps ↗")
        plan_a = tour_plan_link_html(s_name, label="+ Plan")
        spots_html_parts.append(
            _compact_html(
                f"""
                <div class="spot-row">
                    <div class="spot-row-top">
                        <span class="spot-name">{html.escape(s_name)}</span>
                        <span class="spot-score">{heat_score}/100</span>
                    </div>
                    <div class="spot-meta">{html.escape(s_state)} · {html.escape(s_cat)}{r_txt} · ~{format_indian_compact(s_vis)}/mo</div>
                    <div class="heat-bar-track"><div class="heat-bar-fill" style="width:{heat_score}%;"></div></div>
                    <div class="spot-meta" style="color:#4C1D95;margin-bottom:0.22rem;">⏰ {html.escape(bt_short)} · 🤫 {html.escape(qt_short)}</div>
                    <div class="spot-actions">{maps_a}{plan_a}</div>
                </div>
                """
            )
        )

    pulse_html = _compact_html(
        f"""
        <div class="pulse-panel">
            <span class="season-pill {meta['cls']}">{meta['season']}</span>
            <div class="pulse-title">{html.escape(full_month)} in {html.escape(region_label)}</div>
            <div class="pulse-weather">🌤️ {html.escape(str(meta['weather']))}</div>
            <div class="pulse-stats">
                <div>
                    <div class="pulse-stat-val">{format_indian_compact(month_vis_sum)}</div>
                    <div class="pulse-stat-lbl">{selected_month} Visits</div>
                </div>
                <div>
                    <div class="pulse-stat-val">{format_indian_compact(dom_2025)}</div>
                    <div class="pulse-stat-lbl">Domestic (2025)</div>
                </div>
                <div>
                    <div class="pulse-stat-val">{format_indian_compact(forn_2025)}</div>
                    <div class="pulse-stat-lbl">Foreign (2025)</div>
                </div>
            </div>
            <div class="pulse-subhdr">Festivals &amp; Anchors</div>
            <div>{anchors_html}</div>
            <div class="pulse-subhdr">Data Provenance</div>
            <div style="margin-bottom:0.25rem;">
                {provenance_badge_html("official", f"{official_n} Footfall", "ASI FY 2024-25 & Shrine Board verified")}
                {provenance_badge_html("triangulated", f"{tri_n} Reviews", "Google Maps, MakeMyTrip, 50 Best & travel guides")}
                {provenance_badge_html("estimated", f"{len(filtered) - official_n} Monthly", "MoT 2025 state baseline + IMD seasonality")}
            </div>
            <div class="pulse-subhdr">Top Favorite Spots ({len(filtered):,} shown)</div>
            {''.join(spots_html_parts)}
        </div>
        """
    )
    st.markdown(pulse_html, unsafe_allow_html=True)

# ───────────────────────── SECTION 2: MOST TRENDING ON INSTAGRAM ─────────────────────────
total_insta = int(df["is_insta_trending"].sum()) if "is_insta_trending" in df.columns else 0
has_ig_filters = bool(sel_states or sel_cats)
insta_pool = filter_insta_trending(
    df,
    states=sel_states or None,
    categories=sel_cats or None,
    sort_col=vis_col if has_vis else None,
)
matched_insta = len(insta_pool)

filter_parts: list[str] = []
if sel_states:
    shown_st = ", ".join(sel_states[:3]) + (f" +{len(sel_states) - 3} more" if len(sel_states) > 3 else "")
    filter_parts.append(f"State: {shown_st}")
if sel_cats:
    cat_titles = [c.title() for c in sel_cats]
    shown_cat = ", ".join(cat_titles[:3]) + (f" +{len(cat_titles) - 3} more" if len(cat_titles) > 3 else "")
    filter_parts.append(f"Category: {shown_cat}")
filter_summary = " · ".join(filter_parts)

pill_text = f"{matched_insta} of {total_insta} Matching Filters" if has_ig_filters else f"{total_insta} Reel-Worthy Picks"
st.markdown(
    f'<div class="section-kicker">📸 Most Trending on Instagram <span class="section-pill-tag">{html.escape(pill_text)}</span></div>',
    unsafe_allow_html=True,
)

override_all = False
active_pool = insta_pool
if matched_insta == 0:
    st.info(
        f"No Instagram-trending spots match the active filters ({filter_summary}). "
        f"Clear a sidebar State/UT or Category filter to see matching spots, or check below to browse all {total_insta} India spots."
    )
    override_all = st.checkbox(
        f"Browse all {total_insta} India Instagram spots (ignoring State/Category filter)",
        value=False,
        key="ig_override_filters_when_empty",
    )
    if override_all:
        active_pool = filter_insta_trending(df, sort_col=vis_col if has_vis else None)

insta_df = active_pool
if not insta_df.empty:
    pool_n = len(insta_df)
    ig_hdr_l, ig_hdr_r = st.columns([1.85, 1.35])
    with ig_hdr_l:
        if has_ig_filters and not override_all:
            st.caption(
                f"Filtered by **{filter_summary}** ({pool_n} spot{'s' if pool_n != 1 else ''}). "
                "Click any **#hashtag** to browse live Instagram posts/reels, or **✈️ Add to Tour Plan** to route it in Trip Planner."
            )
        else:
            st.caption(
                "Curated viral photo & reel spots across India — zero fabricated post counts. "
                "Use sidebar **States / UTs** & **Categories** filters to narrow this list, click any **#hashtag** to browse live Instagram posts/reels, "
                "or **✈️ Add to Tour Plan** to route it in Trip Planner."
            )
    with ig_hdr_r:
        if pool_n <= 9:
            match_word = "matching " if (has_ig_filters and not override_all) else ""
            st.caption(f"Showing all **{pool_n}** {match_word}spot{'s' if pool_n != 1 else ''}")
        else:
            if pool_n > 24:
                limit_opts = ["top_9", "top_24", "all"]
                limit_labels = {"top_9": "Show top 9", "top_24": "Show top 24", "all": f"Show all ({pool_n})"}
            else:
                limit_opts = ["top_9", "all"]
                limit_labels = {"top_9": "Show top 9", "all": f"Show all ({pool_n})"}
            default_idx = 1 if (has_ig_filters and not override_all) else 0
            limit_key = f"ig_limit_{'override' if override_all else ('filtered' if has_ig_filters else 'all')}_{len(limit_opts)}"
            ig_limit = st.radio(
                "Instagram Trending display limit",
                limit_opts,
                index=default_idx,
                format_func=lambda opt: limit_labels[opt],
                horizontal=True,
                label_visibility="collapsed",
                key=limit_key,
            )
            if ig_limit == "top_9":
                insta_df = insta_df.head(9)
            elif ig_limit == "top_24":
                insta_df = insta_df.head(24)

    if st.session_state["trip_plan_picks"]:
        queued_str = ", ".join(st.session_state["trip_plan_picks"][:5])
        more = f" +{len(st.session_state['trip_plan_picks']) - 5} more" if len(st.session_state["trip_plan_picks"]) > 5 else ""
        st.success(f"✈️ Queued for your Tour Plan: **{queued_str}{more}** — open **Trip Planner** in the sidebar to route them.")

    ig_cols = st.columns(3)
    for i, (_, ir) in enumerate(insta_df.iterrows()):
        with ig_cols[i % 3]:
            i_name = str(ir["name"])
            i_state = str(ir["state"])
            i_hook = str(ir.get("insta_vibe_hook", "") or ir["description"])
            i_spot = str(ir.get("insta_reel_spot", "") or "Golden-hour viewpoint")
            r_pill = rating_pill_html(
                ir.get("rating_score"),
                int(ir.get("review_count", 0) or 0),
                str(ir.get("rating_status", "estimated")),
                str(ir.get("rating_source", "")),
            )
            hashtags_html = instagram_hashtags_html(i_name, i_state)
            t_strip = timing_note_html(str(ir.get("best_time_of_day", "")), str(ir.get("least_crowded_time", "")))
            gmaps_a = google_maps_link_html(i_name, i_state, label="Maps ↗")
            card_html = _compact_html(
                f"""
                <div class="insta-card">
                    <span class="insta-badge">#InstaTrending</span> {r_pill}
                    <div class="insta-title">{html.escape(i_name)}</div>
                    <div class="travel-meta" style="margin-bottom:0.2rem;">{html.escape(i_state)} · {html.escape(str(ir['category']).title())}</div>
                    <div class="insta-hook">{html.escape(i_hook)}</div>
                    <div class="insta-spot">🎬 Reel spot: {html.escape(i_spot)}</div>
                    {hashtags_html}
                    {t_strip}
                    <div class="card-actions" style="margin-top:0.35rem;padding-top:0.38rem;">
                        {gmaps_a}
                    </div>
                </div>
                """
            )
            st.markdown(card_html, unsafe_allow_html=True)
            already = i_name in st.session_state["trip_plan_picks"]
            b1, b2 = st.columns([1.35, 1.0])
            with b1:
                if st.button(
                    "✈️ Add to Tour Plan",
                    key=f"ig_go_{ir['id']}",
                    type="primary",
                    use_container_width=True,
                ):
                    if i_name not in st.session_state["trip_plan_picks"]:
                        st.session_state["trip_plan_picks"].append(i_name)
                    st.session_state["_added_banner"] = i_name
                    st.switch_page("pages/5_Trip_Planner.py")
            with b2:
                if st.button(
                    "✓ Queued" if already else "➕ Queue",
                    key=f"ig_q_{ir['id']}",
                    disabled=already,
                    use_container_width=True,
                ):
                    st.session_state["trip_plan_picks"].append(i_name)
                    st.rerun()

st.divider()

# ───────────────────────── SECTION 3: PREDICTIVE CONGESTION FORECASTER ─────────────────────────
st.markdown(
    '<div class="section-kicker">🔮 Predictive Congestion Forecaster <span class="section-pill-tag">Today &amp; Future Dates</span></div>',
    unsafe_allow_html=True,
)
st.caption(
    "Honest note: real-time cellular crowd telemetry requires paid/restricted APIs. This free **Modeled Forecast** combines "
    "monthly seasonality, category hourly curves, weekends, Indian public holidays, and optional zero-key Open-Meteo weather (next 14 days)."
)

fc_choices = sorted(filtered[filtered["record_type"] == "destination"]["name"].unique().tolist()) or sorted(filtered["name"].unique().tolist())
fc_default = 0
for pref in ("Taj Mahal", "Hawa Mahal & Pink City, Jaipur", "Varanasi Ghats", "Amber Fort, Jaipur"):
    if pref in fc_choices:
        fc_default = fc_choices.index(pref)
        break

today_ist = dt.date.today()
fc1, fc2, fc3 = st.columns([1.8, 1.0, 1.0])
with fc1:
    fc_place_name = st.selectbox("Location to forecast", fc_choices, index=fc_default, key="fc_place_select")
with fc2:
    fc_date = st.date_input(
        "Target date",
        value=today_ist,
        min_value=today_ist,
        max_value=today_ist + dt.timedelta(days=365),
        key="fc_date_input",
    )
with fc3:
    use_live_wx = st.toggle(
        "Include live Open-Meteo weather",
        value=False,
        help="Optional free weather lookup for dates within 14 days (silently skips if offline or beyond 14 days).",
    )

fc_row = filtered[filtered["name"] == fc_place_name].iloc[0]
wx_data = None
if use_live_wx and (fc_date - today_ist).days <= 14:
    with st.spinner("Fetching free Open-Meteo forecast..."):
        wx_data = fetch_open_meteo_weather(float(fc_row["latitude"]), float(fc_row["longitude"]), fc_date)

forecast = forecast_hourly_congestion(fc_row, fc_date, weather_info=wx_data)
outlook = forecast_7day_outlook(fc_row, fc_date)

st.markdown(
    _compact_html(
        f"""
        <div style="display:flex;flex-wrap:wrap;gap:0.55rem;align-items:center;margin:0.35rem 0 0.5rem 0;">
            <span class="prov-badge" style="background:{forecast['status_color']}22;color:{forecast['status_color']};border:1px solid {forecast['status_color']};font-size:0.78rem;padding:0.2rem 0.68rem;">
                {forecast['status_label']} · Index {forecast['day_congestion_index']}/100
            </span>
            <span class="prov-badge prov-modeled">{html.escape(forecast['provenance'])}</span>
            <span class="tag-chip">Peak: <b>{forecast['peak_hour_label']}</b> ({forecast['peak_score']}/100)</span>
            <span class="tag-chip">Quietest: <b>{forecast['quietest_hour_label']}</b> ({forecast['quietest_score']}/100)</span>
            {google_maps_link_html(str(fc_row['name']), str(fc_row['state']), label='Check Live Busyness on Google Maps ↗')}
        </div>
        """
    ),
    unsafe_allow_html=True,
)
st.plotly_chart(
    congestion_hourly_chart(forecast, str(fc_row["name"]), fc_date.strftime("%a %d %b %Y")),
    use_container_width=True,
)

outlook_tiles = "".join(
    _compact_html(
        f"""
        <div class="outlook-day">
            <div class="outlook-day-name">{html.escape(d['day_short'])}</div>
            <div class="outlook-day-date">{html.escape(d['date_short'])}</div>
            <div class="outlook-score" style="color:{d['color']};">{d['score']}</div>
            <div class="outlook-lbl" style="color:{d['color']};">{html.escape(d['status'])}</div>
        </div>
        """
    )
    for d in outlook
)
st.markdown(f'<div class="outlook-strip">{outlook_tiles}</div>', unsafe_allow_html=True)
st.caption("Forecast drivers: " + " · ".join(forecast["factors"]))

st.divider()

# ───────────────────────── SECTION 4: NEARBY RESTAURANTS, HOTELS & NIGHTLIFE ─────────────────────────
st.markdown(
    '<div class="section-kicker">🍽️ Top-Rated Nearby Restaurants, Hotels &amp; Nightlife <span class="section-pill-tag">Active Venues Only</span></div>',
    unsafe_allow_html=True,
)
dest_choices = fc_choices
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
    "Ordered by verified open-source review scores (Google Maps, MakeMyTrip, Booking.com, Asia's 50 Best, 30 Best Bars India & guides). "
    "Permanently closed/sealed venues flagged during audit have been removed."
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
        st_folium(
            build_nearby_osm_map(anchor_row, nearby_df),
            height=400,
            width=None,
            use_container_width=True,
            returned_objects=[],
            key="explore_nearby_map",
        )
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

    st.markdown("#### Best-Rated Picks Nearby")
    cat_default_times = {
        "restaurants": ("12:30–1:30 PM or 7:00–8:15 PM", "3:00–6:00 PM / 12 PM early"),
        "hotels": ("Check-in 2–4 PM; pool 7–9:30 AM", "Sun–Wed stays"),
        "pubs": ("6:30–9:30 PM sunset & happy hour", "5:30–7:30 PM Mon–Thu"),
        "clubs": ("10:30 PM–1:30 AM peak DJ sets", "9:00–10:30 PM / Thu nights"),
    }
    vc = st.columns(3)
    for i, (_, vr) in enumerate(nearby_df.head(6).iterrows()):
        with vc[i % 3]:
            v_state = str(vr.get("state") or anchor_row["state"])
            v_cat_raw = str(vr["category"]).lower()
            v_cat = v_cat_raw.title()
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
            bt, qt = cat_default_times.get(v_cat_raw, ("12–2 PM & 7–9 PM", "Midweek afternoons"))
            t_strip = timing_note_html(bt, qt)
            gmaps_btn = google_maps_link_html(str(vr["name"]), v_state)
            st.markdown(
                f"""
                <div class="travel-card {'gold' if str(vr.get('rating_status')) == 'triangulated' else ''}">
                    <h4>{html.escape(str(vr['name']))}</h4>
                    <div class="travel-meta">{r_pill} · {html.escape(v_cat)} · {vr['distance_km']:.1f} km away</div>
                    <div class="travel-desc">{html.escape(highlight)}</div>
                    {t_strip}
                    <div class="card-actions">
                        {r_badge}
                        {gmaps_btn}
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

# Play Year autoplay step (runs ONLY when user explicitly clicked Play Year; auto-stops at Dec)
if st.session_state["play_year"]:
    cur_idx = MONTHS.index(st.session_state["explore_month"])
    if cur_idx < len(MONTHS) - 1:
        time.sleep(1.3)
        st.session_state["explore_month"] = MONTHS[cur_idx + 1]
        st.rerun()
    else:
        st.session_state["play_year"] = False
