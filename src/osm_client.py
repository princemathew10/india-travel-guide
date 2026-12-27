"""Nearby OpenStreetMap POI lookup (cached offline CSV + optional live Overpass query)."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
import requests

OVERPASS_LIVE_ENDPOINTS = [
    "https://overpass.openstreetmap.fr/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
]


def _vectorized_haversine_km(lat: float, lon: float, lats: np.ndarray, lons: np.ndarray) -> np.ndarray:
    r = 6371.0088
    p1 = np.radians(lat)
    p2 = np.radians(lats)
    dp = np.radians(lats - lat)
    dl = np.radians(lons - lon)
    a = np.sin(dp / 2.0) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(dl / 2.0) ** 2
    return 2.0 * r * np.arcsin(np.minimum(1.0, np.sqrt(a)))


def get_nearby_osm_pois(
    lat: float,
    lon: float,
    osm_df: pd.DataFrame,
    radius_km: float = 25.0,
    categories: list[str] | None = None,
    limit: int = 30,
    auto_expand_max_km: float = 80.0,
    sort_by: str = "rating",
) -> pd.DataFrame:
    """Return nearby restaurants, hotels, pubs, and clubs ordered by review/rating score (default) or distance."""
    if osm_df is None or osm_df.empty:
        return pd.DataFrame()

    df = osm_df.copy()
    if categories:
        df = df[df["category"].isin(categories)]
    if df.empty:
        return df

    dists = _vectorized_haversine_km(
        float(lat),
        float(lon),
        df["latitude"].to_numpy(dtype=float),
        df["longitude"].to_numpy(dtype=float),
    )
    df["distance_km"] = np.round(dists, 2)

    nearby = df[df["distance_km"] <= float(radius_km)].copy()
    if nearby.empty and auto_expand_max_km > radius_km:
        nearby = df[df["distance_km"] <= float(auto_expand_max_km)].copy()
    if nearby.empty:
        return nearby

    if sort_by == "rating" and "rating_score" in nearby.columns:
        nearby["rating_score"] = pd.to_numeric(nearby["rating_score"], errors="coerce").fillna(3.5)
        if "review_count" not in nearby.columns:
            nearby["review_count"] = 0
        else:
            nearby["review_count"] = pd.to_numeric(nearby["review_count"], errors="coerce").fillna(0).astype(int)
        nearby = nearby.sort_values(
            ["rating_score", "review_count", "distance_km"],
            ascending=[False, False, True],
        )
    else:
        nearby = nearby.sort_values("distance_km", ascending=True)

    return nearby.head(limit).reset_index(drop=True)


def fetch_live_overpass_pois(
    lat: float,
    lon: float,
    radius_m: int = 5000,
    timeout: int = 12,
) -> tuple[pd.DataFrame, str | None]:
    """Query free public Overpass API live for venues around a destination.

    Returns (dataframe, error_message). Never raises on network/rate-limit errors.
    """
    query = f"""
