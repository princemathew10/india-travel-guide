"""Load and query editable YAML cost assumptions (config/cost_assumptions.yaml)."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CONFIG_PATH = REPO_ROOT / "config" / "cost_assumptions.yaml"

LUXURY_LEVELS = ["Budget", "Mid-range", "Premium", "Luxury"]


@lru_cache(maxsize=4)
def _load_cached(path_str: str, mtime: float) -> dict[str, Any]:
    path = Path(path_str)
    with path.open("r", encoding="utf-8") as fh:
        data = yaml.safe_load(fh)
    if not isinstance(data, dict):
        raise ValueError(f"Invalid cost config format in {path}")
    return data


def load_cost_config(path: str | Path | None = None) -> dict[str, Any]:
    """Load YAML cost assumptions, auto-reloading when the file mtime changes."""
    cfg_path = Path(path) if path is not None else DEFAULT_CONFIG_PATH
    if not cfg_path.exists():
        raise FileNotFoundError(f"Cost assumptions config not found: {cfg_path}")
    return _load_cached(str(cfg_path.resolve()), cfg_path.stat().st_mtime)


def get_daily_cost_range(
    luxury_level: str,
    city_tier: str,
    footfall_level: int = 3,
    config: dict[str, Any] | None = None,
) -> dict[str, tuple[int, int]]:
    """Return daily (min, max) INR ranges per room/group bucket from the YAML config."""
    cfg = config or load_cost_config()
    if luxury_level not in cfg["luxury_levels"]:
        raise ValueError(f"Unknown luxury level: {luxury_level}")
    spec = cfg["luxury_levels"][luxury_level]
    tier_mult = float(cfg["city_tier_multipliers"].get(city_tier, 1.0))
    season_map = cfg.get("seasonal_multipliers", {})
    season_mult = float(season_map.get(int(footfall_level), season_map.get(str(int(footfall_level)), 1.0)))
    combined = tier_mult * season_mult

    def _scaled(bucket: dict[str, float]) -> tuple[int, int]:
        return (
            int(round(float(bucket["min"]) * combined / 50.0) * 50),
            int(round(float(bucket["max"]) * combined / 50.0) * 50),
        )

    return {
        "stay_per_room": _scaled(spec["stay_per_room_night"]),
        "food_per_person": _scaled(spec["food_per_person_day"]),
        "local_travel_per_vehicle": _scaled(spec["local_travel_per_day"]),
        "activities_per_person": _scaled(spec["activities_per_person_day"]),
    }


def format_inr(amount: float | int) -> str:
    """Format INR integers using Indian lakh/crore grouping (e.g. ₹1,25,000)."""
    n = int(round(amount))
    sign = "-" if n < 0 else ""
    s = str(abs(n))
    if len(s) <= 3:
        return f"{sign}₹{s}"
    last3 = s[-3:]
    rest = s[:-3]
    groups = []
    while len(rest) > 2:
        groups.append(rest[-2:])
        rest = rest[:-2]
    if rest:
        groups.append(rest)
    groups.reverse()
    return f"{sign}₹{','.join(groups)},{last3}"
