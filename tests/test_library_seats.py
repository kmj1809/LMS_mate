"""경기대 도서관 좌석 현황 조회 모듈 단위 테스트."""

import pytest

from lms_mate.library_seats import (
    LibrarySeatError,
    LibrarySeatSession,
    SeatAvailability,
    parse_seat_results,
    read_seats_from_page,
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
