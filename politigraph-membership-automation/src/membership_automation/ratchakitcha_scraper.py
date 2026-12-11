from .openlaw_data_loader import load_json


def get_ratchakitcha_data(start_date: str, stop_date: str) -> list[dict]:
    
    ratchakitcha_data = load_json(start_date, stop_date)
    
    in_range_docs = [
        doc for doc in ratchakitcha_data
        if stop_date <= doc['publishDate'] < start_date
    ]
    
    return in_range_docs