"""Data integrity & provenance tests for India Travel Guide datasets."""

from __future__ import annotations

import pandas as pd

from src.data_loader import (
    AGE_GROUP_COLS,
    ALL_CATEGORIES,
    MONTHS,
    load_destinations,
    load_official_age_baseline,
    load_official_asi_monuments,
    load_official_state_tourism,
    load_osm_pois,
)


def test_dataset_exceeds_500_places_and_covers_all_india() -> None:
    df = load_destinations()
    assert len(df) > 500, f"Expected >500 places, got {len(df)}"
    assert df["state"].nunique() == 36, f"Expected 36 States & UTs, got {df['state'].nunique()}"
    assert set(ALL_CATEGORIES).issubset(set(df["category"].unique()))
    assert df["id"].is_unique, "Destination IDs must be unique"


def test_coordinates_within_india_bounds() -> None:
    df = load_destinations()
    assert (df["latitude"].between(6.5, 37.5)).all()
    assert (df["longitude"].between(68.0, 97.5)).all()


def test_monthly_footfall_levels_strictly_1_to_5() -> None:
    df = load_destinations()
    for m in MONTHS:
        col = f"footfall_{m.lower()}"
        assert col in df.columns
        assert df[col].notna().all()
        assert df[col].between(1, 5).all()
        assert (df[col] % 1 == 0).all()


def test_age_shares_sum_to_100() -> None:
    df = load_destinations()
    cols = list(AGE_GROUP_COLS.values())
    row_sums = df[cols].sum(axis=1)
    assert (row_sums.between(99.5, 100.5)).all(), f"Bad age sum range: {row_sums.min()}..{row_sums.max()}"


def test_daily_costs_monotonic_by_luxury() -> None:
    df = load_destinations()
    assert (df["cost_budget"] <= df["cost_mid_range"]).all()
    assert (df["cost_mid_range"] <= df["cost_premium"]).all()
    assert (df["cost_premium"] <= df["cost_luxury"]).all()


def test_every_row_has_strict_provenance_labels_and_sources() -> None:
    df = load_destinations()
    for prefix in ("footfall", "age", "cost"):
        st_col = f"{prefix}_status"
        src_col = f"{prefix}_source"
        assert set(df[st_col].unique()).issubset({"official", "estimated"})
        assert df[src_col].notna().all()
        assert (df[src_col].astype(str).str.strip().str.len() > 5).all()

    off_rows = df[df["footfall_status"] == "official"]
    assert len(off_rows) >= 40, "Expected substantial official ASI / shrine board footfall coverage"
    assert (off_rows["annual_visitors_official"].fillna(0) > 0).all()


def test_official_reference_tables_complete() -> None:
    states_df = load_official_state_tourism()
    asi_df = load_official_asi_monuments()
    age_df = load_official_age_baseline()
    osm_df = load_osm_pois()

    assert len(states_df) == 36
    assert (states_df["status"] == "official").all()

    assert len(asi_df) == 145
    assert asi_df["domestic_2024_25"].sum() == 54_231_255
    assert asi_df["foreign_2024_25"].sum() == 2_415_000

    assert len(age_df) >= 10
    assert int(age_df["year"].max()) == 2024

    assert len(osm_df) >= 150
    assert {"restaurants", "hotels", "pubs", "clubs"}.issubset(set(osm_df["category"].unique()))
    assert osm_df["osm_id"].notna().all()
    assert (osm_df["latitude"].between(6.5, 37.5)).all()
    assert (osm_df["longitude"].between(68.0, 97.5)).all()


def test_official_india_geojson_covers_complete_jk_ladakh_and_36_states() -> None:
    from src.data_loader import load_india_geojson

    gj = load_india_geojson()
    feats = gj.get("features", [])
    assert len(feats) == 36, f"Expected 36 States/UTs, got {len(feats)}"

    def _bbox(geom: dict) -> tuple[float, float, float, float]:
        lats, lons = [], []

        def _walk(c):
            if isinstance(c[0], (int, float)):
                lons.append(float(c[0]))
                lats.append(float(c[1]))
            else:
                for x in c:
                    _walk(x)

        _walk(geom["coordinates"])
        return min(lats), max(lats), min(lons), max(lons)

    by_state = {f["properties"]["state"]: _bbox(f["geometry"]) for f in feats}
    assert "Jammu & Kashmir" in by_state
    assert "Ladakh" in by_state
    ladakh = by_state["Ladakh"]
    arun = by_state["Arunachal Pradesh"]
    assert ladakh[1] >= 37.0 and ladakh[2] <= 73.0 and ladakh[3] >= 80.0
    assert arun[3] >= 97.3
