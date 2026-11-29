import asyncio
import os
import re
from pathlib import Path
from urllib.parse import unquote, urlparse

import requests
from msbis_scraper import get_vote_doc_links
from poliquery import get_apollo_client, get_vote_events

PDF_DIR = Path(__file__).resolve().parent.parent / 'pdf'

def download_pdf(url, output_path:Path|str=""):
    print(url)
    drive_match = re.search(r"(?:/file/d/|id=)([a-zA-Z0-9_-]+)", url)
    session = requests.Session()
    
    output_path = str(output_path)
    
    if drive_match:
        file_id = drive_match.group(1)
        download_url = f"https://drive.google.com/uc?export=download&id={file_id}"
        response = session.get(download_url, stream=True)
        
        for key, value in response.cookies.items():
            if key.startswith("download_warning"):
                response = session.get(download_url, params={"confirm": value}, stream=True)
                break
    else:
        response = session.get(url, stream=True)
        
    response.raise_for_status()
    
    if not output_path.lower().endswith('.pdf'):
        filename = None
        cd = response.headers.get('content-disposition')
        
        if cd:
            fname_match = re.search(r'filename\*?=["\']?(?:UTF-\d\'\')?([^;"\'\n\r]+)', cd, re.IGNORECASE)
            if fname_match:
                filename = unquote(fname_match.group(1))
                
        if not filename:
            filename = os.path.basename(unquote(urlparse(url).path))
            if not filename:
                import uuid
                generated_uuid = uuid.uuid5(uuid.NAMESPACE_DNS, url)
                filename = f"{generated_uuid}.pdf"
                
        if not filename.lower().endswith('.pdf'):
            filename += ".pdf"
            
        output_path = os.path.join(output_path, filename)
        
    with open(output_path, "wb") as f:
        for chunk in response.iter_content(chunk_size=8192):
            if chunk:
                f.write(chunk)
                
    return output_path

def get_latest_msbis_id() -> int:
    query_params = {
        "sort": [
            {
                "msbis_id": "DESC"
            }
        ],
        "limit": 1,
        "where": {
            "msbis_id": {
                "gt": 0
            }
        }
    }
    result = asyncio.run(get_vote_events(
        client=get_apollo_client(),
        fields=['id', 'msbis_id'],
        params=query_params)
    )
    return result[0]['msbis_id']

def main():
    
    # ===== MSBIS Scraper =====
    # Get latest msbis_id from politigraph
    latest_msbis=get_latest_msbis_id()
    
    # Scrape vote docs from msbis website
    vote_docs = get_vote_doc_links(
        parliament_term=27,
        latest_msbis=latest_msbis
    )
    vote_docs.sort(key=lambda v: v['msbis_id'])
    
    # Download pdf
    os.makedirs(PDF_DIR, exist_ok=True)
    for doc in vote_docs:
        url = doc['url']
        downloaded_pdf_path = download_pdf(
            url=url,
            output_path=str(PDF_DIR)
        )
        doc['file_path'] = downloaded_pdf_path
    
    # Save info to json
    import json
    with open("vote_docs.json", "w") as f:
        json.dump(vote_docs, f, indent=4, ensure_ascii=False)

if __name__ == "__main__":
    main()
