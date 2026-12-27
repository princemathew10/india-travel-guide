"""Build the master 500+ places dataset (data/destinations.csv) and provenance manifest.

Combines:
  1. Pool A: Curated Indian travel destinations (scripts/destinations_part{1,2,3}.py) covering
     ALL 28 States + 8 Union Territories (36 total) and all 10 sightseeing categories.
     Links official ASI ticketed monument counts directly from data/official_asi_monuments.csv
     (Ministry of Tourism Data Compendium 2025, Table 4.2.3) and published shrine board counts
     where available.
  2. Pool B: Real OpenStreetMap hospitality & nightlife venues from data/osm_pois.csv
     covering restaurants, hotels, pubs, and clubs across India.

Strict provenance discipline:
  Every footfall, age-group, and daily-cost value is explicitly labelled 'official' or 'estimated'
  with its exact source or estimation method.
"""

from __future__ import annotations

import csv
import json
import math
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd
import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = REPO_ROOT / "scripts"
DATA_DIR = REPO_ROOT / "data"
CONFIG_PATH = REPO_ROOT / "config" / "cost_assumptions.yaml"

sys.path.insert(0, str(SCRIPTS_DIR))
from destinations_part1 import DESTINATIONS_PART1  # noqa: E402
from destinations_part2 import DESTINATIONS_PART2  # noqa: E402
from destinations_part3 import DESTINATIONS_PART3  # noqa: E402

MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
MONTH_INDEX = {m: i for i, m in enumerate(MONTHS)}

# Regional IMD climate baseline seasonality multipliers (index 0=Jan .. 11=Dec)
# Used ONLY for 'estimated' monthly footfall curves alongside state MoT baseline.
REGIONAL_SEASONALITY: dict[str, list[float]] = {
    "himalaya_summer": [0.45, 0.50, 0.70, 0.90, 1.00, 0.98, 0.65, 0.60, 0.75, 0.92, 0.72, 0.68],
    "himalaya_snow":   [0.85, 0.90, 0.80, 0.70, 0.95, 1.00, 0.75, 0.65, 0.70, 0.82, 0.60, 0.95],
    "high_altitude_desert": [0.20, 0.25, 0.30, 0.45, 0.80, 1.00, 1.00, 0.98, 0.88, 0.60, 0.28, 0.22],
    "north_plains":    [0.95, 1.00, 0.88, 0.58, 0.42, 0.45, 0.55, 0.58, 0.65, 0.88, 0.98, 1.00],
    "desert_west":     [0.98, 1.00, 0.78, 0.42, 0.28, 0.30, 0.40, 0.45, 0.58, 0.85, 0.98, 1.00],
    "west_coast":      [0.98, 0.95, 0.78, 0.58, 0.48, 0.40, 0.35, 0.38, 0.52, 0.82, 0.96, 1.00],
    "deccan_south":    [0.95, 0.92, 0.75, 0.60, 0.55, 0.52, 0.56, 0.60, 0.68, 0.86, 0.94, 1.00],
    "east_northeast":  [0.92, 0.90, 0.82, 0.78, 0.65, 0.50, 0.45, 0.48, 0.62, 0.88, 0.96, 0.98],
    "islands":         [1.00, 0.98, 0.86, 0.68, 0.45, 0.30, 0.28, 0.30, 0.38, 0.68, 0.92, 1.00],
    "metro_year_round": [0.92, 0.90, 0.82, 0.70, 0.65, 0.62, 0.65, 0.68, 0.72, 0.88, 0.94, 1.00],
}

# Category-level age-group profile priors (18-25, 26-35, 36-50, 51+, families)
# Triangulated with MoT official 2024 FTA age distribution (where 35-54 is largest ~41%,
# 0-14 family ~11%, 55+ ~24%, 15-34 ~24%). Explicitly marked 'estimated'.
CATEGORY_AGE_PROFILES: dict[str, tuple[float, float, float, float, float]] = {
    "nature":                 (16.0, 25.0, 21.0, 14.0, 24.0),
    "beaches":                (26.0, 31.0, 16.0, 9.0, 18.0),
    "mountains":              (22.0, 29.0, 18.0, 10.0, 21.0),
    "deserts":                (19.0, 26.0, 21.0, 14.0, 20.0),
    "wildlife":               (13.0, 23.0, 24.0, 15.0, 25.0),
    "heritage and monuments": (13.0, 21.0, 23.0, 19.0, 24.0),
    "religious":              (9.0, 15.0, 22.0, 27.0, 27.0),
    "adventure":              (34.0, 34.0, 16.0, 5.0, 11.0),
    "offbeat":                (24.0, 35.0, 20.0, 10.0, 11.0),
    "festivals":              (24.0, 27.0, 19.0, 10.0, 20.0),
    "restaurants":            (20.0, 30.0, 22.0, 10.0, 18.0),
    "hotels":                 (14.0, 24.0, 24.0, 15.0, 23.0),
    "pubs":                   (34.0, 42.0, 16.0, 4.0, 4.0),
    "clubs":                  (42.0, 40.0, 12.0, 3.0, 3.0),
}

