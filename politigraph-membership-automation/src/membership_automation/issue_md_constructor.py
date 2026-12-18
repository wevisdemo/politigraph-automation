from .admin_link_finder import PATTERN_DISPATCHER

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

- **ผู้พ้นจากตำแหน่ง:** [{name_leave}]({name_leave_url})
- **สส. จาก:** {province} เขต {district_number}
- **วันที่ประกาศ:** {publish_date}
- **เอกสารราชกิจจานุเบกษา:** {doc_url}

---
*สร้างอัตโนมัติโดย GitHub Actions*
""",
    },
    "anounce_election_result": {
        "title": "[Membership] ประกาศผลการเลือกตั้ง {name_join} สส. {province} เขต {district_number} ({publish_date})",
        "body": """### ข้อมูลการประกาศกำหนดวันเลือกตั้ง

- **พรรคการเมือง:** {party}
- **ผู้ได้รับเลื่อนขึ้นมาแทน:** [{name_join}]({name_join_url})
- **สส. จาก:** {province} เขต {district_number}
- **วันที่ประกาศ:** {publish_date}
- **เอกสารราชกิจจานุเบกษา:** {doc_url}

---
*สร้างอัตโนมัติโดย GitHub Actions*
""",
    },
}

def render_issue(item: dict) -> tuple[str, str]:
    """Select and format the issue title and body based on item['type']."""
    update_type = item.get("type", "unknown")
    template = ISSUE_TEMPLATES.get(update_type) # type: ignore
    if not template:
        raise ValueError(f"Unsupported update type: {update_type!r}")
    
    link_finder = PATTERN_DISPATCHER.get(update_type, None)
    if not link_finder:
        raise ValueError(f"Unsupported update type: {update_type!r}")
    item = link_finder(item)

    title = template["title"].format(**item)
    body = template["body"].format(**item)
    return title, body