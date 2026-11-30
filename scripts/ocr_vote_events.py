import asyncio
import json
import re
from pathlib import Path

from poliquery import create_vote_event, get_apollo_client, get_organizations
from vote_doc_vision import get_vote_log_object
from vote_log_manager import add_votes, clean_votes_df

PDF_DIR = Path(__file__).resolve().parent.parent / 'pdf'
VOTE_EVENT_FILE_PATH = "vote_docs.json"

def get_parliament_id(vote_date: str) -> str|None:
    
    get_representative_param = {
        "where": {
            "classification": {
                "eq": "HOUSE_OF_REPRESENTATIVE"
            },
            "founding_date": {
                "lte": vote_date
            },
            "OR": [
                {
                    "dissolution_date": {
                        "gte": vote_date
                    }
                },
                {
                    "dissolution_date": {
                        "eq": None
                    }
                }
            ]
        }
    }
    result = asyncio.run(get_organizations(
        client=get_apollo_client(),
        fields=['id'],
        params=get_representative_param
    ))
    
    if result:
        # print(result)
        return result[0]['id'] # type: ignore

def main():
    
    with open("vote_docs.json", "r") as f:
        vote_events = json.load(f)
        
    for vote_event in vote_events:
        pdf_path = vote_event.get('file_path')
        pdf_link = vote_event.get('url')
        vote_log = get_vote_log_object(pdf_path)
        
        print(vote_log.get_title())
        print(vote_log.get_classification())
        print()
        
        vote_log.get_votes()
        
        # Check classification
        if not re.search(r"MP\_(1|2|3)", vote_log.get_classification()):
            continue

        # Vote count
        vote_count = vote_log.get_vote_count()
        
        # Create new voteEvent
        create_new_vote_event_param = {
            "input": [
                {
                    "title": vote_log.get_title(),
                    "classification": vote_log.get_classification(),
                    "msbis_id": vote_event['msbis_id'],
                    "start_date": vote_log.get_start_date(),
                    "end_date": vote_log.get_start_date(),
                    "agree_count": vote_count.get('agree_count'),
                    "disagree_count": vote_count.get('disagree_count'),
                    "abstain_count": vote_count.get('abstain_count'),
                    "novote_count": vote_count.get('novote_count'),
                    "publish_status": "ERROR",
                    "organizations": {
                        "connect": [
                            {
                                "where": {
                                    "node": {
                                        "id": {
                                            "eq": get_parliament_id(vote_date=vote_log.get_start_date()) # TODO: connect to latest parliament
                                        }
                                    }
                                }
                            }
                        ]
                    },
                    "links": {
                        "create": [
                            {
                                "node": {
                                    "note": "ใบประมวลผลการลงมติ",
                                    "url": pdf_link
                                }
                            }
                        ]
                    }
                }
            ]
        }

        # Create new VoteEvent
        result = asyncio.run(create_vote_event(
            client=get_apollo_client(),
            params=create_new_vote_event_param
        ))

        vote_events = result['createVoteEvents']['voteEvents']
        vote_event_id = vote_events[0]['id']
        print(f"create new VoteEvent ID : {vote_event_id}")
        
        votes = clean_votes_df(vote_log.get_votes_df())

        # OCR and add votes
        add_votes(
            vote_event_id=vote_event_id,
            votes=votes
        )
        
if __name__ == "__main__":
    main()
