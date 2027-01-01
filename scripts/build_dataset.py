"""Build the master 500+ places dataset (data/destinations.csv) and provenance manifest.

Combines:
  1. Pool A: Curated Indian travel destinations (scripts/destinations_part{1,2,3}.py) covering
     ALL 28 States + 8 Union Territories (36 total) and all 10 sightseeing categories.
     Links official ASI ticketed monument counts directly from data/official_asi_monuments.csv
     (Ministry of Tourism Data Compendium 2025, Table 4.2.3) and published shrine board counts
     where available.
  2. Pool B: Real OpenStreetMap hospitality & nightlife venues from data/osm_pois.csv
     covering restaurants, hotels, pubs, and clubs across India.

Strict provenance discipline:
  Every footfall, age-group, and daily-cost value is explicitly labelled 'official' or 'estimated'
  with its exact source or estimation method.
"""

from __future__ import annotations

import csv
import json
import math
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd
import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = REPO_ROOT / "scripts"
DATA_DIR = REPO_ROOT / "data"
CONFIG_PATH = REPO_ROOT / "config" / "cost_assumptions.yaml"

sys.path.insert(0, str(SCRIPTS_DIR))
from destinations_part1 import DESTINATIONS_PART1  # noqa: E402
from destinations_part2 import DESTINATIONS_PART2  # noqa: E402
from destinations_part3 import DESTINATIONS_PART3  # noqa: E402
from destinations_part4 import DESTINATIONS_PART4  # noqa: E402
from triangulated_venues import LANDMARK_RATINGS  # noqa: E402

MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
MONTH_INDEX = {m: i for i, m in enumerate(MONTHS)}

