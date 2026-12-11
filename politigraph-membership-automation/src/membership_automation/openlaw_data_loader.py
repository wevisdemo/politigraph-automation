import glob
import json
from datetime import datetime

from huggingface_hub import snapshot_download

from .constants import LOCAL_DIR, REPO_ID


def load_jsonl_and_search(filepath):
    local_results = []
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            for line in f:
                doc = json.loads(line)
                local_results.append(doc)
                
    except Exception as e:  # noqa: BLE001
        print(f"Error reading {filepath}: {e}")
    return local_results

def load_json(start_date: str, stop_date: str):

    # Construct meta file path
    start_date_obj = datetime.strptime(start_date, "%Y-%m-%d")
    stop_date_obj = datetime.strptime(stop_date, "%Y-%m-%d")

    # Normalize order and align to the 1st of each month to avoid day-overflow issues
    earliest = min(start_date_obj, stop_date_obj).replace(day=1)
    latest = max(start_date_obj, stop_date_obj).replace(day=1)

    month_indices = []
    current = earliest
    while current <= latest:
        month_indices.append(f"{current.year}/{current.strftime("%Y-%m")}")
        if current.month == 12:
            current = current.replace(year=current.year + 1, month=1)
        else:
            current = current.replace(month=current.month + 1)

    allow_patterns = []
    for month_index in month_indices:
        allow_patterns.append(f"meta/{month_index}.jsonl")
    
    print(f"Downloading METADATA from {REPO_ID}...")
    snapshot_download(
        repo_id=REPO_ID,
        repo_type="dataset",
        allow_patterns=allow_patterns,
        local_dir=LOCAL_DIR,
    )

    results = []

    meta_files = glob.glob(f"{LOCAL_DIR}/meta/*/*.jsonl")

    print(f"Found {len(meta_files)} meta files. Processing...")

    # วนลูปอ่านทุกไฟล์
    for meta_file in meta_files:
        hits = load_jsonl_and_search(meta_file)
        results.extend(hits)

    return results
