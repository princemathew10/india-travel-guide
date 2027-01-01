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


def test_visitor_counts_and_triangulated_ratings_valid() -> None:
    df = load_destinations()
    osm_df = load_osm_pois()

    assert "annual_visitors_est" in df.columns
    assert (df["annual_visitors_est"] > 0).all()
    for m in MONTHS:
        vcol = f"visitors_{m.lower()}"
        assert vcol in df.columns
        assert (df[vcol] > 0).all()

    assert (df["rating_score"].between(1.0, 5.0)).all()
    assert set(df["rating_status"].unique()).issubset({"triangulated", "estimated"})
    assert (osm_df["rating_score"].between(1.0, 5.0)).all()
    assert int((osm_df["rating_status"] == "triangulated").sum()) >= 50


def test_no_osm_ids_leaked_in_user_facing_descriptions() -> None:
    df = load_destinations()
    for col in ("description", "footfall_source", "geo_source"):
        leaked = df[col].astype(str).str.contains(r"OSM ID|node/|way/", case=False, regex=True).sum()
        assert leaked == 0, f"Found {leaked} leaked OSM ID string(s) in {col}"


def test_nearby_venues_sorted_by_rating_descending() -> None:
    from src.osm_client import get_nearby_osm_pois

    osm_df = load_osm_pois()
    # Near Taj Mahal, Agra
    near = get_nearby_osm_pois(27.1751, 78.0421, osm_df, radius_km=25.0, limit=20)
    assert not near.empty
    assert near["rating_score"].is_monotonic_decreasing
    # Highest-rated Agra hotel/restaurant should appear at the very top
    assert float(near.iloc[0]["rating_score"]) >= 4.7


def test_default_maps_use_osm_and_official_boundaries_without_clusters_by_default() -> None:
    from src.ui.maps import build_explore_map, build_vibe_map
    from src.vibe_matcher import match_vibes

    df = load_destinations()
    exp_map = build_explore_map(df, "Nov")
    exp_html = exp_map.get_root().render()
    assert "India Official Boundaries (36 States/UTs)" in exp_html
    assert "OpenStreetMap (Streets)" in exp_html
    assert "Nov Footfall Heatmap" in exp_html
    assert "Places (Clustered)" in exp_html
    assert "google.com/maps/search/" in exp_html
    # OpenStreetMap is checked by default; Places (Clustered) is unchecked by default
    osm_layer = [c for c in exp_map._children.values() if getattr(c, "layer_name", "") == "OpenStreetMap (Streets)"]
    cluster_layer = [c for c in exp_map._children.values() if getattr(c, "layer_name", "") == "Places (Clustered)"]
    assert osm_layer and osm_layer[0].show is True
    assert cluster_layer and cluster_layer[0].show is False

    vibe_df = match_vibes(df, {"atmosphere": ["Calm"]}, month="Nov", top_n=10)
    vibe_map = build_vibe_map(vibe_df)
    vibe_osm = [c for c in vibe_map._children.values() if getattr(c, "layer_name", "") == "OpenStreetMap (Streets)"]
    assert vibe_osm and vibe_osm[0].show is True
    assert "India Official Boundaries (36 States/UTs)" in vibe_map.get_root().render()


def test_sparse_regions_expanded_and_700_plus_places() -> None:
    df = load_destinations()
    assert len(df) >= 700, f"Expected >=700 places, got {len(df)}"
    state_counts = df["state"].value_counts()
    assert len(state_counts) == 36
    assert int(state_counts.min()) >= 8, f"Expected >=8 places in every State/UT, got:\n{state_counts.tail(10)}"


def test_no_closed_or_junk_venues_present() -> None:
    df = load_destinations()
    osm_df = load_osm_pois()
    banned = ["curlies", "club westend", "the finch", "fashiontv", "uv bar", "antares", "boho box", "camy"]
    for frame_name, frame in [("destinations", df), ("osm_pois", osm_df)]:
        low_names = frame["name"].astype(str).str.lower()
        for tok in banned:
            hits = frame[low_names.str.contains(tok, na=False)]["name"].tolist()
            assert not hits, f"Found closed/sealed venue '{tok}' in {frame_name}: {hits}"


def test_instagram_trending_and_timing_notes_populated() -> None:
    df = load_destinations()
    assert "is_insta_trending" in df.columns
    assert int(df["is_insta_trending"].sum()) >= 100
    assert (df["best_time_of_day"].astype(str).str.strip().str.len() >= 5).all()
    assert (df["least_crowded_time"].astype(str).str.strip().str.len() >= 5).all()
    trending = df[df["is_insta_trending"]]
    assert (trending["insta_vibe_hook"].astype(str).str.strip().str.len() >= 10).all()
    assert (trending["insta_reel_spot"].astype(str).str.strip().str.len() >= 5).all()


