"""Reusable Folium map builders displaying OpenStreetMap streets + complete official India boundaries.

Default map conditions across ALL pages:
  - Base layer: OpenStreetMap (Streets) checked by default (added last with show=True so Leaflet selects it)
  - Overlay: India Official Boundaries (36 States/UTs, incl. complete J&K, Ladakh & Arunachal Pradesh) checked (show=True)
  - Explore page: pure visitor-count HeatMap checked (show=True); Places (Clustered) unchecked by default (show=False)
  - All popups include clickable Google Maps links and zero raw OSM IDs.
"""

from __future__ import annotations

import html
from typing import Any

import folium
import pandas as pd
from folium.plugins import HeatMap, MarkerCluster

from src.config_loader import format_inr
from src.data_loader import (
    format_visitors,
    get_monthly_footfall_col,
    get_monthly_visitors_col,
    load_india_geojson,
)
from src.ui.styles import google_maps_url

INDIA_CENTER = [22.8, 82.0]
INDIA_FULL_BOUNDS = [[6.7, 68.0], [37.2, 97.5]]

ESRI_SHADED_TILES = "https://server.arcgisonline.com/ArcGIS/rest/services/World_Shaded_Relief/MapServer/tile/{z}/{y}/{x}"
ESRI_PHYSICAL_TILES = "https://server.arcgisonline.com/ArcGIS/rest/services/World_Physical_Map/MapServer/tile/{z}/{y}/{x}"
ESRI_OCEAN_TILES = "https://server.arcgisonline.com/ArcGIS/rest/services/Ocean/World_Ocean_Base/MapServer/tile/{z}/{y}/{x}"

ESRI_ATTR = "Tiles &copy; Esri &mdash; Source: Esri, USGS, NOAA | Boundaries: Survey of India-aligned GeoJSON (DataMeet/udit-001)"

FOOTFALL_COLORS = {
    1: "#0F766E",  # quiet teal
    2: "#16A34A",  # comfortable green
    3: "#D97706",  # moderate amber
    4: "#EA580C",  # busy orange
    5: "#DC2626",  # peak crimson
}

OSM_CAT_COLORS = {
    "restaurants": "#E05A2B",
    "hotels": "#0F6E6E",
    "pubs": "#7C3AED",
    "clubs": "#DB2777",
}


def _add_official_india_boundary(m: folium.Map, fill_opacity: float = 0.05, weight: float = 1.55) -> None:
    """Overlay complete 36-state India polygon boundaries (J&K, Ladakh, Arunachal Pradesh)."""
    try:
        gj = load_india_geojson()
    except FileNotFoundError:
        return

    folium.GeoJson(
        gj,
        name="India Official Boundaries (36 States/UTs)",
        show=True,
        interactive=False,
        style_function=lambda _feat: {
            "fillColor": "#0F6E6E",
            "fillOpacity": fill_opacity,
            "color": "#0F6E6E",
            "weight": weight,
            "opacity": 0.92,
        },
    ).add_to(m)


def _base_map(
    center: list[float] | None = None,
    zoom_start: int = 5,
    street_default: bool = True,
    fit_india: bool = False,
) -> folium.Map:
    """Create a Folium map defaulting to OpenStreetMap (Streets) + complete official India boundaries."""
    m = folium.Map(
        location=center or INDIA_CENTER,
        zoom_start=zoom_start,
        tiles=None,
        control_scale=True,
    )
    # Optional alternate free basemaps (unchecked by default)
    folium.TileLayer(
        tiles=ESRI_OCEAN_TILES,
        attr=ESRI_ATTR,
        name="Esri Clean Ocean Canvas",
        show=False,
        max_zoom=13,
    ).add_to(m)
    folium.TileLayer(
        tiles=ESRI_PHYSICAL_TILES,
        attr=ESRI_ATTR,
        name="Esri Physical Relief",
        show=False,
        max_zoom=8,
    ).add_to(m)
    folium.TileLayer(
        tiles=ESRI_SHADED_TILES,
        attr=ESRI_ATTR,
        name="Esri Terrain (Borderless)",
        show=False,
        max_zoom=13,
    ).add_to(m)
    # Add OpenStreetMap LAST with show=True so Folium checks its radio button by default
    folium.TileLayer(
        "OpenStreetMap",
        name="OpenStreetMap (Streets)",
        show=True,
    ).add_to(m)

    _add_official_india_boundary(m, fill_opacity=0.05 if fit_india else 0.0, weight=1.55)
    if fit_india:
        m.fit_bounds(INDIA_FULL_BOUNDS)
    return m


