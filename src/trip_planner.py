"""Route optimization, pacing checks, day-wise itinerary generation, and cost modeling."""

from __future__ import annotations

import io
import math
from typing import Any

import pandas as pd

from src.config_loader import get_daily_cost_range, load_cost_config
from src.data_loader import get_monthly_footfall_col, haversine_km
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


def resolve_start_coords(start_city: str, destinations_df: pd.DataFrame | None = None) -> tuple[float, float]:
    if start_city in START_CITIES:
        return START_CITIES[start_city]
    if destinations_df is not None and not destinations_df.empty:
        hit = destinations_df[destinations_df["name"].astype(str).str.lower() == start_city.strip().lower()]
        if not hit.empty:
            return float(hit.iloc[0]["latitude"]), float(hit.iloc[0]["longitude"])
    return START_CITIES["New Delhi"]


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
    dist_km: float,
    luxury_level: str,
    num_travellers: int,
    cfg: dict[str, Any],
) -> dict[str, Any]:
    tc = cfg["intercity_transport"]
    bands = tc["bands"]
    speeds = tc["speeds"]
    rates = tc["rates_inr"]
    max_transit_hrs = float(cfg["pacing_rules"]["max_transit_hours_without_transit_day"])

    if dist_km <= 25:
        mode = "Local road / cab"
        est_hrs = max(0.5, dist_km / 30.0)
        lo_total = hi_total = 0.0  # covered by local_travel bucket
    elif dist_km <= float(bands["short_road_max_km"]):
        mode = "Road / AC cab"
        est_hrs = round(dist_km / float(speeds["road_kmh"]), 1)
        rspec = rates["road_per_km"][luxury_level]
        if rspec.get("shared_vehicle"):
            vehicles = max(1, math.ceil(num_travellers / 4))
            lo_total = dist_km * float(rspec["min"]) * vehicles
            hi_total = dist_km * float(rspec["max"]) * vehicles
        else:
            lo_total = dist_km * float(rspec["min"]) * num_travellers
            hi_total = dist_km * float(rspec["max"]) * num_travellers
    elif dist_km <= float(bands["medium_train_max_km"]):
        mode = "Train (Express / Vande Bharat)"
        est_hrs = round(dist_km / float(speeds["train_kmh"]), 1)
        tspec = rates["train_per_leg"][luxury_level]
        lo_total = (float(tspec["base_min"]) + dist_km * float(tspec["per_km_min"])) * num_travellers
        hi_total = (float(tspec["base_max"]) + dist_km * float(tspec["per_km_max"])) * num_travellers
    else:
        mode = "Flight"
        est_hrs = round(float(speeds["flight_fixed_hrs"]) + dist_km / float(speeds["flight_speed_kmh"]), 1)
        fspec = rates["flight_per_leg_per_person"][luxury_level]
        lo_total = float(fspec["min"]) * num_travellers
        hi_total = float(fspec["max"]) * num_travellers

    return {
        "from_name": from_name,
        "to_name": to_name,
        "distance_km": round(dist_km, 1),
        "recommended_mode": mode,
        "est_hours": round(est_hrs, 1),
        "needs_transit_day": bool(est_hrs >= max_transit_hrs),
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
    prev_coord = start_coords
    for _, row in ordered_df.iterrows():
        cur_coord = (float(row["latitude"]), float(row["longitude"]))
        dist = haversine_km(prev_coord[0], prev_coord[1], cur_coord[0], cur_coord[1])
        legs.append(_estimate_leg(prev_name, str(row["name"]), dist, luxury_level, num_travellers, cfg))
        prev_name = str(row["name"])
        prev_coord = cur_coord

    return ordered_df, legs


def check_pacing(
    ordered_df: pd.DataFrame,
    legs: list[dict[str, Any]],
    num_days: int,
    config: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Check whether selected places + transit legs realistically fit inside num_days."""
    cfg = config or load_cost_config()
    default_stop_days = float(cfg["pacing_rules"].get("min_days_per_stop_default", 1.5))

    explore_days = 0.0
    for _, row in ordered_df.iterrows():
        rd = float(row.get("recommended_days", default_stop_days) or default_stop_days)
        explore_days += max(0.5, min(rd, 3.0))

    transit_days = sum(1.0 for lg in legs if lg["needs_transit_day"])
    raw_needed = explore_days + transit_days * 0.75
    min_recommended = max(1, int(math.ceil(raw_needed)))
    too_many_stops = len(ordered_df) > max(1, int(math.floor(num_days * 1.25)))

    if num_days < min_recommended or too_many_stops:
        severity = "overpacked"
        is_overpacked = True
        warning = (
            f"Overpacked itinerary warning: {len(ordered_df)} places plus transit need roughly "
            f"**{min_recommended} days** (you chose **{num_days} days**). Consider removing "
            f"{max(1, len(ordered_df) - max(1, num_days - int(transit_days)))} stop(s) or extending your trip."
        )
    elif num_days == min_recommended:
        severity = "tight"
        is_overpacked = False
        warning = f"Tight but doable pace: {len(ordered_df)} places fit comfortably in {num_days} days with minimal buffer."
    else:
        severity = "ok"
        is_overpacked = False
        warning = f"Relaxed pace: {num_days} days gives comfortable breathing room for {len(ordered_df)} places (minimum ~{min_recommended} days)."

    return {
        "is_overpacked": is_overpacked,
        "severity": severity,
        "min_recommended_days": min_recommended,
        "explore_days_needed": round(explore_days, 1),
        "transit_days_needed": round(transit_days, 1),
        "total_distance_km": round(sum(lg["distance_km"] for lg in legs), 1),
        "warning_message": warning,
    }


def _compute_cost_breakdown(
    ordered_df: pd.DataFrame,
    legs: list[dict[str, Any]],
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

    # Transport: outbound legs + estimated return leg back to start city if > 25 km
    transport_min = sum(lg["cost_min"] for lg in legs)
    transport_max = sum(lg["cost_max"] for lg in legs)

    stay_min = stay_max = 0
    food_min = food_max = 0
    local_min = local_max = 0
    act_min = act_max = 0

    nights = max(0, num_days - 1)
    # Allocate days across ordered stops proportionally
    stops = ordered_df.to_dict("records")
    for d in range(num_days):
        stop = stops[min(len(stops) - 1, int(d * len(stops) / num_days))]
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

    # Add official ASI monument fees cleanly where stops are official ASI monuments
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
        "cost_source": "Calculated from config/cost_assumptions.yaml + official ASI entry fees where applicable",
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
        ("transport", "Intercity Transport"),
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
) -> dict[str, Any]:
    """Generate complete optimized route, pacing warning, day-wise itinerary, cost split & CSV."""
    cfg = config or load_cost_config()
    m_abbr = month[:3].capitalize()
    ff_col = get_monthly_footfall_col(m_abbr)
    num_days = max(1, int(num_days))
    num_travellers = max(1, int(num_travellers))

    start_coords = resolve_start_coords(start_city, destinations_df)
    ordered_df, legs = optimize_route(
        start_coords, selected_df, start_city=start_city, luxury_level=luxury_level, num_travellers=num_travellers, config=cfg
    )
    pacing = check_pacing(ordered_df, legs, num_days, cfg)
    cost_breakdown = _compute_cost_breakdown(ordered_df, legs, m_abbr, num_days, num_travellers, luxury_level, cfg)

    stops = ordered_df.to_dict("records")
    day_plan: list[dict[str, Any]] = []

    if stops:
        # Assign each day to a stop along the route in order
        for d in range(1, num_days + 1):
            stop_idx = min(len(stops) - 1, int((d - 1) * len(stops) / num_days))
            stop = stops[stop_idx]
            prev_stop_idx = -1 if d == 1 else min(len(stops) - 1, int((d - 2) * len(stops) / num_days))
            is_arrival_day = stop_idx != prev_stop_idx
            leg = legs[stop_idx] if is_arrival_day and stop_idx < len(legs) else None

            ff_lv = int(stop.get(ff_col, 3))
            crowd_adv = (
                f"Peak ({ff_lv}/5) — book tickets & stays early" if ff_lv >= 5
                else (f"Busy ({ff_lv}/5) — start mornings early" if ff_lv == 4 else f"Comfortable ({ff_lv}/5)")
            )

            nearby_txt = "Use Explore page for nearby venues"
            nearby_venues: list[dict[str, Any]] = []
            if osm_df is not None and not osm_df.empty:
                near = get_nearby_osm_pois(
                    float(stop["latitude"]),
                    float(stop["longitude"]),
                    osm_df,
                    radius_km=20.0,
                    limit=3,
                    sort_by="rating",
                )
                if not near.empty:
                    parts = []
                    for _, nr in near.iterrows():
                        r_val = float(nr.get("rating_score", 3.7) or 3.7)
                        parts.append(f"{nr['name']} ({nr['category']}, ⭐{r_val:.1f})")
                        nearby_venues.append({
                            "name": str(nr["name"]),
                            "state": str(nr.get("state") or stop["state"]),
                            "category": str(nr["category"]),
                            "rating_score": r_val,
                            "latitude": float(nr["latitude"]),
                            "longitude": float(nr["longitude"]),
                        })
                    nearby_txt = ", ".join(parts)

            if leg and leg["distance_km"] > 25:
                day_type = "Transit + Explore" if leg["needs_transit_day"] else "Travel + Sightseeing"
                morning = f"Depart {leg['from_name']} → {stop['name']} via {leg['recommended_mode']} ({leg['distance_km']:.0f} km, ~{leg['est_hours']} hrs)"
            else:
                day_type = "Explore"
                morning = f"Explore {stop['name']} ({stop['category']}) at relaxed pace; ideal early light"

            afternoon = f"Local lunch & key landmarks around {stop['name']} — {str(stop['description'])[:110]}"
            evening = (
                f"Unwind at scenic viewpoints, local markets, or dining spots near {stop['name']} ({stop['state']})"
                if stop["category"] not in {"pubs", "clubs"}
                else f"Enjoy evening nightlife & dining at {stop['name']}"
            )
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
                "nearby_venues": nearby_venues,
                "provenance_note": prov,
            })

    meta = {"start_city": start_city, "month": m_abbr, "days": num_days, "travellers": num_travellers, "luxury_level": luxury_level}
    csv_export = _itinerary_to_csv(day_plan, cost_breakdown, meta)

    return {
        "start_city": start_city,
        "start_coords": start_coords,
        "ordered_places": ordered_df,
        "legs": legs,
        "pacing": pacing,
        "day_plan": day_plan,
        "cost_breakdown": cost_breakdown,
        "csv_export": csv_export,
    }
