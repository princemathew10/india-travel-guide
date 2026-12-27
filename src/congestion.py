"""Free, transparent Predictive Congestion Forecaster for Indian destinations.

IMPORTANT PROVENANCE NOTE:
Real-time cellular crowd telemetry (e.g., Google Live Popular Times) is NOT available
without paid/restricted APIs. This module provides an honest **Modeled Forecast**
combining:
  - Monthly seasonality baseline from data/destinations.csv (footfall_<month>)
  - Category-specific hourly visiting curves (6 AM to 11 PM)
  - Weekend surges (Sat/Sun) and major Indian public/travel holiday multipliers
  - Optional zero-key live Open-Meteo weather forecast modulation (rain/heat dampening)
"""

from __future__ import annotations

import datetime as dt
import json
import math
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

from src.data_loader import MONTHS, get_monthly_footfall_col

PROVENANCE_LABEL = "Modeled Forecast (not live cellular telemetry)"

# Major Indian travel-surge dates & festival windows (2026–2027)
# Multipliers applied when date falls on a holiday / long-weekend anchor
INDIAN_HOLIDAYS_2026_2027: dict[str, tuple[str, float]] = {
    "2026-01-01": ("New Year's Day", 1.50),
    "2026-01-14": ("Makar Sankranti / Pongal", 1.30),
    "2026-01-26": ("Republic Day", 1.40),
    "2026-03-04": ("Holi", 1.45),
    "2026-03-21": ("Eid-ul-Fitr", 1.30),
    "2026-04-03": ("Good Friday", 1.32),
    "2026-08-15": ("Independence Day", 1.42),
    "2026-09-04": ("Janmashtami", 1.28),
    "2026-10-02": ("Gandhi Jayanti", 1.42),
    "2026-10-20": ("Dussehra", 1.42),
    "2026-11-08": ("Diwali", 1.55),
    "2026-11-09": ("Govardhan Puja / Post-Diwali", 1.48),
    "2026-11-24": ("Guru Nanak Jayanti", 1.32),
    "2026-12-25": ("Christmas", 1.52),
    "2026-12-26": ("Year-End Peak Week", 1.50),
    "2026-12-27": ("Year-End Peak Week", 1.50),
    "2026-12-28": ("Year-End Peak Week", 1.48),
    "2026-12-29": ("Year-End Peak Week", 1.50),
    "2026-12-30": ("Year-End Peak Week", 1.52),
    "2026-12-31": ("New Year's Eve", 1.55),
    "2027-01-01": ("New Year's Day", 1.50),
    "2027-01-14": ("Makar Sankranti / Pongal", 1.30),
    "2027-01-26": ("Republic Day", 1.40),
    "2027-03-22": ("Holi", 1.45),
    "2027-03-26": ("Good Friday", 1.32),
    "2027-08-15": ("Independence Day", 1.42),
    "2027-10-02": ("Gandhi Jayanti", 1.42),
    "2027-10-10": ("Dussehra", 1.40),
    "2027-10-29": ("Diwali", 1.55),
    "2027-12-25": ("Christmas", 1.52),
    "2027-12-31": ("New Year's Eve", 1.55),
}

HOURS = list(range(6, 24))  # 6 AM .. 11 PM (18 slots)

# Relative hourly intensity weights (0.0 – 1.0) per category across HOURS (6..23)
CATEGORY_HOURLY_CURVES: dict[str, list[float]] = {
    "heritage and monuments": [0.18, 0.30, 0.48, 0.72, 0.88, 0.94, 0.85, 0.76, 0.78, 0.86, 0.92, 0.78, 0.42, 0.14, 0.08, 0.05, 0.03, 0.02],
    "religious":              [0.62, 0.78, 0.85, 0.72, 0.58, 0.48, 0.42, 0.38, 0.46, 0.56, 0.68, 0.82, 0.96, 0.92, 0.64, 0.34, 0.18, 0.08],
    "beaches":                [0.24, 0.32, 0.38, 0.34, 0.28, 0.24, 0.26, 0.32, 0.44, 0.64, 0.88, 1.00, 0.90, 0.68, 0.48, 0.34, 0.22, 0.12],
    "mountains":              [0.36, 0.52, 0.68, 0.82, 0.92, 0.96, 0.86, 0.78, 0.74, 0.70, 0.66, 0.52, 0.34, 0.22, 0.16, 0.10, 0.06, 0.04],
    "nature":                 [0.30, 0.48, 0.64, 0.78, 0.86, 0.90, 0.78, 0.70, 0.74, 0.82, 0.84, 0.62, 0.30, 0.14, 0.08, 0.05, 0.03, 0.02],
    "deserts":                [0.32, 0.44, 0.46, 0.32, 0.20, 0.16, 0.16, 0.24, 0.42, 0.72, 0.98, 1.00, 0.82, 0.60, 0.42, 0.24, 0.12, 0.06],
    "wildlife":               [0.92, 1.00, 0.88, 0.52, 0.22, 0.10, 0.10, 0.16, 0.42, 0.78, 0.92, 0.62, 0.18, 0.08, 0.04, 0.02, 0.01, 0.01],
    "adventure":              [0.42, 0.64, 0.82, 0.94, 0.98, 0.90, 0.72, 0.62, 0.68, 0.80, 0.86, 0.56, 0.24, 0.12, 0.06, 0.04, 0.02, 0.01],
    "offbeat":                [0.24, 0.36, 0.50, 0.64, 0.72, 0.76, 0.68, 0.62, 0.66, 0.72, 0.74, 0.54, 0.28, 0.14, 0.08, 0.04, 0.02, 0.01],
    "festivals":              [0.28, 0.42, 0.56, 0.64, 0.68, 0.64, 0.60, 0.62, 0.70, 0.82, 0.94, 1.00, 0.98, 0.92, 0.76, 0.54, 0.34, 0.18],
    "restaurants":            [0.06, 0.16, 0.32, 0.40, 0.28, 0.48, 0.84, 0.88, 0.52, 0.34, 0.46, 0.64, 0.86, 1.00, 0.92, 0.68, 0.36, 0.16],
    "hotels":                 [0.34, 0.42, 0.50, 0.52, 0.44, 0.38, 0.48, 0.66, 0.84, 0.88, 0.76, 0.62, 0.58, 0.56, 0.50, 0.42, 0.34, 0.28],
    "pubs":                   [0.02, 0.02, 0.02, 0.04, 0.06, 0.14, 0.24, 0.28, 0.32, 0.40, 0.56, 0.72, 0.88, 0.98, 1.00, 0.94, 0.78, 0.56],
    "clubs":                  [0.01, 0.01, 0.01, 0.01, 0.02, 0.02, 0.04, 0.06, 0.10, 0.16, 0.26, 0.40, 0.58, 0.76, 0.90, 1.00, 0.98, 0.86],
}


