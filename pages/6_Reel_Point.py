"""Page 6: Reel Point · Movie Booth — 139 cross-verified Indian movie filming locations."""

from __future__ import annotations

import html
import math

import pandas as pd
import streamlit as st
from streamlit_folium import st_folium

from src.data_loader import (
    FILM_INDUSTRY_GROUPS,
    load_movie_locations,
)
from src.ui.maps import INDUSTRY_COLORS, build_reel_point_map
from src.ui.styles import (
    compact_html,
    google_maps_link_html,
    google_maps_url,
    inject_global_css,
    movie_stills_url,
    render_hero,
    youtube_scene_url,
)

st.set_page_config(
    page_title="Reel Point · Movie Booth · India Travel Guide",
    page_icon="🎬",
    layout="wide",
)
inject_global_css()

INDUSTRY_BADGE_CLS = {
    "Bollywood": "ind-bollywood",
    "Kollywood": "ind-kollywood",
    "Tollywood": "ind-tollywood",
    "Mollywood": "ind-mollywood",
    "Sandalwood": "ind-sandalwood",
    "Other Indian Cinema": "ind-other",
}


@st.cache_data(ttl=3600)
def _load() -> pd.DataFrame:
    return load_movie_locations()


def _queue_and_open_planner(place_name: str) -> None:
    picks = list(st.session_state.get("trip_plan_picks", []))
    if place_name not in picks:
        picks.append(place_name)
    st.session_state["trip_plan_picks"] = picks
    st.session_state["_added_banner"] = place_name
    st.switch_page("pages/5_Trip_Planner.py")


def _queue_stop_toast(place_name: str) -> None:
    picks = list(st.session_state.get("trip_plan_picks", []))
    if place_name not in picks:
        picks.append(place_name)
        st.session_state["trip_plan_picks"] = picks
        st.toast(f"Queued {place_name} for your Tour Plan!")
    else:
        st.toast(f"{place_name} is already in your Tour Plan queue.")


def _spotlight_media_html(img_url: str, fallback_text: str, caption: str, box_cls: str) -> str:
    safe_cap = html.escape(caption)
    safe_fb = html.escape(fallback_text)
    if img_url and str(img_url).startswith("https://"):
        safe_url = html.escape(str(img_url), quote=True)
        return (
            f'<div class="{box_cls}">'
            f'<img src="{safe_url}" alt="{safe_fb}" loading="lazy" referrerpolicy="no-referrer" '
            f'onerror="this.style.display=\'none\';if(this.nextElementSibling)this.nextElementSibling.style.display=\'block\';"/>'
            f'<div class="media-fallback-lbl" style="display:none;">🎬 {safe_fb}</div>'
            f'<span class="media-cap">{safe_cap}</span></div>'
        )
    return (
        f'<div class="{box_cls}">'
        f'<div class="media-fallback-lbl">🎬 {safe_fb}</div>'
        f'<span class="media-cap">{safe_cap}</span></div>'
    )


def _card_thumb_html(img_url: str, movie_name: str) -> str:
    alt_txt = html.escape(movie_name)
    if img_url and str(img_url).startswith("https://"):
        safe_url = html.escape(str(img_url), quote=True)
        return (
            f'<div class="reel-card-thumb-wrap">'
            f'<img src="{safe_url}" alt="{alt_txt}" loading="lazy" referrerpolicy="no-referrer" '
            f'onerror="this.style.display=\'none\';if(this.nextElementSibling)this.nextElementSibling.style.display=\'inline\';"/>'
            f'<span style="display:none;">🎞️</span></div>'
        )
    return '<div class="reel-card-thumb-wrap"><span>🎞️</span></div>'


df = _load()

if "trip_plan_picks" not in st.session_state:
    st.session_state["trip_plan_picks"] = []

render_hero(
    "🎬 Reel Point · Movie Booth",
    f"Explore {len(df)} cross-verified iconic filming locations from recent blockbusters & timeless classics across Bollywood, Kollywood, Tollywood, Mollywood, Sandalwood & regional Indian cinema — tagged with exact scenes, movie visuals, best visiting hours & 1-click Tour Plan links.",
)

