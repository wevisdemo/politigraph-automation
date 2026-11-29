import asyncio
from typing import Any

from gql import Client, gql

from .schema import get_allowed_fields_for_type


async def get_vote_events(client:Client, fields:list[str], params:dict|None=None) -> list[dict[str, Any]]:
    """
    Query VoteEvents node data with given fields.

    Args:
        client: gql.Client
            The GQL client with a fetched schema.
        fields: list
            Field of data to query.
        params: dict, optional
            dictionary object of query parameter.

    Returns:
        A list of voteEvents data.
    """
    
    # Load schema to get valid fields
    valid_property = await get_allowed_fields_for_type(client=client, type_name='VoteEvent')
    
    # Check if any fields in the list is invalid
    import re
    if any(re.sub(r"\s.*", "", prop) not in valid_property for prop in fields):
        raise ValueError("Invalid field name.")

    fields_string = "\n            ".join(fields)
    query_string = f"""
    query VoteEvents($where: VoteEventWhere, $sort: [VoteEventSort!], $limit: Int) {{
        voteEvents(where: $where, sort: $sort, limit: $limit) {{
            {fields_string}
        }}
    }}
    """
    query = gql(query_string)
    async with client as session:
        result = await session.execute(query, variable_values=params)  
        return result['voteEvents']
    
async def create_vote_event(client: Client, params: dict) -> dict[str, Any]:
    query = gql(
    """
    mutation Mutation($input: [VoteEventCreateInput!]!) {
        createVoteEvents(input: $input) {
            info {
                nodesCreated
                relationshipsCreated
            }
            voteEvents {
                id
            }
        }
    }
    """
    )
    async with client as session:
        result = await session.execute(query, variable_values=params)  
        return result

async def update_vote_event(client: Client, params: dict):
    query = gql(
    """
    mutation UpdateVoteEvents($where: VoteEventWhere, $update: VoteEventUpdateInput) {
        updateVoteEvents(where: $where, update: $update) {
            info {
                nodesCreated
                nodesDeleted
                relationshipsCreated
                relationshipsDeleted
            }
        }
    }
    """
    )
    async with client as session:
        i_retry = 0
        while i_retry < 5:
            try:
                result = await session.execute(query, variable_values=params)  
                break
            except:  # noqa: E722
                await asyncio.sleep(10)
                i_retry += 1
        return result 
    
async def agg_count_vote_events(client: Client, params: dict) -> int:
    query = gql(
    """
    query VoteEventsConnection($where: VoteEventWhere) {
        voteEventsConnection(where: $where) {
            aggregate {
            count {
                nodes
            }
            }
        }
    }
    """
    )
    async with client as session:
        result = await session.execute(query, variable_values=params)  
        return result['voteEventsConnection']['aggregate']['count']['nodes']