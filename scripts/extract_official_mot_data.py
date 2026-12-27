"""Extract official Ministry of Tourism & ASI reference CSVs from the MoT Data Compendium 2025 PDF.

Source PDF:
  Ministry of Tourism, Government of India — India Tourism Data Compendium 2025 (66th edition)
  https://static.pib.gov.in/WriteReadData/specificdocs/documents/2025/sep/doc2025927648801.pdf

Outputs:
  - data/official_asi_monuments.csv        (145 ticketed ASI monuments, FY 2023-24 & FY 2024-25)
  - data/official_age_baseline.csv         (FTA age-group distribution 2001-2024)
  - data/official_monthly_seasonality.csv  (Month-wise FTA arrivals & % share, 2019/2023/2024)
"""

from __future__ import annotations

import csv
import re
from pathlib import Path

from pypdf import PdfReader

REPO_ROOT = Path(__file__).resolve().parents[1]
PDF_PATH = Path("/tmp/mot_compendium_2025.pdf")
DATA_DIR = REPO_ROOT / "data"

# Map ASI Circles in Table 4.2.3 to standardized State/UT names
CIRCLE_TO_STATE = {
    "Agra": "Uttar Pradesh",
    "Lucknow": "Uttar Pradesh",
    "Jhansi": "Uttar Pradesh",
    "Sarnath": "Uttar Pradesh",
    "Thrissur": "Kerala",
    "Chennai": "Tamil Nadu",
    "Thiruchirapalli": "Tamil Nadu",
    "Bhopal": "Madhya Pradesh",
    "Jabalpur": "Madhya Pradesh",
    "Dharwad": "Karnataka",
    "Hampi": "Karnataka",
    "Bangalore": "Karnataka",
    "Raiganj": "West Bengal",
    "Kolkata": "West Bengal",
    "Rajkot": "Gujarat",
    "Vadodara": "Gujarat",
    "Bhubaneswar": "Odisha",
    "Aurangabad": "Maharashtra",
    "Mumbai": "Maharashtra",
    "Nagpur": "Maharashtra",
    "Chandigarh": "Haryana",
    "Delhi": "Delhi",
    "Guwahati": "Assam",
    "Goa": "Goa",
    "Hyderabad": "Telangana",
    "Jaipur": "Rajasthan",
    "Jodhpur": "Rajasthan",
    "Leh": "Ladakh",
    "Patna": "Bihar",
    "Raipur": "Chhattisgarh",
    "Shimla": "Himachal Pradesh",
    "Srinagar": "Jammu & Kashmir",
    "Amaravati": "Andhra Pradesh",
}

# Specific monuments whose state differs from their ASI circle headquarters
MONUMENT_STATE_OVERRIDE = {
    "Chandragiri": "Andhra Pradesh",
    "Ruined fort Kangra": "Himachal Pradesh",
    "Suraj Kund": "Haryana",
    "Sheikj Chillis Tomb": "Haryana",
    "Bibi Ka Maqbara": "Maharashtra",
    "Tomb of Rabia": "Maharashtra",
    "Ancient Palace Leh": "Ladakh",
    "Golkonda Fort": "Telangana",
    "Charminar": "Telangana",
    "Warangal Fort": "Telangana",
    "Sanchi": "Madhya Pradesh",
    "Khajuraho": "Madhya Pradesh",
    "Western Group of": "Madhya Pradesh",
    "Nagarjuna Konda": "Andhra Pradesh",
}

