"""동영상 강의 및 과제 마감 임박 알림 관리 및 핸드폰 알림 발송 모듈.

- 1. 동영상 강의 시청 기간 인식 및 미시청 강의 마감 임박 순 정렬
- 2. 미제출 과제 마감 임박 순 정렬 및 알림
- 3. 사용자가 지정한 시간 공백(간격) 및 마감 전 기준 시간 적용
- 4. 공지사항 일정 알림
- 5. 핸드폰(스마트폰) 푸시 알림(ntfy.sh) 전송
"""

import json
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Literal

from lms_mate.config import NOTICES_SCHEDULES_FILENAME
from lms_mate.lms.collectors.assignments import ASSIGNMENTS_DATA_FILENAME
from lms_mate.lms.collectors.attendance import DATA_FILENAME
from lms_mate.settings import Settings

# 마지막 알림 발송 시각 기록 파일 (시간 공백 유지용)
ALERT_STATE_FILE = Path.home() / ".lms_mate" / "alert_state.json"


@dataclass
class AlertItem:
    """사용자에게 알릴 개별 항목."""

    item_type: Literal["lecture", "assignment", "notice"]
    course_name: str
    title: str
    deadline: datetime
    deadline_str: str
    time_remaining: timedelta
    time_remaining_str: str
    url: str
    details: str
    priority: int  # 남은 시간이 적을수록 높은 우선순위 (정렬용)


def format_remaining_time(td: timedelta) -> str:
    """남은 시간을 사람이 읽기 쉬운 글자로 변환."""
    total_seconds = int(td.total_seconds())
    if total_seconds < 0:
        return "기한 만료"
    days = total_seconds // 86400
    hours = (total_seconds % 86400) // 3600
    minutes = (total_seconds % 3600) // 60

    if days > 0:
        return f"{days}일 {hours}시간 남음"
    elif hours > 0:
        return f"{hours}시간 {minutes}분 남음 (마감 임박!)"
    else:
        return f"{minutes}분 남음 (⚠️ 즉시 필요!)"