def _badge_inline(status: str, label: str) -> str:
    st_low = str(status).strip().lower()
    if st_low == "official":
        bg, fg, txt = "#DCFCE7", "#166534", "OFFICIAL"
    elif st_low == "triangulated":
        bg, fg, txt = "#E0F2FE", "#075985", "TRIANGULATED"
    else:
        bg, fg, txt = "#FEF3C7", "#92400E", "ESTIMATED"
    return (
        f'<span style="background:{bg};color:{fg};padding:1px 6px;border-radius:10px;'
        f'font-size:10px;font-weight:700;margin-right:4px;">{html.escape(label)}: {txt}</span>'
    )


def _popup_gmaps_link(name: str, state: str = "") -> str:
    gurl = html.escape(google_maps_url(name, state), quote=True)
    return (
        f'<div style="margin-top:6px;">'
        f'<a href="{gurl}" target="_blank" rel="noopener noreferrer" '
        f'style="display:inline-block;background:#EFF6FF;color:#1D4ED8;border:1px solid #BFDBFE;'
        f'padding:2px 8px;border-radius:999px;font-size:11px;font-weight:700;text-decoration:none;">'
        f'📍 Open in Google Maps ↗</a></div>'
    )


def build_explore_map(
    df: pd.DataFrame,
    month: str,
    show_heatmap: bool = True,
    use_cluster: bool = True,
    show_markers: bool = False,
) -> folium.Map:
    """Build India visitor-volume HeatMap defaulting to OpenStreetMap + official boundaries, clusters unchecked."""
    m = _base_map(INDIA_CENTER, zoom_start=4, fit_india=True)
    if df.empty:
        folium.LayerControl().add_to(m)
        return m

    ff_col = get_monthly_footfall_col(month)
    vis_col = get_monthly_visitors_col(month)
    has_vis = vis_col in df.columns

    # Fit bounds softly only when user filtered down to a specific regional subset
    if len(df) < 120:
        lats, lons = df["latitude"].astype(float), df["longitude"].astype(float)
        m.fit_bounds([[float(lats.min()) - 0.8, float(lons.min()) - 0.8], [float(lats.max()) + 0.8, float(lons.max()) + 0.8]])

    # HeatMap weighted PURELY by monthly visitor counts (monotonic power compression)
    if has_vis:
        vis_vals = pd.to_numeric(df[vis_col], errors="coerce").fillna(1.0).clip(lower=1.0)
    else:
        vis_vals = pd.to_numeric(df[ff_col], errors="coerce").fillna(1.0).clip(lower=1.0)
    max_v = max(1.0, float(vis_vals.max()))
    heat_data = [
        [float(r["latitude"]), float(r["longitude"]), max(0.06, min(1.0, float((float(v) / max_v) ** 0.42)))]
        for (_, r), v in zip(df.iterrows(), vis_vals)
    ]
    HeatMap(
        heat_data,
        name=f"{month} Footfall Heatmap",
        show=show_heatmap,
        radius=22,
        blur=18,
        min_opacity=0.22,
        gradient={0.18: "#0F766E", 0.42: "#22C55E", 0.68: "#F59E0B", 1.0: "#DC2626"},
    ).add_to(m)

    target_group: folium.FeatureGroup | MarkerCluster
    if use_cluster:
        target_group = MarkerCluster(name="Places (Clustered)", show=show_markers)
    else:
        target_group = folium.FeatureGroup(name="Places", show=show_markers)
    target_group.add_to(m)

    for (_, r), vis_n in zip(df.iterrows(), vis_vals):
        lv = int(r[ff_col])
        color = FOOTFALL_COLORS.get(lv, "#0F6E6E")
        name_raw = str(r["name"])
        state_raw = str(r["state"])
        name = html.escape(name_raw)
        state = html.escape(state_raw)
        cat = html.escape(str(r["category"]).title())
        desc = html.escape(str(r["description"])[:130])
        ff_src = html.escape(str(r["footfall_source"])[:95])
        rating_val = r.get("rating_score")
        rating_line = f" · ⭐ <b>{float(rating_val):.1f}</b>" if pd.notna(rating_val) else ""
        vis_line = f"~{format_visitors(vis_n)} visitors in {month}"
        bt = html.escape(str(r.get("best_time_of_day", "") or "").strip())
        qt = html.escape(str(r.get("least_crowded_time", "") or "").strip())
        timing_line = (
            f'<div style="font-size:10.5px;color:#4C1D95;background:#F5F3FF;border-radius:6px;padding:3px 6px;margin-bottom:4px;">'
            f'⏰ <b>Best:</b> {bt}<br/>🤫 <b>Quietest:</b> {qt}</div>'
            if (bt or qt) else ""
        )
        popup_html = (
            f'<div style="font-family:Inter,Arial,sans-serif;width:260px;line-height:1.35;">'
            f'<div style="font-size:13.5px;font-weight:800;color:#0F172A;margin-bottom:2px;">{name}</div>'
            f'<div style="font-size:11px;color:#64748B;margin-bottom:5px;">{state} · {cat}{rating_line}</div>'
            f'<div style="font-size:11.5px;margin-bottom:4px;"><b>{month}:</b> {vis_line} · <b>{html.escape(str(r["crowd_level"]))}</b> · {format_inr(r["cost_mid_range"])}/day</div>'
            f'{timing_line}'
            f'<div style="margin-bottom:4px;">{_badge_inline(r["footfall_status"], "Footfall")}{_badge_inline(r["cost_status"], "Cost")}</div>'
            f'<div style="font-size:11px;color:#334155;margin-bottom:3px;">{desc}</div>'
            f'<div style="font-size:9.5px;color:#64748B;border-top:1px solid #E2E8F0;padding-top:2px;">{ff_src}</div>'
            f'{_popup_gmaps_link(name_raw, state_raw)}</div>'
        )
        folium.CircleMarker(
            location=[float(r["latitude"]), float(r["longitude"])],
            radius=4.5 + lv * 1.3,
            color="#FFFFFF",
            weight=1.1,
            fill=True,
            fill_color=color,
            fill_opacity=0.88,
            tooltip=f"{name_raw} (~{format_visitors(vis_n)}/mo · {r['category']})",
            popup=folium.Popup(popup_html, max_width=285),
        ).add_to(target_group)

    folium.LayerControl().add_to(m)
    return m