# ───────────────────────── SIDEBAR FILTERS ─────────────────────────
with st.sidebar:
    st.header("🎬 Reel Point Filters")
    sel_groups = st.multiselect(
        "Film Industry",
        options=FILM_INDUSTRY_GROUPS,
        placeholder="All 6 Film Industries",
    )
    ind_opts = sorted(df["industry"].unique().tolist())
    if sel_groups:
        ind_opts = sorted(df[df["industry_group"].isin(sel_groups)]["industry"].unique().tolist())
    sel_specific = st.multiselect(
        "Specific Language / Cinema",
        options=ind_opts,
        placeholder="All languages (incl. regional)",
    )
    sel_states = st.multiselect(
        "States / UTs",
        options=sorted(df["state"].unique().tolist()),
        placeholder="All filming states",
    )
    era_choice = st.radio(
        "Release Era",
        options=[
            "All Eras",
            "🔥 Recent Hits (2021–2026)",
            "2010s Modern Classics",
            "🎞️ Iconic Classics (≤2009)",
        ],
        index=0,
    )
    trending_only = st.toggle("🔥 Trending & Viral Spots Only", value=False)
    query = st.text_input(
        "Search",
        placeholder="Movie, location, scene or song...",
    ).strip()

    if st.session_state["trip_plan_picks"]:
        st.divider()
        st.markdown(f"**✈️ Queued for Tour Plan ({len(st.session_state['trip_plan_picks'])})**")
        for p in st.session_state["trip_plan_picks"][:6]:
            st.caption(f"• {p}")
        st.page_link("pages/5_Trip_Planner.py", label="Open Trip Planner →", icon="🧳")

# Apply filters
filtered = df.copy()
if sel_groups:
    filtered = filtered[filtered["industry_group"].isin(sel_groups)]
if sel_specific:
    filtered = filtered[filtered["industry"].isin(sel_specific)]
if sel_states:
    filtered = filtered[filtered["state"].isin(sel_states)]
if era_choice == "🔥 Recent Hits (2021–2026)":
    filtered = filtered[filtered["release_year"] >= 2021]
elif era_choice == "2010s Modern Classics":
    filtered = filtered[(filtered["release_year"] >= 2010) & (filtered["release_year"] <= 2020)]
elif era_choice == "🎞️ Iconic Classics (≤2009)":
    filtered = filtered[filtered["release_year"] <= 2009]
if trending_only:
    filtered = filtered[filtered["is_trending"]]
if query:
    q_low = query.lower()
    mask = (
        filtered["movie_name"].str.lower().str.contains(q_low, na=False, regex=False)
        | filtered["location_name"].str.lower().str.contains(q_low, na=False, regex=False)
        | filtered["city_or_region"].str.lower().str.contains(q_low, na=False, regex=False)
        | filtered["state"].str.lower().str.contains(q_low, na=False, regex=False)
        | filtered["scene_tag"].str.lower().str.contains(q_low, na=False, regex=False)
        | filtered["scene_description"].str.lower().str.contains(q_low, na=False, regex=False)
        | filtered["famous_song_or_quote"].str.lower().str.contains(q_low, na=False, regex=False)
        | filtered["industry"].str.lower().str.contains(q_low, na=False, regex=False)
    )
    filtered = filtered[mask]

if filtered.empty:
    st.warning("No filming locations match the current filters. Try clearing a filter or search term.")
    st.stop()

# ───────────────────────── COMPACT INDUSTRY COUNTER STRIP ─────────────────────────
grp_counts = filtered["industry_group"].value_counts().to_dict()
chips_html = [
    f'<span class="industry-chip" style="background:linear-gradient(95deg,#4F46E5,#EC4899);color:#FFFFFF;border:none;">'
    f'🎬 {len(filtered)} Locations · {int(filtered["is_trending"].sum())} Trending</span>'
]
for grp in FILM_INDUSTRY_GROUPS:
    cnt = int(grp_counts.get(grp, 0))
    if cnt > 0:
        dot = INDUSTRY_COLORS.get(grp, "#7C3AED")
        chips_html.append(
            f'<span class="industry-chip"><span class="ind-dot" style="background:{dot};"></span>'
            f'{html.escape(grp)}: {cnt}</span>'
        )
st.markdown(compact_html(f'<div class="industry-strip">{"".join(chips_html)}</div>'), unsafe_allow_html=True)

