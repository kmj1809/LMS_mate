"""ntfy.py 테스트. (실제로 ntfy.sh에 보내지 않고, 보낼 요청만 확인한다)"""

import json
import urllib.request
from datetime import datetime
from typing import Self

import pytest

from lms_mate import ntfy
from lms_mate.ntfy import (
    cancel_phone_push,
    make_random_topic,
    qr_png,
    send_phone_push,
    subscribe_link,
    topic_problem,
    web_link,
)


class _FakeResponse:
    status = 200

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *_: object) -> None:
        return None


@pytest.fixture
def sent(monkeypatch: pytest.MonkeyPatch) -> list[urllib.request.Request]:
    """urlopen 대신 요청을 모아 두는 가짜. 모인 요청 목록을 돌려준다."""
    requests: list[urllib.request.Request] = []

    def fake_urlopen(
        request: urllib.request.Request, timeout: float = 0
    ) -> _FakeResponse:
        requests.append(request)
        return _FakeResponse()

    monkeypatch.setattr(ntfy.urllib.request, "urlopen", fake_urlopen)
    return requests


def test_random_topic_is_safe_and_different() -> None:
    first = make_random_topic()
    second = make_random_topic()
    assert first != second
    assert first.startswith("lms-mate-")
    assert topic_problem(first) == ("", False)


def test_topic_problem() -> None:
    assert topic_problem("")[1] is True
    assert topic_problem("한글토픽")[1] is True
    assert topic_problem("has space here")[1] is True
    # 짧은 토픽은 보낼 수는 있지만 경고한다.
    message, unusable = topic_problem("kmj-lms")
    assert message and unusable is False


def test_subscribe_link_and_qr() -> None:
    assert subscribe_link(" lms-mate-abc ") == "ntfy://ntfy.sh/lms-mate-abc"
    assert qr_png(subscribe_link("lms-mate-abc")).startswith(b"\x89PNG")


def test_send_uses_json_so_korean_is_safe(
    sent: list[urllib.request.Request],
) -> None:
    deliver_at = datetime(2026, 12, 10, 9, 0)
    assert send_phone_push(
        "lms-mate-abcdefghijkl",
        "[LMS] 과제 마감 3시간 전",
        "자료구조 과제\n마감: 12-10 12:00",
        click_url="https://lms.kyonggi.ac.kr/x",
        deliver_at=deliver_at,
        sequence_id="lms123",
    )

    request = sent[0]
    assert request.full_url == "https://ntfy.sh"
    assert request.get_method() == "POST"
    assert isinstance(request.data, bytes)
    body = json.loads(request.data.decode("utf-8"))
    assert body["topic"] == "lms-mate-abcdefghijkl"
    assert body["title"] == "[LMS] 과제 마감 3시간 전"
    assert body["message"] == "자료구조 과제\n마감: 12-10 12:00"
    assert body["priority"] == 4
    assert body["click"] == "https://lms.kyonggi.ac.kr/x"
    assert body["delay"] == str(int(deliver_at.timestamp()))
    assert body["sequence_id"] == "lms123"


def test_send_refuses_unusable_topic(sent: list[urllib.request.Request]) -> None:
    assert send_phone_push("한글", "제목", "본문") is False
    assert sent == []


def test_cancel_sends_delete(sent: list[urllib.request.Request]) -> None:
    assert cancel_phone_push("lms-mate-abcdefghijkl", "lms123")
    assert sent[0].get_method() == "DELETE"
    assert sent[0].full_url == "https://ntfy.sh/lms-mate-abcdefghijkl/lms123"


def test_web_link_for_iphone() -> None:
    assert web_link(" lms-mate-abc ") == "https://ntfy.sh/lms-mate-abc"


def test_copy_button(sent: list[urllib.request.Request]) -> None:
    send_phone_push("lms-mate-abcdefghijkl", "제목", "본문", copy_text="복사할 글")
    assert isinstance(sent[0].data, bytes)
    body = json.loads(sent[0].data.decode("utf-8"))
    assert body["actions"] == [
        {"action": "copy", "label": "복사", "value": "복사할 글"}
    ]