# Curated Instagram-trending destinations (matched verbatim to destinations.csv)
# Based on public travel reel & photography popularity; never fabricates live post counts.
INSTAGRAM_TRENDING: dict[str, dict[str, str]] = {
    "Taj Mahal": {
        "hook": "Pink dawn glow reflected along the central Charbagh pool before the crowds roll in.",
        "spot": "Diana Bench & Mehtab Bagh riverfront at sunset",
    },
    "Varanasi Ghats": {
        "hook": "Golden sunrise wooden boats drifting past ochre facades and fiery Ganga Aarti nights.",
        "spot": "Dashashwamedh Ghat (aarti) & Assi Ghat dawn rowboat",
    },
    "Amber Fort, Jaipur": {
        "hook": "Sweeping zigzag ramparts, mirror-mosaic halls, and Aravalli golden-hour silhouettes.",
        "spot": "Panna Meena ka Kund stepwell & Sheesh Mahal courtyard",
    },
    "Hawa Mahal & Pink City, Jaipur": {
        "hook": "Honeycomb coral facade glowing across Jaipur's buzzing old-city rooftop cafes.",
        "spot": "Tattoo Cafe / Wind View rooftop opposite the palace",
    },
    "Jaisalmer Golden Fort & Sam Dunes": {
        "hook": "Honey-sandstone bastions meeting warm desert sunsets and stargazing dunes.",
        "spot": "Sam Sand Dunes ridge & Bada Bagh cenotaphs",
    },
    "Udaipur Lake Pichola & City Palace": {
        "hook": "White marble palaces shimmering on blue lake water with dreamy sunset rooftops.",
        "spot": "Ambrai Ghat across from City Palace & Lake Palace",
    },
    "Mehrangarh Fort, Jodhpur": {
        "hook": "Dramatic cliff-edge citadel towering over the electric-blue lanes of old Jodhpur.",
        "spot": "Chamunda Mataji rampart & Toorji Ka Jhalra stepwell",
    },
    "Chand Baori Stepwell, Abhaneri": {
        "hook": "Hypnotic Escher-like symmetry of 3,500 sandstone steps descending 13 storeys.",
        "spot": "Upper veranda corner looking diagonally down",
    },
    "Spiti Valley (Kaza & Key Monastery)": {
        "hook": "Stark Martian cliffs, turquoise alpine lakes, and whitewashed monasteries in thin air.",
        "spot": "Key Monastery ridge bend & Chicham Bridge",
    },
    "Bir Billing": {
        "hook": "Rainbow paragliders launching into Himalayan sunsets above Tibetan stupa towns.",
        "spot": "Billing takeoff ridge & Sunset Cafe landing site",
    },
    "Tirthan Valley & Jibhi": {
        "hook": "A-frame timber cottages, emerald pine streams, and misty waterfall trails.",
        "spot": "Jibhi Waterfall wooden bridge & Mini Thailand pool",
    },
    "Rishikesh": {
        "hook": "Turquoise Ganga rapids, cliffside cafe culture, and soulful twilight river aarti.",
        "spot": "Triveni Ghat aarti & Beatles Ashram mural halls",
    },
    "Srinagar (Dal Lake & Mughal Gardens)": {
        "hook": "Pastel shikara rides past floating lotus gardens and snow-dusted Zabarwan peaks.",
        "spot": "Nigeen & Dal Lake sunrise floating flower market",
    },
    "Pangong Tso": {
        "hook": "Surreal electric-blue Himalayan lake shifting shades under crisp high-altitude skies.",
        "spot": "Spangmik shoreline bends on early clear mornings",
    },
    "Golden Temple (Sri Harmandir Sahib)": {
        "hook": "Gilded sanctum mirrored in serene sacred waters under starry blue-hour skies.",
        "spot": "Darshani Deori archway & Parikrama marble reflection",
    },
    "Rann of Kutch (White Desert)": {
        "hook": "Endless chalk-white salt flats turning cotton-candy pink at full-moon dusk.",
        "spot": "Dhordo salt horizon at sunset & Road to Heaven",
    },
    "Fontainhas Latin Quarter, Panaji": {
        "hook": "Pastel Portuguese villas, tiled plaques, and bougainvillea-draped heritage alleys.",
        "spot": "St. Sebastian Chapel lane & Old Quarter bakery corner",
    },
    "Hampi Group of Monuments": {
        "hook": "Otherworldly boulder hills studded with ruined stone chariots and fiery sunsets.",
        "spot": "Matanga Hill sunrise & Vittala Temple Stone Chariot",
    },
    "Alleppey (Alappuzha) Backwaters": {
        "hook": "Palm-fringed emerald canals drifting past paddy islands on wooden kettuvallams.",
        "spot": "Upper houseboat deck through Kuttanad canals",
    },
    "Munnar Tea Hills": {
        "hook": "Rolling velvet-green tea ridges emerging from cotton-soft morning cloud blankets.",
        "spot": "Kolukkumalai sunrise viewpoint & Gap Road curve",
    },
    "Varkala Cliff & Beach": {
        "hook": "Red laterite sea cliffs lined with fairy-lit cafes hovering above Arabian surf.",
        "spot": "North Cliff helipad edge during golden hour",
    },
    "Meenakshi Amman Temple, Madurai": {
        "hook": "Kaleidoscopic rainbow gopuram towers soaring above ancient lamp-lit corridors.",
        "spot": "Golden Lotus Tank steps (no cameras inside sanctum)",
    },
    "White Town & Promenade Beach": {
        "hook": "Mustard-yellow French colonial streets meeting crisp coastal breezes and chic cafes.",
        "spot": "Rue Romain Rolland & Rock Beach promenade",
    },
    "Charminar & Laad Bazaar": {
        "hook": "Warm evening glow on four historic minarets framed by glittering bangle bazaars.",
        "spot": "Nimrah Cafe corner across from Charminar at dusk",
    },
    "Gandikota Grand Canyon": {
        "hook": "Dramatic red-gorge river bend dubbed India's Grand Canyon with cliffside camps.",
        "spot": "Pennar Gorge boulder edge right after sunrise",
    },
    "Cherrapunji (Sohra) & Nohkalikai Falls": {
        "hook": "Emerald monsoon cliffs plunging into cloud-filled gorges and turquoise pools.",
        "spot": "Nohkalikai Falls cliff deck before 10 AM fog",
    },
    "Double Decker Living Root Bridge, Nongriat": {
        "hook": "Surreal woven living-tree bridges crossing crystal-clear jungle streams.",
        "spot": "Lower pool deck facing the double-tier bridge",
    },
    "Dawki & Umngot River": {
        "hook": "Glass-clear emerald water making wooden country boats look like they float in air.",
        "spot": "Shnongpdeng calm upstream bend around midday sun",
    },
    "Krang Suri Falls, Jaintia Hills": {
        "hook": "Neon-turquoise plunge pool tucked behind a shimmering curtain of waterfall spray.",
        "spot": "Stone viewpoint trail overlooking the basin",
    },
    "Ziro Valley": {
        "hook": "Golden terraced rice fields wrapped by misty pine hills and vibrant festival vibes.",
        "spot": "Hong village paddy boardwalk at late afternoon",
    },
    "Dzukou Valley": {
        "hook": "Rolling emerald bamboo waves dotted with seasonal pink lilies along misty ridges.",
        "spot": "First crest overlooking the winding stream valley",
    },
    "Radhanagar Beach, Havelock (Swaraj Dweep)": {
        "hook": "Powder-white curve backed by rainforest palms and mirror-calm turquoise surf.",
        "spot": "Far northern cove stretch during golden sunset",
    },
    # Expanded trending reel & photography destinations (verbatim match to destinations.csv)
    "Nubra Valley & Hunder Dunes": {
        "hook": "Surreal cold-desert silver dunes framed by snowy Karakoram peaks and double-humped camels.",
        "spot": "Hunder dune ridges at sunset & Diskit Maitreya overlook",
    },
    "Hanle Dark Sky Reserve": {
        "hook": "Crystal-clear Milky Way arcs stretching over high-altitude gompas in India's darkest sky.",
        "spot": "Hanle Monastery ridge during new-moon astrophoto hours",
    },
    "Tso Moriri": {
        "hook": "Remote cobalt-blue Himalayan lake ringed by snow ridges and grazing Tibetan wild asses.",
        "spot": "Korzok village crest overlooking the northern shore",
    },
    "Turtuk Village (Balti Frontier)": {
        "hook": "Apricot orchards, glacial streams, and warm Balti stone lanes near the northern frontier.",
        "spot": "Shyok suspension bridge & upper monastery terrace",
    },
    "Gulmarg": {
        "hook": "Powdery winter ski slopes, pine forests, and soaring gondola views above cloud blankets.",
        "spot": "Apharwat Phase-2 ridge & snow-draped St. Mary's Church",
    },
    "Aru & Betaab Valley, Pahalgam": {
        "hook": "Postcard alpine meadows and emerald Lidder streams straight out of classic Bollywood frames.",
        "spot": "Betaab Valley footbridge & Aru riverside cabin loop",
    },
    "Indira Gandhi Tulip Festival, Srinagar": {
        "hook": "Millions of rainbow tulips sweeping down Zabarwan foothills overlooking Dal Lake.",
        "spot": "Central terraced fountain aisle at soft morning light",
    },
    "Gurez Valley": {
        "hook": "Untouched pyramid peak reflections along the turquoise Kishanganga River.",
        "spot": "Habba Khatoon cliff curve & Dawar village bridge",
    },
    "Kasol & Parvati Valley": {
        "hook": "Roaring glacier rivers, pine-framed cafe decks, and moody mountain mist vibes.",
        "spot": "Chalal river trail bridge & Tosh village sunset balcony",
    },
    "Chitkul & Sangla Valley": {
        "hook": "India's last inhabited Kinnaur hamlet with crisp wooden homes facing towering peaks.",
        "spot": "Baspa Riverbank boulders & Chitkul cliff curve",
    },
    "Dalhousie & Khajjiar": {
        "hook": "Deodar-ringed emerald meadow bowl nicknamed Mini Switzerland under alpine skies.",
        "spot": "Khajjiar lake edge trail & Kalatop pine canopy walk",
    },
    "Keylong & Sissu (Lahaul)": {
        "hook": "Dramatic glacier-fed waterfall cliffs emerging right beyond the Atal Tunnel.",
        "spot": "Sissu Lake mirror reflection & Palden Lhamo waterfall",
    },
    "Valley of Flowers National Park": {
        "hook": "UNESCO high-altitude carpet of wild blue poppies and alpine blooms in misty cliffs.",
        "spot": "Pushpawati bridge crest during late July–August bloom",
    },
    "Auli Ski Resort": {
        "hook": "Panoramic Nanda Devi snow walls framing cable-car sweeps and sunlit ski runs.",
        "spot": "Gorson Bugyal alpine ridge & Chairlift viewpoint",
    },
    "Chopta & Tungnath": {
        "hook": "World's highest Shiva shrine reached via rhododendron ridges and golden sunrise peaks.",
        "spot": "Chandrashila summit crest at first dawn light",
    },
    "Nainital Lake District": {
        "hook": "Emerald pear-shaped crater lake ringed by brightly lit hills and heritage boats.",
        "spot": "Tiffin Top overlook & sunset paddle on Naini Lake",
    },
    "Mussoorie": {
        "hook": "Nostalgic winterline sunsets spilling crimson clouds across Doon Valley ridges.",
        "spot": "George Everest peak trail & Landour Char Dukaan lane",
    },
    "Gurudongmar Lake, North Sikkim": {
        "hook": "High-altitude sacred mirror lake at 17,800 ft ringed by stark vertical ice walls.",
        "spot": "Early-morning wooden prayer-flag shoreline deck",
    },
    "Zuluk & Silk Route Loops": {
        "hook": "Hypnotic 32-hairpin zigzags spiraling down misty East Sikkim mountain ridges.",
        "spot": "Thambi Viewpoint at sunrise for full Kanchenjunga sweep",
    },
    "Lachung & Yumthang Valley": {
        "hook": "Flowering rhododendron valley crossed by milky snow-melt rivers in North Sikkim.",
        "spot": "Zero Point snowfield bend & Lachung wooden bridge",
    },
    "Pelling & Skywalk": {
        "hook": "Glass skywalk suspended above dramatic West Sikkim gorges facing Kanchenjunga.",
        "spot": "Chenrezig glass walkway right after sunrise",
    },
    "Tawang Monastery & Sela Pass": {
        "hook": "Frozen turquoise high-pass lakes leading to India's largest hilltop Buddhist monastery.",
        "spot": "Sela Lake arch gate & Tawang outer courtyard ridge",
    },
    "Mechuka Valley": {
        "hook": "Prayer-flagged wooden valley straight out of a storybook along the Siyom River.",
        "spot": "Hanuman Camp ridge overlooking sweeping emerald flats",
    },
    "Dong Valley (India's First Sunrise)": {
        "hook": "First golden rays in India striking remote pine valleys beside the Lohit River.",
        "spot": "Dong trek summit deck before 4:30 AM dawn",
    },
    "Laitlum Canyons": {
        "hook": "Floating cloud seas pouring over vertical East Khasi cliff walls at golden hour.",
        "spot": "Rasong ridge grass trail during low-cloud dusk",
    },
    "Wei Sawdong Three-Tier Waterfall": {
        "hook": "Surreal triple-stepped cyan plunge pools tucked deep inside mossy Sohra cliffs.",
        "spot": "Middle bamboo viewpoint facing all three cascades",
    },
    "Shillong Cherry Blossom Festival": {
        "hook": "Bubblegum-pink autumn blossoms framing glowing lakeside concerts in the hills.",
        "spot": "Ward's Lake pink canopy walk & Umiam twilight view",
    },
    "Palolem & Agonda Beaches": {
        "hook": "Pastel wooden beach huts lining calm crescent bays built for golden kayak sunsets.",
        "spot": "Palolem southern rock headland & Butterfly Beach boat",
    },
    "Anjuna & Vagator Cliffs": {
        "hook": "Dramatic red coastal cliffs, sundowner decks, and boho flea-market energy.",
        "spot": "Chapora headland curve & Ozran cliff edge at dusk",
    },
    "Dudhsagar Waterfalls": {
        "hook": "Thundering four-tier white cascade plunging beside the famous railway stone viaduct.",
        "spot": "Lower jungle pool & rail-bridge viewpoint",
    },
    "Fort Kochi & Mattancherry": {
        "hook": "Mustard colonial art cafes, street murals, and cantilevered Chinese fishing nets.",
        "spot": "Jew Town lane & Princess Street sunset fishing nets",
    },
    "Athirappilly Waterfalls": {
        "hook": "Kerala's roaring 80-ft rainforest waterfall framed by misty palm silhouettes.",
        "spot": "Lower river gorge trail looking upward at spray",
    },
    "Vagamon Pine Meadows": {
        "hook": "Velvet green rolling hill domes and foggy red-earth pine alleys straight out of dreams.",
        "spot": "Pine Valley boardwalk & Kurisumala grass ridge",
    },
    "Bekal Fort & Kasaragod Coast": {
        "hook": "Keyhole laterite sea ramparts curving straight into roaring turquoise Arabian surf.",
        "spot": "Circular sea-bastion wall looking south at sunset",
    },
    "Gokarna Beaches": {
        "hook": "Om-shaped rocky cove trails connecting laid-back palm beaches and cliff cafes.",
        "spot": "Om Beach dolphin viewpoint & Kudle ridge trail",
    },
    "Coorg (Kodagu)": {
        "hook": "Mist-wrapped spice estates, red-roofed coffee bungalows, and rain-slicked ridges.",
        "spot": "Mandalpatti jeep crest & Raja's Seat valley sunset",
    },
    "Mysuru Palace": {
        "hook": "Nearly 100,000 golden bulbs illuminating Indo-Saracenic domes every Sunday dusk.",
        "spot": "Jayarama Gate lawn reflection right at 7:00 PM switch-on",
    },
    "Chikmagalur & Mullayanagiri": {
        "hook": "Cloud-swept ridge stairways atop Karnataka's tallest peak above misty coffee hills.",
        "spot": "Mullayanagiri stone crest & Baba Budangiri bends",
    },
    "Ooty (Udhagamandalam) & Coonoor": {
        "hook": "Heritage blue toy train gliding past misty emerald tea slopes and stone viaducts.",
        "spot": "Ketti Valley bend & Dolphin's Nose tea-ridge outlook",
    },
    "Kodaikanal": {
        "hook": "Eucalyptus mists, pine-forest ravines, and dramatic cliff silhouettes over cloud valleys.",
        "spot": "Pillar Rocks mist clearing & Coaker's Walk dawn",
    },
    "Rameswaram & Dhanushkodi": {
        "hook": "Endless narrow road surrounded on both sides by turquoise sea meeting ghostly ruins.",
        "spot": "Arichal Munai tip & Pamban sea-bridge rail span",
    },
    "Mahabalipuram Shore Temple & Monuments": {
        "hook": "Wave-washed 8th-century granite spires glowing tangerine under Bay of Bengal dawns.",
        "spot": "Krishna's Butterball & Shore Temple beach curve",
    },
    "Agatti Island Lagoon": {
        "hook": "Neon-cyan runway strip jutting out over crystal coral sandbars in the Arabian Sea.",
        "spot": "South lagoon jetty at bright midday sun",
    },
    "Bangaram Atoll": {
        "hook": "Uninhabited turquoise sandbar paradise glowing with nocturnal bioluminescent tides.",
        "spot": "Low-tide sandbar spit stretching toward Thinnakara",
    },
    "Neil Island (Shaheed Dweep) Reefs": {
        "hook": "Natural coral rock arch frames and calm glass lagoons made for low-tide portraits.",
        "spot": "Howrah Bridge coral arch & Laxmanpur sunset cove",
    },
    "Diglipur & Ross and Smith Islands": {
        "hook": "Twin emerald islands linked by a pristine white sandbar vanishing at high tide.",
        "spot": "Aerial sandbar spit crossing at low tide",
    },
    "Kumbhalgarh Fort": {
        "hook": "World's second-longest continuous stone wall snaking dramatically across Aravalli crests.",
        "spot": "Badal Mahal top terrace overlooking sunset bastions",
    },
    "Orchha Fort & Cenotaphs": {
        "hook": "Clustered sandstone royal chhatris mirrored perfectly in the calm Betwa River.",
        "spot": "Kanchana Ghat boulder deck facing all 14 spires",
    },
    "Bhedaghat Marble Rocks, Jabalpur": {
        "hook": "Towering 100-ft white marble cliffs rising straight from the emerald Narmada gorge.",
        "spot": "Morning boat glide & Dhuandhar mist deck",
    },
    "Kaas Plateau (Valley of Flowers)": {
        "hook": "Seasonal pastel carpet of 850+ rare wildflowers exploding across Sahyadri meadows.",
        "spot": "Kaas Lake rim boardwalk during Sep–Oct bloom",
    },
    "Ellora Caves": {
        "hook": "Colossal Kailasa Temple carved top-down from a single monolithic volcanic cliff.",
        "spot": "Upper cliff-edge lookout above Cave 16 courtyard",
    },
    "Gateway of India & Marine Drive, Mumbai": {
        "hook": "Queen's Necklace sea promenade twinkling past Art Deco facades and harbor sails.",
        "spot": "Nariman Point seawall tetrapods & Taj dome corner",
    },
    "Darjeeling & Tiger Hill": {
        "hook": "Golden sunrise lighting Kanchenjunga above billowing sea-of-clouds and vintage rails.",
        "spot": "Batasia Loop garden curve & Glenary's balcony",
    },
    "Victoria Memorial & Park Street, Kolkata": {
        "hook": "White Makrana marble dome reflected in tranquil lotus pools beside iconic yellow cabs.",
        "spot": "North gate garden pond at twilight floodlights",
    },
    "Rani ki Vav, Patan": {
        "hook": "Subterranean inverted temple bursting with intricate geometric stepwell carvings.",
        "spot": "Lower central pavilion corridor facing east",
    },
    "Konark Sun Temple": {
        "hook": "Giant stone chariot wheels sculpted in golden khondalite lit by coastal dawn.",
        "spot": "Southern carved chariot wheel bay at sunrise",
    },
    "Humayun's Tomb": {
        "hook": "Flawless Persian charbagh symmetry framing Delhi's rose-sandstone Mughal dome.",
        "spot": "Main reflecting channel archway right before sunset",
    },
    "Hornbill Festival, Kisama": {
        "hook": "Vibrant Naga tribal headgear, log-drum circles, and misty highland amphitheater nights.",
        "spot": "Main Kisama morung arena during morning folk parade",
    },
    # 30 additional high-visual-appeal destinations (total: 120 Insta Trending places)
    "Manali & Solang Valley": {
        "hook": "Pine-lined valley turns, snow-capped Solang paragliders, and cozy river cafes.",
        "spot": "Old Manali footbridge & Solang snow-ridge cable car",
    },
    "Shimla & The Ridge": {
        "hook": "Pastel Himalayan spires, snow-dusted neo-Gothic church, and bustling Mall Road sunsets.",
        "spot": "Christ Church corner facing Scandal Point dusk",
    },
    "Nandi Hills": {
        "hook": "Thick cotton cloud sea rolling straight beneath ancient fortress ridges at dawn.",
        "spot": "Tipu's Drop cliff rail right at sunrise",
    },
    "Jog Falls": {
        "hook": "Towering 253 m segmented plunge cascade roaring through dramatic monsoon mists.",
        "spot": "Raja–Rocket lower viewing deck (Jul–Oct flow)",
    },
    "Murudeshwar & Netrani Island": {
        "hook": "Colossal ocean-facing Shiva statue and turquoise reef dives framed by twin beaches.",
        "spot": "Raja Gopura 18th-floor sea balcony view",
    },
    "Udupi & Malpe St. Mary's Island": {
        "hook": "Rare hexagonal basalt sea columns emerging out of sparkling Arabian Sea waters.",
        "spot": "Northern basalt rock shore on morning ferry",
    },
    "Brihadeeswarar Temple, Thanjavur": {
        "hook": "Thousand-year Chola granite vimana glowing warm amber beneath dramatic monsoon clouds.",
        "spot": "Outer courtyard reflecting corner at golden hour",
    },
    "Kanniyakumari": {
        "hook": "Tri-sea convergence lighting granite island memorials under fiery sunrise & moonrise.",
        "spot": "Sunset View Point & morning Vivekananda Rock ferry",
    },
    "Araku Valley & Borra Caves": {
        "hook": "Vistadome train winding past coffee valleys, limestone stalactites, and misty bridges.",
        "spot": "Galikonda valley overlook & Borra cavern skylights",
    },
    "Papikondalu Godavari Gorge": {
        "hook": "Emerald river curving gracefully through dramatic vertical Eastern Ghats canyon walls.",
        "spot": "Upper cruise deck rounding the narrow gorge bend",
    },
    "Golconda Fort, Hyderabad": {
        "hook": "Sweeping ruined stone stairs and fortress bastions framing fiery Deccan sunsets.",
        "spot": "Bala Hissar hilltop terrace looking east over Hyderabad",
    },
    "Sula Vineyards & Nashik Wine Country": {
        "hook": "Sun-drenched grapevine rows meeting Sahyadri lake sunsets and amphitheater beats.",
        "spot": "Tasting-room terrace overlooking misty hills at dusk",
    },
    "Lonavala & Khandala": {
        "hook": "Monsoon cloud blankets tumbling over dramatic green cliffs and mist-soaked waterfalls.",
        "spot": "Lion's Point valley cliff & Tiger's Leap edge",
    },
    "Mahabaleshwar & Panchgani": {
        "hook": "Red strawberry ridges, tableland vistas, and golden fog valleys across Sahyadris.",
        "spot": "Arthur's Seat precipice & Mapro sunset bend",
    },
    "Matheran Eco Hill Station": {
        "hook": "Car-free red-earth forest trails, vintage heritage views, and misty Echo Point cliffs.",
        "spot": "Panorama Point sunrise over Sahyadri valleys",
    },
    "Qutub Minar": {
        "hook": "Soaring carved red-sandstone minaret surrounded by arched Mughal-era stone ruins.",
        "spot": "Alai Darwaza stone arch framing the full spire",
    },
    "Lotus Temple & Sunder Nursery": {
        "hook": "Sculpted white marble lotus petals reflected in tranquil blue pools amid city gardens.",
        "spot": "Entry bridge reflection & Sunder Nursery heritage lake",
    },
    "Statue of Unity, Ekta Nagar": {
        "hook": "World's tallest bronze statue rising majestically above emerald Narmada valley hills.",
        "spot": "Valley of Flowers foreground trail & dusk laser view",
    },
    "Rann Utsav, Dhordo": {
        "hook": "Vibrant Kutchi mirror-work tents, folk music nights, and moonlit salt desert magic.",
        "spot": "Sunset watchtower above Dhordo craft village",
    },
    "Dev Deepawali, Varanasi": {
        "hook": "Over a million earthen diyas illuminating every ancient step along the Ganga crescent.",
        "spot": "Mid-river boat facing Dashashwamedh & Chet Singh Ghat",
    },
    "Barsana Lathmar Holi": {
        "hook": "Kaleidoscopic clouds of pink & saffron gulal swirling over historic Braj courtyards.",
        "spot": "Radha Rani hilltop temple steps during morning play",
    },
    "Rumi Darwaza & Chota Imambara": {
        "hook": "Iconic 60-ft Awadhi floral gateway glowing warmly over heritage Lucknow avenues.",
        "spot": "Straight boulevard framing Rumi Darwaza at sunrise",
    },
    "Chittorgarh Fort": {
        "hook": "Towering Victory Spire and floating Rani Padmini Palace overlooking vast Mewar plains.",
        "spot": "Vijay Stambh walkway & Gaumukh reservoir steps",
    },
    "Pushkar Camel Fair": {
        "hook": "Hot-air balloons drifting past thousands of decorated camels and golden desert ghats.",
        "spot": "Savithri Hill dawn overlook & fairground dunes",
    },
    "Sandakphu Trek": {
        "hook": "Four of the world's five tallest peaks — Everest to Kanchenjunga — in one sunrise arc.",
        "spot": "Sleeping Buddha crest right at 5:30 AM first light",
    },
    "Durga Puja, Kolkata": {
        "hook": "Art-installation pandals glowing across heritage boulevards with rhythmic dhak drums.",
        "spot": "Kumartuli artisan studios & North Kolkata rajbari",
    },
    "Patratu Valley & Dam": {
        "hook": "Serpentine hill highway descending toward sparkling turquoise reservoir bends.",
        "spot": "Upper hairpin curve deck overlooking the valley",
    },
    "Rajgir Glass Bridge & Vulture Peak": {
        "hook": "Transparent cliffside skywalk suspended over emerald forest hills and ancient ruins.",
        "spot": "Morning glass-bridge deck & Vishwa Shanti Stupa",
    },
    "Tirathgarh Waterfalls": {
        "hook": "Milky multi-stepped white curtains cascading across lush Bastar canyon greenery.",
        "spot": "Lower stone staircase pool deck after monsoon",
    },
    "Gangtok & Rumtek Monastery": {
        "hook": "Colorful prayer flags, crimson monastic roofs, and cable-car sweeps over Kanchenjunga.",
        "spot": "MG Marg twilight promenade & Rumtek golden courtyard",
    },
}

