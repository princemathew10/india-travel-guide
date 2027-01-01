"""Dataset loading, constants, filtering helpers, and Haversine geometry."""

from __future__ import annotations

import json
import math
from functools import lru_cache
from pathlib import Path
from typing import Any

import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = REPO_ROOT / "data"

MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
MONTH_FULL_NAMES = {
    "Jan": "January", "Feb": "February", "Mar": "March", "Apr": "April",
    "May": "May", "Jun": "June", "Jul": "July", "Aug": "August",
    "Sep": "September", "Oct": "October", "Nov": "November", "Dec": "December",
}

DESTINATION_CATEGORIES = [
    "nature",
    "beaches",
    "mountains",
    "deserts",
    "wildlife",
    "heritage and monuments",
    "religious",
    "adventure",
    "offbeat",
    "festivals",
]

OSM_VENUE_CATEGORIES = ["restaurants", "hotels", "pubs", "clubs"]
ALL_CATEGORIES = DESTINATION_CATEGORIES + OSM_VENUE_CATEGORIES

AGE_GROUP_COLS: dict[str, str] = {
    "Gen Z": "age_18_25",
    "Millennials": "age_26_35",
    "Gen X": "age_36_50",
    "Boomers & Seniors": "age_51_plus",
    "Families & Kids": "age_families",
}
AGE_GROUP_LABELS = list(AGE_GROUP_COLS.keys())

CROWD_LEVELS = ["Low", "Moderate", "High", "Very High"]

FOOTFALL_LEVEL_DESC = {
    1: "Very Quiet (1/5)",
    2: "Low Crowd (2/5)",
    3: "Moderate (3/5)",
    4: "Busy (4/5)",
    5: "Peak Congestion (5/5)",
}


def get_monthly_footfall_col(month: str) -> str:
    """Return DataFrame column name for a 3-letter month abbreviation."""
    m = month[:3].capitalize()
    if m not in MONTHS:
        raise ValueError(f"Invalid month '{month}'. Expected one of {MONTHS}.")
    return f"footfall_{m.lower()}"


def get_monthly_visitors_col(month: str) -> str:
    """Return DataFrame visitor-count column name for a 3-letter month abbreviation."""
    m = month[:3].capitalize()
    if m not in MONTHS:
        raise ValueError(f"Invalid month '{month}'. Expected one of {MONTHS}.")
    return f"visitors_{m.lower()}"


def format_visitors(count: int | float | None) -> str:
    """Format visitor counts compactly for cards and map popups (e.g. 748K, 1.2M)."""
    if count is None or (isinstance(count, float) and math.isnan(count)):
        return "—"
    val = float(count)
    if val >= 10_000_000:
        return f"{val / 10_000_000:.2f} Cr"
    if val >= 1_000_000:
        return f"{val / 1_000_000:.2f}M"
    if val >= 1_000:
        return f"{val / 1_000:.0f}K" if val >= 10_000 else f"{val / 1_000:.1f}K"
    return f"{int(round(val)):,}"


def format_indian_compact(count: int | float | None) -> str:
    """Format visitor counts using Indian compact units (L = lakh, Cr = crore)."""
    if count is None or (isinstance(count, float) and math.isnan(count)):
        return "—"
    val = float(count)
    if val >= 10_000_000:
        cr = val / 10_000_000
        return f"{cr:.1f} Cr" if cr < 100 else f"{cr:.0f} Cr"
    if val >= 100_000:
        lakh = val / 100_000
        return f"{lakh:.1f}L" if lakh < 100 else f"{lakh:.0f}L"
    if val >= 1_000:
        k = val / 1_000
        return f"{k:.1f}K" if k < 10 else f"{k:.0f}K"
    return f"{int(round(val)):,}"


def footfall_to_crowd_label(level: int | float) -> str:
    lv = int(round(level))
    if lv <= 1:
        return "Low"
    if lv == 2:
        return "Moderate"
    if lv <= 4:
        return "High"
    return "Very High"


