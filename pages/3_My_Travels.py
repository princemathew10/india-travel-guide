"""Page 3: My Travels — Visited tracker (multi-select + CSV save/upload) & 5 recommendations."""

from __future__ import annotations

import html

import streamlit as st
from streamlit_folium import st_folium

from src.config_loader import format_inr
from src.data_loader import MONTHS, load_destinations
from src.recommender import (
    export_visited_csv,
    get_upcoming_month,
    parse_visited_csv,
    recommend_destinations,
)
from src.ui.maps import build_my_travels_map
from src.ui.styles import (
    google_maps_link_html,
    inject_global_css,
    provenance_badge_html,
    render_hero,
    tag_chips_html,
    timing_note_html,
    tour_plan_link_html,
)

st.set_page_config(page_title="My Travels · India Travel Guide", page_icon="🎒", layout="wide")
inject_global_css()


@st.cache_data(ttl=3600)
def _load():
    return load_destinations()


df = _load()
all_names = sorted(df["name"].unique().tolist())

if "visited_places" not in st.session_state:
    st.session_state["visited_places"] = []

render_hero(
    "My Travels & Next-Month Picks",
    "Log places you have already visited (or import a saved CSV) to unlock 5 personalized, unvisited recommendations tailored to next month's season, weather & crowd levels.",
)

# Top controls: upload CSV, upcoming month, download CSV
ctrl1, ctrl2, ctrl3 = st.columns([1.6, 1.0, 1.0])
with ctrl1:
    uploaded = st.file_uploader("Upload previously saved visited-places CSV", type=["csv"], key="visited_upload")
    if uploaded is not None:
        token = f"{uploaded.name}:{uploaded.size}"
        if st.session_state.get("_last_upload_token") != token:
            matched, unknown = parse_visited_csv(uploaded.getvalue(), df)
            st.session_state["visited_places"] = sorted(set(st.session_state["visited_places"]).union(matched))
            st.session_state["_last_upload_token"] = token
            if matched:
                st.success(f"Imported {len(matched)} visited place(s) from CSV.")
            if unknown:
                st.warning(f"Skipped {len(unknown)} unrecognized name(s): {', '.join(unknown[:5])}")

with ctrl2:
    default_next = get_upcoming_month()
    target_month = st.selectbox(
        "Upcoming travel month",
        MONTHS,
        index=MONTHS.index(default_next),
        help="Automatically defaults to next calendar month.",
    )

with ctrl3:
    include_venues = st.checkbox("Include dining & nightlife", value=False)
    csv_data = export_visited_csv(st.session_state["visited_places"], df)
    st.download_button(
        "💾 Save Visited as CSV",
        data=csv_data,
        file_name="my_india_travels.csv",
        mime="text/csv",
        disabled=len(st.session_state["visited_places"]) == 0,
        use_container_width=True,
    )

# Searchable multi-select
selected_visited = st.multiselect(
    "Places you have already visited (search by name)",
    options=all_names,
    default=[v for v in st.session_state["visited_places"] if v in all_names],
    placeholder="Search e.g. Taj Mahal, Hampi, Munnar, Baga & Calangute Beach...",
)
st.session_state["visited_places"] = selected_visited

visited_df = df[df["name"].isin(selected_visited)]
visited_states = visited_df["state"].nunique() if not visited_df.empty else 0

st.markdown(
    f"""
    <div class="kpi-grid">
        <div class="kpi-card">
            <div class="kpi-label">Visited Places</div>
            <div class="kpi-value">{len(selected_visited)}</div>
            <div class="kpi-sub">Saved in session · export CSV to keep</div>
        </div>
        <div class="kpi-card teal">
            <div class="kpi-label">States / UTs Explored</div>
            <div class="kpi-value">{visited_states} / 36</div>
            <div class="kpi-sub">{36 - visited_states} left to discover</div>
        </div>
        <div class="kpi-card gold">
            <div class="kpi-label">Target Month</div>
            <div class="kpi-value">{target_month}</div>
            <div class="kpi-sub">Season + crowd + similarity engine</div>
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

# Generate 5 unvisited recommendations
recs = recommend_destinations(df, selected_visited, target_month=target_month, top_n=5, include_venues=include_venues)
timing_lookup = df.drop_duplicates("name").set_index("name")[["best_time_of_day", "least_crowded_time"]].to_dict("index")

st.subheader(f"✨ 5 Recommended Unvisited Places for {target_month}")
if recs and recs[0]["cold_start"]:
    st.info("Add 2–3 places you loved above to personalize similarity matching! Showing top seasonal & iconic discovery picks for now.")

left_col, right_col = st.columns([1.3, 1.0])
with left_col:
    for idx, rec in enumerate(recs, start=1):
        badges = (
            provenance_badge_html(rec["footfall_status"], "Footfall", rec["footfall_source"])
            + provenance_badge_html(rec["cost_status"], "Cost", rec["cost_source"])
        )
        tm = timing_lookup.get(rec["name"], {})
        t_strip = timing_note_html(str(tm.get("best_time_of_day", "")), str(tm.get("least_crowded_time", "")))
        gmaps_btn = google_maps_link_html(rec["name"], rec["state"])
        plan_btn = tour_plan_link_html(rec["name"], label="+ Plan")
        st.markdown(
            f"""
            <div class="travel-card {'accent' if idx == 1 else ''}">
                <h4>#{idx} {html.escape(rec['name'])} <span class="score-pill" style="float:right;">{rec['score']}% match</span></h4>
                <div class="travel-meta">
                    {html.escape(rec['state'])} · {html.escape(rec['category'].title())} · {target_month} Footfall: <b>{rec['month_footfall']}/5</b> ({html.escape(rec['crowd_level'])}) · Mid-range: <b>{format_inr(rec['cost_mid_range'])}/day</b>
                </div>
                <div class="travel-desc"><b>Why we picked it:</b> {html.escape(rec['explanation'].replace('**', ''))}</div>
                {t_strip}
                <div>{badges}</div>
                <div style="margin-top:0.3rem;">{tag_chips_html(rec['tags'], 6)}</div>
                <div class="card-actions">
                    <span class="source-note" style="margin:0;">Season: {int(rec['season_score'])}% · Crowd: {int(rec['crowd_score'])}% · Sim: {int(rec['similarity_score'])}%</span>
                    <span class="action-pills">{gmaps_btn}{plan_btn}</span>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

with right_col:
    st.markdown("#### Visited (Slate) vs Recommended (Orange)")
    m = build_my_travels_map(visited_df, recs)
    st_folium(m, height=540, width=None, use_container_width=True, returned_objects=[])
    st.caption("Default view: OpenStreetMap streets + official India boundaries. Click any orange pin to inspect score, provenance & Google Maps link.")
