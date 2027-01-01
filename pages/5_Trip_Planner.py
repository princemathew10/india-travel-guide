"""Page 5: Trip Planner — Realistic India routing, return legs, hotel base nights, seasonal alerts & cost splits."""

from __future__ import annotations

import html

import pandas as pd
import streamlit as st
from streamlit_folium import st_folium

from src.config_loader import LUXURY_LEVELS, format_inr, load_cost_config
from src.data_loader import MONTHS, data_cache_key, load_destinations, load_osm_pois
from src.trip_planner import START_CITIES, build_itinerary
from src.ui.charts import trip_cost_breakdown_chart
from src.ui.maps import build_trip_route_map
from src.ui.styles import (
    compact_html,
    google_maps_link_html,
    inject_global_css,
    provenance_badge_html,
    render_hero,
    timing_note_html,
)

st.set_page_config(page_title="Trip Planner · India Travel Guide", page_icon="🧳", layout="wide")
inject_global_css()


@st.cache_data(ttl=3600)
def _load(cache_key):
    return load_destinations(), load_osm_pois(), load_cost_config()


df, osm_df, cfg = _load(data_cache_key("destinations.csv", "osm_pois.csv", include_cost_config=True))

render_hero(
    "Trip Planner & Realistic Cost Estimator",
    "Terrain-aware India routing (no impossible trains to islands or Ladakh!), road circuity & driver tolls, round-trip return legs, hotel base-night plans, seasonal & altitude alerts, distinct day-wise itineraries, and editable INR cost splits.",
)

dest_options = sorted(df[df["record_type"] == "destination"]["name"].unique().tolist())
default_picks = [p for p in ["Amber Fort, Jaipur", "Udaipur Lake Pichola & City Palace", "Mehrangarh Fort, Jodhpur"] if p in dest_options]

# Seed or merge session queue + deep links from Explore / Instagram Trending / Reel Point
if "trip_plan_picks" not in st.session_state or not st.session_state["trip_plan_picks"]:
    st.session_state["trip_plan_picks"] = list(default_picks)

incoming_raw = st.query_params.get_all("add")
if incoming_raw:
    added_names: list[str] = []
    current_picks = list(st.session_state["trip_plan_picks"])
    for nm in incoming_raw:
        clean_nm = str(nm).strip()
        if clean_nm in dest_options and clean_nm not in current_picks:
            current_picks.append(clean_nm)
            added_names.append(clean_nm)
    st.session_state["trip_plan_picks"] = current_picks
    if added_names:
        st.session_state["_added_banner"] = ", ".join(added_names)
    st.query_params.pop("add", None)

st.session_state["trip_plan_picks"] = [p for p in st.session_state["trip_plan_picks"] if p in dest_options]

if st.session_state.get("_added_banner"):
    st.success(f"✈️ Added **{st.session_state.pop('_added_banner')}** to your Tour Plan below!")

TRANSPORT_PREF_MAP = {
    "Smart Practical (Auto)": "auto",
    "Prefer Train & Road": "train_road",
    "Prefer Flights": "flight",
}

with st.sidebar:
    st.header("🧳 Trip Settings")
    start_city = st.selectbox("Start City", list(START_CITIES.keys()), index=0)
    picked_places = st.multiselect(
        "Places to Visit",
        options=dest_options,
        key="trip_plan_picks",
        placeholder="Search & pick 1 or more places...",
    )
    trip_type = st.radio(
        "Trip Type",
        options=["Round-trip (return to start)", "One-way"],
        index=0,
    )
    pref_label = st.selectbox(
        "Transport Preference",
        options=list(TRANSPORT_PREF_MAP.keys()),
        index=0,
    )
    travel_month = st.selectbox("Travel Month", MONTHS, index=10)
    num_days = st.slider("Number of Days", min_value=1, max_value=30, value=6)
    num_travellers = st.number_input("Number of Travellers", min_value=1, max_value=20, value=2, step=1)
    luxury_level = st.selectbox("Luxury Level", LUXURY_LEVELS, index=1)
    if st.button("🔄 Reset to Sample Circuit", use_container_width=True):
        st.session_state["trip_plan_picks"] = list(default_picks)
        st.rerun()

if not picked_places:
    st.info("Select one or more destinations in the sidebar to build your optimized route, itinerary, and cost breakdown.")
    st.stop()