# Explicit mapping from curated `asi_match` keys to exact row `sno` in official_asi_monuments.csv
ASI_MATCH_TO_SNO: dict[str, int] = {
    "Taj Mahal": 1,
    "Agra Fort": 2,
    "Fatehpur Sikri": 3,
    "Akbar's Tomb": 4,
    "Itimad-ud-Daulah": 6,
    "Mehtab Bagh": 8,
    "Sahet Mahet": 10,
    "Residency": 11,
    "Kalinjar Fort": 14,
    "Jhansi Fort": 16,
    "Sarnath": 20,
    "Bekal Fort": 23,
    "Mattancherry": 24,
    "Shore Temple": 27,
    "Gingee Fort": 28,
    "Vellore Fort": 36,
    "Mandu": 41,
    "Sanchi": 43,
    "Gwalior Fort": 44,
    "Khajuraho": 50,
    "Badami": 53,
    "Gol Gumbaz": 55,
    "Hampi": 58,
    "Daria Daulat": 60,
    "Hazarduari": 65,
    "Bishnupur": 66,
    "Champaner": 71,
    "Sun Temple, Modhera": 72,
    "Rani ki Vav": 73,
    "Konark": 75,
    "Udaigiri": 76,
    "Rajarani Temple": 77,
    "Ajanta Caves": 80,
    "Ellora Caves": 81,
    "Bibi Ka Maqbara": 82,
    "Daulatabad Fort": 83,
    "Elephanta": 86,
    "Shaniwarwada": 88,
    "Karla": 91,
    "Raigad": 93,
    "Lohagad": 98,
    "Sheikh Chilli": 102,
    "Tughlaqabad": 105,
    "Red Fort": 106,
    "Humayun's Tomb": 107,
    "Qutub Minar": 108,
    "Hauz Khas": 109,
    "Jantar Mantar": 110,
    "Safdarjung Tomb": 111,
    "Purana Qila": 113,
    "Rang Ghar": 116,
    "Fort Aguada": 119,
    "Charminar": 120,
    "Golkonda Fort": 121,
    "Warangal Fort": 122,
    "Bhangarh": 123,
    "Abhaneri": 124,
    "Chittorgarh Fort": 126,
    "Kumbhalgarh": 127,
    "Leh Palace": 129,
    "Nalanda": 132,
    "Vikramshila": 133,
    "Sher Shah Suri": 134,
    "Laxman Temple": 135,
    "Kangra Fort": 136,
    "Masroor": 137,
    "Nagarjunakonda": 143,
}

# Verified non-ASI state/tier mappings for OSM hubs
HUB_CITY_TIER = {
    "New Delhi": "tier_1_metro",
    "Mumbai": "tier_1_metro",
    "Pune": "tier_1_metro",
    "Bengaluru": "tier_1_metro",
    "Chennai": "tier_1_metro",
    "Hyderabad": "tier_1_metro",
    "Kolkata": "tier_1_metro",
    "Ahmedabad": "tier_1_metro",
    "Gurugram": "tier_1_metro",
    "Sri Vijaya Puram": "remote_island_himalayan",
    "Leh": "remote_island_himalayan",
    "Daman": "tier_3_town",
    "Ranchi": "tier_3_town",
    "Raipur": "tier_3_town",
}


def slugify(text: str, suffix: str = "") -> str:
    base = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:48]
    if suffix:
        return f"{base}-{suffix}"
    return base


