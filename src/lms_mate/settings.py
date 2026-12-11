"""프로그램 설정 (설정 화면에서 바꾸는 값) 읽기·저장.

~/.lms_mate/settings.json 에 저장한다. 파일이 없거나 값이 이상하면 기본값을 쓴다.
설정을 더 추가할 때는 Settings에 칸을 하나 늘리고 기본값을 정하면 된다.
"""

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Literal

from lms_mate.config import DEFAULT_SAVE_DIR, SETTINGS_FILE

# 로그인 방식
# - "auto": 자동 로그인(기본). 저장한 아이디·비밀번호로 프로그램이 로그인한다.
# - "manual": 직접 로그인. 사용자가 브라우저에서 로그인하고 세션(쿠키)만 저장한다.
LoginMethod = Literal["auto", "manual"]
LOGIN_METHODS: tuple[LoginMethod, ...] = ("auto", "manual")

# 알림 단위 모드 ("hours": 시간, "days": 일, "both": 둘 다 선택)
AlertUnitMode = Literal["hours", "days", "both"]

# AI 비서 제공자 ("baze": 마인드로직 BAZE, "gemini": Google Gemini)
AiProviderSetting = Literal["baze", "gemini"]
AI_PROVIDER_SETTINGS: tuple[AiProviderSetting, ...] = ("baze", "gemini")

DEFAULT_BAZE_BASE_URL = "https://factchat-cloud.mindlogic.ai/v1/gateway"
DEFAULT_BAZE_MODEL = "gpt-4o-mini"
DEFAULT_GEMINI_MODEL = "gemini-4-hydrogen"

DEFAULT_CUSTOM_ALERT_TIMES: list[dict] = [
    {"days": 3, "hours": 0, "total_hours": 72, "label": "3일 전"},
    {"days": 1, "hours": 0, "total_hours": 24, "label": "1일 전"},
    {"days": 0, "hours": 6, "total_hours": 6, "label": "6시간 전"},
    {"days": 0, "hours": 3, "total_hours": 3, "label": "3시간 전"},
    {"days": 0, "hours": 1, "total_hours": 1, "label": "1시간 전"},
]


@dataclass
class Settings:
    login_method: LoginMethod = "auto"
    # 자료를 저장할 폴더. JSON에 그대로 넣을 수 있게 글자로 둔다. (쓸 때는 save_path())
    save_dir: str = str(DEFAULT_SAVE_DIR)

    # 알림 단위 모드 ("hours", "days", "both")
    alert_unit_mode: str = "both"
    # 사용자가 추가한 원하는 일정 알림 시간 목록
    custom_alert_times: list[dict] = field(
        default_factory=lambda: [dict(t) for t in DEFAULT_CUSTOM_ALERT_TIMES]
    )

    # 강의 마감 몇 시간 전부터 알림을 활성화할지 (기본 72시간 = 3일)
    lecture_alert_hours: int = 72
    # 강의 알림 시간 공백(알림 주기/간격, 시간 단위)
    lecture_interval_hours: int = 3
    # 과제 마감 몇 시간 전부터 알림을 활성화할지 (기본 72시간 = 3일)
    assignment_alert_hours: int = 72
    # 과제 제출 알림 시간 공백(알림 주기/간격, 시간 단위)
    assignment_interval_hours: int = 3
    # 핸드폰 알림 수신 토픽 (ntfy.sh 토픽명, 1번 기본 + 2번 보조 테스트용)
    phone_alert_topic: str = ""
    phone_alert_topic_2: str = ""
    # 핸드폰 알림 켜기/끄기
    enable_phone_alert: bool = True
    # 앱 실행 중 백그라운드에서 주기적으로 핸드폰 알림 자동 발송
    auto_phone_alert_enabled: bool = False
    auto_phone_alert_interval_minutes: int = 30
    # 수집 완료 시 캘린더(.ics) 자동 생성
    auto_calendar_export: bool = True

    # AI 비서 설정 (API 키는 settings.json에 두지 않고 OS 보관함 keyring에만 저장한다)
    ai_provider: AiProviderSetting = "baze"
    baze_model: str = DEFAULT_BAZE_MODEL
    baze_base_url: str = DEFAULT_BAZE_BASE_URL
    gemini_model: str = DEFAULT_GEMINI_MODEL

    # Beta 기능(AI 비서 · 도서관 좌석 · Beta 알림) 표시 여부
    enable_beta_features: bool = False
    # Beta 알림: macOS iMessage / Windows 휴대폰 연결 / Discord 웹훅
    # (Discord 웹훅 URL은 민감 정보이므로 OS 보관함 keyring에만 저장한다)
    beta_imessage_enabled: bool = False
    beta_imessage_recipient: str = ""
    beta_windows_phone_link_enabled: bool = False
    beta_discord_enabled: bool = False

    def save_path(self) -> Path:
        """저장 폴더를 Path로. '~/문서'처럼 ~로 시작해도 된다."""
        return Path(self.save_dir).expanduser()

    def phone_alert_topics(self) -> list[str]:
        """저장된 ntfy 수신 토픽 목록 (최대 2개, 중복·빈 값 제외)."""
        topics: list[str] = []
        for raw in (self.phone_alert_topic, self.phone_alert_topic_2):
            cleaned = raw.strip()
            if cleaned and cleaned not in topics:
                topics.append(cleaned)
        return topics


