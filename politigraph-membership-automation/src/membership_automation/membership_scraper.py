import re

from .docr_reader import read_pdf
from .pdf_downloader import download_pdf
from .prefixes_helper import remove_name_prefix
from .ratchakitcha_scraper import get_ratchakitcha_data

PDF_DIR = "./pdf"

def convert_thai_to_arabic(text: str) -> str:
    return text.translate(str.maketrans("๐๑๒๓๔๕๖๗๘๙", "0123456789"))

def get_membership_update(start_date: str, stop_date: str="2026-12-01"):
    
    # Get all ratchakitcha within range
    ratchakitcha_data = get_ratchakitcha_data(start_date, stop_date)
    print(f"Total docs : {len(ratchakitcha_data)}")
    # Filter only membership docs
    membership_docs = [
        doc for doc in ratchakitcha_data
        if re.search(r"บัญชีรายชื่อ", doc['doctitle'])
    ]
    
    membership_update_data = []
    
    # Download PDF
    for doc in membership_docs:
        downloaded_pdf_path = download_pdf(
            url=doc['source_url'],
            dest_dir=PDF_DIR,
            filename=doc['pdf_file'],
        )
        full_text = read_pdf(str(downloaded_pdf_path))
        full_text = convert_thai_to_arabic(full_text)
        
        _update_data = {
            "name_leave": None,
            "name_join": None,
            "party": None,
            "list_number": None,
            "publish_date": doc['publishDate'],
            "doc_url": doc['source_url']
        }
        # Get leaving representative name
        name_leaving_match = re.search(r"บัดนี้\s?(.+?)\s?ได้มีหนังสือขอลาออก", full_text)
        if name_leaving_match:
            _update_data["name_leave"] = remove_name_prefix(name_leaving_match.group(1))
            
        # Get joining representative name
        name_joining_match = re.search(
            r"(.+?)\s?จำนวน\s?(\d+)\s?คน(.|\n)?(\d+)\s?(.+)", 
            full_text
        )
        if name_joining_match:
            _update_data["party"] = name_joining_match.group(1)
            _update_data["list_number"] = name_joining_match.group(4)
            _update_data["name_join"] = remove_name_prefix(name_joining_match.group(5))
            
        membership_update_data.append(_update_data)
    
    return membership_update_data