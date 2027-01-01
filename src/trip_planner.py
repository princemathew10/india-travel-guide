"""Realistic route optimization, terrain-aware transport, seasonal warnings, hotel nights & itinerary engine."""

from __future__ import annotations

import io
import math
from typing import Any

import pandas as pd

from src.config_loader import get_daily_cost_range, load_cost_config
from src.data_loader import get_monthly_footfall_col, haversine_km, parse_pipe_list
from src.osm_client import get_nearby_osm_pois

START_CITIES: dict[str, tuple[float, float]] = {
    "New Delhi": (28.6139, 77.2090),
    "Mumbai": (19.0760, 72.8777),
    "Bengaluru": (12.9716, 77.5946),
    "Chennai": (13.0827, 80.2707),
    "Kolkata": (22.5726, 88.3639),
    "Hyderabad": (17.3850, 78.4867),
    "Pune": (18.5204, 73.8567),
    "Ahmedabad": (23.0225, 72.5714),
    "Jaipur": (26.9124, 75.7873),
    "Kochi": (9.9312, 76.2673),
    "Guwahati": (26.1445, 91.7362),
    "Chandigarh": (30.7333, 76.7794),
    "Lucknow": (26.8467, 80.9462),
    "Bhubaneswar": (20.2961, 85.8245),
    "Thiruvananthapuram": (8.5241, 76.9366),
    "Indore": (22.7196, 75.8577),
    "Bhopal": (23.2599, 77.4126),
    "Nagpur": (21.1458, 79.0882),
    "Visakhapatnam": (17.6868, 83.2185),
    "Patna": (25.5941, 85.1376),
    "Srinagar": (34.0837, 74.7973),
    "Goa (Panaji)": (15.4909, 73.8278),
    "Dehradun": (30.3165, 78.0322),
    "Surat": (21.1702, 72.8311),
    "Coimbatore": (11.0168, 76.9558),
}

START_CITY_STATES: dict[str, str] = {
    "New Delhi": "Delhi",
    "Mumbai": "Maharashtra",
    "Bengaluru": "Karnataka",
    "Chennai": "Tamil Nadu",
    "Kolkata": "West Bengal",
    "Hyderabad": "Telangana",
    "Pune": "Maharashtra",
    "Ahmedabad": "Gujarat",
    "Jaipur": "Rajasthan",
    "Kochi": "Kerala",
    "Guwahati": "Assam",
    "Chandigarh": "Chandigarh",
    "Lucknow": "Uttar Pradesh",
    "Bhubaneswar": "Odisha",
    "Thiruvananthapuram": "Kerala",
    "Indore": "Madhya Pradesh",
    "Bhopal": "Madhya Pradesh",
    "Nagpur": "Maharashtra",
    "Visakhapatnam": "Andhra Pradesh",
    "Patna": "Bihar",
    "Srinagar": "Jammu & Kashmir",
    "Goa (Panaji)": "Goa",
    "Dehradun": "Uttarakhand",
    "Surat": "Gujarat",
    "Coimbatore": "Tamil Nadu",
}

ISLAND_STATES = {"Andaman & Nicobar Islands", "Lakshadweep"}
NO_RAIL_STATES = {"Ladakh", "Sikkim", "Arunachal Pradesh", "Meghalaya", "Manipur", "Mizoram", "Nagaland"}

HILL_KEYWORDS = {
    "manali", "spiti", "kasol", "tirthan", "jibhi", "bir", "dharamshala", "mcleod",
    "chitkul", "sangla", "dalhousie", "khajjiar", "shimla", "kufri", "kasauli",
    "keylong", "sissu", "gulmarg", "pahalgam", "sonamarg", "gurez", "doodhpathri",
    "auli", "chopta", "munsiyari", "nainital", "mussoorie", "kedarnath", "badrinath",
    "valley of flowers", "munnar", "wayanad", "thekkady", "vagamon", "coorg", "kodagu",
    "chikmagalur", "sakleshpur", "ooty", "coonoor", "kodaikanal", "yercaud",
    "darjeeling", "kalimpong", "sandakphu", "pachmarhi", "mahabaleshwar", "lonavala",
    "matheran", "araku", "lambasingi", "mount abu", "saputara", "daringbadi",
    "tawang", "ziro", "mechuka", "shillong", "cherrapunji", "sohra", "dawki", "gangtok",
    "lachung", "pelling", "zuluk", "gurudongmar", "leh", "pangong", "nubra", "zanskar",
    "hanle", "tso moriri", "kargil", "turtuk",
}

HIGH_ALTITUDE_KEYWORDS = {
    "leh", "pangong", "nubra", "tso moriri", "zanskar", "hanle", "turtuk",
    "spiti", "kaza", "chandratal", "gurudongmar", "sela", "tawang", "bum la",
}

WINTER_CLOSED_KEYWORDS = {
    "rohtang", "spiti", "zanskar", "chandratal", "valley of flowers", "kedarnath",
    "badrinath", "amarnath", "gurudongmar", "gurez", "sissu", "tso moriri", "hanle",
}

