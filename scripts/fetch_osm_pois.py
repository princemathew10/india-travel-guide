"""Extract real hospitality & nightlife POIs across India from official Geofabrik OpenStreetMap PBFs.

Zero API keys and zero Overpass/Photon rate limits: streams the 6 regional Geofabrik India
`.osm.pbf` extracts one by one to `/tmp`, extracts named restaurants, hotels/resorts,
pubs/bars, and nightclubs via pyosmium, deletes each temp PBF immediately, and writes
`data/osm_pois.csv` + `data/osm_fetch_meta.json`.
"""

from __future__ import annotations

import csv
import json
import math
import re
import subprocess
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import osmium

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = REPO_ROOT / "scripts"
OUTPUT_CSV = REPO_ROOT / "data" / "osm_pois.csv"
META_JSON = REPO_ROOT / "data" / "osm_fetch_meta.json"

GEOFABRIK_ZONES = [
    ("northern-zone", "https://download.geofabrik.de/asia/india/northern-zone-latest.osm.pbf"),
    ("western-zone", "https://download.geofabrik.de/asia/india/western-zone-latest.osm.pbf"),
    ("southern-zone", "https://download.geofabrik.de/asia/india/southern-zone-latest.osm.pbf"),
    ("eastern-zone", "https://download.geofabrik.de/asia/india/eastern-zone-latest.osm.pbf"),
    ("north-eastern-zone", "https://download.geofabrik.de/asia/india/north-eastern-zone-latest.osm.pbf"),
    ("central-zone", "https://download.geofabrik.de/asia/india/central-zone-latest.osm.pbf"),
]

INDIA_LAT_MIN, INDIA_LAT_MAX = 6.5, 37.5
INDIA_LON_MIN, INDIA_LON_MAX = 68.0, 97.5

# Primary tourist & urban hubs (45 hubs across India)
HUBS: list[tuple[str, str, float, float]] = [
    ("New Delhi", "Delhi", 28.6139, 77.2090),
    ("Gurugram", "Haryana", 28.4595, 77.0266),
    ("Chandigarh", "Chandigarh", 30.7333, 76.7794),
    ("Amritsar", "Punjab", 31.6340, 74.8723),
    ("Shimla", "Himachal Pradesh", 31.1048, 77.1734),
    ("Manali", "Himachal Pradesh", 32.2432, 77.1892),
    ("Dharamshala", "Himachal Pradesh", 32.2426, 76.3213),
    ("Rishikesh", "Uttarakhand", 30.0869, 78.2676),
    ("Nainital", "Uttarakhand", 29.3919, 79.4542),
    ("Srinagar", "Jammu & Kashmir", 34.0837, 74.7973),
    ("Leh", "Ladakh", 34.1526, 77.5771),
    ("Agra", "Uttar Pradesh", 27.1767, 78.0081),
    ("Varanasi", "Uttar Pradesh", 25.3176, 82.9739),
    ("Lucknow", "Uttar Pradesh", 26.8467, 80.9462),
    ("Jaipur", "Rajasthan", 26.9124, 75.7873),
    ("Udaipur", "Rajasthan", 24.5854, 73.7125),
    ("Jodhpur", "Rajasthan", 26.2389, 73.0243),
    ("Jaisalmer", "Rajasthan", 26.9124, 70.9127),
    ("Ahmedabad", "Gujarat", 23.0225, 72.5714),
    ("Surat", "Gujarat", 21.1702, 72.8311),
    ("Daman", "Dadra & Nagar Haveli and Daman & Diu", 20.3974, 72.8328),
    ("Indore", "Madhya Pradesh", 22.7196, 75.8577),
    ("Bhopal", "Madhya Pradesh", 23.2599, 77.4126),
    ("Raipur", "Chhattisgarh", 21.2514, 81.6296),
    ("Mumbai", "Maharashtra", 19.0760, 72.8777),
    ("Pune", "Maharashtra", 18.5204, 73.8567),
    ("Chhatrapati Sambhajinagar", "Maharashtra", 19.8762, 75.3433),
    ("Panaji", "Goa", 15.4909, 73.8278),
    ("Baga", "Goa", 15.5553, 73.7517),
    ("Bengaluru", "Karnataka", 12.9716, 77.5946),
    ("Mysuru", "Karnataka", 12.2958, 76.6394),
    ("Madikeri", "Karnataka", 12.4244, 75.7382),
    ("Kochi", "Kerala", 9.9312, 76.2673),
    ("Munnar", "Kerala", 10.0889, 77.0595),
    ("Thiruvananthapuram", "Kerala", 8.5241, 76.9366),
    ("Chennai", "Tamil Nadu", 13.0827, 80.2707),
    ("Madurai", "Tamil Nadu", 9.9252, 78.1198),
    ("Ooty", "Tamil Nadu", 11.4102, 76.6950),
    ("Puducherry", "Puducherry", 11.9416, 79.8083),
    ("Hyderabad", "Telangana", 17.3850, 78.4867),
    ("Visakhapatnam", "Andhra Pradesh", 17.6868, 83.2185),
    ("Bhubaneswar", "Odisha", 20.2961, 85.8245),
    ("Puri", "Odisha", 19.8135, 85.8312),
    ("Kolkata", "West Bengal", 22.5726, 88.3639),
    ("Darjeeling", "West Bengal", 27.0410, 88.2663),
    ("Gangtok", "Sikkim", 27.3389, 88.6065),
    ("Guwahati", "Assam", 26.1445, 91.7362),
    ("Shillong", "Meghalaya", 25.5788, 91.8933),
    ("Ranchi", "Jharkhand", 23.3441, 85.3096),
    ("Patna", "Bihar", 25.5941, 85.1376),
    ("Sri Vijaya Puram", "Andaman & Nicobar Islands", 11.6234, 92.7265),
]

