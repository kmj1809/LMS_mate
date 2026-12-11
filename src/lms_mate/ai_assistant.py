"""BAZE(마인드로직) 및 Gemini API 연동: AI 채팅과 '지금 해야 할 일' 자동 정리.

- API 키는 LMS 비밀번호와 동일하게 keyring으로 운영체제 보관함에 암호화 저장한다.
  (프로젝트 폴더나 ~/.lms_mate/settings.json에 API 키가 남지 않는다.)
- BAZE는 OpenAI 호환 API Gateway(/chat/completions), Gemini는 Google Generative Language REST API를
  외부 SDK 없이 표준 라이브러리(urllib)로 직접 호출한다.
"""

import json
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Literal

import keyring
from keyring.errors import KeyringError, PasswordDeleteError

from lms_mate.alerts import AlertItem, collect_pending_alerts
from lms_mate.config import KEYRING_SERVICE
from lms_mate.settings import Settings

AiProvider = Literal["baze", "gemini"]
AI_PROVIDERS: tuple[AiProvider, ...] = ("baze", "gemini")

DEFAULT_BAZE_BASE_URL = "https://factchat-cloud.mindlogic.ai/v1/gateway"
DEFAULT_BAZE_MODEL = "gpt-4o-mini"
DEFAULT_GEMINI_MODEL = "gemini-4-hydrogen"

GEMINI_API_BASE = "https://generativelanguage.googleapis.com/v1beta/models"
AI_REQUEST_TIMEOUT_SECONDS = 60

_KEYRING_ACCOUNTS: dict[AiProvider, str] = {
    "baze": "ai-api-key-baze",
    "gemini": "ai-api-key-gemini",
}


class AiError(Exception):
    """AI 호출이나 API 키 설정에서 발생한 사용자 안내용 오류."""


@dataclass
class AiMessage:
    """채팅 대화 한 줄."""

    role: Literal["user", "assistant"]
    content: str


# ---------- API 키 보관 (운영체제 자격 증명 보관함) ----------


def save_api_key(provider: AiProvider, api_key: str) -> None:
    """API 키를 운영체제 보관함에 암호화 저장한다."""
    cleaned = api_key.strip()
    if not cleaned:
        raise AiError("API 키를 입력하세요.")
    try:
        keyring.set_password(KEYRING_SERVICE, _KEYRING_ACCOUNTS[provider], cleaned)
    except KeyringError as error:
        raise AiError(f"운영체제 보관함에 API 키를 저장하지 못했습니다: {error}") from None


def load_api_key(provider: AiProvider) -> str | None:
    """운영체제 보관함에서 API 키를 꺼낸다. 없으면 None."""
    try:
        key = keyring.get_password(KEYRING_SERVICE, _KEYRING_ACCOUNTS[provider])
    except KeyringError:
        return None
    return key.strip() if key and key.strip() else None


def delete_api_key(provider: AiProvider) -> None:
    """운영체제 보관함에서 API 키를 삭제한다."""
    try:
        keyring.delete_password(KEYRING_SERVICE, _KEYRING_ACCOUNTS[provider])
    except (PasswordDeleteError, KeyringError):
        pass


# ---------- 현재 LMS 학습 현황 요약 컨텍스트 ----------


def _format_alert_lines(items: list[AlertItem], empty_label: str) -> str:
    if not items:
        return f"- {empty_label}"
    lines = []
    for item in items[:25]:
        extra = f" ({item.details})" if item.details else ""
        lines.append(
            f"- [{item.course_name}] {item.title} | 마감: {item.deadline_str} "
            f"({item.time_remaining_str}){extra}"
        )
    return "\n".join(lines)


def build_study_context(
    save_dir: Path,
    settings: Settings,
    now: datetime | None = None,
    lookahead_days: int = 30,
) -> str:
    """수집된 LMS 데이터에서 미출석 강의·미제출 과제·공지 일정을 모아 AI용 컨텍스트로 만든다."""
    if now is None:
        now = datetime.now()

    courses = (
        sorted(
            p.name
            for p in save_dir.iterdir()
            if p.is_dir() and not p.name.startswith(".")
        )
        if save_dir.exists()
        else []
    )
    lectures, assignments, notices = collect_pending_alerts(
        save_dir,
        settings,
        now=now,
        max_ahead=timedelta(days=lookahead_days),
    )

    course_line = ", ".join(courses) if courses else "(수집된 과목 폴더 없음)"
    return (
        f"현재 시각: {now.strftime('%Y-%m-%d %H:%M')}\n"
        f"수집된 과목({len(courses)}개): {course_line}\n\n"
        f"[미출석 동영상 강의 ({len(lectures)}건)]\n"
        f"{_format_alert_lines(lectures, '마감 예정인 미출석 강의 없음')}\n\n"
        f"[미제출 과제 ({len(assignments)}건)]\n"
        f"{_format_alert_lines(assignments, '마감 예정인 미제출 과제 없음')}\n\n"
        f"[공지사항 추출 일정 ({len(notices)}건)]\n"
        f"{_format_alert_lines(notices, '추출된 공지 일정 없음')}"
    )