# (Nearest gateway airport, nearest railhead or None)
GATEWAY_HUBS: dict[str, tuple[str, str | None]] = {
    "Ladakh": ("Leh (IXL)", None),
    "Andaman & Nicobar Islands": ("Port Blair (IXZ)", None),
    "Lakshadweep": ("Agatti (AGX)", None),
    "Sikkim": ("Bagdogra (IXB)", "New Jalpaiguri (NJP)"),
    "Meghalaya": ("Guwahati (GAU)", "Guwahati (GHY)"),
    "Arunachal Pradesh": ("Guwahati / Hollongi (HGI)", "Naharlagun / Guwahati"),
    "Manipur": ("Imphal (IMF)", None),
    "Mizoram": ("Lengpui (AJL)", None),
    "Nagaland": ("Dimapur (DMU)", "Dimapur (DMV)"),
    "Himachal Pradesh": ("Chandigarh / Bhuntar", "Chandigarh / Kalka"),
    "Uttarakhand": ("Dehradun (DED)", "Haridwar / Kathgodam"),
    "Jammu & Kashmir": ("Srinagar (SXR)", "Jammu Tawi / Katra"),
    "West Bengal": ("Bagdogra (IXB)", "New Jalpaiguri (NJP)"),
    "Kerala": ("Kochi (COK)", "Ernakulam / Aluva"),
    "Tamil Nadu": ("Coimbatore / Madurai", "Mettupalayam / Madurai"),
    "Karnataka": ("Mangaluru / Mysuru", "Mysuru / Hassan"),
    "Maharashtra": ("Pune / Mumbai", "Pune / Karjat"),
    "Andhra Pradesh": ("Visakhapatnam (VTZ)", "Visakhapatnam (VSKP)"),
}


def resolve_start_coords(start_city: str, destinations_df: pd.DataFrame | None = None) -> tuple[float, float]:
    if start_city in START_CITIES:
        return START_CITIES[start_city]
    if destinations_df is not None and not destinations_df.empty:
        hit = destinations_df[destinations_df["name"].astype(str).str.lower() == start_city.strip().lower()]
        if not hit.empty:
            return float(hit.iloc[0]["latitude"]), float(hit.iloc[0]["longitude"])
    return START_CITIES["New Delhi"]


def _is_hill_destination(name: str, state: str) -> bool:
    if state in NO_RAIL_STATES:
        return True
    low = str(name or "").lower()
    return any(kw in low for kw in HILL_KEYWORDS)


def _is_high_altitude(name: str, state: str) -> bool:
    if state == "Ladakh":
        return True
    low = str(name or "").lower()
    return any(kw in low for kw in HIGH_ALTITUDE_KEYWORDS)


def _hub_label_for_stop(stop_name: str, state: str) -> str:
    txt = str(stop_name).strip()
    if "," in txt:
        parts = [p.strip() for p in txt.split(",") if p.strip()]
        return parts[-1] if len(parts[-1]) >= 4 else parts[0]
    return txt.split("&")[0].strip() if "&" in txt else (txt or state)


def _tour_length(start_coords: tuple[float, float], pts: list[tuple[float, float]]) -> float:
    total = 0.0
    prev = start_coords
    for pt in pts:
        total += haversine_km(prev[0], prev[1], pt[0], pt[1])
        prev = pt
    return total


