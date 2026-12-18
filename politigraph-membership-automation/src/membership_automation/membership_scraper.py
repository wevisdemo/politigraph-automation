import re
from collections.abc import Callable
from datetime import date

from .docr_reader import read_pdf
from .pdf_downloader import download_pdf
from .prefixes_helper import remove_name_prefix
from .ratchakitcha_scraper import get_ratchakitcha_data

PDF_DIR = "./pdf"

def convert_thai_to_arabic(text: str) -> str:
    return text.translate(str.maketrans("๐๑๒๓๔๕๖๗๘๙", "0123456789"))

THAI_MONTHS = {
    "มกราคม": 1, "ม.ค.": 1,
    "กุมภาพันธ์": 2, "ก.พ.": 2,
    "มีนาคม": 3, "มี.ค.": 3,
    "เมษายน": 4, "เม.ย.": 4,
    "พฤษภาคม": 5, "พ.ค.": 5,
    "มิถุนายน": 6, "มิ.ย.": 6,
    "กรกฎาคม": 7, "ก.ค.": 7,
    "สิงหาคม": 8, "ส.ค.": 8,
    "กันยายน": 9, "ก.ย.": 9,
    "ตุลาคม": 10, "ต.ค.": 10,
    "พฤศจิกายน": 11, "พ.ย.": 11,
    "ธันวาคม": 12, "ธ.ค.": 12,
}

def thai_date_to_iso(date_str: str) -> str:
    pattern = r"^\s*(\d{1,2})\s+([^\s\d]+)\s+(?:(พ\.ศ\.|พุทธศักราช|ค\.ศ\.|คริสต์ศักราช)\s*)?(\d{4})\s*$"
    match = re.match(pattern, date_str)
    if not match:
        raise ValueError(f"Invalid Thai date format: {date_str!r}")

    day_str, month_name, era, year_str = match.groups()

    month = THAI_MONTHS.get(month_name)
    if month is None:
        raise ValueError(f"Unknown Thai month: {month_name!r}")

    year = int(year_str)
    # Subtract 543 for Buddhist Era (พ.ศ. / พุทธศักราช), which is the default if era is omitted
    if era not in ("ค.ศ.", "คริสต์ศักราช"):
        year -= 543

    return date(year, month, int(day_str)).strftime("%Y-%m-%d")

def clean_special_characters(text: str) -> str:
    return re.sub(r"[^\u0E00-\u0E7F0-9\s]", "", text)

def _base_record(doc: dict, update_type: str) -> dict:
    return {
        "type": update_type,
        "name_leave": None,
        "name_join": None,
        "party": None,
        "list_number": None,
        "publish_date": doc["publishDate"],
        "doc_url": doc["source_url"],
    }


# ---------------------------------------------------------------------------
# Parser callbacks: (full_text: str, doc: dict, update_type: str) -> dict
# ---------------------------------------------------------------------------

def parse_replacement(full_text: str, doc: dict, update_type: str) -> dict:
    """Extract info for party-list replacement announcements."""
    data = _base_record(doc, update_type)

    # Get leaving representative name
    name_leaving_match = re.search(
        r"เป็นเหตุให้สมาชิกภาพของ\s?(.+?)\s?สิ้นสุดลง", full_text
    )
    if name_leaving_match:
        data["name_leave"] = remove_name_prefix(name_leaving_match.group(1))

    # Get joining representative name
    name_joining_match = re.search(
        r"(.+?)\s?จำนวน\s?(\d+)\s?คน(.|\n)?(\d+)\s?(.+)", full_text
    )
    if name_joining_match:
        data["party"] = name_joining_match.group(1)
        data["list_number"] = name_joining_match.group(4)
        data["name_join"] = remove_name_prefix(name_joining_match.group(5))
        
    # Extract date
    publish_date = re.search(
        r"ประกาศ\s?ณ\s?วันที่\s?(\d+\s?.+?25\d{2})", full_text
    )
    if publish_date:
        data['publish_date'] = thai_date_to_iso(publish_date.group(1))

    return data


def parse_new_opposition_leader(full_text: str, doc: dict, update_type: str) -> dict:
    """Example stub for another title type (customize regexes as needed)."""
    data = _base_record(doc, update_type)
    
    # Get joining representative name
    name_joining_match = re.search(
        r"โปรดกระหม่อมแต่งตั้ง\s?(.+?)\s?เป็นผู้นำฝ่ายค้าน", full_text
    )
    if name_joining_match:
        data["name_join"] = remove_name_prefix(name_joining_match.group(1))
    # Extract date
    publish_date = re.search(
        r"ประกาศ\s?ณ\s?วันที่\s?(\d+\s?.+?25\d{2})", full_text
    )
    if publish_date:
        data['publish_date'] = thai_date_to_iso(publish_date.group(1))
        
    return data