def build_nearby_osm_map(center_row: pd.Series, nearby_df: pd.DataFrame) -> folium.Map:
    """Build focused street-level map showing a selected destination and nearby rating-ordered venues."""
    clat, clon = float(center_row["latitude"]), float(center_row["longitude"])
    m = _base_map([clat, clon], zoom_start=12, street_default=True)

    c_name = str(center_row["name"])
    c_state = str(center_row["state"])
    center_popup = (
        f'<div style="font-family:Inter,Arial,sans-serif;width:220px;font-size:12px;">'
        f'<b>{html.escape(c_name)}</b><br/>{html.escape(c_state)}'
        f'{_popup_gmaps_link(c_name, c_state)}</div>'
    )
    folium.Marker(
        location=[clat, clon],
        tooltip=f"Destination: {c_name}",
        popup=folium.Popup(center_popup, max_width=240),
        icon=folium.Icon(color="blue", icon="star", prefix="fa"),
    ).add_to(m)

    for _, r in nearby_df.iterrows():
        cat = str(r["category"])
        color = OSM_CAT_COLORS.get(cat, "#0F6E6E")
        v_name = str(r["name"])
        v_state = str(r.get("state") or c_state)
        r_score = float(r.get("rating_score", 3.6) or 3.6)
        r_cnt = int(r.get("review_count", 0) or 0)
        r_status = str(r.get("rating_status", "estimated"))
        r_src = html.escape(str(r.get("rating_source", "Estimated baseline"))[:140])
        cnt_str = f" ({r_cnt:,} reviews)" if r_cnt > 0 else ""

        popup_html = f"""
        <div style="font-family:Inter,Arial,sans-serif;width:240px;font-size:12px;line-height:1.38;">
            <b style="font-size:13px;color:#0F172A;">{html.escape(v_name)}</b><br/>
            <span style="color:{color};font-weight:700;">{cat.title()}</span> · {r.get('distance_km', '?')} km away<br/>
            <b>Rating:</b> ⭐ {r_score:.1f}/5{cnt_str}<br/>
            Type: {html.escape(str(r.get('cuisine_or_type', '')))}<br/>
            <div style="margin:4px 0;">{_badge_inline(r_status, 'Rating')}</div>
            <span style="font-size:10px;color:#64748B;">{r_src}</span>
            {_popup_gmaps_link(v_name, v_state)}
        </div>
        """
        folium.CircleMarker(
            location=[float(r["latitude"]), float(r["longitude"])],
            radius=6.8,
            color="#FFFFFF",
            weight=1.3,
            fill=True,
            fill_color=color,
            fill_opacity=0.92,
            tooltip=f"{v_name} (⭐ {r_score:.1f} · {cat}, {r.get('distance_km', '?')} km)",
            popup=folium.Popup(popup_html, max_width=260),
        ).add_to(m)

    folium.LayerControl().add_to(m)
    return m


