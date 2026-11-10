"""프로그램 설정 (설정 화면에서 바꾸는 값) 읽기·저장.

~/.lms_mate/settings.json 에 저장한다. 파일이 없거나 값이 이상하면 기본값을 쓴다.
설정을 더 추가할 때는 Settings에 칸을 하나 늘리고 기본값을 정하면 된다.
"""

import json
<<<<<<< HEAD
from dataclasses import asdict, dataclass
=======
from dataclasses import asdict, dataclass, field
>>>>>>> b1bdca7 (first_try)
from pathlib import Path
from typing import Literal

from lms_mate.config import DEFAULT_SAVE_DIR, SETTINGS_FILE

# 로그인 방식
# - "auto": 자동 로그인(기본). 저장한 아이디·비밀번호로 프로그램이 로그인한다.
# - "manual": 직접 로그인. 사용자가 브라우저에서 로그인하고 세션(쿠키)만 저장한다.
LoginMethod = Literal["auto", "manual"]
LOGIN_METHODS: tuple[LoginMethod, ...] = ("auto", "manual")

<<<<<<< HEAD
=======
# 알림 단위 모드 ("hours": 시간, "days": 일, "both": 둘 다 선택)
AlertUnitMode = Literal["hours", "days", "both"]

DEFAULT_CUSTOM_ALERT_TIMES: list[dict] = [
    {"days": 3, "hours": 0, "total_hours": 72, "label": "3일 전"},
    {"days": 1, "hours": 0, "total_hours": 24, "label": "1일 전"},
    {"days": 0, "hours": 6, "total_hours": 6, "label": "6시간 전"},
    {"days": 0, "hours": 3, "total_hours": 3, "label": "3시간 전"},
    {"days": 0, "hours": 1, "total_hours": 1, "label": "1시간 전"},
]

>>>>>>> b1bdca7 (first_try)

@dataclass
class Settings:
    login_method: LoginMethod = "auto"
    # 자료를 저장할 폴더. JSON에 그대로 넣을 수 있게 글자로 둔다. (쓸 때는 save_path())
    save_dir: str = str(DEFAULT_SAVE_DIR)

<<<<<<< HEAD
=======
    # 알림 단위 모드 ("hours", "days", "both")
    alert_unit_mode: str = "both"
    # 사용자가 추가한 원하는 일정 알림 시간 목록
    custom_alert_times: list[dict] = field(default_factory=lambda: [dict(t) for t in DEFAULT_CUSTOM_ALERT_TIMES])

    # 강의 마감 몇 시간 전부터 알림을 활성화할지 (기본 72시간 = 3일)
    lecture_alert_hours: int = 72
    # 강의 알림 시간 공백(알림 주기/간격, 시간 단위)
    lecture_interval_hours: int = 3
    # 과제 마감 몇 시간 전부터 알림을 활성화할지 (기본 72시간 = 3일)
    assignment_alert_hours: int = 72
    # 과제 제출 알림 시간 공백(알림 주기/간격, 시간 단위)
    assignment_interval_hours: int = 3
    # 핸드폰 알림 수신 토픽 (ntfy.sh 토픽명)
    phone_alert_topic: str = ""
    # 핸드폰 알림 켜기/끄기
    enable_phone_alert: bool = True
    # 수집 완료 시 캘린더(.ics) 자동 생성
    auto_calendar_export: bool = True


>>>>>>> b1bdca7 (first_try)
    def save_path(self) -> Path:
        """저장 폴더를 Path로. '~/문서'처럼 ~로 시작해도 된다."""
        return Path(self.save_dir).expanduser()


def load_settings(settings_file: Path = SETTINGS_FILE) -> Settings:
    """설정 파일을 읽는다. 파일이 없거나 깨졌으면 기본값."""
    settings = Settings()
    try:
        saved = json.loads(settings_file.read_text(encoding="utf-8"))
<<<<<<< HEAD
    except OSError, ValueError:
=======
    except (OSError, ValueError):
>>>>>>> b1bdca7 (first_try)
        return settings
    if not isinstance(saved, dict):
        return settings

    if saved.get("login_method") in LOGIN_METHODS:
        settings.login_method = saved["login_method"]
    save_dir = saved.get("save_dir")
    if isinstance(save_dir, str) and save_dir.strip():
        settings.save_dir = save_dir.strip()
<<<<<<< HEAD
    return settings


=======

    # 알림 시간 공백 및 설정 복원
    if saved.get("alert_unit_mode") in ("hours", "days", "both"):
        settings.alert_unit_mode = saved["alert_unit_mode"]
    if isinstance(saved.get("custom_alert_times"), list):
        settings.custom_alert_times = saved["custom_alert_times"]

    if isinstance(saved.get("lecture_alert_hours"), int) and saved["lecture_alert_hours"] > 0:
        settings.lecture_alert_hours = saved["lecture_alert_hours"]
    if isinstance(saved.get("lecture_interval_hours"), int) and saved["lecture_interval_hours"] > 0:
        settings.lecture_interval_hours = saved["lecture_interval_hours"]
    if isinstance(saved.get("assignment_alert_hours"), int) and saved["assignment_alert_hours"] > 0:
        settings.assignment_alert_hours = saved["assignment_alert_hours"]
    if isinstance(saved.get("assignment_interval_hours"), int) and saved["assignment_interval_hours"] > 0:
        settings.assignment_interval_hours = saved["assignment_interval_hours"]
    if isinstance(saved.get("phone_alert_topic"), str):
        settings.phone_alert_topic = saved["phone_alert_topic"].strip()
    if isinstance(saved.get("enable_phone_alert"), bool):
        settings.enable_phone_alert = saved["enable_phone_alert"]
    if isinstance(saved.get("auto_calendar_export"), bool):
        settings.auto_calendar_export = saved["auto_calendar_export"]

    return settings



>>>>>>> b1bdca7 (first_try)
def save_settings(settings: Settings, settings_file: Path = SETTINGS_FILE) -> None:
    settings_file.parent.mkdir(parents=True, exist_ok=True)
    settings_file.write_text(
        json.dumps(asdict(settings), ensure_ascii=False, indent=2), encoding="utf-8"
    )
