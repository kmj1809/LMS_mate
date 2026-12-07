"""alerts.py의 마감 전 알림 예약(sync_phone_reminders) 테스트.

ntfy.sh로 보내는 대신 예약·취소한 것을 기록하는 가짜를 쓴다.
"""

import json
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from lms_mate import alerts
from lms_mate.alerts import sync_phone_reminders
from lms_mate.lms.collectors.assignments import ASSIGNMENTS_DATA_FILENAME
from lms_mate.settings import Settings

NOW = datetime(2026, 12, 8, 12, 0)
TOPIC = "lms-mate-abcdefghijkl"


class FakeNtfy:
    def __init__(self) -> None:
        self.sent: list[dict] = []
        self.canceled: list[tuple[str, str]] = []

    def send(self, topic: str, title: str, message: str, **options: object) -> bool:
        self.sent.append({"topic": topic, "title": title, **options})
        return True

    def cancel(self, topic: str, sequence_id: str) -> bool:
        self.canceled.append((topic, sequence_id))
        return True


@pytest.fixture
def fake(monkeypatch: pytest.MonkeyPatch) -> FakeNtfy:
    fake_ntfy = FakeNtfy()
    monkeypatch.setattr(alerts, "send_phone_push", fake_ntfy.send)
    monkeypatch.setattr(alerts, "cancel_phone_push", fake_ntfy.cancel)
    return fake_ntfy


def _settings(topic: str = TOPIC, enabled: bool = True) -> Settings:
    return Settings(
        phone_alert_topic=topic,
        enable_phone_alert=enabled,
        custom_alert_times=[
            {"total_hours": 24, "label": "1일 전"},
            {"total_hours": 3, "label": "3시간 전"},
        ],
    )


def _write_assignment(save_dir: Path, due: datetime, submitted: bool) -> None:
    course_dir = save_dir / "자료구조"
    course_dir.mkdir(parents=True, exist_ok=True)
    (course_dir / ASSIGNMENTS_DATA_FILENAME).write_text(
        json.dumps(
            [
                {
                    "title": "과제1",
                    "due_date": due.isoformat(),
                    "submitted": submitted,
                    "url": "https://lms/a1",
                }
            ],
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )


def test_schedules_each_alert_time(tmp_path: Path, fake: FakeNtfy) -> None:
    due = NOW + timedelta(days=2)
    _write_assignment(tmp_path / "data", due, submitted=False)
    state = tmp_path / "schedule.json"

    sync_phone_reminders(tmp_path / "data", _settings(), NOW, state)

    assert [item["deliver_at"] for item in fake.sent] == [
        due - timedelta(hours=24),
        due - timedelta(hours=3),
    ]
    assert fake.sent[0]["title"] == "[LMS] 과제 마감 1일 전"
    assert fake.sent[0]["click_url"] == "https://lms/a1"

    # 다시 실행해도 같은 알림을 또 예약하지 않는다.
    sync_phone_reminders(tmp_path / "data", _settings(), NOW, state)
    assert len(fake.sent) == 2


def test_far_alerts_wait_for_next_run(tmp_path: Path, fake: FakeNtfy) -> None:
    """ntfy.sh는 3일 뒤까지만 예약하므로 그보다 먼 알림은 보내지 않는다."""
    due = NOW + timedelta(days=3, hours=12)
    _write_assignment(tmp_path / "data", due, submitted=False)

    sync_phone_reminders(tmp_path / "data", _settings(), NOW, tmp_path / "s.json")

    assert [item["deliver_at"] for item in fake.sent] == [due - timedelta(hours=24)]


def test_submitted_assignment_cancels_reminders(tmp_path: Path, fake: FakeNtfy) -> None:
    due = NOW + timedelta(days=2)
    state = tmp_path / "schedule.json"
    _write_assignment(tmp_path / "data", due, submitted=False)
    sync_phone_reminders(tmp_path / "data", _settings(), NOW, state)

    _write_assignment(tmp_path / "data", due, submitted=True)
    sync_phone_reminders(tmp_path / "data", _settings(), NOW, state)

    sent_ids = {item["sequence_id"] for item in fake.sent}
    assert {sid for _, sid in fake.canceled} == sent_ids


def test_topic_change_moves_reminders(tmp_path: Path, fake: FakeNtfy) -> None:
    due = NOW + timedelta(days=2)
    state = tmp_path / "schedule.json"
    _write_assignment(tmp_path / "data", due, submitted=False)
    sync_phone_reminders(tmp_path / "data", _settings(), NOW, state)

    new_topic = "lms-mate-zzzzzzzzzzzz"
    sync_phone_reminders(tmp_path / "data", _settings(topic=new_topic), NOW, state)

    assert len(fake.canceled) == 2
    assert all(topic == TOPIC for topic, _ in fake.canceled)
    assert [item["topic"] for item in fake.sent[2:]] == [new_topic, new_topic]


def test_turning_off_cancels_everything(tmp_path: Path, fake: FakeNtfy) -> None:
    due = NOW + timedelta(days=2)
    state = tmp_path / "schedule.json"
    _write_assignment(tmp_path / "data", due, submitted=False)
    sync_phone_reminders(tmp_path / "data", _settings(), NOW, state)

    sync_phone_reminders(tmp_path / "data", _settings(enabled=False), NOW, state)

    assert len(fake.canceled) == 2
    assert len(fake.sent) == 2


def test_delivered_reminders_are_not_canceled(tmp_path: Path, fake: FakeNtfy) -> None:
    """이미 울린 알림은 취소하지 않고 기록에서만 뺀다."""
    due = NOW + timedelta(days=2)
    state = tmp_path / "schedule.json"
    _write_assignment(tmp_path / "data", due, submitted=False)
    sync_phone_reminders(tmp_path / "data", _settings(), NOW, state)

    _write_assignment(tmp_path / "data", due, submitted=True)
    later = due - timedelta(hours=10)  # '1일 전' 알림은 이미 울린 뒤
    sync_phone_reminders(tmp_path / "data", _settings(), later, state)

    assert len(fake.canceled) == 1
