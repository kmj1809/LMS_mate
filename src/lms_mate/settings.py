"""프로그램 설정 (설정 화면에서 바꾸는 값) 읽기·저장.

~/.lms_mate/settings.json 에 저장한다. 파일이 없거나 값이 이상하면 기본값을 쓴다.
설정을 더 추가할 때는 Settings에 칸을 하나 늘리고 기본값을 정하면 된다.
"""

import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Literal

from lms_mate.config import DEFAULT_SAVE_DIR, SETTINGS_FILE

# 로그인 방식
# - "auto": 자동 로그인(기본). 저장한 아이디·비밀번호로 프로그램이 로그인한다.
# - "manual": 직접 로그인. 사용자가 브라우저에서 로그인하고 세션(쿠키)만 저장한다.
LoginMethod = Literal["auto", "manual"]
LOGIN_METHODS: tuple[LoginMethod, ...] = ("auto", "manual")


@dataclass
class Settings:
    login_method: LoginMethod = "auto"
    # 자료를 저장할 폴더. JSON에 그대로 넣을 수 있게 글자로 둔다. (쓸 때는 save_path())
    save_dir: str = str(DEFAULT_SAVE_DIR)

    def save_path(self) -> Path:
        """저장 폴더를 Path로. '~/문서'처럼 ~로 시작해도 된다."""
        return Path(self.save_dir).expanduser()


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
    return settings


def save_settings(settings: Settings, settings_file: Path = SETTINGS_FILE) -> None:
    settings_file.parent.mkdir(parents=True, exist_ok=True)
    settings_file.write_text(
        json.dumps(asdict(settings), ensure_ascii=False, indent=2), encoding="utf-8"
    )
