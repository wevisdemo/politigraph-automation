import re
from typing import Any, Literal

from bs4 import Tag

from .msbis_scraper import get_msbis_id
from .utilities import (
    clean_vote_text,
    convert_thai_date_to_universal,
    convert_thai_number_str_to_arabic,
    extract_vote_count_data,
)


def construct_info_data(info_text: str) -> dict[str, Any]:
    event_info = {}
    for info_a, info_b in zip(info_text.split("|"), info_text.split("|")[1:]):
        if ":" in info_a:
            info_key = re.sub(r":|\s+", "", info_a).strip()
            if ":" not in info_b: # matched info pair
                event_info[info_key] = info_b
                continue
            event_info[info_key] = None
            continue
        if ":" not in info_b:
            _new_data = event_info[info_key] + " " + info_b
            event_info[info_key] = _new_data.strip()
    return event_info

def scrape_bill_info(section_element: Tag) -> dict[str, Any]:
    
    # Get info table
    info_table = section_element.find('table')
    if not isinstance(info_table, Tag):
        return {}
    
    ### Construct info data ###
    info_text = ""
    for row in info_table.find_all('tr'):
        row_text = row.get_text(separator="|", strip=True)
        info_text += row_text + "|"

    event_info = construct_info_data(info_text)
            
    # Get parliament term
    parliament_term = int(event_info.get("ชุดที่", "0"))
    
    # Get proposer
    proposer = event_info.get("เสนอโดย", "")
    # Check creator_type
    if re.search(r'สมาชิกสภา|ผู้แทนราษฎร', proposer):
        creator_type = 'POLITICIAN'
    elif re.search(r'รัฐมนตรี|คณะรัฐมนตรี', proposer):
        creator_type = 'ASSEMBLY'
    elif re.search(r'ประชาชน|ประชาชนผู้มีสิทธิเลือกตั้ง', proposer):
        creator_type = 'PEOPLE'
    # Clean proposer
    proposer = re.sub(r"สมาชิกสภาผู้แทนราษฎร|\s+", " ", proposer).strip()
    
    # Get prime minister
    prime_minister = event_info.get("นายกรัฐมนตรี", None)
    
    # Get propose date string
    raw_date_string = event_info.get("ลงวันที่") or event_info.get("วันที่รับ")
    
    # Get Recipient name
    recipient = event_info.get("ผู้รับเรื่อง")

    # Convert the date if it was found, otherwise assign None
    proposed_date = convert_thai_date_to_universal(raw_date_string) if raw_date_string else None
    
    return {
        "parliament_term": parliament_term,
        "event_type": "GENERAL_INFO",
        "creator_type": creator_type,
        "proposer": proposer,
        "prime_minister": prime_minister,
        "proposal_date": proposed_date,
        "recipient": recipient,
    }
    
def scrape_co_proposer(section_element: Tag) -> dict[str, Any]:
    
    # Get info table
    co_proposer_table = section_element.find('table')
    
    co_proposer_list = []
    if isinstance(co_proposer_table, Tag):
        
        for co_proposer in co_proposer_table.find_all('tr'):
            row_text = co_proposer.get_text(separator="|", strip=True)
            
            if not re.search(r"^\d+", row_text) or re.search(r"^1(?!\d)", row_text): # if it is header row or first name
                continue
            
            # Get name & party's name
            _co_propose_text_data = row_text.split("|")
            name = _co_propose_text_data[1]
            party_name = ""
            if len(_co_propose_text_data) >= 3:
                party_name = _co_propose_text_data[2]
            
            co_proposer_list.append({
                'name': name,
                'party_name': party_name
            })
    
    return {
        'event_type': "CO_PROPOSER",
        'co_proposer': co_proposer_list
    }
    
