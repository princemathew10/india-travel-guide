"""Multi-dimension vibe matching engine for 'Find My Vibe'."""

from __future__ import annotations

from typing import Any

import pandas as pd

from src.data_loader import get_monthly_footfall_col, parse_pipe_list

VIBE_OPTIONS: dict[str, list[str]] = {
    "atmosphere": ["Calm", "Party"],
    "crowd_pref": ["Less crowded", "More crowded"],
    "terrain": ["Beach", "Mountain", "Desert", "Forest"],
    "style": ["Legacy", "Offbeat"],
    "energy": ["Adventure", "Relaxation"],
    "travel_group": ["Solo", "Couple", "Friends", "Family"],
    "interests": ["Spiritual", "Food", "Nightlife", "Wildlife"],
    "weather": ["Cool", "Pleasant", "Warm", "Snowy", "Tropical"],
    "budget": ["Budget", "Mid-range", "Premium", "Luxury"],
    "accessibility": ["Easy", "Moderate", "Remote"],
}

# Mapping from budget preference to daily per-person INR ceilings (mid-range proxy check)
BUDGET_BANDS_INR = {
    "Budget": (0, 2200),
    "Mid-range": (2000, 4800),
    "Premium": (4500, 9500),
    "Luxury": (8500, 100000),
}


def _evaluate_dimension(row: pd.Series, tags: set[str], dim: str, choices: list[str], ff_level: int) -> tuple[float, list[str], list[str]]:
    if not choices:
        return 0.0, [], []

    cat = str(row["category"]).lower()
    weather = str(row["weather_profile"])
    access = str(row["accessibility"])
    matched: list[str] = []
    missed: list[str] = []

    if dim == "atmosphere":
        for ch in choices:
            cl = ch.lower()
            hit = (cl == "calm" and ("calm" in tags or "relaxation" in tags or ff_level <= 2 or cat in {"offbeat", "nature", "mountains"})) or (
                cl == "party" and ("party" in tags or "nightlife" in tags or cat in {"pubs", "clubs", "festivals"})
            )
            (matched if hit else missed).append(ch)

    elif dim == "crowd_pref":
        for ch in choices:
            if ch == "Less crowded":
                hit = ff_level <= 2 or str(row["crowd_level"]) in {"Low", "Moderate"} or "offbeat" in tags or "calm" in tags
            else:
                hit = ff_level >= 4 or str(row["crowd_level"]) in {"High", "Very High"} or "crowded" in tags
            (matched if hit else missed).append(ch)

    elif dim == "terrain":
        for ch in choices:
            tl = ch.lower()
            cat_map = {"beach": "beaches", "mountain": "mountains", "desert": "deserts", "forest": "wildlife"}
            hit = tl in tags or cat == cat_map.get(tl, "")
            (matched if hit else missed).append(ch)

    elif dim == "style":
        for ch in choices:
            sl = ch.lower()
            hit = (sl == "legacy" and ("legacy" in tags or "unesco" in tags or cat == "heritage and monuments")) or (
                sl == "offbeat" and ("offbeat" in tags or cat == "offbeat")
            )
            (matched if hit else missed).append(ch)

    elif dim == "energy":
        for ch in choices:
            el = ch.lower()
            hit = (el == "adventure" and ("adventure" in tags or "trekking" in tags or "rafting" in tags or "diving" in tags or cat == "adventure")) or (
                el == "relaxation" and ("relaxation" in tags or "calm" in tags or "yoga" in tags or "lake" in tags or cat in {"beaches", "hotels"})
            )
            (matched if hit else missed).append(ch)

    elif dim == "travel_group":
        for ch in choices:
            gl = ch.lower()
            hit = gl in tags or (gl == "family" and float(row["age_families"]) >= 22.0)
            (matched if hit else missed).append(ch)

    elif dim == "interests":
        for ch in choices:
            il = ch.lower()
            cat_map = {"spiritual": "religious", "food": "restaurants", "wildlife": "wildlife"}
            hit = (
                il in tags
                or cat == cat_map.get(il, "")
                or (il == "nightlife" and cat in {"pubs", "clubs"})
            )
            (matched if hit else missed).append(ch)

    elif dim == "weather":
        hit_any = weather in choices
        if hit_any:
            matched.append(weather)
        else:
            missed.extend(choices[:1])

    elif dim == "budget":
        cost_col_map = {
            "Budget": float(row["cost_budget"]),
            "Mid-range": float(row["cost_mid_range"]),
            "Premium": float(row["cost_premium"]),
            "Luxury": float(row["cost_luxury"]),
        }
        any_hit = False
        for ch in choices:
            lo, hi = BUDGET_BANDS_INR.get(ch, (0, 100000))
            val = cost_col_map.get(ch, float(row["cost_mid_range"]))
            # Check whether this tier's daily rate realistically aligns with the user's chosen budget band
            if ch == "Budget":
                hit = float(row["cost_budget"]) <= 2300
            elif ch == "Mid-range":
                hit = 2000 <= float(row["cost_mid_range"]) <= 5500
            elif ch == "Premium":
                hit = 4500 <= float(row["cost_premium"]) <= 12500
            else:
                hit = float(row["cost_luxury"]) >= 12000 and ("luxury" in tags or str(row["city_tier"]) in {"tier_1_metro", "tier_2_tourist_hub", "remote_island_himalayan"})
            if hit:
                matched.append(ch)
                any_hit = True
            else:
                missed.append(ch)
        return (1.0 if any_hit else 0.0), matched, missed

    elif dim == "accessibility":
        if access in choices:
            matched.append(access)
        else:
            missed.extend(choices[:1])

    else:
        return 0.0, [], []

    # Partial credit proportional to how many selected options within this dimension matched
    score = len(matched) / max(1, len(choices))
    if dim in {"weather", "accessibility"}:
        score = 1.0 if matched else 0.0
    return score, matched, missed