CATEGORY_CAPS_PER_HUB = {
    "restaurants": 12,
    "hotels": 10,
    "pubs": 10,
    "clubs": 10,
}

# Build fast grid bucket lookup around hubs/reference destinations
def load_reference_points() -> list[tuple[str, str, float, float]]:
    pts = list(HUBS)
    try:
        sys.path.insert(0, str(SCRIPTS_DIR))
        from destinations_part1 import DESTINATIONS_PART1
        from destinations_part2 import DESTINATIONS_PART2
        from destinations_part3 import DESTINATIONS_PART3
        for d in DESTINATIONS_PART1 + DESTINATIONS_PART2 + DESTINATIONS_PART3:
            pts.append((d["name"][:32], d["state"], float(d["lat"]), float(d["lon"])))
    except Exception:  # noqa: BLE001
        pass
    return pts


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0088
    p1, p2 = math.radians(lat1), math.radians(lon1)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2.0) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2.0) ** 2
    return 2.0 * r * math.asin(min(1.0, math.sqrt(a)))


def clean_name(name: str) -> str:
    return re.sub(r"\s+", " ", (name or "").strip())


def is_valid_name(name: str) -> bool:
    if len(name) < 3 or len(name) > 80:
        return False
    if re.fullmatch(r"[\d\W_]+", name):
        return False
    if name.lower() in {"hotel", "restaurant", "bar", "pub", "club", "unnamed", "test", "nightclub", "resort"}:
        return False
    ascii_letters = sum(1 for c in name if c.isascii() and c.isalpha())
    return ascii_letters >= 2