def load_settings(settings_file: Path = SETTINGS_FILE) -> Settings:
    """설정 파일을 읽는다. 파일이 없거나 깨졌으면 기본값."""
    settings = Settings()
    try:
        saved = json.loads(settings_file.read_text(encoding="utf-8"))
    except OSError, ValueError:
        return settings
    if not isinstance(saved, dict):
        return settings

    if saved.get("login_method") in LOGIN_METHODS:
        settings.login_method = saved["login_method"]
    save_dir = saved.get("save_dir")
    if isinstance(save_dir, str) and save_dir.strip():
        settings.save_dir = save_dir.strip()

    # 알림 시간 공백 및 설정 복원
    if saved.get("alert_unit_mode") in ("hours", "days", "both"):
        settings.alert_unit_mode = saved["alert_unit_mode"]
    if isinstance(saved.get("custom_alert_times"), list):
        settings.custom_alert_times = saved["custom_alert_times"]

    if (
        isinstance(saved.get("lecture_alert_hours"), int)
        and saved["lecture_alert_hours"] > 0
    ):
        settings.lecture_alert_hours = saved["lecture_alert_hours"]
    if (
        isinstance(saved.get("lecture_interval_hours"), int)
        and saved["lecture_interval_hours"] > 0
    ):
        settings.lecture_interval_hours = saved["lecture_interval_hours"]
    if (
        isinstance(saved.get("assignment_alert_hours"), int)
        and saved["assignment_alert_hours"] > 0
    ):
        settings.assignment_alert_hours = saved["assignment_alert_hours"]
    if (
        isinstance(saved.get("assignment_interval_hours"), int)
        and saved["assignment_interval_hours"] > 0
    ):
        settings.assignment_interval_hours = saved["assignment_interval_hours"]
    if isinstance(saved.get("phone_alert_topic"), str):
        settings.phone_alert_topic = saved["phone_alert_topic"].strip()
    if isinstance(saved.get("phone_alert_topic_2"), str):
        settings.phone_alert_topic_2 = saved["phone_alert_topic_2"].strip()
    if isinstance(saved.get("enable_phone_alert"), bool):
        settings.enable_phone_alert = saved["enable_phone_alert"]
    if isinstance(saved.get("auto_phone_alert_enabled"), bool):
        settings.auto_phone_alert_enabled = saved["auto_phone_alert_enabled"]
    if (
        isinstance(saved.get("auto_phone_alert_interval_minutes"), int)
        and saved["auto_phone_alert_interval_minutes"] >= 1
    ):
        settings.auto_phone_alert_interval_minutes = saved[
            "auto_phone_alert_interval_minutes"
        ]
    if isinstance(saved.get("auto_calendar_export"), bool):
        settings.auto_calendar_export = saved["auto_calendar_export"]

    if saved.get("ai_provider") in AI_PROVIDER_SETTINGS:
        settings.ai_provider = saved["ai_provider"]
    if isinstance(saved.get("baze_model"), str) and saved["baze_model"].strip():
        settings.baze_model = saved["baze_model"].strip()
    if isinstance(saved.get("baze_base_url"), str) and saved["baze_base_url"].strip():
        settings.baze_base_url = saved["baze_base_url"].strip()
    if isinstance(saved.get("gemini_model"), str) and saved["gemini_model"].strip():
        settings.gemini_model = saved["gemini_model"].strip()
    if isinstance(saved.get("enable_beta_features"), bool):
        settings.enable_beta_features = saved["enable_beta_features"]
    if isinstance(saved.get("beta_imessage_enabled"), bool):
        settings.beta_imessage_enabled = saved["beta_imessage_enabled"]
    if isinstance(saved.get("beta_imessage_recipient"), str):
        settings.beta_imessage_recipient = saved["beta_imessage_recipient"].strip()
    if isinstance(saved.get("beta_windows_phone_link_enabled"), bool):
        settings.beta_windows_phone_link_enabled = saved[
            "beta_windows_phone_link_enabled"
        ]
    if isinstance(saved.get("beta_discord_enabled"), bool):
        settings.beta_discord_enabled = saved["beta_discord_enabled"]

    return settings


def save_settings(settings: Settings, settings_file: Path = SETTINGS_FILE) -> None:
    settings_file.parent.mkdir(parents=True, exist_ok=True)
    settings_file.write_text(
        json.dumps(asdict(settings), ensure_ascii=False, indent=2), encoding="utf-8"
    )