def build_my_travels_map(visited_df: pd.DataFrame, recs: list[dict[str, Any]]) -> folium.Map:
    """Plot visited places in slate-indigo and top 5 recommended places in saffron over OSM + official India borders."""
    m = _base_map(INDIA_CENTER, zoom_start=4, fit_india=True)

    for _, r in visited_df.iterrows():
        v_name = str(r["name"])
        v_state = str(r["state"])
        popup_html = (
            f'<div style="font-family:Inter,Arial,sans-serif;width:220px;font-size:12px;">'
            f'<b>Visited:</b> {html.escape(v_name)}<br/>{html.escape(v_state)}'
            f'{_popup_gmaps_link(v_name, v_state)}</div>'
        )
        folium.CircleMarker(
            location=[float(r["latitude"]), float(r["longitude"])],
            radius=6,
            color="#FFFFFF",
            weight=1.2,
            fill=True,
            fill_color="#1E3A46",
            fill_opacity=0.88,
            tooltip=f"Visited: {v_name} ({v_state})",
            popup=folium.Popup(popup_html, max_width=240),
        ).add_to(m)

    for idx, rec in enumerate(recs, start=1):
        popup_html = f"""
        <div style="font-family:Inter,Arial,sans-serif;width:245px;font-size:12px;line-height:1.38;">
            <b>#{idx} Recommended: {html.escape(rec['name'])}</b><br/>
            {html.escape(rec['state'])} · Score: <b>{rec['score']}%</b><br/>
            {_badge_inline(rec['footfall_status'], 'Footfall')}
            {_popup_gmaps_link(rec['name'], rec['state'])}
        </div>
        """
        folium.Marker(
            location=[float(rec["latitude"]), float(rec["longitude"])],
            tooltip=f"#{idx} {rec['name']} ({rec['score']}% match)",
            popup=folium.Popup(popup_html, max_width=265),
            icon=folium.Icon(color="orange", icon="compass", prefix="fa"),
        ).add_to(m)

    folium.LayerControl().add_to(m)
    return m


def build_vibe_map(ranked_df: pd.DataFrame) -> folium.Map:
    """Color-code ranked vibe matches by match_score (0-100%) over OSM + official India boundaries."""
    m = _base_map(INDIA_CENTER, zoom_start=4, fit_india=True)
    for _, r in ranked_df.iterrows():
        sc = float(r["match_score"])
        color = "#059669" if sc >= 80 else ("#0F6E6E" if sc >= 60 else ("#D97706" if sc >= 40 else "#64748B"))
        r_name = str(r["name"])
        r_state = str(r["state"])
        rating_val = r.get("rating_score")
        r_txt = f" · ⭐ {float(rating_val):.1f}" if pd.notna(rating_val) else ""
        bt = html.escape(str(r.get("best_time_of_day", "") or "").strip())
        qt = html.escape(str(r.get("least_crowded_time", "") or "").strip())
        timing_line = (
            f'<div style="font-size:10.5px;color:#4C1D95;background:#F5F3FF;border-radius:6px;padding:3px 6px;margin:4px 0;">'
            f'⏰ <b>Best:</b> {bt}<br/>🤫 <b>Quietest:</b> {qt}</div>'
            if (bt or qt) else ""
        )
        popup_html = f"""
        <div style="font-family:Inter,Arial,sans-serif;width:258px;font-size:12px;line-height:1.38;">
            <b>{html.escape(r_name)}</b><br/>
            <span style="color:#64748B;">{html.escape(r_state)} · {html.escape(str(r['category']).title())}{r_txt}</span><br/>
            <b>Match Score:</b> {sc:.1f}% ({html.escape(str(r['score_summary']))})<br/>
            <b>Matched:</b> {html.escape(str(r['matched_traits']))}<br/>
            {timing_line}
            <div style="margin-top:3px;">
                {_badge_inline(r['footfall_status'], 'Footfall')}
                {_badge_inline(r['cost_status'], 'Cost')}
            </div>
            {_popup_gmaps_link(r_name, r_state)}
        </div>
        """
        folium.CircleMarker(
            location=[float(r["latitude"]), float(r["longitude"])],
            radius=5.5 + (sc / 100.0) * 6.0,
            color="#FFFFFF",
            weight=1.3,
            fill=True,
            fill_color=color,
            fill_opacity=0.92,
            tooltip=f"{r_name} — {sc:.0f}% match",
            popup=folium.Popup(popup_html, max_width=270),
        ).add_to(m)

    folium.LayerControl().add_to(m)
    return m


