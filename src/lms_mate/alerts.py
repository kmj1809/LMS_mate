"""동영상 강의 및 과제 마감 임박 알림 관리 및 핸드폰 알림 발송 모듈.

- 1. 동영상 강의 시청 기간 인식 및 미시청 강의 마감 임박 순 정렬
- 2. 미제출 과제 마감 임박 순 정렬 및 알림
- 3. 사용자가 지정한 시간 공백(간격) 및 마감 전 기준 시간 적용
- 4. 공지사항 일정 알림
- 5. 핸드폰(스마트폰) 푸시 알림(ntfy.sh) 전송
- 6. 마감 전 알림을 ntfy.sh 서버에 미리 예약 (PC가 꺼져 있어도 제시간에 울림)
"""

import hashlib
import json
import threading
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Literal

from lms_mate.beta_notify import dispatch_beta_notifications
from lms_mate.config import NOTICES_SCHEDULES_FILENAME
from lms_mate.lms.collectors.assignments import ASSIGNMENTS_DATA_FILENAME
from lms_mate.lms.collectors.attendance import DATA_FILENAME
from lms_mate.ntfy import (
    MAX_DELAY_SECONDS,
    MIN_DELAY_SECONDS,
    cancel_phone_push,
    send_phone_push,
)
from lms_mate.settings import Settings

# 마지막 알림 발송 시각 기록 파일 (시간 공백 유지용)
ALERT_STATE_FILE = Path.home() / ".lms_mate" / "alert_state.json"
# ntfy.sh에 예약해 둔 알림 목록 (취소·중복 방지용)
PHONE_SCHEDULE_FILE = Path.home() / ".lms_mate" / "phone_schedule.json"
# 한 번에 예약해 둘 알림 수의 상한 (ntfy.sh 하루 250건 제한 안쪽으로)
MAX_SCHEDULED_REMINDERS = 60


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
        return f"{minutes}분 남음 (즉시 필요!)"


