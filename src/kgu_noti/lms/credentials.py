"""자동 로그인용 아이디·비밀번호 보관.

- 비밀번호: keyring으로 운영체제 보관함에 저장한다. (맥: 키체인, 윈도우: 자격 증명 관리자)
  운영체제가 사용자 계정에 묶어 암호화하므로, 프로젝트 폴더나 설정 파일에는 비밀번호가 남지 않는다.
- 아이디: 비밀이 아니므로 설정 파일(AUTO_LOGIN_FILE)에 둔다.
  이 파일이 있으면 자동 로그인을 켠 것으로 본다.
"""

import json
from dataclasses import dataclass, field
from pathlib import Path

import keyring
from keyring.errors import PasswordDeleteError

from kgu_noti.config import AUTO_LOGIN_FILE, KEYRING_SERVICE


@dataclass
class Credentials:
    username: str
    # repr=False: 오류 메시지나 print에 객체가 찍혀도 비밀번호가 보이지 않게 한다.
    password: str = field(repr=False)


def save_credentials(
    credentials: Credentials, settings_file: Path = AUTO_LOGIN_FILE
) -> None:
    """비밀번호는 운영체제 보관함에, 아이디는 설정 파일에 저장한다. (자동 로그인 켜기)"""
    keyring.set_password(KEYRING_SERVICE, credentials.username, credentials.password)
    settings_file.parent.mkdir(parents=True, exist_ok=True)
    settings_file.write_text(
        json.dumps({"username": credentials.username}, ensure_ascii=False),
        encoding="utf-8",
    )
    settings_file.chmod(0o600)  # 본인 계정만 읽을 수 있게


def auto_login_username(settings_file: Path = AUTO_LOGIN_FILE) -> str | None:
    """자동 로그인이 켜져 있으면 아이디를, 꺼져 있으면 None을 돌려준다.

    보관함(키체인)은 열지 않으므로, 화면에 상태를 보여 줄 때 써도 접근 허용 창이 뜨지 않는다.
    """
    if not settings_file.exists():
        return None
    return json.loads(settings_file.read_text(encoding="utf-8"))["username"]


def load_credentials(settings_file: Path = AUTO_LOGIN_FILE) -> Credentials | None:
    """저장된 아이디·비밀번호를 꺼낸다. 자동 로그인이 꺼져 있으면 None."""
    if not settings_file.exists():
        return None
    username = json.loads(settings_file.read_text(encoding="utf-8"))["username"]
    password = keyring.get_password(KEYRING_SERVICE, username)
    if password is None:  # 보관함에서 비밀번호가 지워진 경우
        return None
    return Credentials(username, password)


def delete_credentials(settings_file: Path = AUTO_LOGIN_FILE) -> None:
    """보관함의 비밀번호와 설정 파일을 지운다. (자동 로그인 끄기)"""
    if settings_file.exists():
        username = json.loads(settings_file.read_text(encoding="utf-8"))["username"]
        try:
            keyring.delete_password(KEYRING_SERVICE, username)
        except PasswordDeleteError:
            pass  # 이미 지워져 있음
        settings_file.unlink()
