"""Beta 알림 채널: macOS iMessage · Windows 휴대폰 연결(Toast) · Discord 웹훅.

- macOS: Messages.app AppleScript로 본인 iPhone(iMessage)으로 문자 발송
- Windows: PowerShell Windows Toast 알림 발생 (Windows '휴대폰 연결' 앱과 연동)
- Discord: 웹훅 URL을 OS 보관함(keyring)에 암호화 저장하고 Embed 메시지로 전송
"""

import json
import subprocess
import sys
import urllib.error
import urllib.request

import keyring
from keyring.errors import KeyringError, PasswordDeleteError

from lms_mate.config import KEYRING_SERVICE
from lms_mate.settings import Settings

_DISCORD_KEYRING_ACCOUNT = "beta-discord-webhook"
_DISCORD_WEBHOOK_PREFIXES = (
    "https://discord.com/api/webhooks/",
    "https://discordapp.com/api/webhooks/",
    "https://ptb.discord.com/api/webhooks/",
    "https://canary.discord.com/api/webhooks/",
)


# ---------- Discord 웹훅 URL 보관 (OS 자격 증명 보관함) ----------


def is_valid_discord_webhook(url: str) -> bool:
    cleaned = url.strip()
    return any(cleaned.startswith(prefix) for prefix in _DISCORD_WEBHOOK_PREFIXES)


def save_discord_webhook(url: str) -> None:
    cleaned = url.strip()
    if not is_valid_discord_webhook(cleaned):
        raise ValueError(
            "올바른 Discord 웹훅 주소가 아닙니다. (https://discord.com/api/webhooks/...)"
        )
    keyring.set_password(KEYRING_SERVICE, _DISCORD_KEYRING_ACCOUNT, cleaned)


def load_discord_webhook() -> str | None:
    try:
        val = keyring.get_password(KEYRING_SERVICE, _DISCORD_KEYRING_ACCOUNT)
    except KeyringError:
        return None
    return val.strip() if val and val.strip() else None


def delete_discord_webhook() -> None:
    try:
        keyring.delete_password(KEYRING_SERVICE, _DISCORD_KEYRING_ACCOUNT)
    except (PasswordDeleteError, KeyringError):
        pass


# ---------- 1. macOS iMessage ----------


def _escape_applescript(text: str) -> str:
    return text.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")


def send_imessage(recipient: str, message: str) -> tuple[bool, str]:
    """macOS Messages.app으로 iMessage 문자를 보낸다."""
    if sys.platform != "darwin":
        return False, "iMessage 알림은 macOS에서만 사용할 수 있습니다."
    target = recipient.strip()
    if not target:
        return False, "iMessage 수신 대상(전화번호 또는 Apple ID)을 입력하세요."

    safe_target = _escape_applescript(target)
    safe_msg = _escape_applescript(message)
    script = (
        'tell application "Messages"\n'
        "  set targetService to 1st service whose service type = iMessage\n"
        f'  set targetBuddy to buddy "{safe_target}" of targetService\n'
        f'  send "{safe_msg}" to targetBuddy\n'
        "end tell"
    )
    try:
        result = subprocess.run(
            ["osascript", "-e", script],
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        return False, f"iMessage 전송 실패: {error}"

    if result.returncode == 0:
        return True, f"iMessage 전송 완료 ({target})"
    err = (result.stderr or "").strip()
    return False, f"iMessage 전송 실패 (메시지 앱 로그인/권한 확인): {err[:120]}"


# ---------- 2. Windows 휴대폰 연결 (Windows Toast 알림) ----------


def _escape_xml(text: str) -> str:
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
        .replace("'", "&apos;")
    )


def send_windows_phone_link(title: str, message: str) -> tuple[bool, str]:
    """Windows 알림 센터 Toast를 띄워 '휴대폰 연결(Phone Link)'로 알림을 전달한다."""
    if sys.platform != "win32":
        return False, "휴대폰 연결 알림은 Windows에서만 사용할 수 있습니다."

    safe_title = _escape_xml(title).replace("'", "''")
    safe_msg = _escape_xml(message).replace("'", "''")
    ps_script = (
        "[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] | Out-Null;"
        "[Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom.XmlDocument, ContentType = WindowsRuntime] | Out-Null;"
        f"$xml = '<toast><visual><binding template=\"ToastText02\"><text id=\"1\">{safe_title}</text><text id=\"2\">{safe_msg}</text></binding></visual></toast>';"
        "$doc = New-Object Windows.Data.Xml.Dom.XmlDocument;"
        "$doc.LoadXml($xml);"
        "$toast = New-Object Windows.UI.Notifications.ToastNotification $doc;"
        "[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier('LMS Mate').Show($toast);"
    )
    try:
        result = subprocess.run(
            ["powershell", "-NoProfile", "-Command", ps_script],
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        return False, f"Windows 휴대폰 연결 알림 실패: {error}"

    if result.returncode == 0:
        return True, "Windows 알림(휴대폰 연결 연동) 전송 완료"
    err = (result.stderr or "").strip()
    return False, f"Windows 알림 전송 실패: {err[:120]}"


# ---------- 3. Discord 웹훅 ----------


def send_discord_webhook(
    webhook_url: str, title: str, message: str
) -> tuple[bool, str]:
    """Discord 웹훅으로 Embed 알림 메시지를 전송한다."""
    url = webhook_url.strip()
    if not is_valid_discord_webhook(url):
        return False, "Discord 웹훅 주소가 올바르지 않습니다."

    payload = {
        "username": "LMS Mate",
        "embeds": [
            {
                "title": title[:256],
                "description": message[:4000],
                "color": 0x3B6E4C,
            }
        ],
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={
            "Content-Type": "application/json; charset=utf-8",
            "User-Agent": "LMS-Mate/0.15",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            if 200 <= resp.status < 300:
                return True, "Discord 알림 전송 완료"
            return False, f"Discord 응답 오류 (HTTP {resp.status})"
    except urllib.error.HTTPError as error:
        return False, f"Discord 웹훅 오류 (HTTP {error.code})"
    except (urllib.error.URLError, TimeoutError, OSError) as error:
        return False, f"Discord 연결 실패: {error}"


# ---------- 통합 발송 ----------


def dispatch_beta_notifications(
    title: str, message: str, settings: Settings
) -> list[str]:
    """활성화된 Beta 알림 채널(iMessage / Windows 휴대폰 연결 / Discord)로 일괄 발송한다."""
    if not settings.enable_beta_features:
        return []

    results: list[str] = []
    full_text = f"{title}\n{message}"

    if settings.beta_imessage_enabled and sys.platform == "darwin":
        _, msg = send_imessage(settings.beta_imessage_recipient, full_text)
        results.append(msg)

    if settings.beta_windows_phone_link_enabled and sys.platform == "win32":
        _, msg = send_windows_phone_link(title, message)
        results.append(msg)

    if settings.beta_discord_enabled:
        webhook = load_discord_webhook()
        if webhook:
            _, msg = send_discord_webhook(webhook, title, message)
            results.append(msg)
        else:
            results.append("Discord 웹훅이 저장되지 않아 건너뜀")

    return results
