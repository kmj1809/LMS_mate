"""BAZE / Gemini AI 연동 및 할 일 정리 기능 단위 테스트."""

import io
import json
import urllib.error
from datetime import datetime
from pathlib import Path
from typing import Self

import pytest

from lms_mate import ai_assistant
from lms_mate.ai_assistant import (
    AiError,
    AiMessage,
    ask_ai,
    build_study_context,
    delete_api_key,
    load_api_key,
    save_api_key,
    summarize_todo,
)
from lms_mate.settings import Settings, load_settings, save_settings


class _FakeResponse:
    def __init__(self, body: dict) -> None:
        self._raw = json.dumps(body, ensure_ascii=False).encode("utf-8")

    def read(self) -> bytes:
        return self._raw

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *_: object) -> None:
        pass


def test_api_key_keyring_roundtrip(monkeypatch: pytest.MonkeyPatch) -> None:
    store: dict[tuple[str, str], str] = {}

    monkeypatch.setattr(
        ai_assistant.keyring, "set_password", lambda s, u, p: store.__setitem__((s, u), p)
    )
    monkeypatch.setattr(
        ai_assistant.keyring, "get_password", lambda s, u: store.get((s, u))
    )
    monkeypatch.setattr(
        ai_assistant.keyring, "delete_password", lambda s, u: store.pop((s, u), None)
    )

    save_api_key("baze", "  baze-secret-123  ")
    save_api_key("gemini", "gemini-secret-456")

    assert load_api_key("baze") == "baze-secret-123"
    assert load_api_key("gemini") == "gemini-secret-456"

    delete_api_key("baze")
    assert load_api_key("baze") is None
    assert load_api_key("gemini") == "gemini-secret-456"

    with pytest.raises(AiError):
        save_api_key("baze", "   ")


