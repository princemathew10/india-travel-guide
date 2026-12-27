"""Reusable Folium map builders displaying India's complete Survey of India-aligned boundaries (incl. J&K & Ladakh).

National maps default to borderless Esri World Shaded Relief terrain tiles overlaid with
`data/india_states_official.geojson` (all 36 States & UTs, zero conflicting foreign borders, zero API keys).
Street-level nearby venue maps keep OpenStreetMap streets as default for restaurant/hotel navigation.
"""

from __future__ import annotations

import html
from typing import Any

import folium
import pandas as pd
from folium.plugins import HeatMap, MarkerCluster

from src.config_loader import format_inr
from src.data_loader import get_monthly_footfall_col, load_india_geojson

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


def _add_official_india_boundary(m: folium.Map, fill_opacity: float = 0.22, weight: float = 1.35) -> None:
    """Overlay complete 36-state India polygon boundaries (J&K, Ladakh, Arunachal Pradesh)."""
    try:
        gj = load_india_geojson()
    except FileNotFoundError:
        return

    folium.GeoJson(
        gj,
        name="India Official Boundaries (36 States/UTs)",
        interactive=False,
        style_function=lambda _feat: {
            "fillColor": "#FFFDF9",
            "fillOpacity": fill_opacity,
            "color": "#0F6E6E",
            "weight": weight,
            "opacity": 0.90,
        },
    ).add_to(m)


def _base_map(
    center: list[float] | None = None,
    zoom_start: int = 5,
    street_default: bool = False,
    fit_india: bool = False,
) -> folium.Map:
    """Create a Folium map with complete official India boundary overlay and free borderless tiles."""
    m = folium.Map(
        location=center or INDIA_CENTER,
        zoom_start=zoom_start,
        tiles=None,
        control_scale=True,
    )
    if street_default:
        folium.TileLayer(
            tiles=ESRI_SHADED_TILES,
            attr=ESRI_ATTR,
            name="Esri Terrain (Borderless)",
            show=False,
            max_zoom=13,
        ).add_to(m)
        folium.TileLayer(
            "OpenStreetMap",
            name="OpenStreetMap (Streets)",
            show=True,
        ).add_to(m)
        _add_official_india_boundary(m, fill_opacity=0.0, weight=1.5)
    else:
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
            "OpenStreetMap",
            name="OpenStreetMap (Streets)",
            show=False,
        ).add_to(m)
        # Add default layer last with show=True so Folium checks it by default
        folium.TileLayer(
            tiles=ESRI_SHADED_TILES,
            attr=ESRI_ATTR,
            name="Esri Terrain (Borderless)",
            show=True,
            max_zoom=13,
        ).add_to(m)
        _add_official_india_boundary(m, fill_opacity=0.22, weight=1.35)
        if fit_india:
            m.fit_bounds(INDIA_FULL_BOUNDS)

    return m


def _badge_inline(status: str, label: str) -> str:
    is_off = str(status).strip().lower() == "official"
    bg, fg = ("#DCFCE7", "#166534") if is_off else ("#FEF3C7", "#92400E")
    txt = "OFFICIAL" if is_off else "ESTIMATED"
    return (
        f'<span style="background:{bg};color:{fg};padding:1px 6px;border-radius:10px;'
        f'font-size:10px;font-weight:700;margin-right:4px;">{html.escape(label)}: {txt}</span>'
    )