return_to_start = trip_type.startswith("Round-trip")
transport_pref = TRANSPORT_PREF_MAP[pref_label]

selected_df = df[df["name"].isin(picked_places)].drop_duplicates(subset=["name"]).copy()
plan = build_itinerary(
    start_city=start_city,
    selected_df=selected_df,
    month=travel_month,
    num_days=int(num_days),
    num_travellers=int(num_travellers),
    luxury_level=luxury_level,
    config=cfg,
    osm_df=osm_df,
    destinations_df=df,
    return_to_start=return_to_start,
    transport_pref=transport_pref,
)

pacing = plan["pacing"]
cb = plan["cost_breakdown"]

# Prominent pacing warning when overpacked
if pacing["is_overpacked"]:
    st.error(f"⚠️ {pacing['warning_message'].replace('**', '')}")
elif pacing["severity"] == "tight":
    st.warning(f"⏱️ {pacing['warning_message']}")
else:
    st.success(f"✅ {pacing['warning_message']}")

# Seasonal, pass-closure, monsoon safari & high-altitude acclimatization advisories
if plan.get("season_warnings"):
    with st.expander(f"🌦️ Seasonal, Weather & Altitude Advisories for {travel_month} ({len(plan['season_warnings'])})", expanded=True):
        for w in plan["season_warnings"]:
            st.markdown(f"- {w}")

# Summary KPIs
st.markdown(
    compact_html(
        f"""
        <div class="kpi-grid">
            <div class="kpi-card">
                <div class="kpi-label">Total Trip Cost Range</div>
                <div class="kpi-value">{format_inr(cb['total_min'])} – {format_inr(cb['total_max'])}</div>
                <div class="kpi-sub">{provenance_badge_html(cb['cost_status'], 'Cost', cb['cost_source'])}</div>
            </div>
            <div class="kpi-card teal">
                <div class="kpi-label">Per Person Range</div>
                <div class="kpi-value">{format_inr(cb['per_person_min'])} – {format_inr(cb['per_person_max'])}</div>
                <div class="kpi-sub">{int(num_travellers)} traveller(s) · {luxury_level}</div>
            </div>
            <div class="kpi-card gold">
                <div class="kpi-label">{'Round-Trip' if return_to_start else 'One-Way'} Distance</div>
                <div class="kpi-value">{pacing['total_distance_km']:,.0f} km</div>
                <div class="kpi-sub">{len(plan['ordered_places'])} stops from {html.escape(start_city)}</div>
            </div>
            <div class="kpi-card indigo">
                <div class="kpi-label">Recommended Min Days</div>
                <div class="kpi-value">{pacing['min_recommended_days']} days</div>
                <div class="kpi-sub">Planned: {int(num_days)}d · Transit ~{pacing['transit_days_needed']}d</div>
            </div>
        </div>
        """
    ),
    unsafe_allow_html=True,
)

# Hotel base-night summary strip
if plan.get("hotel_stay_plan"):
    hub_chips = "".join(
        f'<span class="hub-chip">🏨 {html.escape(h["hub_name"])}: <strong>{h["nights"]} night{"s" if h["nights"] != 1 else ""}</strong></span>'
        for h in plan["hotel_stay_plan"]
    )
    st.markdown(
        compact_html(f'<div style="margin:0.15rem 0 0.75rem 0;">{hub_chips}</div>'),
        unsafe_allow_html=True,
    )

# Route map + cost breakdown chart
r_col, c_col = st.columns([1.25, 1.0])
with r_col:
    st.subheader("Realistic Route Map")
    route_map = build_trip_route_map(
        plan["start_coords"],
        start_city,
        plan["ordered_places"],
        plan["outbound_legs"],
        return_to_start=return_to_start and plan.get("return_leg") is not None,
    )
    st_folium(route_map, height=420, width=None, use_container_width=True, returned_objects=[])
    legs_df = pd.DataFrame(plan["legs"])
    if not legs_df.empty:
        legs_show = legs_df[["from_name", "to_name", "distance_km", "recommended_mode", "est_hours", "cost_min", "cost_max"]].copy()
        legs_show["cost_min"] = legs_show["cost_min"].apply(format_inr)
        legs_show["cost_max"] = legs_show["cost_max"].apply(format_inr)
        st.dataframe(
            legs_show.rename(
                columns={
                    "from_name": "From",
                    "to_name": "To",
                    "distance_km": "Est. Distance (km)",
                    "recommended_mode": "Practical Mode",
                    "est_hours": "Est. Hours",
                    "cost_min": "Low (₹)",
                    "cost_max": "High (₹)",
                }
            ),
            use_container_width=True,
            hide_index=True,
        )