# Short best-time-of-day & least-crowded-time guidance (bespoke overrides + category defaults)
BESPOKE_TIMINGS: dict[str, tuple[str, str]] = {
    "Taj Mahal": ("6:00–8:30 AM (soft dawn light; closed Fridays)", "6:00–7:30 AM, Tue–Thu"),
    "Varanasi Ghats": ("5:30–7:30 AM sunrise boat & 6:30 PM aarti", "5:30–7:00 AM at Assi or Darbhanga Ghat"),
    "Hawa Mahal & Pink City, Jaipur": ("7:30–9:30 AM (east sun hits the pink facade)", "7:30–9:00 AM on weekdays"),
    "Amber Fort, Jaipur": ("8:00–10:00 AM before midday heat", "8:00–9:15 AM, Tue–Thu"),
    "Golden Temple (Sri Harmandir Sahib)": ("4:30–6:30 AM & 7:00–9:00 PM blue-hour glow", "4:00–5:30 AM or post 9:30 PM weekdays"),
    "Pangong Tso": ("7:00–10:30 AM (calm mirror water & crisp blue)", "6:30–8:30 AM away from main Spangmik sign"),
    "Udaipur Lake Pichola & City Palace": ("4:30–6:45 PM sunset boat & golden facade", "9:30–11:00 AM or late weekday afternoons"),
    "Red Fort (Lal Qila)": ("9:30–11:30 AM (cooler courtyards; closed Mondays)", "9:30–10:30 AM, Tue–Thu"),
    "Lotus Temple & Sunder Nursery": ("8:00–10:30 AM or 4:30–6:00 PM (closed Mondays)", "8:30–10:00 AM weekdays"),
    "Akshardham Temple, Delhi": ("4:00–7:30 PM (architecture glow & water show)", "10:00 AM–12:30 PM weekdays"),
    "Meenakshi Amman Temple, Madurai": ("6:00–8:30 AM or 5:30–8:00 PM lit gopurams", "6:00–7:30 AM midweek"),
    "Charminar & Laad Bazaar": ("4:30–7:30 PM for lit arches & street food", "7:00–9:00 AM before bazaar traffic"),
    "Dawki & Umngot River": ("10:30 AM–1:30 PM (sun overhead shows glass water)", "8:00–10:00 AM upstream at Shnongpdeng"),
    "Cherrapunji (Sohra) & Nohkalikai Falls": ("7:30–10:30 AM before valley fog rolls in", "7:00–9:00 AM on non-holiday mornings"),
    "Krang Suri Falls, Jaintia Hills": ("9:00 AM–12:00 PM for sunlit turquoise pool", "8:30–10:00 AM on weekdays"),
    "Double Decker Living Root Bridge, Nongriat": ("Start trek by 7:00 AM to beat heat & return early", "7:30–9:30 AM at the pool deck"),
    "Hampi Group of Monuments": ("6:00–9:30 AM & 4:30–6:30 PM golden boulders", "6:00–8:00 AM around Vittala Temple"),
    "Radhanagar Beach, Havelock (Swaraj Dweep)": ("3:30–6:00 PM for calm swims & sunset", "7:00–9:30 AM or far north cove"),
    "Varkala Cliff & Beach": ("6:30–9:00 AM & 4:30–6:30 PM sunset cliff walk", "7:00–10:00 AM midweek"),
    "Munnar Tea Hills": ("6:00–9:30 AM for misty ridges & viewpoints", "6:30–8:30 AM Tue–Thu"),
    "Alleppey (Alappuzha) Backwaters": ("7:00–10:30 AM & 4:00–6:30 PM calm light", "7:00–9:30 AM on non-weekend cruises"),
    "Jaisalmer Golden Fort & Sam Dunes": ("7:30–10:00 AM fort lanes & 4:30–6:30 PM dunes", "7:30–9:00 AM inside fort alleys"),
    "Mehrangarh Fort, Jodhpur": ("9:00–11:30 AM or 4:00–5:30 PM blue-city glow", "9:00–10:00 AM weekdays"),
    "Rann of Kutch (White Desert)": ("6:00–8:00 AM & 4:30–7:00 PM sunset/moonrise", "6:30–8:30 AM before tour buses"),
    "Fontainhas Latin Quarter, Panaji": ("7:30–10:00 AM or 4:30–6:30 PM golden walls", "7:30–9:00 AM weekdays"),
    "White Town & Promenade Beach": ("6:00–9:00 AM sea breeze & 4:30–7:00 PM car-free", "6:30–8:30 AM weekdays"),
    "Chand Baori Stepwell, Abhaneri": ("8:00–10:30 AM for dramatic stepwell shadows", "8:00–9:30 AM weekdays"),
    "Spiti Valley (Kaza & Key Monastery)": ("7:00–11:00 AM crisp skies before afternoon winds", "6:30–9:00 AM at Key Monastery"),
    "Bir Billing": ("9:00–11:30 AM & 3:30–5:30 PM sunset flights", "8:30–10:30 AM midweek"),
    "Tirthan Valley & Jibhi": ("7:30–11:00 AM & 3:30–5:30 PM forest trails", "7:00–9:30 AM midweek"),
    "Hill Top Goa (Vagator)": ("4:30–10:00 PM (iconic Sunday sessions)", "4:00–6:00 PM early entry"),
    "Shiva Valley (Anjuna)": ("4:30–8:30 PM sunset shack vibes", "12:00–4:00 PM before sunset sets"),
}

