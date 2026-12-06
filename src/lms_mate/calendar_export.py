"""스마트폰 캘린더(구글 캘린더, 삼성 캘린더, 애플 캘린더 등) 연동을 위한 iCalendar (.ics) 파일 생성기.

- 동영상 강의 시청 기간 (마감 알림 VALARM 포함)
- 미제출 과제 마감 기한 (마감 알림 VALARM 포함)
- 공지사항에서 감지된 시험/휴강/특강 등 일정
- RFC 5545 표준 준수 및 스마트폰 알림 트리거 설정
"""

import json
import re
from datetime import datetime, timedelta
from pathlib import Path

from lms_mate.config import NOTICES_SCHEDULES_FILENAME
from lms_mate.lms.collectors.assignments import ASSIGNMENTS_DATA_FILENAME
from lms_mate.lms.collectors.attendance import DATA_FILENAME
from lms_mate.settings import Settings


def _escape_ics_text(text: str) -> str:
    """iCalendar 표준에 맞게 특수문자를 이스케이프한다."""
    if not text:
        return ""
    text = text.replace("\\", "\\\\")
    text = text.replace(";", "\\;")
    text = text.replace(",", "\\,")
    text = text.replace("\r\n", "\\n").replace("\n", "\\n").replace("\r", "\\n")
    return text


def _to_ics_datetime(dt: datetime) -> str:
    """datetime을 iCalendar 형식 (YYYYMMDDTHHMMSS)으로 변환."""
    return dt.strftime("%Y%m%dT%H%M%S")


def _parse_iso_or_none(dt_str: str | None) -> datetime | None:
    if not dt_str:
        return None
    try:
        return datetime.fromisoformat(dt_str)
    except ValueError:
        return None