[out:json][timeout:{timeout}];
(
  node["amenity"="restaurant"]["name"](around:{radius_m},{lat},{lon});
  node["tourism"~"^(hotel|resort)$"]["name"](around:{radius_m},{lat},{lon});
  node["amenity"~"^(pub|bar|nightclub)$"]["name"](around:{radius_m},{lat},{lon});
);
out 50;
"""
    last_err = "No Overpass endpoint responded."
    for ep in OVERPASS_LIVE_ENDPOINTS:
        try:
            resp = requests.post(
                ep,
                data={"data": query},
                timeout=timeout + 4,
                headers={"User-Agent": "IndiaTravelGuide-App/1.0"},
            )
            if resp.status_code != 200:
                last_err = f"Overpass returned HTTP {resp.status_code}"
                continue
            elements = resp.json().get("elements", [])
            rows: list[dict[str, Any]] = []
            for el in elements:
                tags = el.get("tags") or {}
                name = tags.get("name:en") or tags.get("name")
                if not name or "lat" not in el or "lon" not in el:
                    continue
                amenity = (tags.get("amenity") or "").lower()
                tourism = (tags.get("tourism") or "").lower()
                if amenity == "nightclub":
                    cat = "clubs"
                elif amenity in {"pub", "bar"}:
                    cat = "pubs"
                elif amenity == "restaurant":
                    cat = "restaurants"
                elif tourism in {"hotel", "resort"}:
                    cat = "hotels"
                else:
                    continue
                rows.append({
                    "osm_id": f"{el.get('type', 'node')}/{el.get('id')}",
                    "name": name.strip(),
                    "category": cat,
                    "state": "",
                    "hub_city": "Live query",
                    "latitude": float(el["lat"]),
                    "longitude": float(el["lon"]),
                    "cuisine_or_type": str(tags.get("cuisine") or tourism or amenity).replace(";", ", "),
                    "osm_tags": "",
                    "osm_url": f"https://www.openstreetmap.org/{el.get('type', 'node')}/{el.get('id')}",
                    "source": "OpenStreetMap (Live)",
                    "rating_score": 3.7,
                    "review_count": 0,
                    "rating_status": "estimated",
                    "rating_source": "OpenStreetMap live query (unrated)",
                    "review_highlights": "",
                })
            if not rows:
                return pd.DataFrame(), None
            res = pd.DataFrame(rows)
            res["distance_km"] = np.round(
                _vectorized_haversine_km(lat, lon, res["latitude"].to_numpy(float), res["longitude"].to_numpy(float)),
                2,
            )
            return res.sort_values(["rating_score", "distance_km"], ascending=[False, True]).reset_index(drop=True), None
        except Exception as exc:  # noqa: BLE001
            last_err = f"{type(exc).__name__}: {exc}"

    # Fallback: Photon OpenStreetMap Search API (same ODbL OSM nodes/ways)
    try:
        rows = []
        hdr = {"User-Agent": "IndiaTravelGuide-App/1.0"}
        for cat, q_term, tag in [
            ("restaurants", "restaurant", "amenity:restaurant"),
            ("hotels", "hotel", "tourism:hotel"),
            ("pubs", "pub", "amenity:pub"),
            ("clubs", "nightclub", "amenity:nightclub"),
        ]:
            resp = requests.get(
                "https://photon.komoot.io/api/",
                params={
                    "q": q_term,
                    "osm_tag": tag,
                    "bbox": f"{lon - 0.15:.4f},{lat - 0.15:.4f},{lon + 0.15:.4f},{lat + 0.15:.4f}",
                    "limit": 8,
                },
                timeout=10,
                headers=hdr,
            )
            if resp.status_code != 200:
                continue
            for feat in resp.json().get("features", []):
                props = feat.get("properties") or {}
                geom = (feat.get("geometry") or {}).get("coordinates") or []
                name = props.get("name")
                if not name or len(geom) != 2:
                    continue
                el_type = {"N": "node", "W": "way", "R": "relation"}.get(str(props.get("osm_type", "N")).upper(), "node")
                el_id = props.get("osm_id")
                rows.append({
                    "osm_id": f"{el_type}/{el_id}",
                    "name": str(name).strip(),
                    "category": cat,
                    "state": "",
                    "hub_city": "Live query",
                    "latitude": float(geom[1]),
                    "longitude": float(geom[0]),
                    "cuisine_or_type": str(props.get("osm_value") or cat),
                    "osm_tags": "",
                    "osm_url": f"https://www.openstreetmap.org/{el_type}/{el_id}",
                    "source": "OpenStreetMap (Live)",
                    "rating_score": 3.7,
                    "review_count": 0,
                    "rating_status": "estimated",
                    "rating_source": "OpenStreetMap live query (unrated)",
                    "review_highlights": "",
                })
        if rows:
            res = pd.DataFrame(rows)
            res["distance_km"] = np.round(
                _vectorized_haversine_km(lat, lon, res["latitude"].to_numpy(float), res["longitude"].to_numpy(float)),
                2,
            )
            return res.sort_values(["rating_score", "distance_km"], ascending=[False, True]).reset_index(drop=True), None
    except Exception:  # noqa: BLE001
        pass

    return pd.DataFrame(), last_err