CATEGORY_DEFAULT_TIMINGS: dict[str, tuple[str, str]] = {
    "nature": ("7:00–10:30 AM & 4:00–6:00 PM", "7:00–9:00 AM on weekdays"),
    "beaches": ("7:00–9:30 AM & 4:00–6:30 PM sunset", "6:30–9:00 AM midweek"),
    "mountains": ("6:30–10:30 AM clear views before mist", "6:30–9:00 AM midweek"),
    "deserts": ("6:30–9:30 AM & 4:30–6:45 PM golden dusk", "6:30–8:30 AM before camp safaris"),
    "wildlife": ("5:30–9:30 AM morning safari & 3:00–6:00 PM", "Tue–Thu morning buffer/core slots"),
    "heritage and monuments": ("8:00–10:30 AM or 3:30–5:30 PM", "8:00–9:30 AM, Tue–Thu"),
    "religious": ("6:00–8:30 AM or evening aarti", "6:00–7:30 AM on non-festival weekdays"),
    "adventure": ("6:30–11:00 AM crisp weather & winds", "7:00–9:00 AM midweek slots"),
    "offbeat": ("7:30–11:00 AM & 3:30–5:30 PM", "Mornings Tue–Thu (rarely crowded)"),
    "festivals": ("Early morning rituals or 5:30–9:30 PM", "First day mornings before weekend surge"),
    "restaurants": ("12:30–1:30 PM lunch or 7:00–8:15 PM dinner", "3:00–6:00 PM or 12:00 PM early seating"),
    "hotels": ("Check-in 2:00–4:00 PM; quiet pool 7:00–9:30 AM", "Sun–Wed stays for calmest lounges"),
    "pubs": ("6:30–9:30 PM sunset & happy-hour vibes", "5:30–7:30 PM Mon–Thu"),
    "clubs": ("10:30 PM–1:30 AM peak DJ energy", "9:00–10:30 PM or Thu/Sun nights"),
}

HUB_CITY_EXACT_MAP: dict[str, str] = {
    "Lotus Temple & Sunder Nursery": "New Delhi",
    "Akshardham Temple, Delhi": "New Delhi",
    "Red Fort (Lal Qila)": "New Delhi",
    "Surajkund Crafts Mela (Delhi NCR": "Delhi NCR",
    "Kashi Vishwanath Corridor": "Varanasi",
    "Dev Deepawali, Varanasi": "Varanasi",
    "Varanasi Ghats": "Varanasi",
    "Taj Mahal": "Agra",
    "Taj Mahotsav, Agra": "Agra",
    "Agra Fort": "Agra",
    "Akbar's Tomb, Sikandra": "Agra",
    "Itimad-ud-Daulah Tomb": "Agra",
    "Fatehpur Sikri": "Fatehpur Sikri",
    "Bara Imambara, Lucknow": "Lucknow",
    "Rumi Darwaza & Chota Imambara": "Lucknow",
    "Lucknow Residency": "Lucknow",
    "Ram Janmabhoomi Temple, Ayodhya": "Ayodhya",
    "Prayagraj Triveni Sangam": "Prayagraj",
    "Sarnath Archaeological Site": "Varanasi",
    "Mathura & Vrindavan": "Mathura",
    "Barsana Lathmar Holi": "Mathura",
    "Kushinagar Mahaparinirvana Templ": "Kushinagar",
    "Chitrakoot Ghats": "Chitrakoot",
    "Shravasti (Sahet-Mahet)": "Shravasti",
    "Chunar Fort": "Chunar",
    "Jhansi Fort & Orchha Border": "Jhansi",
    "Haridwar (Har Ki Pauri)": "Haridwar",
    "International Yoga Festival, Ris": "Rishikesh",
    "Mahakaleshwar Temple, Ujjain": "Ujjain",
    "Bhedaghat Marble Rocks, Jabalpur": "Jabalpur",
    "Bastar Dussehra, Jagdalpur": "Jagdalpur",
    "Chitrakote Waterfalls, Bastar": "Jagdalpur",
    "Nainital Lake District": "Nainital",
    "Bhimtal & Naukuchiatal": "Bhimtal",
    "Almora & Kasar Devi": "Almora",
    "Sattal & Pangot Birding": "Nainital",
    "Chopta & Tungnath": "Chopta",
    "Auli Ski Resort": "Auli",
    "Khajuraho Group of Monuments": "Khajuraho",
    "Khajuraho Dance Festival": "Khajuraho",
    "Mandu Heritage Plateau": "Mandu",
    "Orchha Fort & Cenotaphs": "Orchha",
    "Pachmarhi Hill Station": "Pachmarhi",
    "Omkareshwar Island Temple": "Omkareshwar",
    "Sanchi Stupa": "Sanchi",
    "Gwalior Fort": "Gwalior",
    "Kedarnath Temple": "Kedarnath",
    "Badrinath Temple": "Badrinath",
    "Mainpat Plateau": "Mainpat",
    "Sirpur Archaeological Site": "Sirpur",
    "Chitkul & Sangla Valley": "Sangla Valley",
    "Jim Corbett National Park": "Ramnagar",
    "Ranthambore National Park": "Sawai Madhopur",
    "Bandhavgarh National Park": "Umaria",
    "Kanha National Park": "Mandla",
    "Pench Tiger Reserve (MP Side)": "Seoni",
    "Satpura National Park": "Pachmarhi",
    "Rajaji National Park": "Haridwar",
    "Pilibhit Tiger Reserve": "Pilibhit",
    "Binsar Wildlife Sanctuary": "Almora",
    "Valley of Flowers National Park": "Chamoli",
    "Bhimbetka Rock Shelters": "Bhopal",
}


def normalize_hub_city(hub: str, state: str) -> str:
    """Turn landmark-derived OSM hub labels into clean city/region names for venue descriptions."""
    raw = str(hub or "").strip()
    if not raw or raw.lower() == "nan":
        return state
    if raw in HUB_CITY_EXACT_MAP:
        return HUB_CITY_EXACT_MAP[raw]
    if any(tok in raw for tok in ("&", "National Park", "Tiger Reserve", "Sanctuary", "Temple", "Fort", "Ghats", "Mahotsav", "Festival", "Caves", "Falls")):
        return state
    return raw


def get_timing_note(name: str, category: str) -> tuple[str, str]:
    if name in BESPOKE_TIMINGS:
        return BESPOKE_TIMINGS[name]
    return CATEGORY_DEFAULT_TIMINGS.get(category, ("8:00–11:00 AM & 4:00–6:00 PM", "Weekday mornings"))

