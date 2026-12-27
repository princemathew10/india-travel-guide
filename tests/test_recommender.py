"""Unit tests for the 'My Travels' recommendation & CSV persistence module."""

from __future__ import annotations

from datetime import date

from src.data_loader import load_destinations
from src.recommender import (
    export_visited_csv,
    get_upcoming_month,
    parse_visited_csv,
    recommend_destinations,
)


def test_get_upcoming_month_rolls_over() -> None:
    assert get_upcoming_month(date(2026, 12, 27)) == "Jan"
    assert get_upcoming_month(date(2026, 5, 10)) == "Jun"


def test_recommendations_exclude_visited_and_explain() -> None:
    df = load_destinations()
    visited = ["Taj Mahal", "Agra Fort", "Amber Fort, Jaipur"]
    recs = recommend_destinations(df, visited, target_month="Nov", top_n=5)

    assert len(recs) == 5
    rec_names = {r["name"] for r in recs}
    assert rec_names.isdisjoint(set(visited))
    for r in recs:
        assert 0.0 <= r["score"] <= 100.0
        assert len(r["explanation"]) > 25
        assert r["footfall_status"] in {"official", "estimated"}
        assert r["cost_status"] in {"official", "estimated"}


def test_cold_start_returns_5_valid_picks() -> None:
    df = load_destinations()
    recs = recommend_destinations(df, [], target_month="Dec", top_n=5)
    assert len(recs) == 5
    assert all(r["cold_start"] is True for r in recs)


def test_seasonal_similarity_favours_matching_month_and_profile() -> None:
    df = load_destinations()
    # User loves Himalayan offbeat mountains in summer
    visited = ["Spiti Valley (Kaza & Key Monastery)", "Tirthan Valley & Jibhi", "Ziro Valley"]
    recs = recommend_destinations(df, visited, target_month="Jun", top_n=5)
    assert len(recs) == 5
    assert any("Jun" in r["best_months"] for r in recs)
    assert any(r["category"] in {"mountains", "offbeat", "adventure", "nature"} for r in recs)


def test_visited_csv_roundtrip_and_invalid_handling() -> None:
    df = load_destinations()
    original = ["Taj Mahal", "Hampi Group of Monuments", "Munnar Tea Hills"]
    csv_text = export_visited_csv(original, df)
    assert "Taj Mahal" in csv_text

    # Add an unknown entry to ensure graceful handling
    with_unknown = csv_text + "\nfake-id,Atlantis Mystery Island,Nowhere,beaches\n"
    matched, unknown = parse_visited_csv(with_unknown, df)
    assert set(matched) == set(original)
    assert "Atlantis Mystery Island" in unknown