def scrape_representatives_vote_event(section_element: Tag, vote_session: int=1) -> dict[str, Any]:
    
    # Get info table
    info_table = section_element.find('tbody')
    if not isinstance(info_table, Tag):
        return {
            "event_type": "VOTE_EVENT",
        }
    
    _title_txt = f"MP_{vote_session}"
    # print("".join(['=' for _ in range(20)]), _title_txt, "".join(['=' for _ in range(20)]))
    
    ### Construct info text data ###
    info_text = ""
    for row in info_table.find_all('tr', recursive=False):
        row_text = row.get_text(separator="|", strip=True)
        info_text += row_text + "|"
    
    # Clean info text to get only vote date
    info_text = re.sub(r"(^.+?\|)?(.?ที่ประชุมพิจารณา(.|\n)*$)", r"\g<2>", info_text)
    
    ### Construct info data ###
    event_info = construct_info_data(info_text)
    
    # Get vote result
    vote_result = event_info.get("มติ", "")
    
    # Extract vote count data
    vote_text = event_info.get("คะแนนเสียง", "")
    vote_text = clean_vote_text(vote_text)
    vote_count_data = extract_vote_count_data(
        vote_text=vote_text,
        vote_result=vote_result
    )
        
    # Get msbis info
    term = event_info.get("ชุดที่", None)
    issue_year = event_info.get("ปีที่", None)
    session = event_info.get("สมัย", None)
    
    issue_number = event_info.get("ครั้งที่", None)
    
    # Get msbis id
    msbis_id = get_msbis_id(
        term=term,
        issue_year=issue_year,
        session=session,
        issue_number=issue_number,
    )
        
    # Get & Convert vote date
    raw_vote_date = event_info.get("วันที่", "")
    vote_date = convert_thai_date_to_universal(raw_vote_date)
    
    event_data = {
        "event_type": "VOTE_EVENT",
        "classification": f"MP_{vote_session}",
        "msbis_id": msbis_id,
        "start_date": vote_date,
        "end_date": vote_date,
        "result": vote_result,
        "vote_count": vote_count_data,
        "session_year": issue_year,
        "session_number": issue_number,
        "session_type": session,
    }
    
    # Flatten vote count data for compare when checking for update
    for vote_type, count in vote_count_data.items():
        event_data[vote_type] = count
        
    # import json
    # print(json.dumps(event_data, indent=2, ensure_ascii=False))
    
    # print("".join(['=' for _ in range(42 + len(_title_txt))]))
    
    return event_data

def scrape_representatives_mp_2(section_element: Tag) -> dict[str, Any]:
    
    # Get info table
    info_table = section_element.find('tbody')
    if not isinstance(info_table, Tag):
        return {
            "event_type": "VOTE_EVENT",
        }
    
    ### Construct info text data ###
    info_text = ""
    for row in info_table.find_all('tr', recursive=False):
        row_text = row.get_text(separator="|", strip=True)
        info_text += row_text + "|"
    
    # Clean info text to get only vote date
    info_text = re.sub(r"(^.+?\|)?(.?ที่ประชุมพิจารณา(.|\n)*$)", r"\g<2>", info_text)
    
    ### Construct info data ###
    event_info = construct_info_data(info_text)
    
    # Get msbis info
    issue_year = event_info.get("ปีที่", None)
    session = event_info.get("สมัย", None)
    issue_number = event_info.get("ครั้งที่", None)
    
    # Get & Convert vote date
    raw_vote_date = event_info.get("วันที่", "")
    vote_date = convert_thai_date_to_universal(raw_vote_date)
    
    # Get result
    budget_involvement = event_info.get('ร่างฯที่คณะกรรมาธิการแก้ไข', "")
    vote_result = budget_involvement
    
    event_data = {
        "event_type": "VOTE_EVENT",
        "classification": "MP_2",
        "start_date": vote_date,
        "end_date": vote_date,
        "result": vote_result,
        "session_year": issue_year,
        "session_number": issue_number,
        "session_type": session,
    }
    
    report_links = info_table.find_all('a')
    links_data = []
    for link in report_links:
        links_data.append({
            'note': link.get_text(strip=True),
            'url': link['href'] # type: ignore
        })
        
    event_data['links'] = links_data
    
    return event_data
    