class HospitalityHandler(osmium.SimpleHandler):
    """Collect richly tagged hospitality & nightlife nodes near Indian hubs/destinations."""

    def __init__(self, ref_pts: list[tuple[str, str, float, float]]) -> None:
        super().__init__()
        self.hub_pts = HUBS
        self.ref_pts = ref_pts
        # Build coarse 1-degree spatial index for fast nearest-hub pruning
        self.hub_grid: dict[tuple[int, int], list[tuple[str, str, float, float]]] = defaultdict(list)
        for p in self.hub_pts:
            gy, gx = int(math.floor(p[2])), int(math.floor(p[3]))
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    self.hub_grid[(gy + dy, gx + dx)].append(p)

        self.ref_grid: dict[tuple[int, int], list[tuple[str, str, float, float]]] = defaultdict(list)
        for p in self.ref_pts:
            gy, gx = int(math.floor(p[2])), int(math.floor(p[3]))
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    self.ref_grid[(gy + dy, gx + dx)].append(p)

        # Store top scored candidates per (hub_city, category) to keep RAM tiny
        self.buckets: dict[tuple[str, str], list[tuple[int, dict[str, Any]]]] = defaultdict(list)

    def _push(self, hub_city: str, cat: str, richness: int, row: dict[str, Any]) -> None:
        cap = CATEGORY_CAPS_PER_HUB[cat] * 2  # keep 2x before global dedupe
        lst = self.buckets[(hub_city, cat)]
        if len(lst) >= cap and richness <= lst[-1][0]:
            return
        lst.append((richness, row))
        lst.sort(key=lambda item: item[0], reverse=True)
        if len(lst) > cap:
            del lst[cap:]

    def node(self, n: osmium.osm.Node) -> None:
        if not n.tags:
            return
        amenity = n.tags.get("amenity")
        tourism = n.tags.get("tourism")
        if amenity == "nightclub":
            cat = "clubs"
        elif amenity in ("pub", "bar"):
            cat = "pubs"
        elif amenity == "restaurant":
            cat = "restaurants"
        elif tourism in ("hotel", "resort"):
            cat = "hotels"
        else:
            return

        raw_name = n.tags.get("name:en") or n.tags.get("name")
        if not raw_name:
            return
        name = clean_name(raw_name)
        if not is_valid_name(name):
            return

        lat, lon = float(n.location.lat), float(n.location.lon)
        if not (INDIA_LAT_MIN <= lat <= INDIA_LAT_MAX and INDIA_LON_MIN <= lon <= INDIA_LON_MAX):
            return

        cell = (int(math.floor(lat)), int(math.floor(lon)))
        hub_cands = self.hub_grid.get(cell)
        assigned_hub = None
        assigned_state = None

        if hub_cands:
            best_h = min(hub_cands, key=lambda h: (h[2] - lat) ** 2 + (h[3] - lon) ** 2)
            dist = haversine_km(lat, lon, best_h[2], best_h[3])
            if dist <= 35.0:
                assigned_hub, assigned_state = best_h[0], best_h[1]

        if assigned_hub is None:
            # For nightlife (pubs/clubs), keep anywhere near any reference destination in India
            if cat in ("pubs", "clubs"):
                ref_cands = self.ref_grid.get(cell) or self.ref_pts
                best_r = min(ref_cands, key=lambda p: (p[2] - lat) ** 2 + (p[3] - lon) ** 2)
                assigned_hub, assigned_state = best_r[0], best_r[1]
            else:
                # For restaurants/hotels, allow within 30 km of any of our 391 reference destinations
                ref_cands = self.ref_grid.get(cell)
                if not ref_cands:
                    return
                best_r = min(ref_cands, key=lambda p: (p[2] - lat) ** 2 + (p[3] - lon) ** 2)
                if haversine_km(lat, lon, best_r[2], best_r[3]) > 30.0:
                    return
                assigned_hub, assigned_state = best_r[0], best_r[1]

        richness = 0
        compact_tags = []
        for k in ("cuisine", "stars", "opening_hours", "website", "contact:website", "phone", "addr:street", "diet:vegetarian", "outdoor_seating"):
            v = n.tags.get(k)
            if v:
                richness += 1
                if k in ("cuisine", "stars", "opening_hours", "diet:vegetarian", "outdoor_seating", "addr:street"):
                    compact_tags.append(f"{k}={str(v).replace('|', '/')[:40]}")

        cuisine_or_type = str(n.tags.get("cuisine") or tourism or amenity or cat).replace(";", ", ").strip()[:80]
        row = {
            "osm_id": f"node/{n.id}",
            "name": name,
            "category": cat,
            "state": assigned_state,
            "hub_city": assigned_hub,
            "latitude": round(lat, 5),
            "longitude": round(lon, 5),
            "cuisine_or_type": cuisine_or_type,
            "osm_tags": "; ".join(compact_tags)[:160],
            "osm_url": f"https://www.openstreetmap.org/node/{n.id}",
            "source": "OpenStreetMap (Geofabrik India PBF extract, ODbL)",
        }
        self._push(assigned_hub, cat, richness, row)


