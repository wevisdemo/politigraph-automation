import argparse
import os
from collections.abc import Sequence
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import requests
from dotenv import load_dotenv
from membership_automation import get_membership_update, render_issue


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Scrape membership updates and create GitHub issues.")
    default_stop = (datetime.now() - timedelta(days=7)).strftime("%Y-%m-%d")

    parser.add_argument("--start_date", default=None, help="Start date (YYYY-MM-DD), defaults to today")
    parser.add_argument("--stop_date", default=default_stop, help="Date to stop scraping documents (YYYY-MM-DD)")
    return parser.parse_args(argv)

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
        create_github_issue(target_repo, headers, item)

if __name__ == "__main__":
    main()