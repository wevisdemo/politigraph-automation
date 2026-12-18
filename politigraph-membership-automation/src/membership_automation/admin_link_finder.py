import asyncio
import re

from poliquery import get_apollo_client, get_memberships, get_persons

PERSON_BASE_URL = "https://politigraph.wevis.info/admin/people"

def get_person_admin_url(name: str|None) -> str:
    
    if not name:
        return ""

    first_name, last_name = re.sub(r"\s+", " ", name).strip().split(" ", maxsplit=1)
    
    get_person_param = {
        "where": {
            "firstname": {
                "contains": first_name
            },
            "lastname": {
                "contains": last_name
            }
        }
    }
    persons = asyncio.run(get_persons(
        client=get_apollo_client(),
        fields=['id', 'name'],
        params=get_person_param
    ))
    
    print(f"matched persons : {persons}")
    if persons and len(persons) == 1: # match exactly 1 person
        return f"{PERSON_BASE_URL}/{persons[0]['id']}"
    
    return PERSON_BASE_URL

def get_person_from_district(province: str, district_num: int) -> str:
    
    if not all((province, district_num)):
        return ""
    
    get_membership_param = {
        "where": {
            "district_number": {
                "eq": district_num
            },
            "province": {
                "eq": province
            },
            "end_date": {
                "eq": None
            }
        }
    }
    
    memberships = asyncio.run(get_memberships(
        client=get_apollo_client(),
        fields=[
            'id',
            'member { ... on Person { id } }'
        ],
        params=get_membership_param
    ))
    print(f"matched memberships : {memberships}")
    if memberships and len(memberships) == 1: # match exactly 1 person
        return f"{PERSON_BASE_URL}/{memberships[0]['member']['id']}"
    
    return PERSON_BASE_URL

# ==== URL filler ====

def find_party_list_url(item: dict) -> dict:
    
    item['name_leave_url'] = get_person_admin_url(item['name_leave'])
    item['name_join_url'] = get_person_admin_url(item['name_join'])
    
    return item

def find_district_person_url(item: dict) -> dict:
    
    district_num = item["district_number"]
    province = re.sub(r"^จังหวัด", "", item["province"]).strip()
    
    item['name_leave_url'] = get_person_from_district(
        province=province,
        district_num=district_num
    )
    
    return item
    

PATTERN_DISPATCHER = {
    "party_list_replacement": find_party_list_url,
    "appoint_opposition_leader": find_party_list_url,
    "anounce_election_date": find_district_person_url,
    "anounce_election_result": find_party_list_url,
}