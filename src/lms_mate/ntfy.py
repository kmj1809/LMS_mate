"""핸드폰 푸시 알림 서비스 ntfy.sh 다루기.

- 알림 보내기(바로 또는 예약)와 예약 취소
- 무작위 토픽 만들기, 토픽 검사
- 안드로이드에서 바로 구독하는 앱 링크(ntfy://), 아이폰용 웹 주소와 그 QR 코드

ntfy.sh 토픽은 비밀번호 없는 공개 채널이라, 토픽 이름을 아는 사람은 누구나 알림을 볼 수 있다.
그래서 기본 토픽은 짐작할 수 없는 무작위 글자로 만든다.
"""

import io
import json
import re
import secrets
import string
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime

import segno

NTFY_SERVER = "https://ntfy.sh"
NTFY_HOST = "ntfy.sh"

# ntfy 토픽에 쓸 수 있는 글자 (영어·숫자·-·_, 64자까지)
_TOPIC_PATTERN = re.compile(r"[-_A-Za-z0-9]{1,64}")
# 이보다 짧은 토픽은 남이 짐작할 수 있다고 보고 경고한다.
MIN_SAFE_TOPIC_LENGTH = 12

TOPIC_PREFIX = "lms-mate-"
# 소문자·숫자 12자 = 경우의 수 약 36^12 (짐작 불가). 아이폰에서 옮겨 적기 쉽게 소문자만 쓴다.
_RANDOM_LENGTH = 12
_RANDOM_CHARS = string.ascii_lowercase + string.digits

# ntfy.sh가 허용하는 예약 범위: 10초 뒤 ~ 3일 뒤
MIN_DELAY_SECONDS = 10
MAX_DELAY_SECONDS = 3 * 24 * 60 * 60


def make_random_topic() -> str:
    """짐작할 수 없는 무작위 토픽. 예: lms-mate-k3f9q2x7m1ab"""
    random_part = "".join(secrets.choice(_RANDOM_CHARS) for _ in range(_RANDOM_LENGTH))
    return TOPIC_PREFIX + random_part


def topic_problem(topic: str) -> tuple[str, bool]:
    """토픽의 문제를 알려 준다. 반환: (문제 설명, 쓸 수 없는 토픽인지)

    문제가 없으면 ("", False).
    - 쓸 수 없는 글자가 있으면 보낼 수 없으므로 (설명, True)
    - 너무 짧으면 보낼 수는 있지만 남이 짐작할 수 있으므로 (경고, False)
    """
    topic = topic.strip()
    if not topic:
        return "토픽을 입력하세요.", True
    if not _TOPIC_PATTERN.fullmatch(topic):
        return "영어·숫자·-·_ 만 쓸 수 있습니다 (64자까지).", True
    if len(topic) < MIN_SAFE_TOPIC_LENGTH:
        warning = (
            f"{MIN_SAFE_TOPIC_LENGTH}자보다 짧으면 남이 짐작해 알림을 볼 수 있습니다. "
            "'새 무작위 토픽'을 추천합니다."
        )
        return warning, False
    return "", False


def subscribe_link(topic: str) -> str:
    """안드로이드 ntfy 앱에서 이 토픽을 바로 구독하는 앱 링크. (아이폰 앱은 열지 못함)"""
    return f"ntfy://{NTFY_HOST}/{topic.strip()}"


def web_link(topic: str) -> str:
    """이 토픽의 ntfy.sh 웹 주소. 아이폰 카메라로 찍으면 사파리에서 열린다."""
    return f"{NTFY_SERVER}/{topic.strip()}"


def qr_png(text: str) -> bytes:
    """글자(링크)를 담은 QR 코드 PNG."""
    buffer = io.BytesIO()
    segno.make(text, error="m").save(buffer, kind="png", scale=6, border=2)
    return buffer.getvalue()


def send_phone_push(
    topic: str,
    title: str,
    message: str,
    click_url: str = "",
    deliver_at: datetime | None = None,
    sequence_id: str = "",
    copy_text: str = "",
) -> bool:
    """ntfy.sh로 핸드폰 알림을 보낸다. 성공하면 True.

    - 제목·본문을 JSON으로 보낸다. (HTTP 헤더로 보내면 한글이 깨질 수 있다)
    - deliver_at을 주면 그 시각에 울리도록 ntfy.sh 서버에 예약한다. (PC가 꺼져 있어도 울림)
    - sequence_id를 주면 나중에 cancel_phone_push로 예약을 취소할 수 있다.
    - copy_text를 주면 알림에 그 글자를 복사하는 '복사' 버튼을 붙인다.
    """
    topic = topic.strip()
    if topic_problem(topic)[1]:
        return False

    payload: dict[str, object] = {
        "topic": topic,
        "title": title,
        "message": message,
        "priority": 4,  # 높음 (1~5)
        "tags": ["bell"],
    }
    if click_url:
        payload["click"] = click_url
    if deliver_at is not None:
        payload["delay"] = str(int(deliver_at.timestamp()))
    if sequence_id:
        payload["sequence_id"] = sequence_id
    if copy_text:
        payload["actions"] = [{"action": "copy", "label": "복사", "value": copy_text}]

    request = urllib.request.Request(
        NTFY_SERVER,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json; charset=utf-8"},
        method="POST",
    )
    return _request_ok(request)


def cancel_phone_push(topic: str, sequence_id: str) -> bool:
    """예약해 둔 알림을 취소한다. (이미 울린 알림은 핸드폰에서 지워진다)"""
    url = (
        f"{NTFY_SERVER}/{urllib.parse.quote(topic.strip())}/"
        f"{urllib.parse.quote(sequence_id)}"
    )
    return _request_ok(urllib.request.Request(url, method="DELETE"))


def _request_ok(request: urllib.request.Request) -> bool:
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            return 200 <= response.status < 300
    except urllib.error.URLError, TimeoutError, OSError:
        return False