def build_explore_map(
    df: pd.DataFrame,
    month: str,
    show_heatmap: bool = True,
    use_cluster: bool = False,
) -> folium.Map:
    """Build India footfall intensity map for the Explore page with official J&K/Ladakh boundaries."""
    m = _base_map(INDIA_CENTER, zoom_start=4, fit_india=True)
    if df.empty:
        folium.LayerControl().add_to(m)
        return m

    ff_col = get_monthly_footfall_col(month)
    # Fit bounds softly only when user filtered down to a specific regional subset
    if len(df) < 120:
        lats, lons = df["latitude"].astype(float), df["longitude"].astype(float)
        m.fit_bounds([[float(lats.min()) - 0.8, float(lons.min()) - 0.8], [float(lats.max()) + 0.8, float(lons.max()) + 0.8]])

    if show_heatmap:
        heat_data = [
            [float(r["latitude"]), float(r["longitude"]), float(r[ff_col]) / 5.0]
            for _, r in df.iterrows()
        ]
        HeatMap(
            heat_data,
            name=f"{month} Footfall Heatmap",
            radius=22,
            blur=18,
            min_opacity=0.25,
            gradient={0.2: "#0F766E", 0.45: "#22C55E", 0.7: "#F59E0B", 1.0: "#DC2626"},
        ).add_to(m)

    target_group: folium.FeatureGroup | MarkerCluster
    if use_cluster:
        target_group = MarkerCluster(name="Places (Clustered)")
        target_group.add_to(m)
    else:
        target_group = folium.FeatureGroup(name="Places")
        target_group.add_to(m)

    for _, r in df.iterrows():
        lv = int(r[ff_col])
        color = FOOTFALL_COLORS.get(lv, "#0F6E6E")
        name = html.escape(str(r["name"]))
        state = html.escape(str(r["state"]))
        cat = html.escape(str(r["category"]).title())
        desc = html.escape(str(r["description"])[:180])
        ff_src = html.escape(str(r["footfall_source"])[:160])
        popup_html = f"""
        <div style="font-family:Inter,Arial,sans-serif;width:255px;line-height:1.35;">
            <div style="font-size:14px;font-weight:800;color:#1E293B;margin-bottom:2px;">{name}</div>
            <div style="font-size:11px;color:#64748B;margin-bottom:6px;">{state} · {cat}</div>
            <div style="font-size:12px;margin-bottom:5px;">
                <b>{month} Footfall:</b> {lv}/5 ({html.escape(str(r['crowd_level']))})<br/>
                <b>Mid-range / day:</b> {format_inr(r['cost_mid_range'])}
            </div>
            <div style="margin-bottom:5px;">
                {_badge_inline(r['footfall_status'], 'Footfall')}
                {_badge_inline(r['cost_status'], 'Cost')}
            </div>
            <div style="font-size:11px;color:#334155;margin-bottom:4px;">{desc}</div>
            <div style="font-size:10px;color:#64748B;border-top:1px solid #E2E8F0;padding-top:3px;">Source: {ff_src}</div>
        </div>
        """
        folium.CircleMarker(
            location=[float(r["latitude"]), float(r["longitude"])],
            radius=4 + lv * 1.4,
            color="#FFFFFF",
            weight=1.1,
            fill=True,
            fill_color=color,
            fill_opacity=0.88,
            tooltip=f"{r['name']} ({lv}/5 · {r['category']})",
            popup=folium.Popup(popup_html, max_width=280),
        ).add_to(target_group)

    folium.LayerControl().add_to(m)
    return m


def build_nearby_osm_map(center_row: pd.Series, nearby_df: pd.DataFrame) -> folium.Map:
    """Build focused street-level map showing a selected destination and nearby OSM venues."""
    clat, clon = float(center_row["latitude"]), float(center_row["longitude"])
    m = _base_map([clat, clon], zoom_start=12, street_default=True)

    folium.Marker(
        location=[clat, clon],
        tooltip=f"Destination: {center_row['name']}",
        popup=folium.Popup(f"<b>{html.escape(str(center_row['name']))}</b><br/>{html.escape(str(center_row['state']))}", max_width=220),
        icon=folium.Icon(color="blue", icon="star", prefix="fa"),
    ).add_to(m)

    for _, r in nearby_df.iterrows():
        cat = str(r["category"])
        color = OSM_CAT_COLORS.get(cat, "#0F6E6E")
        url = html.escape(str(r.get("osm_url", "https://www.openstreetmap.org")))
        popup_html = f"""
        <div style="font-family:Inter,Arial,sans-serif;width:210px;font-size:12px;">
            <b>{html.escape(str(r['name']))}</b><br/>
            <span style="color:{color};font-weight:700;">{cat.title()}</span> · {r.get('distance_km', '?')} km away<br/>
            Type: {html.escape(str(r.get('cuisine_or_type', '')))}<br/>
            <span style="font-size:10px;color:#64748B;">Source: {html.escape(str(r.get('source', 'OpenStreetMap')))}</span><br/>
            <a href="{url}" target="_blank" rel="noopener">View on OpenStreetMap ↗</a>
        </div>
        """
        folium.CircleMarker(
            location=[float(r["latitude"]), float(r["longitude"])],
            radius=6.5,
            color="#FFFFFF",
            weight=1.3,
            fill=True,
            fill_color=color,
            fill_opacity=0.9,
            tooltip=f"{r['name']} ({cat}, {r.get('distance_km', '?')} km)",
            popup=folium.Popup(popup_html, max_width=240),
        ).add_to(m)

    folium.LayerControl().add_to(m)
    return m


def build_my_travels_map(visited_df: pd.DataFrame, recs: list[dict[str, Any]]) -> folium.Map:
    """Plot visited places in slate-indigo and top 5 recommended places in vibrant saffron."""
    m = _base_map(INDIA_CENTER, zoom_start=4, fit_india=True)

    for _, r in visited_df.iterrows():
        folium.CircleMarker(
            location=[float(r["latitude"]), float(r["longitude"])],
            radius=6,
            color="#FFFFFF",
            weight=1.2,
            fill=True,
            fill_color="#264653",
            fill_opacity=0.85,
            tooltip=f"Visited: {r['name']} ({r['state']})",
            popup=f"<b>Visited</b>: {html.escape(str(r['name']))}<br/>{html.escape(str(r['state']))}",
        ).add_to(m)

    for idx, rec in enumerate(recs, start=1):
        popup_html = f"""
        <div style="font-family:Inter,Arial,sans-serif;width:240px;font-size:12px;">
            <b>#{idx} Recommended: {html.escape(rec['name'])}</b><br/>
            {html.escape(rec['state'])} · Score: <b>{rec['score']}%</b><br/>
            {_badge_inline(rec['footfall_status'], 'Footfall')}
        </div>
        """
        folium.Marker(
            location=[float(rec["latitude"]), float(rec["longitude"])],
            tooltip=f"#{idx} {rec['name']} ({rec['score']}% match)",
            popup=folium.Popup(popup_html, max_width=260),
            icon=folium.Icon(color="orange", icon="compass", prefix="fa"),
        ).add_to(m)

    folium.LayerControl().add_to(m)
    return m