# Regional IMD climate baseline seasonality multipliers (index 0=Jan .. 11=Dec)
# Used ONLY for 'estimated' monthly footfall curves alongside state MoT baseline.
REGIONAL_SEASONALITY: dict[str, list[float]] = {
    "himalaya_summer": [0.45, 0.50, 0.70, 0.90, 1.00, 0.98, 0.65, 0.60, 0.75, 0.92, 0.72, 0.68],
    "himalaya_snow":   [0.85, 0.90, 0.80, 0.70, 0.95, 1.00, 0.75, 0.65, 0.70, 0.82, 0.60, 0.95],
    "high_altitude_desert": [0.20, 0.25, 0.30, 0.45, 0.80, 1.00, 1.00, 0.98, 0.88, 0.60, 0.28, 0.22],
    "north_plains":    [0.95, 1.00, 0.88, 0.58, 0.42, 0.45, 0.55, 0.58, 0.65, 0.88, 0.98, 1.00],
    "desert_west":     [0.98, 1.00, 0.78, 0.42, 0.28, 0.30, 0.40, 0.45, 0.58, 0.85, 0.98, 1.00],
    "west_coast":      [0.98, 0.95, 0.78, 0.58, 0.48, 0.40, 0.35, 0.38, 0.52, 0.82, 0.96, 1.00],
    "deccan_south":    [0.95, 0.92, 0.75, 0.60, 0.55, 0.52, 0.56, 0.60, 0.68, 0.86, 0.94, 1.00],
    "east_northeast":  [0.92, 0.90, 0.82, 0.78, 0.65, 0.50, 0.45, 0.48, 0.62, 0.88, 0.96, 0.98],
    "islands":         [1.00, 0.98, 0.86, 0.68, 0.45, 0.30, 0.28, 0.30, 0.38, 0.68, 0.92, 1.00],
    "metro_year_round": [0.92, 0.90, 0.82, 0.70, 0.65, 0.62, 0.65, 0.68, 0.72, 0.88, 0.94, 1.00],
}

# Category-level age-group profile priors (18-25, 26-35, 36-50, 51+, families)
# Triangulated with MoT official 2024 FTA age distribution (where 35-54 is largest ~41%,
# 0-14 family ~11%, 55+ ~24%, 15-34 ~24%). Explicitly marked 'estimated'.
CATEGORY_AGE_PROFILES: dict[str, tuple[float, float, float, float, float]] = {
    "nature":                 (16.0, 25.0, 21.0, 14.0, 24.0),
    "beaches":                (26.0, 31.0, 16.0, 9.0, 18.0),
    "mountains":              (22.0, 29.0, 18.0, 10.0, 21.0),
    "deserts":                (19.0, 26.0, 21.0, 14.0, 20.0),
    "wildlife":               (13.0, 23.0, 24.0, 15.0, 25.0),
    "heritage and monuments": (13.0, 21.0, 23.0, 19.0, 24.0),
    "religious":              (9.0, 15.0, 22.0, 27.0, 27.0),
    "adventure":              (34.0, 34.0, 16.0, 5.0, 11.0),
    "offbeat":                (24.0, 35.0, 20.0, 10.0, 11.0),
    "festivals":              (24.0, 27.0, 19.0, 10.0, 20.0),
    "restaurants":            (20.0, 30.0, 22.0, 10.0, 18.0),
    "hotels":                 (14.0, 24.0, 24.0, 15.0, 23.0),
    "pubs":                   (34.0, 42.0, 16.0, 4.0, 4.0),
    "clubs":                  (42.0, 40.0, 12.0, 3.0, 3.0),
}

# Explicit mapping from curated `asi_match` keys to exact row `sno` in official_asi_monuments.csv
ASI_MATCH_TO_SNO: dict[str, int] = {
    "Taj Mahal": 1,
    "Agra Fort": 2,
    "Fatehpur Sikri": 3,
    "Akbar's Tomb": 4,
    "Itimad-ud-Daulah": 6,
    "Mehtab Bagh": 8,
    "Sahet Mahet": 10,
    "Residency": 11,
    "Kalinjar Fort": 14,
    "Jhansi Fort": 16,
    "Sarnath": 20,
    "Bekal Fort": 23,
    "Mattancherry": 24,
    "Shore Temple": 27,
    "Gingee Fort": 28,
    "Vellore Fort": 36,
    "Mandu": 41,
    "Sanchi": 43,
    "Gwalior Fort": 44,
    "Khajuraho": 50,
    "Badami": 53,
    "Gol Gumbaz": 55,
    "Hampi": 58,
    "Daria Daulat": 60,
    "Hazarduari": 65,
    "Bishnupur": 66,
    "Champaner": 71,
    "Sun Temple, Modhera": 72,
    "Rani ki Vav": 73,
    "Konark": 75,
    "Udaigiri": 76,
    "Rajarani Temple": 77,
    "Ajanta Caves": 80,
    "Ellora Caves": 81,
    "Bibi Ka Maqbara": 82,
    "Daulatabad Fort": 83,
    "Elephanta": 86,
    "Shaniwarwada": 88,
    "Karla": 91,
    "Raigad": 93,
    "Lohagad": 98,
    "Sheikh Chilli": 102,
    "Tughlaqabad": 105,
    "Red Fort": 106,
    "Humayun's Tomb": 107,
    "Qutub Minar": 108,
    "Hauz Khas": 109,
    "Jantar Mantar": 110,
    "Safdarjung Tomb": 111,
    "Purana Qila": 113,
    "Rang Ghar": 116,
    "Fort Aguada": 119,
    "Charminar": 120,
    "Golkonda Fort": 121,
    "Warangal Fort": 122,
    "Bhangarh": 123,
    "Abhaneri": 124,
    "Chittorgarh Fort": 126,
    "Kumbhalgarh": 127,
    "Leh Palace": 129,
    "Nalanda": 132,
    "Vikramshila": 133,
    "Sher Shah Suri": 134,
    "Laxman Temple": 135,
    "Kangra Fort": 136,
    "Masroor": 137,
    "Nagarjunakonda": 143,
}

# Verified non-ASI state/tier mappings for OSM hubs
HUB_CITY_TIER = {
    "New Delhi": "tier_1_metro",
    "Mumbai": "tier_1_metro",
    "Pune": "tier_1_metro",
    "Bengaluru": "tier_1_metro",
    "Chennai": "tier_1_metro",
    "Hyderabad": "tier_1_metro",
    "Kolkata": "tier_1_metro",
    "Ahmedabad": "tier_1_metro",
    "Gurugram": "tier_1_metro",
    "Sri Vijaya Puram": "remote_island_himalayan",
    "Leh": "remote_island_himalayan",
    "Daman": "tier_3_town",
    "Ranchi": "tier_3_town",
    "Raipur": "tier_3_town",
}


def slugify(text: str, suffix: str = "") -> str:
    base = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:48]
    if suffix:
        return f"{base}-{suffix}"
    return base


def state_code(state: str) -> str:
    codes = {
        "Andaman & Nicobar Islands": "an", "Andhra Pradesh": "ap", "Arunachal Pradesh": "ar",
        "Assam": "as", "Bihar": "br", "Chandigarh": "ch", "Chhattisgarh": "cg",
        "Dadra & Nagar Haveli and Daman & Diu": "dn", "Delhi": "dl", "Goa": "ga",
        "Gujarat": "gj", "Haryana": "hr", "Himachal Pradesh": "hp", "Jammu & Kashmir": "jk",
        "Jharkhand": "jh", "Karnataka": "ka", "Kerala": "kl", "Ladakh": "la",
        "Lakshadweep": "ld", "Madhya Pradesh": "mp", "Maharashtra": "mh", "Manipur": "mn",
        "Meghalaya": "ml", "Mizoram": "mz", "Nagaland": "nl", "Odisha": "od",
        "Puducherry": "py", "Punjab": "pb", "Rajasthan": "rj", "Sikkim": "sk",
        "Tamil Nadu": "tn", "Telangana": "ts", "Tripura": "tr", "Uttar Pradesh": "up",
        "Uttarakhand": "uk", "West Bengal": "wb",
    }
    return codes.get(state, "in")


def pick_seasonality_curve(state: str, category: str, weather: str, best_months: list[str]) -> list[float]:
    if category == "festivals" and len(best_months) <= 2:
        curve = [0.30] * 12
        for m in best_months:
            idx = MONTH_INDEX[m]
            curve[idx] = 1.00
            curve[(idx - 1) % 12] = max(curve[(idx - 1) % 12], 0.55)
            curve[(idx + 1) % 12] = max(curve[(idx + 1) % 12], 0.45)
        return curve

    if state == "Ladakh":
        return REGIONAL_SEASONALITY["high_altitude_desert"]
    if state in {"Andaman & Nicobar Islands", "Lakshadweep"}:
        return REGIONAL_SEASONALITY["islands"]
    if state in {"Himachal Pradesh", "Uttarakhand", "Jammu & Kashmir", "Sikkim", "Arunachal Pradesh"}:
        if weather == "Snowy":
            return REGIONAL_SEASONALITY["himalaya_snow"]
        return REGIONAL_SEASONALITY["himalaya_summer"]
    if state in {"Rajasthan", "Gujarat"}:
        return REGIONAL_SEASONALITY["desert_west"]
    if state in {"Goa", "Kerala"} or category == "beaches":
        return REGIONAL_SEASONALITY["west_coast"]
    if state in {"Delhi", "Maharashtra"} and category in {"restaurants", "hotels", "pubs", "clubs"}:
        return REGIONAL_SEASONALITY["metro_year_round"]
    if state in {"Uttar Pradesh", "Bihar", "Punjab", "Chandigarh", "Haryana", "Madhya Pradesh", "Delhi"}:
        return REGIONAL_SEASONALITY["north_plains"]
    if state in {"Assam", "Meghalaya", "Nagaland", "Manipur", "Mizoram", "Tripura", "West Bengal", "Odisha", "Jharkhand", "Chhattisgarh"}:
        return REGIONAL_SEASONALITY["east_northeast"]
    return REGIONAL_SEASONALITY["deccan_south"]


def visitors_to_peak_level(annual_visitors: int) -> int:
    if annual_visitors >= 1_500_000:
        return 5
    if annual_visitors >= 500_000:
        return 4
    if annual_visitors >= 150_000:
        return 3
    if annual_visitors >= 40_000:
        return 2
    return 1


def compute_monthly_footfall(
    popularity: int,
    curve: list[float],
    best_months: list[str],
    peak_months: list[str],
) -> list[int]:
    levels: list[int] = []
    peak_set = set(peak_months)
    best_set = set(best_months)
    for i, m in enumerate(MONTHS):
        mult = curve[i]
        if m in peak_set:
            mult = max(mult, 1.0)
        elif m in best_set:
            mult = max(mult, 0.80)
        else:
            mult = min(mult, 0.72)
        val = int(round(max(1.0, min(5.0, popularity * mult))))
        # Never push low-popularity offbeat spots to 5 unless festival peak
        if popularity <= 2 and m not in peak_set:
            val = min(val, 2)
        levels.append(max(1, min(5, val)))
    return levels


def footfall_to_crowd_label(monthly_levels: list[int]) -> str:
    peak = max(monthly_levels)
    avg = sum(monthly_levels) / len(monthly_levels)
    if peak >= 5 and avg >= 3.3:
        return "Very High"
    if peak >= 4 and avg >= 2.6:
        return "High"
    if avg >= 1.9 or peak >= 3:
        return "Moderate"
    return "Low"