def parse_election_date_announcement(full_text: str, doc: dict, update_type: str) -> dict:
    """Example stub for another title type (customize regexes as needed)."""
    data = _base_record(doc, update_type)
    
    # Get province & district number
    prov_dist = re.search(
        r"สมาชิกสภาผู้แทนราษฎร(จังหวัด.+?)เขต.+?(\d+)",
        doc["doctitle"]
    )
    if prov_dist:
        data["province"] = prov_dist.group(1)
        data["district_number"] = int(prov_dist.group(2))
    
    # Extract date
    publish_date = re.search(
        r"ประกาศ\s?ณ\s?วันที่\s?(\d+\s?.+?25\d{2})", full_text
    )
    if publish_date:
        data['publish_date'] = thai_date_to_iso(publish_date.group(1))
        
    return data

def parse_election_result_announcement(full_text: str, doc: dict, update_type: str) -> dict:
    """Example stub for another title type (customize regexes as needed)."""
    data = _base_record(doc, update_type)
    
    # Get province & district number
    prov_dist = re.search(
        r"สมาชิกสภาผู้แทนราษฎรแบบแบ่งเขตเลือกตั้ง.{,3}(จังหวัด.+?)เขต.+?(\d+)\s?(.+?)พรรค(.+)",
        doc["doctitle"]
    )
    if prov_dist:
        data["province"] = prov_dist.group(1).strip()
        data["district_number"] = int(prov_dist.group(2))
        data["name_join"] = remove_name_prefix(clean_special_characters(prov_dist.group(3).strip()))
        data["party"] = clean_special_characters(prov_dist.group(4).strip())
    
    # Extract date
    publish_date = re.search(
        r"ประกาศ\s?ณ\s?วันที่\s?(\d+\s?.+?25\d{2})", full_text
    )
    if publish_date:
        data['publish_date'] = thai_date_to_iso(publish_date.group(1))
        
    return data


# ---------------------------------------------------------------------------
# Dispatcher configuration: (compiled_title_regex, update_type, callback)
# Ordered from most specific pattern to most general.
# ---------------------------------------------------------------------------

ParserCallback = Callable[[str, dict, str], dict]

TITLE_DISPATCHER: list[tuple[re.Pattern, str, ParserCallback]] = [
    (
        re.compile(r"ลำดับถัดไปในบัญชีรายชื่อ.+สมาชิกสภาผู้แทนราษฎร"),
        "party_list_replacement",
        parse_replacement,
    ),
    (
        re.compile(r"แต่งตั้งผู้นำฝ่ายค้าน"),
        "appoint_opposition_leader",
        parse_new_opposition_leader,
    ),
    (
        re.compile(r"กำหนดวันเลือกตั้ง.+เขตเลือกตั้ง"),
        "anounce_election_date",
        parse_election_date_announcement,
    ),
    (
        re.compile(r"ผลการเลือกตั้ง.+แบ่งเขต"),
        "anounce_election_result",
        parse_election_result_announcement,
    ),
]


def resolve_handler(doctitle: str) -> tuple[str, ParserCallback]|None:
    """Return (update_type, callback) for the first matching title pattern."""
    for pattern, update_type, callback in TITLE_DISPATCHER:
        if pattern.search(doctitle):
            return update_type, callback
    return None


# ---------------------------------------------------------------------------
# Main dispatcher function
# ---------------------------------------------------------------------------

def get_membership_update(start_date: str, stop_date: str = "2026-12-01") -> list[dict]:
    # Get all ratchakitcha within range
    ratchakitcha_data = get_ratchakitcha_data(start_date, stop_date)
    print(f"Total docs : {len(ratchakitcha_data)}")

    membership_update_data = []

    for doc in ratchakitcha_data:
        resolved = resolve_handler(doc["doctitle"])
        if not resolved:
            continue

        update_type, parser_callback = resolved

        downloaded_pdf_path = download_pdf(
            url=doc["source_url"],
            dest_dir=PDF_DIR,
            filename=doc["pdf_file"],
        )
        full_text = read_pdf(str(downloaded_pdf_path))
        full_text = convert_thai_to_arabic(full_text)

        parsed_data = parser_callback(full_text, doc, update_type)
        membership_update_data.append(parsed_data)

    return membership_update_data