def collect_pending_alerts(
    save_dir: Path,
    settings: Settings,
    now: datetime | None = None,
) -> tuple[list[AlertItem], list[AlertItem], list[AlertItem]]:
    """모든 과목에서 마감 임박 동영상 강의, 미제출 과제, 공지 일정을 수집하여 반환한다.

    모든 항목은 마감이 얼마 남지 않은 순서(우선순위 순)로 정렬된다.
    반환: (마감 임박 강의 리스트, 미제출 과제 리스트, 공지 일정 리스트)
    """
    if now is None:
        now = datetime.now()

    lecture_alerts: list[AlertItem] = []
    assignment_alerts: list[AlertItem] = []
    notice_alerts: list[AlertItem] = []

    if not save_dir.exists():
        return lecture_alerts, assignment_alerts, notice_alerts

    custom_max_hours = max(
        [
            int(t.get("total_hours", 0))
            for t in getattr(settings, "custom_alert_times", [])
        ]
        or [72]
    )
    lecture_limit = timedelta(hours=max(settings.lecture_alert_hours, custom_max_hours))
    assignment_limit = timedelta(
        hours=max(settings.assignment_alert_hours, custom_max_hours)
    )

    course_dirs = [
        p for p in save_dir.iterdir() if p.is_dir() and not p.name.startswith(".")
    ]

    for course_dir in course_dirs:
        course_name = course_dir.name

        # 1. 동영상 강의 (data.json)
        data_file = course_dir / DATA_FILENAME
        if data_file.exists():
            try:
                data = json.loads(data_file.read_text(encoding="utf-8"))
                for lec in data.get("lectures", []):
                    attended = lec.get("attended")
                    end_str = lec.get("end")
                    if attended is False and end_str:
                        end_dt = datetime.fromisoformat(end_str)
                        rem = end_dt - now
                        # 아직 기한이 남아있고, 사용자가 지정한 알림 기준 시간 이내인 경우
                        if timedelta(0) <= rem <= lecture_limit:
                            lecture_alerts.append(
                                AlertItem(
                                    item_type="lecture",
                                    course_name=course_name,
                                    title=lec.get("title", "강의"),
                                    deadline=end_dt,
                                    deadline_str=end_dt.strftime("%m-%d %H:%M"),
                                    time_remaining=rem,
                                    time_remaining_str=format_remaining_time(rem),
                                    url=lec.get("viewer_url") or lec.get("url", ""),
                                    details=f"주차: {lec.get('week', '')} | 길이: {lec.get('length', '')}",
                                    priority=int(rem.total_seconds()),
                                )
                            )
            except OSError, ValueError, TypeError, KeyError:
                continue

        # 2. 과제 (assignments.json)
        assign_file = course_dir / ASSIGNMENTS_DATA_FILENAME
        if assign_file.exists():
            try:
                assignments = json.loads(assign_file.read_text(encoding="utf-8"))
                for a in assignments:
                    submitted = a.get("submitted", False)
                    due_str = a.get("due_date")
                    if not submitted and due_str:
                        due_dt = datetime.fromisoformat(due_str)
                        rem = due_dt - now
                        if timedelta(0) <= rem <= assignment_limit:
                            assignment_alerts.append(
                                AlertItem(
                                    item_type="assignment",
                                    course_name=course_name,
                                    title=a.get("title", "과제"),
                                    deadline=due_dt,
                                    deadline_str=due_dt.strftime("%m-%d %H:%M"),
                                    time_remaining=rem,
                                    time_remaining_str=format_remaining_time(rem),
                                    url=a.get("url", ""),
                                    details=f"주차: {a.get('section', '')} | 상태: {a.get('status', '미제출')}",
                                    priority=int(rem.total_seconds()),
                                )
                            )
            except OSError, ValueError, TypeError, KeyError:
                continue

        # 3. 공지사항 일정 (공지일정.json)
        sched_file = course_dir / NOTICES_SCHEDULES_FILENAME
        if sched_file.exists():
            try:
                schedules = json.loads(sched_file.read_text(encoding="utf-8"))
                for s in schedules:
                    start_str = s.get("start")
                    if start_str:
                        start_dt = datetime.fromisoformat(start_str)
                        rem = start_dt - now
                        if rem >= -timedelta(hours=12):  # 12시간 전까지는 보여줌
                            notice_alerts.append(
                                AlertItem(
                                    item_type="notice",
                                    course_name=course_name,
                                    title=s.get("event_title", "일정"),
                                    deadline=start_dt,
                                    deadline_str=start_dt.strftime("%m-%d %H:%M"),
                                    time_remaining=rem,
                                    time_remaining_str=format_remaining_time(rem)
                                    if rem >= timedelta(0)
                                    else "진행 중/종료",
                                    url=s.get("notice_url", ""),
                                    # 키워드는 제목(event_title)에 이미 들어 있어 따로 적지 않는다.
                                    details=f"요약: {s.get('snippet', '')}",
                                    priority=int(rem.total_seconds())
                                    if rem >= timedelta(0)
                                    else 0,
                                )
                            )
            except OSError, ValueError, TypeError, KeyError:
                continue

    # 1-1 & 2: 마감이 얼마 남지 않은 순서대로 우선순위 정렬 (오름차순)
    lecture_alerts.sort(key=lambda x: x.priority)
    assignment_alerts.sort(key=lambda x: x.priority)
    notice_alerts.sort(key=lambda x: x.priority)

    return lecture_alerts, assignment_alerts, notice_alerts


# ---------- 알리기 시간 공백(간격) 검사 및 핸드폰 전송 ----------


def should_send_phone_alert(item_type: str, interval_hours: int, now: datetime) -> bool:
    """사용자가 지정한 알리기 시간 공백(간격)이 지났는지 검사한다."""
    if not ALERT_STATE_FILE.exists():
        return True

    try:
        state = json.loads(ALERT_STATE_FILE.read_text(encoding="utf-8"))
        last_str = state.get(f"last_{item_type}_alert")
        if not last_str:
            return True
        last_dt = datetime.fromisoformat(last_str)
        return (now - last_dt) >= timedelta(hours=interval_hours)
    except OSError, ValueError, TypeError:
        return True


