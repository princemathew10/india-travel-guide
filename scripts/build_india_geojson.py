"""Build compact Survey of India-aligned 36-state GeoJSON (complete J&K, Ladakh & Arunachal Pradesh).

Source: https://raw.githubusercontent.com/udit-001/india-maps-data/main/geojson/india.geojson
Simplifies polygon rings using pure-Python Ramer-Douglas-Peucker so Folium maps stay snappy
offline and on Streamlit Community Cloud while preserving India's complete official outer boundary.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import requests

REPO_ROOT = Path(__file__).resolve().parents[1]
OUTPUT_PATH = REPO_ROOT / "data" / "india_states_official.geojson"
SOURCE_URL = "https://raw.githubusercontent.com/udit-001/india-maps-data/main/geojson/india.geojson"

NAME_STANDARDIZE = {
    "Andaman and Nicobar Islands": "Andaman & Nicobar Islands",
    "Dadra and Nagar Haveli and Daman and Diu": "Dadra & Nagar Haveli and Daman & Diu",
    "Jammu and Kashmir": "Jammu & Kashmir",
}


def _perp_dist(pt: list[float], start: list[float], end: list[float]) -> float:
    dx, dy = end[0] - start[0], end[1] - start[1]
    if dx == 0.0 and dy == 0.0:
        return math.hypot(pt[0] - start[0], pt[1] - start[1])
    t = max(0.0, min(1.0, ((pt[0] - start[0]) * dx + (pt[1] - start[1]) * dy) / (dx * dx + dy * dy)))
    proj_x = start[0] + t * dx
    proj_y = start[1] + t * dy
    return math.hypot(pt[0] - proj_x, pt[1] - proj_y)


def _rdp(pts: list[list[float]], tol: float) -> list[list[float]]:
    if len(pts) <= 2:
        return pts
    # Iterative stack-based RDP to avoid recursion depth limits on huge rings
    keep = [False] * len(pts)
    keep[0] = True
    keep[-1] = True
    stack = [(0, len(pts) - 1)]
    while stack:
        lo, hi = stack.pop()
        max_d = -1.0
        idx = lo
        for i in range(lo + 1, hi):
            d = _perp_dist(pts[i], pts[lo], pts[hi])
            if d > max_d:
                max_d = d
                idx = i
        if max_d > tol:
            keep[idx] = True
            stack.append((lo, idx))
            stack.append((idx, hi))
    return [pts[i] for i, flag in enumerate(keep) if flag]


def _simplify_ring(ring: list[list[float]], tol: float) -> list[list[float]]:
    if len(ring) <= 5:
        return [[round(float(x), 4), round(float(y), 4)] for x, y in ring]
    closed = ring[0] == ring[-1]
    open_pts = ring[:-1] if closed else list(ring)
    # Split closed ring near halfway so RDP keeps far corners accurately
    if closed and len(open_pts) > 8:
        mid = len(open_pts) // 2
        part1 = _rdp(open_pts[: mid + 1], tol)
        part2 = _rdp(open_pts[mid:] + [open_pts[0]], tol)
        simp = part1[:-1] + part2[:-1]
    else:
        simp = _rdp(open_pts, tol)
    if len(simp) < 3:
        simp = open_pts[:3]
    out = [[round(float(x), 4), round(float(y), 4)] for x, y in simp]
    if closed and out[0] != out[-1]:
        out.append(list(out[0]))
    return out


def _simplify_geometry(geom: dict[str, Any], tol: float) -> dict[str, Any]:
    gtype = geom["type"]
    coords = geom["coordinates"]
    if gtype == "Polygon":
        return {"type": "Polygon", "coordinates": [_simplify_ring(r, tol) for r in coords]}
    if gtype == "MultiPolygon":
        return {"type": "MultiPolygon", "coordinates": [[_simplify_ring(r, tol) for r in poly] for poly in coords]}
    return geom


def _bbox(geom: dict[str, Any]) -> tuple[float, float, float, float]:
    lats: list[float] = []
    lons: list[float] = []

    def walk(c: Any) -> None:
        if isinstance(c[0], (int, float)):
            lons.append(float(c[0]))
            lats.append(float(c[1]))
        else:
            for item in c:
                walk(item)

    walk(geom["coordinates"])
    return min(lats), max(lats), min(lons), max(lons)


def main() -> None:
    print(f"Fetching {SOURCE_URL} ...", flush=True)
    resp = requests.get(SOURCE_URL, timeout=30, headers={"User-Agent": "IndiaTravelGuide/1.0"})
    resp.raise_for_status()
    raw = resp.json()
    feats = raw.get("features", [])

    # 34 state-level features (district is missing/empty) + single-district UTs Chandigarh & Lakshadweep
    selected: list[dict[str, Any]] = []
    seen_states: set[str] = set()

    for f in feats:
        props = f.get("properties") or {}
        st_raw = str(props.get("st_nm") or "").strip()
        if not st_raw:
            continue
        if not props.get("district"):
            if st_raw not in seen_states:
                selected.append(f)
                seen_states.add(st_raw)

    # Add Chandigarh & Lakshadweep if only present as district polygons
    for ut_name in ("Chandigarh", "Lakshadweep"):
        if ut_name not in seen_states:
            cands = [f for f in feats if str((f.get("properties") or {}).get("st_nm") or "").strip() == ut_name]
            if not cands:
                raise ValueError(f"Missing UT feature in source GeoJSON: {ut_name}")
            selected.append(cands[0])
            seen_states.add(ut_name)

    simplified_features: list[dict[str, Any]] = []
    state_bboxes: dict[str, tuple[float, float, float, float]] = {}

    for f in selected:
        props = f.get("properties") or {}
        st_raw = str(props["st_nm"]).strip()
        st_std = NAME_STANDARDIZE.get(st_raw, st_raw)
        # Keep fine detail on tiny island UTs
        tol = 0.002 if st_std in {"Lakshadweep", "Chandigarh", "Puducherry", "Goa", "Delhi"} else 0.012
        simp_geom = _simplify_geometry(f["geometry"], tol=tol)
        state_bboxes[st_std] = _bbox(simp_geom)
        simplified_features.append({
            "type": "Feature",
            "properties": {
                "state": st_std,
                "st_code": str(props.get("st_code") or ""),
            },
            "geometry": simp_geom,
        })

    simplified_features.sort(key=lambda x: x["properties"]["state"])
    out_gj = {
        "type": "FeatureCollection",
        "name": "india_states_official_36",
        "crs": {"type": "name", "properties": {"name": "urn:ogc:def:crs:OGC:1.3:CRS84"}},
        "source": SOURCE_URL,
        "features": simplified_features,
    }

    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(json.dumps(out_gj, separators=(",", ":")), encoding="utf-8")

    # Assertions verifying complete India outer extent (J&K, Ladakh, Arunachal)
    assert len(simplified_features) == 36, f"Expected 36 States/UTs, got {len(simplified_features)}"
    ladakh = state_bboxes["Ladakh"]
    jk = state_bboxes["Jammu & Kashmir"]
    arun = state_bboxes["Arunachal Pradesh"]
    assert ladakh[1] >= 37.0 and ladakh[2] <= 73.0 and ladakh[3] >= 80.0, f"Incomplete Ladakh bbox: {ladakh}"
    assert arun[3] >= 97.3, f"Incomplete Arunachal bbox: {arun}"

    size_kb = OUTPUT_PATH.stat().st_size / 1024
    print(f"Saved {OUTPUT_PATH} ({size_kb:.1f} KB, {len(simplified_features)} States/UTs)")
    print(f"  Ladakh bbox:    lat={ladakh[0]:.2f}..{ladakh[1]:.2f}, lon={ladakh[2]:.2f}..{ladakh[3]:.2f}")
    print(f"  J&K bbox:       lat={jk[0]:.2f}..{jk[1]:.2f}, lon={jk[2]:.2f}..{jk[3]:.2f}")
    print(f"  Arunachal bbox: lat={arun[0]:.2f}..{arun[1]:.2f}, lon={arun[2]:.2f}..{arun[3]:.2f}")


if __name__ == "__main__":
    main()
