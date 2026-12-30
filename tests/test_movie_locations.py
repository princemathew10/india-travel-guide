"""Unit tests for the Reel Point (Movie Booth) dataset, map builder, and media helpers."""

from __future__ import annotations

from src.data_loader import (
    FILM_INDUSTRY_GROUPS,
    load_destinations,
    load_movie_locations,
    load_official_state_tourism,
)
from src.ui.maps import build_reel_point_map
from src.ui.styles import compact_html, movie_stills_url, youtube_scene_url

REQUIRED_COLS = {
    "id",
    "movie_name",
    "release_year",
    "industry",
    "industry_group",
    "is_trending",
    "location_name",
    "city_or_region",
    "state",
    "latitude",
    "longitude",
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
}


def test_movie_locations_100_plus_and_schema() -> None:
    df = load_movie_locations()
    assert len(df) >= 100, f"Expected >=100 movie locations, got {len(df)}"
    assert REQUIRED_COLS.issubset(set(df.columns))
    assert df["id"].is_unique
    assert df["release_year"].between(1950, 2026).all()
    for col in ("movie_name", "location_name", "scene_tag", "verification_source", "best_time_of_day"):
        assert (df[col].astype(str).str.strip().str.len() >= 2).all(), f"Empty values found in {col}"
    assert (df["scene_description"].astype(str).str.strip().str.len() >= 20).all()


def test_movie_locations_covers_all_six_industries() -> None:
    df = load_movie_locations()
    counts = df["industry_group"].value_counts().to_dict()
    for grp in FILM_INDUSTRY_GROUPS:
        assert counts.get(grp, 0) >= 10, f"Expected >=10 entries for {grp}, got {counts.get(grp, 0)}"

    other_industries = set(df[df["industry_group"] == "Other Indian Cinema"]["industry"].unique())
    assert len(other_industries) >= 4, f"Expected >=4 regional cinemas, got {other_industries}"
    assert int(df["is_trending"].sum()) >= 25
    assert int((df["release_year"] >= 2021).sum()) >= 45


def test_movie_locations_valid_states_coords_and_links() -> None:
    df = load_movie_locations()
    valid_states = set(load_official_state_tourism()["state"].astype(str).str.strip().tolist())
    bad_states = set(df["state"]) - valid_states
    assert not bad_states, f"Invalid official State/UT names: {bad_states}"

    assert df["latitude"].between(6.5, 37.5).all()
    assert df["longitude"].between(68.0, 97.5).all()

    dest_df = load_destinations()
    valid_dests = set(dest_df[dest_df["record_type"] == "destination"]["name"].astype(str).tolist())
    linked = [lk for lk in df["linked_destination"] if lk]
    assert len(linked) >= 80
    bad_links = [lk for lk in linked if lk not in valid_dests]
    assert not bad_links, f"Invalid linked_destination entries: {bad_links}"

    for col in ("scene_description", "verification_source", "location_name"):
        leaked = df[col].astype(str).str.contains(r"OSM ID|node/|way/", case=False, regex=True).sum()
        assert leaked == 0, f"Found {leaked} leaked OSM ID string(s) in {col}"


def test_reel_point_map_default_layers_and_links() -> None:
    df = load_movie_locations().head(20)
    fmap = build_reel_point_map(df)
    rendered = fmap.get_root().render()
    assert "OpenStreetMap (Streets)" in rendered
    assert "India Official Boundaries (36 States/UTs)" in rendered
    assert "Movie Locations (Clustered)" in rendered
    assert "google.com/maps/search/" in rendered
    osm_layer = [c for c in fmap._children.values() if getattr(c, "layer_name", "") == "OpenStreetMap (Streets)"]
    assert osm_layer and osm_layer[0].show is True


def test_media_helper_urls_and_compact_html() -> None:
    yt = youtube_scene_url("Manjummel Boys", "Devil's Kitchen Pit Rescue", "Kanmani Anbodu")
    assert yt.startswith("https://www.youtube.com/results?search_query=")
    assert "Manjummel" in yt
    stills = movie_stills_url("Chhaava", "Dhom Dam")
    assert stills.startswith("https://www.google.com/search?tbm=isch&q=")
    assert "Chhaava" in stills
    html_out = compact_html("    <div>\n        <span>Hi</span>\n    </div>")
    assert html_out == "<div><span>Hi</span></div>"
