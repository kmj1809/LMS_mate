"""공지사항 본문에서 일정을 감지하고 캘린더 이벤트로 추출하는 파서."""

import re
from dataclasses import asdict, dataclass
from datetime import date, datetime

from lms_mate.lms.parsing.articles import find_posted_date

# 일정과 관련된 주요 키워드. 앞에 있는 것부터 찾고, 찾은 키워드가 일정 이름에 붙는다.
SCHEDULE_KEYWORDS = [
    "중간고사",
    "기말고사",
    # '기말공사공지'처럼 '기말고사'가 아닌 제목도 잡는다. ('중간'은 '중간에'가 흔해서 뺀다)
    "기말",
    "시험",
    "응시",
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

# 날짜를 알리는 줄에 붙는 말 (예: '일시: 12월 11일 14:00', '기한: 11월 6일').
# 키워드가 없는 줄도 이 말이 있으면 일정으로 보지만, 일정 이름에는 쓰지 않는다.
# (제목 키워드가 있으면 그것을, 없으면 '일정'을 이름에 붙인다)
DATE_HINT_WORDS = ["일시", "기한"]

# 날짜 정규식 패턴들
_DATE_PATTERNS = [
    # 1. 2026년 11월 15일
    re.compile(
        r"(?:(?P<year>\d{4})년\s*)?(?P<month>\d{1,2})월\s*(?P<day>\d{1,2})일(?:\s*\([월화수목금토일]\))?"
    ),
    # 2. 2026-11-15 또는 2026.11.15 또는 2026/11/15
    re.compile(r"(?:(?P<year>\d{4})[-./])(?P<month>\d{1,2})[-./](?P<day>\d{1,2})"),
    # 3. 11/15
    re.compile(r"(?<!\d)(?P<month>\d{1,2})/(?P<day>\d{1,2})(?!\d)"),
    # 4. 11.15(금): 점으로 쓴 날짜는 뒤에 요일이 붙을 때만 날짜로 본다.
    #    ('원고지 6.5~8장' 같은 소수를 6월 5일로 읽지 않게)
    re.compile(
        r"(?<![\d.])(?P<month>\d{1,2})\.(?P<day>\d{1,2})(?=\s*\([월화수목금토일]\))"
    ),
]

# 게시글 위쪽의 글 정보 줄 (예: '작성자 : 홍길동 작성일 : 2026-12-06 18:35 조회수 : 26')
# 작성일은 일정이 아니므로 이 줄은 건너뛴다.
_META_LINE = re.compile(r"(작성자|작성일|조회수)\s*:")

# 게시글 아래쪽의 '이전글 : 제목' / '다음글 : 제목'. 여기부터는 다른 글의 제목·작성일이라
# 이 줄이 나오면 그 아래는 읽지 않는다.
_NAV_LINE = re.compile(r"^(이전글|다음글)\s*:")

# 시간 정규식 패턴 (예: 오후 2시 30분, 2시 반, 14:00, 9시 ~ 11시, 9-12시)
# 시작 시각 숫자 뒤에는 셋 중 하나가 온다.
# - ':' 뒤에 두 자리 분 ('14:00'. '1:1 면담'은 시간이 아니다)
# - '-12시' / '~12시': 범위 (앞 숫자에 '시'가 없는 '9-12시'도 시작 시각 9시로 읽는다)
# - '시' 뒤에 분(있으면 '30분' 또는 '반'). '시간'의 '시'는 빼서 '3시간'을 3시로 읽지 않는다.
_TIME_PATTERN = re.compile(
    r"(?P<ampm>오전|오후)?\s*(?<!\d)(?P<hour>\d{1,2})"
    r"(?:"
    r":(?P<colon_minute>\d{2})"
    r"|\s*[-~]\s*\d{1,2}\s*시(?!간)"
    r"|\s*시(?!간)(?:\s*(?P<minute>\d{1,2})\s*분|\s*(?P<half>반))?"
    r")"
)

# 오전·오후 없이 쓴 이 시각까지는 오후로 본다. (수업 공지의 '2시'는 새벽 2시가 아니다)
# 8시~12시는 그대로 둔다. ('오전 2시'처럼 직접 쓴 것은 오전)
_LATEST_AFTERNOON_GUESS = 7

# 기준일(공지 작성일)에서 이만큼(달) 넘게 떨어진 날짜는 앞뒤 해로 본다.
_YEAR_GUESS_MONTHS = 6


@dataclass
class NoticeSchedule:
    """공지사항에서 감지된 일정 정보."""

    course_id: str
    course_name: str
    notice_title: str
    notice_url: str
    # 일정 이름. 과목 이름은 넣지 않는다 (보여 주는 곳에서 한 번만 붙인다)
    event_title: str
    start: str  # ISO 'YYYY-MM-DDTHH:MM:SS'
    end: str | None  # ISO
    keyword: str  # 감지된 키워드 (시험, 과제, 휴강 등)
    snippet: str  # 공지사항 본문 발췌 문장


def guess_year(month: int, ref: date) -> int:
    """연도 없이 쓴 날짜의 해를 정한다. ref: 기준일(공지 작성일)

    기준일과 같은 해로 보되, 6달 넘게 떨어지면 앞뒤 해로 본다.
    예: 12월에 쓴 공지의 '1월 5일'은 다음 해, 1월에 쓴 공지의 '12월 20일'은 지난해.
    """
    if ref.month - month > _YEAR_GUESS_MONTHS:
        return ref.year + 1
    if month - ref.month > _YEAR_GUESS_MONTHS:
        return ref.year - 1
    return ref.year


def read_time(time_match: re.Match[str] | None) -> tuple[int, int]:
    """찾은 시간 글자를 (시, 분)으로 바꾼다. 시간이 없으면 오전 9시."""
    if time_match is None:
        return 9, 0

    hour = int(time_match["hour"])
    if time_match["colon_minute"]:
        minute = int(time_match["colon_minute"])
    elif time_match["minute"]:
        minute = int(time_match["minute"])
    elif time_match["half"]:
        minute = 30
    else:
        minute = 0

    ampm = time_match["ampm"]
    if ampm == "오후" and hour < 12:
        hour += 12
    elif ampm == "오전" and hour == 12:
        hour = 0
    elif ampm is None and 1 <= hour <= _LATEST_AFTERNOON_GUESS:
        hour += 12

    if hour == 24 and minute == 0:
        # '24:00까지'는 그날 자정 직전
        return 23, 59
    return hour, minute


def extract_schedules_from_article(
    text: str,
    notice_title: str,
    notice_url: str,
    course_id: str,
    course_name: str,
    today: date | None = None,
) -> list[NoticeSchedule]:
    """공지사항 본문 텍스트에서 날짜와 키워드를 분석하여 일정 목록을 추출한다.

    연도가 없는 날짜는 공지 작성일을 기준으로 해를 정한다. (작성일이 없으면 today)
    """
    if not text:
        return []

    ref_date = find_posted_date(text) or today or date.today()

    schedules: list[NoticeSchedule] = []
    lines = [line.strip() for line in text.splitlines() if line.strip()]

    # 공지 제목 자체에 키워드가 있는 경우 제목 키워드 우선 고려
    title_keyword = next((kw for kw in SCHEDULE_KEYWORDS if kw in notice_title), "")

    seen_dates: set[tuple[int, int, int]] = set()

    for line in lines:
        if _NAV_LINE.match(line):
            break
        if _META_LINE.search(line):
            continue

        # 해당 줄이나 제목에 일정 관련 키워드가 있는지 검사
        matched_kw = next((kw for kw in SCHEDULE_KEYWORDS if kw in line), title_keyword)
        if not matched_kw:
            if not any(word in line for word in DATE_HINT_WORDS):
                continue
            matched_kw = "일정"

        # 날짜 패턴 검색
        for pattern in _DATE_PATTERNS:
            for match in pattern.finditer(line):
                groups = match.groupdict()
                m = int(groups["month"])
                d = int(groups["day"])
                y = (
                    int(groups["year"])
                    if groups.get("year")
                    else guess_year(m, ref_date)
                )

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

                hour, minute = read_time(time_match)

                try:
                    start_dt = datetime(y, m, d, hour, minute, 0)
                except ValueError:
                    continue

                seen_dates.add(date_key)
                clean_snippet = line.replace("#", "").strip()[:80]
                # 공지 제목에 이미 키워드가 있으면 그대로 쓰고, 없을 때만 앞에 붙인다.
                # (예: '기말고사 시험 안내'는 그대로, '공지'는 '과제: 공지')
                if matched_kw in notice_title:
                    event_title = notice_title
                else:
                    event_title = f"{matched_kw}: {notice_title}"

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
