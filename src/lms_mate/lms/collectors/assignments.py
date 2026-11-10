"""과제(Assignment) 목록 수집 및 저장.

- mod/assign/index.php?id=<과목id> 에서 과목 내 모든 과제 목록과 마감일, 제출 여부 수집
- 미제출 과제와 마감 임박 과제를 감지하여 진행 기록에 알림
- <과목>/과제현황.md 및 <과목>/assignments.json 저장
"""

import json
from datetime import datetime
from pathlib import Path

from playwright.sync_api import Error as PlaywrightError

from lms_mate.config import LMS_BASE_URL
from lms_mate.lms import scripts
from lms_mate.lms.client import LmsClient
from lms_mate.lms.parsing.assignments import (
    Assignment,
    assignment_still_open,
    format_assignments_markdown,
    is_assignment_submitted,
    parse_assignment_due_date,
)

ASSIGNMENTS_FILENAME = "과제현황.md"
ASSIGNMENTS_DATA_FILENAME = "assignments.json"


def fetch_and_save_assignments(
    client: LmsClient,
    course_id: str,
    course_name: str,
    course_dir: Path,
) -> list[Assignment]:
    """과목의 과제를 수집하여 과제현황.md 및 assignments.json으로 저장한다."""
    assignments: list[Assignment] = []
    now = datetime.now()

    # 1. mod/assign/index.php?id=... 열기 시도 (과제 전체 목록 페이지)
    try:
        client.open(f"{LMS_BASE_URL}/mod/assign/index.php?id={course_id}")
        raw_rows = client.page.evaluate(scripts.COURSE_ASSIGNMENTS_INDEX) or []
        for row in raw_rows:
            due_dt = parse_assignment_due_date(row.get("due_date", ""))
            submitted = is_assignment_submitted(row.get("status", ""))
            assignments.append(
                Assignment(
                    course_id=course_id,
                    course_name=course_name,
                    title=row.get("title", ""),
                    url=row.get("url", ""),
                    section=row.get("week", ""),
                    due_date_raw=row.get("due_date", ""),
                    due_date=due_dt.isoformat() if due_dt else None,
                    submitted=submitted,
                    status=row.get("status", ""),
                )
            )
    except PlaywrightError as error:
        print(f"  ! 과제 목록 페이지를 읽지 못했습니다: {error}")

    # 과제가 없다면 과목 본문 링크나 첫 화면에서 확인된 항목이 있는지 보완
    if not assignments:
        # 혹시 개별 과제 페이지 확인이 필요한 경우
        pass

    if not assignments:
        return []

    course_dir.mkdir(parents=True, exist_ok=True)
    (course_dir / ASSIGNMENTS_FILENAME).write_text(
        format_assignments_markdown(assignments, now), encoding="utf-8"
    )

    data_list = [
        {
            "course_id": a.course_id,
            "course_name": a.course_name,
            "title": a.title,
            "url": a.url,
            "section": a.section,
            "due_date_raw": a.due_date_raw,
            "due_date": a.due_date,
            "submitted": a.submitted,
            "status": a.status,
        }
        for a in assignments
    ]
    (course_dir / ASSIGNMENTS_DATA_FILENAME).write_text(
        json.dumps(data_list, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    # 마감이 얼마 남지 않은 미제출 과제 알림 출력
    unsubmitted = [
        a for a in assignments
        if not a.submitted and assignment_still_open(
            datetime.fromisoformat(a.due_date) if a.due_date else None, now
        )
    ]
    # 마감 임박 순 정렬
    unsubmitted.sort(
        key=lambda a: (
            datetime.fromisoformat(a.due_date) if a.due_date else datetime.max
        )
    )

    print(f"  과제 현황: 총 {len(assignments)}개 (미제출 {len(unsubmitted)}개)")
    for a in unsubmitted:
        due_display = a.due_date.replace("T", " ") if a.due_date else a.due_date_raw
        print(f"    ! 미제출 과제: [{a.section}] {a.title} ({due_display} 마감)")

    return assignments