def scrape_senates_vote_event(section_element: Tag, vote_session: int=1) -> dict[str, Any]:
    
    # Get info table
    info_table = section_element.find('tbody')
    if not isinstance(info_table, Tag):
        return {
            "event_type": "VOTE_EVENT",
        }
        
    _title_txt = f"SENATE_{vote_session}"
    
    # print("".join(['=' for _ in range(20)]), _title_txt, "".join(['=' for _ in range(20)]))
        
    ### Construct info text data ###
    info_text = ""
    for row in info_table.find_all('tr', recursive=False):
        row_text = row.get_text(separator="|", strip=True)
        info_text += row_text + "|"
    
    # Clean info text to get only vote date
    info_text = re.sub(r"(^.+?\|)?(.?ที่ประชุมพิจารณา(.|\n)*$)", r"\g<2>", info_text)
    
    ### Construct info data ###
    event_info = construct_info_data(info_text)
    
    # Clean vote text before parse to extract with function
    vote_count_data = {}
    vote_text = event_info.get("คะแนนเสียง", None)
    if vote_text:
        # Clean text
        vote_text = clean_vote_text(vote_text)
        
        # Extract vote count data
        vote_count_data = extract_vote_count_data(
            vote_text=vote_text,
            # vote_option_index=vote_option_index
        )
    
    # Get vote result
    result_titles = [
        'มติ', 'การพิจารณาของวุฒิสภา'
    ]
    vote_result = None
    for _title in result_titles:
        vote_result = event_info.get(_title, "")
        if vote_result:
            break
        
    # Get session identifier
    session = event_info.get("สมัย", None)
    
    issue_number = event_info.get("ครั้งที่", None)
    
    # Get & Convert vote date
    raw_vote_date = event_info.get("วันที่", None)
    vote_date = None
    if raw_vote_date:
        vote_date = convert_thai_date_to_universal(raw_vote_date)
    
    result_event_data = {
        "event_type": "VOTE_EVENT",
        "classification": f"SENATE_{vote_session}",
        "start_date": vote_date,
        "end_date": vote_date,
        "result": vote_result,
        "vote_count": vote_count_data,
        # Senate do not have session year data due to different length in term
        "session_number": issue_number,
        "session_type": session,
    }
    
    # Flatten vote count data for compare when checking for update
    for vote_type, count in vote_count_data.items():
        result_event_data[vote_type] = count
    
    report_links = info_table.find_all('a')
    links_data = []
    for link in report_links:
        links_data.append({
            'note': link.get_text(strip=True),
            'url': link['href'] # type: ignore
        })
        
    result_event_data['links'] = links_data
    
    return result_event_data

def scrape_royal_assent(section_element: Tag) -> dict[str, Any]:
    # Get info table
    info_table = section_element.find('tbody')
    if not isinstance(info_table, Tag):
        return {}
    
    ### Construct info data ###
    info_text = ""
    for row in info_table.find_all('tr'):
        row_text = row.get_text(separator="|", strip=True)
        info_text += row_text + "|"

    event_info = construct_info_data(info_text)
    
    # Get royal assent result
    royal_assent_result = event_info.get("พระบรมราชวินิจฉัย", None)
    
    return {
        "event_type": "ROYAL_ASSENT",
        "result": royal_assent_result
    }
    
def scrape_enact_event(section_element: Tag) -> dict[str, Any]:
    # Get info table
    info_table = section_element.find('tbody')
    if not isinstance(info_table, Tag):
        return {}
    
    ### Construct info data ###
    info_text = ""
    for row in info_table.find_all('tr'):
        row_text = row.get_text(separator="|", strip=True)
        info_text += row_text + "|"

    event_info = construct_info_data(info_text)
    
    # Get bill's final title
    final_name_titles = [
        'พระราชบัญญัติรัฐธรรมนูญ',
        'ชื่อพระราชบัญญัติงบประมาณรายจ่ายประจำปีงบประมาณ', # พรบ งบ
        'ชื่อที่ใช้เป็นกฎหมาย', # พระราชกำหนด
    ]
    final_title = None
    for _title in final_name_titles:
        final_title = event_info.get(_title, None)
        if final_title:
            final_title = convert_thai_number_str_to_arabic(final_title)
            break
    
    # Get enact date
    enacted_date_string = event_info.get("วันที่", None)
    enacted_date = None
    if enacted_date_string:
        enacted_date = convert_thai_date_to_universal(enacted_date_string)
        
    # Get official report pdf link
    report_link = info_table.find('a')
    announcement_report_link = None
    if report_link:
        announcement_report_link = report_link['href'] # type: ignore
    
    result_event_data = {
        "event_type": "ENACT",
        "start_date": enacted_date,
        "title": final_title,
        "announcement_report_link": announcement_report_link,
    }
    
    return result_event_data

