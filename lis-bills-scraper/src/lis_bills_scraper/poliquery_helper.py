import asyncio

from cachetools import TTLCache, cached
from poliquery import get_apollo_client, get_bills, get_organizations, get_persons


def get_all_house_of_representatives() -> list[dict]:
    
    get_houses_params = {
        "where": {
            "classification": {
                "eq": "HOUSE_OF_REPRESENTATIVE"
            }
        }
    }
    
    return asyncio.run(get_organizations(
        client=get_apollo_client(),
        fields=['id', 'term'],
        params=get_houses_params
    ))
    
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

@cached(cache=TTLCache(maxsize=2048, ttl=300))
def get_all_bills_info(parliament_term: int|None) -> list[dict]:
    
    # Get House of Representative ID
    hor = asyncio.run(get_organizations(
        client=get_apollo_client(),
        fields=['id', 'name', 'term'],
        params={
            "where": {
                "classification": {
                    "eq": "HOUSE_OF_REPRESENTATIVE"
                }
            }
        }
    ))
    hor.sort(key=lambda h: h['term'], reverse=True)
    hor_id = next((h['id'] for h in hor if h['term'] == parliament_term), None)
    if not hor_id:
        hor_id = hor[0]['id']

    param = {
        "where": {
            "organizations": {
                "some": {
                    "id": {
                        "eq": hor_id,
                    }
                }
            }
        }
    }
    
    bill_events_field = {
        'BillVoteEvent': [
            'id', 'classification', 'start_date', 'result', \
            'msbis_id', 'session_identifier',\
            'agree_count', 'disagree_count', 'abstain_count', 'novote_count'
        ],
        'BillRoyalAssentEvent': ['id', 'result'],
        'BillMergeEvent': ['id', 'main_bill_id', 'total_merged_bills'],
        'BillRejectEvent': ['id', 'reject_reason'],
        'BillEnactEvent': ['id', 'title'],
    }
    
    bill_event_param = "events {"
    for event, field in bill_events_field.items():
        bill_event_param += f" ... on {event} " + "{ " + " ".join(field + ['__typename']) + " }"
    bill_event_param += " }"
    
    query_field = [
        'id',
        'acceptance_number',
        'lis_ids',
        'title',
        'classification',
        'proposal_date',
        'status',
        'links {note\nurl}',
        bill_event_param,
    ]
    
    bills = asyncio.run(get_bills(
        client=get_apollo_client(),
        fields=query_field,
        params=param
    ))
    
    return bills

@cached(cache=TTLCache(maxsize=1024, ttl=300))
def get_prime_minister_cabinet_index():
    """_summary_
    Construct Index of prime minister name: id
    """
    
    param = {
        "where": {
            "memberships": {
                "some": {
                    "post": {
                        "role": {
                            "eq": "นายกรัฐมนตรี"
                        }
                    }
                }
            }
        }
    }
    
    # Get prime minister names
    prime_ministers = asyncio.run(get_persons(
        client=get_apollo_client(),
        fields=[
            'id', 'name'
        ],
        params=param
    ))
    
    # Get cabinet from list of prime minister
    cabinets_index = {}
    for prime_minister in prime_ministers:
        cabinets = asyncio.run(get_organizations(
            client=get_apollo_client(),
            fields=[
                'id', 'name'
            ],
            params={
                "where": {
                    "classification": {
                        "eq": "CABINET",
                    },
                    "posts": {
                        "some": {
                            "role": {
                                "eq": "นายกรัฐมนตรี",
                            },
                            "memberships": {
                                "some": {
                                    "member": {
                                        "Person": {
                                            "id": {
                                                "eq": prime_minister['id']
                                            }
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
            }
        ))
        if not cabinets:
            continue
        # Add id of cabinet to dict
        cabinets_index[prime_minister['name']] = cabinets[0]['id']
    
    return cabinets_index
    
@cached(cache=TTLCache(maxsize=1024, ttl=300))
def get_representative_members_name(parliament_term: int):
    
    field = [
        'id', 'prefix', 'name',
        'other_names { ... on AlternatePersonName { name } ... on AlternateName { name } }',
    ]
    
    param = {
        "where": {
            "memberships": {
                "some": {
                    "post": {
                        "role": {
                            "eq": "สมาชิกสภาผู้แทนราษฎร"
                        },
                        "organization": {
                            "id": {
                                "eq": f"สภาผู้แทนราษฎร-{parliament_term}"
                            }
                        }
                    }
                }
            }
        }
    }
    
    # Get every person with membership in a specific parlaiment term
    people_result = asyncio.run(get_persons(
        client=get_apollo_client(),
        fields=field,
        params=param
    ))
    
    return people_result