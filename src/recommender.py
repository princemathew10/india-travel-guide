"""Recommendation engine & visited-history CSV persistence for 'My Travels'."""

from __future__ import annotations

import io
import math
from collections import Counter
from datetime import date
from typing import Any

import pandas as pd

from src.data_loader import MONTHS, get_monthly_footfall_col, parse_pipe_list


def get_upcoming_month(reference_date: date | None = None) -> str:
    """Return 3-letter abbreviation of next calendar month (e.g. Dec -> Jan)."""
    ref = reference_date or date.today()
    next_idx = ref.month % 12  # 1-indexed month -> mod 12 gives 0-indexed next month
    return MONTHS[next_idx]


def _month_fit_score(best_months: list[str], target_month: str) -> tuple[float, str]:
    if not best_months:
        return 0.5, "neutral seasonality"
    if target_month in best_months:
        return 1.0, f"{target_month} is in peak recommended season"
    t_idx = MONTHS.index(target_month)
    for bm in best_months:
        if bm in MONTHS:
            b_idx = MONTHS.index(bm)
            dist = min((t_idx - b_idx) % 12, (b_idx - t_idx) % 12)
            if dist == 1:
                return 0.55, f"{target_month} is a shoulder month adjacent to ideal season ({bm})"
    return 0.15, f"{target_month} falls outside the ideal window ({', '.join(best_months[:4])})"


def _crowd_comfort_score(level: int) -> tuple[float, str]:
    # Sweet spot favours lively yet comfortable footfall (2-3) and penalizes extreme congestion (5)
    scores = {
        1: (0.78, "very quiet and uncrowded"),
        2: (1.00, "comfortable low crowds"),
        3: (0.95, "balanced moderate crowds"),
        4: (0.68, "busy seasonal crowds"),
        5: (0.42, "peak congestion — book early"),
    }
    return scores.get(int(level), (0.7, "moderate crowds"))


def _build_user_profile(visited_df: pd.DataFrame) -> dict[str, Any]:
    cat_counts = Counter(visited_df["category"].astype(str).tolist())
    tag_counts: Counter[str] = Counter()
    for raw in visited_df["tags"].tolist():
        for tag in parse_pipe_list(raw):
            tag_counts[tag] += 1
    weather_counts = Counter(visited_df["weather_profile"].astype(str).tolist())
    access_counts = Counter(visited_df["accessibility"].astype(str).tolist())
    avg_mid_cost = float(visited_df["cost_mid_range"].astype(float).mean())
    total_cats = sum(cat_counts.values()) or 1
    total_tags = sum(tag_counts.values()) or 1
    return {
        "cat_weights": {k: v / total_cats for k, v in cat_counts.items()},
        "tag_weights": {k: v / total_tags for k, v in tag_counts.items()},
        "top_cats": [k for k, _ in cat_counts.most_common(3)],
        "top_tags": [k for k, _ in tag_counts.most_common(4)],
        "weather_pref": {k: v / len(visited_df) for k, v in weather_counts.items()},
        "access_pref": {k: v / len(visited_df) for k, v in access_counts.items()},
        "avg_mid_cost": avg_mid_cost,
        "visited_states": set(visited_df["state"].astype(str).tolist()),
    }


def _similarity_to_profile(row: pd.Series, profile: dict[str, Any], visited_df: pd.DataFrame) -> tuple[float, list[str], str]:
    cat = str(row["category"])
    tags = set(parse_pipe_list(row["tags"]))
    weather = str(row["weather_profile"])
    access = str(row["accessibility"])
    cost = float(row["cost_mid_range"])

    # Category match
    cat_score = float(profile["cat_weights"].get(cat, 0.0))
    cat_score = min(1.0, cat_score * 1.8)

    # Weighted Jaccard + overlap on tags
    shared_tags = sorted(tags.intersection(profile["tag_weights"].keys()))
    union_size = len(tags.union(profile["tag_weights"].keys())) or 1
    tag_weight_sum = sum(profile["tag_weights"].get(t, 0.0) for t in shared_tags)
    tag_jaccard = len(shared_tags) / union_size
    tag_score = min(1.0, 0.55 * (tag_weight_sum * 3.0) + 0.45 * (tag_jaccard * 3.0))

    # Weather, accessibility & budget proximity
    weather_score = float(profile["weather_pref"].get(weather, 0.25))
    access_score = float(profile["access_pref"].get(access, 0.35))
    cost_diff_ratio = abs(cost - profile["avg_mid_cost"]) / max(1500.0, profile["avg_mid_cost"])
    cost_score = max(0.1, 1.0 - min(0.9, cost_diff_ratio))

    sim = 0.30 * cat_score + 0.40 * tag_score + 0.12 * weather_score + 0.08 * access_score + 0.10 * cost_score
    sim = max(0.0, min(1.0, sim))

    # Find closest single visited place for a concrete explanation
    closest_name = ""
    best_overlap = -1.0
    for _, vrow in visited_df.iterrows():
        vtags = set(parse_pipe_list(vrow["tags"]))
        ov = len(tags.intersection(vtags)) + (2.0 if str(vrow["category"]) == cat else 0.0)
        if ov > best_overlap:
            best_overlap = ov
            closest_name = str(vrow["name"])

    return sim, shared_tags[:4], closest_name