def build_trip_route_map(
    start_coords: tuple[float, float],
    start_city: str,
    ordered_df: pd.DataFrame,
    legs: list[dict[str, Any]],
    return_to_start: bool = False,
) -> folium.Map:
    """Plot start city and numbered optimized route stops connected by polylines over OSM + official India borders."""
    m = _base_map([start_coords[0], start_coords[1]], zoom_start=5, fit_india=False)
    pts = [[start_coords[0], start_coords[1]]]

    folium.Marker(
        location=[start_coords[0], start_coords[1]],
        tooltip=f"Start: {start_city}",
        popup=folium.Popup(
            f'<div style="font-family:Inter,Arial,sans-serif;font-size:12px;">'
            f'<b>Start City</b>: {html.escape(start_city)}{_popup_gmaps_link(start_city, "")}</div>',
            max_width=240,
        ),
        icon=folium.Icon(color="green", icon="play", prefix="fa"),
    ).add_to(m)

    for idx, (_, r) in enumerate(ordered_df.iterrows(), start=1):
        pt = [float(r["latitude"]), float(r["longitude"])]
        pts.append(pt)
        leg_info = legs[idx - 1] if idx - 1 < len(legs) else None
        leg_txt = f"{leg_info['distance_km']:.0f} km via {leg_info['recommended_mode']}" if leg_info else ""
        r_name = str(r["name"])
        r_state = str(r["state"])
        folium.Marker(
            location=pt,
            tooltip=f"Stop {idx}: {r_name}",
            popup=folium.Popup(
                f'<div style="font-family:Inter,Arial,sans-serif;width:240px;font-size:12px;line-height:1.38;">'
                f'<b>Stop {idx}: {html.escape(r_name)}</b><br/>'
                f'{html.escape(r_state)} · {html.escape(str(r["category"]).title())}<br/>'
                f'{html.escape(leg_txt)}'
                f'{_popup_gmaps_link(r_name, r_state)}</div>',
                max_width=260,
            ),
            icon=folium.DivIcon(
                html=f'<div style="background:#D9532F;color:#fff;border:2px solid #fff;border-radius:50%;'
                     f'width:28px;height:28px;line-height:24px;text-align:center;font-weight:800;'
                     f'font-size:13px;box-shadow:0 2px 8px rgba(0,0,0,0.32);">{idx}</div>'
            ),
        ).add_to(m)

    if len(pts) >= 2:
        folium.PolyLine(
            locations=pts,
            color="#0F6E6E",
            weight=3.8,
            opacity=0.9,
            dash_array="8, 6",
            tooltip="Optimized outbound route",
        ).add_to(m)
        if return_to_start:
            folium.PolyLine(
                locations=[pts[-1], pts[0]],
                color="#EC4899",
                weight=2.8,
                opacity=0.82,
                dash_array="4, 7",
                tooltip=f"Return leg to {start_city}",
            ).add_to(m)
        lats = [p[0] for p in pts]
        lons = [p[1] for p in pts]
        m.fit_bounds([[min(lats) - 1.0, min(lons) - 1.0], [max(lats) + 1.0, max(lons) + 1.0]])
    else:
        m.fit_bounds(INDIA_FULL_BOUNDS)

    folium.LayerControl().add_to(m)
    return m


