"""출석 현황과 영상 강의 목록 정리: 두 화면의 정보 합치기, 마크다운·JSON 만들기.

- 과목 첫 화면: 모든 영상 강의(링크·기간·길이)와 주차별 출석
- 온라인출석부: 출석 대상 영상의 출석 O/X
두 곳을 영상 제목으로 맞춰 합친다. 온라인출석부에 없는 영상은 '출석 대상 아님'이다.
"""

import re
from dataclasses import asdict, dataclass
from datetime import datetime

# data.json 구조를 바꾸면 올린다. (읽는 쪽에서 예전 파일을 구분할 수 있게)
DATA_VERSION = 1

# 주차 이름 앞부분. 예: '4주차 [9월22일 - 9월28일]' -> '4주차'
_WEEK_PREFIX = re.compile(r"^\d+주차")


@dataclass
class WeekStatus:
    """진도현황 칸의 주차 하나. status: '출석', '결석', '지각', '-'(출석 대상 아님)"""

    week: str
    status: str


@dataclass
class AttendanceRow:
    """온라인출석부 표의 한 줄 (출석 대상 영상 하나)."""

    week: str
    title: str
    attended: str  # 'O' / 'X'
    period: str  # 아직 안 본 영상은 빈 문자열


@dataclass
class VideoLecture:
    """과목 첫 화면의 영상 강의 하나."""

    section: str  # 소속 주차 이름 (예: '4주차 [9월22일 - 9월28일]')
    title: str
    url: str  # 영상 페이지 주소 (mod/.../view.php)
    viewer_url: str  # 영상을 누르면 열리는 재생 창 주소 (mod/.../viewer.php)
    period: str  # 출석 인정 기간 (예: '2026-09-22 00:00:00 ~ 2026-09-27 23:59:59')
    length: str  # 영상 길이 (예: '02:28:06')
    attended: bool | None = None  # 출석 O=True, X=False, 출석 대상 아님=None


# ---------- 값 바꾸기 ----------


def week_label(section: str) -> str:
    """'4주차 [9월22일 - 9월28일]' -> '4주차'. 주차 형식이 아니면 그대로 돌려준다."""
    match = _WEEK_PREFIX.match(section)
    return match.group(0) if match else section


def split_period(period: str) -> tuple[datetime | None, datetime | None]:
    """'2026-09-22 00:00:00 ~ 2026-09-27 23:59:59' -> (시작, 끝). 형식이 다르면 None."""
    parts = [part.strip() for part in period.split("~")]
    if len(parts) != 2:
        return None, None
    try:
        start = datetime.strptime(parts[0], "%Y-%m-%d %H:%M:%S")
        end = datetime.strptime(parts[1], "%Y-%m-%d %H:%M:%S")
    except ValueError:
        return None, None
    return start, end


def short_period(period: str) -> str:
    """'2026-09-22 00:00:00 ~ 2026-09-27 23:59:59' -> '09-22 00:00 ~ 09-27 23:59'"""
    start, end = split_period(period)
    if start is None or end is None:
        return period
    return f"{start:%m-%d %H:%M} ~ {end:%m-%d %H:%M}"


def still_open(period: str, now: datetime) -> bool:
    """출석 인정 기간이 아직 끝나지 않았는지. (기간을 모르면 False)"""
    _, end = split_period(period)
    return end is not None and now <= end


def length_to_seconds(length: str) -> int | None:
    """'02:28:06' -> 8886, '23:34' -> 1414. 형식이 다르면 None."""
    parts = length.split(":")
    if not 2 <= len(parts) <= 3 or not all(part.isdigit() for part in parts):
        return None
    seconds = 0
    for part in parts:
        seconds = seconds * 60 + int(part)
    return seconds


# ---------- 과목 종류 (교과·비교과) ----------


def is_extracurricular(labels: list[str]) -> bool | None:
    """메인 화면 과목 카드의 라벨로 비교과인지 알아낸다. 모르면 None.

    예: ['eClass', '비교과'] -> True, ['교과', '학부'] -> False, [] -> None
    비교과는 출석부 대신 학습진도현황 표가 있다. (2026-11-16 확인)
    """
    if "비교과" in labels:
        return True
    if "교과" in labels:
        return False
    return None


# ---------- 학습진도현황 (출석부가 없는 과목) ----------


@dataclass
class LearningProgressRow:
    """학습진도현황 표의 한 줄. 출석 O/X 칸 대신 요구시간과 학습시간이 있다."""

    week: str
    title: str
    required: str  # 출석인정 요구시간 (예: '16:43')
    studied: str  # 총 학습시간 (예: '27:59'). 아직 안 봤으면 빈 문자열
    period: str


def progress_to_attendance(rows: list[LearningProgressRow]) -> list[AttendanceRow]:
    """학습진도현황 줄을 온라인출석부 줄과 같은 모양으로 바꾼다.

    총 학습시간이 출석인정 요구시간 이상이면 'O', 모자라거나 비어 있으면 'X'.
    요구시간을 알 수 없으면 학습시간이 있기만 하면 'O'로 본다.
    """
    converted: list[AttendanceRow] = []
    for row in rows:
        studied = length_to_seconds(row.studied) or 0
        required = length_to_seconds(row.required)
        done = studied >= required if required is not None else studied > 0
        converted.append(
            AttendanceRow(
                week=row.week,
                title=row.title,
                attended="O" if done else "X",
                period=row.period,
            )
        )
    return converted


# ---------- 합치기 ----------