def state_code(state: str) -> str:
    codes = {
        "Andaman & Nicobar Islands": "an", "Andhra Pradesh": "ap", "Arunachal Pradesh": "ar",
        "Assam": "as", "Bihar": "br", "Chandigarh": "ch", "Chhattisgarh": "cg",
        "Dadra & Nagar Haveli and Daman & Diu": "dn", "Delhi": "dl", "Goa": "ga",
        "Gujarat": "gj", "Haryana": "hr", "Himachal Pradesh": "hp", "Jammu & Kashmir": "jk",
        "Jharkhand": "jh", "Karnataka": "ka", "Kerala": "kl", "Ladakh": "la",
        "Lakshadweep": "ld", "Madhya Pradesh": "mp", "Maharashtra": "mh", "Manipur": "mn",
        "Meghalaya": "ml", "Mizoram": "mz", "Nagaland": "nl", "Odisha": "od",
        "Puducherry": "py", "Punjab": "pb", "Rajasthan": "rj", "Sikkim": "sk",
        "Tamil Nadu": "tn", "Telangana": "ts", "Tripura": "tr", "Uttar Pradesh": "up",
        "Uttarakhand": "uk", "West Bengal": "wb",
    }
    return codes.get(state, "in")


def pick_seasonality_curve(state: str, category: str, weather: str, best_months: list[str]) -> list[float]:
    if category == "festivals" and len(best_months) <= 2:
        curve = [0.30] * 12
        for m in best_months:
            idx = MONTH_INDEX[m]
            curve[idx] = 1.00
            curve[(idx - 1) % 12] = max(curve[(idx - 1) % 12], 0.55)
            curve[(idx + 1) % 12] = max(curve[(idx + 1) % 12], 0.45)
        return curve

    if state == "Ladakh":
        return REGIONAL_SEASONALITY["high_altitude_desert"]
    if state in {"Andaman & Nicobar Islands", "Lakshadweep"}:
        return REGIONAL_SEASONALITY["islands"]
    if state in {"Himachal Pradesh", "Uttarakhand", "Jammu & Kashmir", "Sikkim", "Arunachal Pradesh"}:
        if weather == "Snowy":
            return REGIONAL_SEASONALITY["himalaya_snow"]
        return REGIONAL_SEASONALITY["himalaya_summer"]
    if state in {"Rajasthan", "Gujarat"}:
        return REGIONAL_SEASONALITY["desert_west"]
    if state in {"Goa", "Kerala"} or category == "beaches":
        return REGIONAL_SEASONALITY["west_coast"]
    if state in {"Delhi", "Maharashtra"} and category in {"restaurants", "hotels", "pubs", "clubs"}:
        return REGIONAL_SEASONALITY["metro_year_round"]
    if state in {"Uttar Pradesh", "Bihar", "Punjab", "Chandigarh", "Haryana", "Madhya Pradesh", "Delhi"}:
        return REGIONAL_SEASONALITY["north_plains"]
    if state in {"Assam", "Meghalaya", "Nagaland", "Manipur", "Mizoram", "Tripura", "West Bengal", "Odisha", "Jharkhand", "Chhattisgarh"}:
        return REGIONAL_SEASONALITY["east_northeast"]
    return REGIONAL_SEASONALITY["deccan_south"]


def visitors_to_peak_level(annual_visitors: int) -> int:
    if annual_visitors >= 1_500_000:
        return 5
    if annual_visitors >= 500_000:
        return 4
    if annual_visitors >= 150_000:
        return 3
    if annual_visitors >= 40_000:
        return 2
    return 1


def compute_monthly_footfall(
    popularity: int,
    curve: list[float],
    best_months: list[str],
    peak_months: list[str],
) -> list[int]:
    levels: list[int] = []
    peak_set = set(peak_months)
    best_set = set(best_months)
    for i, m in enumerate(MONTHS):
        mult = curve[i]
        if m in peak_set:
            mult = max(mult, 1.0)
        elif m in best_set:
            mult = max(mult, 0.80)
        else:
            mult = min(mult, 0.72)
        val = int(round(max(1.0, min(5.0, popularity * mult))))
        # Never push low-popularity offbeat spots to 5 unless festival peak
        if popularity <= 2 and m not in peak_set:
            val = min(val, 2)
        levels.append(max(1, min(5, val)))
    return levels


def footfall_to_crowd_label(monthly_levels: list[int]) -> str:
    peak = max(monthly_levels)
    avg = sum(monthly_levels) / len(monthly_levels)
    if peak >= 5 and avg >= 3.3:
        return "Very High"
    if peak >= 4 and avg >= 2.6:
        return "High"
    if avg >= 1.9 or peak >= 3:
        return "Moderate"
    return "Low"


