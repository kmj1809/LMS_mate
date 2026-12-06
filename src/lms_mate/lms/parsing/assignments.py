"""과제(Assignment) 정보 파싱 및 정리.

- 과제 목록 및 과제 상세 화면의 정보 분석
- 마감 날짜 파싱 (다양한 한국어/ISO 형식)
- 제출 여부 확인
- 마크다운 및 JSON 데이터 포맷팅
"""

import re
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta

ASSIGNMENTS_VERSION = 1


@dataclass
class Assignment:
    """과제 정보 모델."""

    course_id: str
    course_name: str
    title: str
    url: str
    section: str  # 소속 주차 (예: '4주차')
    due_date_raw: str  # 원본 텍스트 (예: '2026년 11월 15일 일요일 23:59')
    due_date: str | None  # ISO 형식 (예: '2026-11-15T23:59:00')
    submitted: bool  # 제출 완료 여부 (True: 제출됨, False: 미제출)
    status: str  # 상태 표시 문구 (예: '제출 완료', '제출 안 됨')


def parse_assignment_due_date(raw: str, ref_year: int | None = None) -> datetime | None:
    """다양한 형식의 과제 마감일을 datetime으로 변환한다."""
    if not raw or not raw.strip() or raw.strip() == "-":
        return None

    cleaned = raw.strip()
    if ref_year is None:
        ref_year = datetime.now().year

    # 1. 표준 ISO / YYYY-MM-DD HH:MM:SS
    iso_match = re.search(
        r"(\d{4})-(\d{1,2})-(\d{1,2})(?:[ T](\d{1,2}):(\d{1,2})(?::(\d{1,2}))?)?",
        cleaned,
    )
    if iso_match:
        y, m, d = (
            int(iso_match.group(1)),
            int(iso_match.group(2)),
            int(iso_match.group(3)),
        )
        hh = int(iso_match.group(4) or 23)
        mm = int(iso_match.group(5) or 59)
        ss = int(iso_match.group(6) or 0)
        return datetime(y, m, d, hh, mm, ss)

    # 2. 한국어 형식: '2026년 11월 15일 ... 오후 11:59' 또는 '11월 15일 23:59'
    ko_match = re.search(
        r"(?:(\d{4})년\s*)?(\d{1,2})월\s*(\d{1,2})일.*?(?:(오전|오후)\s*)?(\d{1,2})[:시]\s*(\d{2})?분?",
        cleaned,
    )
    if ko_match:
        y = int(ko_match.group(1)) if ko_match.group(1) else ref_year
        m = int(ko_match.group(2))
        d = int(ko_match.group(3))
        ampm = ko_match.group(4)
        hh = int(ko_match.group(5))
        mm = int(ko_match.group(6) or 0)

        if ampm == "오후" and hh < 12:
            hh += 12
        elif ampm == "오전" and hh == 12:
            hh = 0

        return datetime(y, m, d, hh, mm, 0)

    # 3. 간략 형식: '2026.11.15 23:59' 또는 '11/15 23:59'
    dot_match = re.search(
        r"(?:(\d{4})[./])?(\d{1,2})[./](\d{1,2})(?:\s+(\d{1,2}):(\d{1,2}))?",
        cleaned,
    )
    if dot_match:
        y = int(dot_match.group(1)) if dot_match.group(1) else ref_year
        m = int(dot_match.group(2))
        d = int(dot_match.group(3))
        hh = int(dot_match.group(4) or 23)
        mm = int(dot_match.group(5) or 59)
        return datetime(y, m, d, hh, mm, 0)

    return None


def is_assignment_submitted(status: str) -> bool:
    """제출 상태 문구로부터 실제 제출 완료 여부를 판별한다."""
    status_lower = status.lower().strip()
    submitted_keywords = [
        "제출 완료",
        "채점을 위해 제출됨",
        "제출됨",
        "submitted",
        "graded",
        "제출완료",
    ]
    not_submitted_keywords = [
        "제출 안 됨",
        "미제출",
        "no submission",
        "제출하지 않음",
        "제출 없음",
    ]
    for kw in not_submitted_keywords:
        if kw in status_lower:
            return False
    for kw in submitted_keywords:
        if kw in status_lower:
            return True
    return False


def assignment_still_open(due_dt: datetime | None, now: datetime) -> bool:
    """과제 마감 시간이 아직 지나지 않았는지 확인한다."""
    return due_dt is not None and now <= due_dt


def assignment_time_remaining(
    due_dt: datetime | None, now: datetime
) -> timedelta | None:
    """과제 마감까지 남은 시간."""
    if due_dt is None:
        return None
    return due_dt - now


def format_assignments_markdown(
    assignments: list[Assignment], checked_at: datetime
) -> str:
    """과제현황.md 내용을 생성한다. 미제출 과제를 상단에 강조."""
    lines = [
        "# 과제 현황",
        "",
        f"확인 시각: {checked_at:%Y-%m-%d %H:%M}",
        "",
    ]

    unsubmitted_open = [
        a
        for a in assignments
        if not a.submitted
        and assignment_still_open(
            datetime.fromisoformat(a.due_date) if a.due_date else None, checked_at
        )
    ]
    # 마감 임박 순서로 정렬
    unsubmitted_open.sort(
        key=lambda a: datetime.fromisoformat(a.due_date) if a.due_date else datetime.max
    )

    if unsubmitted_open:
        lines += [
            "## ⚠️ 제출이 필요한 과제 (마감 임박 순)",
            "",
            "| 주차 | 과제명 | 마감 일시 | 상태 | 바로가기 |",
            "|---|---|---|---|---|",
        ]
        for a in unsubmitted_open:
            due_str = a.due_date.replace("T", " ") if a.due_date else a.due_date_raw
            link_str = f"[제출하러 가기]({a.url})" if a.url else "-"
            lines.append(
                f"| {a.section} | **{a.title}** | {due_str} | {a.status or '미제출'} | {link_str} |"
            )
        lines.append("")

    lines += [
        "## 전체 과제 목록",
        "",
        "| 주차 | 과제명 | 마감 일시 | 제출 여부 | 상태 |",
        "|---|---|---|---|---|",
    ]
    for a in assignments:
        due_str = (
            a.due_date.replace("T", " ") if a.due_date else (a.due_date_raw or "-")
        )
        sub_mark = "✅ 제출 완료" if a.submitted else "❌ 미제출"
        title_link = f"[{a.title}]({a.url})" if a.url else a.title
        lines.append(
            f"| {a.section} | {title_link} | {due_str} | {sub_mark} | {a.status or '-'} |"
        )

    lines.append("")
    return "\n".join(lines)


def assignments_to_data(assignments: list[Assignment]) -> list[dict]:
    """data.json 및 assignments.json에 저장할 직렬화 리스트."""
    return [asdict(a) for a in assignments]