def parse_pipe_list(raw: Any) -> list[str]:
    if raw is None or (isinstance(raw, float) and math.isnan(raw)):
        return []
    return [tok.strip() for tok in str(raw).split("|") if tok.strip()]


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance between two WGS84 coordinates in kilometres."""
    r = 6371.0088
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlmb = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2.0) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlmb / 2.0) ** 2
    return 2.0 * r * math.asin(min(1.0, math.sqrt(a)))


@lru_cache(maxsize=12)
def _read_csv_cached(path_str: str, mtime: float) -> pd.DataFrame:
    return pd.read_csv(path_str)


def _load_csv(filename: str) -> pd.DataFrame:
    p = DATA_DIR / filename
    if not p.exists():
        raise FileNotFoundError(f"Missing data file: {p}")
    return _read_csv_cached(str(p.resolve()), p.stat().st_mtime).copy()


def data_cache_key(*filenames: str, include_cost_config: bool = False) -> tuple[tuple[str, int, int], ...]:
    """Return file (name, mtime_ns, size) signatures so @st.cache_data invalidates on data updates."""
    entries: list[tuple[str, int, int]] = []
    for fn in filenames:
        p = DATA_DIR / fn
        if p.exists():
            st_info = p.stat()
            entries.append((fn, int(st_info.st_mtime_ns), int(st_info.st_size)))
        else:
            entries.append((fn, 0, 0))
    if include_cost_config:
        cfg_p = REPO_ROOT / "config" / "cost_assumptions.yaml"
        if cfg_p.exists():
            st_info = cfg_p.stat()
            entries.append(("config/cost_assumptions.yaml", int(st_info.st_mtime_ns), int(st_info.st_size)))
        else:
            entries.append(("config/cost_assumptions.yaml", 0, 0))
    return tuple(entries)


FILM_INDUSTRY_GROUPS = [
    "Bollywood",
    "Kollywood",
    "Tollywood",
    "Mollywood",
    "Sandalwood",
    "Other Indian Cinema",
]


def load_destinations() -> pd.DataFrame:
    df = _load_csv("destinations.csv")
    df["annual_visitors_official"] = pd.to_numeric(df["annual_visitors_official"], errors="coerce")
    if "annual_visitors_est" in df.columns:
        df["annual_visitors_est"] = pd.to_numeric(df["annual_visitors_est"], errors="coerce")
    if "rating_score" in df.columns:
        df["rating_score"] = pd.to_numeric(df["rating_score"], errors="coerce")
    if "review_count" in df.columns:
        df["review_count"] = pd.to_numeric(df["review_count"], errors="coerce").fillna(0).astype(int)
    if "is_insta_trending" in df.columns:
        df["is_insta_trending"] = df["is_insta_trending"].fillna(False).astype(bool)
    else:
        df["is_insta_trending"] = False
    for col in ("insta_vibe_hook", "insta_reel_spot", "best_time_of_day", "least_crowded_time"):
        if col in df.columns:
            df[col] = df[col].fillna("").astype(str)
        else:
            df[col] = ""
    return df


def filter_insta_trending(
    df: pd.DataFrame,
    states: list[str] | None = None,
    categories: list[str] | None = None,
    sort_col: str | None = None,
) -> pd.DataFrame:
    """Return Instagram-trending destinations filtered by selected States/UTs and Categories."""
    if "is_insta_trending" not in df.columns:
        return df.iloc[0:0].copy()
    out = df[df["is_insta_trending"].fillna(False).astype(bool)].copy()
    if states:
        out = out[out["state"].isin(states)]
    if categories:
        out = out[out["category"].isin(categories)]
    if not out.empty:
        sort_cols: list[str] = []
        ascending: list[bool] = []
        if sort_col and sort_col in out.columns:
            sort_cols.append(sort_col)
            ascending.append(False)
        if "rating_score" in out.columns:
            sort_cols.append("rating_score")
            ascending.append(False)
        if "name" in out.columns:
            sort_cols.append("name")
            ascending.append(True)
        if sort_cols:
            out = out.sort_values(sort_cols, ascending=ascending)
    return out


def load_osm_pois() -> pd.DataFrame:
    df = _load_csv("osm_pois.csv")
    if "rating_score" in df.columns:
        df["rating_score"] = pd.to_numeric(df["rating_score"], errors="coerce")
    if "review_count" in df.columns:
        df["review_count"] = pd.to_numeric(df["review_count"], errors="coerce").fillna(0).astype(int)
    return df


def load_movie_locations() -> pd.DataFrame:
    df = _load_csv("movie_locations.csv")
    df["release_year"] = pd.to_numeric(df["release_year"], errors="coerce").fillna(0).astype(int)
    if "iconic_rank_score" in df.columns:
        df["iconic_rank_score"] = pd.to_numeric(df["iconic_rank_score"], errors="coerce").fillna(50).astype(int)
    else:
        df["iconic_rank_score"] = 50
    df["latitude"] = pd.to_numeric(df["latitude"], errors="coerce")
    df["longitude"] = pd.to_numeric(df["longitude"], errors="coerce")
    df["is_trending"] = df["is_trending"].apply(
        lambda v: v if isinstance(v, bool) else str(v).strip().lower() in {"true", "1", "yes"}
    )
    str_cols = (
        "id",
        "movie_name",
        "also_featured_in",
        "industry",
        "industry_group",
        "location_name",
        "city_or_region",
        "state",
        "scene_tag",
        "scene_description",
        "famous_song_or_quote",
        "best_time_of_day",
        "linked_destination",
        "wiki_movie_slug",
        "wiki_place_slug",
        "movie_image_url",
        "location_image_url",
        "verification_source",
        "provenance_status",
    )
    for col in str_cols:
        if col in df.columns:
            df[col] = df[col].fillna("").astype(str)
        else:
            df[col] = ""
    return df


def load_official_state_tourism() -> pd.DataFrame:
    return _load_csv("official_state_tourism_2025.csv")


def load_official_asi_monuments() -> pd.DataFrame:
    return _load_csv("official_asi_monuments.csv")


def load_official_age_baseline() -> pd.DataFrame:
    return _load_csv("official_age_baseline.csv")


def load_official_monthly_seasonality() -> pd.DataFrame:
    return _load_csv("official_monthly_seasonality.csv")


def load_provenance_manifest() -> dict[str, Any]:
    p = DATA_DIR / "provenance_manifest.json"
    if not p.exists():
        return {}
    return json.loads(p.read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def _load_geojson_cached(path_str: str, mtime: float) -> dict[str, Any]:
    return json.loads(Path(path_str).read_text(encoding="utf-8"))


def load_india_geojson() -> dict[str, Any]:
    p = DATA_DIR / "india_states_official.geojson"
    if not p.exists():
        raise FileNotFoundError(f"Missing official India GeoJSON: {p}")
    return _load_geojson_cached(str(p.resolve()), p.stat().st_mtime)