# ───────────────────────── MAIN 2-COL SPLIT: MAP + MOVIE BOOTH SPOTLIGHT ─────────────────────────
map_col, booth_col = st.columns([1.48, 1.0], gap="medium")

with map_col:
    fmap = build_reel_point_map(filtered)
    st_folium(
        fmap,
        height=540,
        width=None,
        use_container_width=True,
        returned_objects=[],
        key="reel_point_map",
    )
    legend_items = "".join(
        f'<span style="display:inline-flex;align-items:center;gap:0.28rem;">'
        f'<span class="ind-dot" style="background:{INDUSTRY_COLORS[g]};"></span>{html.escape(g)}</span>'
        for g in FILM_INDUSTRY_GROUPS
    )
    st.markdown(
        compact_html(f'<div class="industry-legend">{legend_items}</div>'),
        unsafe_allow_html=True,
    )
    st.caption(
        "Default map: OpenStreetMap streets + official 36 State/UT India boundaries (incl. J&K & Ladakh). "
        "Clustered pins are color-coded by Indian film industry — click any marker for scene tag & Google Maps link."
    )

with booth_col:
    st.markdown(
        compact_html('<div class="section-kicker" style="margin-top:0;">🎞️ Movie Booth Spotlight <span class="section-pill-tag">Cross-Verified</span></div>'),
        unsafe_allow_html=True,
    )
    spot_candidates = filtered.sort_values(
        ["is_trending", "release_year", "movie_name"],
        ascending=[False, False, True],
    ).reset_index(drop=True)
    spot_labels = [
        f"{'🔥 ' if bool(r['is_trending']) else ''}{r['movie_name']} ({int(r['release_year'])}) — {r['location_name']}"
        for _, r in spot_candidates.iterrows()
    ]
    sel_idx = st.selectbox(
        "Select a filming spot to inspect",
        options=range(len(spot_labels)),
        format_func=lambda i: spot_labels[i],
        index=0,
        label_visibility="collapsed",
        key="reel_spotlight_pick",
    )
    sr = spot_candidates.iloc[sel_idx]
    s_grp = str(sr["industry_group"])
    s_cls = INDUSTRY_BADGE_CLS.get(s_grp, "ind-other")
    s_movie = str(sr["movie_name"])
    s_year = int(sr["release_year"])
    s_ind = str(sr["industry"])
    s_loc = str(sr["location_name"])
    s_state = str(sr["state"])
    s_scene = str(sr["scene_tag"])
    s_desc = str(sr["scene_description"])
    s_song = str(sr["famous_song_or_quote"] or "").strip()
    s_time = str(sr["best_time_of_day"] or "").strip()
    s_src = str(sr["verification_source"] or "").strip()
    s_link = str(sr["linked_destination"] or "").strip()
    s_tr_badge = '<span class="trend-pill">🔥 Trending</span>' if bool(sr["is_trending"]) else ""
    s_song_html = f'<div class="song-chip">🎵 {html.escape(s_song)}</div>' if s_song else ""
    s_poster_box = _spotlight_media_html(str(sr["movie_image_url"]), f"{s_movie} ({s_year})", "Movie Poster", "reel-poster-box")
    s_place_box = _spotlight_media_html(str(sr["location_image_url"]), s_loc, "Real Location", "reel-place-box")

    yt_href = html.escape(youtube_scene_url(s_movie, s_scene, s_song), quote=True)
    stills_href = html.escape(movie_stills_url(s_movie, s_loc), quote=True)
    maps_pill = google_maps_link_html(s_loc, s_state, label="Google Maps ↗")

    spotlight_html = compact_html(
        f"""
        <div class="reel-spotlight">
            <div class="filmstrip-bar">
                <span>REEL POINT · {html.escape(s_ind)}</span>
                <span>{s_year}</span>
            </div>
            <div class="reel-media-grid">
                {s_poster_box}
                {s_place_box}
            </div>
            <div>
                <span class="ind-pill {s_cls}">{html.escape(s_grp)}</span>
                <span class="year-pill">{s_year}</span>
                {s_tr_badge}
            </div>
            <h3 style="margin:0.26rem 0 0.14rem 0;font-size:1.22rem;line-height:1.24;">{html.escape(s_movie)}</h3>
            <div class="reel-loc-meta">📍 {html.escape(s_loc)} · {html.escape(s_state)}</div>
            <div class="scene-tag-box">🎬 Scene: {html.escape(s_scene)}</div>
            <p class="reel-scene-desc" style="font-size:0.84rem;">{html.escape(s_desc)}</p>
            {s_song_html}
            <div class="timing-strip">⏰ <strong>Best time:</strong> {html.escape(s_time)}</div>
            <div class="source-note" style="margin-bottom:0.42rem;">✅ <strong>Verified via:</strong> {html.escape(s_src)}</div>
            <div class="action-pills">
                <a class="yt-link" href="{yt_href}" target="_blank" rel="noopener noreferrer">▶️ Watch Scene ↗</a>
                <a class="stills-link" href="{stills_href}" target="_blank" rel="noopener noreferrer">🖼️ Scene Stills ↗</a>
                {maps_pill}
            </div>
        </div>
        """
    )
    st.markdown(spotlight_html, unsafe_allow_html=True)

    if s_link:
        b1, b2 = st.columns([1.25, 1.0])
        with b1:
            if st.button("✈️ Add to Tour Plan", key="spot_add_plan", type="primary", use_container_width=True):
                _queue_and_open_planner(s_link)
        with b2:
            if st.button("➕ Queue Stop", key="spot_queue_stop", use_container_width=True):
                _queue_stop_toast(s_link)
        if s_link.lower() not in s_loc.lower():
            st.caption(f"Links to nearest Tour Plan hub: **{s_link}**")

