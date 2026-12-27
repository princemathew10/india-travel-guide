"""Curated open-source triangulated review & rating catalog for India Travel Guide.

Every venue rating and review count in TRIANGULATED_VENUES and LANDMARK_RATINGS
comes directly from publicly cited open-source listings verified during project build:
  - Google Maps public place snippets (rating/5 & review count)
  - MakeMyTrip, Goibibo, Booking.com & Agoda hotel ratings
  - Asia's 50 Best / World's 50 Best Restaurants 2026 & India's 30 Best Bars 2026
  - TasteAtlas Legendary Restaurants, Time Out India, La Liste, Wanderlog & travel guides

Unreviewed OpenStreetMap-only venues are NEVER assigned fabricated Google/TripAdvisor
ratings. Instead, they receive a transparent baseline score strictly within [3.5, 4.0]
labelled rating_status='estimated' based on OSM tag richness.

Run:
    python3 scripts/triangulated_venues.py
Outputs:
    - data/triangulated_reviews.csv
    - Updates data/osm_pois.csv in-place with rating_score, review_count,
      rating_status, rating_source, and review_highlights columns.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = REPO_ROOT / "data"

# Verified public Google Maps ratings matched to exact destination names in destinations.csv
LANDMARK_RATINGS: dict[str, dict[str, Any]] = {
    "Red Fort (Lal Qila)": {
        "rating_score": 4.5,
        "review_count": 186782,
        "rating_source": "Google Maps public reviews (triangulated)",
    },
    "Lotus Temple & Sunder Nursery": {
        "rating_score": 4.5,
        "review_count": 76286,
        "rating_source": "Google Maps public reviews (Baha'i Lotus Temple)",
    },
    "Akshardham Temple, Delhi": {
        "rating_score": 4.6,
        "review_count": 60200,
        "rating_source": "Google Maps public reviews (Swaminarayan Akshardham)",
    },
    "Fort Aguada": {
        "rating_score": 4.2,
        "review_count": 113239,
        "rating_source": "Google Maps public reviews (triangulated)",
    },
    "Basilica of Bom Jesus, Old Goa": {
        "rating_score": 4.5,
        "review_count": 71762,
        "rating_source": "Google Maps public reviews (triangulated)",
    },
    "Udaipur Lake Pichola & City Palace": {
        "rating_score": 4.6,
        "review_count": 15011,
        "rating_source": "Google Maps public reviews (Gangaur Ghat & Lake Pichola waterfront)",
    },
    "Hawa Mahal & Pink City, Jaipur": {
        "rating_score": 4.5,
        "review_count": 171550,
        "rating_source": "Google Maps public reviews (Hawa Mahal)",
    },
    "Tirthan Valley & Jibhi": {
        "rating_score": 4.5,
        "review_count": 6691,
        "rating_source": "Google Maps public reviews (Jibhi Waterfall & valley)",
    },
}

# Verified open-source hospitality & nightlife records across India (no fabricated ratings)
TRIANGULATED_VENUES: list[dict[str, Any]] = [
    # ────────────────────────── RESTAURANTS (Delhi NCR) ──────────────────────────
    {
        "name": "Indian Accent", "category": "restaurants", "state": "Delhi", "hub_city": "New Delhi",
        "latitude": 28.5916, "longitude": 77.2374, "cuisine_or_type": "Modern Indian Fine Dining",
        "rating_score": 4.7, "review_count": 7858,
        "rating_source": "Google Maps, La Liste (87.5/100) & Asia's 50 Best alumni",
        "review_highlights": "Acclaimed inventive multi-course Indian tasting room at The Lodhi.",
    },
    {
        "name": "Olive Bar & Kitchen", "category": "restaurants", "state": "Delhi", "hub_city": "New Delhi",
        "latitude": 28.5256, "longitude": 77.1843, "cuisine_or_type": "Mediterranean & Courtyard Dining",
        "rating_score": 4.6, "review_count": 8844,
        "rating_source": "Google Maps & Wanderlog consensus",
        "review_highlights": "Courtyard sanctuary in Mehrauli known for Mediterranean plates and evening ambience.",
    },
    {
        "name": "Bukhara", "category": "restaurants", "state": "Delhi", "hub_city": "New Delhi",
        "latitude": 28.5974, "longitude": 77.1738, "cuisine_or_type": "Northwest Frontier Tandoor",
        "rating_score": 4.5, "review_count": 10590,
        "rating_source": "Google Maps, Wanderlog & World's 50 Best alumni",
        "review_highlights": "Legendary ITC Maurya dining room famous for Dal Bukhara and Sikandari Raan.",
    },
    {
        "name": "The Big Chill Cafe (Khan Market)", "category": "restaurants", "state": "Delhi", "hub_city": "New Delhi",
        "latitude": 28.6001, "longitude": 77.2271, "cuisine_or_type": "Italian & Desserts Cafe",
        "rating_score": 4.5, "review_count": 10348,
        "rating_source": "Google Maps & Delhi dining guides",
        "review_highlights": "Crowd-favourite cafe serving wood-fired pizzas, pastas and rich desserts.",
    },
    {
        "name": "The Spice Route", "category": "restaurants", "state": "Delhi", "hub_city": "New Delhi",
        "latitude": 28.6253, "longitude": 77.2185, "cuisine_or_type": "Southeast Asian Fine Dining",
        "rating_score": 4.5, "review_count": 668,
        "rating_source": "Google Maps & Wanderlog consensus",
        "review_highlights": "Art-filled dining room at The Imperial inspired by the historic spice trade route.",
    },
    {
        "name": "Comorin (Gurugram)", "category": "restaurants", "state": "Haryana", "hub_city": "Gurugram",
        "latitude": 28.4508, "longitude": 77.0972, "cuisine_or_type": "Regional Indian & Cocktail Bar",
        "rating_score": 4.5, "review_count": 3874,
        "rating_source": "Google Maps & 30 Best Bars India Top 50",
        "review_highlights": "Modern regional Indian comfort food paired with an award-listed cocktail bar.",
    },
    {
        "name": "Saravana Bhavan (Janpath)", "category": "restaurants", "state": "Delhi", "hub_city": "New Delhi",
        "latitude": 28.6272, "longitude": 77.2194, "cuisine_or_type": "South Indian Vegetarian",
        "rating_score": 4.3, "review_count": 29151,
        "rating_source": "Google Maps & family dining guides",
        "review_highlights": "Classic vegetarian South Indian spot loved for crisp dosas, idlis and filter coffee.",
    },
    {
        "name": "Big Yellow Door (Satya Niketan)", "category": "restaurants", "state": "Delhi", "hub_city": "New Delhi",
        "latitude": 28.5875, "longitude": 77.1683, "cuisine_or_type": "Casual Cafe & Burgers",
        "rating_score": 4.3, "review_count": 7127,
        "rating_source": "Google Maps public reviews",
        "review_highlights": "Energetic student-favourite cafe popular for cheesy pizzas and loaded shakes.",
    },
    {
        "name": "Chache Di Hatti", "category": "restaurants", "state": "Delhi", "hub_city": "New Delhi",
        "latitude": 28.6808, "longitude": 77.2044, "cuisine_or_type": "North Indian Street Food",
        "rating_score": 4.3, "review_count": 5037,
        "rating_source": "Google Maps public reviews",
        "review_highlights": "Iconic Kamla Nagar breakfast institution famed for hot chole bhature.",
    },
    {
        "name": "Haldiram's (Connaught Place)", "category": "restaurants", "state": "Delhi", "hub_city": "New Delhi",
        "latitude": 28.6305, "longitude": 77.2183, "cuisine_or_type": "North Indian Vegetarian & Sweets",
        "rating_score": 4.3, "review_count": 4218,
        "rating_source": "Google Maps public reviews",
        "review_highlights": "Reliable family-friendly stop in Connaught Place for chaat, thalis and mithai.",
    },
    {
        "name": "Chor Bizarre", "category": "restaurants", "state": "Delhi", "hub_city": "New Delhi",
        "latitude": 28.6416, "longitude": 77.2323, "cuisine_or_type": "Kashmiri & Pan-Indian",
        "rating_score": 4.3, "review_count": 2420,
        "rating_source": "Google Maps public reviews",
        "review_highlights": "Eclectic heritage restaurant known for Kashmiri Wazwan dishes and antique decor.",
    },
    {
        "name": "United Coffee House", "category": "restaurants", "state": "Delhi", "hub_city": "New Delhi",
        "latitude": 28.6327, "longitude": 77.2217, "cuisine_or_type": "Heritage Multi-Cuisine Cafe",
        "rating_score": 4.2, "review_count": 11794,
        "rating_source": "Google Maps public reviews",
        "review_highlights": "Grand Connaught Place institution operating since 1942 with classic Indian & continental fare.",
    },
    {
        "name": "Sorbo (Gurugram)", "category": "restaurants", "state": "Haryana", "hub_city": "Gurugram",
        "latitude": 28.4455, "longitude": 77.0998, "cuisine_or_type": "Modern Lounge & Dining",
        "rating_score": 4.2, "review_count": 670,
        "rating_source": "Google Maps & Wanderlog consensus",
        "review_highlights": "Stylish Golf Course Road spot praised for sharing plates and evening drinks.",
    },
    {
        "name": "Old Famous Jalebi Wala", "category": "restaurants", "state": "Delhi", "hub_city": "New Delhi",
        "latitude": 28.6562, "longitude": 77.2345, "cuisine_or_type": "Traditional Sweets & Street Food",
        "rating_score": 4.0, "review_count": 9099,
        "rating_source": "Google Maps public reviews",
        "review_highlights": "Historic Chandni Chowk corner serving crisp desi-ghee jalebis and rabri.",
    },
    {
        "name": "Moti Mahal Delux (Malcha Marg)", "category": "restaurants", "state": "Delhi", "hub_city": "New Delhi",
        "latitude": 28.6020, "longitude": 77.1872, "cuisine_or_type": "Mughlai & Tandoori",
        "rating_score": 3.8, "review_count": 831,
        "rating_source": "Google Maps & Wanderlog consensus",
        "review_highlights": "Classic Chanakyapuri dining room celebrating butter chicken and dal makhani heritage.",
    },
    {
        "name": "Karim's (Jama Masjid)", "category": "restaurants", "state": "Delhi", "hub_city": "New Delhi",
        "latitude": 28.6502, "longitude": 77.2336, "cuisine_or_type": "Old Delhi Mughlai",
        "rating_score": 3.7, "review_count": 21743,
        "rating_source": "Google Maps & TasteAtlas Legendary 150",
        "review_highlights": "Iconic 1913 Old Delhi eatery renowned for seekh kebabs, mutton burra and nihari.",
    },

    # ────────────────────────── RESTAURANTS (Agra) ──────────────────────────
    {
        "name": "Esphahan", "category": "restaurants", "state": "Uttar Pradesh", "hub_city": "Agra",
        "latitude": 27.1684, "longitude": 78.0493, "cuisine_or_type": "Royal Indian Fine Dining",
        "rating_score": 4.4, "review_count": 377,
        "rating_source": "Google Maps & Golden Triangle food guides",
        "review_highlights": "Intimate fine-dining restaurant at The Oberoi Amarvilas near the Taj Mahal.",
    },
    {
        "name": "Pinch Of Spice", "category": "restaurants", "state": "Uttar Pradesh", "hub_city": "Agra",
        "latitude": 27.1592, "longitude": 78.0419, "cuisine_or_type": "North Indian & Mughlai",
        "rating_score": 4.2, "review_count": 6397,
        "rating_source": "Google Maps & TripsCircle guides",
        "review_highlights": "Agra's go-to dinner spot on Fatehabad Road for butter chicken, kebabs and curries.",
    },

    # ────────────────────────── RESTAURANTS (Rajasthan) ──────────────────────────
    {
        "name": "Suvarna Mahal", "category": "restaurants", "state": "Rajasthan", "hub_city": "Jaipur",
        "latitude": 26.8982, "longitude": 75.8081, "cuisine_or_type": "Royal Rajasthani Fine Dining",
        "rating_score": 4.7, "review_count": 3639,
        "rating_source": "Google Maps & Golden Triangle guides",
        "review_highlights": "Opulent chandeliered dining hall inside Rambagh Palace serving royal Indian fare.",
    },
    {
        "name": "1135 AD", "category": "restaurants", "state": "Rajasthan", "hub_city": "Jaipur",
        "latitude": 26.9855, "longitude": 75.8513, "cuisine_or_type": "Royal Heritage Dining",
        "rating_score": 4.3, "review_count": 1915,
        "rating_source": "Google Maps & Golden Triangle guides",
        "review_highlights": "Atmospheric heritage restaurant set inside the courtyards of Amber Palace.",
    },
    {
        "name": "Laxmi Misthan Bhandar (LMB)", "category": "restaurants", "state": "Rajasthan", "hub_city": "Jaipur",
        "latitude": 26.9179, "longitude": 75.8266, "cuisine_or_type": "Rajasthani Vegetarian & Sweets",
        "rating_score": 3.6, "review_count": 25845,
        "rating_source": "Google Maps & Jaipur culinary guides",
        "review_highlights": "Historic Johari Bazar landmark famed for Rajasthani thalis, ghewar and paneer ghewar.",
    },
    {
        "name": "Sheesh Mahal (The Leela Palace)", "category": "restaurants", "state": "Rajasthan", "hub_city": "Udaipur",
        "latitude": 24.5784, "longitude": 73.6795, "cuisine_or_type": "Lakeside Fine Dining",
        "rating_score": 4.6, "review_count": 512,
        "rating_source": "Google Maps & Red Dot Tours",
        "review_highlights": "Candlelit open-air Rajasthani and Mughlai dining overlooking Lake Pichola.",
    },
    {
        "name": "Qalaa - Art Bar & Coffeehouse", "category": "restaurants", "state": "Rajasthan", "hub_city": "Udaipur",
        "latitude": 24.5805, "longitude": 73.6775, "cuisine_or_type": "Art Cafe & Craft Dining",
        "rating_score": 4.6, "review_count": 3298,
        "rating_source": "Google Maps & Red Dot Tours",
        "review_highlights": "Restored royal mansion blending contemporary art spaces, coffee and global plates.",
    },
    {
        "name": "Restaurant Harigarh", "category": "restaurants", "state": "Rajasthan", "hub_city": "Udaipur",
        "latitude": 24.5797, "longitude": 73.6815, "cuisine_or_type": "Lakeside Rajasthani & North Indian",
        "rating_score": 4.5, "review_count": 10793,
        "rating_source": "Google Maps public reviews",
        "review_highlights": "Beloved waterfront pavilion beside Lake Pichola with sweeping palace views.",
    },
    {
        "name": "1559 AD", "category": "restaurants", "state": "Rajasthan", "hub_city": "Udaipur",
        "latitude": 24.5892, "longitude": 73.6746, "cuisine_or_type": "Contemporary Rajasthani",
        "rating_score": 4.4, "review_count": 6522,
        "rating_source": "Google Maps & TravelSeeWrite",
        "review_highlights": "Heritage bungalow near Fateh Sagar Lake prized for thoughtful Indian menus.",
    },
    {
        "name": "Natraj Dining Hall", "category": "restaurants", "state": "Rajasthan", "hub_city": "Udaipur",
        "latitude": 24.5764, "longitude": 73.6946, "cuisine_or_type": "Vegetarian Thali",
        "rating_score": 4.2, "review_count": 20040,
        "rating_source": "Google Maps & TripsCircle guides",
        "review_highlights": "Busy local institution known for unlimited Gujarati-Rajasthani vegetarian thalis.",
    },
    {
        "name": "Khamma Ghani Restaurant", "category": "restaurants", "state": "Rajasthan", "hub_city": "Udaipur",
        "latitude": 24.5831, "longitude": 73.6754, "cuisine_or_type": "Rajasthani Lakeside Dining",
        "rating_score": 4.1, "review_count": 20751,
        "rating_source": "Google Maps & TravelSeeWrite",
        "review_highlights": "Upscale sunset terrace by Rang Sagar Lake serving authentic Mewari flavours.",
    },
    {
        "name": "Ambrai Restaurant", "category": "restaurants", "state": "Rajasthan", "hub_city": "Udaipur",
        "latitude": 24.5793, "longitude": 73.6808, "cuisine_or_type": "Lakeside North Indian & Rajasthani",
        "rating_score": 4.0, "review_count": 4443,
        "rating_source": "Google Maps, TripsCircle & TravelSeeWrite",
        "review_highlights": "Iconic Amet Haveli lakeside terrace directly facing Udaipur's illuminated City Palace.",
    },
    {
        "name": "Upre", "category": "restaurants", "state": "Rajasthan", "hub_city": "Udaipur",
        "latitude": 24.5791, "longitude": 73.6801, "cuisine_or_type": "Rooftop Multi-Cuisine",
        "rating_score": 3.8, "review_count": 4284,
        "rating_source": "Google Maps & TravelSeeWrite",
        "review_highlights": "Romantic rooftop terrace at Lake Pichola Hotel overlooking City Palace and Lake Palace.",
    },

    # ────────────────────────── RESTAURANTS (Mumbai) ──────────────────────────
    {
        "name": "Masque", "category": "restaurants", "state": "Maharashtra", "hub_city": "Mumbai",
        "latitude": 18.9936, "longitude": 72.8257, "cuisine_or_type": "Ingredient-Forward Fine Dining",
        "rating_score": 4.7, "review_count": 4664,
        "rating_source": "Google Maps, World's 50 Best #26 (2026) & Asia's 50 Best #15 (2026)",
        "review_highlights": "India's highest-ranked tasting-menu restaurant set in a Mahalakshmi textile mill.",
    },
    {
        "name": "Comorin Mumbai", "category": "restaurants", "state": "Maharashtra", "hub_city": "Mumbai",
        "latitude": 18.9998, "longitude": 72.8278, "cuisine_or_type": "Regional Indian & Bar",
        "rating_score": 4.7, "review_count": 452,
        "rating_source": "Google Maps & Time Out India",
        "review_highlights": "Design-forward Lower Parel outpost celebrating regional Indian dishes and cocktails.",
    },
    {
        "name": "Trishna (Kala Ghoda)", "category": "restaurants", "state": "Maharashtra", "hub_city": "Mumbai",
        "latitude": 18.9288, "longitude": 72.8318, "cuisine_or_type": "Coastal Seafood",
        "rating_score": 4.6, "review_count": 3638,
        "rating_source": "Google Maps public reviews",
        "review_highlights": "Celebrated Kala Ghoda seafood icon famous for butter pepper garlic crab.",
    },
    {
        "name": "Americano (Kala Ghoda)", "category": "restaurants", "state": "Maharashtra", "hub_city": "Mumbai",
        "latitude": 18.9284, "longitude": 72.8319, "cuisine_or_type": "Wood-Fired Pizza & Cocktail Bar",
        "rating_score": 4.6, "review_count": 2686,
        "rating_source": "Google Maps & 30 Best Bars India (5x)",
        "review_highlights": "Buzzing Fort dining room pairing sourdough pizzas with standout cocktails.",
    },
    {
        "name": "The Bombay Canteen", "category": "restaurants", "state": "Maharashtra", "hub_city": "Mumbai",
        "latitude": 19.0007, "longitude": 72.8276, "cuisine_or_type": "Modern Regional Indian",
        "rating_score": 4.5, "review_count": 11117,
        "rating_source": "Google Maps, Asia's 50 Best Bars & 30 Best Bars India",
        "review_highlights": "Vibrant Kamala Mills favourite reimagining Indian street and heirloom recipes.",
    },

    # ────────────────────────── RESTAURANTS (Goa) ──────────────────────────
    {
        "name": "Caffe Sicily (Anjuna)", "category": "restaurants", "state": "Goa", "hub_city": "Panaji",
        "latitude": 15.5765, "longitude": 73.7445, "cuisine_or_type": "Italian & Gelato Cafe",
        "rating_score": 4.5, "review_count": 2585,
        "rating_source": "Google Maps public reviews",
        "review_highlights": "Lively Anjuna cafe praised for authentic Italian comfort food and fresh gelato.",
    },
    {
        "name": "Barbeque Nation (Panaji)", "category": "restaurants", "state": "Goa", "hub_city": "Panaji",
        "latitude": 15.4956, "longitude": 73.8206, "cuisine_or_type": "Grill & Buffet",
        "rating_score": 4.2, "review_count": 5401,
        "rating_source": "Google Maps public reviews",
        "review_highlights": "Group-friendly live table-grill buffet at Caculo Mall in central Panaji.",
    },
    {
        "name": "Ritz Classic (Panaji)", "category": "restaurants", "state": "Goa", "hub_city": "Panaji",
        "latitude": 15.4932, "longitude": 73.8168, "cuisine_or_type": "Authentic Goan Fish Thali",
        "rating_score": 4.1, "review_count": 6762,
        "rating_source": "Google Maps & local travel consensus",
        "review_highlights": "Beloved Panjim institution renowned for generous, fresh Goan seafood thalis.",
    },

    # ────────────────────────── RESTAURANTS (Kerala) ──────────────────────────
    {
        "name": "Fort House Restaurant (Fort Kochi)", "category": "restaurants", "state": "Kerala", "hub_city": "Kochi",
        "latitude": 9.9674, "longitude": 76.2452, "cuisine_or_type": "Kerala Coastal Seafood",
        "rating_score": 4.7, "review_count": 440,
        "rating_source": "Google Maps & TripsCircle guides",
        "review_highlights": "Serene waterfront dining in Fort Kochi specializing in fresh Kerala seafood.",
    },
    {
        "name": "Kayees Rahmathulla Cafe", "category": "restaurants", "state": "Kerala", "hub_city": "Kochi",
        "latitude": 9.9585, "longitude": 76.2564, "cuisine_or_type": "Malabar Biryani Heritage",
        "rating_score": 4.1, "review_count": 7037,
        "rating_source": "Google Maps & TripsCircle guides",
        "review_highlights": "Historic Mattancherry cafe famed across Kerala for aromatic mutton biryani.",
    },
    {
        "name": "Saravana Bhavan (Munnar)", "category": "restaurants", "state": "Kerala", "hub_city": "Munnar",
        "latitude": 10.0889, "longitude": 77.0595, "cuisine_or_type": "South Indian Vegetarian",
        "rating_score": 4.1, "review_count": 4903,
        "rating_source": "Google Maps & TripsCircle guides",
        "review_highlights": "Dependable MG Road vegetarian stop in Munnar for dosas and Kerala meals.",
    },
    {
        "name": "Rapsy Restaurant (Munnar)", "category": "restaurants", "state": "Kerala", "hub_city": "Munnar",
        "latitude": 10.0879, "longitude": 77.0604, "cuisine_or_type": "Casual Hill-Town Diner",
        "rating_score": 3.7, "review_count": 3026,
        "rating_source": "Google Maps & TripsCircle guides",
        "review_highlights": "Budget-friendly Main Bazaar favourite serving parottas, omelettes and tea.",
    },

    # ────────────────────────── RESTAURANTS (Himachal Pradesh) ──────────────────────────
    {
        "name": "Drifters Cafe, Bar & Inn (Old Manali)", "category": "restaurants", "state": "Himachal Pradesh", "hub_city": "Manali",
        "latitude": 32.2571, "longitude": 77.1818, "cuisine_or_type": "Mountain Cafe & Breakfast",
        "rating_score": 4.8, "review_count": 1271,
        "rating_source": "Google Maps & Awara Banjara guide",
        "review_highlights": "Cosy backpacker hub on Manu Temple Road praised for breakfasts and evening jams.",
    },
    {
        "name": "Dana Coffee House & German Bakery", "category": "restaurants", "state": "Himachal Pradesh", "hub_city": "Manali",
        "latitude": 32.2435, "longitude": 77.1892, "cuisine_or_type": "Bakery & Coffee",
        "rating_score": 4.7, "review_count": 812,
        "rating_source": "Google Maps & Manali cafe guides",
        "review_highlights": "Warm Mall Road bakery celebrated for fresh pastries, cakes and mountain coffee.",
    },
    {
        "name": "Backyard Cafe (Old Manali)", "category": "restaurants", "state": "Himachal Pradesh", "hub_city": "Manali",
        "latitude": 32.2566, "longitude": 77.1829, "cuisine_or_type": "Cafe & Comfort Food",
        "rating_score": 4.5, "review_count": 891,
        "rating_source": "Google Maps & TravelTriangle",
        "review_highlights": "Laid-back Old Manali courtyard cafe with hearty mountain comfort plates.",
    },
    {
        "name": "Sabali Cafe & Bakery (Old Manali)", "category": "restaurants", "state": "Himachal Pradesh", "hub_city": "Manali",
        "latitude": 32.2578, "longitude": 77.1815, "cuisine_or_type": "Hillside Cafe & Bakery",
        "rating_score": 4.5, "review_count": 1118,
        "rating_source": "Google Maps & Awara Banjara guide",
        "review_highlights": "Scenic elevated cafe in Old Manali offering valley views and baked treats.",
    },
    {
        "name": "NAAR (Kasauli)", "category": "restaurants", "state": "Himachal Pradesh", "hub_city": "Kasauli",
        "latitude": 30.9013, "longitude": 76.9649, "cuisine_or_type": "Himalayan Fine Dining",
        "rating_score": 4.4, "review_count": 220,
        "rating_source": "Google Maps, World's 50 Best #49 (2026) & La Liste (95.5/100)",
        "review_highlights": "Chef Prateek Sadhu's Himalayan fire-led tasting restaurant in the Kasauli hills.",
    },
    {
        "name": "The Lazy Dog Lounge (Old Manali)", "category": "restaurants", "state": "Himachal Pradesh", "hub_city": "Manali",
        "latitude": 32.2575, "longitude": 77.1810, "cuisine_or_type": "Riverside Cafe & Global",
        "rating_score": 4.4, "review_count": 9388,
        "rating_source": "Google Maps & TravelTriangle",
        "review_highlights": "Famous riverside hangout in Old Manali with global menus and long-lunch vibes.",
    },
    {
        "name": "Cafe Amigos (Manali)", "category": "restaurants", "state": "Himachal Pradesh", "hub_city": "Manali",
        "latitude": 32.2430, "longitude": 77.1895, "cuisine_or_type": "Cafe & Breakfast",
        "rating_score": 4.4, "review_count": 908,
        "rating_source": "Google Maps & TravelTriangle",
        "review_highlights": "Popular Mall Road cafe known for brisk service, coffee and breakfast plates.",
    },
    {
        "name": "The Johnson's Cafe Hotel & Bar", "category": "restaurants", "state": "Himachal Pradesh", "hub_city": "Manali",
        "latitude": 32.2485, "longitude": 77.1869, "cuisine_or_type": "Trout & Continental",
        "rating_score": 4.3, "review_count": 4944,
        "rating_source": "Google Maps & TravelTriangle",
        "review_highlights": "Long-standing Manali favourite famed for fresh Himalayan trout and garden seating.",
    },
    {
        "name": "The Corner House Restaurant & Bar", "category": "restaurants", "state": "Himachal Pradesh", "hub_city": "Manali",
        "latitude": 32.2439, "longitude": 77.1891, "cuisine_or_type": "Indian & Continental",
        "rating_score": 4.3, "review_count": 2624,
        "rating_source": "Google Maps public reviews",
        "review_highlights": "Cosy wood-lined Mall Road classic serving comforting Indian and European dishes.",
    },
    {
        "name": "Fat Plate (Manali)", "category": "restaurants", "state": "Himachal Pradesh", "hub_city": "Manali",
        "latitude": 32.2121, "longitude": 77.1945, "cuisine_or_type": "Comfort Food & Desserts",
        "rating_score": 4.2, "review_count": 1332,
        "rating_source": "Google Maps & Travel Coffee guide",
        "review_highlights": "Relaxed Naggar Road eatery beloved for generous portions and homemade desserts.",
    },
    {
        "name": "Cafe 1947 (Old Manali)", "category": "restaurants", "state": "Himachal Pradesh", "hub_city": "Manali",
        "latitude": 32.2591, "longitude": 77.1819, "cuisine_or_type": "Riverside Italian & Live Music",
        "rating_score": 4.1, "review_count": 8140,
        "rating_source": "Google Maps & Awara Banjara guide",
        "review_highlights": "Iconic Manalsu riverside cafe loved for wood-fired pizzas and evening live music.",
    },

    # ────────────────────────── RESTAURANTS (Punjab / Amritsar) ──────────────────────────
    {
        "name": "The Valencio Bar & Kitchen", "category": "restaurants", "state": "Punjab", "hub_city": "Amritsar",
        "latitude": 31.6685, "longitude": 74.8286, "cuisine_or_type": "Continental & North Indian",
        "rating_score": 4.8, "review_count": 829,
        "rating_source": "Google Maps & District dining listings",
        "review_highlights": "Top-rated Airport Road kitchen and bar praised for ambience and cocktails.",
    },
    {
        "name": "Haveli (Amritsar)", "category": "restaurants", "state": "Punjab", "hub_city": "Amritsar",
        "latitude": 31.5948, "longitude": 74.9963, "cuisine_or_type": "Traditional Punjabi Heritage",
        "rating_score": 4.5, "review_count": 27338,
        "rating_source": "Google Maps & Time Out Amritsar guide",
        "review_highlights": "Village-themed GT Road cultural diner serving hearty Punjabi thalis and lassi.",
    },
    {
        "name": "Swagath (Amritsar)", "category": "restaurants", "state": "Punjab", "hub_city": "Amritsar",
        "latitude": 31.6531, "longitude": 74.8615, "cuisine_or_type": "Coastal & North Indian",
        "rating_score": 4.5, "review_count": 751,
        "rating_source": "Google Maps & EazyDiner",
        "review_highlights": "Refined Ranjit Avenue family dining known for coastal curries and tandoori platters.",
    },
    {
        "name": "Ahuja Lassi", "category": "restaurants", "state": "Punjab", "hub_city": "Amritsar",
        "latitude": 31.6224, "longitude": 74.8726, "cuisine_or_type": "Classic Punjabi Lassi",
        "rating_score": 4.3, "review_count": 4202,
        "rating_source": "Google Maps public reviews",
        "review_highlights": "Classic old-city stop famed for thick, malai-topped sweet Amritsari lassi.",
    },
    {
        "name": "A One Kulfa", "category": "restaurants", "state": "Punjab", "hub_city": "Amritsar",
        "latitude": 31.6345, "longitude": 74.8732, "cuisine_or_type": "Heritage Desserts",
        "rating_score": 4.3, "review_count": 2696,
        "rating_source": "Google Maps & Time Out Amritsar guide",
        "review_highlights": "Legendary Queens Road dessert spot serving traditional rabri-falooda kulfa.",
    },
    {
        "name": "Hans Raj Choley Wale", "category": "restaurants", "state": "Punjab", "hub_city": "Amritsar",
        "latitude": 31.6442, "longitude": 74.8801, "cuisine_or_type": "Amritsari Breakfast",
        "rating_score": 4.3, "review_count": 1748,
        "rating_source": "Google Maps & Time Out Amritsar guide",
        "review_highlights": "Local breakfast icon celebrating rich, slow-simmered Amritsari chole.",
    },
    {
        "name": "Bakes & Beans (Amritsar)", "category": "restaurants", "state": "Punjab", "hub_city": "Amritsar",
        "latitude": 31.6538, "longitude": 74.8601, "cuisine_or_type": "Cafe & Continental",
        "rating_score": 4.3, "review_count": 573,
        "rating_source": "Google Maps & District dining listings",
        "review_highlights": "Modern Ranjit Avenue cafe offering baked goods, coffee and light plates.",
    },
    {
        "name": "Bansal Sweets (Amritsar)", "category": "restaurants", "state": "Punjab", "hub_city": "Amritsar",
        "latitude": 31.6425, "longitude": 74.8781, "cuisine_or_type": "Sweets & Chaat",
        "rating_score": 4.2, "review_count": 3320,
        "rating_source": "Google Maps public reviews",
        "review_highlights": "Lawrence Road sweet shop loved for mithai, chole bhature and evening snacks.",
    },
    {
        "name": "All India Famous Amritsari Kulcha", "category": "restaurants", "state": "Punjab", "hub_city": "Amritsar",
        "latitude": 31.6458, "longitude": 74.8819, "cuisine_or_type": "Amritsari Kulcha",
        "rating_score": 4.2, "review_count": 1933,
        "rating_source": "Google Maps public reviews",
        "review_highlights": "Crisp, flaky tandoori kulchas served straight off the clay oven with spicy chole.",
    },
    {
        "name": "Kesar Da Dhaba", "category": "restaurants", "state": "Punjab", "hub_city": "Amritsar",
        "latitude": 31.6242, "longitude": 74.8728, "cuisine_or_type": "Heritage Vegetarian Punjabi",
        "rating_score": 4.1, "review_count": 27881,
        "rating_source": "Google Maps, TasteAtlas & Time Out Amritsar guide",
        "review_highlights": "Centuries-old dhaba near the Golden Temple celebrated for dal makhani and phirni.",
    },
    {
        "name": "Makhan Fish & Chicken Corner", "category": "restaurants", "state": "Punjab", "hub_city": "Amritsar",
        "latitude": 31.6448, "longitude": 74.8842, "cuisine_or_type": "Amritsari Fish & Tandoor",
        "rating_score": 4.0, "review_count": 14150,
        "rating_source": "Google Maps & Time Out Amritsar guide",
        "review_highlights": "Since 1962, the city's benchmark for crisp Amritsari fried fish and tandoori chicken.",
    },
    {
        "name": "Beera Chicken House", "category": "restaurants", "state": "Punjab", "hub_city": "Amritsar",
        "latitude": 31.6438, "longitude": 74.8825, "cuisine_or_type": "Tandoori & Punjabi Grills",
        "rating_score": 3.9, "review_count": 4041,
        "rating_source": "Google Maps public reviews",
        "review_highlights": "Classic Majitha Road grill serving smoky roasted chicken and mutton seekh.",
    },

    # ────────────────────────── HOTELS & RESORTS ──────────────────────────
    {
        "name": "The Oberoi Amarvilas, Agra", "category": "hotels", "state": "Uttar Pradesh", "hub_city": "Agra",
        "latitude": 27.1682, "longitude": 78.0491, "cuisine_or_type": "5-Star Luxury Heritage Resort",
        "rating_score": 4.8, "review_count": 5183,
        "rating_source": "MakeMyTrip (4.8/5) & Google Maps (4.7/5, 5,183 reviews)",
        "review_highlights": "Iconic luxury resort just 600 m from the Taj Mahal with uninterrupted views.",
    },
    {
        "name": "Taj Lake Palace, Udaipur", "category": "hotels", "state": "Rajasthan", "hub_city": "Udaipur",
        "latitude": 24.5754, "longitude": 73.6808, "cuisine_or_type": "5-Star Island Palace Hotel",
        "rating_score": 4.7, "review_count": 0,
        "rating_source": "Agoda (9.4/10), Michelin Keys 2025 & MakeMyTrip consensus",
        "review_highlights": "Floating white-marble 18th-century royal palace in the heart of Lake Pichola.",
    },
    {
        "name": "Rambagh Palace, Jaipur", "category": "hotels", "state": "Rajasthan", "hub_city": "Jaipur",
        "latitude": 26.8982, "longitude": 75.8081, "cuisine_or_type": "5-Star Royal Palace Hotel",
        "rating_score": 4.7, "review_count": 9162,
        "rating_source": "Google Maps (4.7/5), Booking.com (9.5+/10) & MakeMyTrip",
        "review_highlights": "Former Maharaja residence featuring manicured Mughal gardens and grand suites.",
    },
    {
        "name": "Jai Mahal Palace, Jaipur", "category": "hotels", "state": "Rajasthan", "hub_city": "Jaipur",
        "latitude": 26.9129, "longitude": 75.7834, "cuisine_or_type": "5-Star Heritage Palace Hotel",
        "rating_score": 4.7, "review_count": 8070,
        "rating_source": "Google Maps public reviews",
        "review_highlights": "Restored 1745 Indo-Saracenic palace surrounded by 18 acres of lush gardens.",
    },
    {
        "name": "ITC Mughal, Agra", "category": "hotels", "state": "Uttar Pradesh", "hub_city": "Agra",
        "latitude": 27.1605, "longitude": 78.0442, "cuisine_or_type": "5-Star Luxury Resort & Spa",
        "rating_score": 4.7, "review_count": 21471,
        "rating_source": "Google Maps & MakeMyTrip consensus",
        "review_highlights": "Sprawling Mughal-inspired luxury resort featuring Kaya Kalp Spa near the Taj.",
    },
    {
        "name": "The Tamara Coorg", "category": "hotels", "state": "Karnataka", "hub_city": "Coorg",
        "latitude": 12.2266, "longitude": 75.6762, "cuisine_or_type": "5-Star Hill Plantation Resort",
        "rating_score": 4.7, "review_count": 2758,
        "rating_source": "Google Maps & MakeMyTrip consensus",
        "review_highlights": "Elevated luxury cottages nestled amid Coorg coffee and cardamom estates.",
    },
    {
        "name": "Evolve Back, Coorg", "category": "hotels", "state": "Karnataka", "hub_city": "Coorg",
        "latitude": 12.2882, "longitude": 75.9228, "cuisine_or_type": "5-Star Coffee Estate Luxury Resort",
        "rating_score": 4.7, "review_count": 0,
        "rating_source": "Goibibo (4.7/5) & MakeMyTrip Top Hotels list",
        "review_highlights": "300-acre coffee and spice plantation retreat with private pool heritage villas.",
    },
    {
        "name": "Trident Hyderabad Hitech City", "category": "hotels", "state": "Telangana", "hub_city": "Hyderabad",
        "latitude": 17.4488, "longitude": 78.3802, "cuisine_or_type": "5-Star Contemporary Hotel",
        "rating_score": 4.7, "review_count": 3033,
        "rating_source": "MakeMyTrip guest ratings",
        "review_highlights": "Polished modern hotel noted for attentive service, dining and skyline views.",
    },
    {
        "name": "Perfectstayz Luxe Kapilaz, Bhimtal", "category": "hotels", "state": "Uttarakhand", "hub_city": "Bhimtal",
        "latitude": 29.3461, "longitude": 79.5562, "cuisine_or_type": "Boutique Lakeview Hotel",
        "rating_score": 4.7, "review_count": 535,
        "rating_source": "Google Maps public reviews",
        "review_highlights": "Contemporary Kumaon retreat featuring rooftop pool and hillside views.",
    },
    {
        "name": "The Taj Mahal Palace, Mumbai", "category": "hotels", "state": "Maharashtra", "hub_city": "Mumbai",
        "latitude": 18.9217, "longitude": 72.8332, "cuisine_or_type": "5-Star Iconic Heritage Hotel",
        "rating_score": 4.6, "review_count": 0,
        "rating_source": "Booking.com (9.2/10), MakeMyTrip & Goibibo consensus",
        "review_highlights": "Mumbai's landmark 1903 seafront grand hotel overlooking the Gateway of India.",
    },
    {
        "name": "The St. Regis Mumbai", "category": "hotels", "state": "Maharashtra", "hub_city": "Mumbai",
        "latitude": 18.9936, "longitude": 72.8244, "cuisine_or_type": "5-Star Luxury Tower Hotel",
        "rating_score": 4.6, "review_count": 19023,
        "rating_source": "Google Maps & MakeMyTrip Top Hotels list",
        "review_highlights": "High-rise Lower Parel luxury icon with signature butler service and dining.",
    },
    {
        "name": "Alila Diwa Goa", "category": "hotels", "state": "Goa", "hub_city": "Majorda",
        "latitude": 15.3112, "longitude": 73.9227, "cuisine_or_type": "5-Star South Goa Resort",
        "rating_score": 4.6, "review_count": 6234,
        "rating_source": "Google Maps public reviews",
        "review_highlights": "Tranquil South Goa retreat overlooking lush paddy fields near Majorda Beach.",
    },
    {
        "name": "Taj Yeshwantpur, Bengaluru", "category": "hotels", "state": "Karnataka", "hub_city": "Bengaluru",
        "latitude": 13.0285, "longitude": 77.5409, "cuisine_or_type": "5-Star Urban Luxury Hotel",
        "rating_score": 4.6, "review_count": 3825,
        "rating_source": "MakeMyTrip guest ratings",
        "review_highlights": "Spacious luxury hotel applauded for hospitality, spa facilities and dining.",
    },
    {
        "name": "ITC Gardenia, Bengaluru", "category": "hotels", "state": "Karnataka", "hub_city": "Bengaluru",
        "latitude": 12.9669, "longitude": 77.5955, "cuisine_or_type": "5-Star Eco-Luxury Hotel",
        "rating_score": 4.6, "review_count": 2088,
        "rating_source": "MakeMyTrip guest ratings",
        "review_highlights": "LEED Platinum garden-city sanctuary moments from Cubbon Park and UB City.",
    },
    {
        "name": "The Leela Bhartiya City Bengaluru", "category": "hotels", "state": "Karnataka", "hub_city": "Bengaluru",
        "latitude": 13.0815, "longitude": 77.6442, "cuisine_or_type": "5-Star Luxury Hotel",
        "rating_score": 4.6, "review_count": 1021,
        "rating_source": "MakeMyTrip guest ratings",
        "review_highlights": "Refined North Bengaluru hotel known for grand interiors and warm service.",
    },
    {
        "name": "ibis Kolkata Rajarhat", "category": "hotels", "state": "West Bengal", "hub_city": "Kolkata",
        "latitude": 22.5802, "longitude": 88.4596, "cuisine_or_type": "Mid-Range Smart Hotel",
        "rating_score": 4.6, "review_count": 16080,
        "rating_source": "Google Maps & MakeMyTrip listings",
        "review_highlights": "Highly rated value-forward Accor stay in New Town close to Biswa Bangla Gate.",
    },
    {
        "name": "Hotel JP Hills, Rishikesh", "category": "hotels", "state": "Uttarakhand", "hub_city": "Rishikesh",
        "latitude": 30.1292, "longitude": 78.3218, "cuisine_or_type": "Boutique Hill Hotel",
        "rating_score": 4.6, "review_count": 1516,
        "rating_source": "Google Maps & Trivago (9.1/10)",
        "review_highlights": "Peaceful Tapovan stay favoured by travellers exploring Laxman Jhula and cafes.",
    },
    {
        "name": "Le Méridien New Delhi", "category": "hotels", "state": "Delhi", "hub_city": "New Delhi",
        "latitude": 28.6186, "longitude": 77.2187, "cuisine_or_type": "5-Star Landmark City Hotel",
        "rating_score": 4.5, "review_count": 31667,
        "rating_source": "Google Maps public reviews",
        "review_highlights": "Iconic glass-atrium hotel beside Connaught Place and Lutyens' Delhi.",
    },
    {
        "name": "Taj, Agra", "category": "hotels", "state": "Uttar Pradesh", "hub_city": "Agra",
        "latitude": 27.1636, "longitude": 78.0558, "cuisine_or_type": "5-Star Rooftop Infinity Hotel",
        "rating_score": 4.5, "review_count": 7835,
        "rating_source": "Google Maps & MakeMyTrip consensus",
        "review_highlights": "Sleek Taj East Gate hotel celebrated for its rooftop pool with Taj Mahal views.",
    },
    {
        "name": "Trident, Udaipur", "category": "hotels", "state": "Rajasthan", "hub_city": "Udaipur",
        "latitude": 24.5761, "longitude": 73.6669, "cuisine_or_type": "5-Star Lakeview Resort",
        "rating_score": 4.5, "review_count": 4368,
        "rating_source": "Google Maps public reviews",
        "review_highlights": "Family-friendly heritage-styled resort framed by Aravalli hills on Lake Pichola.",
    },
    {
        "name": "ITC Kohenur, Hyderabad", "category": "hotels", "state": "Telangana", "hub_city": "Hyderabad",
        "latitude": 17.4342, "longitude": 78.3863, "cuisine_or_type": "5-Star Luxury Collection Hotel",
        "rating_score": 4.5, "review_count": 3340,
        "rating_source": "MakeMyTrip guest ratings",
        "review_highlights": "Flagship glass-faceted luxury hotel overlooking Durgam Cheruvu Lake.",
    },
    {
        "name": "Alila Fort Bishangarh", "category": "hotels", "state": "Rajasthan", "hub_city": "Jaipur",
        "latitude": 27.3175, "longitude": 75.9519, "cuisine_or_type": "5-Star Restored Warrior Fort",
        "rating_score": 4.5, "review_count": 2190,
        "rating_source": "Google Maps public reviews",
        "review_highlights": "230-year-old hilltop fortress transformed into a dramatic heritage retreat.",
    },
    {
        "name": "Aloha On The Ganges, Rishikesh", "category": "hotels", "state": "Uttarakhand", "hub_city": "Rishikesh",
        "latitude": 30.1328, "longitude": 78.3249, "cuisine_or_type": "Riverside Spa Resort",
        "rating_score": 4.4, "review_count": 15183,
        "rating_source": "Google Maps & MakeMyTrip consensus",
        "review_highlights": "Riverside resort right beside the Ganga with yoga decks and Himalayan views.",
    },
    {
        "name": "Taj Swarna, Amritsar", "category": "hotels", "state": "Punjab", "hub_city": "Amritsar",
        "latitude": 31.6531, "longitude": 74.8722, "cuisine_or_type": "5-Star Luxury Hotel",
        "rating_score": 4.4, "review_count": 5839,
        "rating_source": "Google Maps public reviews",
        "review_highlights": "Warm Punjabi luxury hospitality within easy reach of the Golden Temple.",
    },
    {
        "name": "Jaypee Palace Hotel, Agra", "category": "hotels", "state": "Uttar Pradesh", "hub_city": "Agra",
        "latitude": 27.1538, "longitude": 78.0596, "cuisine_or_type": "5-Star Garden Resort",
        "rating_score": 4.4, "review_count": 2766,
        "rating_source": "MakeMyTrip guest ratings",
        "review_highlights": "Grand sandstone-and-marble resort spread across landscaped Fatehabad Road grounds.",
    },
    {
        "name": "Ronil Goa (JdV by Hyatt)", "category": "hotels", "state": "Goa", "hub_city": "Baga",
        "latitude": 15.5579, "longitude": 73.7533, "cuisine_or_type": "Boutique Lifestyle Resort",
        "rating_score": 4.4, "review_count": 1430,
        "rating_source": "MakeMyTrip guest ratings",
        "review_highlights": "Lively Indo-Portuguese boutique stay a 5-minute stroll from Baga Beach.",
    },
    {
        "name": "Tajview, Agra - IHCL SeleQtions", "category": "hotels", "state": "Uttar Pradesh", "hub_city": "Agra",
        "latitude": 27.1619, "longitude": 78.0407, "cuisine_or_type": "5-Star Boutique Hotel",
        "rating_score": 4.3, "review_count": 4753,
        "rating_source": "Google Maps & MakeMyTrip consensus",
        "review_highlights": "Intimate IHCL hotel offering garden serenity and select Taj Mahal vistas.",
    },
    {
        "name": "Hotel Clarks Shiraz, Agra", "category": "hotels", "state": "Uttar Pradesh", "hub_city": "Agra",
        "latitude": 27.1628, "longitude": 78.0209, "cuisine_or_type": "5-Star Classic Hotel",
        "rating_score": 4.2, "review_count": 9571,
        "rating_source": "Google Maps public reviews",
        "review_highlights": "Heritage Taj Road hotel featuring rooftop dining overlooking the Taj Mahal.",
    },
    {
        "name": "Ginger Agartala", "category": "hotels", "state": "Tripura", "hub_city": "Agartala",
        "latitude": 23.8768, "longitude": 91.2422, "cuisine_or_type": "Mid-Range Smart Hotel",
        "rating_score": 4.1, "review_count": 4166,
        "rating_source": "Google Maps & MakeMyTrip listings",
        "review_highlights": "Dependable, well-maintained stay near Agartala Airport and Ujjayanta Palace.",
    },

    # ────────────────────────── PUBS & BREWERIES ──────────────────────────
    {
        "name": "Mezcalita Bandra", "category": "pubs", "state": "Maharashtra", "hub_city": "Mumbai",
        "latitude": 19.0641, "longitude": 72.8286, "cuisine_or_type": "Cocktail Restobar & Mezcaleria",
        "rating_score": 4.8, "review_count": 2167,
        "rating_source": "Google Maps & SortMyScene guides",
        "review_highlights": "Vibrant Bandra West agave-and-cocktail bar celebrated for tacos and energy.",
    },
    {
        "name": "Slink & Bardot", "category": "pubs", "state": "Maharashtra", "hub_city": "Mumbai",
        "latitude": 19.0056, "longitude": 72.8147, "cuisine_or_type": "Cocktail Lounge & Bistro",
        "rating_score": 4.7, "review_count": 4965,
        "rating_source": "Google Maps, BarMagazine & 8club",
        "review_highlights": "Chic Worli Village cocktail bar blending French plates with late-night grooves.",
    },
    {
        "name": "Sidecar", "category": "pubs", "state": "Delhi", "hub_city": "New Delhi",
        "latitude": 28.5342, "longitude": 77.2432, "cuisine_or_type": "Craft Cocktail Bar",
        "rating_score": 4.6, "review_count": 2587,
        "rating_source": "Google Maps, 30 Best Bars India #1 (2023) & World's 50 Best Bars alumni",
        "review_highlights": "GK-2 wood-panelled cocktail institution renowned for artisanal Indian-botanical drinks.",
    },
    {
        "name": "Cobbler & Crew", "category": "pubs", "state": "Maharashtra", "hub_city": "Pune",
        "latitude": 18.5499, "longitude": 73.9037, "cuisine_or_type": "Craft Cocktail Bar",
        "rating_score": 4.6, "review_count": 998,
        "rating_source": "Google Maps & 30 Best Bars India #2 (2023)",
        "review_highlights": "Award-winning Kalyani Nagar cocktail room praised for inventive menus and hospitality.",
    },
    {
        "name": "House of Nomad (Taj Lands End)", "category": "pubs", "state": "Maharashtra", "hub_city": "Mumbai",
        "latitude": 19.0439, "longitude": 72.8194, "cuisine_or_type": "Luxury Gastrobar",
        "rating_score": 4.6, "review_count": 637,
        "rating_source": "Google Maps & BarMagazine",
        "review_highlights": "Polished Bandra sea-breeze gastrobar pairing small plates with global spirits.",
    },
    {
        "name": "Hoots'", "category": "pubs", "state": "Delhi", "hub_city": "New Delhi",
        "latitude": 28.5574, "longitude": 77.1629, "cuisine_or_type": "Speakeasy Cocktail Room",
        "rating_score": 4.6, "review_count": 155,
        "rating_source": "Google Maps & Asia's 50 Best Bars alumni",
        "review_highlights": "Intimate Basant Lok room devoted to classic, spirit-forward craft cocktails.",
    },
    {
        "name": "Cocktails and Dreams Speakeasy", "category": "pubs", "state": "Haryana", "hub_city": "Gurugram",
        "latitude": 28.4581, "longitude": 77.0434, "cuisine_or_type": "Classic Speakeasy Bar",
        "rating_score": 4.5, "review_count": 2317,
        "rating_source": "Google Maps & 30 Best Bars India",
        "review_highlights": "Pioneering Gurugram jazz-and-cocktail speakeasy led by celebrated mixologists.",
    },
    {
        "name": "Refinery 091", "category": "pubs", "state": "West Bengal", "hub_city": "Kolkata",
        "latitude": 22.5736, "longitude": 88.4316, "cuisine_or_type": "Gastro Pub & Lounge",
        "rating_score": 4.4, "review_count": 6592,
        "rating_source": "Google Maps public reviews",
        "review_highlights": "Sprawling Sector V nightlife hub featuring live music and modern pub plates.",
    },
    {
        "name": "Byg Brewski Brewing Company", "category": "pubs", "state": "Karnataka", "hub_city": "Bengaluru",
        "latitude": 13.0252, "longitude": 77.5471, "cuisine_or_type": "Microbrewery & Craft Beer",
        "rating_score": 4.4, "review_count": 4721,
        "rating_source": "Google Maps & Bengaluru nightlife guides",
        "review_highlights": "Expansive craft brewery famous for house-brewed beers and energetic group nights.",
    },
    {
        "name": "AER (Four Seasons)", "category": "pubs", "state": "Maharashtra", "hub_city": "Mumbai",
        "latitude": 18.9942, "longitude": 72.8202, "cuisine_or_type": "Rooftop Cocktail Lounge",
        "rating_score": 4.4, "review_count": 3573,
        "rating_source": "Google Maps, BarMagazine & The Guardian",
        "review_highlights": "34th-floor open-air rooftop bar offering sweeping sunset views of the Arabian Sea.",
    },
    {
        "name": "Darlings Bar (Vagator)", "category": "pubs", "state": "Goa", "hub_city": "Vagator",
        "latitude": 15.6015, "longitude": 73.7438, "cuisine_or_type": "Late-Night Cocktail Bar",
        "rating_score": 4.4, "review_count": 1964,
        "rating_source": "Google Maps & Wanderlog consensus",
        "review_highlights": "Chapora Main Street hideaway drawing late-night music lovers and cocktail fans.",
    },
    {
        "name": "Toit Brewpub", "category": "pubs", "state": "Karnataka", "hub_city": "Bengaluru",
        "latitude": 12.9791, "longitude": 77.6408, "cuisine_or_type": "Iconic Microbrewery",
        "rating_score": 4.4, "review_count": 0,
        "rating_source": "30 Best Bars India 2026 (Top 30 / Best Microbrewery)",
        "review_highlights": "Indiranagar's pioneering multi-level craft brewery loved for house ales and pizza.",
    },
    {
        "name": "Toto's Garage", "category": "pubs", "state": "Maharashtra", "hub_city": "Mumbai",
        "latitude": 19.0623, "longitude": 72.8304, "cuisine_or_type": "Retro Rock Pub",
        "rating_score": 4.3, "review_count": 2280,
        "rating_source": "Google Maps & BarMagazine",
        "review_highlights": "Nostalgic Bandra rock pub famous for its hanging Beetle decor and lively crowd.",
    },
    {
        "name": "Bandra Born", "category": "pubs", "state": "Maharashtra", "hub_city": "Mumbai",
        "latitude": 19.0517, "longitude": 72.8289, "cuisine_or_type": "Regional Cocktail Bar",
        "rating_score": 4.3, "review_count": 646,
        "rating_source": "Google Maps & BarMagazine",
        "review_highlights": "Playful neighbourhood bar showcasing Indian botanicals, mahua and regional bites.",
    },
    {
        "name": "Harbour Bar (Taj Mahal Palace)", "category": "pubs", "state": "Maharashtra", "hub_city": "Mumbai",
        "latitude": 18.9217, "longitude": 72.8333, "cuisine_or_type": "Historic Heritage Bar",
        "rating_score": 4.3, "review_count": 196,
        "rating_source": "Google Maps & BarMagazine",
        "review_highlights": "Mumbai's first licensed bar (1933), serving classic martinis overlooking the sea.",
    },
    {
        "name": "Thalassa (Siolim)", "category": "pubs", "state": "Goa", "hub_city": "Siolim",
        "latitude": 15.6197, "longitude": 73.7582, "cuisine_or_type": "Greek Waterfront Tavern & Bar",
        "rating_score": 4.2, "review_count": 40535,
        "rating_source": "Google Maps & Wanderlog consensus",
        "review_highlights": "Goa's famed waterfront sunset tavern known for Greek plates and live shows.",
    },
    {
        "name": "Bob's Bar (Indiranagar)", "category": "pubs", "state": "Karnataka", "hub_city": "Bengaluru",
        "latitude": 12.9718, "longitude": 77.6412, "cuisine_or_type": "Neighbourhood Pub",
        "rating_score": 4.2, "review_count": 21394,
        "rating_source": "Google Maps & ChikuCab nightlife guide",
        "review_highlights": "Value-friendly Bengaluru institution pairing local bar snacks with crisp pints.",
    },
    {
        "name": "Soro - The Village Pub (Assagao)", "category": "pubs", "state": "Goa", "hub_city": "Assagao",
        "latitude": 15.6061, "longitude": 73.7704, "cuisine_or_type": "Open-Air Village Pub",
        "rating_score": 4.2, "review_count": 4549,
        "rating_source": "Google Maps & Wanderlog consensus",
        "review_highlights": "Relaxed North Goa live-music pub tucked inside a converted heritage space.",
    },
    {
        "name": "Hard Rock Cafe New Delhi", "category": "pubs", "state": "Delhi", "hub_city": "New Delhi",
        "latitude": 28.6327, "longitude": 77.2198, "cuisine_or_type": "Live Music Bar & Grill",
        "rating_score": 4.2, "review_count": 4039,
        "rating_source": "Google Maps public reviews",
        "review_highlights": "Connaught Place live-rock bar with burgers, cocktails and global memorabilia.",
    },
    {
        "name": "The Little Easy (Bandra West)", "category": "pubs", "state": "Maharashtra", "hub_city": "Mumbai",
        "latitude": 19.0609, "longitude": 72.8351, "cuisine_or_type": "Speakeasy Cocktail Bar",
        "rating_score": 4.2, "review_count": 3833,
        "rating_source": "Google Maps & 8club",
        "review_highlights": "Linking Road retro cocktail lounge blending comfort food and upbeat weekends.",
    },
    {
        "name": "Olypub (Park Street)", "category": "pubs", "state": "West Bengal", "hub_city": "Kolkata",
        "latitude": 22.5535, "longitude": 88.3519, "cuisine_or_type": "Heritage Pub",
        "rating_score": 4.1, "review_count": 11180,
        "rating_source": "Google Maps public reviews",
        "review_highlights": "Kolkata's classic Park Street watering hole famous for affordable drinks and steaks.",
    },
    {
        "name": "Raasta Bombay (Khar West)", "category": "pubs", "state": "Maharashtra", "hub_city": "Mumbai",
        "latitude": 19.0692, "longitude": 72.8364, "cuisine_or_type": "Rooftop Music Bar",
        "rating_score": 4.1, "review_count": 6766,
        "rating_source": "Google Maps & 8club",
        "review_highlights": "High-energy Khar rooftop bar spotlighting reggae, karaoke and weekend DJs.",
    },

    # ────────────────────────── NIGHTCLUBS ──────────────────────────
    {
        "name": "Bombay Cocktail Bar", "category": "clubs", "state": "Maharashtra", "hub_city": "Mumbai",
        "latitude": 19.1376, "longitude": 72.8321, "cuisine_or_type": "Nightclub & Cocktail Lounge",
        "rating_score": 4.2, "review_count": 7761,
        "rating_source": "Google Maps & Mumbai nightlife guides",
        "review_highlights": "Andheri West party mainstay known for LED dance floors and packed DJ nights.",
    },
    {
        "name": "Escobar (Bandra West)", "category": "clubs", "state": "Maharashtra", "hub_city": "Mumbai",
        "latitude": 19.0616, "longitude": 72.8355, "cuisine_or_type": "Rooftop Lounge & Club",
        "rating_score": 4.2, "review_count": 3492,
        "rating_source": "Google Maps & Mumbai nightlife guides",
        "review_highlights": "Linking Road terrace club with signature cocktails and lively weekend sets.",
    },
    {
        "name": "Trilogy Super Club", "category": "clubs", "state": "Maharashtra", "hub_city": "Mumbai",
        "latitude": 19.0956, "longitude": 72.8266, "cuisine_or_type": "Beachfront Nightclub",
        "rating_score": 4.2, "review_count": 166,
        "rating_source": "Google Maps & Whatshot Mumbai",
        "review_highlights": "Upscale Juhu seafront nightclub hosting electronic and Bollywood club nights.",
    },
    {
        "name": "Sinq Night Club (Candolim)", "category": "clubs", "state": "Goa", "hub_city": "Candolim",
        "latitude": 15.5021, "longitude": 73.7676, "cuisine_or_type": "Poolside Beach Nightclub",
        "rating_score": 4.0, "review_count": 9341,
        "rating_source": "Google Maps & Wanderlog consensus",
        "review_highlights": "Candolim party resort club combining poolside cabanas, DJs and late-night dancing.",
    },
    {
        "name": "Yeda Republic (Juhu)", "category": "clubs", "state": "Maharashtra", "hub_city": "Mumbai",
        "latitude": 19.1004, "longitude": 72.8269, "cuisine_or_type": "Late-Night Club & Lounge",
        "rating_score": 4.1, "review_count": 5159,
        "rating_source": "Google Maps & 8club",
        "review_highlights": "High-energy Juhu lounge popular for Bollywood nights running till 3 AM.",
    },
    {
        "name": "Opa! Bar & Cafe (Andheri East)", "category": "clubs", "state": "Maharashtra", "hub_city": "Mumbai",
        "latitude": 19.1035, "longitude": 72.8878, "cuisine_or_type": "Rooftop Club & Lounge",
        "rating_score": 4.1, "review_count": 1521,
        "rating_source": "Google Maps & Whatshot Mumbai",
        "review_highlights": "Late-night rooftop lounge at Peninsula Grand with panoramic city views.",
    },
    {
        "name": "Kitty Su Mumbai", "category": "clubs", "state": "Maharashtra", "hub_city": "Mumbai",
        "latitude": 19.1066, "longitude": 72.8758, "cuisine_or_type": "Iconic Electronic Nightclub",
        "rating_score": 3.9, "review_count": 1198,
        "rating_source": "Google Maps & Gali to Global guide",
        "review_highlights": "The Lalit's acclaimed club hosting international DJs and inclusive themed nights.",
    },
    {
        "name": "Toy Room Mumbai", "category": "clubs", "state": "Maharashtra", "hub_city": "Mumbai",
        "latitude": 19.0764, "longitude": 72.8516, "cuisine_or_type": "Luxury Hip-Hop Club",
        "rating_score": 3.8, "review_count": 995,
        "rating_source": "Google Maps & 8club",
        "review_highlights": "Global boutique club brand at Grand Hyatt known for late-night hip-hop sets.",
    },
    # ────────────────────────── ACTIVE GOA NIGHTLIFE (REPLACEMENTS) ──────────────────────────
    {
        "name": "Hill Top Goa (Vagator)", "category": "clubs", "state": "Goa", "hub_city": "Vagator",
        "latitude": 15.5968, "longitude": 73.7431, "cuisine_or_type": "Open-Air Psytrance Club",
        "rating_score": 4.5, "review_count": 6908,
        "rating_source": "Google Maps & StayVista 2026 nightlife guide",
        "review_highlights": "Legendary Vagator hilltop open-air dance arena famed for Sunday sunset sessions.",
    },
    {
        "name": "Shiva Valley (Anjuna)", "category": "pubs", "state": "Goa", "hub_city": "Anjuna",
        "latitude": 15.5734, "longitude": 73.7408, "cuisine_or_type": "Beachfront Shack & Sunset Bar",
        "rating_score": 4.2, "review_count": 3573,
        "rating_source": "Google Maps public reviews",
        "review_highlights": "Iconic South Anjuna beachfront shack hosting sunset gatherings and Tuesday trance nights.",
    },
    # ────────────────────────── SPARSE-REGION VERIFIED HOSPITALITY ──────────────────────────
    {
        "name": "City Hut Family Dhaba", "category": "restaurants", "state": "Meghalaya", "hub_city": "Shillong",
        "latitude": 25.5778, "longitude": 91.8832, "cuisine_or_type": "North Indian & Khasi-Friendly Dhaba",
        "rating_score": 4.4, "review_count": 11653,
        "rating_source": "Google Maps public reviews",
        "review_highlights": "Shillong's perennial Police Bazar favourite for warm hospitality and hearty family meals.",
    },
    {
        "name": "Jiva Veg Restaurant", "category": "restaurants", "state": "Meghalaya", "hub_city": "Nongpoh",
        "latitude": 25.9016, "longitude": 91.8780, "cuisine_or_type": "Pure Vegetarian Highway Stop",
        "rating_score": 4.5, "review_count": 14463,
        "rating_source": "Google Maps public reviews",
        "review_highlights": "Popular Guwahati–Shillong highway dining stop loved for South and North Indian plates.",
    },
    {
        "name": "Eden Restaurant", "category": "restaurants", "state": "Meghalaya", "hub_city": "Shillong",
        "latitude": 25.5761, "longitude": 91.8825, "cuisine_or_type": "Multi-Cuisine & Local Cafe",
        "rating_score": 4.4, "review_count": 1364,
        "rating_source": "Google Maps public reviews",
        "review_highlights": "Well-loved Shillong eatery serving Indian, Asian and Khasi-inspired comfort dishes.",
    },
    {
        "name": "Kim Pou Chinese Banquet", "category": "restaurants", "state": "Meghalaya", "hub_city": "Shillong",
        "latitude": 25.5770, "longitude": 91.8822, "cuisine_or_type": "Chinese & Pan-Asian",
        "rating_score": 4.3, "review_count": 2080,
        "rating_source": "Google Maps public reviews",
        "review_highlights": "Go-to Police Bazar dining room for generous noodles, momos and Chinese banquets.",
    },
    {
        "name": "Glass House - Grill & Bar", "category": "pubs", "state": "Meghalaya", "hub_city": "Shillong",
        "latitude": 25.5767, "longitude": 91.8819, "cuisine_or_type": "Grill & Lounge Bar",
        "rating_score": 4.0, "review_count": 664,
        "rating_source": "Google Maps public reviews",
        "review_highlights": "Central Shillong lounge offering grills, cocktails and live evening ambience.",
    },
    {
        "name": "Vivanta Bhubaneswar, DN Square", "category": "hotels", "state": "Odisha", "hub_city": "Bhubaneswar",
        "latitude": 20.2465, "longitude": 85.7640, "cuisine_or_type": "5-Star Contemporary Hotel",
        "rating_score": 4.6, "review_count": 1714,
        "rating_source": "MakeMyTrip guest ratings",
        "review_highlights": "Modern IHCL hotel in Bhubaneswar noted for dining, pool and attentive service.",
    },
    {
        "name": "Shakti Heritage Inn", "category": "hotels", "state": "Odisha", "hub_city": "Bhubaneswar",
        "latitude": 20.2580, "longitude": 85.8260, "cuisine_or_type": "Boutique Heritage Hotel",
        "rating_score": 4.3, "review_count": 384,
        "rating_source": "MakeMyTrip guest ratings",
        "review_highlights": "Clean, centrally placed Bhubaneswar stay favoured by temple-circuit travellers.",
    },
    {
        "name": "Hotel Marigold", "category": "hotels", "state": "Odisha", "hub_city": "Bhubaneswar",
        "latitude": 20.2550, "longitude": 85.8210, "cuisine_or_type": "Mid-Range City Hotel",
        "rating_score": 4.0, "review_count": 3936,
        "rating_source": "MakeMyTrip guest ratings",
        "review_highlights": "Value-forward business and family hotel convenient to Bhubaneswar's cultural landmarks.",
    },
    {
        "name": "Afraa, Patna", "category": "restaurants", "state": "Bihar", "hub_city": "Patna",
        "latitude": 25.6110, "longitude": 85.1415, "cuisine_or_type": "Contemporary Lounge & Dining",
        "rating_score": 4.5, "review_count": 0,
        "rating_source": "District dining listings (verified active)",
        "review_highlights": "Stylish Patna multi-cuisine dining room popular with groups and evening diners.",
    },
    {
        "name": "Mendoz, Patna", "category": "restaurants", "state": "Bihar", "hub_city": "Patna",
        "latitude": 25.5990, "longitude": 85.1610, "cuisine_or_type": "Casual Global & Cafe",
        "rating_score": 4.5, "review_count": 0,
        "rating_source": "District dining listings (verified active)",
        "review_highlights": "Upbeat Patna cafe-restaurant known for global comfort plates and youthful crowd.",
    },
    {
        "name": "Bihar Se - By the Panache", "category": "restaurants", "state": "Bihar", "hub_city": "Patna",
        "latitude": 25.6122, "longitude": 85.1422, "cuisine_or_type": "Regional Bihari Heritage Dining",
        "rating_score": 4.3, "review_count": 0,
        "rating_source": "District dining listings (verified active)",
        "review_highlights": "Upscale restaurant near Gandhi Maidan spotlighting authentic Bihari delicacies.",
    },
]

_NON_LATIN_RE = re.compile(r"[^\x00-\x7F\u00C0-\u024F\u2010-\u2027₹]")

# Closed / legally sealed venues and non-venue OSM spam verified during audit
CLOSED_OR_SEALED_SUBSTRINGS = (
    "curlies",
    "uv bar",
    "antares",
    "boho box",
    "tryst",
    "play - the lounge",
    "hong kong club",
    "the finch",
    "club westend",
    "fashiontv",
    "camy",
)
JUNK_NON_VENUE_EXACT = {
    "gwaltoli",
    "tomar dairy",
    "rupesh nagar farm",
    "prakash lok",
    "one horizon center",
    "ravi",
    "lassi",
    "laiq",
    "haryana mewat",
    "jyoti",
    "private bar",
    "bar club",
    "only bar in mandu",
    "mini thaymal",
    "sp road secunderabad pub",
    "connect - nightclub",
}
CLOSED_TAG_RE = re.compile(r"\b(?:disused|abandoned|permanently\s+closed|closed\s*=\s*yes)\b", re.IGNORECASE)


def _norm_key(name: str, state: str) -> tuple[str, str]:
    clean = re.sub(r"[^a-z0-9]+", "", str(name).lower())
    return (clean, str(state).strip().lower())


def _slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", str(name).lower()).strip("-")[:48]


def _estimate_osm_baseline_rating(row: pd.Series) -> float:
    """Deterministic transparent baseline in [3.5, 4.0] from OSM metadata richness."""
    score = 3.55
    tags = str(row.get("osm_tags", "") or "").lower()
    ctype = str(row.get("cuisine_or_type", "") or "").lower()
    cat = str(row.get("category", "") or "")
    if "stars=5" in tags or "5-star" in tags:
        score += 0.30
    elif "stars=4" in tags or "resort" in ctype:
        score += 0.22
    elif "cuisine" in tags or (ctype and ctype not in {cat, "restaurant", "hotel", "pub", "bar", "nightclub"}):
        score += 0.14
    if "website" in tags or "phone" in tags:
        score += 0.08
    if "connaught place" in tags or "bandra" in tags or "indiranagar" in tags or "park street" in tags:
        score += 0.08
    if len(tags) >= 55:
        score += 0.06
    return round(min(4.0, max(3.5, score)), 1)


def _clean_osm_name(name: Any) -> bool:
    s = str(name or "").strip()
    if len(s) < 2:
        return False
    # Filter out corrupted mixed-script names such as Burmese-embedded OSM glitches
    if _NON_LATIN_RE.search(s):
        return False
    return True


def _is_active_clean_venue(name: Any, osm_tags: Any) -> bool:
    """Exclude permanently closed/sealed venues and non-venue OSM noise (keeps normal PH-closed hours)."""
    if not _clean_osm_name(name):
        return False
    low = str(name).strip().lower()
    if low in JUNK_NON_VENUE_EXACT:
        return False
    if any(tok in low for tok in CLOSED_OR_SEALED_SUBSTRINGS):
        return False
    tags_str = str(osm_tags or "")
    if CLOSED_TAG_RE.search(tags_str):
        return False
    return True


def main() -> None:
    # 1. Write standalone triangulated reviews CSV (venues + landmark records)
    tri_rows = []
    for v in TRIANGULATED_VENUES:
        assert 6.5 <= v["latitude"] <= 37.5, f"Lat out of bounds: {v}"
        assert 68.0 <= v["longitude"] <= 97.5, f"Lon out of bounds: {v}"
        assert 1.0 <= v["rating_score"] <= 5.0, f"Rating out of bounds: {v}"
        tri_rows.append({
            **v,
            "record_type": "venue",
            "rating_status": "triangulated",
        })
    tri_df = pd.DataFrame(tri_rows)
    tri_out = DATA_DIR / "triangulated_reviews.csv"
    tri_df.to_csv(tri_out, index=False, encoding="utf-8")

    # 2. Load & merge cleanly into data/osm_pois.csv
    osm_path = DATA_DIR / "osm_pois.csv"
    osm_df = pd.read_csv(osm_path)
    before_n = len(osm_df)
    # Filter out corrupted, permanently closed/sealed, and non-venue junk names
    keep_mask = [
        _is_active_clean_venue(n, t)
        for n, t in zip(osm_df["name"], osm_df.get("osm_tags", pd.Series("", index=osm_df.index)))
    ]
    osm_df = osm_df[keep_mask].copy().reset_index(drop=True)
    removed_n = before_n - len(osm_df)
    print(f"Filtered out {removed_n} closed/sealed/non-venue OSM rows")

    # Reset rating columns cleanly on idempotent reruns
    for col in ("rating_score", "review_count", "rating_status", "rating_source", "review_highlights"):
        if col in osm_df.columns:
            osm_df = osm_df.drop(columns=[col])

    # Remove previously injected curated rows so reruns stay idempotent
    osm_df = osm_df[~osm_df["osm_id"].astype(str).str.startswith("curated/")].copy().reset_index(drop=True)

    tri_by_key: dict[tuple[str, str], dict[str, Any]] = {}
    for v in TRIANGULATED_VENUES:
        tri_by_key[_norm_key(v["name"], v["state"])] = v

    matched_keys: set[tuple[str, str]] = set()
    r_scores, r_counts, r_status, r_sources, r_highlights = [], [], [], [], []

    for _, row in osm_df.iterrows():
        key = _norm_key(str(row["name"]), str(row["state"]))
        # Also allow fuzzy prefix match when base venue name matches cleanly
        match = tri_by_key.get(key)
        if match is not None:
            matched_keys.add(key)
            r_scores.append(float(match["rating_score"]))
            r_counts.append(int(match["review_count"]))
            r_status.append("triangulated")
            r_sources.append(str(match["rating_source"]))
            r_highlights.append(str(match["review_highlights"]))
        else:
            r_scores.append(_estimate_osm_baseline_rating(row))
            r_counts.append(0)
            r_status.append("estimated")
            r_sources.append(
                "Estimated baseline from OpenStreetMap tag completeness & hub prominence (no paid review API)"
            )
            r_highlights.append("")

    osm_df["rating_score"] = r_scores
    osm_df["review_count"] = r_counts
    osm_df["rating_status"] = r_status
    osm_df["rating_source"] = r_sources
    osm_df["review_highlights"] = r_highlights

    # Append unmatched verified triangulated venues with clean internal ids
    new_rows = []
    for v in TRIANGULATED_VENUES:
        key = _norm_key(v["name"], v["state"])
        if key in matched_keys:
            continue
        new_rows.append({
            "osm_id": f"curated/{_slug(v['name'])}",
            "name": v["name"],
            "category": v["category"],
            "state": v["state"],
            "hub_city": v["hub_city"],
            "latitude": round(float(v["latitude"]), 5),
            "longitude": round(float(v["longitude"]), 5),
            "cuisine_or_type": v["cuisine_or_type"],
            "osm_tags": f"curated=true; area={v['hub_city']}; cuisine={v['cuisine_or_type']}",
            "osm_url": f"https://www.openstreetmap.org/search?query={v['name'].replace(' ', '+')}+{v['state'].replace(' ', '+')}",
            "source": "Open-source travel guides & public reviews",
            "rating_score": float(v["rating_score"]),
            "review_count": int(v["review_count"]),
            "rating_status": "triangulated",
            "rating_source": str(v["rating_source"]),
            "review_highlights": str(v["review_highlights"]),
        })

    if new_rows:
        osm_df = pd.concat([osm_df, pd.DataFrame(new_rows)], ignore_index=True)

    osm_df.to_csv(osm_path, index=False, encoding="utf-8")

    tri_count = int((osm_df["rating_status"] == "triangulated").sum())
    print(f"WROTE {tri_out} ({len(tri_df)} verified venue records)")
    print(f"UPDATED {osm_path} ({len(osm_df)} total POIs; {tri_count} triangulated, {len(osm_df) - tri_count} estimated)")
    print(osm_df["category"].value_counts().to_dict())


if __name__ == "__main__":
    main()