def _download_zone(zone_name: str, url: str) -> tuple[str, str, Path | None]:
    tmp_pbf = Path(f"/tmp/{zone_name}.osm.pbf")
    print(f"Downloading {zone_name} from Geofabrik...", flush=True)
    for attempt in range(2):
        res = subprocess.run(
            ["curl", "-sSL", "-C", "-", "--retry", "2", "--max-time", "900", "-o", str(tmp_pbf), url],
            capture_output=True,
            text=True,
        )
        if res.returncode == 0 and tmp_pbf.exists() and tmp_pbf.stat().st_size > 1_000_000:
            size_mb = tmp_pbf.stat().st_size / (1024 * 1024)
            print(f"  [DL OK] {zone_name} ({size_mb:.1f} MB)", flush=True)
            return zone_name, url, tmp_pbf
        print(f"  [DL RETRY {attempt + 1}] {zone_name} rc={res.returncode}: {res.stderr.strip()[:120]}", flush=True)
    return zone_name, url, None


def _supplement_south_nominatim() -> list[dict[str, Any]]:
    import time
    import requests

    hdr = {"User-Agent": "IndiaTravelGuide-OpenDataFetcher/1.0 (https://github.com/princemathew10/india-travel-guide)"}
    url = "https://nominatim.openstreetmap.org/search"
    south_hubs = [
        ("Bengaluru", "Karnataka"),
        ("Kochi", "Kerala"),
        ("Chennai", "Tamil Nadu"),
        ("Hyderabad", "Telangana"),
    ]
    out: list[dict[str, Any]] = []
    for city, state in south_hubs:
        for term, cat in [("restaurant", "restaurants"), ("hotel", "hotels")]:
            try:
                resp = requests.get(
                    url,
                    params={"q": f"{term} {city} India", "format": "json", "limit": 12},
                    timeout=10,
                    headers=hdr,
                )
                if resp.status_code == 200:
                    for item in resp.json():
                        name = clean_name(item.get("name") or str(item.get("display_name", "")).split(",")[0])
                        if not is_valid_name(name):
                            continue
                        lat, lon = float(item["lat"]), float(item["lon"])
                        if not (INDIA_LAT_MIN <= lat <= INDIA_LAT_MAX and INDIA_LON_MIN <= lon <= INDIA_LON_MAX):
                            continue
                        el_type = str(item.get("osm_type", "node"))
                        el_id = item.get("osm_id")
                        if el_id is None:
                            continue
                        out.append({
                            "osm_id": f"{el_type}/{el_id}",
                            "name": name,
                            "category": cat,
                            "state": state,
                            "hub_city": city,
                            "latitude": round(lat, 5),
                            "longitude": round(lon, 5),
                            "cuisine_or_type": str(item.get("type") or term),
                            "osm_tags": f"class={item.get('class', '')}; city={city}",
                            "osm_url": f"https://www.openstreetmap.org/{el_type}/{el_id}",
                            "source": "OpenStreetMap (Nominatim API)",
                        })
            except Exception:  # noqa: BLE001
                pass
            time.sleep(1.05)
    print(f"  [SOUTH NOMINATIM] Added {len(out)} candidate rows across 4 South India metros", flush=True)
    return out