def recommend_destinations(
    df: pd.DataFrame,
    visited_ids_or_names: list[str] | set[str],
    target_month: str,
    top_n: int = 5,
    include_venues: bool = False,
) -> list[dict[str, Any]]:
    """Recommend top_n unvisited destinations for target_month with plain-English explanations."""
    m_abbr = target_month[:3].capitalize()
    ff_col = get_monthly_footfall_col(m_abbr)

    visited_norm = {str(v).strip().lower() for v in visited_ids_or_names if str(v).strip()}
    is_visited_mask = (
        df["id"].astype(str).str.lower().isin(visited_norm)
        | df["name"].astype(str).str.lower().isin(visited_norm)
    )
    visited_df = df[is_visited_mask].copy()

    candidates = df[~is_visited_mask].copy()
    if not include_venues and "record_type" in candidates.columns:
        dest_only = candidates[candidates["record_type"] == "destination"]
        if len(dest_only) >= top_n:
            candidates = dest_only.copy()

    if candidates.empty:
        return []

    cold_start = visited_df.empty
    profile = None if cold_start else _build_user_profile(visited_df)

    scored_rows: list[dict[str, Any]] = []
    for _, row in candidates.iterrows():
        best_months = parse_pipe_list(row["best_months"])
        season_s, season_reason = _month_fit_score(best_months, m_abbr)
        ff_level = int(row[ff_col])
        crowd_s, crowd_reason = _crowd_comfort_score(ff_level)

        if cold_start:
            # Cold-start: emphasize seasonal suitability, iconic official status, and balanced crowds
            official_bonus = 0.85 if str(row["footfall_status"]) == "official" else 0.55
            sim_s = 0.6 * official_bonus + 0.4 * (1.0 if row["category"] in {"heritage and monuments", "mountains", "beaches", "nature", "wildlife"} else 0.5)
            shared_tags: list[str] = []
            closest_name = ""
            raw_score = (0.48 * season_s + 0.27 * crowd_s + 0.25 * sim_s) * 100.0
        else:
            sim_s, shared_tags, closest_name = _similarity_to_profile(row, profile, visited_df)  # type: ignore[arg-type]
            # Slight discovery boost for exploring a new state not yet visited
            novel_state_bonus = 0.06 if str(row["state"]) not in profile["visited_states"] else 0.0  # type: ignore[index]
            raw_score = (0.35 * season_s + 0.20 * crowd_s + 0.35 * sim_s + 0.10 * (0.5 + novel_state_bonus * 8.0)) * 100.0

        raw_score = round(max(0.0, min(100.0, raw_score)), 1)

        # Build concise, honest explanation
        prov_ff = str(row["footfall_status"]).upper()
        prov_cost = str(row["cost_status"]).upper()
        if cold_start:
            intro = (
                f"Top seasonal discovery pick for {m_abbr}: {season_reason}, with {crowd_reason} "
                f"(footfall {ff_level}/5 — {prov_ff})."
            )
            if str(row["footfall_status"]) == "official" and pd.notna(row["annual_visitors_official"]):
                intro += f" Verified official count: {int(row['annual_visitors_official']):,} annual visitors."
        else:
            tag_txt = ", ".join(shared_tags) if shared_tags else str(row["category"])
            ref_txt = f"similar to **{closest_name}**" if closest_name else "aligned with your travel history"
            new_state = " (a new State/UT for your map!)" if str(row["state"]) not in profile["visited_states"] else ""  # type: ignore[index]
            intro = (
                f"Matches your vibe ({ref_txt}; shared traits: {tag_txt}){new_state}. "
                f"{season_reason.capitalize()}, with {crowd_reason} ({ff_level}/5, {prov_ff}). "
                f"Estimated daily mid-range cost: ₹{int(row['cost_mid_range']):,} ({prov_cost})."
            )

        scored_rows.append({
            "id": str(row["id"]),
            "name": str(row["name"]),
            "state": str(row["state"]),
            "category": str(row["category"]),
            "latitude": float(row["latitude"]),
            "longitude": float(row["longitude"]),
            "score": raw_score,
            "season_score": round(season_s * 100, 0),
            "crowd_score": round(crowd_s * 100, 0),
            "similarity_score": round(sim_s * 100, 0),
            "target_month": m_abbr,
            "month_footfall": ff_level,
            "crowd_level": str(row["crowd_level"]),
            "best_months": best_months,
            "tags": parse_pipe_list(row["tags"]),
            "cost_mid_range": int(row["cost_mid_range"]),
            "cost_budget": int(row["cost_budget"]),
            "description": str(row["description"]),
            "footfall_status": str(row["footfall_status"]),
            "footfall_source": str(row["footfall_source"]),
            "cost_status": str(row["cost_status"]),
            "cost_source": str(row["cost_source"]),
            "explanation": intro,
            "cold_start": cold_start,
        })

    # Greedy diversity-aware selection so top 5 spans varied states & categories
    scored_rows.sort(key=lambda x: x["score"], reverse=True)
    selected: list[dict[str, Any]] = []
    pool = scored_rows.copy()
    used_states: Counter[str] = Counter()
    used_cats: Counter[str] = Counter()

    while len(selected) < top_n and pool:
        best_idx = 0
        best_adj = -1e9
        scan_limit = min(len(pool), 40)
        for idx in range(scan_limit):
            cand = pool[idx]
            penalty = 6.5 * used_states[cand["state"]] + 4.5 * used_cats[cand["category"]]
            adj = cand["score"] - penalty
            if adj > best_adj:
                best_adj = adj
                best_idx = idx
        pick = pool.pop(best_idx)
        selected.append(pick)
        used_states[pick["state"]] += 1
        used_cats[pick["category"]] += 1

    return selected