def merge_attendance(
    videos: list[VideoLecture], rows: list[AttendanceRow]
) -> list[VideoLecture]:
    """과목 첫 화면의 영상 목록에 온라인출석부의 출석 O/X를 제목으로 맞춰 채운다.

    - 온라인출석부에 없는 영상은 attended=None(출석 대상 아님)으로 둔다.
    - 첫 화면에서 못 찾은 온라인출석부 줄도 버리지 않고 링크 없이 뒤에 붙인다.
    """
    unmatched = list(rows)
    for video in videos:
        row = next((r for r in unmatched if r.title == video.title), None)
        if row is None:
            continue
        unmatched.remove(row)
        video.attended = row.attended == "O"
        if not video.period:
            video.period = row.period

    leftovers = [
        VideoLecture(
            section=f"{row.week}주차",
            title=row.title,
            url="",
            viewer_url="",
            period=row.period,
            length="",
            attended=row.attended == "O",
        )
        for row in unmatched
    ]
    return videos + leftovers


# ---------- 사람용: 마크다운 ----------


def format_attendance_markdown(
    weeks: list[WeekStatus],
    counts: list[str],
    videos: list[VideoLecture],
    checked_at: datetime,
    course_labels: list[str] | None = None,
) -> str:
    """출석현황.md 내용을 만든다. 출석이 안 된 영상은 맨 위에 따로 모아 보여 준다."""
    lines = ["# 출석 현황", "", f"확인 시각: {checked_at:%Y-%m-%d %H:%M}", ""]
    if course_labels:
        lines += [f"과목 종류: {' '.join(course_labels)}", ""]
    if counts:
        lines += [" · ".join(counts), ""]

    not_attended = [video for video in videos if video.attended is False]
    to_watch = [v for v in not_attended if still_open(v.period, checked_at)]
    missed = [v for v in not_attended if v not in to_watch]
    if to_watch:
        lines += ["## 아직 안 본 강의 (지금 보면 출석 인정)", ""]
        lines += [_not_attended_line(video) for video in to_watch]
        lines.append("")
    if missed:
        lines += ["## 출석 인정 기간이 지난 강의", ""]
        lines += [_not_attended_line(video) for video in missed]
        lines.append("")

    checked_weeks = [week for week in weeks if week.status != "-"]
    if checked_weeks:
        lines += ["## 주차별 출석", "", "| 주차 | 출석 |", "|---|---|"]
        lines += [f"| {week.week} | {week.status} |" for week in checked_weeks]
        lines.append("")

    if videos:
        lines += [
            "## 강의 영상별",
            "",
            "| 주차 | 강의 | 출석 인정 기간 | 영상 길이 | 출석 |",
            "|---|---|---|---|---|",
        ]
        for video in videos:
            lines.append(
                f"| {week_label(video.section)} | {_title_link(video)} "
                f"| {short_period(video.period)} | {video.length} "
                f"| {_attended_mark(video.attended)} |"
            )
        lines += ["", "출석 칸의 '-'는 출석에 반영되지 않는 영상입니다.", ""]

    return "\n".join(lines)


def _title_link(video: VideoLecture) -> str:
    """제목을 영상 페이지 링크로 만든다. 표가 깨지지 않게 '|'는 바꾼다."""
    title = video.title.replace("|", "/")
    return f"[{title}]({video.url})" if video.url else title


def _attended_mark(attended: bool | None) -> str:
    if attended is None:
        return "-"
    return "O" if attended else "X"


def _not_attended_line(video: VideoLecture) -> str:
    return (
        f"- {week_label(video.section)} {_title_link(video)} "
        f"(인정 기간 {short_period(video.period) or '모름'}, "
        f"영상 길이 {video.length or '모름'})"
    )


# ---------- 프로그램용: JSON ----------


def attendance_data(
    course_id: str,
    course_name: str,
    weeks: list[WeekStatus],
    counts: list[str],
    videos: list[VideoLecture],
    checked_at: datetime,
    course_labels: list[str] | None = None,
) -> dict:
    """data.json에 저장할 내용. 다른 기능(캘린더·알림·영상 자동 보기)이 읽기 쉽게,
    날짜는 ISO 형식, 길이는 초, 출석은 true/false/null(출석 대상 아님)로 둔다.
    course_labels: 메인 화면 과목 카드의 라벨 (예: ['eClass', '비교과']). 모르면 None.
    """
    lectures = []
    for video in videos:
        start, end = split_period(video.period)
        lecture = asdict(video)
        lecture.update(
            week=week_label(video.section),
            start=start.isoformat() if start else None,
            end=end.isoformat() if end else None,
            length_seconds=length_to_seconds(video.length),
        )
        lectures.append(lecture)

    return {
        "version": DATA_VERSION,
        "course_id": course_id,
        "course_name": course_name,
        "fetched_at": checked_at.isoformat(timespec="seconds"),
        # 과목 종류. extracurricular: 비교과면 true, 교과면 false, 모르면 null
        "course_labels": course_labels or [],
        "extracurricular": is_extracurricular(course_labels or []),
        "attendance": {
            "counts": _parse_counts(counts),
            "weeks": [asdict(week) for week in weeks],
        },
        "lectures": lectures,
    }


def _parse_counts(counts: list[str]) -> dict[str, int]:
    """['출석 3', '결석 1'] -> {'출석': 3, '결석': 1}"""
    result: dict[str, int] = {}
    for item in counts:
        label, _, number = item.rpartition(" ")
        if number.isdigit():
            result[label] = int(number)
    return result
