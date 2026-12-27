"""Unit tests for the 'Find My Vibe' multi-dimension matcher."""

from __future__ import annotations

from src.data_loader import load_destinations
from src.vibe_matcher import VIBE_OPTIONS, match_vibes


def test_party_beach_nightlife_ranks_coastal_party_high() -> None:
    df = load_destinations()
    prefs = {
        "atmosphere": ["Party"],
        "terrain": ["Beach"],
        "interests": ["Nightlife"],
        "travel_group": ["Friends"],
    }
    res = match_vibes(df, prefs, month="Dec", top_n=15)
    assert not res.empty
    assert (res["match_score"].between(0.0, 100.0)).all()
    assert res["match_score"].is_monotonic_decreasing
    top_states = set(res.head(8)["state"].tolist())
    assert "Goa" in top_states or "Maharashtra" in top_states


def test_calm_mountain_offbeat_ranks_hill_retreats_high() -> None:
    df = load_destinations()
    prefs = {
        "atmosphere": ["Calm"],
        "crowd_pref": ["Less crowded"],
        "terrain": ["Mountain"],
        "style": ["Offbeat"],
        "energy": ["Adventure"],
        "accessibility": ["Remote"],
    }
    res = match_vibes(df, prefs, month="Jun", top_n=10, include_venues=False)
    assert not res.empty
    assert float(res.iloc[0]["match_score"]) >= 75.0
    assert "Mountain" in res.iloc[0]["matched_traits"] or "Offbeat" in res.iloc[0]["matched_traits"]


def test_empty_preferences_returns_neutral_scores_without_error() -> None:
    df = load_destinations()
    res = match_vibes(df, {}, month="Nov", top_n=10)
    assert len(res) == 10
    assert (res["match_score"] == 50.0).all()


def test_all_dimensions_supported_without_error() -> None:
    df = load_destinations()
    prefs = {k: [v[0]] for k, v in VIBE_OPTIONS.items()}
    res = match_vibes(df, prefs, month="Nov", top_n=10)
    assert len(res) == 10
    assert (res["match_score"].between(0.0, 100.0)).all()