# ───────────────────────── REEL POINT CARDS GRID (PAGINATED) ─────────────────────────
st.markdown(
    compact_html(
        f'<div class="section-kicker">🔥 Browse Reel Point Filming Locations <span class="section-pill-tag">{len(filtered)} Verified Spots</span></div>'
    ),
    unsafe_allow_html=True,
)

ctrl1, ctrl2, ctrl3 = st.columns([1.4, 1.0, 1.0])
with ctrl1:
    sort_mode = st.selectbox(
        "Sort cards by",
        options=["Trending & Newest First", "Newest Release First", "Alphabetical by Movie", "By State / UT"],
        index=0,
        key="reel_sort_mode",
    )
with ctrl2:
    page_size_opt = st.selectbox(
        "Cards per page",
        options=["18 per page", "36 per page", "Show All"],
        index=0,
        key="reel_page_size",
    )

if sort_mode == "Trending & Newest First":
    ordered = filtered.sort_values(["is_trending", "release_year", "movie_name"], ascending=[False, False, True])
elif sort_mode == "Newest Release First":
    ordered = filtered.sort_values(["release_year", "is_trending", "movie_name"], ascending=[False, False, True])
elif sort_mode == "Alphabetical by Movie":
    ordered = filtered.sort_values(["movie_name", "release_year"], ascending=[True, False])
else:
    ordered = filtered.sort_values(["state", "is_trending", "release_year"], ascending=[True, False, False])
ordered = ordered.reset_index(drop=True)

if page_size_opt == "Show All":
    per_page = max(1, len(ordered))
elif page_size_opt == "36 per page":
    per_page = 36
else:
    per_page = 18

total_pages = max(1, math.ceil(len(ordered) / per_page))
with ctrl3:
    page_num = st.selectbox(
        "Page",
        options=list(range(1, total_pages + 1)),
        format_func=lambda p: f"Page {p} of {total_pages}",
        index=0,
        key="reel_page_num",
        disabled=(total_pages == 1),
    )

start_i = (page_num - 1) * per_page
slice_df = ordered.iloc[start_i : start_i + per_page]