def record_phone_alert_sent(item_type: str, now: datetime) -> None:
    """알림 발송 시각을 저장하여 다음 시간 공백을 계산한다."""
    ALERT_STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    state = {}
    if ALERT_STATE_FILE.exists():
        try:
            state = json.loads(ALERT_STATE_FILE.read_text(encoding="utf-8"))
        except OSError, ValueError:
            state = {}

    state[f"last_{item_type}_alert"] = now.isoformat()
    ALERT_STATE_FILE.write_text(json.dumps(state, indent=2), encoding="utf-8")


def send_phone_push(topic: str, title: str, message: str, click_url: str = "") -> bool:
    """ntfy.sh를 통해 스마트폰 푸시 알림을 즉시 전송한다.

    회원가입 없이 스마트폰 ntfy 앱에서 topic만 추가하면 즉시 팝업 알림이 울립니다.
    """
    if not topic or not topic.strip():
        return False

    url = f"https://ntfy.sh/{topic.strip()}"
    headers = {
        "Title": title.encode("utf-8"),
        "Priority": "high",
        "Tags": "warning,bell",
    }
    if click_url:
        headers["Click"] = click_url

    data = message.encode("utf-8")
    req = urllib.request.Request(url, data=data, headers=headers, method="POST")

    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.status in (200, 201)
    except urllib.error.URLError, TimeoutError, OSError:
        return False


def dispatch_phone_notifications(
    save_dir: Path,
    settings: Settings,
    force: bool = False,
    now: datetime | None = None,
) -> tuple[int, str]:
    """사용자 설정 시간 공백 및 조건을 확인하여 스마트폰으로 마감 임박 알림을 발송한다.

    반환: (발송된 알림 개수, 결과 메시지)
    """
    if now is None:
        now = datetime.now()

    if not settings.enable_phone_alert:
        return 0, "핸드폰 알림 설정이 꺼져 있습니다."

    topic = settings.phone_alert_topic
    if not topic:
        return 0, "핸드폰 알림 수신 토픽이 설정되지 않았습니다. (설정 탭에서 지정)"

    lectures, assignments, _ = collect_pending_alerts(save_dir, settings, now)
    sent_count = 0

    # 1. 미시청 강의 알림 (시간 공백 체크)
    if lectures and (
        force
        or should_send_phone_alert("lecture", settings.lecture_interval_hours, now)
    ):
        top = lectures[0]
        count = len(lectures)
        title = f"📢 [LMS] 미시청 강의 {count}개 마감 임박!"
        body_lines = [
            f"가장 급한 강의: {top.title} ({top.course_name})",
            f"남은 시간: {top.time_remaining_str} ({top.deadline_str}까지)",
        ]
        if count > 1:
            body_lines.append(f"외 {count - 1}개의 강의가 마감 전입니다.")
        body = "\n".join(body_lines)

        if send_phone_push(topic, title, body, click_url=top.url):
            record_phone_alert_sent("lecture", now)
            sent_count += 1

    # 2. 미제출 과제 알림 (시간 공백 체크)
    if assignments and (
        force
        or should_send_phone_alert(
            "assignment", settings.assignment_interval_hours, now
        )
    ):
        top = assignments[0]
        count = len(assignments)
        title = f"⚠️ [LMS] 미제출 과제 {count}개 마감 임박!"
        body_lines = [
            f"과제명: {top.title} ({top.course_name})",
            f"마감 시한: {top.deadline_str} ({top.time_remaining_str})",
            "지금 바로 LMS에 제출하세요!",
        ]
        if count > 1:
            body_lines.append(f"외 {count - 1}개의 미제출 과제가 있습니다.")
        body = "\n".join(body_lines)

        if send_phone_push(topic, title, body, click_url=top.url):
            record_phone_alert_sent("assignment", now)
            sent_count += 1

    if sent_count > 0:
        return (
            sent_count,
            f"핸드폰으로 알림 {sent_count}건을 성공적으로 전송했습니다. (토픽: {topic})",
        )
    else:
        return 0, "현재 조건에 맞는 새 알림이 없거나 시간 공백(간격) 대기 중입니다."