# Clean display names for entries wrapped/truncated across PDF columns
CLEAN_NAME_FIXES = {
    "Mausoleum": "Mausoleum of Itimad-ud-Daulah / Sikandra complex (Fatehpur Sikri area - Salim Chishti/Mariam)",
    "Itimad-ud-": "Itimad-ud-Daulah Tomb",
    "Akbar Tomb": "Akbar's Tomb, Sikandra",
    "Mariam Tomb,": "Mariam's Tomb, Sikandra",
    "Site of Sahet": "Site of Sahet Mahet (Shravasti)",
    "Residency": "Residency Buildings, Lucknow",
    "Piprahwa &": "Piprahwa & Ganwaria",
    "Gupta & Varah": "Gupta & Varaha Temple, Deogarh",
    "Rani Lakshmi Bai": "Rani Lakshmi Bai Mahal, Jhansi",
    "Rani Jhansi Fort": "Jhansi Fort (Rani Jhansi Fort)",
    "Lord Cornwallis": "Lord Cornwallis Tomb, Ghazipur",
    "Old Fort (Shahi": "Old Fort (Shahi Qila), Jaunpur",
    "Observatory of": "Observatory of Man Singh, Varanasi",
    "Excavated Remains": "Excavated Remains, Sarnath",
    "Ancient Buddhist": "Ancient Buddhist Site",
    "Bekal Fort,": "Bekal Fort",
    "Mattancherry": "Mattancherry Palace Museum, Kochi",
    "Fort Palakkad": "Palakkad Fort",
    "Fort St. Angelo,": "Fort St. Angelo, Kannur",
    "Group of": "Group of Monuments",
    "Tiger headed Rock": "Tiger-headed Rock Cut Caves, Saluvankuppam",
    "Fort Museum": "Fort Museum, Chennai / Vellore",
    "Tirumalai Nayak's": "Tirumalai Nayak's Palace",
    "Natural Caven with": "Natural Cavern with Inscriptions, Eladipattam",
    "Buddhist": "Buddhist Monuments at Sanchi",
    "Western Group of": "Western Group of Temples, Khajuraho",
    "Durga Temple,": "Durga Temple, Aihole",
    "Jaina & Vaishnava": "Jaina & Vaishnava Caves, Badami",
    "Gol-Gumbaz,": "Gol Gumbaz, Vijayapura",
    "Ibrahim Rauza,": "Ibrahim Rauza, Vijayapura",
    "Daryia Daulat": "Daria Daulat Bagh, Srirangapatna",
    "Keshava Temple": "Keshava Temple, Somanathapura",
    "Palace of Tipu": "Tipu Sultan's Summer Palace, Bengaluru",
    "Fortress and": "Chitradurga Fortress",
    "Cooch Bihar": "Cooch Behar Palace",
    "Asokan Rock Edict,": "Ashokan Rock Edict, Junagadh",
    "Sun Temple,": "Sun Temple",
    "Rudabai Step": "Adalaj (Rudabai) Stepwell",
    "Ancient Remains": "Udaigiri & Khandagiri Caves",
    "Tomb of Rabia": "Bibi Ka Maqbara (Tomb of Rabia-ud-Daurani)",
    "Pandulena Caves,": "Pandulena (Trirashmi) Caves, Nashik",
    "Shaniwarw ada": "Shaniwar Wada, Pune",
    "Aga Khan Palace": "Aga Khan Palace, Pune",
    "Kolaba Fort,": "Kolaba Fort, Alibaug",
    "Janjira Fort, Murd": "Murud-Janjira Fort",
    "Kondiote Caves": "Kondivite (Mahakali) Caves, Mumbai",
    "Lohgad Fort": "Lohagad Fort",
    "Sheikj Chillis Tomb": "Sheikh Chilli's Tomb, Thanesar",
    "Hauzkhas": "Hauz Khas Complex",
    "Humayuns Tomb": "Humayun's Tomb",
    "Ahom Raja’s": "Ahom Raja's Palace (Kareng Ghar), Garhgaon",
    "Kareghar of Ahom": "Talatal Ghar (Kareng Ghar of Ahom Kings)",
    "Ranghar Pavillion": "Rang Ghar Pavilion, Sivasagar",
    "Group of Four": "Charaideo Maidams, Sivasagar",
    "Upper Fort Aguada": "Fort Aguada (Upper)",
    "Golkonda Fort": "Golkonda Fort, Hyderabad",
    "Ancient Site,": "Bhangarh Fort",
    "Chittaurgarh Fort": "Chittorgarh Fort",
    "Ancient Palace Leh": "Leh Palace (Ancient Palace)",
    "Excavated Site,": "Excavated Site, Nalanda",
    "Ancient Site of": "Ancient Site of Vikramshila",
    "Sher Shah’s Tomb": "Sher Shah Suri Tomb, Sasaram",
    "Temple of Laxman": "Laxman Temple, Sirpur",
    "Ruined fort Kangra": "Kangra Fort",
    "Rock-cut Temples": "Masroor Rock-Cut Temples",
    "Avantiswamin": "Avantiswami Temple, Avantipur",
    "Nagarjuna Konda": "Nagarjunakonda",
}