cols_per_row = 3
for row_start in range(0, len(slice_df), cols_per_row):
    cols = st.columns(cols_per_row, gap="medium")
    for col_offset in range(cols_per_row):
        idx = row_start + col_offset
        if idx >= len(slice_df):
            break
        r = slice_df.iloc[idx]
        with cols[col_offset]:
            ind_grp = str(r["industry_group"])
            ind_cls = INDUSTRY_BADGE_CLS.get(ind_grp, "ind-other")
            border_color = INDUSTRY_COLORS.get(ind_grp, "#7C3AED")
            movie = str(r["movie_name"])
            year = int(r["release_year"])
            loc = str(r["location_name"])
            state = str(r["state"])
            scene_tag = str(r["scene_tag"])
            scene_desc = str(r["scene_description"])
            song = str(r["famous_song_or_quote"] or "").strip()
            best_t = str(r["best_time_of_day"] or "").strip()
            src = str(r["verification_source"] or "").strip()
            link_dest = str(r["linked_destination"] or "").strip()

            tr_badge = '<span class="trend-pill">🔥 Trending</span>' if bool(r["is_trending"]) else ""
            song_html = f'<div class="song-chip">🎵 {html.escape(song)}</div>' if song else ""
            thumb_html = _card_thumb_html(str(r["movie_image_url"]), movie)
            yt_url = html.escape(youtube_scene_url(movie, scene_tag, song), quote=True)
            stills_url = html.escape(movie_stills_url(movie, loc), quote=True)
            gmaps_a = google_maps_link_html(loc, state, label="Maps ↗")

            card_html = compact_html(
                f"""
                <div class="reel-card" style="border-top-color:{border_color};">
                    <div class="reel-card-top">
                        <div style="min-width:0;flex:1;">
                            <div>
                                <span class="ind-pill {ind_cls}">{html.escape(ind_grp)}</span>
                                <span class="year-pill">{year}</span>
                                {tr_badge}
                            </div>
                            <div class="reel-movie-title">{html.escape(movie)}</div>
                            <div class="reel-loc-meta">📍 {html.escape(loc)}<br/>{html.escape(state)}</div>
                        </div>
                        {thumb_html}
                    </div>
                    <div class="scene-tag-box">🎬 {html.escape(scene_tag)}</div>
                    <p class="reel-scene-desc">{html.escape(scene_desc)}</p>
                    {song_html}
                    <div class="timing-strip">⏰ {html.escape(best_t)}</div>
                    <div class="source-note" style="margin-bottom:0.38rem;">✅ {html.escape(src)}</div>
                    <div class="action-pills">
                        <a class="yt-link" href="{yt_url}" target="_blank" rel="noopener noreferrer">▶️ Scene ↗</a>
                        <a class="stills-link" href="{stills_url}" target="_blank" rel="noopener noreferrer">🖼️ Stills ↗</a>
                        {gmaps_a}
                    </div>
                </div>
                """
            )
            st.markdown(card_html, unsafe_allow_html=True)
            if link_dest:
                if st.button(
                    f"✈️ Add to Tour Plan",
                    key=f"reel_plan_{r['id']}",
                    use_container_width=True,
                    help=f"Add {link_dest} to Trip Planner",
                ):
                    _queue_and_open_planner(link_dest)

st.divider()

# ───────────────────────── FULL CROSS-VERIFIED INDEX TABLE ─────────────────────────
with st.expander(f"📋 Browse all {len(filtered)} verified filming locations in table view"):
    tbl = filtered.copy()
    tbl["Google Maps"] = [google_maps_url(str(r["location_name"]), str(r["state"])) for _, r in tbl.iterrows()]
    tbl["Watch Scene"] = [
        youtube_scene_url(str(r["movie_name"]), str(r["scene_tag"]), str(r["famous_song_or_quote"]))
        for _, r in tbl.iterrows()
    ]
    display_cols = [
        "movie_name",
        "release_year",
        "industry",
        "location_name",
        "state",
        "scene_tag",
        "scene_description",
        "famous_song_or_quote",
        "best_time_of_day",
        "verification_source",
        "Google Maps",
        "Watch Scene",
    ]
    st.dataframe(
        tbl[display_cols].rename(
            columns={
                "movie_name": "Movie",
                "release_year": "Year",
                "industry": "Industry",
                "location_name": "Filming Location",
                "state": "State / UT",
                "scene_tag": "Scene Tag",
                "scene_description": "Scene Description",
                "famous_song_or_quote": "Song / Dialogue",
                "best_time_of_day": "Best Time",
                "verification_source": "Verification Source",
            }
        ),
        use_container_width=True,
        hide_index=True,
        height=440,
        column_config={
            "Google Maps": st.column_config.LinkColumn("Maps", display_text="Open ↗"),
            "Watch Scene": st.column_config.LinkColumn("YouTube", display_text="Watch ↗"),
        },
    )
    st.download_button(
        "⬇️ Download Filtered Movie Locations CSV",
        data=filtered.to_csv(index=False).encode("utf-8"),
        file_name="reel_point_india_movie_locations.csv",
        mime="text/csv",
    )
