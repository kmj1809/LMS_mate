"""경기대 도서관 좌석 현황 조회 및 퇴실 알림 모듈 단위 테스트."""

from datetime import datetime

import pytest

from lms_mate import library_seats
from lms_mate.library_seats import (
    LibrarySeatError,
    LibrarySeatSession,
    SeatAvailability,
    cancel_checkout_alert,
    delete_library_credentials,
    library_login_username,
    load_library_credentials,
    parse_checkout_time,
    parse_seat_results,
    read_seats_from_page,
    save_library_credentials,
    schedule_checkout_alert,
)


def test_parse_seat_results_parses_available_zero_and_none() -> None:
    raw = [
        {"id": "team", "label": "TEAM", "siteName": "1F 창의토론실_TEAM", "available": 7},
        {"id": "rest", "label": "휴게석", "siteName": "1F 창의토론실_휴게석", "available": 0},
        {"id": "pc", "label": "PC석", "siteName": "1F 창의토론실_PC", "available": None},
    ]
    seats = parse_seat_results(raw)

    assert seats == [
        SeatAvailability("team", "TEAM", "1F 창의토론실_TEAM", 7),
        SeatAvailability("rest", "휴게석", "1F 창의토론실_휴게석", 0),
        SeatAvailability("pc", "PC석", "1F 창의토론실_PC", None),
    ]
    assert seats[0].status_text() == "7석"
    assert seats[1].status_text() == "만석 (0석)"
    assert seats[2].status_text() == "확인 불가"


def test_parse_seat_results_rejects_invalid_payload() -> None:
    with pytest.raises(LibrarySeatError):
        parse_seat_results("not-a-list")
    with pytest.raises(LibrarySeatError):
        parse_seat_results([])


def test_read_seats_from_page_evaluates_script() -> None:
    class FakePage:
        def evaluate(self, script: str):
            assert "1F 창의토론실_TEAM" in script
            return [
                {
                    "id": "team",
                    "label": "TEAM",
                    "siteName": "1F 창의토론실_TEAM",
                    "available": 3,
                }
            ]

    seats = read_seats_from_page(FakePage())  # type: ignore[arg-type]
    assert len(seats) == 1
    assert seats[0].available == 3


def test_session_read_current_when_not_open_raises() -> None:
    session = LibrarySeatSession()
    assert not session.is_open
    with pytest.raises(LibrarySeatError, match="열려 있지 않습니다"):
        session.read_current()
    session.close()


def test_parse_checkout_time_formats() -> None:
    now = datetime(2026, 12, 10, 17, 50, 0)
    assert parse_checkout_time("20:30", now=now) == datetime(2026, 12, 10, 20, 30)
    assert parse_checkout_time("이용시간 17:00 ~ 21:00", now=now) == datetime(
        2026, 12, 10, 21, 0
    )
    assert parse_checkout_time("2026-12-10 19:15", now=now) == datetime(
        2026, 12, 10, 19, 15
    )
    assert parse_checkout_time("1시간 20분 남음", now=now) == datetime(
        2026, 12, 10, 19, 10
    )
    assert parse_checkout_time("45분", now=now) == datetime(2026, 12, 10, 18, 35)
    assert parse_checkout_time("퇴실 시간 없음", now=now) is None


def test_schedule_and_cancel_checkout_alert(monkeypatch: pytest.MonkeyPatch) -> None:
    sent: dict[str, object] = {}

    def fake_send(**kwargs):
        sent.update(kwargs)
        return True

    cancelled: list[tuple[str, str]] = []
    monkeypatch.setattr(library_seats, "send_phone_push", fake_send)
    monkeypatch.setattr(
        library_seats,
        "cancel_phone_push",
        lambda topic, seq: cancelled.append((topic, seq)) or True,
    )

    now = datetime(2026, 12, 10, 18, 0, 0)
    checkout = datetime(2026, 12, 10, 20, 0, 0)
    alert_at, phone_ok = schedule_checkout_alert(
        "1F 창의토론실 PC-12",
        checkout,
        minutes_before=15,
        phone_topic="lms-mate-testtopic123",
        now=now,
    )
    assert alert_at == datetime(2026, 12, 10, 19, 45, 0)
    assert phone_ok is True
    assert sent["deliver_at"] == alert_at
    assert sent["sequence_id"] == library_seats.CHECKOUT_ALERT_SEQUENCE_ID

    assert cancel_checkout_alert("lms-mate-testtopic123") is True
    assert cancelled == [
        ("lms-mate-testtopic123", library_seats.CHECKOUT_ALERT_SEQUENCE_ID)
    ]

    with pytest.raises(LibrarySeatError):
        schedule_checkout_alert("PC-12", datetime(2026, 12, 10, 17, 0), 15, now=now)


def test_library_credentials_keyring_roundtrip(
    tmp_path, monkeypatch: pytest.MonkeyPatch
) -> None:
    store: dict[tuple[str, str], str] = {}
    monkeypatch.setattr(
        library_seats.keyring,
        "set_password",
        lambda s, u, p: store.__setitem__((s, u), p),
    )
    monkeypatch.setattr(
        library_seats.keyring, "get_password", lambda s, u: store.get((s, u))
    )
    monkeypatch.setattr(
        library_seats.keyring, "delete_password", lambda s, u: store.pop((s, u), None)
    )

    login_file = tmp_path / "library_login.json"
    state_file = tmp_path / "library_state.json"
    state_file.write_text("{}", encoding="utf-8")

    save_library_credentials("20241234", "pw1!", settings_file=login_file)
    assert library_login_username(login_file) == "20241234"
    assert load_library_credentials(login_file) == ("20241234", "pw1!")
    assert "pw1!" not in login_file.read_text(encoding="utf-8")

    # 다른 아이디로 변경하면 이전 비밀번호 자동 삭제
    save_library_credentials("20259999", "pw2!", settings_file=login_file)
    assert load_library_credentials(login_file) == ("20259999", "pw2!")
    assert len(store) == 1

    delete_library_credentials(login_file, state_file)
    assert library_login_username(login_file) is None
    assert load_library_credentials(login_file) is None
    assert not state_file.exists()