def scrape_reject_event(section_element: Tag, default_reject_reason: str="") -> dict[str, Any]:
    # Get info table
    info_table = section_element.find('tbody')
    if not isinstance(info_table, Tag):
        return {}
    
    _title_txt = "REJECT"
    
    ### Construct info data ###
    info_text = ""
    for row in info_table.find_all('tr'):
        row_text = row.get_text(separator="|", strip=True)
        info_text += row_text + "|"

    event_info = construct_info_data(info_text)
    
    # Get reject reason
    reject_reason = event_info.get("เหตุผล", None)
    if not reject_reason:
        reject_reason = event_info.get("หมายเหตุ", None)
    
    result_event_data = {
        "event_type": "REJECT",
        "reject_reason": reject_reason if reject_reason else default_reject_reason,
    }

    return result_event_data

def scrape_merge_event(section_element: Tag) -> dict[str, Any]:
    # Get info table
    info_table = section_element.find('table')
    if not isinstance(info_table, Tag):
        return {}
    
    # Extract table data to dict
    merged_bills = []
    merged_bill_table_element = info_table.find('tbody').find_all('tr', recursive=False) # type: ignore
    for tr_row in merged_bill_table_element: 
        
        row_data = tr_row.find_all('td')  # type: ignore
        if not row_data:
            continue
        
        # Get acceptance number
        acceptance_number = row_data[1].get_text(strip=True)
        # Get lis_id
        # Check a element
        a_element = row_data[-1].find('a')  # type: ignore
        if not a_element:
            continue
        sub_url = a_element['href']  # type: ignore
        lis_id = re.search(r"DOC_ID\=(\d+)", sub_url).group(1)  # type: ignore
        
        merged_bills.append({
            'acceptance_number': acceptance_number,
            'sub_url': sub_url,
            'lis_id': int(lis_id)
        })
        
    result_event_data = {
        "event_type": "MERGE",
        "merged_bills": merged_bills,
        "total_merged_bills": len(merged_bill_table_element) + 1 # add +1 for the bill that got scraped
    }
        
    # print("".join(['=' for _ in range(42 + len(_title_txt))]))
    return result_event_data

def scrape_joint_mp_vote_event(
    section_element: Tag, 
    classification: Literal['MP_AMEND', 'JOINT_COMMITEE_MP']='MP_AMEND'
) -> dict[str, Any]:
    
    # Get info table
    info_table = section_element.find('tbody')
    if not isinstance(info_table, Tag):
        return {
            "event_type": "VOTE_EVENT",
        }
    
    ### Construct info text data ###
    info_text = ""
    for row in info_table.find_all('tr', recursive=False):
        row_text = row.get_text(separator="|", strip=True)
        info_text += row_text + "|"
    
    # Clean info text to get only vote date
    info_text = re.sub(r"(^.+?\|)?(.?ที่ประชุมพิจารณา(.|\n)*$)", r"\g<2>", info_text)
    
    ### Construct info data ###
    event_info = construct_info_data(info_text)
    
    # Get vote result
    vote_result = event_info.get("มติ", "")
        
    # Get msbis info
    term = event_info.get("ชุดที่", None)
    issue_year = event_info.get("ปีที่", None)
    session = event_info.get("สมัย", None)
    
    issue_number = event_info.get("ครั้งที่", None)
    
    # Get msbis id
    msbis_id = get_msbis_id(
        term=term,
        issue_year=issue_year,
        session=session,
        issue_number=issue_number,
    )
        
    # Get & Convert vote date
    raw_vote_date = event_info.get("วันที่", "")
    vote_date = convert_thai_date_to_universal(raw_vote_date)
    
    event_data = {
        "event_type": "VOTE_EVENT",
        "classification": classification,
        "msbis_id": msbis_id,
        "start_date": vote_date,
        "end_date": vote_date,
        "result": vote_result,
        "session_year": issue_year,
        "session_number": issue_number,
        "session_type": session,
    }
    
    report_links = info_table.find_all('a')
    links_data = []
    for link in report_links:
        links_data.append({
            'note': link.get_text(strip=True),
            'url': link['href'] # type: ignore
        })
        
    event_data['links'] = links_data
    
    return event_data