def generate_ics_calendar(
    save_dir: Path,
    output_path: Path,
    settings: Settings,
    now: datetime | None = None,
) -> int:
    """저장 폴더 내 모든 과목의 강의, 과제, 공지 일정을 모아 iCalendar(.ics) 파일을 생성한다.

    생성된 일정 개수를 반환한다.
    """
    if now is None:
        now = datetime.now()

    events: list[str] = []
    course_dirs = [
        p for p in save_dir.iterdir() if p.is_dir() and not p.name.startswith(".")
    ]

    # 사용자가 추가한 알림 시간 목록 (시간 단위)
    custom_hours = [
        int(t["total_hours"])
        for t in getattr(settings, "custom_alert_times", [])
        if isinstance(t, dict) and t.get("total_hours")
    ] or [settings.lecture_interval_hours, 24, 3, 1]

    for course_dir in course_dirs:
        course_name = course_dir.name

        # 1. 동영상 강의 시청 기간 수집
        data_json_path = course_dir / DATA_FILENAME
        if data_json_path.exists():
            try:
                data = json.loads(data_json_path.read_text(encoding="utf-8"))
                lectures = data.get("lectures", [])
                for lec in lectures:
                    # 출석 필요 강의이거나 아직 미출석인 강의
                    attended = lec.get("attended")
                    end_dt = _parse_iso_or_none(lec.get("end"))
                    start_dt = _parse_iso_or_none(lec.get("start")) or (
                        end_dt - timedelta(hours=2) if end_dt else None
                    )

                    if end_dt and end_dt >= now and attended is False:
                        title = f"[강의 시청] {course_name} - {lec.get('title', '동영상 강의')}"
                        desc = (
                            f"과목: {course_name}\\n"
                            f"주차: {lec.get('week', '')}\\n"
                            f"강의명: {lec.get('title', '')}\\n"
                            f"인정 기간: {lec.get('period', '')}\\n"
                            f"영상 길이: {lec.get('length', '')}\\n"
                            f"시청 주소: {lec.get('viewer_url') or lec.get('url', '')}"
                        )
                        event_ics = _create_event(
                            uid=f"lecture-{course_dir.name}-{lec.get('title')}-{_to_ics_datetime(end_dt)}@lms-mate",
                            summary=title,
                            dtstart=start_dt or end_dt,
                            dtend=end_dt,
                            description=desc,
                            url=lec.get("viewer_url") or lec.get("url", ""),
                            alarm_hours_before=custom_hours,
                        )
                        events.append(event_ics)
            except OSError, ValueError, TypeError, KeyError:
                continue

        # 2. 과제 마감 일정 수집
        assign_json_path = course_dir / ASSIGNMENTS_DATA_FILENAME
        if assign_json_path.exists():
            try:
                assignments = json.loads(assign_json_path.read_text(encoding="utf-8"))
                for a in assignments:
                    due_dt = _parse_iso_or_none(a.get("due_date"))
                    submitted = a.get("submitted", False)
                    if due_dt and due_dt >= now and not submitted:
                        start_dt = due_dt - timedelta(hours=1)
                        title = f"[과제 마감] {course_name} - {a.get('title', '과제')}"
                        desc = (
                            f"과목: {course_name}\\n"
                            f"주차: {a.get('section', '')}\\n"
                            f"과제명: {a.get('title', '')}\\n"
                            f"마감 일시: {a.get('due_date_raw') or due_dt}\\n"
                            f"제출 상태: {a.get('status', '미제출')}\\n"
                            f"과제 링크: {a.get('url', '')}"
                        )
                        event_ics = _create_event(
                            uid=f"assign-{course_dir.name}-{a.get('title')}-{_to_ics_datetime(due_dt)}@lms-mate",
                            summary=title,
                            dtstart=start_dt,
                            dtend=due_dt,
                            description=desc,
                            url=a.get("url", ""),
                            alarm_hours_before=custom_hours,
                        )
                        events.append(event_ics)
            except OSError, ValueError, TypeError, KeyError:
                continue

        # 3. 공지사항 일정 수집
        schedules_path = course_dir / NOTICES_SCHEDULES_FILENAME
        if schedules_path.exists():
            try:
                schedules = json.loads(schedules_path.read_text(encoding="utf-8"))
                for s in schedules:
                    start_dt = _parse_iso_or_none(s.get("start"))
                    end_dt = _parse_iso_or_none(s.get("end")) or (
                        start_dt + timedelta(hours=2) if start_dt else None
                    )
                    if start_dt and start_dt >= now - timedelta(days=1):
                        # 과제 마감과 같은 모양: '[공지일정] 과목 - 일정 이름'
                        title = (
                            f"[공지일정] {course_name} - {s.get('event_title', '일정')}"
                        )
                        desc = (
                            f"과목: {course_name}\\n"
                            f"구분: {s.get('keyword', '')}\\n"
                            f"공지제목: {s.get('notice_title', '')}\\n"
                            f"내용요약: {s.get('snippet', '')}\\n"
                            f"공지링크: {s.get('notice_url', '')}"
                        )
                        event_ics = _create_event(
                            uid=f"schedule-{course_dir.name}-{s.get('keyword')}-{_to_ics_datetime(start_dt)}@lms-mate",
                            summary=title,
                            dtstart=start_dt,
                            dtend=end_dt,
                            description=desc,
                            url=s.get("notice_url", ""),
                            alarm_hours_before=[24, 2],
                        )
                        events.append(event_ics)
            except OSError, ValueError, TypeError, KeyError:
                continue

    ics_content = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//LMS Mate//Kyonggi LMS Mate//KO",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        "X-WR-CALNAME:LMS Mate 학사 일정",
        "X-WR-TIMEZONE:Asia/Seoul",
        *events,
        "END:VCALENDAR",
        "",
    ]

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text("\r\n".join(ics_content), encoding="utf-8")
    return len(events)


def _create_event(
    uid: str,
    summary: str,
    dtstart: datetime,
    dtend: datetime,
    description: str,
    url: str = "",
    alarm_hours_before: list[int] | None = None,
) -> str:
    """단일 VEVENT 문자열 생성 (스마트폰 알림용 VALARM 포함)."""
    now_ics = _to_ics_datetime(datetime.now())
    clean_uid = re.sub(r"[^a-zA-Z0-9@._-]", "_", uid)

    lines = [
        "BEGIN:VEVENT",
        f"UID:{clean_uid}",
        f"DTSTAMP:{now_ics}",
        f"DTSTART:{_to_ics_datetime(dtstart)}",
        f"DTEND:{_to_ics_datetime(dtend)}",
        f"SUMMARY:{_escape_ics_text(summary)}",
        f"DESCRIPTION:{_escape_ics_text(description)}",
    ]
    if url:
        lines.append(f"URL:{url}")

    # 스마트폰 캘린더 알림 (VALARM) 설정: 마감 N시간 전 핸드폰 팝업 알림
    if alarm_hours_before:
        for hours in alarm_hours_before:
            if hours <= 0:
                continue
            lines.extend(
                [
                    "BEGIN:VALARM",
                    "ACTION:DISPLAY",
                    f"DESCRIPTION:{_escape_ics_text(summary)} 마감 알림",
                    f"TRIGGER:-PT{hours}H",
                    "END:VALARM",
                ]
            )

    lines.append("END:VEVENT")
    return "\r\n".join(lines)