with c_col:
    st.subheader("Cost Breakdown (5 Buckets)")
    st.plotly_chart(trip_cost_breakdown_chart(cb), use_container_width=True)
    cost_tbl = pd.DataFrame([
        {"Bucket": f"Transport ({'Round-trip' if return_to_start else 'One-way'})", "Low (₹)": format_inr(cb["transport"]["min"]), "High (₹)": format_inr(cb["transport"]["max"]), "Status": cb["cost_status"].title()},
        {"Bucket": f"Stay ({cb['nights_assumed']} nights, {cb['rooms_assumed']} room)", "Low (₹)": format_inr(cb["stay"]["min"]), "High (₹)": format_inr(cb["stay"]["max"]), "Status": cb["cost_status"].title()},
        {"Bucket": "Food & Dining", "Low (₹)": format_inr(cb["food"]["min"]), "High (₹)": format_inr(cb["food"]["max"]), "Status": cb["cost_status"].title()},
        {"Bucket": f"Local Travel ({cb['vehicles_assumed']} vehicle)", "Low (₹)": format_inr(cb["local_travel"]["min"]), "High (₹)": format_inr(cb["local_travel"]["max"]), "Status": cb["cost_status"].title()},
        {"Bucket": "Activities & ASI Tickets", "Low (₹)": format_inr(cb["activities"]["min"]), "High (₹)": format_inr(cb["activities"]["max"]), "Status": cb["cost_status"].title()},
    ])
    st.dataframe(cost_tbl, use_container_width=True, hide_index=True)
    st.caption("Includes real road circuity (1.24× plains / 1.52× hills), driver & toll allowances, airport transfers & ferry legs where required. Edit anytime in `config/cost_assumptions.yaml`.")

st.divider()

# Day-wise itinerary + CSV download
hdr_col, dl_col = st.columns([2.2, 1.0])
with hdr_col:
    st.subheader(f"Day-wise Itinerary ({int(num_days)} Days · {travel_month})")
with dl_col:
    st.download_button(
        "⬇️ Export Trip CSV",
        data=plan["csv_export"],
        file_name=f"india_trip_{start_city.lower().replace(' ', '_')}_{int(num_days)}d.csv",
        mime="text/csv",
        use_container_width=True,
    )

timing_lookup = df.drop_duplicates("name").set_index("name")[["best_time_of_day", "least_crowded_time"]].to_dict("index")
for dp in plan["day_plan"]:
    with st.expander(f"Day {dp['day']}: {dp['stop_name']} ({dp['state']}) — {dp['day_type']}", expanded=dp["day"] <= 3):
        tm = timing_lookup.get(dp["stop_name"], {})
        t_strip = timing_note_html(str(tm.get("best_time_of_day", "")), str(tm.get("least_crowded_time", "")))
        if t_strip:
            st.markdown(t_strip, unsafe_allow_html=True)
        st.markdown(f"**🌅 Morning:** {dp['morning']}")
        st.markdown(f"**☀️ Afternoon:** {dp['afternoon']}")
        st.markdown(f"**🌆 Evening:** {dp['evening']}")
        st.markdown(f"**👥 Crowds:** {dp['crowd_advisory']}")

        links_html = [google_maps_link_html(dp["stop_name"], dp["state"], label=f"Open {dp['stop_name'][:24]} in Maps ↗")]
        for nv in dp.get("nearby_venues", []):
            links_html.append(
                google_maps_link_html(
                    nv["name"],
                    nv["state"],
                    label=f"{nv['name'][:22]} (⭐{nv['rating_score']:.1f}) ↗",
                )
            )
        st.markdown(
            compact_html(
                f"<div style='margin:0.4rem 0 0.25rem 0;display:flex;flex-wrap:wrap;gap:0.4rem;align-items:center;'>"
                f"<span style='font-size:0.86rem;font-weight:600;color:#334155;'>📍 Google Maps &amp; Top-Rated Nearby:</span> "
                f"{' '.join(links_html)}</div>"
            ),
            unsafe_allow_html=True,
        )
        st.caption(f"Provenance: {dp['provenance_note']}")