def test_build_study_context_includes_lectures_assignments_and_notices(
    tmp_path: Path,
) -> None:
    course_dir = tmp_path / "심화프로그래밍_김교수"
    course_dir.mkdir()

    (course_dir / "data.json").write_text(
        json.dumps(
            {
                "lectures": [
                    {
                        "title": "10주차 비동기 처리",
                        "week": "10주차",
                        "length": "25:00",
                        "attended": False,
                        "end": "2026-12-11T23:59:00",
                        "viewer_url": "https://lms.kyonggi.ac.kr/mod/vod/view.php?id=1",
                    }
                ]
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    (course_dir / "assignments.json").write_text(
        json.dumps(
            [
                {
                    "title": "팀 프로젝트 최종 보고서",
                    "section": "14주차",
                    "due_date": "2026-12-12T18:00:00",
                    "submitted": False,
                    "status": "미제출",
                    "url": "https://lms.kyonggi.ac.kr/mod/assign/view.php?id=2",
                }
            ],
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    (course_dir / "공지일정.json").write_text(
        json.dumps(
            [
                {
                    "event_title": "기말고사 발표",
                    "start": "2026-12-15T14:00:00",
                    "keyword": "발표",
                    "notice_title": "기말 발표 안내",
                    "notice_url": "https://lms.kyonggi.ac.kr/mod/ubboard/article.php?id=3",
                }
            ],
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    now = datetime(2026, 12, 10, 17, 0, 0)
    context = build_study_context(tmp_path, Settings(), now=now)

    assert "심화프로그래밍_김교수" in context
    assert "10주차 비동기 처리" in context
    assert "팀 프로젝트 최종 보고서" in context
    assert "기말고사 발표" in context


def test_ask_ai_baze_sends_openai_compatible_request(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: dict[str, object] = {}

    def fake_urlopen(req, timeout=0):
        captured["url"] = req.full_url
        captured["auth"] = req.get_header("Authorization")
        captured["body"] = json.loads(req.data.decode("utf-8"))
        return _FakeResponse(
            {"choices": [{"message": {"content": "오늘 10주차 강의부터 들으세요!"}}]}
        )

    monkeypatch.setattr(ai_assistant.urllib.request, "urlopen", fake_urlopen)

    reply = ask_ai(
        provider="baze",
        api_key="baze-key",
        messages=[AiMessage(role="user", content="뭐부터 할까?")],
        system_prompt="시스템 프롬프트",
        model="gpt-4o-mini",
        baze_base_url="https://factchat-cloud.mindlogic.ai/v1/gateway",
    )

    assert reply == "오늘 10주차 강의부터 들으세요!"
    assert captured["url"] == "https://factchat-cloud.mindlogic.ai/v1/gateway/chat/completions"
    assert captured["auth"] == "Bearer baze-key"
    body = captured["body"]
    assert body["model"] == "gpt-4o-mini"
    assert body["messages"][0]["role"] == "system"
    assert body["messages"][1] == {"role": "user", "content": "뭐부터 할까?"}


def test_ask_ai_gemini_sends_generate_content_request(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: dict[str, object] = {}

    def fake_urlopen(req, timeout=0):
        captured["url"] = req.full_url
        captured["body"] = json.loads(req.data.decode("utf-8"))
        return _FakeResponse(
            {
                "candidates": [
                    {"content": {"parts": [{"text": "제미나이 정리 결과입니다."}]}}
                ]
            }
        )

    monkeypatch.setattr(ai_assistant.urllib.request, "urlopen", fake_urlopen)

    reply = ask_ai(
        provider="gemini",
        api_key="gem-key",
        messages=[
            AiMessage(role="user", content="안녕"),
            AiMessage(role="assistant", content="안녕하세요"),
            AiMessage(role="user", content="할 일 알려줘"),
        ],
        system_prompt="시스템 안내",
        model="gemini-2.5-flash",
    )

    assert reply == "제미나이 정리 결과입니다."
    assert (
        captured["url"]
        == "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key=gem-key"
    )
    body = captured["body"]
    assert body["systemInstruction"] == {"parts": [{"text": "시스템 안내"}]}
    assert [c["role"] for c in body["contents"]] == ["user", "model", "user"]


def test_ask_ai_handles_auth_and_rate_limit_errors(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def raise_401(req, timeout=0):
        raise urllib.error.HTTPError(
            req.full_url, 401, "Unauthorized", {}, io.BytesIO(b'{"error":"bad key"}')
        )

    monkeypatch.setattr(ai_assistant.urllib.request, "urlopen", raise_401)
    with pytest.raises(AiError, match="API 키가 올바르지 않거나"):
        ask_ai("baze", "bad", [AiMessage("user", "hi")], "sys")

    def raise_429(req, timeout=0):
        raise urllib.error.HTTPError(
            req.full_url, 429, "Too Many Requests", {}, io.BytesIO(b"{}")
        )

    monkeypatch.setattr(ai_assistant.urllib.request, "urlopen", raise_429)
    with pytest.raises(AiError, match="한도 또는 크레딧"):
        ask_ai("gemini", "key", [AiMessage("user", "hi")], "sys")


def test_summarize_todo_uses_study_context(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    captured_prompt: list[str] = []

    def fake_ask_ai(**kwargs):
        captured_prompt.append(kwargs["system_prompt"])
        return "1. 최우선 할 일 정리 완료"

    monkeypatch.setattr(ai_assistant, "ask_ai", fake_ask_ai)
    result = summarize_todo(
        provider="baze",
        api_key="k",
        save_dir=tmp_path,
        settings=Settings(),
        now=datetime(2026, 12, 10, 17, 0),
    )

    assert result == "1. 최우선 할 일 정리 완료"
    assert "학생 LMS 현황" in captured_prompt[0]


def test_settings_persists_ai_options_without_api_key(tmp_path: Path) -> None:
    settings_file = tmp_path / "settings.json"
    assert Settings().enable_beta_features is False
    s = Settings(
        ai_provider="gemini",
        baze_model="claude-sonnet-4-5",
        baze_base_url="https://custom.baze.example/v1",
        gemini_model="gemini-2.5-pro",
        enable_beta_features=True,
    )
    save_settings(s, settings_file)
    loaded = load_settings(settings_file)

    assert loaded.ai_provider == "gemini"
    assert loaded.baze_model == "claude-sonnet-4-5"
    assert loaded.baze_base_url == "https://custom.baze.example/v1"
    assert loaded.gemini_model == "gemini-2.5-pro"
    assert loaded.enable_beta_features is True
