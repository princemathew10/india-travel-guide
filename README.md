# 🧭 India Travel Guide

An interactive multi-page **Streamlit** travel dashboard covering **643 real Indian destinations & curated venues** across **all 28 States and 8 Union Territories (36 total)** and **all 14 categories**, powered exclusively by free open data and zero paid API keys.

[**Link to Dashboard**](https://princemathew10-india-travel-guide-app-hpfizq.streamlit.app/)

[![Deploy on Streamlit Community Cloud](https://static.streamlit.io/badges/streamlit_badge_black_white.svg)](https://share.streamlit.io/deploy?repository=princemathew10/india-travel-guide&branch=main&mainModule=app.py)

---

## ✨ Highlights

- **643 mapped places** (`391` curated sightseeing destinations + `252` top-rated hospitality & nightlife venues)
- **1,212 cached hospitality & nightlife POIs** in `data/osm_pois.csv` (`124` triangulated open-source ratings + OpenStreetMap venues) for fast nearby lookups across `restaurants`, `hotels`, `pubs`, and `clubs`
- **All 36 States & Union Territories** and **all 14 categories**: `nature`, `beaches`, `mountains`, `deserts`, `wildlife`, `heritage and monuments`, `religious`, `adventure`, `offbeat`, `festivals`, `restaurants`, `hotels`, `pubs`, `clubs`
- **Default Official-Boundary OpenStreetMap View Across All Pages**: Every map defaults to **`OpenStreetMap (Streets)`** overlaid with **`India Official Boundaries (36 States/UTs)`** (`data/india_states_official.geojson`, complete J&K, Ladakh & Arunachal Pradesh), with optional Esri relief layers in the switcher
- **Pure Visitor-Volume Heatmap**: The Explore page opens with a full-width heatmap weighted strictly by **monthly visitor counts** (no official/estimated legend coloring, and `Places (Clustered)` unchecked by default for an unobstructed view)
- **Triangulated Review Scores & Rating-Ordered Picks**: Nearby restaurants, hotels, pubs, and clubs are sorted by **review/rating score descending**, pairing verified open-source ratings (`Triangulated` — Google Maps public listings, MakeMyTrip, Booking.com, Goibibo, Agoda, Asia's/World's 50 Best 2026, India's 30 Best Bars 2026, TasteAtlas & travel guides) with transparent metadata baselines (`Estimated`) for unreviewed OSM entries
- **Clickable Google Maps Links Everywhere**: Every place card, itinerary stop, nearby venue card, table, and map popup includes a direct clickable **`📍 Google Maps ↗`** link — with zero raw OSM IDs displayed in the UI
- **Strict Provenance Discipline**: Footfall, age-group, and daily-cost figures carry explicit **`Official`** (green) or **`Estimated`** (amber) labels, while review ratings distinguish **`Triangulated`** (sky-blue) from **`Estimated`** (amber)
- **Editable Cost Assumptions**: Customize all daily stay, food, local travel, activities, tier, seasonal, and intercity transport assumptions in `config/cost_assumptions.yaml`

---

## 📸 Screenshots

| Overview Dashboard | 1. Explore — Full-Width Visitor HeatMap |
| :---: | :---: |
| ![Overview](assets/screenshots/overview.png) | ![Explore Map](assets/screenshots/explore.png) |

| 1. Explore — Rating-Ordered Nearby Venues | 2. Who Travels Where |
| :---: | :---: |
| ![Explore Nearby](assets/screenshots/explore_nearby.png) | ![Who Travels Where](assets/screenshots/who_travels_where.png) |

| 3. My Travels (5 Recommendations) | 4. Find My Vibe |
| :---: | :---: |
| ![My Travels](assets/screenshots/my_travels.png) | ![Find My Vibe](assets/screenshots/find_my_vibe.png) |

| 5. Trip Planner & Cost Split |
| :---: |
| ![Trip Planner](assets/screenshots/trip_planner.png) |

---

## 🗺️ Pages Overview

1. **Overview (`app.py`)** — Headline KPIs, official Ministry of Tourism 2025 state/UT bar chart (DTV & FTV), `Official` / `Triangulated` / `Estimated` transparency summary, and quick links to all 5 pages.
2. **Explore (`pages/1_Explore.py`)** — Month selector (`Jan`–`Dec`), full-width **`OpenStreetMap (Streets)`** map with **complete official India boundaries** and **pure visitor-volume HeatMap** (`Places (Clustered)` unchecked by default), featured highlight cards with star ratings, monthly visitor estimates & Google Maps links, and **Top-Rated Nearby Restaurants, Hotels & Nightlife** ordered by rating score descending with clickable Google Maps links and optional live OSM fallback.
3. **Who Travels Where (`pages/2_Who_Travels_Where.py`)** — Official MoT 2024 national FTA age-group benchmark chart paired with **Age Group × Category** and **Age Group × Destination** Plotly heatmaps (`Estimated`), age-group filter (`18-25`, `26-35`, `36-50`, `51+`, `Families`), and place cards with ratings & Google Maps links.
4. **My Travels (`pages/3_My_Travels.py`)** — Searchable multi-select visited tracker with **Save / Upload CSV** persistence, upcoming month selector, **5 unvisited recommendations** scored on season, weather, crowds & similarity with plain-English explanations & Google Maps links, and an OpenStreetMap + official India borders map.
5. **Find My Vibe (`pages/4_Find_My_Vibe.py`)** — Multi-select controls across 10 vibe dimensions (`Calm/Party`, `Less/More crowded`, `Beach/Mountain/Desert/Forest`, `Legacy/Offbeat`, `Adventure/Relaxation`, `Solo/Couple/Friends/Family`, `Spiritual/Food/Nightlife/Wildlife`, `Weather`, `Budget`, `Accessibility` + optional month), showing ranked match scores (`0–100%`), ratings & clickable Google Maps links on the map, cards, and table.
6. **Trip Planner (`pages/5_Trip_Planner.py`)** — Pick destinations, start city, travel month, days, travellers, and luxury level (`Budget`, `Mid-range`, `Premium`, `Luxury`). Runs Haversine nearest-neighbor + 2-opt route optimization, triggers pacing warnings when overpacked, splits costs into **Transport, Stay, Food, Local Travel & Activities**, renders a day-wise itinerary with clickable Google Maps links for every stop and its highest-rated nearby stays/restaurants, and exports the plan as CSV.

---

## 🛠️ Local Setup

```bash
git clone https://github.com/princemathew10/india-travel-guide.git
cd india-travel-guide

python3 -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate

pip install -r requirements.txt
streamlit run app.py
```

### Run Unit Tests

```bash
pip install -r requirements-dev.txt
pytest -v
```

### Regenerate Triangulated Reviews & Master Dataset

Edit `config/cost_assumptions.yaml` anytime to adjust cost, tier, transit, or pacing assumptions. To rebuild datasets from source catalogs:

```bash
python3 scripts/triangulated_venues.py
python3 scripts/build_dataset.py
```

---

## 📊 Data Sources, Provenance & Limitations

| Dataset / Metric | Status | Source / Method |
| --- | --- | --- |
| State/UT Domestic & Foreign Tourist Visits (2024–2025, all 36 States/UTs) | **Official** | Ministry of Tourism, *India Tourism Statistics 2026* (67th ed., Table 4.1.2) -> `data/official_state_tourism_2025.csv` |
| ASI Centrally Protected Ticketed Monuments (145 sites, FY 2024–25) | **Official** | Archaeological Survey of India via MoT *Data Compendium 2025*, Table 4.2.3 (exact parsed sum: `54,231,255` domestic + `2,415,000` foreign) -> `data/official_asi_monuments.csv` |
| Shrine Pilgrimage Figures (Vaishno Devi, Amarnath) | **Official** | J&K Economic Survey 2024–25 (Vaishno Devi: 94.56 lakh; Amarnath: 5.12 lakh pilgrims) |
| National FTA Age-Group & Monthly Seasonality Baselines | **Official** | MoT *Data Compendium 2025*, Tables 2.6.1/2.6.2 (2001–2024) & Table 2.2.1 (Bureau of Immigration) -> `data/official_age_baseline.csv`, `data/official_monthly_seasonality.csv` |
| India State/UT Boundaries (36 States/UTs) | **Survey of India–aligned** | Complete GeoJSON incl. J&K, Ladakh & Arunachal Pradesh (`data/india_states_official.geojson`) |
| Restaurants, Hotels, Pubs & Clubs (`1,212` POIs) | **OpenStreetMap (ODbL) + Curated** | Extracted from Geofabrik `central-zone.osm.pbf` + Photon/Nominatim OSM queries + verified triangulated venues -> `data/osm_pois.csv` |
| Review & Rating Scores (`124` venues + `6` landmarks) | **Triangulated** | Google Maps public reviews, MakeMyTrip, Goibibo, Booking.com, Agoda, Asia's/World's 50 Best 2026, India's 30 Best Bars 2026, TasteAtlas & travel guides -> `data/triangulated_reviews.csv` |
| Unreviewed Venue Baselines & Non-ticketed Monthly Visitors | **Estimated** | Monthly visitors derived from MoT 2025 state totals × tier weights × IMD seasonality; unreviewed OSM venues receive metadata-based baselines (`3.5–4.0`) with zero fabricated Google/TripAdvisor counts |
| Destination & Category Age Shares | **Estimated** | Category travel-purpose profiles blended (85/15) with official 2024 MoT national FTA age-group shares (destination-level age censuses are not published) |
| Daily Cost Ranges (`Budget`–`Luxury`) | **Estimated** | Modeled from editable `config/cost_assumptions.yaml` + city-tier & seasonal multipliers (+ official ASI ticket fees of ₹40 Indian where applicable) |

### Known Limitations
- Uttar Pradesh's 2025 DTV figure (`155.74 crore`) includes the historic **Maha Kumbh Mela** surge at Prayagraj.
- Delhi and Maharashtra 2025 state totals are provisional estimates published by MoT applying all-India growth rates to 2024.
- DTV counts *visits per State/UT*, not unique individual travellers.
- Because zero paid Google Places or TripAdvisor API keys are used, only publicly verified venues carry `Triangulated` review ratings and counts; remaining OpenStreetMap venues display `Estimated` baseline scores clearly labeled in the UI.
- OpenStreetMap hospitality/nightlife coverage is denser in metros and popular hubs than in remote districts.

---

## ☁️ Deploy on Streamlit Community Cloud

1. Open the **[1-click Deploy Link](https://share.streamlit.io/deploy?repository=princemathew10/india-travel-guide&branch=main&mainModule=app.py)** (or visit [share.streamlit.io](https://share.streamlit.io/) and sign in with GitHub).
2. Confirm the deployment settings:
   - **Repository:** `princemathew10/india-travel-guide`
   - **Branch:** `main`
   - **Main file path:** `app.py`
3. Click **Deploy!** — no secrets or API keys are required, and all datasets/CSVs are already included inside `/data/`.

---

## 📁 Repository Structure

```text
india-travel-guide/
├── app.py                              # Overview dashboard & multi-page entry point
├── pages/                              # Explore, Who Travels Where, My Travels, Find My Vibe, Trip Planner
├── config/cost_assumptions.yaml        # Editable INR cost, tier, transit & pacing assumptions
├── data/                               # 643-place CSV, 1,212 POIs, triangulated reviews, GeoJSON & MoT/ASI tables
├── scripts/                            # PDF parser, OSM extractor, triangulated reviews & dataset builder
├── src/                                # Pure Python loaders, OSM client, recommender, vibe matcher, planner
│   └── ui/                             # Editorial theme CSS/helpers, Folium map builders & Plotly charts
├── tests/                              # pytest suite (25 tests covering data, maps, ratings, vibe & planner)
├── assets/screenshots/                 # Refreshed verified app screenshots
├── .streamlit/config.toml              # Daylight editorial travel theme
├── requirements.txt                    # Runtime dependencies for Streamlit Community Cloud
└── requirements-dev.txt                # Dev dependencies (pytest, pypdf, osmium)
```

---

## License

Code is MIT-licensed. OpenStreetMap data is © OpenStreetMap contributors under the [ODbL](https://www.openstreetmap.org/copyright). Official tourism statistics are attributed to the Ministry of Tourism and Archaeological Survey of India, Government of India.
