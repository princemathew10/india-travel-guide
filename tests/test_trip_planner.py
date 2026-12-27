"""Unit tests for the Trip Planner route optimizer, pacing warnings, cost buckets & CSV export."""

from __future__ import annotations

import copy
import io

import pandas as pd

from src.config_loader import load_cost_config
from src.data_loader import load_destinations, load_osm_pois
from src.trip_planner import START_CITIES, build_itinerary, optimize_route


def test_route_optimization_produces_shorter_order() -> None:
    df = load_destinations()
    picks = df[df["name"].isin(["Gateway of India & Marine Drive, Mumbai", "Amber Fort, Jaipur", "Udaipur Lake Pichola & City Palace"])]
    assert len(picks) == 3
    ordered, legs = optimize_route(START_CITIES["New Delhi"], picks, start_city="New Delhi")
    names = ordered["name"].tolist()
    # From Delhi, Jaipur must precede Mumbai
    assert names.index("Amber Fort, Jaipur") < names.index("Gateway of India & Marine Drive, Mumbai")
    assert sum(lg["distance_km"] for lg in legs) < 1600


def test_pacing_warning_triggers_when_overpacked_and_clears_when_relaxed() -> None:
    df = load_destinations()
    cfg = load_cost_config()
    many_stops = df[df["name"].isin([
        "Taj Mahal", "Amber Fort, Jaipur", "Hampi Group of Monuments",
        "Munnar Tea Hills", "Baga & Calangute Beach", "Darjeeling & Tiger Hill",
    ])]
    overpacked_plan = build_itinerary("New Delhi", many_stops, "Nov", num_days=3, num_travellers=2, luxury_level="Mid-range", config=cfg)
    assert overpacked_plan["pacing"]["is_overpacked"] is True
    assert overpacked_plan["pacing"]["severity"] == "overpacked"

    relaxed_stops = df[df["name"].isin(["Taj Mahal", "Agra Fort"])]
    relaxed_plan = build_itinerary("New Delhi", relaxed_stops, "Nov", num_days=5, num_travellers=2, luxury_level="Mid-range", config=cfg)
    assert relaxed_plan["pacing"]["is_overpacked"] is False
    assert relaxed_plan["pacing"]["severity"] == "ok"


def test_cost_buckets_scaling_and_editable_config() -> None:
    df = load_destinations()
    osm_df = load_osm_pois()
    cfg = load_cost_config()
    picks = df[df["name"].isin(["Amber Fort, Jaipur", "Udaipur Lake Pichola & City Palace"])]

    budget = build_itinerary("New Delhi", picks, "Nov", 5, 2, "Budget", config=cfg, osm_df=osm_df)["cost_breakdown"]
    mid = build_itinerary("New Delhi", picks, "Nov", 5, 2, "Mid-range", config=cfg, osm_df=osm_df)["cost_breakdown"]
    luxury = build_itinerary("New Delhi", picks, "Nov", 5, 2, "Luxury", config=cfg, osm_df=osm_df)["cost_breakdown"]
    mid_4 = build_itinerary("New Delhi", picks, "Nov", 5, 4, "Mid-range", config=cfg, osm_df=osm_df)["cost_breakdown"]

    for bucket in ("transport", "stay", "food", "local_travel", "activities"):
        assert bucket in mid
        assert 0 <= mid[bucket]["min"] <= mid[bucket]["max"]

    assert budget["total_max"] < mid["total_max"] < luxury["total_max"]
    assert mid_4["total_min"] > mid["total_min"]

    # Confirm config edits propagate directly into cost calculation
    custom_cfg = copy.deepcopy(cfg)
    custom_cfg["luxury_levels"]["Mid-range"]["food_per_person_day"]["min"] = 5000
    custom_cfg["luxury_levels"]["Mid-range"]["food_per_person_day"]["max"] = 8000
    custom_cb = build_itinerary("New Delhi", picks, "Nov", 5, 2, "Mid-range", config=custom_cfg)["cost_breakdown"]
    assert custom_cb["food"]["min"] > mid["food"]["min"]


def test_csv_export_parses_cleanly() -> None:
    df = load_destinations()
    picks = df[df["name"].isin(["Taj Mahal", "Amber Fort, Jaipur"])]
    plan = build_itinerary("New Delhi", picks, "Dec", 4, 2, "Mid-range")
    parsed = pd.read_csv(io.StringIO(plan["csv_export"]))
    assert not parsed.empty
    assert "Itinerary" in set(parsed["Section"].unique())
    assert "Cost_Breakdown" in set(parsed["Section"].unique())
    assert "Cost_Total" in set(parsed["Section"].unique())