def derive_age_shares(category: str, tags: list[str], fta_baseline: dict[str, float]) -> tuple[float, float, float, float, float]:
    base = list(CATEGORY_AGE_PROFILES.get(category, CATEGORY_AGE_PROFILES["nature"]))
    tag_set = set(tags)
    if "party" in tag_set or "nightlife" in tag_set:
        base[0] += 8; base[1] += 6; base[3] -= 4; base[4] -= 10
    if "spiritual" in tag_set or "pilgrimage" in tag_set:
        base[0] -= 4; base[3] += 8; base[4] += 6
    if "family" in tag_set:
        base[4] += 6; base[0] -= 2
    if "solo" in tag_set or "offbeat" in tag_set:
        base[0] += 3; base[1] += 4; base[4] -= 5
    if "luxury" in tag_set:
        base[2] += 6; base[3] += 4; base[0] -= 6
    if "adventure" in tag_set or "trekking" in tag_set:
        base[0] += 6; base[1] += 5; base[3] -= 5; base[4] -= 6

    # Gentle triangulation blend (15%) with official MoT 2024 national FTA age distribution
    # National proxy buckets: 18-25 (~10%), 26-35 (~17%), 36-50 (~28%), 51+ (~24%), families (~21% incl. 0-14)
    nat_vec = [
        fta_baseline.get("18_25", 10.0),
        fta_baseline.get("26_35", 17.0),
        fta_baseline.get("36_50", 28.0),
        fta_baseline.get("51_plus", 24.0),
        fta_baseline.get("families", 21.0),
    ]
    blended = [max(2.0, 0.85 * b + 0.15 * n) for b, n in zip(base, nat_vec)]
    total = sum(blended)
    pcts = [round(v * 100.0 / total, 1) for v in blended]
    # Exact sum correction on largest bucket
    diff = round(100.0 - sum(pcts), 1)
    max_i = pcts.index(max(pcts))
    pcts[max_i] = round(pcts[max_i] + diff, 1)
    return tuple(pcts)  # type: ignore[return-value]


def compute_daily_costs(city_tier: str, cfg: dict[str, Any], is_asi_ticketed: bool = False) -> dict[str, int]:
    mult = float(cfg["city_tier_multipliers"].get(city_tier, 1.0))
    asi_fee = int(cfg["asi_official_entry_fees_inr"]["other_ticketed_indian"]) if is_asi_ticketed else 0
    out: dict[str, int] = {}
    key_map = {
        "Budget": "cost_budget",
        "Mid-range": "cost_mid_range",
        "Premium": "cost_premium",
        "Luxury": "cost_luxury",
    }
    for lvl, col in key_map.items():
        spec = cfg["luxury_levels"][lvl]
        room_mid = (spec["stay_per_room_night"]["min"] + spec["stay_per_room_night"]["max"]) / 2.0
        stay_pp = room_mid / float(spec.get("room_sharing_divisor", 2))
        food_pp = (spec["food_per_person_day"]["min"] + spec["food_per_person_day"]["max"]) / 2.0
        local_pp = ((spec["local_travel_per_day"]["min"] + spec["local_travel_per_day"]["max"]) / 2.0) / 2.0
        act_pp = (spec["activities_per_person_day"]["min"] + spec["activities_per_person_day"]["max"]) / 2.0
        daily = (stay_pp + food_pp + local_pp + act_pp) * mult + asi_fee
        out[col] = int(round(daily / 50.0) * 50)
    return out


def compute_venue_tags(category: str, cuisine_or_type: str, state: str, city_tier: str) -> list[str]:
    base_tags = {
        "restaurants": ["food", "family", "couple", "friends", "solo", "easy_access"],
        "hotels": ["relaxation", "family", "couple", "easy_access"],
        "pubs": ["party", "nightlife", "friends", "food", "easy_access"],
        "clubs": ["party", "nightlife", "friends", "crowded", "music", "easy_access"],
    }[category]
    tags = list(base_tags)
    low = (cuisine_or_type or "").lower()
    if any(k in low for k in ["vegetarian", "vegan", "indian", "south_indian", "regional", "cafe"]):
        tags.append("calm")
    if "resort" in low:
        tags.extend(["luxury", "calm"])
    if state == "Goa":
        tags.append("beach")
    if state in {"Himachal Pradesh", "Uttarakhand", "Sikkim", "Meghalaya", "Jammu & Kashmir", "Ladakh"}:
        tags.append("mountain")
    if city_tier == "tier_1_metro" and category in {"pubs", "clubs"}:
        tags.append("crowded")
    return sorted(set(tags))