def build_chat_system_prompt(study_context: str) -> str:
    """일반 AI 채팅에 주입할 시스템 프롬프트."""
    return (
        "너는 경기대학교 학생의 수강 관리를 돕는 'LMS Mate AI 비서'다.\n"
        "아래 제공된 학생의 실제 LMS 수집 현황을 참고해 한국어로 친절하고 간결하게 답해라.\n"
        "데이터에 없는 일정이나 과제는 지어내지 말고, 모르면 '수집된 자료에 없다'고 말해라.\n\n"
        f"=== 학생 LMS 현황 ===\n{study_context}"
    )


_TODO_USER_PROMPT = (
    "위 LMS 현황을 바탕으로 내가 지금 당장 해야 할 일을 보기 좋게 정리해 줘.\n"
    "다음 형식으로 간결하게 답해 줘:\n"
    "1. 🚨 최우선 (오늘~24시간 내 마감 / 가장 급한 항목)\n"
    "2. 📌 이번 주 할 일 (강의 · 과제별 추천 처리 순서)\n"
    "3. 📢 놓치지 말아야 할 공지·시험 일정\n"
    "4. 💡 한 줄 실행 팁 (예: 어떤 강의/과제부터 시작하면 좋을지)\n"
    "만약 수집된 미완료 항목이 없다면, 먼저 '자료 받기'를 실행하거나 여유 있게 복습할 점을 안내해 줘."
)


# ---------- API 호출 (BAZE / Gemini) ----------


def _http_error_message(provider_name: str, code: int, body: str) -> str:
    detail = ""
    try:
        parsed = json.loads(body)
        err = parsed.get("error") or parsed.get("detail")
        if isinstance(err, dict):
            detail = str(err.get("message", ""))
        elif isinstance(err, str):
            detail = err
    except ValueError:
        detail = body[:160].strip()

    suffix = f" ({detail})" if detail else ""
    if code in (401, 403):
        return f"{provider_name} API 키가 올바르지 않거나 권한이 없습니다.{suffix}"
    if code == 404:
        return f"{provider_name} 모델명 또는 엔드포인트 주소를 찾을 수 없습니다.{suffix}"
    if code == 429:
        return f"{provider_name} 요청 한도 또는 크레딧을 초과했습니다.{suffix}"
    return f"{provider_name} API 오류 (HTTP {code}){suffix}"


def _post_json(
    url: str,
    payload: dict[str, object],
    headers: dict[str, str],
    provider_name: str,
) -> dict:
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json; charset=utf-8", **headers},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=AI_REQUEST_TIMEOUT_SECONDS) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        body = error.read().decode("utf-8", errors="replace")
        raise AiError(_http_error_message(provider_name, error.code, body)) from None
    except (urllib.error.URLError, TimeoutError, OSError) as error:
        raise AiError(
            f"{provider_name} 서버에 연결하지 못했습니다. 인터넷 연결과 주소를 확인하세요. ({error})"
        ) from None


def _get_json(
    url: str,
    headers: dict[str, str],
    provider_name: str,
) -> dict:
    req = urllib.request.Request(url, headers=headers, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=AI_REQUEST_TIMEOUT_SECONDS) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        body = error.read().decode("utf-8", errors="replace")
        raise AiError(_http_error_message(provider_name, error.code, body)) from None
    except (urllib.error.URLError, TimeoutError, OSError) as error:
        raise AiError(
            f"{provider_name} 서버에 연결하지 못했습니다. 인터넷 연결과 주소를 확인하세요. ({error})"
        ) from None


def fetch_available_models(
    provider: AiProvider,
    api_key: str,
    baze_base_url: str = DEFAULT_BAZE_BASE_URL,
) -> list[str]:
    """API 키 유효성을 확인하고 현재 계정에서 사용 가능한 모델 ID 목록을 불러온다."""
    cleaned_key = api_key.strip()
    if not cleaned_key:
        raise AiError("API 키를 먼저 입력하거나 저장하세요.")

    if provider == "baze":
        base = (baze_base_url or DEFAULT_BAZE_BASE_URL).rstrip("/")
        if base.endswith("/chat/completions"):
            base = base.removesuffix("/chat/completions")
        data = _get_json(
            f"{base}/models?type=llm",
            headers={"Authorization": f"Bearer {cleaned_key}"},
            provider_name="BAZE",
        )
        raw_list = data.get("data") if isinstance(data, dict) else data
        models: list[str] = []
        if isinstance(raw_list, list):
            for item in raw_list:
                if isinstance(item, dict) and item.get("id"):
                    models.append(str(item["id"]))
                elif isinstance(item, str):
                    models.append(item)
        return models

    if provider == "gemini":
        encoded_key = urllib.parse.quote(cleaned_key, safe="")
        data = _get_json(
            f"{GEMINI_API_BASE}?key={encoded_key}",
            headers={},
            provider_name="Gemini",
        )
        models = []
        for item in data.get("models", []):
            if not isinstance(item, dict):
                continue
            methods = item.get("supportedGenerationMethods", [])
            name = str(item.get("name", "")).removeprefix("models/")
            if name and "generateContent" in methods and "gemini" in name.lower():
                models.append(name)
        return models[:12]

    raise AiError(f"지원하지 않는 AI 제공자입니다: {provider}")