def _estimate_leg(
    from_name: str,
    to_name: str,
    straight_km: float,
    luxury_level: str,
    num_travellers: int,
    cfg: dict[str, Any],
    from_state: str = "",
    to_state: str = "",
    transport_pref: str = "auto",
    is_return: bool = False,
) -> dict[str, Any]:
    tc = cfg["intercity_transport"]
    bands = tc["bands"]
    speeds = tc["speeds"]
    rates = tc["rates_inr"]
    circ = tc.get("circuity", {"plains": 1.24, "mountain": 1.52, "island_sea": 1.15})
    max_transit_hrs = float(cfg["pacing_rules"]["max_transit_hours_without_transit_day"])

    vehicles = max(1, math.ceil(num_travellers / 4))
    group_note = " (Tempo Traveller / 2 SUVs)" if num_travellers >= 5 else ""
    tolls = float(rates.get("cab_driver_toll_allowance_per_leg", {}).get(luxury_level, 0))
    apt_band = rates.get("airport_transfer_per_vehicle", {}).get(luxury_level, {"min": 800, "max": 1800})
    ferry_band = rates.get("ferry_per_leg_per_person", {}).get(luxury_level, {"min": 1000, "max": 1800})

    from_island = from_state in ISLAND_STATES
    to_island = to_state in ISLAND_STATES
    is_hill_leg = _is_hill_destination(from_name, from_state) or _is_hill_destination(to_name, to_state)
    no_rail_dest = to_state in NO_RAIL_STATES or from_state in NO_RAIL_STATES or to_island or from_island

    road_mult = float(circ.get("mountain", 1.52)) if is_hill_leg else float(circ.get("plains", 1.24))
    road_km = round(straight_km * road_mult, 1)
    sea_km = round(straight_km * float(circ.get("island_sea", 1.15)), 1)
    same_hub = False

    # Case 1: Same base city / nearby landmark (<= 35 km on mainland or same island < 8 km)
    if (straight_km <= 35.0 and not from_island and not to_island) or (from_island and to_island and straight_km < 8.0):
        same_hub = True
        mode = "Local transfer (same base hub)"
        dist_display = max(5.0, road_km)
        est_hrs = round(max(0.4, dist_display / (22.0 if is_hill_leg else 28.0)), 1)
        lo_total = hi_total = 0.0

    # Case 2: Island crossing or inter-island ferry
    elif from_island or to_island:
        if from_island and to_island and from_state == to_state:
            mode = "Inter-island Ferry / Catamaran"
            dist_display = sea_km
            est_hrs = round(max(1.0, sea_km / float(speeds.get("ferry_kmh", 28.0)) + 0.8), 1)
            lo_total = float(ferry_band["min"]) * num_travellers + float(apt_band["min"]) * 0.4 * vehicles
            hi_total = float(ferry_band["max"]) * num_travellers + float(apt_band["max"]) * 0.4 * vehicles
        else:
            hub_state = to_state if to_island else from_state
            airport_lbl = GATEWAY_HUBS.get(hub_state, ("Island Airport", None))[0]
            mode = f"Flight via {airport_lbl}" + (" + Island Transfer" if to_island else "")
            dist_display = round(straight_km, 1)
            est_hrs = round(float(speeds["flight_fixed_hrs"]) + straight_km / float(speeds["flight_speed_kmh"]) + 0.8, 1)
            fspec = rates["flight_per_leg_per_person"][luxury_level]
            lo_total = float(fspec["min"]) * num_travellers + float(apt_band["min"]) * vehicles
            hi_total = float(fspec["max"]) * num_travellers + float(apt_band["max"]) * vehicles

    # Case 3: Hill-station / rail-less Himalayan & Northeast destinations
    elif is_hill_leg or to_state in NO_RAIL_STATES:
        airport_lbl, railhead_lbl = GATEWAY_HUBS.get(to_state if to_state in GATEWAY_HUBS else from_state, ("Nearest Airport", None))
        if road_km <= 280.0:
            mode = f"Hill Cab / SUV{group_note}"
            dist_display = road_km
            est_hrs = round(road_km / float(speeds.get("mountain_road_kmh", 30.0)), 1)
            rspec = rates["road_per_km"][luxury_level]
            if rspec.get("shared_vehicle"):
                lo_total = (road_km * float(rspec["min"]) + tolls) * vehicles
                hi_total = (road_km * float(rspec["max"]) + tolls) * vehicles
            else:
                lo_total = road_km * float(rspec["min"]) * num_travellers
                hi_total = road_km * float(rspec["max"]) * num_travellers
        elif transport_pref == "train_road" and railhead_lbl and to_state != "Ladakh":
            mode = f"Train to {railhead_lbl} + Hill Cab{group_note}"
            dist_display = road_km
            rail_km = max(120.0, road_km - 110.0)
            est_hrs = round(rail_km / float(speeds["train_kmh"]) + 110.0 / float(speeds.get("mountain_road_kmh", 30.0)) + 1.0, 1)
            tspec = rates["train_per_leg"][luxury_level]
            rspec = rates["road_per_km"][luxury_level]
            cab_lo = (110.0 * float(rspec["min"]) + tolls) * (vehicles if rspec.get("shared_vehicle") else num_travellers)
            cab_hi = (110.0 * float(rspec["max"]) + tolls) * (vehicles if rspec.get("shared_vehicle") else num_travellers)
            lo_total = (float(tspec["base_min"]) + rail_km * float(tspec["per_km_min"])) * num_travellers + cab_lo
            hi_total = (float(tspec["base_max"]) + rail_km * float(tspec["per_km_max"])) * num_travellers + cab_hi
        else:
            note = " — Acclimatize 24h" if (to_state == "Ladakh" and not is_return) else ""
            mode = f"Flight to {airport_lbl} + Hill Cab{note}"
            dist_display = round(straight_km, 1)
            est_hrs = round(float(speeds["flight_fixed_hrs"]) + straight_km / float(speeds["flight_speed_kmh"]) + (1.5 if to_state != "Ladakh" else 0.5), 1)
            fspec = rates["flight_per_leg_per_person"][luxury_level]
            lo_total = float(fspec["min"]) * num_travellers + float(apt_band["min"]) * 1.4 * vehicles
            hi_total = float(fspec["max"]) * num_travellers + float(apt_band["max"]) * 1.4 * vehicles

    # Case 4: Standard mainland plains
    else:
        max_road = 420.0 if transport_pref == "train_road" else float(bands["short_road_max_km"])
        max_train = 1400.0 if transport_pref == "train_road" else (450.0 if transport_pref == "flight" else float(bands["medium_train_max_km"]))
        if road_km <= max_road and not (transport_pref == "flight" and straight_km > 350):
            mode = f"Highway Cab / AC Bus{group_note}"
            dist_display = road_km
            est_hrs = round(road_km / float(speeds["road_kmh"]), 1)
            rspec = rates["road_per_km"][luxury_level]
            if rspec.get("shared_vehicle"):
                lo_total = (road_km * float(rspec["min"]) + tolls) * vehicles
                hi_total = (road_km * float(rspec["max"]) + tolls) * vehicles
            else:
                lo_total = road_km * float(rspec["min"]) * num_travellers
                hi_total = road_km * float(rspec["max"]) * num_travellers
        elif road_km <= max_train and not no_rail_dest:
            mode = "Train (Express / Vande Bharat)"
            dist_display = road_km
            est_hrs = round(road_km / float(speeds["train_kmh"]) + 1.0, 1)
            tspec = rates["train_per_leg"][luxury_level]
            lo_total = (float(tspec["base_min"]) + road_km * float(tspec["per_km_min"])) * num_travellers
            hi_total = (float(tspec["base_max"]) + road_km * float(tspec["per_km_max"])) * num_travellers
        else:
            mode = "Flight + Airport Transfer"
            dist_display = round(straight_km, 1)
            est_hrs = round(float(speeds["flight_fixed_hrs"]) + straight_km / float(speeds["flight_speed_kmh"]), 1)
            fspec = rates["flight_per_leg_per_person"][luxury_level]
            lo_total = float(fspec["min"]) * num_travellers + float(apt_band["min"]) * vehicles
            hi_total = float(fspec["max"]) * num_travellers + float(apt_band["max"]) * vehicles

    return {
        "from_name": from_name,
        "to_name": to_name,
        "distance_km": round(float(dist_display), 1),
        "recommended_mode": mode,
        "est_hours": round(float(est_hrs), 1),
        "needs_transit_day": bool(est_hrs >= max_transit_hrs),
        "same_hub": same_hub,
        "is_return": is_return,
        "cost_min": int(round(lo_total / 50.0) * 50),
        "cost_max": int(round(hi_total / 50.0) * 50),
    }