def derive_age_shares(category: str, tags: list[str], fta_baseline: dict[str, float]) -> tuple[float, float, float, float, float]:
    base = list(CATEGORY_AGE_PROFILES.get(category, CATEGORY_AGE_PROFILES["nature"]))
    tag_set = set(tags)
    if "party" in tag_set or "nightlife" in tag_set:
        base[0] += 8; base[1] += 6; base[3] -= 4; base[4] -= 10
    if "spiritual" in tag_set or "pilgrimage" in tag_set:
        base[0] -= 4; base[3] += 8; base[4] += 6
    if "family" in tag_set:
        base[4] += 6; base[0] -= 2
    if "solo" in tag_set or "offbeat" in tag_set:
        base[0] += 3; base[1] += 4; base[4] -= 5
    if "luxury" in tag_set:
        base[2] += 6; base[3] += 4; base[0] -= 6
    if "adventure" in tag_set or "trekking" in tag_set:
        base[0] += 6; base[1] += 5; base[3] -= 5; base[4] -= 6

    # Gentle triangulation blend (15%) with official MoT 2024 national FTA age distribution
    # National proxy buckets: 18-25 (~10%), 26-35 (~17%), 36-50 (~28%), 51+ (~24%), families (~21% incl. 0-14)
    nat_vec = [
        fta_baseline.get("18_25", 10.0),
        fta_baseline.get("26_35", 17.0),
        fta_baseline.get("36_50", 28.0),
        fta_baseline.get("51_plus", 24.0),
        fta_baseline.get("families", 21.0),
    ]
    blended = [max(2.0, 0.85 * b + 0.15 * n) for b, n in zip(base, nat_vec)]
    total = sum(blended)
    pcts = [round(v * 100.0 / total, 1) for v in blended]
    # Exact sum correction on largest bucket
    diff = round(100.0 - sum(pcts), 1)
    max_i = pcts.index(max(pcts))
    pcts[max_i] = round(pcts[max_i] + diff, 1)
    return tuple(pcts)  # type: ignore[return-value]


def compute_daily_costs(city_tier: str, cfg: dict[str, Any], is_asi_ticketed: bool = False) -> dict[str, int]:
    mult = float(cfg["city_tier_multipliers"].get(city_tier, 1.0))
    asi_fee = int(cfg["asi_official_entry_fees_inr"]["other_ticketed_indian"]) if is_asi_ticketed else 0
    out: dict[str, int] = {}
    key_map = {
        "Budget": "cost_budget",
        "Mid-range": "cost_mid_range",
        "Premium": "cost_premium",
        "Luxury": "cost_luxury",
    }
    for lvl, col in key_map.items():
        spec = cfg["luxury_levels"][lvl]
        room_mid = (spec["stay_per_room_night"]["min"] + spec["stay_per_room_night"]["max"]) / 2.0
        stay_pp = room_mid / float(spec.get("room_sharing_divisor", 2))
        food_pp = (spec["food_per_person_day"]["min"] + spec["food_per_person_day"]["max"]) / 2.0
        local_pp = ((spec["local_travel_per_day"]["min"] + spec["local_travel_per_day"]["max"]) / 2.0) / 2.0
        act_pp = (spec["activities_per_person_day"]["min"] + spec["activities_per_person_day"]["max"]) / 2.0
        daily = (stay_pp + food_pp + local_pp + act_pp) * mult + asi_fee
        out[col] = int(round(daily / 50.0) * 50)
    return out


def compute_venue_tags(category: str, cuisine_or_type: str, state: str, city_tier: str) -> list[str]:
    base_tags = {
        "restaurants": ["food", "family", "couple", "friends", "solo", "easy_access"],
        "hotels": ["relaxation", "family", "couple", "easy_access"],
        "pubs": ["party", "nightlife", "friends", "food", "easy_access"],
        "clubs": ["party", "nightlife", "friends", "crowded", "music", "easy_access"],
    }[category]
    tags = list(base_tags)
    low = (cuisine_or_type or "").lower()
    if any(k in low for k in ["vegetarian", "vegan", "indian", "south_indian", "regional", "cafe"]):
        tags.append("calm")
    if "resort" in low:
        tags.extend(["luxury", "calm"])
    if state == "Goa":
        tags.append("beach")
    if state in {"Himachal Pradesh", "Uttarakhand", "Sikkim", "Meghalaya", "Jammu & Kashmir", "Ladakh"}:
        tags.append("mountain")
    if city_tier == "tier_1_metro" and category in {"pubs", "clubs"}:
        tags.append("crowded")
    return sorted(set(tags))


def _allocate_monthly_visitors(annual_total: int, curve: list[float]) -> list[int]:
    """Split an annual visitor count across 12 months proportional to seasonality weights."""
    weights = [max(0.05, float(w)) for w in curve]
    w_sum = sum(weights)
    raw = [annual_total * w / w_sum for w in weights]
    counts = [max(1, int(round(x))) for x in raw]
    # Exact integer sum reconciliation on peak month
    diff = int(annual_total) - sum(counts)
    peak_i = counts.index(max(counts))
    counts[peak_i] = max(1, counts[peak_i] + diff)
    return counts


def _estimate_destination_annual_visitors(
    popularity: int,
    state_total_visits: int,
    state_weight_sum: float,
) -> int:
    """Transparently allocate a State/UT's MoT 2025 total visits scaled by destination tier."""
    tier_weights = {5: 10.0, 4: 4.0, 3: 1.5, 2: 0.5, 1: 0.15}
    tier_bounds = {
        5: (1_200_000, 8_000_000),
        4: (450_000, 2_000_000),
        3: (150_000, 650_000),
        2: (45_000, 180_000),
        1: (12_000, 60_000),
    }
    w = tier_weights.get(popularity, 1.5)
    # Approximate share assuming flagship curated sites attract ~15% of state's total visits
    share_est = state_total_visits * 0.15 * (w / max(1.0, state_weight_sum))
    lo, hi = tier_bounds.get(popularity, (150_000, 650_000))
    clamped = max(lo, min(hi, share_est))
    return int(round(clamped / 1000.0) * 1000)


def _estimate_venue_annual_visitors(category: str, city_tier: str, rating_score: float) -> int:
    base_by_cat = {
        "restaurants": 65_000,
        "hotels": 42_000,
        "pubs": 55_000,
        "clubs": 68_000,
    }
    tier_mult = {
        "tier_1_metro": 1.35,
        "tier_2_tourist_hub": 1.0,
        "tier_3_town": 0.65,
        "remote_island_himalayan": 0.55,
    }
    rating_mult = 0.85 + max(0.0, (rating_score - 3.5)) * 0.25
    val = base_by_cat.get(category, 45_000) * tier_mult.get(city_tier, 1.0) * rating_mult
    return int(max(25_000, min(120_000, round(val / 1000.0) * 1000)))


