# 🧭 India Travel Guide

An interactive multi-page **Streamlit** travel dashboard featuring a **Gen-Z pastel aura theme**, covering **734 active Indian destinations & curated venues** across **all 28 States and 8 Union Territories (36 total, minimum 8 places per State/UT)** and **all 14 categories** — powered exclusively by free open data and zero paid API keys.

[**Link to Dashboard**](https://princemathew10-india-travel-guide-app-hpfizq.streamlit.app/)

[![Deploy on Streamlit Community Cloud](https://static.streamlit.io/badges/streamlit_badge_black_white.svg)](https://share.streamlit.io/deploy?repository=princemathew10/india-travel-guide&branch=main&mainModule=app.py)

---

## ✨ Highlights

- **734 active mapped places** (`484` curated sightseeing destinations + `250` top-rated hospitality & nightlife venues) — expanded across sparse regions so **every State & UT has at least 8 places**
- **1,206 active hospitality & nightlife POIs** in `data/osm_pois.csv` (`136` triangulated open-source venue ratings + `8` verified landmarks = `144` triangulated ratings in `data/destinations.csv`); **19 permanently closed/sealed & non-venue OSM entries purged** during audit (including GCZMA-sealed Curlies Anjuna, Club Westend, The Finch, and FashionTV)
- **All 36 States & Union Territories** and **all 14 categories**: `nature`, `beaches`, `mountains`, `deserts`, `wildlife`, `heritage and monuments`, `religious`, `adventure`, `offbeat`, `festivals`, `restaurants`, `hotels`, `pubs`, `clubs`
- **Gen-Z Pastel Aura Aesthetic**: Soft lavender/mint/coral aura mesh over `#F8F7FF`, midnight-indigo-to-violet sidebar (`#13112B` → `#4C1D95`), electric violet-magenta-coral hero banners, and `Space Grotesk` + `Plus Jakarta Sans` + `Inter` typography
- **Explore Redesign — Horizontal Month Bar & Monthly Pulse Panel**: No KPI cards at the top; opens straight onto a rounded 12-month bar with **`▶ Play Year`** and compact Indian visitor totals (`Cr`/`L`), above a 2-column split with **`OpenStreetMap (Streets)`** + **`India Official Boundaries (36 States/UTs)`** pure visitor-volume HeatMap (`Places (Clustered)` unchecked by default) and a frosted **Monthly Pulse** panel (season pill, weather range, 3-column stat box, Festivals & Anchors, Data Provenance & Top Favorite Spots with `XX/100` heat bars)
- **120 Instagram Trending Spots with 1-Click Tour Planning**: Curated reel-worthy destinations spanning all corners of India with vibe hooks, reel photo spots, best/quietest times, clickable Google Maps links, and **`✈️ Add to Tour Plan`** / **`➕ Queue`** buttons wired directly into Trip Planner (plus `?add=<place>` deep links)
- **🎬 Reel Point · Iconic Filming Places (`pages/6_Reel_Point.py`)**: **162 unique iconic real-world filming destinations** ordered by place prestige (`iconic_rank_score`) and cinema legacy across **Bollywood (64)**, **Kollywood (26)**, **Tollywood (23)**, **Sandalwood (17)**, **Mollywood (16)**, and **Other Indian Cinema (16 — Marathi, Bengali, Punjabi, Gujarati, Assamese, Odia & international shoots)**. Showcases **real 640px location photography (`162/162` cached)** instead of movie posters, paired with the signature movie scene, `also_featured_in` titles, YouTube scene links, Google Maps pills & **`✈️ Add to Tour Plan`** buttons (`154/162` linked)
- **Realistic Trip Planner (`src/trip_planner.py`)**: Terrain-aware road circuity (`1.24×` plains / `1.52×` hills / `1.15×` island sea), realistic speeds (`52 km/h` plains, `30 km/h` mountain roads, `28 km/h` ferries), **no impossible trains to islands or rail-less mountain/NE states** (routes via real gateway airports/ferries/railheads), **Round-trip return legs**, same-hub clustering & hotel base-night plans, **seasonal/AMS/monsoon closure alerts**, and distinct multi-day itineraries rotating top-rated nearby venues
- **Best Time of Day & Least Crowded Time**: Concise timing guidance displayed across Explore cards, Instagram cards, Reel Point, Who Travels Where, Find My Vibe, Trip Planner day expanders, and Folium map popups
- **Predictive Congestion Forecaster (`src/congestion.py`)**: Free hourly (6 AM–11 PM) & 7-day modeled crowd forecasts for today and up to 1 year ahead combining seasonality, category visiting curves, weekends, Indian public holidays (2026–2027), and optional zero-key **Open-Meteo** 14-day weather — transparently labeled **`Modeled Forecast (not live cellular telemetry)`** alongside direct Google Maps live-busyness links
- **Generational Cohort Labels**: Renamed numerical age brackets to **`Gen Z`**, **`Millennials`**, **`Gen X`**, **`Boomers & Seniors`**, and **`Families & Kids`** (plus **`Kids (Gen Alpha)`** in the official MoT FTA benchmark chart)
- **Strict Provenance Discipline & Zero Leaked OSM IDs**: Footfall, cohort, and daily-cost figures carry explicit **`Official`** (green) or **`Estimated`** (amber) labels; review scores distinguish **`Triangulated`** (sky-blue) from **`Estimated`** (amber); modeled congestion carries **`Modeled`** (violet)

---

## 📸 Screenshots

| Overview Dashboard | 1. Explore — Visitor HeatMap & Official Borders |
| :---: | :---: |
| ![Overview](assets/screenshots/overview.png) | ![Explore Map](assets/screenshots/explore.png) |

| 1. Explore — Instagram Trending Picks | 1. Explore — Rating-Ordered Nearby Venues |
| :---: | :---: |
| ![Explore Instagram Trending](assets/screenshots/explore_insta.png) | ![Explore Nearby](assets/screenshots/explore_nearby.png) |

| 2. Who Travels Where (Generational Cohorts) | 3. Find My Vibe |
| :---: | :---: |
| ![Who Travels Where](assets/screenshots/who_travels_where.png) | ![Find My Vibe](assets/screenshots/find_my_vibe.png) |

| 4. Trip Planner & Cost Split |
| :---: |
| ![Trip Planner](assets/screenshots/trip_planner.png) |

---

## 🗺️ Pages Overview

1. **Overview (`app.py`)** — Headline KPIs (`734` active places, `36/36` States & UTs, `120` Insta Trending, `162` Reel Point Places), official Ministry of Tourism 2025 state/UT bar chart (DTV & FTV), `Official` / `Triangulated` / `Modeled` / `Estimated` transparency guide, and quick links to all 5 active pages.
2. **Explore (`pages/1_Explore.py`)** — Horizontal **`▶ Play Year`** + 12-month bar (`Jan`–`Dec`), 2-column **`OpenStreetMap (Streets)`** official-boundary pure visitor-volume HeatMap + frosted **Monthly Pulse** panel (with `XX/100` Top Favorite Spots), **120 Most Trending on Instagram** cards (automatically filtered by sidebar **States / UTs** & **Categories**, with dynamic display limits, clickable Instagram `#hashtag` links, **`✈️ Add to Tour Plan`** & **`➕ Queue`**), **Predictive Congestion Forecaster** (hourly curve + 7-day outlook + optional Open-Meteo weather), and **Top-Rated Nearby Restaurants, Hotels & Nightlife** (active venues only, sorted by rating descending).
3. **Who Travels Where (`pages/2_Who_Travels_Where.py`)** — Official MoT 2024 national FTA benchmark mapped to generational cohorts (`Kids (Gen Alpha)`, `Gen Z`, `Young/Core Millennials`, `Gen X`, `Young Boomers`, `Seniors`), paired with **Category × Generation** and **Destination × Generation** Plotly heatmaps (`Estimated`), timing strips, and **`+ Plan`** / Google Maps pills.
4. **Find My Vibe (`pages/4_Find_My_Vibe.py`)** — Multi-select controls across 10 vibe dimensions (`Calm/Party`, `Less/More crowded`, `Beach/Mountain/Desert/Forest`, `Legacy/Offbeat`, `Adventure/Relaxation`, `Solo/Couple/Friends/Family`, `Spiritual/Food/Nightlife/Wildlife`, `Weather`, `Budget`, `Accessibility` + optional month), showing ranked match scores (`0–100%`), timing strips, **`+ Plan`** & Google Maps links on the map, cards, and table.
5. **Trip Planner (`pages/5_Trip_Planner.py`)** — Realistic India routing (`Round-trip` / `One-way`, `Smart Practical` / `Prefer Train & Road` / `Prefer Flights`), road circuity & ferry/airport-transfer pricing, hotel base-night plan, seasonal/pass/AMS/monsoon alerts, distinct multi-day itineraries rotating top-rated nearby dining/stays, cost splits (**Transport, Stay, Food, Local Travel & Activities**), Google Maps links, and CSV export.
6. **Reel Point · Iconic Filming Places (`pages/6_Reel_Point.py`)** — Place-first interactive filming map (`OpenStreetMap (Streets)` + official India boundaries), **Location Spotlight** with full-width **real location photography** (no movie posters), signature movie scene + `also_featured_in` chips, YouTube scene & stills links, Google Maps & **`✈️ Add to Tour Plan`**, iconic-first paginated card grid, era/state/trending/search filters, and full CSV export.

*(Note: The `My Travels` tab is currently hidden from navigation; its underlying `src/recommender.py` logic and unit tests remain intact for future re-enablement.)*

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

*(42 unit tests covering dataset integrity, cache-key invalidation, 120 Instagram Trending spots, 162 unique Reel Point iconic places & 100% location photo coverage, sparse-region minimum coverage, closed-venue purging, generational labels, predictive congestion modeling, recommendations, vibe matching, and realistic terrain/island/round-trip trip planning.)*

### Regenerate Triangulated Reviews, Movie Locations & Master Dataset

Edit `config/cost_assumptions.yaml` anytime to adjust cost, tier, circuity, ferry, airport transfer, or pacing assumptions. To rebuild datasets from source catalogs:

```bash
python3 scripts/triangulated_venues.py
python3 scripts/build_dataset.py
python3 scripts/build_movie_locations.py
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
| Restaurants, Hotels, Pubs & Clubs (`1,206` active POIs) | **OpenStreetMap (ODbL) + Curated** | Extracted from Geofabrik + Photon/Nominatim OSM queries + verified triangulated venues (19 closed/sealed & non-venue entries filtered) -> `data/osm_pois.csv` |
| Review & Rating Scores (`136` venues + `8` landmarks) | **Triangulated** | Google Maps public reviews, MakeMyTrip, Goibibo, Booking.com, Agoda, Asia's/World's 50 Best 2026, India's 30 Best Bars 2026, TasteAtlas & travel guides -> `data/triangulated_reviews.csv` |
| Reel Point Iconic Filming Places (`162` unique spots) & Location Photos | **Verified** | Cross-verified across Wikipedia filming sections, state tourism boards & major Indian press; real 640px location photos (`162/162`) cached at build time via free batched MediaWiki `pageimages` API -> `data/movie_locations.csv` |
| Instagram Trending (`120` spots) & Visiting Time Notes | **Curated** | Qualitative reel/photography highlights without fabricated post counts; landmark-specific & category best/quietest hours |
| Hourly & 7-Day Congestion Forecast (`src/congestion.py`) | **Modeled Forecast** | Combines seasonality, category hourly curves, weekends, Indian public holidays (2026–2027), and optional zero-key Open-Meteo 14-day weather (not live cellular telemetry) |
| Unreviewed Venue Baselines & Non-ticketed Monthly Visitors | **Estimated** | Monthly visitors derived from MoT 2025 state totals × tier weights × IMD seasonality; unreviewed OSM venues receive metadata-based baselines (`3.5–4.0`) with zero fabricated Google/TripAdvisor counts |
| Destination & Category Cohort Shares | **Estimated** | Category travel-purpose profiles blended (85/15) with official 2024 MoT national FTA age-group shares (destination-level censuses are not published) |
| Daily Cost Ranges (`Budget`–`Luxury`) & Realistic Transport | **Estimated** | Modeled from editable `config/cost_assumptions.yaml` + terrain circuity, tolls, airport transfers, ferry rates & official ASI entry fees |

### Known Limitations
- **Live vs. Forecasted Congestion**: Real-time cellular crowd telemetry (e.g., Google Live Popular Times) requires paid/restricted APIs. The dashboard provides a transparent **Modeled Forecast** for today and future dates plus direct Google Maps links to inspect live busyness.
- Uttar Pradesh's 2025 DTV figure (`155.74 crore`) includes the historic **Maha Kumbh Mela** surge at Prayagraj.
- Delhi and Maharashtra 2025 state totals are provisional estimates published by MoT applying all-India growth rates to 2024.
- DTV counts *visits per State/UT*, not unique individual travellers.
- Permanently closed/sealed venues flagged during audit (e.g., GCZMA-sealed Curlies Anjuna, Club Westend, The Finch, FashionTV) and non-venue OSM spam have been removed; always verify local operating hours before travelling.
- Because zero paid Google Places or TripAdvisor API keys are used, only publicly verified venues carry `Triangulated` review ratings and counts; remaining OpenStreetMap venues display `Estimated` baseline scores clearly labeled in the UI.
- Reel Point location photos are hotlinked from Wikimedia caches; if an image is unavailable or blocked on a client network, cards gracefully display a styled scenic fallback banner alongside direct YouTube/Google Images links.

---

## ☁️ Deploy on Streamlit Community Cloud

1. Open the **[1-click Deploy Link](https://share.streamlit.io/deploy?repository=princemathew10/india-travel-guide&branch=main&mainModule=app.py)** (or visit [share.streamlit.io](https://share.streamlit.io/) and sign in with GitHub).
2. Confirm the deployment settings:
   - **Repository:** `princemathew10/india-travel-guide`
   - **Branch:** `main`
   - **Main file path:** `app.py`
3. Click **Deploy!** — no secrets or API keys are required, and all datasets/CSVs are already included inside `/data/`. Existing Streamlit Cloud deployments auto-update whenever commits land on `main`.

---

## 📁 Repository Structure

```text
india-travel-guide/
├── app.py                              # Overview dashboard & multi-page entry point
├── pages/                              # Explore, Who Travels Where, Find My Vibe, Trip Planner, Reel Point
├── config/cost_assumptions.yaml        # Editable INR cost, circuity, ferry, airport transfer & pacing assumptions
├── data/                               # 734-place CSV (120 Insta), 1,206 active POIs, 162 iconic movie places, GeoJSON & MoT/ASI tables
├── scripts/                            # PDF parser, OSM extractor, catalogs, triangulated reviews, iconic movie places & builder
├── src/                                # Loaders, congestion forecaster, OSM client, recommender, vibe matcher, realistic planner
│   └── ui/                             # Gen-Z aura theme CSS/helpers, Folium map builders & Plotly charts
├── tests/                              # pytest suite (42 tests covering data, cache keys, Reel Point, congestion, vibe & planner)
├── assets/screenshots/                 # Verified app screenshots
├── .streamlit/config.toml              # Gen-Z electric violet & pastel aura theme
├── requirements.txt                    # Runtime dependencies for Streamlit Community Cloud
└── requirements-dev.txt                # Dev dependencies (pytest, pypdf, osmium)
```

---

## License

Code is MIT-licensed. OpenStreetMap data is © OpenStreetMap contributors under the [ODbL](https://www.openstreetmap.org/copyright). Official tourism statistics are attributed to the Ministry of Tourism and Archaeological Survey of India, Government of India.
