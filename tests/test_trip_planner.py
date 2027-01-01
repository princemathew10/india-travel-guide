"""Unit tests for the realistic Trip Planner route optimizer, terrain/island logic, return legs, warnings & costs."""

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


def test_realistic_terrain_and_island_transport() -> None:
    df = load_destinations()

    ladakh = df[df["name"].isin(["Pangong Tso"])]
    ladakh_plan = build_itinerary("New Delhi", ladakh, "Jun", 5, 2, "Mid-range", return_to_start=True)
    for lg in ladakh_plan["legs"]:
        assert "train" not in lg["recommended_mode"].lower(), f"Ladakh leg should never suggest train: {lg}"
        assert "flight" in lg["recommended_mode"].lower() or "hill cab" in lg["recommended_mode"].lower()

    andaman = df[df["name"].isin(["Radhanagar Beach, Havelock (Swaraj Dweep)", "Neil Island (Shaheed Dweep) Reefs"])]
    andaman_plan = build_itinerary("Chennai", andaman, "Dec", 5, 2, "Mid-range", return_to_start=False)
    modes = [lg["recommended_mode"].lower() for lg in andaman_plan["legs"]]
    assert all("train" not in m for m in modes), f"Andaman legs must never use train: {modes}"
    assert any("flight" in m for m in modes)
    assert any("ferry" in m for m in modes)


def test_round_trip_includes_return_leg_and_cost() -> None:
    df = load_destinations()
    picks = df[df["name"].isin(["Amber Fort, Jaipur", "Udaipur Lake Pichola & City Palace"])]
    one_way = build_itinerary("New Delhi", picks, "Nov", 5, 2, "Mid-range", return_to_start=False)
    round_trip = build_itinerary("New Delhi", picks, "Nov", 5, 2, "Mid-range", return_to_start=True)

    assert one_way["return_leg"] is None
    assert round_trip["return_leg"] is not None
    assert round_trip["return_leg"]["to_name"] == "New Delhi"
    assert len(round_trip["legs"]) == len(one_way["legs"]) + 1
    assert round_trip["cost_breakdown"]["transport"]["min"] > one_way["cost_breakdown"]["transport"]["min"]


def test_seasonal_warnings_and_distinct_multiday_plan() -> None:
    df = load_destinations()
    osm_df = load_osm_pois()

    ladakh_jan = build_itinerary("New Delhi", df[df["name"] == "Pangong Tso"], "Jan", 4, 2, "Mid-range")
    joined_w = " ".join(ladakh_jan["season_warnings"]).lower()
    assert "acclimatization" in joined_w or "ams" in joined_w

    jaipur_4d = build_itinerary("New Delhi", df[df["name"] == "Amber Fort, Jaipur"], "Nov", 4, 2, "Mid-range", osm_df=osm_df)
    assert len(jaipur_4d["hotel_stay_plan"]) == 1
    assert jaipur_4d["hotel_stay_plan"][0]["nights"] == 3
    mornings = [d["morning"] for d in jaipur_4d["day_plan"]]
    assert len(set(mornings)) >= 3, f"Expected distinct multi-day morning plans, got: {mornings}"