def export_visited_csv(visited_names: list[str], df: pd.DataFrame) -> str:
    """Serialize visited places to a clean portable CSV string."""
    norm = {n.strip().lower() for n in visited_names if n.strip()}
    sub = df[df["name"].astype(str).str.lower().isin(norm) | df["id"].astype(str).str.lower().isin(norm)]
    out = sub[["id", "name", "state", "category"]].copy()
    if out.empty and visited_names:
        out = pd.DataFrame({"id": [], "name": [], "state": [], "category": []})
    buf = io.StringIO()
    out.to_csv(buf, index=False)
    return buf.getvalue()


def parse_visited_csv(raw_content: bytes | str, df: pd.DataFrame) -> tuple[list[str], list[str]]:
    """Parse an uploaded CSV of visited places; return (matched_names, unrecognized_entries)."""
    text = raw_content.decode("utf-8", errors="ignore") if isinstance(raw_content, (bytes, bytearray)) else str(raw_content)
    if not text.strip():
        return [], []
    parsed = pd.read_csv(io.StringIO(text))
    name_lookup = {str(n).strip().lower(): str(n) for n in df["name"].tolist()}
    id_lookup = {str(i).strip().lower(): str(n) for i, n in zip(df["id"].tolist(), df["name"].tolist())}

    candidate_col = None
    for col in ("name", "place", "destination", "id"):
        if col in {c.lower() for c in parsed.columns}:
            candidate_col = next(c for c in parsed.columns if c.lower() == col)
            break
    if candidate_col is None:
        candidate_col = parsed.columns[0]

    matched: list[str] = []
    unrecognized: list[str] = []
    seen: set[str] = set()
    for val in parsed[candidate_col].dropna().astype(str).tolist():
        key = val.strip().lower()
        if not key:
            continue
        canonical = name_lookup.get(key) or id_lookup.get(key)
        if canonical:
            if canonical not in seen:
                matched.append(canonical)
                seen.add(canonical)
        else:
            unrecognized.append(val.strip())
    return matched, unrecognized
