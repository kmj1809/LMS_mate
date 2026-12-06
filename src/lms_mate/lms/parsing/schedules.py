"""공지사항 본문에서 일정을 감지하고 캘린더 이벤트로 추출하는 파서."""

import re
from dataclasses import asdict, dataclass
from datetime import datetime

# 일정과 관련된 주요 키워드
SCHEDULE_KEYWORDS = [
    "중간고사",
    "기말고사",
    "시험",
    "퀴즈",
    "과제",
    "제출",
    "마감",
    "휴강",
    "보강",
    "특강",
    "발표",
    "세미나",
    "대면수업",
    "비대면",
    "실습",
    "참여",
    "설명회",
]

# 날짜 정규식 패턴들
_DATE_PATTERNS = [
    # 1. 2026년 11월 15일
    re.compile(
        r"(?:(?P<year>\d{4})년\s*)?(?P<month>\d{1,2})월\s*(?P<day>\d{1,2})일(?:\s*\([월화수목금토일]\))?"
    ),
    # 2. 2026-11-15 또는 2026.11.15 또는 2026/11/15
    re.compile(r"(?:(?P<year>\d{4})[-./])(?P<month>\d{1,2})[-./](?P<day>\d{1,2})"),
    # 3. 11/15 또는 11.15 (주변에 날짜/시간 문맥이 있는 경우)
    re.compile(r"(?<!\d)(?P<month>\d{1,2})[./](?P<day>\d{1,2})(?!\d)"),
]

# 시간 정규식 패턴 (예: 오후 2시 30분, 14:00, 9시 ~ 11시)
_TIME_PATTERN = re.compile(
    r"(?P<ampm>오전|오후)?\s*(?P<hour>\d{1,2})[:시]\s*(?P<minute>\d{1,2})?분?"
)


@dataclass
class NoticeSchedule:
    """공지사항에서 감지된 일정 정보."""

    course_id: str
    course_name: str
    notice_title: str
    notice_url: str
    event_title: str
    start: str  # ISO 'YYYY-MM-DDTHH:MM:SS'
    end: str | None  # ISO
    keyword: str  # 감지된 키워드 (시험, 과제, 휴강 등)
    snippet: str  # 공지사항 본문 발췌 문장


def extract_schedules_from_article(
    text: str,
    notice_title: str,
    notice_url: str,
    course_id: str,
    course_name: str,
    ref_year: int | None = None,
) -> list[NoticeSchedule]:
    """공지사항 본문 텍스트에서 날짜와 키워드를 분석하여 일정 목록을 추출한다."""
    if not text:
        return []

    if ref_year is None:
        ref_year = datetime.now().year

    schedules: list[NoticeSchedule] = []
    lines = [line.strip() for line in text.splitlines() if line.strip()]

    # 공지 제목 자체에 키워드가 있는 경우 제목 키워드 우선 고려
    title_keyword = next((kw for kw in SCHEDULE_KEYWORDS if kw in notice_title), "")

    seen_dates: set[tuple[int, int, int]] = set()

    for line in lines:
        # 해당 줄이나 제목에 일정 관련 키워드가 있는지 검사
        matched_kw = next((kw for kw in SCHEDULE_KEYWORDS if kw in line), title_keyword)
        if not matched_kw:
            continue

        # 날짜 패턴 검색
        for pattern in _DATE_PATTERNS:
            for match in pattern.finditer(line):
                groups = match.groupdict()
                y = int(groups.get("year") or ref_year)
                m = int(groups["month"])
                d = int(groups["day"])

                if not (1 <= m <= 12 and 1 <= d <= 31):
                    continue

                date_key = (y, m, d)
                if date_key in seen_dates:
                    continue

                # 시간 정보 추출 시도
                line_after = line[match.end() :]
                time_match = _TIME_PATTERN.search(line_after)
                if not time_match:
                    time_match = _TIME_PATTERN.search(line[: match.start()])

                hour = 9  # 기본 시작 시간 (오전 9시)
                minute = 0
                if time_match:
                    t_groups = time_match.groupdict()
                    hour = int(t_groups["hour"])
                    minute = int(t_groups.get("minute") or 0)
                    ampm = t_groups.get("ampm")
                    if ampm == "오후" and hour < 12:
                        hour += 12
                    elif ampm == "오전" and hour == 12:
                        hour = 0

                try:
                    start_dt = datetime(y, m, d, hour, minute, 0)
                except ValueError:
                    continue

                seen_dates.add(date_key)
                # 일정 제목 생성
                clean_snippet = line.replace("#", "").strip()[:80]
                event_title = f"[{course_name}] {matched_kw}: {notice_title}"

                schedules.append(
                    NoticeSchedule(
                        course_id=course_id,
                        course_name=course_name,
                        notice_title=notice_title,
                        notice_url=notice_url,
                        event_title=event_title,
                        start=start_dt.isoformat(),
                        end=None,
                        keyword=matched_kw,
                        snippet=clean_snippet,
                    )
                )

    return schedules


def schedules_to_data(schedules: list[NoticeSchedule]) -> list[dict]:
    return [asdict(s) for s in schedules]