def parse_asi_monuments(reader: PdfReader) -> list[dict]:
    lines: list[str] = []
    for p in range(219, 229):
        raw = reader.pages[p - 1].extract_text() or ""
        lines.extend(raw.splitlines())

    current_circle = "Agra"
    known_circles = set(CIRCLE_TO_STATE.keys())
    records: list[dict] = []

    i = 0
    while i < len(lines):
        stripped = lines[i].strip()
        if stripped in known_circles:
            current_circle = stripped
            i += 1
            continue

        m = re.match(r"^(\d{1,3})\s+(.+)$", stripped)
        if m:
            sno = int(m.group(1))
            if 1 <= sno <= 145:
                rest = m.group(2).strip()
                # Gather continuation lines until the next numbered row, Total, Grand Total, or circle header
                chunk = [rest]
                j = i + 1
                while j < len(lines):
                    nxt = lines[j].strip()
                    if (
                        not nxt
                        or nxt in known_circles
                        or nxt.startswith("Total")
                        or nxt.startswith("Grand Total")
                        or nxt.startswith("Table ")
                        or nxt.startswith("Source:")
                        or nxt.startswith("Ministry of Tourism")
                        or nxt.startswith("Government of India")
                        or nxt.startswith("DOMESTIC TOURISM")
                        or nxt.startswith("S.No.")
                        or nxt.startswith("Monuments")
                        or nxt.startswith("Domestic Foreign")
                        or re.match(r"^\d{1,3}\s+[A-Za-z]", nxt)
                        or re.fullmatch(r"\d{3}", nxt)
                    ):
                        break
                    chunk.append(nxt)
                    j += 1

                # Search chunk lines for the 4 numeric columns (dom23, for23, dom24, for24)
                dom_23 = for_23 = dom_24 = for_24 = 0
                name_part = chunk[0]
                matched_line_idx = None
                for ci, cline in enumerate(chunk):
                    sanitized = re.sub(r"\b1\s+to\s+20\b", "RANGE", cline, flags=re.I)
                    sanitized = re.sub(r"([A-Za-z])-\s*$", r"\1", sanitized)
                    row_nums_m = re.search(
                        r"(?<!\d)(\d{1,8}|(?<=\s)-)\s+(\d{1,8}|-)\s+(\d{1,8}|-)\s+(\d{1,8}|-)(?:\s+[-+]?\d*\.?\d*|\s+1\s+\d+\.\d+|\s+-)*\s*$",
                        sanitized,
                    )
                    if row_nums_m:
                        vals = [0 if g == "-" else int(g) for g in row_nums_m.groups()]
                        dom_23, for_23, dom_24, for_24 = vals
                        matched_line_idx = ci
                        if ci == 0:
                            name_part = cline[: row_nums_m.start()].strip()
                        else:
                            extra_prefix = cline[: row_nums_m.start()].strip()
                            name_part = f"{chunk[0]} {extra_prefix}".strip()
                        break

                if matched_line_idx is None:
                    full_text = " ".join(chunk)
                    sanitized_rest = re.sub(r"\b1\s+to\s+20\b", "RANGE", full_text, flags=re.I)
                    ints = re.findall(r"\b\d{1,8}\b", sanitized_rest)
                    if len(ints) >= 4:
                        dom_23, for_23, dom_24, for_24 = [int(x) for x in ints[:4]]
                        name_part = re.split(r"\s+\d+\s+", rest, maxsplit=1)[0].strip()

                # Reconstruct readable monument name using circle + clean fixes
                if matched_line_idx is not None:
                    extra_name_lines = [
                        ln for idx_ln, ln in enumerate(chunk)
                        if idx_ln > matched_line_idx and not re.search(r"\d+\.\d{2}", ln)
                    ]
                else:
                    extra_name_lines = [
                        ln for ln in chunk[1:]
                        if not re.search(r"\d+\.\d{2}", ln)
                    ]
                raw_name = " ".join([name_part] + extra_name_lines)
                raw_name = re.sub(r"\s+", " ", raw_name).strip(" ,-")

                # Contextual fixes for ambiguous short labels
                display_name = raw_name
                lookup_key = chunk[0].strip()
                if name_part in CLEAN_NAME_FIXES:
                    display_name = CLEAN_NAME_FIXES[name_part]
                elif lookup_key in CLEAN_NAME_FIXES:
                    display_name = CLEAN_NAME_FIXES[lookup_key]
                if sno == 20:
                    display_name = "Excavated Remains, Sarnath"
                elif sno == 27:
                    display_name = "Group of Monuments, Mahabalipuram (Shore Temple)"
                elif sno == 41:
                    display_name = "Group of Monuments, Mandu"
                elif sno == 43:
                    display_name = "Buddhist Monuments at Sanchi"
                elif sno == 54:
                    display_name = "Group of Monuments, Pattadakal"
                elif sno == 58:
                    display_name = "Group of Monuments, Hampi"
                elif sno == 72:
                    display_name = "Sun Temple, Modhera"
                elif sno == 75:
                    display_name = "Sun Temple, Konark"
                elif sno == 76:
                    display_name = "Udaigiri & Khandagiri Caves"
                elif sno == 9:
                    display_name = "Agra Mausoleum (Taj Complex / Fatehpur area)"

                state = CIRCLE_TO_STATE.get(current_circle, "Unknown")
                for key, st_override in MONUMENT_STATE_OVERRIDE.items():
                    if key.lower() in name_part.lower() or key.lower() in display_name.lower():
                        state = st_override
                        break

                records.append({
                    "sno": sno,
                    "monument_name": display_name,
                    "asi_circle": current_circle,
                    "state": state,
                    "domestic_2023_24": dom_23,
                    "foreign_2023_24": for_23,
                    "domestic_2024_25": dom_24,
                    "foreign_2024_25": for_24,
                    "total_2024_25": dom_24 + for_24,
                    "fiscal_year": "2024-25",
                    "source": "Archaeological Survey of India (via Ministry of Tourism Data Compendium 2025, Table 4.2.3)",
                    "status": "official",
                })
                i = j
                continue
        i += 1

    return records


