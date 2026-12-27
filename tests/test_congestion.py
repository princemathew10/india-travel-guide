"""Unit tests for the free Predictive Congestion Forecaster."""

from __future__ import annotations

import datetime as dt

from src.congestion import (
    PROVENANCE_LABEL,
    forecast_7day_outlook,
    forecast_hourly_congestion,
)
from src.data_loader import load_destinations


def _sample_row(name: str = "Taj Mahal"):
    df = load_destinations()
    return df[df["name"] == name].iloc[0]


def test_hourly_scores_within_0_to_100_and_honest_provenance() -> None:
    row = _sample_row("Taj Mahal")
    fc = forecast_hourly_congestion(row, dt.date(2026, 11, 10))
    assert len(fc["hourly"]) == 18
    for h in fc["hourly"]:
        assert 0 <= h["score"] <= 100
    assert 0 <= fc["day_congestion_index"] <= 100
    assert fc["provenance"] == PROVENANCE_LABEL
    assert "Modeled Forecast" in fc["provenance"]
    assert "not live" in fc["provenance"].lower()


def test_weekend_and_holiday_higher_than_weekday() -> None:
    row = _sample_row("Taj Mahal")
    # Monday non-holiday vs Saturday vs Diwali Sunday
    mon = forecast_hourly_congestion(row, dt.date(2026, 11, 16))  # Monday
    sat = forecast_hourly_congestion(row, dt.date(2026, 11, 21))  # Saturday
    diwali = forecast_hourly_congestion(row, dt.date(2026, 11, 8))  # Diwali Sunday

    assert sat["day_congestion_index"] >= mon["day_congestion_index"]
    assert diwali["day_congestion_index"] >= sat["day_congestion_index"]
    assert diwali["holiday_name"] == "Diwali"


def test_nightclub_peaks_late_vs_wildlife_morning() -> None:
    df = load_destinations()
    club = df[df["category"] == "clubs"].iloc[0]
    park = df[df["category"] == "wildlife"].iloc[0]

    fc_club = forecast_hourly_congestion(club, dt.date(2026, 11, 21))
    fc_park = forecast_hourly_congestion(park, dt.date(2026, 11, 21))

    club_peak_hr = max(fc_club["hourly"], key=lambda x: x["score"])["hour"]
    park_peak_hr = max(fc_park["hourly"], key=lambda x: x["score"])["hour"]
    assert club_peak_hr >= 20
    assert park_peak_hr <= 10


def test_weather_dampening_and_7day_outlook() -> None:
    row = _sample_row("Hawa Mahal & Pink City, Jaipur")
    dry = forecast_hourly_congestion(row, dt.date(2026, 11, 18), weather_info={"temp_max_c": 26, "rain_prob_pct": 0})
    rainy = forecast_hourly_congestion(row, dt.date(2026, 11, 18), weather_info={"temp_max_c": 26, "rain_prob_pct": 85})
    assert rainy["day_congestion_index"] <= dry["day_congestion_index"]

    outlook = forecast_7day_outlook(row, dt.date(2026, 11, 16))
    assert len(outlook) == 7
    assert all(0 <= d["score"] <= 100 for d in outlook)