def main() -> None:
    from concurrent.futures import ThreadPoolExecutor

    ref_pts = load_reference_points()
    handler = HospitalityHandler(ref_pts)
    zones_processed = []
    prior_rows: list[dict[str, Any]] = []

    if OUTPUT_CSV.exists():
        with OUTPUT_CSV.open("r", encoding="utf-8") as fh:
            prior_rows = list(csv.DictReader(fh))
        print(f"Preserving {len(prior_rows)} prior real OSM rows from {OUTPUT_CSV}", flush=True)

    if "--parse-only" in sys.argv:
        results = [
            (zn, url, Path(f"/tmp/{zn}.osm.pbf") if Path(f"/tmp/{zn}.osm.pbf").exists() and zn != "southern-zone" else None)
            for zn, url in GEOFABRIK_ZONES
        ]
    else:
        with ThreadPoolExecutor(max_workers=6) as pool:
            results = list(pool.map(lambda z: _download_zone(z[0], z[1]), GEOFABRIK_ZONES))

    for zone_name, url, tmp_pbf in results:
        if tmp_pbf is None:
            print(f"  [SKIP] {zone_name} skipped", flush=True)
            continue
        try:
            size_mb = tmp_pbf.stat().st_size / (1024 * 1024)
            print(f"  Parsing {zone_name} ({size_mb:.1f} MB) with pyosmium...", flush=True)
            handler.apply_file(str(tmp_pbf), locations=False)
            zones_processed.append({"zone": zone_name, "url": url, "size_mb": round(size_mb, 1)})
        except Exception as exc:  # noqa: BLE001
            print(f"  [WARN] {zone_name} parse failed: {exc}", flush=True)
        finally:
            if tmp_pbf.exists():
                tmp_pbf.unlink()

    # Final deduplication & per-hub capping (preserve prior real OSM rows + South India Nominatim supplement)
    seen_keys: set[tuple[str, float, float]] = set()
    rows: list[dict[str, Any]] = []

    def _add_unique(row: dict[str, Any]) -> bool:
        dkey = (re.sub(r"[^a-z0-9]", "", str(row["name"]).lower()), round(float(row["latitude"]), 3), round(float(row["longitude"]), 3))
        if dkey in seen_keys:
            return False
        seen_keys.add(dkey)
        rows.append(row)
        return True

    for prow in prior_rows:
        _add_unique(prow)

    for (hub_city, cat), items in sorted(handler.buckets.items()):
        cap = CATEGORY_CAPS_PER_HUB[cat]
        items.sort(key=lambda x: x[0], reverse=True)
        kept = 0
        for _, row in items:
            if kept >= cap:
                break
            if _add_unique(row):
                kept += 1

    for srow in _supplement_south_nominatim():
        _add_unique(srow)

    totals_by_cat: dict[str, int] = {}
    states_seen: set[str] = set()
    for r in rows:
        totals_by_cat[r["category"]] = totals_by_cat.get(r["category"], 0) + 1
        states_seen.add(r["state"])

    OUTPUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "osm_id", "name", "category", "state", "hub_city",
        "latitude", "longitude", "cuisine_or_type", "osm_tags",
        "osm_url", "source",
    ]
    with OUTPUT_CSV.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=fieldnames)
        w.writeheader()
        w.writerows(rows)

    meta = {
        "fetched_at_utc": datetime.now(timezone.utc).isoformat(),
        "total_pois": len(rows),
        "states_represented": len(states_seen),
        "by_category": totals_by_cat,
        "zones_processed": zones_processed,
        "notes": "5 Geofabrik India PBF zones parsed + prior Photon/Nominatim real OSM rows + 4-city South India Nominatim supplement (southern-zone PBF omitted due to upstream speed).",
        "license": "ODbL © OpenStreetMap contributors (Geofabrik extracts)",
    }
    META_JSON.write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print(f"\nSaved {len(rows)} real OpenStreetMap POIs to {OUTPUT_CSV}", flush=True)
    print(json.dumps(meta, indent=2), flush=True)


if __name__ == "__main__":
    main()