def collect_pending_alerts(
    save_dir: Path,
    settings: Settings,
    now: datetime | None = None,
    max_ahead: timedelta | None = None,
) -> tuple[list[AlertItem], list[AlertItem], list[AlertItem]]:
    """모든 과목에서 마감 임박 동영상 강의, 미제출 과제, 공지 일정을 수집하여 반환한다.

    모든 항목은 마감이 얼마 남지 않은 순서(우선순위 순)로 정렬된다.
    max_ahead를 주면 설정의 알림 기준 시간 대신 '지금부터 이 시간 안에 마감'인 강의·과제를 모은다.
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
    if max_ahead is not None:
        lecture_limit = assignment_limit = max_ahead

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

    topics = settings.phone_alert_topics()
    if not topics:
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

        if any(send_phone_push(t, title, body, click_url=top.url) for t in topics):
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

        if any(send_phone_push(t, title, body, click_url=top.url) for t in topics):
            record_phone_alert_sent("assignment", now)
            sent_count += 1

    if sent_count > 0:
        return (
            sent_count,
            f"핸드폰으로 알림 {sent_count}건을 성공적으로 전송했습니다.",
        )
    else:
        return 0, "현재 조건에 맞는 새 알림이 없거나 시간 공백(간격) 대기 중입니다."


# ---------- 마감 전 알림 예약 (ntfy.sh 예약 전송) ----------
#
# '자료 받기'나 '새로고침'이 끝날 때, 설정의 알림 시점(예: 1일 전, 3시간 전)마다
# 알림을 ntfy.sh 서버에 미리 맡겨 둔다. 그러면 PC가 꺼져 있어도 제시간에 핸드폰이 울린다.
# ntfy.sh는 3일 뒤까지만 예약을 받으므로, 그보다 먼 알림은 다음 실행 때 예약한다.
# 제출·출석이 확인되거나 마감이 바뀌어 필요 없어진 예약은 취소한다.


@dataclass
class PlannedReminder:
    """ntfy.sh에 예약할 알림 하나."""

    sequence_id: str  # 예약을 취소할 때 쓰는 이름 (항목·마감·알림 시점마다 다름)
    deliver_at: datetime
    title: str
    message: str
    click_url: str


def _reminder_id(item: AlertItem, hours_before: int) -> str:
    """항목·마감 시각·알림 시점이 같으면 늘 같은 이름. (같은 알림을 두 번 예약하지 않게)"""
    key = "|".join(
        [
            item.item_type,
            item.course_name,
            item.title,
            item.deadline.isoformat(),
            str(hours_before),
        ]
    )
    return "lms" + hashlib.sha256(key.encode("utf-8")).hexdigest()[:24]


def _alert_offsets(settings: Settings) -> list[tuple[int, str]]:
    """설정의 알림 시점 목록. 반환: [(마감 몇 시간 전, '3시간 전' 같은 이름), ...]"""
    offsets: list[tuple[int, str]] = []
    for entry in settings.custom_alert_times:
        if not isinstance(entry, dict):
            continue
        try:
            hours = int(entry.get("total_hours", 0))
        except TypeError, ValueError:
            continue
        if hours > 0:
            offsets.append((hours, str(entry.get("label") or f"{hours}시간 전")))
    return offsets


def plan_phone_reminders(
    save_dir: Path, settings: Settings, now: datetime
) -> list[PlannedReminder]:
    """'마감 N시간 전' 알림 가운데 지금 ntfy.sh에 예약할 수 있는 것(3일 안에 울릴 것)을 고른다.

    울릴 시각이 빠른 순서로, 많아도 MAX_SCHEDULED_REMINDERS개까지.
    """
    offsets = _alert_offsets(settings)
    if not offsets:
        return []

    earliest = now + timedelta(seconds=MIN_DELAY_SECONDS)
    # 보내는 동안 시간이 흘러도 3일을 넘지 않게 5분 여유를 둔다.
    latest = now + timedelta(seconds=MAX_DELAY_SECONDS) - timedelta(minutes=5)
    longest_offset = timedelta(hours=max(hours for hours, _ in offsets))
    lectures, assignments, _ = collect_pending_alerts(
        save_dir, settings, now, max_ahead=(latest - now) + longest_offset
    )

    planned: list[PlannedReminder] = []
    for item in lectures + assignments:
        kind = "강의" if item.item_type == "lecture" else "과제"
        for hours, label in offsets:
            deliver_at = item.deadline - timedelta(hours=hours)
            if not earliest <= deliver_at <= latest:
                continue
            planned.append(
                PlannedReminder(
                    sequence_id=_reminder_id(item, hours),
                    deliver_at=deliver_at,
                    title=f"[LMS] {kind} 마감 {label}",
                    message=(
                        f"{item.title} ({item.course_name})\n마감: {item.deadline_str}"
                    ),
                    click_url=item.url,
                )
            )
    planned.sort(key=lambda reminder: reminder.deliver_at)
    return planned[:MAX_SCHEDULED_REMINDERS]


def _load_phone_schedule(state_file: Path) -> tuple[str, dict[str, str]]:
    """예약 기록 읽기. 반환: (예약한 토픽, {예약 이름: 울릴 시각 ISO})"""
    try:
        saved = json.loads(state_file.read_text(encoding="utf-8"))
        topic = saved.get("topic", "")
        reminders = saved.get("reminders", {})
    except OSError, ValueError, AttributeError:
        return "", {}
    if not isinstance(topic, str) or not isinstance(reminders, dict):
        return "", {}
    return topic, {str(key): str(value) for key, value in reminders.items()}


def _save_phone_schedule(
    state_file: Path, topic: str, reminders: dict[str, str]
) -> None:
    state_file.parent.mkdir(parents=True, exist_ok=True)
    state_file.write_text(
        json.dumps({"topic": topic, "reminders": reminders}, indent=2),
        encoding="utf-8",
    )


def _not_yet_delivered(reminders: dict[str, str], now: datetime) -> dict[str, str]:
    """이미 울린(울릴 시각이 지난) 예약은 기록에서 뺀다."""
    remaining: dict[str, str] = {}
    for sequence_id, deliver_at in reminders.items():
        try:
            if datetime.fromisoformat(deliver_at) > now:
                remaining[sequence_id] = deliver_at
        except ValueError:
            continue
    return remaining


def sync_phone_reminders(
    save_dir: Path,
    settings: Settings,
    now: datetime | None = None,
    state_file: Path = PHONE_SCHEDULE_FILE,
) -> str:
    """ntfy.sh에 예약해 둔 '마감 전' 알림을 지금 받아 둔 자료와 설정에 맞춘다.

    - 새로 필요한 예약은 보낸다.
    - 필요 없어진 예약(제출·출석 확인, 마감 변경, 알림 시점 삭제)은 취소한다.
    - 토픽이 바뀌면 예전 토픽의 예약을 모두 취소하고 새 토픽으로 다시 예약한다.
    - 핸드폰 알림이 꺼져 있으면 아직 울리지 않은 예약을 모두 취소한다.
    반환: 결과 한 줄
    """
    if now is None:
        now = datetime.now()

    old_topic, scheduled = _load_phone_schedule(state_file)
    scheduled = _not_yet_delivered(scheduled, now)

    topic = settings.phone_alert_topic.strip()
    enabled = settings.enable_phone_alert and bool(topic)
    planned = plan_phone_reminders(save_dir, settings, now) if enabled else []
    wanted = {reminder.sequence_id for reminder in planned}

    # 1. 필요 없어진 예약 취소 (토픽이 바뀌었으면 예전 토픽의 예약 전부)
    if old_topic != topic or not enabled:
        to_cancel = list(scheduled)
    else:
        to_cancel = [sid for sid in scheduled if sid not in wanted]
    canceled = cancel_failed = 0
    for sequence_id in to_cancel:
        if cancel_phone_push(old_topic, sequence_id):
            canceled += 1
        else:
            cancel_failed += 1
        del scheduled[sequence_id]

    # 2. 아직 예약하지 않은 알림 예약 (보조 토픽 2가 있으면 함께 예약)
    extra_topic = settings.phone_alert_topic_2.strip()
    if extra_topic == topic:
        extra_topic = ""
    added = add_failed = 0
    for reminder in planned:
        if reminder.sequence_id in scheduled:
            continue
        sent = send_phone_push(
            topic,
            reminder.title,
            reminder.message,
            click_url=reminder.click_url,
            deliver_at=reminder.deliver_at,
            sequence_id=reminder.sequence_id,
        )
        if extra_topic:
            send_phone_push(
                extra_topic,
                reminder.title,
                reminder.message,
                click_url=reminder.click_url,
                deliver_at=reminder.deliver_at,
                sequence_id=reminder.sequence_id,
            )
        if sent:
            scheduled[reminder.sequence_id] = reminder.deliver_at.isoformat()
            added += 1
        else:
            add_failed += 1

    _save_phone_schedule(state_file, topic, scheduled)

    if not enabled and not to_cancel:
        return "핸드폰 알림이 꺼져 있거나 토픽이 없어 예약하지 않았습니다."
    parts = [
        f"새로 예약 {added}건",
        f"취소 {canceled}건",
        f"예약 중 {len(scheduled)}건",
    ]
    if add_failed or cancel_failed:
        parts.append(f"실패 {add_failed + cancel_failed}건 (인터넷 연결을 확인하세요)")
    return "마감 전 알림 예약: " + ", ".join(parts)


def run_auto_alert_cycle(
    save_dir: Path,
    settings: Settings,
    now: datetime | None = None,
) -> str:
    """자동 알림 점검 1회 실행: ntfy 즉시 발송·예약 동기화 + Beta 알림 채널 발송."""
    if not settings.enable_phone_alert and not settings.enable_beta_features:
        return "자동 알림: 활성화된 알림 채널 없음"

    logs: list[str] = []
    sent_count = 0

    if settings.enable_phone_alert and settings.phone_alert_topics():
        sent_count, msg = dispatch_phone_notifications(save_dir, settings, now=now)
        logs.append(msg)
        logs.append(sync_phone_reminders(save_dir, settings, now=now))

    if settings.enable_beta_features:
        lectures, assignments, _ = collect_pending_alerts(save_dir, settings, now=now)
        if (lectures or assignments) and (
            sent_count > 0 or not settings.enable_phone_alert
        ):
            lines = [
                f"• [강의] {lec.course_name} - {lec.title} ({lec.time_remaining_str})"
                for lec in lectures[:3]
            ] + [
                f"• [과제] {a.course_name} - {a.title} ({a.time_remaining_str})"
                for a in assignments[:3]
            ]
            logs.extend(
                dispatch_beta_notifications(
                    "[LMS Mate] 자동 마감 임박 알림",
                    "\n".join(lines),
                    settings,
                )
            )

    return " / ".join(logs) if logs else "자동 알림: 점검 완료"


class AutoAlertScheduler:
    """앱 실행 중 백그라운드에서 주기적으로 마감 알림을 자동 점검·발송하는 스케줄러."""

    def __init__(
        self,
        settings_loader: Callable[[], Settings],
        on_log: Callable[[str], None] | None = None,
    ) -> None:
        self._load_settings = settings_loader
        self._on_log = on_log
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None

    @property
    def is_running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def apply(self, enabled: bool) -> None:
        """설정에 맞춰 자동 알림 백그라운드 스레드를 시작하거나 중지한다."""
        self.stop()
        if enabled:
            self.start()

    def start(self) -> None:
        if self.is_running:
            return
        self._stop_event = threading.Event()
        stop_event = self._stop_event

        def loop() -> None:
            while not stop_event.is_set():
                settings = self._load_settings()
                if not settings.auto_phone_alert_enabled:
                    return
                try:
                    summary = run_auto_alert_cycle(settings.save_path(), settings)
                    if self._on_log is not None:
                        self._on_log(f"[자동 알림] {summary}")
                except Exception as error:  # noqa: BLE001
                    if self._on_log is not None:
                        self._on_log(f"[자동 알림 오류] {error}")
                wait_sec = max(60, settings.auto_phone_alert_interval_minutes * 60)
                if stop_event.wait(timeout=wait_sec):
                    return

        self._thread = threading.Thread(
            target=loop, name="lms-mate-auto-alert", daemon=True
        )
        self._thread.start()

    def stop(self) -> None:
        self._stop_event.set()
        self._thread = None