def scrape_joint_senate(section_element: Tag) -> dict[str, Any]:
    
    # Get info table
    info_table = section_element.find('tbody')
    if not isinstance(info_table, Tag):
        return {
            "event_type": "VOTE_EVENT",
        }
        
    ### Construct info text data ###
    info_text = ""
    for row in info_table.find_all('tr', recursive=False):
        row_text = row.get_text(separator="|", strip=True)
        info_text += row_text + "|"
    
    # Clean info text to get only vote date
    info_text = re.sub(r"(^.+?\|)?(.?ที่ประชุมพิจารณา(.|\n)*$)", r"\g<2>", info_text)
    
    ### Construct info data ###
    event_info = construct_info_data(info_text)
    
    # Clean vote text before parse to extract with function
    vote_count_data = {}
    vote_text = event_info.get("คะแนนเสียง", None)
    if vote_text:
        # Clean text
        vote_text = clean_vote_text(vote_text)
        
        # Extract vote count data
        vote_count_data = extract_vote_count_data(
            vote_text=vote_text,
        )
    
    # Get vote result
    result_titles = [
        'มติ', 'การพิจารณาของวุฒิสภา'
    ]
    vote_result = None
    for _title in result_titles:
        vote_result = event_info.get(_title, "")
        if vote_result:
            break
        
    # Get session identifier
    session = event_info.get("สมัย", None)
    
    issue_number = event_info.get("ครั้งที่", None)
    
    # Get & Convert vote date
    raw_vote_date = event_info.get("วันที่", None)
    vote_date = None
    if raw_vote_date:
        vote_date = convert_thai_date_to_universal(raw_vote_date)
    
    result_event_data = {
        "event_type": "VOTE_EVENT",
        "classification": "JOINT_COMMITEE_SENATE",
        "start_date": vote_date,
        "end_date": vote_date,
        "result": vote_result,
        "vote_count": vote_count_data,
        # Senate do not have session year data due to different length in term
        "session_number": issue_number,
        "session_type": session,
    }
    
    # Flatten vote count data for compare when checking for update
    for vote_type, count in vote_count_data.items():
        result_event_data[vote_type] = count
    
    report_links = info_table.find_all('a')
    links_data = []
    for link in report_links:
        links_data.append({
            'note': link.get_text(strip=True),
            'url': link['href'] # type: ignore
        })
        
    result_event_data['links'] = links_data
    
    return result_event_data

def scrape_mp_override(section_element: Tag) -> dict[str, Any]:
    # Get info table
    info_table = section_element.find('tbody')
    if not isinstance(info_table, Tag):
        return {
            "event_type": "VOTE_EVENT",
        }
    
    ### Construct info text data ###
    info_text = ""
    for row in info_table.find_all('tr', recursive=False):
        row_text = row.get_text(separator="|", strip=True)
        info_text += row_text + "|"
    
    # Clean info text to get only vote date
    info_text = re.sub(r"(^.+?\|)?(.?ที่ประชุมพิจารณา(.|\n)*$)", r"\g<2>", info_text)
    
    ### Construct info data ###
    event_info = construct_info_data(info_text)
    
    # Get vote result
    vote_result = event_info.get("มติ", "")
        
    # Get msbis info
    term = event_info.get("ชุดที่", None)
    issue_year = event_info.get("ปีที่", None)
    session = event_info.get("สมัย", None)
    
    issue_number = event_info.get("ครั้งที่", None)
    
    # Get msbis id
    msbis_id = get_msbis_id(
        term=term,
        issue_year=issue_year,
        session=session,
        issue_number=issue_number,
    )
        
    # Get & Convert vote date
    raw_vote_date = event_info.get("วันที่", "")
    vote_date = convert_thai_date_to_universal(raw_vote_date)
    
    event_data = {
        "event_type": "VOTE_EVENT",
        "classification": "MP_OVERRIDE",
        "msbis_id": msbis_id,
        "start_date": vote_date,
        "end_date": vote_date,
        "result": vote_result,
        "session_year": issue_year,
        "session_number": issue_number,
        "session_type": session,
    }
    
    report_links = info_table.find_all('a')
    links_data = []
    for link in report_links:
        links_data.append({
            'note': link.get_text(strip=True),
            'url': link['href'] # type: ignore
        })
        
    event_data['links'] = links_data
    
    return event_data

