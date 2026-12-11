"""Beta 알림 채널(macOS iMessage · Windows 휴대폰 연결 · Discord 웹훅) 단위 테스트."""

import json
import subprocess
from typing import Self

import pytest

from lms_mate import beta_notify
from lms_mate.beta_notify import (
    delete_discord_webhook,
    dispatch_beta_notifications,
    is_valid_discord_webhook,
    load_discord_webhook,
    save_discord_webhook,
    send_discord_webhook,
    send_imessage,
    send_windows_phone_link,
)
from lms_mate.settings import Settings


class _FakeHttpResp:
    status = 204

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *_: object) -> None:
        pass


def test_discord_webhook_validation_and_keyring(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    store: dict[tuple[str, str], str] = {}
    monkeypatch.setattr(
        beta_notify.keyring, "set_password", lambda s, u, p: store.__setitem__((s, u), p)
    )
    monkeypatch.setattr(
        beta_notify.keyring, "get_password", lambda s, u: store.get((s, u))
    )
    monkeypatch.setattr(
        beta_notify.keyring, "delete_password", lambda s, u: store.pop((s, u), None)
    )

    valid_url = "https://discord.com/api/webhooks/123456789/abcdefg"
    assert is_valid_discord_webhook(valid_url)
    assert not is_valid_discord_webhook("https://example.com/hook")

    save_discord_webhook(valid_url)
    assert load_discord_webhook() == valid_url

    delete_discord_webhook()
    assert load_discord_webhook() is None

    with pytest.raises(ValueError):
        save_discord_webhook("https://not-discord.example/hook")


def test_send_discord_webhook_posts_embed(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: dict[str, object] = {}

    def fake_urlopen(req, timeout=0):
        captured["url"] = req.full_url
        captured["body"] = json.loads(req.data.decode("utf-8"))
        return _FakeHttpResp()

    monkeypatch.setattr(beta_notify.urllib.request, "urlopen", fake_urlopen)
    url = "https://discord.com/api/webhooks/111/222"
    ok, msg = send_discord_webhook(url, "제목", "본문 내용")
    assert ok is True
    assert "완료" in msg
    assert captured["url"] == url
    assert captured["body"]["embeds"][0]["title"] == "제목"


def test_send_imessage_on_darwin(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(beta_notify.sys, "platform", "darwin")
    called: list[list[str]] = []

    def fake_run(cmd, **kwargs):
        called.append(cmd)
        return subprocess.CompletedProcess(cmd, 0, "", "")

    monkeypatch.setattr(beta_notify.subprocess, "run", fake_run)
    ok, _ = send_imessage("010-1234-5678", "과제 마감 1시간 전")
    assert ok is True
    assert called[0][0] == "osascript"
    assert "010-1234-5678" in called[0][2]


def test_send_windows_phone_link_on_win32(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(beta_notify.sys, "platform", "win32")
    called: list[list[str]] = []

    def fake_run(cmd, **kwargs):
        called.append(cmd)
        return subprocess.CompletedProcess(cmd, 0, "", "")

    monkeypatch.setattr(beta_notify.subprocess, "run", fake_run)
    ok, _ = send_windows_phone_link("LMS Mate", "도서관 퇴실 15분 전")
    assert ok is True
    assert called[0][0] == "powershell"
    assert "ToastNotificationManager" in called[0][3]


def test_dispatch_beta_notifications_respects_beta_flag(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    settings = Settings(enable_beta_features=False, beta_discord_enabled=True)
    assert dispatch_beta_notifications("T", "M", settings) == []

    monkeypatch.setattr(
        beta_notify,
        "load_discord_webhook",
        lambda: "https://discord.com/api/webhooks/1/2",
    )
    monkeypatch.setattr(
        beta_notify, "send_discord_webhook", lambda u, t, m: (True, "Discord OK")
    )
    settings.enable_beta_features = True
    assert dispatch_beta_notifications("T", "M", settings) == ["Discord OK"]


def test_run_auto_alert_cycle_dispatches_phone_and_beta(
    tmp_path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from lms_mate import alerts
    from lms_mate.settings import load_settings, save_settings

    settings = Settings(
        enable_phone_alert=True,
        phone_alert_topic="lms-mate-auto123456",
        auto_phone_alert_enabled=True,
        auto_phone_alert_interval_minutes=15,
        enable_beta_features=True,
        beta_discord_enabled=True,
    )
    sf = tmp_path / "settings.json"
    save_settings(settings, sf)
    loaded = load_settings(sf)
    assert loaded.auto_phone_alert_enabled is True
    assert loaded.auto_phone_alert_interval_minutes == 15

    monkeypatch.setattr(
        alerts, "dispatch_phone_notifications", lambda d, s, now=None: (1, "ntfy 발송 1건")
    )
    monkeypatch.setattr(
        alerts, "sync_phone_reminders", lambda d, s, now=None: "예약 1건"
    )
    monkeypatch.setattr(
        alerts, "collect_pending_alerts", lambda d, s, now=None: ([], [], [])
    )

    summary = alerts.run_auto_alert_cycle(tmp_path, loaded)
    assert "ntfy 발송 1건" in summary
    assert "예약 1건" in summary