def parse_age_baseline(reader: PdfReader) -> list[dict]:
    # Table 2.6.1 from page 94 (2001, 2011..2023) + 2024 Grand Total from Table 2.6.2 (page 101)
    text_94 = reader.pages[93].extract_text() or ""
    rows: list[dict] = []
    for line in text_94.splitlines():
        m = re.match(
            r"^(20\d{2})\s+([\d,]+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)",
            line.strip(),
        )
        if m:
            year = int(m.group(1))
            ftas = int(m.group(2).replace(",", ""))
            rows.append({
                "year": year,
                "total_ftas": ftas,
                "age_0_14_pct": float(m.group(3)),
                "age_15_24_pct": float(m.group(4)),
                "age_25_34_pct": float(m.group(5)),
                "age_35_44_pct": float(m.group(6)),
                "age_45_54_pct": float(m.group(7)),
                "age_55_64_pct": float(m.group(8)),
                "age_65_plus_pct": float(m.group(9)),
                "source": "Ministry of Tourism Data Compendium 2025, Table 2.6.1 (Bureau of Immigration)",
                "status": "official",
            })

    text_101 = reader.pages[100].extract_text() or ""
    for line in text_101.splitlines():
        if line.strip().startswith("Grand Total"):
            m2 = re.match(
                r"^Grand Total\s+([\d,]+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)",
                line.strip(),
            )
            if m2:
                rows.append({
                    "year": 2024,
                    "total_ftas": int(m2.group(1).replace(",", "")),
                    "age_0_14_pct": float(m2.group(2)),
                    "age_15_24_pct": float(m2.group(3)),
                    "age_25_34_pct": float(m2.group(4)),
                    "age_35_44_pct": float(m2.group(5)),
                    "age_45_54_pct": float(m2.group(6)),
                    "age_55_64_pct": float(m2.group(7)),
                    "age_65_plus_pct": float(m2.group(8)),
                    "source": "Ministry of Tourism Data Compendium 2025, Table 2.6.2 Grand Total (Bureau of Immigration)",
                    "status": "official",
                })
                break
    return rows