def optimize_route(
    start_coords: tuple[float, float],
    selected_df: pd.DataFrame,
    start_city: str = "Start City",
    luxury_level: str = "Mid-range",
    num_travellers: int = 2,
    config: dict[str, Any] | None = None,
    transport_pref: str = "auto",
) -> tuple[pd.DataFrame, list[dict[str, Any]]]:
    """Order selected destinations via nearest-neighbor + 2-opt refinement from start_coords."""
    cfg = config or load_cost_config()
    if selected_df.empty:
        return selected_df.copy(), []

    df = selected_df.reset_index(drop=True).copy()
    coords = [(float(r["latitude"]), float(r["longitude"])) for _, r in df.iterrows()]

    # Nearest-neighbor initialization
    unvisited = list(range(len(coords)))
    order: list[int] = []
    cur = start_coords
    while unvisited:
        nxt = min(unvisited, key=lambda idx: haversine_km(cur[0], cur[1], coords[idx][0], coords[idx][1]))
        order.append(nxt)
        unvisited.remove(nxt)
        cur = coords[nxt]

    # 2-opt improvement (keeping start_coords fixed)
    if len(order) >= 3:
        improved = True
        while improved:
            improved = False
            best_len = _tour_length(start_coords, [coords[i] for i in order])
            for i in range(len(order) - 1):
                for j in range(i + 1, len(order)):
                    cand = order[:i] + order[i : j + 1][::-1] + order[j + 1 :]
                    cand_len = _tour_length(start_coords, [coords[k] for k in cand])
                    if cand_len + 1e-6 < best_len:
                        order = cand
                        best_len = cand_len
                        improved = True

    ordered_df = df.iloc[order].reset_index(drop=True)
    legs: list[dict[str, Any]] = []
    prev_name = start_city
    prev_state = START_CITY_STATES.get(start_city, "")
    prev_coord = start_coords
    for _, row in ordered_df.iterrows():
        cur_coord = (float(row["latitude"]), float(row["longitude"]))
        dist = haversine_km(prev_coord[0], prev_coord[1], cur_coord[0], cur_coord[1])
        cur_state = str(row.get("state", ""))
        legs.append(
            _estimate_leg(
                prev_name,
                str(row["name"]),
                dist,
                luxury_level,
                num_travellers,
                cfg,
                from_state=prev_state,
                to_state=cur_state,
                transport_pref=transport_pref,
            )
        )
        prev_name = str(row["name"])
        prev_state = cur_state
        prev_coord = cur_coord

    return ordered_df, legs


def check_seasonal_feasibility(ordered_df: pd.DataFrame, month: str) -> list[str]:
    """Return practical seasonal closure, monsoon wildlife, high-altitude AMS & weather advisories."""
    m = month[:3].capitalize()
    warnings: list[str] = []
    seen_ams = False
    for _, row in ordered_df.iterrows():
        nm = str(row["name"])
        st_name = str(row.get("state", ""))
        low = nm.lower()
        cat = str(row.get("category", "")).lower()

        if any(kw in low for kw in WINTER_CLOSED_KEYWORDS) and m in {"Nov", "Dec", "Jan", "Feb", "Mar", "Apr"}:
            if m in {"Nov", "Apr"} and "valley of flowers" not in low and "kedarnath" not in low:
                warnings.append(f"❄️ **{nm}**: Shoulder snow/frost season in {m} — check local pass status & carry thermal layers.")
            elif m in {"Dec", "Jan", "Feb", "Mar"} or "valley of flowers" in low or "kedarnath" in low or "badrinath" in low:
                warnings.append(f"🚧 **{nm}**: Typically closed or heavily snowbound in {m} — verify road/temple opening before booking.")
        if _is_high_altitude(nm, st_name) and not seen_ams:
            warnings.append(f"🫁 **High-Altitude Acclimatization ({st_name})**: Plan 24h gentle rest on arrival to reduce AMS risk (>3,200 m).")
            seen_ams = True
        if cat == "wildlife" and m in {"Jul", "Aug", "Sep"}:
            warnings.append(f"🌧️ **{nm}**: Core safari zones in most Indian national parks close during monsoon ({m}) — confirm buffer-zone permits.")

        best_months = parse_pipe_list(row.get("best_months", ""))
        if best_months and m not in best_months and len(best_months) <= 8:
            warnings.append(f"🌤️ **{nm}**: {m} is outside peak window ({', '.join(best_months[:5])}) — expect warmer, wetter, or off-season conditions.")
    return warnings[:8]


