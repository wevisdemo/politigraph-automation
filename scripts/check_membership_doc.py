import argparse
import asyncio
import os
import re
from collections.abc import Sequence
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import requests
from dotenv import load_dotenv
from membership_automation import get_membership_update
from poliquery import get_apollo_client, get_persons

ISSUE_TEMPLATE = """### TEST: ข้อมูลการเลื่อนลำดับบัญชีรายชื่อ (สส.)

- **พรรคการเมือง:** {party}
- **ลำดับที่:** {list_number}
- **ผู้พ้นจากตำแหน่ง:** [{name_leave}]({name_leave_url})
- **ผู้ได้รับเลื่อนขึ้นมาแทน:** [{name_join}]({name_join_url})
- **วันที่ประกาศ:** {publish_date}
- **เอกสารราชกิจจานุเบกษา:** {doc_url}

---
*สร้างอัตโนมัติโดย GitHub Actions*
"""


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Scrape membership updates and create GitHub issues.")
    default_stop = (datetime.now() - timedelta(days=7)).strftime("%Y-%m-%d")

    parser.add_argument("--start_date", default=None, help="Start date (YYYY-MM-DD), defaults to today")
    parser.add_argument("--stop_date", default=default_stop, help="Date to stop scraping documents (YYYY-MM-DD)")
    parser.add_argument("--target_repo", default=os.getenv("TARGET_REPO"), help="Target repo in format owner/repo")
    return parser.parse_args(argv)

def get_person_admin_url(name: str) -> str:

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
    
    print(persons)
    if persons and len(persons) == 1: # match exactly 1 person
        return f"https://politigraph.wevis.info/admin/people/{persons[0]['id']}"
    
    return "https://politigraph.wevis.info/admin/people"

def create_github_issue(repo: str, headers: dict[str, str], item: dict) -> None:
    title = f"[อัปเดต สส.] {item['party']}: {item['name_join']} แทน {item['name_leave']} ({item['publish_date']})"
    body = ISSUE_TEMPLATE.format(**item)

    payload = {
        "title": title,
        "body": body,
        # "labels": ["membership-update"],
    }

    url = f"https://api.github.com/repos/{repo}/issues"
    resp = requests.post(url, headers=headers, json=payload, timeout=30)
    resp.raise_for_status()
    print(f"Created issue #{resp.json()['number']}: {title}")


def main(argv: Sequence[str] | None = None):
    
    load_dotenv()
    
    args = parse_args(argv)
    bkk_tz = ZoneInfo("Asia/Bangkok")
    start_date = args.start_date or datetime.now(bkk_tz).strftime("%Y-%m-%d")
    stop_date = args.stop_date
    
    membership_update_data = get_membership_update(
        start_date=start_date,
        stop_date=stop_date,
    )
    print(f"Found {len(membership_update_data)} updates.")

    if not membership_update_data:
        return

    token = os.getenv("GITHUB_TOKEN")
    if not token or not args.target_repo:
        raise ValueError("GITHUB_TOKEN and --target_repo (or TARGET_REPO env) are required.")

    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }

    for item in membership_update_data:
        item['name_leave_url'] = get_person_admin_url(item['name_leave'])
        item['name_join_url'] = get_person_admin_url(item['name_join'])
        create_github_issue(args.target_repo, headers, item)

if __name__ == "__main__":
    main()