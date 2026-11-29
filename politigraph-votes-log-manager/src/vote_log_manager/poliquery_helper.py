import asyncio
import time

from cachetools import TTLCache, cached
from poliquery import (
    get_apollo_client,
    get_organizations,
    get_persons,
    get_votes,
    update_vote_event,
)


@cached(cache=TTLCache(maxsize=1024, ttl=300))
def get_political_parties() -> list[dict]:
    
    # Construct params
    params = {
        "where": {
            "classification": {
                "eq": "POLITICAL_PARTY"
            }
        }
    }
    
    political_parties = asyncio.run(get_organizations(
        client=get_apollo_client(),
        fields=[
            "id", "name"
        ],
        params=params
    ))
    
    return political_parties

@cached(cache=TTLCache(maxsize=1024, ttl=300))
def get_politician_prefixes() -> list[str]:
    
    prefixes = []
    
    get_prefix_params = {
        "where": {
            "NOT": {
                "prefix": {
                    "in": prefixes
            }
            }
        }
    }
    
    _i = 0
    result_prefixes = []
    while _i < 5 and len(result_prefixes) > 0:
        result = asyncio.run(get_persons(
            client=get_apollo_client(),
            fields=['prefix'],
            params=get_prefix_params
        ))
        result_prefixes = [
            p['prefix'] for p in result
        ]
        print(result_prefixes)
        prefixes.extend(list(set(result_prefixes)))
        _i += 1
        
    return prefixes

@cached(cache=TTLCache(maxsize=1024, ttl=300))
def get_representative_members(parliament_term: int|None=None) -> list[dict]:
    
    if not parliament_term:
        # if parliament_term is None; get latest parliament term
        parliament_params = {
            "where": {
                "classification": {
                    "eq": "HOUSE_OF_REPRESENTATIVE"
                }
            },
            "sort": [
                {
                    "id": "DESC"
                }
            ]
        }
        parliaments = asyncio.run(get_organizations(
            client=get_apollo_client(),
            fields=['id', 'term'],
            params=parliament_params
        ))
        latest_parliament_id = parliaments[0]['id']
    else:
        latest_parliament_id = f"สภาผู้แทนราษฎร-{parliament_term}"
    
    repr_params = {
        "where": {
            "memberships": {
                "some": {
                    "post": {
                        "role": {
                            "contains": "สมาชิกสภาผู้แทนราษฎร"
                        },
                        "organization": {
                            "id": {
                                "eq": latest_parliament_id
                            }
                        }
                    }
                }
            }
        }
    }
    
    representative_members = asyncio.run(get_persons(
        client=get_apollo_client(),
        fields=['id', 'prefix', 'name'],
        params=repr_params
    ))
    
    return representative_members

@cached(cache=TTLCache(maxsize=1024, ttl=300))
def get_politician_name_index(vote_event_id: str) -> dict[str, dict]:
    
    # Get parliament ID of voteEvent
    get_parliament_params = {
        "where": {
            "classification": {
                "in": [
                    "HOUSE_OF_REPRESENTATIVE",
                    "HOUSE_OF_SENATE"
                ]
            },
            "events": {
                "some": {
                    "id": {
                        "eq": vote_event_id
                    }
                }
            }
        }
    }
    
    houses = asyncio.run(get_organizations(
        client=get_apollo_client(),
        fields=[
            "id", "name"
        ],
        params=get_parliament_params
    ))
    
    # Get politician name index
    houses_ids = [h['id'] for h in houses]
    people_params = {
        "where": {
            "memberships": {
                "some": {
                    "post": {
                        "organization": {
                            "id": {
                                "in": houses_ids
                            }
                        }
                    }
                }
            }
        }
    }
    
    politicians = asyncio.run(get_persons(
        client=get_apollo_client(),
        fields=['id', 'prefix', 'name'],
        params=people_params
    ))
    
    return {
        p['name']: p for p in politicians
    }

def add_votes_to_vote_event(
    vote_event_id: str,
    vote_logs: list[dict], # type: ignore
    batch_max: int=10
):
    
    create_vote_param_list = []
    # Create param for each vote
    for vote in vote_logs:
        create_vote_param_list.append({
            "node": {
                "vote_order": vote.get('ลำดับที่'),
                "badge_number": vote.get('เลขที่บัตร'),
                "voter_name_raw": vote.get('ชื่อ - สกุล'),
                "voter_affiliation_raw": vote.get('ชื่อสังกัด'),
                "option": vote.get('ผลการลงคะแนน'),
            }
        })
        
    # Split votes into chunks
    chunks = [create_vote_param_list[i:i + batch_max] for i in range(0, len(create_vote_param_list), batch_max)]
    for create_vote_params in chunks:
        update_vote_event_param = {
            "where": {
                "id": {
                    "eq": vote_event_id
                }
            },
            "update": {
                "votes": [
                    {
                        "create": create_vote_params
                    }
                ]
            }
        }
        
        asyncio.run(update_vote_event(
            client=get_apollo_client(),
            params=update_vote_event_param
        ))
        time.sleep(0.2)
    
def get_votes_from_vote_event(vote_event_id: str) -> list[dict]:
    
    get_votes_param = {
        "where": {
            "vote_event": {
                "id": {
                    "eq": vote_event_id
                }
            }
        }
    }
    
    votes = asyncio.run(get_votes(
        client=get_apollo_client(),
        fields=[
            'id', 'vote_order', 'badge_number',
            'voter_name_raw', 'voter_affiliation_raw', 'option'
        ],
        params=get_votes_param
    ))
    
    return votes

def update_vote_event_validation_data(
    vote_event_id: str, 
    validation_data: dict[str, int], 
    publish_status: str|None=None,
) -> None:
    
    # Initiate client
    apollo_client = get_apollo_client()
    
    # Get data
    agree_count = validation_data.get("เห็นด้วย", -1) 
    disagree_count = validation_data.get("ไม่เห็นด้วย", -1) 
    abstained_count = validation_data.get("งดออกเสียง", -1) 
    novoted_count = validation_data.get("ไม่ลงคะแนนเสียง", -1) 
    
    if publish_status not in ["ERROR", "PUBLISHED"]:
        publish_status = "ERROR"
        
    update_vote_event_param = {
        "where": {
            "id": {
                "eq": vote_event_id
            }
        },
        "update": {
            "agree_count": {
                "set": agree_count
            },
            "disagree_count": {
                "set": disagree_count
            },
            "abstain_count": {
                "set": abstained_count
            },
            "novote_count": {
                "set": novoted_count
            },
            "publish_status": {
                "set": publish_status
            }
        }
    }
    
    asyncio.run(update_vote_event(
        client=apollo_client,
        params=update_vote_event_param
    ))