def format_hour_label(hour: int) -> str:
    if hour == 0:
        return "12 AM"
    if hour < 12:
        return f"{hour} AM"
    if hour == 12:
        return "12 PM"
    return f"{hour - 12} PM"


def congestion_status_label(score: float) -> tuple[str, str]:
    """Return (label, hex_color) for a 0–100 congestion index."""
    if score < 30:
        return ("Chill", "#10B981")
    if score < 55:
        return ("Moderate", "#0EA5E9")
    if score < 78:
        return ("Busy", "#F59E0B")
    return ("Packed", "#F43F5E")


def fetch_open_meteo_weather(
    lat: float,
    lon: float,
    target_date: dt.date,
    timeout: float = 3.0,
) -> dict[str, Any] | None:
    """Fetch zero-key Open-Meteo daily forecast when target_date is within 14 days."""
    today = dt.date.today()
    delta = (target_date - today).days
    if delta < 0 or delta > 14:
        return None
    params = urllib.parse.urlencode({
        "latitude": round(float(lat), 4),
        "longitude": round(float(lon), 4),
        "daily": "temperature_2m_max,precipitation_probability_max",
        "timezone": "Asia/Kolkata",
        "start_date": target_date.isoformat(),
        "end_date": target_date.isoformat(),
    })
    url = f"https://api.open-meteo.com/v1/forecast?{params}"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "IndiaTravelGuide/2.0"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
        daily = payload.get("daily", {})
        t_max = (daily.get("temperature_2m_max") or [None])[0]
        p_rain = (daily.get("precipitation_probability_max") or [None])[0]
        if t_max is None and p_rain is None:
            return None
        return {
            "temp_max_c": float(t_max) if t_max is not None else None,
            "rain_prob_pct": int(round(float(p_rain))) if p_rain is not None else 0,
            "source": "Open-Meteo (free forecast API)",
        }
    except (urllib.error.URLError, TimeoutError, ValueError, KeyError, OSError):
        return None


def _get_holiday_info(target_date: dt.date) -> tuple[str | None, float]:
    iso = target_date.isoformat()
    if iso in INDIAN_HOLIDAYS_2026_2027:
        return INDIAN_HOLIDAYS_2026_2027[iso]
    # Check adjacent bridge-day boost (±1 day from a major holiday)
    for offset in (-1, 1):
        nbr = (target_date + dt.timedelta(days=offset)).isoformat()
        if nbr in INDIAN_HOLIDAYS_2026_2027:
            name, mult = INDIAN_HOLIDAYS_2026_2027[nbr]
            return (f"Near {name}", round(1.0 + (mult - 1.0) * 0.45, 2))
    return (None, 1.0)


def _weather_multiplier(category: str, weather_info: dict[str, Any] | None) -> tuple[float, str | None]:
    if not weather_info:
        return (1.0, None)
    rain = int(weather_info.get("rain_prob_pct") or 0)
    temp = weather_info.get("temp_max_c")
    cat = str(category or "").lower()
    indoor = cat in {"restaurants", "hotels", "pubs", "clubs", "heritage and monuments"}
    mult = 1.0
    notes: list[str] = []
    if rain >= 60:
        if indoor:
            mult *= 1.08 if cat in {"restaurants", "pubs", "clubs"} else 0.90
            notes.append(f"High rain chance ({rain}%)")
        else:
            mult *= 0.72
            notes.append(f"Rain dampening ({rain}% precip)")
    elif rain >= 30 and not indoor:
        mult *= 0.88
        notes.append(f"Light rain risk ({rain}%)")
    if temp is not None:
        if temp >= 39 and not indoor:
            mult *= 0.78
            notes.append(f"Extreme heat ({temp:.0f}°C)")
        else:
            notes.append(f"Max {temp:.0f}°C")
    return (mult, " · ".join(notes) if notes else None)