INDUSTRY_COLORS = {
    "Bollywood": "#EC4899",           # electric magenta
    "Kollywood": "#F97316",           # cinema saffron-orange
    "Tollywood": "#EAB308",           # marquee amber-gold
    "Mollywood": "#14B8A6",           # lush emerald-teal
    "Sandalwood": "#7C3AED",          # royal violet
    "Other Indian Cinema": "#0EA5E9", # sky cyan
}


def build_reel_point_map(df: pd.DataFrame) -> folium.Map:
    """Plot unique iconic Indian filming places colored by signature film industry over OSM + official India borders."""
    m = _base_map(INDIA_CENTER, zoom_start=4, fit_india=True)
    if df.empty:
        folium.LayerControl().add_to(m)
        return m

    if len(df) < 40:
        lats, lons = df["latitude"].astype(float), df["longitude"].astype(float)
        m.fit_bounds([[float(lats.min()) - 0.9, float(lons.min()) - 0.9], [float(lats.max()) + 0.9, float(lons.max()) + 0.9]])

    cluster = MarkerCluster(name="Movie Locations (Clustered)", show=True)
    cluster.add_to(m)

    for _, r in df.iterrows():
        ind_grp = str(r.get("industry_group", "Other Indian Cinema"))
        color = INDUSTRY_COLORS.get(ind_grp, "#7C3AED")
        movie = str(r.get("movie_name", ""))
        year = int(r.get("release_year", 0) or 0)
        loc = str(r.get("location_name", ""))
        state = str(r.get("state", ""))
        ind_lbl = str(r.get("industry", ind_grp))
        scene_tag = str(r.get("scene_tag", ""))
        scene_desc = str(r.get("scene_description", ""))[:155]
        also_in = str(r.get("also_featured_in", "") or "").strip()
        song = str(r.get("famous_song_or_quote", "") or "").strip()
        best_t = str(r.get("best_time_of_day", "") or "").strip()
        is_tr = bool(r.get("is_trending", False))

        trend_chip = (
            '<span style="background:#FEE2E2;color:#B91C1C;padding:1px 6px;border-radius:10px;'
            'font-size:10px;font-weight:700;margin-left:4px;">🔥 Iconic</span>'
            if is_tr else ""
        )
        also_html = (
            f'<div style="font-size:10px;color:#475569;margin-top:3px;"><b>Also seen in:</b> {html.escape(also_in)}</div>'
            if also_in else ""
        )
        song_html = (
            f'<div style="font-size:10.5px;color:#7C3AED;margin:3px 0;">🎵 {html.escape(song)}</div>'
            if song else ""
        )
        time_html = (
            f'<div style="font-size:10.5px;color:#4C1D95;background:#F5F3FF;border-radius:6px;padding:3px 6px;margin-top:4px;">'
            f'⏰ <b>Best:</b> {html.escape(best_t)}</div>'
            if best_t else ""
        )
        popup_html = (
            f'<div style="font-family:Inter,Arial,sans-serif;width:272px;line-height:1.38;">'
            f'<div style="margin-bottom:4px;">'
            f'<span style="background:{color};color:#FFFFFF;padding:1px 7px;border-radius:10px;font-size:10px;font-weight:700;">'
            f'{html.escape(ind_lbl)}</span>{trend_chip}</div>'
            f'<div style="font-size:13.5px;font-weight:800;color:#0F172A;">📍 {html.escape(loc)}</div>'
            f'<div style="font-size:11px;color:#64748B;margin-bottom:5px;">{html.escape(state)}</div>'
            f'<div style="font-size:11px;background:#FDF2F8;color:#9D174D;border:1px solid #FBCFE8;border-radius:6px;padding:3px 6px;margin-bottom:4px;font-weight:700;">'
            f'🎬 {html.escape(scene_tag)} · {html.escape(movie)} ({year})</div>'
            f'<div style="font-size:11px;color:#334155;">{html.escape(scene_desc)}</div>'
            f'{also_html}{song_html}{time_html}'
            f'{_popup_gmaps_link(loc, state)}</div>'
        )
        folium.CircleMarker(
            location=[float(r["latitude"]), float(r["longitude"])],
            radius=7.5,
            color="#FFFFFF",
            weight=1.4,
            fill=True,
            fill_color=color,
            fill_opacity=0.92,
            tooltip=f"{loc} ({state}) — 🎬 {movie} ({year})",
            popup=folium.Popup(popup_html, max_width=292),
        ).add_to(cluster)

    folium.LayerControl().add_to(m)
    return m