def build_vibe_map(ranked_df: pd.DataFrame) -> folium.Map:
    """Color-code ranked vibe matches by match_score (0-100%) over official India boundaries."""
    m = _base_map(INDIA_CENTER, zoom_start=4, fit_india=True)
    for _, r in ranked_df.iterrows():
        sc = float(r["match_score"])
        color = "#059669" if sc >= 80 else ("#0F6E6E" if sc >= 60 else ("#D97706" if sc >= 40 else "#64748B"))
        popup_html = f"""
        <div style="font-family:Inter,Arial,sans-serif;width:240px;font-size:12px;">
            <b>{html.escape(str(r['name']))}</b><br/>
            <span style="color:#64748B;">{html.escape(str(r['state']))} · {html.escape(str(r['category']).title())}</span><br/>
            <b>Match Score:</b> {sc:.1f}% ({html.escape(str(r['score_summary']))})<br/>
            <b>Matched:</b> {html.escape(str(r['matched_traits']))}<br/>
            {_badge_inline(r['footfall_status'], 'Footfall')}
            {_badge_inline(r['cost_status'], 'Cost')}
        </div>
        """
        folium.CircleMarker(
            location=[float(r["latitude"]), float(r["longitude"])],
            radius=5.5 + (sc / 100.0) * 6.0,
            color="#FFFFFF",
            weight=1.3,
            fill=True,
            fill_color=color,
            fill_opacity=0.9,
            tooltip=f"{r['name']} — {sc:.0f}% match",
            popup=folium.Popup(popup_html, max_width=260),
        ).add_to(m)

    folium.LayerControl().add_to(m)
    return m


def build_trip_route_map(
    start_coords: tuple[float, float],
    start_city: str,
    ordered_df: pd.DataFrame,
    legs: list[dict[str, Any]],
) -> folium.Map:
    """Plot start city and numbered optimized route stops connected by polylines."""
    m = _base_map([start_coords[0], start_coords[1]], zoom_start=5, fit_india=False)
    pts = [[start_coords[0], start_coords[1]]]

    folium.Marker(
        location=[start_coords[0], start_coords[1]],
        tooltip=f"Start: {start_city}",
        popup=f"<b>Start City</b>: {html.escape(start_city)}",
        icon=folium.Icon(color="green", icon="play", prefix="fa"),
    ).add_to(m)

    for idx, (_, r) in enumerate(ordered_df.iterrows(), start=1):
        pt = [float(r["latitude"]), float(r["longitude"])]
        pts.append(pt)
        leg_info = legs[idx - 1] if idx - 1 < len(legs) else None
        leg_txt = f"{leg_info['distance_km']:.0f} km via {leg_info['recommended_mode']}" if leg_info else ""
        folium.Marker(
            location=pt,
            tooltip=f"Stop {idx}: {r['name']}",
            popup=folium.Popup(
                f"<b>Stop {idx}: {html.escape(str(r['name']))}</b><br/>"
                f"{html.escape(str(r['state']))} · {html.escape(str(r['category']).title())}<br/>"
                f"{html.escape(leg_txt)}",
                max_width=250,
            ),
            icon=folium.DivIcon(
                html=f'<div style="background:#E05A2B;color:#fff;border:2px solid #fff;border-radius:50%;'
                     f'width:28px;height:28px;line-height:24px;text-align:center;font-weight:800;'
                     f'font-size:13px;box-shadow:0 2px 6px rgba(0,0,0,0.3);">{idx}</div>'
            ),
        ).add_to(m)

    if len(pts) >= 2:
        folium.PolyLine(
            locations=pts,
            color="#0F6E6E",
            weight=3.8,
            opacity=0.88,
            dash_array="8, 6",
            tooltip="Optimized travel route",
        ).add_to(m)
        lats = [p[0] for p in pts]
        lons = [p[1] for p in pts]
        m.fit_bounds([[min(lats) - 1.0, min(lons) - 1.0], [max(lats) + 1.0, max(lons) + 1.0]])
    else:
        m.fit_bounds(INDIA_FULL_BOUNDS)

    folium.LayerControl().add_to(m)
    return m