def forecast_hourly_congestion(
    place_row: dict[str, Any] | Any,
    target_date: dt.date,
    weather_info: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Compute a 6 AM–11 PM predictive congestion profile (0–100 scale)."""
    month_abbr = MONTHS[target_date.month - 1]
    ff_col = get_monthly_footfall_col(month_abbr)
    raw_ff = float(place_row.get(ff_col, 3) if hasattr(place_row, "get") else place_row[ff_col])
    raw_ff = max(1.0, min(5.0, raw_ff))
    category = str(place_row.get("category", "nature")).lower()

    # Seasonality base (1/5 -> 28, 3/5 -> 56, 5/5 -> 84)
    season_base = 14.0 + raw_ff * 14.0

    # Day-of-week multiplier
    wd = target_date.weekday()  # Mon=0 .. Sun=6
    if wd == 5:
        dow_mult, dow_note = 1.24, "Saturday surge (+24%)"
    elif wd == 6:
        dow_mult, dow_note = 1.20, "Sunday surge (+20%)"
    elif wd == 4:
        dow_mult, dow_note = 1.12, "Friday build-up (+12%)"
    elif wd == 0:
        dow_mult, dow_note = 0.88, "Quiet Monday (-12%)"
    else:
        dow_mult, dow_note = 0.94, "Weekday calm (-6%)"

    holiday_name, holiday_mult = _get_holiday_info(target_date)
    wx_mult, wx_note = _weather_multiplier(category, weather_info)

    # Combine without stacking holiday + weekend past realistic peak cap
    combined_mult = min(1.58, dow_mult * (1.0 + (holiday_mult - 1.0) * 0.72) * wx_mult)
    raw_peak = (22.0 + raw_ff * 11.0) * combined_mult
    effective_peak = 98.0 * (1.0 - math.exp(-raw_peak / 48.0))
    curve = CATEGORY_HOURLY_CURVES.get(category, CATEGORY_HOURLY_CURVES["nature"])

    hourly: list[dict[str, Any]] = []
    for hr, w in zip(HOURS, curve):
        score = max(4, min(98, int(round(effective_peak * (0.14 + 0.86 * w)))))
        lbl, clr = congestion_status_label(score)
        hourly.append({
            "hour": hr,
            "hour_label": format_hour_label(hr),
            "score": score,
            "status": lbl,
            "color": clr,
        })

    peak_item = max(hourly, key=lambda x: x["score"])
    # Pick quietest practical daytime slot (exclude dead-of-night hours for sightseeing)
    practical = [h for h in hourly if (17 <= h["hour"] <= 23 if category in {"pubs", "clubs"} else 6 <= h["hour"] <= 19)]
    quiet_item = min(practical or hourly, key=lambda x: x["score"])
    # Day index = average of top 6 busiest hours
    top6 = sorted((h["score"] for h in hourly), reverse=True)[:6]
    day_index = int(round(sum(top6) / len(top6)))
    day_status, day_color = congestion_status_label(day_index)

    factors = [f"{month_abbr} seasonality ({raw_ff:.0f}/5 footfall)", dow_note]
    if holiday_name:
        factors.append(f"Holiday window: {holiday_name}")
    if wx_note:
        factors.append(f"Weather: {wx_note}")

    return {
        "date": target_date.isoformat(),
        "month": month_abbr,
        "hourly": hourly,
        "peak_hour_label": peak_item["hour_label"],
        "peak_score": peak_item["score"],
        "quietest_hour_label": quiet_item["hour_label"],
        "quietest_score": quiet_item["score"],
        "day_congestion_index": day_index,
        "status_label": day_status,
        "status_color": day_color,
        "holiday_name": holiday_name,
        "weather_info": weather_info,
        "factors": factors,
        "provenance": PROVENANCE_LABEL,
    }


def forecast_7day_outlook(
    place_row: dict[str, Any] | Any,
    start_date: dt.date,
) -> list[dict[str, Any]]:
    """Return a compact 7-day modeled congestion outlook starting on start_date."""
    out: list[dict[str, Any]] = []
    for i in range(7):
        d = start_date + dt.timedelta(days=i)
        fc = forecast_hourly_congestion(place_row, d, weather_info=None)
        out.append({
            "date": d.isoformat(),
            "day_short": d.strftime("%a"),
            "date_short": d.strftime("%d %b"),
            "score": fc["day_congestion_index"],
            "status": fc["status_label"],
            "color": fc["status_color"],
            "holiday": fc["holiday_name"],
        })
    return out