def parse_monthly_seasonality(reader: PdfReader) -> list[dict]:
    text_48 = reader.pages[47].extract_text() or ""
    month_abbr = {
        "January": "Jan", "February": "Feb", "March": "Mar", "April": "Apr",
        "May": "May", "June": "Jun", "July": "Jul", "August": "Aug",
        "September": "Sep", "October": "Oct", "November": "Nov", "December": "Dec",
    }
    rows: list[dict] = []
    for line in text_48.splitlines():
        m = re.match(
            r"^(January|February|March|April|May|June|July|August|September|October|November|December)\s+"
            r"([\d,]+)\s+([\d,]+)\s+([\d,]+)\s+([-+]?[\d.]+)\s+([-+]?[\d.]+)\s+([\d.]+)",
            line.strip(),
        )
        if m:
            month_name = m.group(1)
            rows.append({
                "month_name": month_name,
                "month": month_abbr[month_name],
                "ftas_2019": int(m.group(2).replace(",", "")),
                "ftas_2023": int(m.group(3).replace(",", "")),
                "ftas_2024": int(m.group(4).replace(",", "")),
                "share_2024_pct": float(m.group(7)),
                "source": "Ministry of Tourism Data Compendium 2025, Table 2.2.1 (Bureau of Immigration)",
                "status": "official",
            })
    return rows


def main() -> None:
    if not PDF_PATH.exists():
        raise FileNotFoundError(f"Expected PDF at {PDF_PATH}")

    reader = PdfReader(str(PDF_PATH))
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    asi_rows = parse_asi_monuments(reader)
    asi_out = DATA_DIR / "official_asi_monuments.csv"
    with asi_out.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(asi_rows[0].keys()))
        w.writeheader()
        w.writerows(asi_rows)

    age_rows = parse_age_baseline(reader)
    age_out = DATA_DIR / "official_age_baseline.csv"
    with age_out.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(age_rows[0].keys()))
        w.writeheader()
        w.writerows(age_rows)

    monthly_rows = parse_monthly_seasonality(reader)
    monthly_out = DATA_DIR / "official_monthly_seasonality.csv"
    with monthly_out.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(monthly_rows[0].keys()))
        w.writeheader()
        w.writerows(monthly_rows)

    dom_sum = sum(r["domestic_2024_25"] for r in asi_rows)
    for_sum = sum(r["foreign_2024_25"] for r in asi_rows)
    print(f"ASI monuments parsed: {len(asi_rows)} | Domestic 2024-25 sum: {dom_sum:,} (expected 54,231,255) | Foreign sum: {for_sum:,} (expected 2,415,000)")
    print(f"Age baseline rows:    {len(age_rows)} (latest year: {age_rows[-1]['year']})")
    print(f"Monthly rows:         {len(monthly_rows)}")


if __name__ == "__main__":
    main()