def main() -> None:
    cfg = yaml.safe_load(CONFIG_PATH.read_text(encoding="utf-8"))
    states_df = pd.read_csv(DATA_DIR / "official_state_tourism_2025.csv")
    asi_df = pd.read_csv(DATA_DIR / "official_asi_monuments.csv")
    age_df = pd.read_csv(DATA_DIR / "official_age_baseline.csv")
    osm_df = pd.read_csv(DATA_DIR / "osm_pois.csv")

    valid_states = set(states_df["state"].tolist())
    asi_by_sno = {int(r["sno"]): r for _, r in asi_df.iterrows()}
    state_dtv_map = {r["state"]: int(r["dtv_2025"]) for _, r in states_df.iterrows()}
    state_total_map = {r["state"]: int(r["dtv_2025"]) + int(r["ftv_2025"]) for _, r in states_df.iterrows()}
    state_max_log = max(math.log10(max(1, v)) for v in state_dtv_map.values())

    # Pre-compute state popularity weight sums for non-official destination visitor allocation
    tier_weights = {5: 10.0, 4: 4.0, 3: 1.5, 2: 0.5, 1: 0.15}
    curated = DESTINATIONS_PART1 + DESTINATIONS_PART2 + DESTINATIONS_PART3 + DESTINATIONS_PART4
    state_weight_sums: dict[str, float] = {}
    for item in curated:
        st = item["state"].strip()
        pop = int(item.get("popularity", 3))
        state_weight_sums[st] = state_weight_sums.get(st, 0.0) + tier_weights.get(pop, 1.5)

    # Official 2024 national FTA age breakdown mapped into our 5 proxy bands for transparent triangulation
    latest_age = age_df.sort_values("year").iloc[-1]
    fta_proxy_2024 = {
        "18_25": round(float(latest_age["age_15_24_pct"]) * 1.15, 1),
        "26_35": round(float(latest_age["age_25_34_pct"]), 1),
        "36_50": round(float(latest_age["age_35_44_pct"]) + float(latest_age["age_45_54_pct"]) * 0.45, 1),
        "51_plus": round(float(latest_age["age_45_54_pct"]) * 0.55 + float(latest_age["age_55_64_pct"]) + float(latest_age["age_65_plus_pct"]), 1),
        "families": round(float(latest_age["age_0_14_pct"]) * 1.9, 1),
    }

    rows: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    seen_names_state: set[tuple[str, str]] = set()

    # ─────────── POOL A: Curated Travel Destinations (~391 -> deduped) ───────────
    asi_linked_count = 0
    official_footfall_count = 0

    for item in curated:
        name = item["name"].strip()
        state = item["state"].strip()
        if state not in valid_states:
            raise ValueError(f"Unknown State/UT '{state}' on '{name}'")
        ns_key = (name.lower(), state.lower())
        if ns_key in seen_names_state:
            continue
        seen_names_state.add(ns_key)

        uid = slugify(name, state_code(state))
        if uid in seen_ids:
            uid = f"{uid}-{len(seen_ids)}"
        seen_ids.add(uid)

        cat = item["category"]
        city_tier = item["city_tier"]
        weather = item["weather"]
        best_months = item["best_months"]
        peak_months = item.get("peak_months", best_months[:3])
        tags = sorted(set(item["tags"]))

        # Footfall provenance: official ASI / shrine board vs estimated MoT triangulation
        footfall_status = "estimated"
        annual_official: int | str = ""
        is_asi_ticketed = False
        popularity = int(item.get("popularity", 3))

        asi_key = item.get("asi_match")
        if asi_key and asi_key in ASI_MATCH_TO_SNO:
            sno = ASI_MATCH_TO_SNO[asi_key]
            asi_row = asi_by_sno.get(sno)
            if asi_row is not None and int(asi_row["total_2024_25"]) > 0:
                is_asi_ticketed = True
                tot = int(asi_row["total_2024_25"])
                dom = int(asi_row["domestic_2024_25"])
                forn = int(asi_row["foreign_2024_25"])
                annual_official = tot
                popularity = visitors_to_peak_level(tot)
                footfall_status = "official"
                footfall_source = (
                    f"ASI Ticketed Monument Visitors FY 2024-25 ({dom:,} domestic + {forn:,} foreign = {tot:,}; "
                    f"MoT Data Compendium 2025, Table 4.2.3)"
                )
                asi_linked_count += 1
                official_footfall_count += 1
            else:
                footfall_source = (
                    f"Estimated: MoT ITS 2026 {state} state baseline + IMD seasonality "
                    f"(ASI Table 4.2.3 lists monument without separate 2024-25 count)"
                )
        elif item.get("official_visitors"):
            tot = int(item["official_visitors"])
            annual_official = tot
            popularity = visitors_to_peak_level(tot)
            footfall_status = "official"
            footfall_source = item["official_source"]
            official_footfall_count += 1
        else:
            st_dtv = state_dtv_map[state]
            st_log_ratio = math.log10(max(1, st_dtv)) / state_max_log
            # Mild adjustment keeps high-volume states slightly higher while preserving iconic smaller-state hubs like Goa/Ladakh
            popularity = max(1, min(5, int(round(0.85 * popularity + 0.15 * (st_log_ratio * 5.0)))))
            footfall_source = (
                f"Estimated: triangulated from MoT ITS 2026 {state} DTV baseline ({st_dtv:,} visits in 2025), "
                f"regional IMD climate curve & destination tier"
            )

        curve = pick_seasonality_curve(state, cat, weather, best_months)
        monthly = compute_monthly_footfall(popularity, curve, best_months, peak_months)
        crowd_label = footfall_to_crowd_label(monthly)
        ages = derive_age_shares(cat, tags, fta_proxy_2024)
        costs = compute_daily_costs(city_tier, cfg, is_asi_ticketed=is_asi_ticketed)

        if annual_official != "":
            annual_visitors_est = int(annual_official)
        else:
            annual_visitors_est = _estimate_destination_annual_visitors(
                popularity, state_total_map[state], state_weight_sums.get(state, 1.0)
            )
        monthly_visitors = _allocate_monthly_visitors(annual_visitors_est, curve)

        # Landmark review/rating score: verified public Google Maps rating where available, else transparent appeal baseline
        lm_rating = LANDMARK_RATINGS.get(name)
        if lm_rating is not None:
            rating_score = float(lm_rating["rating_score"])
            review_count = int(lm_rating["review_count"])
            rating_status = "triangulated"
            rating_source = str(lm_rating["rating_source"])
        else:
            rating_score = round(min(4.4, max(3.8, 3.7 + popularity * 0.13 + (0.05 if footfall_status == "official" else 0.0))), 1)
            review_count = 0
            rating_status = "estimated"
            rating_source = "Estimated destination appeal score (no paid review API)"

        cost_source = (
            "Estimated from config/cost_assumptions.yaml + official ASI ticket fee (INR 40 Indian / INR 600 Foreign)"
            if is_asi_ticketed
            else "Estimated from config/cost_assumptions.yaml (tier-adjusted daily INR benchmark)"
        )

        if crowd_label == "Very High" and "crowded" not in tags:
            tags.append("crowded")

        insta_meta = INSTAGRAM_TRENDING.get(name)
        best_tod, quiet_tod = get_timing_note(name, cat)

        row: dict[str, Any] = {
            "id": uid,
            "name": name,
            "state": state,
            "latitude": round(float(item["lat"]), 5),
            "longitude": round(float(item["lon"]), 5),
            "category": cat,
            "record_type": "destination",
            "tags": "|".join(sorted(set(tags))),
            "best_months": "|".join(best_months),
            "annual_visitors_official": annual_official,
            "annual_visitors_est": annual_visitors_est,
            "crowd_level": crowd_label,
            "rating_score": rating_score,
            "review_count": review_count,
            "rating_status": rating_status,
            "rating_source": rating_source,
            "is_insta_trending": insta_meta is not None,
            "insta_vibe_hook": insta_meta["hook"] if insta_meta else "",
            "insta_reel_spot": insta_meta["spot"] if insta_meta else "",
            "best_time_of_day": best_tod,
            "least_crowded_time": quiet_tod,
            "age_18_25": ages[0],
            "age_26_35": ages[1],
            "age_36_50": ages[2],
            "age_51_plus": ages[3],
            "age_families": ages[4],
            **costs,
            "city_tier": city_tier,
            "accessibility": item["accessibility"],
            "weather_profile": weather,
            "recommended_days": float(item["rec_days"]),
            "description": item["description"].strip(),
            "footfall_status": footfall_status,
            "footfall_source": footfall_source,
            "age_status": "estimated",
            "age_source": (
                "Estimated: category demographic profile triangulated with official MoT 2024 national "
                "FTA age distribution (Table 2.6.2 Grand Total; destination-level age stats not published)"
            ),
            "cost_status": "estimated",
            "cost_source": cost_source,
            "geo_source": "Verified WGS84 coordinates (curated gazetteer)",
        }
        for mi, m in enumerate(MONTHS):
            row[f"footfall_{m.lower()}"] = monthly[mi]
            row[f"visitors_{m.lower()}"] = monthly_visitors[mi]
        rows.append(row)

    # ─────────── POOL B: Triangulated & OpenStreetMap Hospitality / Nightlife (~240+) ───────────
    # Promote verified triangulated high-rated venues FIRST, then richly tagged OSM places
    venue_caps = {"restaurants": 100, "hotels": 75, "pubs": 60, "clubs": 45}
    venue_added: dict[str, int] = {k: 0 for k in venue_caps}

    for cat, cap in venue_caps.items():
        sub = osm_df[osm_df["category"] == cat].copy()
        if sub.empty:
            continue
        sub["is_tri"] = (sub.get("rating_status", pd.Series("", index=sub.index)).astype(str) == "triangulated").astype(int)
        sub["r_sort"] = pd.to_numeric(sub.get("rating_score", pd.Series(3.6, index=sub.index)), errors="coerce").fillna(3.6)
        sub["rc_sort"] = pd.to_numeric(sub.get("review_count", pd.Series(0, index=sub.index)), errors="coerce").fillna(0)
        sub["tag_len"] = sub["osm_tags"].fillna("").str.len()

        # First promote ALL verified triangulated venues in this category (ordered by rating desc)
        tri_sub = sub[sub["is_tri"] == 1].sort_values(["r_sort", "rc_sort", "name"], ascending=[False, False, True])
        osm_sub = sub[sub["is_tri"] == 0].sort_values(["r_sort", "tag_len", "state", "hub_city"], ascending=[False, False, True, True])
        ordered_candidates = tri_sub.to_dict("records")

        # Round-robin OSM-only venues across hubs for regional diversity
        groups = [g.to_dict("records") for _, g in osm_sub.groupby("hub_city", sort=True)]
        idx_pos = 0
        while len(ordered_candidates) < cap + 40:
            any_left = False
            for grp in groups:
                if idx_pos < len(grp):
                    ordered_candidates.append(grp[idx_pos])
                    any_left = True
            idx_pos += 1
            if not any_left:
                break

        for rec in ordered_candidates:
            if venue_added[cat] >= cap:
                break
            vname = str(rec["name"]).strip()
            vstate = str(rec["state"]).strip()
            if vstate not in valid_states:
                continue
            ns_key = (vname.lower(), vstate.lower())
            if ns_key in seen_names_state:
                continue
            seen_names_state.add(ns_key)

            uid = slugify(vname, f"ven-{state_code(vstate)}")
            if uid in seen_ids:
                uid = f"{uid}-{len(seen_ids)}"
            seen_ids.add(uid)

            raw_hub = str(rec["hub_city"])
            hub = normalize_hub_city(raw_hub, vstate)
            ctier = HUB_CITY_TIER.get(raw_hub, HUB_CITY_TIER.get(hub, "tier_2_tourist_hub"))
            cuisine = str(rec.get("cuisine_or_type") or cat).replace("_", " ").title()
            vweather = "Cool" if vstate in {"Himachal Pradesh", "Uttarakhand", "Jammu & Kashmir", "Ladakh", "Sikkim", "Meghalaya"} else (
                "Tropical" if vstate in {"Goa", "Kerala", "Andaman & Nicobar Islands"} else "Pleasant"
            )
            best_m = ["Oct", "Nov", "Dec", "Jan", "Feb", "Mar"] if vweather != "Cool" else ["Mar", "Apr", "May", "Oct", "Nov", "Dec"]
            if ctier == "tier_1_metro":
                best_m = ["Jan", "Feb", "Mar", "Oct", "Nov", "Dec"]

            curve = pick_seasonality_curve(vstate, cat, vweather, best_m)
            base_pop = 4 if cat in {"clubs", "pubs"} and ctier == "tier_1_metro" else 3
            monthly = compute_monthly_footfall(base_pop, curve, best_m, ["Nov", "Dec", "Jan"])
            crowd_label = footfall_to_crowd_label(monthly)
            vtags = compute_venue_tags(cat, cuisine, vstate, ctier)
            ages = derive_age_shares(cat, vtags, fta_proxy_2024)
            costs = compute_daily_costs(ctier, cfg, is_asi_ticketed=False)

            r_score = float(rec.get("rating_score", 3.6) or 3.6)
            r_count = int(rec.get("review_count", 0) or 0)
            r_status = str(rec.get("rating_status", "estimated") or "estimated")
            r_source = str(rec.get("rating_source", "Estimated baseline from OpenStreetMap tag completeness") or "")
            highlight = str(rec.get("review_highlights", "") or "").strip()
            if highlight.lower() == "nan":
                highlight = ""

            annual_visitors_est = _estimate_venue_annual_visitors(cat, ctier, r_score)
            monthly_visitors = _allocate_monthly_visitors(annual_visitors_est, curve)
            best_tod, quiet_tod = get_timing_note(vname, cat)

            cat_label = {"restaurants": "restaurant", "hotels": "hotel / resort", "pubs": "pub / bar", "clubs": "nightclub"}[cat]
            loc_phrase = vstate if hub.lower() == vstate.lower() else f"{hub}, {vstate}"
            desc = highlight if highlight else f"Popular {cat_label} in {loc_phrase} featuring {cuisine}."

            row = {
                "id": uid,
                "name": vname,
                "state": vstate,
                "latitude": round(float(rec["latitude"]), 5),
                "longitude": round(float(rec["longitude"]), 5),
                "category": cat,
                "record_type": "venue",
                "tags": "|".join(vtags),
                "best_months": "|".join(best_m),
                "annual_visitors_official": "",
                "annual_visitors_est": annual_visitors_est,
                "crowd_level": crowd_label,
                "rating_score": round(r_score, 1),
                "review_count": r_count,
                "rating_status": r_status,
                "rating_source": r_source,
                "is_insta_trending": False,
                "insta_vibe_hook": "",
                "insta_reel_spot": "",
                "best_time_of_day": best_tod,
                "least_crowded_time": quiet_tod,
                "age_18_25": ages[0],
                "age_26_35": ages[1],
                "age_36_50": ages[2],
                "age_51_plus": ages[3],
                "age_families": ages[4],
                **costs,
                "city_tier": ctier,
                "accessibility": "Easy" if ctier != "remote_island_himalayan" else "Moderate",
                "weather_profile": vweather,
                "recommended_days": 0.5,
                "description": desc,
                "footfall_status": "estimated",
                "footfall_source": f"Estimated: {loc_phrase} urban/seasonal hospitality profile (venue-level footfall not published)",
                "age_status": "estimated",
                "age_source": "Estimated: hospitality/nightlife demographic profile triangulated with MoT 2024 national FTA age baseline",
                "cost_status": "estimated",
                "cost_source": "Estimated from config/cost_assumptions.yaml (city-tier daily INR benchmark)",
                "geo_source": "OpenStreetMap & open travel directories (ODbL)",
            }
            for mi, m in enumerate(MONTHS):
                row[f"footfall_{m.lower()}"] = monthly[mi]
                row[f"visitors_{m.lower()}"] = monthly_visitors[mi]
            rows.append(row)
            venue_added[cat] += 1

    # Column ordering
    ordered_cols = [
        "id", "name", "state", "latitude", "longitude", "category", "record_type",
        "tags", "best_months",
    ] + [f"footfall_{m.lower()}" for m in MONTHS] + [f"visitors_{m.lower()}" for m in MONTHS] + [
        "annual_visitors_official", "annual_visitors_est", "crowd_level",
        "rating_score", "review_count", "rating_status", "rating_source",
        "is_insta_trending", "insta_vibe_hook", "insta_reel_spot",
        "best_time_of_day", "least_crowded_time",
        "age_18_25", "age_26_35", "age_36_50", "age_51_plus", "age_families",
        "cost_budget", "cost_mid_range", "cost_premium", "cost_luxury",
        "city_tier", "accessibility", "weather_profile", "recommended_days",
        "description",
        "footfall_status", "footfall_source",
        "age_status", "age_source",
        "cost_status", "cost_source",
        "geo_source",
    ]

    out_df = pd.DataFrame(rows)[ordered_cols]
    out_csv = DATA_DIR / "destinations.csv"
    out_df.to_csv(out_csv, index=False, encoding="utf-8")

    # Build provenance manifest
    osm_meta_path = DATA_DIR / "osm_fetch_meta.json"
    osm_meta = json.loads(osm_meta_path.read_text(encoding="utf-8")) if osm_meta_path.exists() else {}

    tri_pois_n = int((osm_df["rating_status"] == "triangulated").sum())
    tri_places_n = int((out_df["rating_status"] == "triangulated").sum())
    insta_n = int(out_df["is_insta_trending"].sum())
    min_state_count = int(out_df["state"].value_counts().min())

    manifest = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "dataset_summary": {
            "total_places": int(len(out_df)),
            "travel_destinations": int((out_df["record_type"] == "destination").sum()),
            "venues_promoted": int((out_df["record_type"] == "venue").sum()),
            "osm_pois_cached_total": int(len(osm_df)),
            "triangulated_ratings_in_pois": tri_pois_n,
            "triangulated_ratings_in_places": tri_places_n,
            "insta_trending_count": insta_n,
            "min_places_per_state": min_state_count,
            "states_and_uts_covered": int(out_df["state"].nunique()),
            "categories_covered": int(out_df["category"].nunique()),
            "by_category": out_df["category"].value_counts().to_dict(),
            "official_footfall_records": int((out_df["footfall_status"] == "official").sum()),
            "estimated_footfall_records": int((out_df["footfall_status"] == "estimated").sum()),
            "asi_monuments_linked": asi_linked_count,
        },
        "official_sources": [
            {
                "name": "Ministry of Tourism — India Tourism Statistics 2026 (67th ed., Table 4.1.2)",
                "coverage": "State/UT-wise Domestic & Foreign Tourist Visits (2024 & 2025), all 36 States/UTs",
                "status": "official",
                "reference_url": "https://360analytika.com/domestic-tourism-india-2025-state-wise-tourist-visits/",
                "notes": "Delhi & Maharashtra 2025 provisional estimates by MoT; UP 2025 includes Maha Kumbh Mela visits.",
            },
            {
                "name": "Ministry of Tourism — India Tourism Data Compendium 2025 (66th ed.)",
                "coverage": "ASI 145 Centrally Protected Ticketed Monuments (Table 4.2.3), FTA Age Distribution 2001-2024 (Tables 2.6.1/2.6.2), Monthly FTA Seasonality (Table 2.2.1)",
                "status": "official",
                "reference_url": "https://static.pib.gov.in/WriteReadData/specificdocs/documents/2025/sep/doc2025927648801.pdf",
                "notes": "Exact parsed FY 2024-25 sum: 54,231,255 domestic + 2,415,000 foreign visitors (matches printed Grand Total).",
            },
            {
                "name": "J&K Economic Survey 2024-25 (Shrine Board Pilgrimage Figures)",
                "coverage": "Vaishno Devi (94.56 lakh) and Amarnath Yatra (5.12 lakh) 2024 counts",
                "status": "official",
                "reference_url": "https://ijcrt.org/fulltext.php?paper=IJCRT2611748",
            },
            {
                "name": "OpenStreetMap & Survey of India-aligned Boundaries",
                "coverage": "Active named Indian restaurants, hotels/resorts, pubs/bars, nightclubs (ODbL; permanently closed/sealed venues filtered) + complete 36 State/UT boundary GeoJSON",
                "status": "official (community-mapped geospatial records, ODbL)",
                "reference_url": "https://www.openstreetmap.org/copyright",
                "fetch_meta": osm_meta,
            },
            {
                "name": "Open-Source Review & Award Triangulation",
                "coverage": f"{tri_pois_n} verified active hospitality/nightlife venues + {len(LANDMARK_RATINGS)} major landmarks from Google Maps public reviews, MakeMyTrip, Goibibo, Booking.com, Agoda, Asia's/World's 50 Best 2026, India's 30 Best Bars 2026, TasteAtlas & travel guides",
                "status": "triangulated (public open-source review consensus)",
                "reference_url": "https://www.theworlds50best.com/",
            },
        ],
        "estimation_methods": {
            "monthly_visitors": "Official annual visitor counts (ASI / Shrine Board) are split across months proportionally to regional IMD climate seasonality curves. For non-ticketed sites, annual visitors are transparently allocated from State/UT MoT 2025 totals weighted by popularity tier and clamped to realistic tier ranges.",
            "monthly_footfall_1_to_5": "For non-ticketed sites, annual popularity tier is triangulated from MoT ITS 2026 state DTV baseline and modulated by regional IMD climate seasonality curves.",
            "review_rating_scores": f"{tri_pois_n} hospitality/nightlife venues and {len(LANDMARK_RATINGS)} landmarks use verified open-source ratings (rating_status='triangulated'). Unreviewed OSM venues and remaining destinations receive transparent baseline scores labelled rating_status='estimated' with zero fabricated Google/TripAdvisor counts.",
            "instagram_trending_and_timings": "32 Instagram-trending spots are curated qualitatively for reel/photo appeal without fabricating live post counts. Best-time-of-day and least-crowded windows combine landmark-specific advisories with category visiting patterns.",
            "predictive_congestion_forecast": "Hourly & 7-day congestion forecasts in src/congestion.py model seasonality, category hourly curves, weekends, Indian public holidays, and optional Open-Meteo weather (zero paid telemetry APIs; always labeled 'Modeled Forecast').",
            "age_group_shares": "Government agencies do not publish destination-level age demographics. Category-level demographic priors are blended (85/15) with official MoT 2024 national FTA age brackets and always labeled 'estimated'.",
            "daily_cost_by_luxury": "Computed deterministically from editable config/cost_assumptions.yaml using city-tier multipliers and official ASI entry ticket fees (INR 40 Indian / INR 600 Foreign) where applicable.",
        },
        "limitations": [
            "Uttar Pradesh's 2025 domestic total (155.74 crore) includes the historic Maha Kumbh Mela surge at Prayagraj.",
            "Domestic Tourist Visits (DTV) count visits per State/UT, not unique travellers.",
            "Destination-level age profiles and non-ticketed monthly visitor counts are estimates rather than ticket-counter censuses.",
            "Live cellular/foot-traffic congestion requires paid APIs; the app provides a transparent modeled forecast plus direct Google Maps links to check live busyness.",
            "Permanently closed/sealed venues flagged during audit (e.g., GCZMA-sealed Curlies Anjuna, Club Westend, The Finch, FashionTV) and non-venue OSM spam are removed; verify operating hours locally before travel.",
            "Review ratings for unreviewed OSM venues use metadata-based baselines ('estimated') because no paid Google Places or TripAdvisor API keys are used.",
        ],
    }
    (DATA_DIR / "provenance_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    print(f"\nBUILT {out_csv}")
    print(json.dumps(manifest["dataset_summary"], indent=2))
    assert len(out_df) >= 700, f"Expected >=700 places, got {len(out_df)}"
    assert min_state_count >= 8, f"Expected >=8 places per State/UT, got min {min_state_count}"
    assert insta_n >= 20, f"Expected >=20 Instagram-trending places, got {insta_n}"
    assert out_df["state"].nunique() == 36, f"Expected 36 States/UTs, got {out_df['state'].nunique()}"
    assert out_df["category"].nunique() == 14, f"Expected 14 categories, got {out_df['category'].nunique()}"
    for col in ("description", "footfall_source", "geo_source"):
        bad = out_df[col].astype(str).str.contains(r"OSM ID|node/|way/", case=False, regex=True).sum()
        assert bad == 0, f"Found {bad} leaked OSM ID strings in {col}!"


if __name__ == "__main__":
    main()