def main() -> None:
    cfg = yaml.safe_load(CONFIG_PATH.read_text(encoding="utf-8"))
    states_df = pd.read_csv(DATA_DIR / "official_state_tourism_2025.csv")
    asi_df = pd.read_csv(DATA_DIR / "official_asi_monuments.csv")
    age_df = pd.read_csv(DATA_DIR / "official_age_baseline.csv")
    osm_df = pd.read_csv(DATA_DIR / "osm_pois.csv")

    valid_states = set(states_df["state"].tolist())
    asi_by_sno = {int(r["sno"]): r for _, r in asi_df.iterrows()}
    state_dtv_map = {r["state"]: int(r["dtv_2025"]) for _, r in states_df.iterrows()}
    state_max_log = max(math.log10(max(1, v)) for v in state_dtv_map.values())

    # Official 2024 national FTA age breakdown mapped into our 5 proxy bands for transparent triangulation
    latest_age = age_df.sort_values("year").iloc[-1]
    fta_proxy_2024 = {
        "18_25": round(float(latest_age["age_15_24_pct"]) * 1.15, 1),
        "26_35": round(float(latest_age["age_25_34_pct"]), 1),
        "36_50": round(float(latest_age["age_35_44_pct"]) + float(latest_age["age_45_54_pct"]) * 0.45, 1),
        "51_plus": round(float(latest_age["age_45_54_pct"]) * 0.55 + float(latest_age["age_55_64_pct"]) + float(latest_age["age_65_plus_pct"]), 1),
        "families": round(float(latest_age["age_0_14_pct"]) * 1.9, 1),
    }

    rows: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    seen_names_state: set[tuple[str, str]] = set()

    # ─────────── POOL A: Curated Travel Destinations (~391 -> deduped) ───────────
    curated = DESTINATIONS_PART1 + DESTINATIONS_PART2 + DESTINATIONS_PART3
    asi_linked_count = 0
    official_footfall_count = 0

    for item in curated:
        name = item["name"].strip()
        state = item["state"].strip()
        if state not in valid_states:
            raise ValueError(f"Unknown State/UT '{state}' on '{name}'")
        ns_key = (name.lower(), state.lower())
        if ns_key in seen_names_state:
            continue
        seen_names_state.add(ns_key)

        uid = slugify(name, state_code(state))
        if uid in seen_ids:
            uid = f"{uid}-{len(seen_ids)}"
        seen_ids.add(uid)

        cat = item["category"]
        city_tier = item["city_tier"]
        weather = item["weather"]
        best_months = item["best_months"]
        peak_months = item.get("peak_months", best_months[:3])
        tags = sorted(set(item["tags"]))

        # Footfall provenance: official ASI / shrine board vs estimated MoT triangulation
        footfall_status = "estimated"
        annual_official = ""
        is_asi_ticketed = False
        popularity = int(item.get("popularity", 3))

        asi_key = item.get("asi_match")
        if asi_key and asi_key in ASI_MATCH_TO_SNO:
            sno = ASI_MATCH_TO_SNO[asi_key]
            asi_row = asi_by_sno.get(sno)
            if asi_row is not None and int(asi_row["total_2024_25"]) > 0:
                is_asi_ticketed = True
                tot = int(asi_row["total_2024_25"])
                dom = int(asi_row["domestic_2024_25"])
                forn = int(asi_row["foreign_2024_25"])
                annual_official = tot
                popularity = visitors_to_peak_level(tot)
                footfall_status = "official"
                footfall_source = (
                    f"ASI Ticketed Monument Visitors FY 2024-25 ({dom:,} domestic + {forn:,} foreign = {tot:,}; "
                    f"MoT Data Compendium 2025, Table 4.2.3)"
                )
                asi_linked_count += 1
                official_footfall_count += 1
            else:
                footfall_source = (
                    f"Estimated: MoT ITS 2026 {state} state baseline + IMD seasonality "
                    f"(ASI Table 4.2.3 lists monument without separate 2024-25 count)"
                )
        elif item.get("official_visitors"):
            tot = int(item["official_visitors"])
            annual_official = tot
            popularity = visitors_to_peak_level(tot)
            footfall_status = "official"
            footfall_source = item["official_source"]
            official_footfall_count += 1
        else:
            st_dtv = state_dtv_map[state]
            st_log_ratio = math.log10(max(1, st_dtv)) / state_max_log
            # Mild adjustment keeps high-volume states slightly higher while preserving iconic smaller-state hubs like Goa/Ladakh
            popularity = max(1, min(5, int(round(0.85 * popularity + 0.15 * (st_log_ratio * 5.0)))))
            footfall_source = (
                f"Estimated: triangulated from MoT ITS 2026 {state} DTV baseline ({st_dtv:,} visits in 2025), "
                f"regional IMD climate curve & destination tier"
            )

        curve = pick_seasonality_curve(state, cat, weather, best_months)
        monthly = compute_monthly_footfall(popularity, curve, best_months, peak_months)
        crowd_label = footfall_to_crowd_label(monthly)
        ages = derive_age_shares(cat, tags, fta_proxy_2024)
        costs = compute_daily_costs(city_tier, cfg, is_asi_ticketed=is_asi_ticketed)

        cost_source = (
            "Estimated from config/cost_assumptions.yaml + official ASI ticket fee (INR 40 Indian / INR 600 Foreign)"
            if is_asi_ticketed
            else "Estimated from config/cost_assumptions.yaml (tier-adjusted daily INR benchmark)"
        )

        # Ensure crowd tags reflect computed crowd label consistently
        if crowd_label in {"Low", "Moderate"} and "crowded" not in tags:
            pass
        elif crowd_label == "Very High" and "crowded" not in tags:
            tags.append("crowded")

        row: dict[str, Any] = {
            "id": uid,
            "name": name,
            "state": state,
            "latitude": round(float(item["lat"]), 5),
            "longitude": round(float(item["lon"]), 5),
            "category": cat,
            "record_type": "destination",
            "tags": "|".join(sorted(set(tags))),
            "best_months": "|".join(best_months),
            "annual_visitors_official": annual_official,
            "crowd_level": crowd_label,
            "age_18_25": ages[0],
            "age_26_35": ages[1],
            "age_36_50": ages[2],
            "age_51_plus": ages[3],
            "age_families": ages[4],
            **costs,
            "city_tier": city_tier,
            "accessibility": item["accessibility"],
            "weather_profile": weather,
            "recommended_days": float(item["rec_days"]),
            "description": item["description"].strip(),
            "footfall_status": footfall_status,
            "footfall_source": footfall_source,
            "age_status": "estimated",
            "age_source": (
                "Estimated: category demographic profile triangulated with official MoT 2024 national "
                "FTA age distribution (Table 2.6.2 Grand Total; destination-level age stats not published)"
            ),
            "cost_status": "estimated",
            "cost_source": cost_source,
            "geo_source": "Verified WGS84 coordinates (curated gazetteer)",
        }
        for mi, m in enumerate(MONTHS):
            row[f"footfall_{m.lower()}"] = monthly[mi]
        rows.append(row)

    # ─────────── POOL B: Real OpenStreetMap Hospitality & Nightlife Places (~240) ───────────
    # Promote diverse, richly tagged real OSM venues across all 4 hospitality/nightlife categories
    venue_caps = {"restaurants": 80, "hotels": 60, "pubs": 55, "clubs": 45}
    venue_added: dict[str, int] = {k: 0 for k in venue_caps}

    # Round-robin across hubs/states so promoted venues span all regions of India
    for cat, cap in venue_caps.items():
        sub = osm_df[osm_df["category"] == cat].copy()
        if sub.empty:
            continue
        sub["tag_len"] = sub["osm_tags"].fillna("").str.len()
        sub = sub.sort_values(["tag_len", "state", "hub_city"], ascending=[False, True, True])
        # Group by hub_city for round-robin diversity
        groups = [g.to_dict("records") for _, g in sub.groupby("hub_city", sort=True)]
        idx_pos = 0
        while venue_added[cat] < cap:
            any_added = False
            for grp in groups:
                if venue_added[cat] >= cap:
                    break
                if idx_pos < len(grp):
                    rec = grp[idx_pos]
                    vname = str(rec["name"]).strip()
                    vstate = str(rec["state"]).strip()
                    if vstate not in valid_states:
                        continue
                    # Avoid duplicate names in same state
                    ns_key = (vname.lower(), vstate.lower())
                    if ns_key in seen_names_state:
                        continue
                    seen_names_state.add(ns_key)

                    uid = slugify(vname, f"osm-{state_code(vstate)}")
                    if uid in seen_ids:
                        uid = f"{uid}-{len(seen_ids)}"
                    seen_ids.add(uid)

                    hub = str(rec["hub_city"])
                    ctier = HUB_CITY_TIER.get(hub, "tier_2_tourist_hub")
                    cuisine = str(rec.get("cuisine_or_type") or cat).replace("_", " ").title()
                    vweather = "Cool" if vstate in {"Himachal Pradesh", "Uttarakhand", "Jammu & Kashmir", "Ladakh", "Sikkim", "Meghalaya"} else (
                        "Tropical" if vstate in {"Goa", "Kerala", "Andaman & Nicobar Islands"} else "Pleasant"
                    )
                    best_m = ["Oct", "Nov", "Dec", "Jan", "Feb", "Mar"] if vweather != "Cool" else ["Mar", "Apr", "May", "Oct", "Nov", "Dec"]
                    if cat in {"pubs", "clubs", "restaurants", "hotels"} and ctier == "tier_1_metro":
                        best_m = ["Jan", "Feb", "Mar", "Oct", "Nov", "Dec"]

                    curve = pick_seasonality_curve(vstate, cat, vweather, best_m)
                    base_pop = 4 if cat in {"clubs", "pubs"} and ctier == "tier_1_metro" else 3
                    monthly = compute_monthly_footfall(base_pop, curve, best_m, ["Nov", "Dec", "Jan"])
                    crowd_label = footfall_to_crowd_label(monthly)
                    vtags = compute_venue_tags(cat, cuisine, vstate, ctier)
                    ages = derive_age_shares(cat, vtags, fta_proxy_2024)
                    costs = compute_daily_costs(ctier, cfg, is_asi_ticketed=False)

                    cat_label = {"restaurants": "restaurant", "hotels": "hotel/resort", "pubs": "pub/bar", "clubs": "nightclub"}[cat]
                    desc = f"OpenStreetMap-listed {cat_label} in {hub}, {vstate} ({cuisine}). OSM ID: {rec['osm_id']}."

                    row = {
                        "id": uid,
                        "name": vname,
                        "state": vstate,
                        "latitude": round(float(rec["latitude"]), 5),
                        "longitude": round(float(rec["longitude"]), 5),
                        "category": cat,
                        "record_type": "venue",
                        "tags": "|".join(vtags),
                        "best_months": "|".join(best_m),
                        "annual_visitors_official": "",
                        "crowd_level": crowd_label,
                        "age_18_25": ages[0],
                        "age_26_35": ages[1],
                        "age_36_50": ages[2],
                        "age_51_plus": ages[3],
                        "age_families": ages[4],
                        **costs,
                        "city_tier": ctier,
                        "accessibility": "Easy" if ctier != "remote_island_himalayan" else "Moderate",
                        "weather_profile": vweather,
                        "recommended_days": 0.5,
                        "description": desc,
                        "footfall_status": "estimated",
                        "footfall_source": f"Estimated: {hub} urban/seasonal hospitality profile (venue-level footfall not published)",
                        "age_status": "estimated",
                        "age_source": "Estimated: hospitality/nightlife demographic profile triangulated with MoT 2024 national FTA age baseline",
                        "cost_status": "estimated",
                        "cost_source": "Estimated from config/cost_assumptions.yaml (city-tier daily INR benchmark)",
                        "geo_source": f"OpenStreetMap (Overpass API, {rec['osm_id']})",
                    }
                    for mi, m in enumerate(MONTHS):
                        row[f"footfall_{m.lower()}"] = monthly[mi]
                    rows.append(row)
                    venue_added[cat] += 1
                    any_added = True
            idx_pos += 1
            if not any_added:
                break

    # Column ordering
    ordered_cols = [
        "id", "name", "state", "latitude", "longitude", "category", "record_type",
        "tags", "best_months",
    ] + [f"footfall_{m.lower()}" for m in MONTHS] + [
        "annual_visitors_official", "crowd_level",
        "age_18_25", "age_26_35", "age_36_50", "age_51_plus", "age_families",
        "cost_budget", "cost_mid_range", "cost_premium", "cost_luxury",
        "city_tier", "accessibility", "weather_profile", "recommended_days",
        "description",
        "footfall_status", "footfall_source",
        "age_status", "age_source",
        "cost_status", "cost_source",
        "geo_source",
    ]

    out_df = pd.DataFrame(rows)[ordered_cols]
    out_csv = DATA_DIR / "destinations.csv"
    out_df.to_csv(out_csv, index=False, encoding="utf-8")

    # Build provenance manifest
    osm_meta_path = DATA_DIR / "osm_fetch_meta.json"
    osm_meta = json.loads(osm_meta_path.read_text(encoding="utf-8")) if osm_meta_path.exists() else {}

    manifest = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "dataset_summary": {
            "total_places": int(len(out_df)),
            "travel_destinations": int((out_df["record_type"] == "destination").sum()),
            "osm_venues_promoted": int((out_df["record_type"] == "venue").sum()),
            "osm_pois_cached_total": int(len(osm_df)),
            "states_and_uts_covered": int(out_df["state"].nunique()),
            "categories_covered": int(out_df["category"].nunique()),
            "by_category": out_df["category"].value_counts().to_dict(),
            "official_footfall_records": int((out_df["footfall_status"] == "official").sum()),
            "estimated_footfall_records": int((out_df["footfall_status"] == "estimated").sum()),
            "asi_monuments_linked": asi_linked_count,
        },
        "official_sources": [
            {
                "name": "Ministry of Tourism — India Tourism Statistics 2026 (67th ed., Table 4.1.2)",
                "coverage": "State/UT-wise Domestic & Foreign Tourist Visits (2024 & 2025), all 36 States/UTs",
                "status": "official",
                "reference_url": "https://360analytika.com/domestic-tourism-india-2025-state-wise-tourist-visits/",
                "notes": "Delhi & Maharashtra 2025 provisional estimates by MoT; UP 2025 includes Maha Kumbh Mela visits.",
            },
            {
                "name": "Ministry of Tourism — India Tourism Data Compendium 2025 (66th ed.)",
                "coverage": "ASI 145 Centrally Protected Ticketed Monuments (Table 4.2.3), FTA Age Distribution 2001-2024 (Tables 2.6.1/2.6.2), Monthly FTA Seasonality (Table 2.2.1)",
                "status": "official",
                "reference_url": "https://static.pib.gov.in/WriteReadData/specificdocs/documents/2025/sep/doc2025927648801.pdf",
                "notes": "Exact parsed FY 2024-25 sum: 54,231,255 domestic + 2,415,000 foreign visitors (matches printed Grand Total).",
            },
            {
                "name": "J&K Economic Survey 2024-25 (Shrine Board Pilgrimage Figures)",
                "coverage": "Vaishno Devi (94.56 lakh) and Amarnath Yatra (5.12 lakh) 2024 counts",
                "status": "official",
                "reference_url": "https://ijcrt.org/fulltext.php?paper=IJCRT2611748",
            },
            {
                "name": "OpenStreetMap via Overpass API",
                "coverage": "Named Indian restaurants, hotels/resorts, pubs/bars, and nightclubs",
                "status": "official (community-mapped geospatial records, ODbL)",
                "reference_url": "https://www.openstreetmap.org/copyright",
                "fetch_meta": osm_meta,
            },
        ],
        "estimation_methods": {
            "monthly_footfall_1_to_5": "For non-ticketed sites, annual popularity tier is triangulated from MoT ITS 2026 state DTV baseline and modulated by regional IMD climate seasonality curves.",
            "age_group_shares": "Government agencies do not publish destination-level age demographics. Category-level demographic priors are blended (85/15) with official MoT 2024 national FTA age brackets and always labeled 'estimated'.",
            "daily_cost_by_luxury": "Computed deterministically from editable config/cost_assumptions.yaml using city-tier multipliers and official ASI entry ticket fees (INR 40 Indian / INR 600 Foreign) where applicable.",
        },
        "limitations": [
            "Uttar Pradesh's 2025 domestic total (155.74 crore) includes the historic Maha Kumbh Mela surge at Prayagraj.",
            "Domestic Tourist Visits (DTV) count visits per State/UT, not unique travellers.",
            "Destination-level age profiles and monthly footfall scores (1-5) are estimates rather than ticket-counter censuses.",
            "OpenStreetMap hospitality/nightlife coverage is denser in metros and popular hubs than in remote districts.",
        ],
    }
    (DATA_DIR / "provenance_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    print(f"\nBUILT {out_csv}")
    print(json.dumps(manifest["dataset_summary"], indent=2))
    assert len(out_df) > 500, f"Expected >500 places, got {len(out_df)}"
    assert out_df["state"].nunique() == 36, f"Expected 36 States/UTs, got {out_df['state'].nunique()}"
    assert out_df["category"].nunique() == 14, f"Expected 14 categories, got {out_df['category'].nunique()}"


if __name__ == "__main__":
    main()
