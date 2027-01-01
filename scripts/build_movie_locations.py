"""Build data/movie_locations.csv (unique iconic filming places + real location photos).

Run:
    python3 scripts/build_movie_locations.py
"""

from __future__ import annotations

import json
import math
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = REPO_ROOT / "data"
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
if str(REPO_ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "scripts"))

from movie_locations_catalog import MOVIE_LOCATIONS_CATALOG

WIKI_QUERY_API = "https://en.wikipedia.org/w/api.php"
USER_AGENT = "IndiaTravelGuide/2.0 (https://github.com/princemathew10/india-travel-guide)"

REQUIRED_COLS = [
    "id",
    "iconic_rank_score",
    "movie_name",
    "release_year",
    "also_featured_in",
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
]

EXPECTED_GROUPS = [
    "Bollywood",
    "Kollywood",
    "Tollywood",
    "Mollywood",
    "Sandalwood",
    "Other Indian Cinema",
]


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0088
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2.0) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2.0) ** 2
    return 2.0 * r * math.asin(min(1.0, math.sqrt(a)))


def fetch_wiki_thumbnails_batched(slugs: list[str], batch_size: int = 45, thumb_size: int = 640) -> dict[str, str]:
    """Fetch HTTPS thumbnails in polite batches via MediaWiki pageimages API (zero key)."""
    cache: dict[str, str] = {}
    title_to_slugs: dict[str, list[str]] = {}
    for slug in slugs:
        clean = str(slug or "").strip()
        if not clean:
            continue
        title = urllib.parse.unquote(clean).replace("_", " ").strip()
        title_to_slugs.setdefault(title, []).append(clean)

    all_titles = sorted(title_to_slugs.keys())
    for i in range(0, len(all_titles), batch_size):
        chunk = all_titles[i : i + batch_size]
        params = urllib.parse.urlencode(
            {
                "action": "query",
                "titles": "|".join(chunk),
                "prop": "pageimages",
                "piprop": "thumbnail",
                "pithumbsize": str(thumb_size),
                "pilicense": "any",
                "redirects": "1",
                "format": "json",
            }
        )
        url = f"{WIKI_QUERY_API}?{params}"
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        try:
            with urllib.request.urlopen(req, timeout=12.0) as resp:
                if resp.status != 200:
                    continue
                payload = json.loads(resp.read().decode("utf-8"))
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, ValueError) as exc:
            print(f"  [warn] batch {i // batch_size + 1} skipped: {exc}")
            continue

        query = payload.get("query", {})
        norm_map = {n["from"]: n["to"] for n in query.get("normalized", []) if "from" in n and "to" in n}
        redir_map = {r["from"]: r["to"] for r in query.get("redirects", []) if "from" in r and "to" in r}
        page_thumbs: dict[str, str] = {}
        for page in query.get("pages", {}).values():
            p_title = str(page.get("title", "")).strip()
            src = str(page.get("thumbnail", {}).get("source", "") or "").strip()
            if src.startswith("http://"):
                src = "https://" + src[len("http://") :]
            if p_title and src.startswith("https://"):
                page_thumbs[p_title] = src

        for orig_title in chunk:
            cur = orig_title
            for _ in range(5):
                nxt = redir_map.get(norm_map.get(cur, cur), norm_map.get(cur, cur))
                if nxt == cur:
                    break
                cur = nxt
            thumb_url = page_thumbs.get(cur, "") or page_thumbs.get(orig_title, "")
            if thumb_url:
                for orig_slug in title_to_slugs[orig_title]:
                    cache[orig_slug] = thumb_url
    return cache


def _tokenize(text: str) -> set[str]:
    stop = {"the", "of", "and", "in", "at", "fort", "temple", "hills", "valley", "lake", "beach", "district", "city"}
    raw = "".join(ch.lower() if ch.isalnum() else " " for ch in str(text))
    return {tok for tok in raw.split() if len(tok) >= 4 and tok not in stop}


def match_linked_destination(row: dict[str, Any], dest_records: list[dict[str, Any]]) -> str:
    """Auto-link a filming location to the closest exact or token-matched destination (<=70 km)."""
    loc_name = str(row["location_name"])
    city = str(row["city_or_region"])
    state = str(row["state"])
    lat, lon = float(row["latitude"]), float(row["longitude"])
    tokens = _tokenize(f"{loc_name} {city}")

    best_tok_name = ""
    best_tok_score = 0
    best_tok_dist = 999.0
    for d in dest_records:
        dist = haversine_km(lat, lon, d["lat"], d["lon"])
        if dist > 70.0:
            continue
        overlap = len(tokens & d["tokens"])
        if d["state"] == state and overlap >= 1:
            if overlap > best_tok_score or (overlap == best_tok_score and dist < best_tok_dist):
                best_tok_score = overlap
                best_tok_dist = dist
                best_tok_name = d["name"]
    if best_tok_name:
        return best_tok_name

    nearest_name = ""
    nearest_dist = 999.0
    for d in dest_records:
        dist = haversine_km(lat, lon, d["lat"], d["lon"])
        if dist < nearest_dist:
            nearest_dist = dist
            nearest_name = d["name"]
    return nearest_name if nearest_dist <= 70.0 else ""


