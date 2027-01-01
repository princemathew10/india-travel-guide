"""Page 2: Who Travels Where — Age group vs category & destination heatmaps."""

from __future__ import annotations

import html

import streamlit as st

from src.config_loader import format_inr
from src.data_loader import (
    AGE_GROUP_COLS,
    AGE_GROUP_LABELS,
    ALL_CATEGORIES,
    data_cache_key,
    load_destinations,
    load_official_age_baseline,
)
from src.ui.charts import age_category_heatmap, age_destination_heatmap, official_age_benchmark_chart
from src.ui.styles import (
    google_maps_link_html,
    inject_global_css,
    provenance_badge_html,
    rating_pill_html,
    render_hero,
    timing_note_html,
    tour_plan_link_html,
)

st.set_page_config(page_title="Who Travels Where · India Travel Guide", page_icon="👥", layout="wide")
inject_global_css()


@st.cache_data(ttl=3600)
def _load(cache_key):
    return load_destinations(), load_official_age_baseline()


df, official_age_df = _load(data_cache_key("destinations.csv", "official_age_baseline.csv"))

render_hero(
    "Who Travels Where",
    "Explore travel vibes across generations — Gen Z, Millennials, Gen X, Boomers & Seniors, and Families & Kids — pairing official Ministry of Tourism benchmarks with transparently labeled estimates.",
)

with st.sidebar:
    st.header("👥 Generation Filters")
    selected_age = st.selectbox("Focus Generation", AGE_GROUP_LABELS, index=0)
    sel_cats = st.multiselect("Filter Categories", ALL_CATEGORIES, placeholder="All 14 categories")
    sel_states = st.multiselect("Filter States / UTs", sorted(df["state"].unique().tolist()), placeholder="All 36 States & UTs")
    top_n = st.slider("Destinations in Heatmap", min_value=10, max_value=35, value=20, step=5)

filtered = df.copy()
if sel_cats:
    filtered = filtered[filtered["category"].isin(sel_cats)]
if sel_states:
    filtered = filtered[filtered["state"].isin(sel_states)]

if filtered.empty:
    st.warning("No destinations match the selected filters.")
    st.stop()

# Official vs Estimated transparency banner
st.markdown(
    f"""
    <div class="travel-card gold">
        <h4>📊 Provenance Transparency</h4>
        <div class="travel-desc">
            {provenance_badge_html('official', 'National Benchmark', 'MoT Data Compendium 2025, Table 2.6.2 (Bureau of Immigration)')}
            The Ministry of Tourism publishes official cohort percentages for <b>national Foreign Tourist Arrivals</b> (2001–2024, mapped to Kids / Gen Alpha, Gen Z, Millennials, Gen X, Boomers &amp; Seniors below).
            <br/>
            {provenance_badge_html('estimated', 'Destination & Category Shares', 'Destination-level generation demographics are not published by government agencies.')}
            Because monument-level demographic censuses are not published, the category and destination heatmaps below are <b>triangulated estimates</b>
            combining category travel-purpose profiles with the official 2024 MoT national baseline.
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

# Official benchmark chart
st.plotly_chart(official_age_benchmark_chart(official_age_df), use_container_width=True)

# Two required heatmaps
h1, h2 = st.columns(2)
with h1:
    st.plotly_chart(age_category_heatmap(filtered), use_container_width=True)
with h2:
    st.plotly_chart(age_destination_heatmap(filtered, sort_age_label=selected_age, top_n=top_n), use_container_width=True)

# Highlight top matches for chosen generation
st.subheader(f"Top Places Popular with {selected_age} Travellers")
age_col = AGE_GROUP_COLS[selected_age]
top_age = filtered.sort_values([age_col, "name"], ascending=[False, True]).head(9)
cols = st.columns(3)
for idx, (_, r) in enumerate(top_age.iterrows()):
    with cols[idx % 3]:
        r_pill = rating_pill_html(
            r.get("rating_score"),
            int(r.get("review_count", 0) or 0),
            str(r.get("rating_status", "estimated")),
            str(r.get("rating_source", "")),
        )
        t_strip = timing_note_html(str(r.get("best_time_of_day", "")), str(r.get("least_crowded_time", "")))
        gmaps_btn = google_maps_link_html(str(r["name"]), str(r["state"]))
        plan_btn = tour_plan_link_html(str(r["name"]), label="+ Plan")
        st.markdown(
            f"""
            <div class="travel-card {'accent' if idx % 2 == 0 else ''}">
                <h4>{html.escape(str(r['name']))} <span class="score-pill" style="float:right;">{float(r[age_col]):.1f}%</span></h4>
                <div class="travel-meta">{html.escape(str(r['state']))} · {html.escape(str(r['category']).title())} · {r_pill}</div>
                <div class="travel-desc">{html.escape(str(r['description']))}</div>
                {t_strip}
                <div>
                    {provenance_badge_html(r['age_status'], 'Cohort', str(r['age_source']))}
                    {provenance_badge_html(r['footfall_status'], 'Footfall', str(r['footfall_source']))}
                </div>
                <div class="card-actions">
                    <span class="source-note" style="margin:0;">Mid: <b>{format_inr(r['cost_mid_range'])}/day</b></span>
                    <span class="action-pills">{gmaps_btn}{plan_btn}</span>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

with st.expander("View official MoT historical FTA age-bracket time series (2011–2024)"):
    st.dataframe(official_age_df, use_container_width=True, hide_index=True)