def match_vibes(
    df: pd.DataFrame,
    preferences: dict[str, list[str]] | None,
    month: str | None = None,
    top_n: int = 30,
    include_venues: bool = True,
) -> pd.DataFrame:
    """Rank destinations/venues against multi-select vibe preferences with 0-100% match scores."""
    prefs = preferences or {}
    active_dims = {k: [v for v in vals if v] for k, vals in prefs.items() if k in VIBE_OPTIONS and vals}

    work = df.copy()
    if not include_venues and "record_type" in work.columns:
        work = work[work["record_type"] == "destination"].copy()

    ff_col = get_monthly_footfall_col(month) if month else "footfall_nov"

    if not active_dims:
        work["match_score"] = 50.0
        work["matched_traits"] = "No vibe filters selected — showing top seasonal picks"
        work["missed_traits"] = ""
        work["score_summary"] = "Select vibes to personalize rankings"
        work["month_footfall"] = work[ff_col].astype(int)
        return work.sort_values(["month_footfall", "name"], ascending=[False, True]).head(top_n).reset_index(drop=True)

    scores: list[float] = []
    matched_strs: list[str] = []
    missed_strs: list[str] = []
    summaries: list[str] = []
    ff_vals: list[int] = []

    for _, row in work.iterrows():
        tags = set(parse_pipe_list(row["tags"]))
        ff_lv = int(row[ff_col])
        ff_vals.append(ff_lv)

        dim_scores: list[float] = []
        all_matched: list[str] = []
        all_missed: list[str] = []
        dims_fully_or_partially_hit = 0

        for dim, choices in active_dims.items():
            s, m_list, miss_list = _evaluate_dimension(row, tags, dim, choices, ff_lv)
            dim_scores.append(s)
            all_matched.extend(m_list)
            all_missed.extend(miss_list)
            if s > 0:
                dims_fully_or_partially_hit += 1

        pct = round((sum(dim_scores) / len(dim_scores)) * 100.0, 1)
        # Subtle bonus if requested month is also in best_months
        if month and month[:3].capitalize() in parse_pipe_list(row["best_months"]):
            pct = min(100.0, round(pct + 2.0, 1)) if pct > 0 else pct

        scores.append(pct)
        matched_strs.append(", ".join(all_matched[:10]))
        missed_strs.append(", ".join(all_missed[:6]))
        summaries.append(f"Matched {dims_fully_or_partially_hit}/{len(active_dims)} dimensions")

    work["match_score"] = scores
    work["matched_traits"] = matched_strs
    work["missed_traits"] = missed_strs
    work["score_summary"] = summaries
    work["month_footfall"] = ff_vals

    ranked = work.sort_values(["match_score", "month_footfall", "name"], ascending=[False, True, True])
    return ranked.head(top_n).reset_index(drop=True)
