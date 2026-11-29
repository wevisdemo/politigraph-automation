import re
import time

import requests
from bs4 import BeautifulSoup
from requests import Response

from .constants import (
    MEETING_PAGE_BASE_URL,
    MSBIS_BASE_URL,
    MSBIS_LIST_URL,
    MSBIS_RESULT_OFFSET,
)


def request_page(url: str, params: dict) -> Response|None:
    
    _i = 0
    while _i < 5:
        try:
            response = requests.get(url, params=params)
            if response.status_code == 200:
                return response
        except Exception: # noqa: BLE001
            _i += 1
            time.sleep(30)

def get_msbis_pages(
    parliament_term: int,
    latest_msbis: int=0
) -> list[dict]:
    
    payload = {
        "ids": 1,
        "id": 1,
        "level": 6,
        "keyword": f"+government%3A{parliament_term}",
        "offset": 0,
    }
    
    total_meeting_left = 0
    page_count = 1
    
    msbis_pages = []
    
    while total_meeting_left >= 0:

        response = request_page(MSBIS_LIST_URL, params=payload)
        assert response
        soup = BeautifulSoup(response.text, "html.parser")
        
        # Get Total search results
        result_count = soup.find(string=re.compile(r"จากผลการค้นหาทั้งหมด"))
        assert result_count, "Failed to get search results"
        
        if page_count <= 1:
            search_result_text = re.sub(r"\<.+?\>", "", result_count.parent.decode()) # type: ignore
            
            total_search_result = re.search(r"จากผลการค้นหาทั้งหมด(?:\s+)?(\d+)", search_result_text)
            if total_search_result:
                total_meeting_left = int(total_search_result.group(1))
                print("Total search result :", total_meeting_left)
        
        meeting_info_links = soup.find_all('a', string=re.compile(r"เอกสาร.+ทั้งหมด"))
        
        # Construct msbis page obj
        _msbis_link = [
            {
                'msbis_id': int(re.search(r"m\_id\=(\d+)", l['href']).group(1)), # type: ignore
                'url': MSBIS_LIST_URL + str(l['href'])
            }
            for l in meeting_info_links
        ]
        
        msbis_pages.extend([
            ml for ml in _msbis_link if ml['msbis_id'] > latest_msbis
        ])
        if any(ml['msbis_id'] <= latest_msbis for ml in _msbis_link):
            break
        
        payload["offset"] = payload["offset"] + MSBIS_RESULT_OFFSET
        total_meeting_left -= MSBIS_RESULT_OFFSET
        page_count += 1
        time.sleep(3)
    
    print(f"Total page after msbis_id {latest_msbis} : {len(msbis_pages)}")
        
    return msbis_pages

def get_pdf_link_from_page(
    msbis_id: int
) -> list[str]:
    
    # Request page
    params = {
        "mid": msbis_id
    }
    response = request_page(MEETING_PAGE_BASE_URL, params=params)
    assert response
    response.encoding = "utf-8"
    soup = BeautifulSoup(BeautifulSoup(response.content, "html.parser").decode(), "html.parser")
    
    # Get vote doc links
    pdf_links = []
    for link_element in soup.find_all('a'):
        _txt = link_element.get_text(strip=True)
        _url = link_element.get('href')
        if (not _url) or (not _url.endswith(".pdf")): # type: ignore
            continue
        if re.search(r"ผล.+ลง(มติ|คะแนน)", _txt):
            pdf_links.append(_url)
    
    return pdf_links

def get_vote_doc_links(
    parliament_term: int,
    latest_msbis: int=0
) -> list[dict]:
    
    msbis_pages = get_msbis_pages(
        parliament_term=parliament_term,
        latest_msbis=latest_msbis
    )
    
    # pdf_links = get_pdf_link_from_page(4559)
    vote_docs = []
    for page in msbis_pages:
        msbis_id = page['msbis_id']
        pdf_links = get_pdf_link_from_page(msbis_id)
        vote_docs.extend([
            {
                'msbis_id': msbis_id,
                'url': MSBIS_BASE_URL + re.sub(r".+?(?=\/download)", "", link)
            }
            for link in pdf_links
        ])
        time.sleep(3)
    
    return vote_docs