def _spread_adjacent_movies(df: pd.DataFrame) -> pd.DataFrame:
    """Sort by iconic_rank_score desc while avoiding identical movie_name on consecutive rows."""
    remaining = df.sort_values(
        ["iconic_rank_score", "is_trending", "location_name"],
        ascending=[False, False, True],
    ).to_dict("records")
    ordered: list[dict[str, Any]] = []
    while remaining:
        last_movie = ordered[-1]["movie_name"] if ordered else None
        pick_idx = 0
        for i, cand in enumerate(remaining):
            if cand["movie_name"] != last_movie:
                pick_idx = i
                break
        ordered.append(remaining.pop(pick_idx))
    return pd.DataFrame(ordered)


def main() -> None:
    states_df = pd.read_csv(DATA_DIR / "official_state_tourism_2025.csv")
    valid_states = set(states_df["state"].astype(str).str.strip().tolist())

    dest_df = pd.read_csv(DATA_DIR / "destinations.csv")
    dest_only = dest_df[dest_df["record_type"] == "destination"].copy()
    valid_dest_names = set(dest_only["name"].astype(str).tolist())
    dest_records = [
        {
            "name": str(r["name"]),
            "state": str(r["state"]),
            "lat": float(r["latitude"]),
            "lon": float(r["longitude"]),
            "tokens": _tokenize(str(r["name"])),
        }
        for _, r in dest_only.iterrows()
    ]

    # Seed from existing cached CSV URLs so transient network drops never lose thumbnails
    existing_cache: dict[str, str] = {}
    out_path = DATA_DIR / "movie_locations.csv"
    if out_path.exists():
        prev = pd.read_csv(out_path)
        for _, pr in prev.iterrows():
            for sk, uk in (("wiki_movie_slug", "movie_image_url"), ("wiki_place_slug", "location_image_url")):
                sv = str(pr.get(sk, "") or "").strip()
                uv = str(pr.get(uk, "") or "").strip()
                if sv and uv and uv.startswith("https://"):
                    existing_cache[sv] = uv

    unique_place_slugs: set[str] = set()
    unique_movie_slugs: set[str] = set()
    for entry in MOVIE_LOCATIONS_CATALOG:
        for key in ("wiki_place_slug", "wiki_place_fallback_slug"):
            ps = str(entry.get(key, "") or "").strip()
            if ps:
                unique_place_slugs.add(ps)
        ms = str(entry.get("wiki_movie_slug", "") or "").strip()
        if ms:
            unique_movie_slugs.add(ms)

    print(f"Fetching high-res thumbnails for {len(unique_place_slugs)} place slugs & {len(unique_movie_slugs)} movie slugs...")
    place_cache = {k: v for k, v in existing_cache.items() if k in unique_place_slugs}
    place_cache.update(fetch_wiki_thumbnails_batched(sorted(unique_place_slugs), batch_size=40, thumb_size=640))

    movie_cache = {k: v for k, v in existing_cache.items() if k in unique_movie_slugs}
    missing_movies = [s for s in sorted(unique_movie_slugs) if s not in movie_cache]
    if missing_movies:
        movie_cache.update(fetch_wiki_thumbnails_batched(missing_movies, batch_size=45, thumb_size=500))

    rows: list[dict[str, Any]] = []
    for entry in MOVIE_LOCATIONS_CATALOG:
        ms = str(entry.get("wiki_movie_slug", "") or "").strip()
        ps = str(entry.get("wiki_place_slug", "") or "").strip()
        pfb = str(entry.get("wiki_place_fallback_slug", "") or "").strip()
        loc_img = place_cache.get(ps, "") or place_cache.get(pfb, "")
        linked = match_linked_destination(entry, dest_records)
        rows.append(
            {
                "id": str(entry["id"]).strip(),
                "iconic_rank_score": int(entry.get("iconic_rank_score", 50)),
                "movie_name": str(entry["movie_name"]).strip(),
                "release_year": int(entry["release_year"]),
                "also_featured_in": str(entry.get("also_featured_in", "") or "").strip(),
                "industry": str(entry["industry"]).strip(),
                "industry_group": str(entry["industry_group"]).strip(),
                "is_trending": bool(entry.get("is_trending", False)),
                "location_name": str(entry["location_name"]).strip(),
                "city_or_region": str(entry["city_or_region"]).strip(),
                "state": str(entry["state"]).strip(),
                "latitude": round(float(entry["latitude"]), 4),
                "longitude": round(float(entry["longitude"]), 4),
                "scene_tag": str(entry["scene_tag"]).strip(),
                "scene_description": str(entry["scene_description"]).strip(),
                "famous_song_or_quote": str(entry.get("famous_song_or_quote", "") or "").strip(),
                "best_time_of_day": str(entry["best_time_of_day"]).strip(),
                "linked_destination": linked,
                "wiki_movie_slug": ms,
                "wiki_place_slug": ps,
                "movie_image_url": movie_cache.get(ms, ""),
                "location_image_url": loc_img,
                "verification_source": str(entry["verification_source"]).strip(),
                "provenance_status": "verified",
            }
        )

    df = _spread_adjacent_movies(pd.DataFrame(rows))[REQUIRED_COLS]

    # Strict validation assertions
    assert len(df) >= 105, f"Expected >= 105 iconic places, got {len(df)}"
    assert df["id"].is_unique, f"Duplicate IDs: {df[df['id'].duplicated()]['id'].tolist()}"
    assert df["location_name"].is_unique, f"Duplicate locations: {df[df['location_name'].duplicated()]['location_name'].tolist()}"
    assert df["iconic_rank_score"].between(1, 100).all(), "iconic_rank_score out of 1..100"

    bad_states = sorted(set(df["state"]) - valid_states)
    assert not bad_states, f"Invalid official State/UT names: {bad_states}"

    assert df["latitude"].between(6.5, 37.5).all(), "Latitude out of India bounds"
    assert df["longitude"].between(68.0, 97.5).all(), "Longitude out of India bounds"
    assert df["release_year"].between(1950, 2026).all(), "Release year out of range"

    bad_links = [lk for lk in df["linked_destination"] if lk and lk not in valid_dest_names]
    assert not bad_links, f"Invalid linked_destination values: {bad_links}"

    missing_groups = [g for g in EXPECTED_GROUPS if g not in set(df["industry_group"])]
    assert not missing_groups, f"Missing industry groups: {missing_groups}"

    df.to_csv(out_path, index=False)

    # Update provenance_manifest.json cleanly
    manifest_path = DATA_DIR / "provenance_manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else {}

    summary = manifest.setdefault("dataset_summary", {})
    summary["movie_locations_count"] = int(len(df))
    summary["movie_trending_count"] = int(df["is_trending"].sum())
    summary["movie_industries_covered"] = {
        k: int(v) for k, v in df["industry_group"].value_counts().to_dict().items()
    }
    summary["movie_place_thumbs_cached"] = int((df["location_image_url"].str.len() > 0).sum())
    summary["movie_poster_thumbs_cached"] = int((df["movie_image_url"].str.len() > 0).sum())

    sources = manifest.setdefault("official_sources", [])
    sources = [s for s in sources if "Reel Point Filming Locations" not in str(s.get("name", ""))]
    sources.append(
        {
            "name": "Reel Point Filming Locations & Wikipedia Location Photography",
            "coverage": (
                f"{len(df)} unique iconic filming places across Bollywood, Kollywood, Tollywood, "
                "Mollywood, Sandalwood, Marathi, Bengali, Punjabi, Gujarati, Assamese, Odia & international shoots"
            ),
            "status": "verified (media citations, state tourism boards & Wikipedia pageimages API)",
            "reference_url": "https://en.wikipedia.org/w/api.php",
            "notes": (
                f"Generated {datetime.now(timezone.utc).isoformat()} ordered by iconic place prestige "
                "with location-first high-res Wikimedia photography (zero runtime API calls, zero paid keys)."
            ),
        }
    )
    manifest["official_sources"] = sources
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

    place_hits = int((df["location_image_url"].str.len() > 0).sum())
    link_hits = int((df["linked_destination"].str.len() > 0).sum())
    print(f"\nBuilt {out_path} with {len(df)} UNIQUE iconic filming places!")
    print("By industry_group:")
    for grp, cnt in df["industry_group"].value_counts().items():
        print(f"  - {grp}: {cnt}")
    print(f"Trending entries: {int(df['is_trending'].sum())}")
    print(f"Location photos cached:       {place_hits}/{len(df)} ({100*place_hits/len(df):.1f}%)")
    print(f"Linked to Trip Planner dests: {link_hits}/{len(df)} ({100*link_hits/len(df):.1f}%)")
    if place_hits < len(df):
        misses = df[df["location_image_url"].str.len() == 0][["id", "location_name", "wiki_place_slug"]]
        print("Missing location photos:\n", misses.to_string(index=False))


if __name__ == "__main__":
    main()
