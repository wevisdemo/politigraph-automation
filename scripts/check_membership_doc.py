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

ISSUE_TEMPLATES: dict[str, dict[str, str]] = {
    "party_list_replacement": {
        "title": "[Membership] {party}: {name_join} แทน {name_leave} ({publish_date})",
        "body": """### ข้อมูลการเลื่อนลำดับบัญชีรายชื่อ (สส.)

- **พรรคการเมือง:** {party}
- **ผู้พ้นจากตำแหน่ง:** [{name_leave}]({name_leave_url})
- **ผู้ได้รับเลื่อนขึ้นมาแทน:** [{name_join}]({name_join_url})
- **ลำดับที่:** {list_number}
- **วันที่ประกาศ:** {publish_date}
- **เอกสารราชกิจจานุเบกษา:** {doc_url}

---
*สร้างอัตโนมัติโดย GitHub Actions*
""",
    },
    "appoint_opposition_leader": {
        "title": "[Membership] ประกาศแต่งตั้งผู้นำฝ่ายค้าน ({publish_date})",
        "body": """### ข้อมูลการประกาศแต่งตั้งผู้นำฝ่ายค้านในสภาผู้แทนราษฎร

- **ผู้ได้รับการแต่งตั้ง:** [{name_join}]({name_join_url})
- **วันที่ประกาศ:** {publish_date}
- **เอกสารราชกิจจานุเบกษา:** {doc_url}

---
*สร้างอัตโนมัติโดย GitHub Actions*
""",
    },
    "anounce_election_date": {
        "title": "[Membership] ประกาศวันเลือกตั้ง สส. {province} เขต {district_number} ({publish_date})",
        "body": """### ข้อมูลการประกาศกำหนดวันเลือกตั้ง

- **สส. จาก {province} เขต {district_number}
- **วันที่ประกาศ:** {publish_date}
- **เอกสารราชกิจจานุเบกษา:** {doc_url}

---
*สร้างอัตโนมัติโดย GitHub Actions*
""",
    },
}


def render_issue(item: dict) -> tuple[str, str]:
    """Select and format the issue title and body based on item['type']."""
    update_type = item.get("type")
    template = ISSUE_TEMPLATES.get(update_type) # type: ignore
    if not template:
        raise ValueError(f"Unsupported update type: {update_type!r}")

    title = template["title"].format(**item)
    body = template["body"].format(**item)
    return title, body

def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Scrape membership updates and create GitHub issues.")
    default_stop = (datetime.now() - timedelta(days=7)).strftime("%Y-%m-%d")

    parser.add_argument("--start_date", default=None, help="Start date (YYYY-MM-DD), defaults to today")
    parser.add_argument("--stop_date", default=default_stop, help="Date to stop scraping documents (YYYY-MM-DD)")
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
    title, body = render_issue(item)

    payload = {
        "title": title,
        "body": body,
        # "labels": ["membership-update", item["type"]],
        "assignees": [
            "AlaweeWme"
        ],
        "type": "Task",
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

    token = os.getenv("TARGET_REPO_TOKEN")
    target_repo = os.getenv("TARGET_REPO")
    if not token or not target_repo:
        raise ValueError("TARGET_REPO_TOKEN and TARGET_REPO are required.")

    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }

    for item in membership_update_data:
        item['name_leave_url'] = get_person_admin_url(item['name_leave'])
        item['name_join_url'] = get_person_admin_url(item['name_join'])
        create_github_issue(target_repo, headers, item)

if __name__ == "__main__":
    main()