event_scraper_dispatcher = {
    # General bill's info
    'ข้อมูลกลุ่มงานบริหารทั่วไปและสารบรรณ สำนักบริหารงานกลาง (สผ.)': scrape_bill_info,
    
    # Co-proposer info
    'ข้อมูลการตรวจสอบร่างพระราชบัญญัติ': scrape_co_proposer,
    
    # Vote MP_1
    'ข้อมูลการพิจารณาของสภาผู้แทนราษฎร วาระที่ 1': lambda section_element:
        scrape_representatives_vote_event(section_element, vote_session=1),
    'ข้อมูลพิจารณาของสภาผู้แทนราษฎร วาระที่ 1': lambda section_element:
        scrape_representatives_vote_event(section_element, vote_session=1),
    'ข้อมูลการพิจารณาร่างฯ ของรัฐสภา วาระที่ 1': lambda section_element:
        scrape_representatives_vote_event(section_element, vote_session=1), 
    # Vote MP_1 for EMERGENCY_DECREE
    'ข้อมูลการพิจารณาของสภาผู้แทนราษฎร': lambda section_element:
        scrape_representatives_vote_event(section_element, vote_session=1), 
    
    # Vote MP_2
    'ข้อมูลการพิจารณาของสภาผู้แทนราษฎร วาระที่ 2': lambda section_element:
        scrape_representatives_mp_2(section_element),
                   
    # Vote MP_3
    'ข้อมูลการพิจารณาของสภาผู้แทนราษฎร วาระที่ 3': lambda section_element:
        scrape_representatives_vote_event(section_element, vote_session=3),
    'ข้อมูลพิจารณาของสภาผู้แทนราษฎร วาระที่ 3': lambda section_element:
        scrape_representatives_vote_event(section_element, vote_session=3),
    'ข้อมูลการพิจารณาร่างฯ ของรัฐสภา วาระที่ 3': lambda section_element:
        scrape_representatives_vote_event(section_element, vote_session=3),
    
    # Vote SENATE_1
    'ข้อมูลการพิจารณาของวุฒิสภา วาระที่ 1': lambda section_element:
        scrape_senates_vote_event(section_element, vote_session=1),
    'ข้อมูลวุฒิสภาพิจารณาและลงมติ': lambda section_element:
        scrape_senates_vote_event(section_element, vote_session=1), # พรบ งบ
    # Vote SENATE_1 for EMERGENCY_DECREE
    'ข้อมูลวุฒิสภาพิจารณา': lambda section_element:
        scrape_senates_vote_event(section_element, vote_session=1), # พระราชกำหนด
        
    # Vote SENATE_3
    'ข้อมูลการพิจารณาของวุฒิสภา วาระที่ 3': lambda section_element:
        scrape_senates_vote_event(section_element, vote_session=3),
        
    # Royal Assent
    'ข้อมูลผลการนำขึ้นทูลเกล้าทูลกระหม่อมถวาย': scrape_royal_assent,
    
    # Enact
    'ข้อมูลการประกาศเป็นกฎหมาย': scrape_enact_event,
    'ข้อมูลประกาศในราชกิจจานุเบกษา': scrape_enact_event, # พรบ งบ
    'ข้อมูลการประกาศอนุมัติ พระราชกำหนด': scrape_enact_event, # พระราชกำหนด
    
    # Reject
    'ข้อมูลร่างตกไป': scrape_reject_event,
    'ข้อมูลไม่เข้าสู่กระบวนการพิจารณา': lambda section_element:
        scrape_reject_event(section_element, default_reject_reason='ไม่เข้าสู่กระบวนการพิจารณา'), # ไม่เข้าสู่กระบวนการพิจารณา
    
    # Merge
    'ข้อมูลการพิจารณาร่างพระราชบัญญัติ เป็นร่างหลัก': scrape_merge_event,
    
    # MP Amend
    'ข้อมูลวุฒิสภาแก้ไขเพิ่มเติมร่างพระราชบัญญัติ': 
        lambda section_element: scrape_joint_mp_vote_event(section_element, "MP_AMEND"),
    # JOINT_COMMITEE_MP
    'ข้อมูลมติของสภาผู้แทนราษฎร': 
        lambda section_element: scrape_joint_mp_vote_event(section_element, "JOINT_COMMITEE_MP"),
    # JOINT_COMMITEE_SENATE
    'ข้อมูลมติของวุฒิสภา': scrape_joint_senate,
    # MP_OVERRIDE
    'ข้อมูลสภาใดสภาหนึ่งไม่เห็นชอบ': scrape_mp_override,
} 