def check_pacing(
    ordered_df: pd.DataFrame,
    legs: list[dict[str, Any]],
    num_days: int,
    config: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Check whether selected places + same-hub grouping + transit + AMS acclimatization fit inside num_days."""
    cfg = config or load_cost_config()
    default_stop_days = float(cfg["pacing_rules"].get("min_days_per_stop_default", 1.5))

    explore_days = 0.0
    has_high_alt = False
    for idx, (_, row) in enumerate(ordered_df.iterrows()):
        rd = float(row.get("recommended_days", default_stop_days) or default_stop_days)
        same_hub = idx < len(legs) and legs[idx].get("same_hub", False) and not legs[idx].get("is_return", False)
        if same_hub:
            explore_days += max(0.5, min(rd * 0.55, 1.0))
        else:
            explore_days += max(0.5, min(rd, 3.0))
        if _is_high_altitude(str(row["name"]), str(row.get("state", ""))):
            has_high_alt = True

    transit_days = sum(1.0 for lg in legs if lg["needs_transit_day"] and not lg.get("is_return", False))
    return_transit = 0.75 if any(lg.get("is_return", False) and lg["needs_transit_day"] for lg in legs) else 0.0
    ams_buffer = 1.0 if has_high_alt else 0.0

    raw_needed = explore_days + transit_days * 0.7 + return_transit + ams_buffer
    min_recommended = max(1, int(math.ceil(raw_needed)))
    too_many_stops = len(ordered_df) > max(1, int(math.floor(num_days * 1.35)))

    if num_days < min_recommended or too_many_stops:
        severity = "overpacked"
        is_overpacked = True
        warning = (
            f"Overpacked itinerary warning: {len(ordered_df)} places plus realistic transit"
            f"{' & acclimatization' if ams_buffer > 0 else ''} need roughly **{min_recommended} days** "
            f"(you chose **{num_days} days**). Consider trimming stop(s) or extending your trip."
        )
    elif num_days == min_recommended:
        severity = "tight"
        is_overpacked = False
        warning = f"Tight but doable pace: {len(ordered_df)} places fit inside {num_days} days with minimal buffer."
    else:
        severity = "ok"
        is_overpacked = False
        warning = f"Relaxed pace: {num_days} days gives comfortable breathing room for {len(ordered_df)} places (minimum ~{min_recommended} days)."

    return {
        "is_overpacked": is_overpacked,
        "severity": severity,
        "min_recommended_days": min_recommended,
        "explore_days_needed": round(explore_days, 1),
        "transit_days_needed": round(transit_days + return_transit, 1),
        "ams_buffer_days": ams_buffer,
        "total_distance_km": round(sum(lg["distance_km"] for lg in legs), 1),
        "warning_message": warning,
    }


def _allocate_days_weighted(ordered_df: pd.DataFrame, legs: list[dict[str, Any]], num_days: int) -> list[int]:
    """Allocate each day (0..num_days-1) to a stop index weighted by recommended_days."""
    stops = ordered_df.to_dict("records")
    n = len(stops)
    if n == 0:
        return []
    weights = []
    for i, s in enumerate(stops):
        w = max(0.6, min(float(s.get("recommended_days", 1.5) or 1.5), 3.0))
        if i < len(legs) and legs[i].get("same_hub", False) and not legs[i].get("is_return", False):
            w *= 0.65
        weights.append(w)
    total_w = sum(weights)
    if num_days <= n:
        return [min(n - 1, int(d * n / num_days)) for d in range(num_days)]

    # Start with >=1 day per stop, distribute extra days to highest-weight stops
    counts = [1] * n
    remaining = num_days - n
    ideal = [w / total_w * num_days for w in weights]
    while remaining > 0:
        best_i = max(range(n), key=lambda idx: ideal[idx] - counts[idx])
        counts[best_i] += 1
        remaining -= 1
    schedule: list[int] = []
    for idx, c in enumerate(counts):
        schedule.extend([idx] * c)
    return schedule[:num_days]


def _compute_cost_breakdown(
    ordered_df: pd.DataFrame,
    legs: list[dict[str, Any]],
    day_stop_indices: list[int],
    month: str,
    num_days: int,
    num_travellers: int,
    luxury_level: str,
    cfg: dict[str, Any],
) -> dict[str, Any]:
    ff_col = get_monthly_footfall_col(month)
    spec = cfg["luxury_levels"][luxury_level]
    rooms = max(1, math.ceil(num_travellers / int(spec.get("room_sharing_divisor", 2))))
    vehicles = max(1, math.ceil(num_travellers / int(spec.get("local_cab_sharing_cap", 4))))

    transport_min = sum(lg["cost_min"] for lg in legs)
    transport_max = sum(lg["cost_max"] for lg in legs)

    stay_min = stay_max = 0
    food_min = food_max = 0
    local_min = local_max = 0
    act_min = act_max = 0

    nights = max(0, num_days - 1)
    stops = ordered_df.to_dict("records")
    for d in range(num_days):
        s_idx = day_stop_indices[d] if d < len(day_stop_indices) else min(len(stops) - 1, int(d * len(stops) / num_days))
        stop = stops[s_idx]
        ff_lv = int(stop.get(ff_col, 3))
        tier = str(stop.get("city_tier", "tier_2_tourist_hub"))
        daily = get_daily_cost_range(luxury_level, tier, ff_lv, cfg)

        if d < nights:
            stay_min += daily["stay_per_room"][0] * rooms
            stay_max += daily["stay_per_room"][1] * rooms
        food_min += daily["food_per_person"][0] * num_travellers
        food_max += daily["food_per_person"][1] * num_travellers
        local_min += daily["local_travel_per_vehicle"][0] * vehicles
        local_max += daily["local_travel_per_vehicle"][1] * vehicles
        act_min += daily["activities_per_person"][0] * num_travellers
        act_max += daily["activities_per_person"][1] * num_travellers

    asi_fee_indian = int(cfg["asi_official_entry_fees_inr"]["other_ticketed_indian"])
    asi_stops = sum(1 for s in stops if str(s.get("footfall_status")) == "official" and "ASI" in str(s.get("footfall_source", "")))
    if asi_stops > 0:
        act_min += asi_stops * asi_fee_indian * num_travellers
        act_max += asi_stops * asi_fee_indian * num_travellers

    total_min = transport_min + stay_min + food_min + local_min + act_min
    total_max = transport_max + stay_max + food_max + local_max + act_max

    return {
        "transport": {"min": int(transport_min), "max": int(transport_max)},
        "stay": {"min": int(stay_min), "max": int(stay_max)},
        "food": {"min": int(food_min), "max": int(food_max)},
        "local_travel": {"min": int(local_min), "max": int(local_max)},
        "activities": {"min": int(act_min), "max": int(act_max)},
        "total_min": int(total_min),
        "total_max": int(total_max),
        "per_person_min": int(round(total_min / max(1, num_travellers))),
        "per_person_max": int(round(total_max / max(1, num_travellers))),
        "rooms_assumed": rooms,
        "vehicles_assumed": vehicles,
        "nights_assumed": nights,
        "cost_status": str(cfg.get("cost_status", "estimated")),
        "cost_source": "Calculated from config/cost_assumptions.yaml (terrain circuity + driver/toll + airport transfers) + official ASI fees",
    }


def _itinerary_to_csv(day_plan: list[dict[str, Any]], cost_breakdown: dict[str, Any], meta: dict[str, Any]) -> str:
    rows = []
    for dp in day_plan:
        rows.append({
            "Section": "Itinerary",
            "Day": f"Day {dp['day']}",
            "Stop": dp["stop_name"],
            "State": dp["state"],
            "Type": dp["day_type"],
            "Morning": dp["morning"],
            "Afternoon": dp["afternoon"],
            "Evening": dp["evening"],
            "Crowd_Advisory": dp["crowd_advisory"],
            "Nearby_Food_Stay": dp["nearby_food_stay"],
            "Cost_Category": "",
            "Min_INR": "",
            "Max_INR": "",
            "Provenance": dp["provenance_note"],
        })
    for key, label in [
        ("transport", "Intercity Transport (incl. return if selected)"),
        ("stay", f"Stay ({cost_breakdown['nights_assumed']} nights, {cost_breakdown['rooms_assumed']} room(s))"),
        ("food", "Food & Dining"),
        ("local_travel", f"Local Travel ({cost_breakdown['vehicles_assumed']} vehicle(s))"),
        ("activities", "Activities & Entry Tickets"),
    ]:
        rows.append({
            "Section": "Cost_Breakdown",
            "Day": "",
            "Stop": f"{meta['travellers']} traveller(s) / {meta['luxury_level']}",
            "State": "",
            "Type": meta["month"],
            "Morning": "",
            "Afternoon": "",
            "Evening": "",
            "Crowd_Advisory": "",
            "Nearby_Food_Stay": "",
            "Cost_Category": label,
            "Min_INR": cost_breakdown[key]["min"],
            "Max_INR": cost_breakdown[key]["max"],
            "Provenance": cost_breakdown["cost_status"].upper(),
        })
    rows.append({
        "Section": "Cost_Total",
        "Day": "",
        "Stop": f"Total Trip ({meta['days']} days, {meta['travellers']} pax)",
        "State": "",
        "Type": meta["luxury_level"],
        "Morning": "",
        "Afternoon": "",
        "Evening": "",
        "Crowd_Advisory": "",
        "Nearby_Food_Stay": "",
        "Cost_Category": "TOTAL",
        "Min_INR": cost_breakdown["total_min"],
        "Max_INR": cost_breakdown["total_max"],
        "Provenance": cost_breakdown["cost_source"],
    })
    buf = io.StringIO()
    pd.DataFrame(rows).to_csv(buf, index=False)
    return buf.getvalue()


def build_itinerary(
    start_city: str,
    selected_df: pd.DataFrame,
    month: str,
    num_days: int,
    num_travellers: int,
    luxury_level: str,
    config: dict[str, Any] | None = None,
    osm_df: pd.DataFrame | None = None,
    destinations_df: pd.DataFrame | None = None,
    return_to_start: bool = True,
    transport_pref: str = "auto",
) -> dict[str, Any]:
    """Generate realistic route, return leg, hotel base nights, seasonal warnings, distinct itinerary & costs."""
    cfg = config or load_cost_config()
    m_abbr = month[:3].capitalize()
    ff_col = get_monthly_footfall_col(m_abbr)
    num_days = max(1, int(num_days))
    num_travellers = max(1, int(num_travellers))

    start_coords = resolve_start_coords(start_city, destinations_df)
    ordered_df, outbound_legs = optimize_route(
        start_coords,
        selected_df,
        start_city=start_city,
        luxury_level=luxury_level,
        num_travellers=num_travellers,
        config=cfg,
        transport_pref=transport_pref,
    )

    all_legs = list(outbound_legs)
    return_leg: dict[str, Any] | None = None
    if return_to_start and not ordered_df.empty:
        last_row = ordered_df.iloc[-1]
        last_coord = (float(last_row["latitude"]), float(last_row["longitude"]))
        ret_straight = haversine_km(last_coord[0], last_coord[1], start_coords[0], start_coords[1])
        if ret_straight > 35.0:
            return_leg = _estimate_leg(
                str(last_row["name"]),
                start_city,
                ret_straight,
                luxury_level,
                num_travellers,
                cfg,
                from_state=str(last_row.get("state", "")),
                to_state=START_CITY_STATES.get(start_city, ""),
                transport_pref=transport_pref,
                is_return=True,
            )
            all_legs.append(return_leg)

    pacing = check_pacing(ordered_df, all_legs, num_days, cfg)
    season_warnings = check_seasonal_feasibility(ordered_df, m_abbr)
    day_stop_indices = _allocate_days_weighted(ordered_df, outbound_legs, num_days)
    cost_breakdown = _compute_cost_breakdown(
        ordered_df, all_legs, day_stop_indices, m_abbr, num_days, num_travellers, luxury_level, cfg
    )

    # Hotel base nights grouped by hub
    hotel_stay_plan: list[dict[str, Any]] = []
    stops = ordered_df.to_dict("records")
    nights = max(0, num_days - 1)
    if stops and nights > 0:
        hub_map: dict[str, dict[str, Any]] = {}
        hub_order: list[str] = []
        for d in range(nights):
            s = stops[day_stop_indices[d]]
            hub_key = _hub_label_for_stop(str(s["name"]), str(s["state"]))
            if hub_key not in hub_map:
                hub_map[hub_key] = {"hub_name": hub_key, "state": str(s["state"]), "nights": 0}
                hub_order.append(hub_key)
            hub_map[hub_key]["nights"] += 1
        hotel_stay_plan = [hub_map[k] for k in hub_order]

    # Cache nearby venues per stop so multi-day stays rotate distinct dining/stay picks
    stop_venues_cache: dict[int, list[dict[str, Any]]] = {}
    if osm_df is not None and not osm_df.empty:
        for i, stop in enumerate(stops):
            near = get_nearby_osm_pois(
                float(stop["latitude"]),
                float(stop["longitude"]),
                osm_df,
                radius_km=22.0,
                limit=8,
                sort_by="rating",
            )
            v_list = []
            for _, nr in near.iterrows():
                v_list.append({
                    "name": str(nr["name"]),
                    "state": str(nr.get("state") or stop["state"]),
                    "category": str(nr["category"]),
                    "rating_score": float(nr.get("rating_score", 3.7) or 3.7),
                    "latitude": float(nr["latitude"]),
                    "longitude": float(nr["longitude"]),
                })
            stop_venues_cache[i] = v_list

    day_plan: list[dict[str, Any]] = []
    stop_day_counter: dict[int, int] = {}
    if stops:
        for d in range(1, num_days + 1):
            stop_idx = day_stop_indices[d - 1]
            stop = stops[stop_idx]
            day_at_stop = stop_day_counter.get(stop_idx, 0) + 1
            stop_day_counter[stop_idx] = day_at_stop
            is_first_at_stop = day_at_stop == 1
            is_final_day = d == num_days
            leg = outbound_legs[stop_idx] if is_first_at_stop and stop_idx < len(outbound_legs) else None

            ff_lv = int(stop.get(ff_col, 3))
            crowd_adv = (
                f"Peak ({ff_lv}/5) — book tickets & stays early" if ff_lv >= 5
                else (f"Busy ({ff_lv}/5) — arrive early" if ff_lv == 4 else f"Comfortable ({ff_lv}/5)")
            )
            bt = str(stop.get("best_time_of_day", "") or "").strip()
            qt = str(stop.get("least_crowded_time", "") or "").strip()
            all_near = stop_venues_cache.get(stop_idx, [])
            offset = (day_at_stop - 1) * 2
            day_venues = all_near[offset : offset + 3] if all_near[offset : offset + 3] else all_near[:3]
            nearby_txt = (
                ", ".join(f"{v['name']} ({v['category']}, ⭐{v['rating_score']:.1f})" for v in day_venues)
                if day_venues else "Use Explore page for nearby venues"
            )
            primary_venue = day_venues[0]["name"] if day_venues else f"local favourites in {stop['state']}"

            high_alt_first = is_first_at_stop and _is_high_altitude(str(stop["name"]), str(stop.get("state", "")))

            if is_final_day and return_leg is not None:
                day_type = "Explore + Return"
                morning = f"Leisurely breakfast, final souvenir walk & hotel check-out around {stop['name']}."
                afternoon = (
                    f"Depart {return_leg['from_name']} → {return_leg['to_name']} via "
                    f"{return_leg['recommended_mode']} ({return_leg['distance_km']:.0f} km, ~{return_leg['est_hours']} hrs)."
                )
                evening = f"Arrive back in {start_city} — trip complete!"
            elif leg and leg["distance_km"] > 35 and not leg.get("same_hub", False) and leg["needs_transit_day"]:
                day_type = "Transit & Arrival"
                morning = (
                    f"Depart {leg['from_name']} → {stop['name']} via {leg['recommended_mode']} "
                    f"({leg['distance_km']:.0f} km, ~{leg['est_hours']} hrs door-to-door)."
                )
                if high_alt_first:
                    afternoon = f"Hotel check-in, hydrate well & take it easy to acclimatize at high altitude around {stop['name']}."
                    evening = f"Light sunset stroll, warm local soup/dinner at {primary_venue} & early rest."
                else:
                    afternoon = f"Check in to your stay, freshen up & take an easy orientation walk near {stop['name']}."
                    evening = f"Unwind at sunset viewpoint and dine at {primary_venue}."
            elif leg and leg["distance_km"] > 35 and not leg.get("same_hub", False):
                day_type = "Travel + Orientation"
                morning = (
                    f"Travel {leg['from_name']} → {stop['name']} via {leg['recommended_mode']} "
                    f"({leg['distance_km']:.0f} km, ~{leg['est_hours']} hrs)."
                )
                afternoon = f"Lunch & first look around {stop['name']} — {str(stop['description'])[:105]}"
                evening = f"Golden-hour viewpoint, local bazaar stroll & dinner at {primary_venue}."
            elif day_at_stop == 1 or (day_at_stop == 2 and high_alt_first):
                day_type = "Signature Highlight"
                morning = (
                    f"Beat-the-crowd entry at {stop['name']} ({bt or 'early morning'})"
                    + (f" — quietest window: {qt}." if qt else ".")
                )
                afternoon = f"Regional lunch & deep dive into {stop['category']} sights — {str(stop['description'])[:110]}"
                evening = f"Sunset deck, artisan markets & top-rated dining at {primary_venue}."
            elif day_at_stop == 2:
                day_type = "Culture & Slow Explore"
                morning = f"Start slow with a heritage walk, café breakfast & secondary viewpoints around {stop['name']}."
                afternoon = f"Guided local experience, craft workshops or scenic nearby excursion around {stop['state']}."
                evening = f"Evening promenade, nightlife/local treats & dinner at {primary_venue}."
            else:
                day_type = "Day Trip & Unwind"
                morning = f"Take a relaxed half-day excursion or hidden-gem loop within 30 km of {stop['name']}."
                afternoon = f"Long regional lunch, free time for photography, shopping or spa/rest before peak afternoon sun."
                evening = f"Farewell sunset spot & dinner at {primary_venue}."

            prov = f"Footfall: {str(stop['footfall_status']).upper()} | Cost: {cost_breakdown['cost_status'].upper()}"
            day_plan.append({
                "day": d,
                "stop_name": str(stop["name"]),
                "state": str(stop["state"]),
                "stop_lat": float(stop["latitude"]),
                "stop_lon": float(stop["longitude"]),
                "day_type": day_type,
                "morning": morning,
                "afternoon": afternoon,
                "evening": evening,
                "crowd_advisory": crowd_adv,
                "nearby_food_stay": nearby_txt,
                "nearby_venues": day_venues,
                "provenance_note": prov,
            })

    meta = {"start_city": start_city, "month": m_abbr, "days": num_days, "travellers": num_travellers, "luxury_level": luxury_level}
    csv_export = _itinerary_to_csv(day_plan, cost_breakdown, meta)

    return {
        "start_city": start_city,
        "start_coords": start_coords,
        "ordered_places": ordered_df,
        "legs": all_legs,
        "outbound_legs": outbound_legs,
        "return_leg": return_leg,
        "return_to_start": return_to_start,
        "hotel_stay_plan": hotel_stay_plan,
        "season_warnings": season_warnings,
        "pacing": pacing,
        "day_plan": day_plan,
        "cost_breakdown": cost_breakdown,
        "csv_export": csv_export,
    }
