# 🧭 India Travel Guide

An interactive multi-page **Streamlit** travel dashboard covering **595 real Indian destinations & venues** across **all 28 States and 8 Union Territories (36 total)** and **all 14 categories**, powered exclusively by free open data and zero paid API keys.

[![Deploy on Streamlit Community Cloud](https://static.streamlit.io/badges/streamlit_badge_black_white.svg)](https://share.streamlit.io/deploy?repository=princemathew10/india-travel-guide&branch=main&mainModule=app.py)

---

## ✨ Highlights

- **595 mapped places** (`391` curated sightseeing destinations + `204` promoted OpenStreetMap hospitality/nightlife venues)
- **1,093 real OpenStreetMap POIs** cached locally in `data/osm_pois.csv` for instant offline/cloud nearby lookups (`restaurants`, `hotels`, `pubs`, `clubs`)
- **All 36 States & Union Territories** and **all 14 categories**: `nature`, `beaches`, `mountains`, `deserts`, `wildlife`, `heritage and monuments`, `religious`, `adventure`, `offbeat`, `festivals`, `restaurants`, `hotels`, `pubs`, `clubs`
- **Strict Provenance Discipline**: Every footfall, age-group, and daily-cost value is explicitly labeled **`Official`** (green badge) or **`Estimated`** (amber badge) with its source or method — no invented statistics
- **Editable Cost Assumptions**: Customize all daily stay, food, local travel, activities, tier, seasonal, and intercity transport assumptions in `config/cost_assumptions.yaml`
- **Complete India Boundaries (incl. J&K & Ladakh)**: All national Folium maps overlay a 36-state Survey of India–aligned GeoJSON (`data/india_states_official.geojson`) onto borderless Esri terrain tiles (no conflicting foreign borders), with optional layer toggles including OpenStreetMap streets
- **Zero Paid API Keys**: Free Esri borderless terrain & OpenStreetMap map tiles via Folium, Plotly interactive charts, and optional live OSM fallback

---

## 📸 Screenshots

| Overview Dashboard | 1. Explore & Footfall Map |
| :---: | :---: |
| ![Overview](assets/screenshots/overview.png) | ![Explore](assets/screenshots/explore.png) |

| 2. Who Travels Where | 3. My Travels (5 Recommendations) |
| :---: | :---: |
| ![Who Travels Where](assets/screenshots/who_travels_where.png) | ![My Travels](assets/screenshots/my_travels.png) |

| 4. Find My Vibe | 5. Trip Planner & Cost Split |
| :---: | :---: |
| ![Find My Vibe](assets/screenshots/find_my_vibe.png) | ![Trip Planner](assets/screenshots/trip_planner.png) |

---

## 🗺️ Pages Overview

1. **Overview (`app.py`)** — Headline KPIs, official Ministry of Tourism 2025 state/UT bar chart (DTV & FTV), data transparency summary, and quick links to all 5 pages.
2. **Explore (`pages/1_Explore.py`)** — Month selector (`Jan`–`Dec`), interactive Folium footfall intensity map (HeatMap + MarkerCluster toggles), top places bar chart & cards, filters for all 14 categories & 36 States/UTs + provenance, and **Nearby Restaurants, Hotels & Nightlife (OpenStreetMap)** with distance, focused map, OSM links, and optional live OSM refresh.
3. **Who Travels Where (`pages/2_Who_Travels_Where.py`)** — Official MoT 2024 national FTA age-group benchmark chart paired with **Age Group × Category** and **Age Group × Destination** Plotly heatmaps (`Estimated`), plus an age-group filter (`18-25`, `26-35`, `36-50`, `51+`, `Families`).
4. **My Travels (`pages/3_My_Travels.py`)** — Searchable multi-select visited tracker with **Save / Upload CSV** persistence, upcoming month selector, **5 unvisited recommendations** scored on season, weather, crowds & similarity with plain-English explanations, and a visited-vs-recommended Folium map.
5. **Find My Vibe (`pages/4_Find_My_Vibe.py`)** — Multi-select controls across 10 vibe dimensions (`Calm/Party`, `Less/More crowded`, `Beach/Mountain/Desert/Forest`, `Legacy/Offbeat`, `Adventure/Relaxation`, `Solo/Couple/Friends/Family`, `Spiritual/Food/Nightlife/Wildlife`, `Weather`, `Budget`, `Accessibility` + optional month), showing ranked match scores (`0–100%`) on a colour-coded Folium map.
6. **Trip Planner (`pages/5_Trip_Planner.py`)** — Pick destinations, start city, travel month, days, travellers, and luxury level (`Budget`, `Mid-range`, `Premium`, `Luxury`). Runs Haversine nearest-neighbor + 2-opt route optimization, triggers pacing warnings when overpacked, splits costs into **Transport, Stay, Food, Local Travel & Activities**, renders a day-wise itinerary with nearby OSM dining/stay suggestions, and exports the plan as CSV.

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

### Customize Cost Assumptions

Edit `config/cost_assumptions.yaml` to tweak base daily stay/food/local-travel/activity ranges (`Budget`, `Mid-range`, `Premium`, `Luxury`), city-tier multipliers, seasonal footfall multipliers, intercity transport speeds/rates, pacing rules, or ASI ticket fees. The Trip Planner reloads edits automatically without modifying Python code.

To regenerate `data/destinations.csv` using updated cost assumptions:

```bash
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
| Restaurants, Hotels, Pubs & Clubs (`1,093` POIs) | **OpenStreetMap (ODbL)** | Extracted via `pyosmium` from official Geofabrik `central-zone.osm.pbf` plus Photon/Nominatim OpenStreetMap queries across major Indian hubs -> `data/osm_pois.csv` |
| Non-ticketed Footfall & Monthly 1–5 Curves | **Estimated** | Triangulated from each State/UT's official MoT 2025 DTV baseline, destination tier & regional IMD climate seasonality |
| Destination & Category Age Shares | **Estimated** | Category travel-purpose profiles blended (85/15) with official 2024 MoT national FTA age-group shares (destination-level age censuses are not published) |
| Daily Cost Ranges (`Budget`–`Luxury`) | **Estimated** | Modeled from editable `config/cost_assumptions.yaml` + city-tier & seasonal multipliers (+ official ASI ticket fees of ₹40 Indian where applicable) |

### Known Limitations
- Uttar Pradesh's 2025 DTV figure (`155.74 crore`) includes the historic **Maha Kumbh Mela** surge at Prayagraj.
- Delhi and Maharashtra 2025 state totals are provisional estimates published by MoT applying all-India growth rates to 2024.
- DTV counts *visits per State/UT*, not unique individual travellers.
- OpenStreetMap hospitality/nightlife coverage is denser in central/major urban hubs (`central-zone.osm.pbf` + metro queries) than in remote islands or rural districts; `southern-zone.osm.pbf` was skipped during extraction to keep runtime fast, supplemented instead by South India metro OpenStreetMap queries. You can re-run `scripts/fetch_osm_pois.py` locally with C++ `osmium.FileProcessor` to ingest additional zones anytime.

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
├── data/                               # 595-place master CSV, 1,093 OSM POIs, official MoT/ASI tables & manifest
├── scripts/                            # Reproducible PDF parser, OSM extractor, catalogs & dataset builder
├── src/                                # Pure Python loaders, OSM client, recommender, vibe matcher, planner
│   └── ui/                             # Theme CSS/badges, Folium map builders & Plotly charts
├── tests/                              # pytest suite (20 tests covering data, recommender, vibe & planner)
├── assets/screenshots/                 # Verified app screenshots
├── .streamlit/config.toml              # Warm saffron/teal travel theme
├── requirements.txt                    # Runtime dependencies for Streamlit Community Cloud
└── requirements-dev.txt                # Dev dependencies (pytest, pypdf, osmium)
```

---

## License

Code is MIT-licensed. OpenStreetMap data is © OpenStreetMap contributors under the [ODbL](https://www.openstreetmap.org/copyright). Official tourism statistics are attributed to the Ministry of Tourism and Archaeological Survey of India, Government of India.
