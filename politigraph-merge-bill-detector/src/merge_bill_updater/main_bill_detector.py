import asyncio
import time
from typing import Any

from poliquery import get_apollo_client, get_merge_events, update_bill

from .appoint_committee_event_detector import get_appoint_committee_event_doc


def update_main_bill_in_merge_events(
    merge_event_id: str|None,
    main_bill_id: str|None
):
    # Initiate client
    apollo_client = get_apollo_client()
    
    # Get merge event
    merge_event = next(iter(asyncio.run(get_merge_events(
        client=get_apollo_client(),
        fields=['id', 'total_merged_bills', 'bills { id links { note url } }', 'main_bill { id }'],
        params={
            'where': {
                'id': {
                    'eq': merge_event_id
                }
            }
        }
    ))), None)
    
    if not merge_event:
        raise ValueError("BillMergeEvent ID does not exist!!")
    
    # Check if main_bill_id in in this merge event bills
    print(f"Finding ID :{main_bill_id}\nin mergeEvents")
    if not main_bill_id in [b.get('id') for b in merge_event.get('bills', [])]:
        raise ValueError("Bill's ID not in BillMergeEvent!!")
    
    # Update main bill
    asyncio.run(update_bill(
        client=apollo_client,
        params={
            "where": {
                "id": {
                    "eq": main_bill_id
                }
            },
            "update": {
                "main_bill_merge_events": [
                {
                    "connect": [
                        {
                            "where": {
                                "node": {
                                    "id": {
                                        "eq": merge_event_id
                                    }
                                }
                            }
                        }
                    ]
                }
                ]
            }
        }
    ))
    
    # Update merged bill status
    merged_bill_ids = [
        bill['id'] for bill in merge_event.get('bills', []) if bill['id'] != main_bill_id
    ]
    asyncio.run(update_bill(
        client=apollo_client,
        params={
            "where": {
                "id": {
                    "in": merged_bill_ids
                }
            },
            "update": {
                "status": {
                    "set": "MERGED"
                }
            }
        }
    ))
    print("UPDATE SUCCESSFULLY!!")
    

def detect_main_bill(bill_list:list[dict[str, Any]]) -> list[dict[str, Any]]:
    
    # Scrape each bill
    appoint_url_list = [] # contain doc url from appoint committee event
    result_url_list = [] # contain doc url from result committee event
    for bill in bill_list:
        lis_url = next(iter(
            [l for l in bill.get('links', []) if l.get('note') == 'ระบบสารสนเทศด้านนิติบัญญัติ']
        ), {}).get('url')
        
        if not lis_url:
            raise ValueError(f"No link for bill : {bill.get('id')}")
        
        appoint_comm_url, result_comm_url = get_appoint_committee_event_doc(lis_url)
            
        appoint_url_list.append({
            'id': bill.get('id'),
            'title': bill.get('title'),
            'proposer': next(iter(bill.get('creators', [])), None),
            'is_main_bill': bool(appoint_comm_url),
            'doc_url': appoint_comm_url,
        })
        result_url_list.append({
            'id': bill.get('id'),
            'title': bill.get('title'),
            'proposer': next(iter(bill.get('creators', [])), None),
            'is_main_bill': bool(result_comm_url),
            'doc_url': result_comm_url,
        })
        
    # Return the one with only one doc, if exist
    for lst in (appoint_url_list, result_url_list):
        if sum(1 for u in lst if u.get('is_main_bill')) == 1:
            return lst

    return max(
        appoint_url_list, 
        result_url_list, 
        key=lambda l: sum(1 for d in l if d.get('doc_url') is not None)
    )

def check_and_update_merge_bills(merge_event_id: str|None=None) -> list[dict[str, Any]]:
    
    # Query merge event
    merge_events = asyncio.run(get_merge_events(
        client=get_apollo_client(),
        fields=['id', 'total_merged_bills', 'bills { id links { note url } }', 'main_bill { id }'],
        params=None
    ))
    failed_events = []
    
    # Update each merge events
    for merge_event in merge_events:
        # Check main bill
        if merge_event.get('main_bill'): # already got main bill
            continue
        
        # Get all bills
        bill_list = merge_event.get('bills', [])
        
        # Detect main bill
        print(f"Total bill in merge : {merge_event.get('total_merged_bills')}")
        checked_bills = detect_main_bill(bill_list)

        # Filter only main_bills
        main_bills = [
            bill for bill in checked_bills if bill.get('is_main_bill')
        ]
        
        # Check cases
        if len(main_bills) == 1: # found exactly 1 main bill -> Update
            # Update main bill
            print("UPDATE MAIN BILL...")
            update_main_bill_in_merge_events(
                merge_event_id=merge_event.get('id'),
                main_bill_id=main_bills[0].get('id')
            )
            time.sleep(1)
            print()
            continue
        elif len(main_bills) > 1: # found more than 1
            failed_events.append({
                'id': merge_event.get('id'),
                'total_merged_bills': merge_event.get('total_merged_bills'),
                'doc_url': main_bills[0].get('doc_url'),
                'checked_bills': checked_bills
            })
        
        # No main bill found -> ignore
        print()
    
    return failed_events
        