def _call_baze(
    api_key: str,
    messages: list[AiMessage],
    system_prompt: str,
    model: str,
    base_url: str,
) -> str:
    endpoint = base_url.rstrip("/")
    if not endpoint.endswith("/chat/completions"):
        endpoint = f"{endpoint}/chat/completions"

    api_messages: list[dict[str, str]] = [{"role": "system", "content": system_prompt}]
    for msg in messages:
        api_messages.append({"role": msg.role, "content": msg.content})

    payload: dict[str, object] = {
        "model": model.strip() or DEFAULT_BAZE_MODEL,
        "messages": api_messages,
    }
    response = _post_json(
        endpoint,
        payload,
        headers={"Authorization": f"Bearer {api_key}"},
        provider_name="BAZE",
    )
    try:
        content = response["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError):
        raise AiError("BAZE 응답에서 답변 텍스트를 찾지 못했습니다.") from None
    return str(content).strip()


def _call_gemini(
    api_key: str,
    messages: list[AiMessage],
    system_prompt: str,
    model: str,
) -> str:
    model_name = urllib.parse.quote(model.strip() or DEFAULT_GEMINI_MODEL, safe="")
    encoded_key = urllib.parse.quote(api_key, safe="")
    url = f"{GEMINI_API_BASE}/{model_name}:generateContent?key={encoded_key}"

    contents = [
        {
            "role": "model" if msg.role == "assistant" else "user",
            "parts": [{"text": msg.content}],
        }
        for msg in messages
    ]
    payload: dict[str, object] = {
        "systemInstruction": {"parts": [{"text": system_prompt}]},
        "contents": contents,
    }
    response = _post_json(url, payload, headers={}, provider_name="Gemini")
    try:
        parts = response["candidates"][0]["content"]["parts"]
        text = "".join(part.get("text", "") for part in parts if isinstance(part, dict))
    except (KeyError, IndexError, TypeError):
        raise AiError("Gemini 응답에서 답변 텍스트를 찾지 못했습니다.") from None
    if not text.strip():
        raise AiError("Gemini가 빈 응답을 반환했습니다.")
    return text.strip()


def ask_ai(
    provider: AiProvider,
    api_key: str,
    messages: list[AiMessage],
    system_prompt: str,
    model: str = "",
    baze_base_url: str = DEFAULT_BAZE_BASE_URL,
) -> str:
    """선택한 AI 제공자(BAZE 또는 Gemini)에 대화를 보내고 답변을 받는다."""
    cleaned_key = api_key.strip()
    if not cleaned_key:
        label = "BAZE" if provider == "baze" else "Gemini"
        raise AiError(f"{label} API 키가 설정되지 않았습니다. 먼저 API 키를 저장하세요.")
    if not messages:
        raise AiError("보낼 메시지가 비어 있습니다.")

    if provider == "baze":
        return _call_baze(
            cleaned_key,
            messages,
            system_prompt,
            model or DEFAULT_BAZE_MODEL,
            baze_base_url or DEFAULT_BAZE_BASE_URL,
        )
    if provider == "gemini":
        return _call_gemini(
            cleaned_key,
            messages,
            system_prompt,
            model or DEFAULT_GEMINI_MODEL,
        )
    raise AiError(f"지원하지 않는 AI 제공자입니다: {provider}")


def summarize_todo(
    provider: AiProvider,
    api_key: str,
    save_dir: Path,
    settings: Settings,
    model: str = "",
    baze_base_url: str = DEFAULT_BAZE_BASE_URL,
    now: datetime | None = None,
) -> str:
    """수집된 LMS 데이터를 바탕으로 지금 해야 할 일을 우선순위별로 정리해 반환한다."""
    context = build_study_context(save_dir, settings, now=now)
    system_prompt = build_chat_system_prompt(context)
    return ask_ai(
        provider=provider,
        api_key=api_key,
        messages=[AiMessage(role="user", content=_TODO_USER_PROMPT)],
        system_prompt=system_prompt,
        model=model,
        baze_base_url=baze_base_url,
    )