def test_streamlit_loaders_use_file_signature_cache_key() -> None:
    from pathlib import Path
    import re
    from src.data_loader import data_cache_key

    sig = data_cache_key("destinations.csv", "movie_locations.csv", include_cost_config=True)
    assert len(sig) == 3
    for name, mtime_ns, size in sig:
        assert name and mtime_ns > 0 and size > 0

    repo = Path(__file__).resolve().parents[1]
    targets = [repo / "app.py"] + sorted((repo / "pages").glob("*.py"))
    for path in targets:
        text = path.read_text(encoding="utf-8")
        for m in re.finditer(r"@st\.cache_data[^\n]*\n\s*def\s+\w+\(([^)]*)\)", text):
            params = m.group(1).strip()
            assert "cache_key" in params and not params.startswith("_cache_key"), (
                f"{path.name} uses unkeyed or underscore-prefixed @st.cache_data arg: ({params})"
            )


def test_instagram_trending_clickable_hashtags_valid() -> None:
    import re
    from src.ui.styles import instagram_hashtag_url, instagram_hashtags_for_place, instagram_hashtags_html

    df = load_destinations()
    trending = df[df["is_insta_trending"]]
    assert len(trending) >= 100
    for _, r in trending.iterrows():
        tags = instagram_hashtags_for_place(str(r["name"]), str(r["state"]))
        assert 2 <= len(tags) <= 3, f"Expected 2-3 tags for {r['name']}, got {tags}"
        lows = [t.lower() for t in tags]
        assert len(lows) == len(set(lows)), f"Duplicate tags for {r['name']}: {tags}"
        for t in tags:
            assert re.fullmatch(r"[A-Za-z0-9]{3,26}", t), f"Invalid hashtag '{t}' for {r['name']}"
            u = instagram_hashtag_url(t)
            assert u == f"https://www.instagram.com/explore/tags/{t.lower()}/"
        snippet = instagram_hashtags_html(str(r["name"]), str(r["state"]))
        assert 'target="_blank"' in snippet and "https://www.instagram.com/explore/tags/" in snippet


def test_filter_insta_trending_state_and_category() -> None:
    from pathlib import Path
    from src.data_loader import filter_insta_trending

    df = load_destinations()
    all_ig = filter_insta_trending(df)
    assert len(all_ig) >= 100
    assert all_ig["is_insta_trending"].all()

    kerala = filter_insta_trending(df, states=["Kerala"])
    assert not kerala.empty
    assert (kerala["state"] == "Kerala").all()
    assert kerala["is_insta_trending"].all()

    multi_state = filter_insta_trending(df, states=["Goa", "Rajasthan"])
    goa = filter_insta_trending(df, states=["Goa"])
    raj = filter_insta_trending(df, states=["Rajasthan"])
    assert set(multi_state["id"]) == (set(goa["id"]) | set(raj["id"]))

    beaches = filter_insta_trending(df, categories=["beaches"])
    assert not beaches.empty
    assert (beaches["category"] == "beaches").all()

    goa_beaches = filter_insta_trending(df, states=["Goa"], categories=["beaches"])
    assert not goa_beaches.empty
    assert (goa_beaches["state"] == "Goa").all()
    assert (goa_beaches["category"] == "beaches").all()

    assert filter_insta_trending(df, states=["Assam"]).empty
    assert filter_insta_trending(df, states=["Kerala"], categories=["deserts"]).empty

    sorted_nov = filter_insta_trending(df, sort_col="visitors_nov")
    vals = sorted_nov["visitors_nov"].tolist()
    assert vals == sorted(vals, reverse=True)

    explore_src = (Path(__file__).resolve().parents[1] / "pages" / "1_Explore.py").read_text(encoding="utf-8")
    assert "filter_insta_trending(" in explore_src
    assert "states=sel_states" in explore_src
    assert "categories=sel_cats" in explore_src


def test_generational_age_labels_have_no_numerical_ranges() -> None:
    from src.data_loader import AGE_GROUP_LABELS

    assert len(AGE_GROUP_LABELS) == 5
    for lbl in AGE_GROUP_LABELS:
        assert not any(ch.isdigit() for ch in lbl), f"Expected generational label without digits, got '{lbl}'"
    assert "Gen Z" in AGE_GROUP_LABELS
    assert "Millennials" in AGE_GROUP_LABELS
    assert "Families & Kids" in AGE_GROUP_LABELS


