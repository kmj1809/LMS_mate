"""credentials.py 테스트.

실제 키체인을 건드리지 않도록 keyring 함수를 메모리 딕셔너리로 바꿔 끼운다.
아이디·비밀번호는 예시 값이다.
"""

from pathlib import Path

import keyring
import pytest
from keyring.errors import PasswordDeleteError

from lms_mate.lms.credentials import (
    Credentials,
    auto_login_username,
    delete_credentials,
    load_credentials,
    save_credentials,
)


@pytest.fixture
def fake_keyring(monkeypatch: pytest.MonkeyPatch) -> dict[tuple[str, str], str]:
    store: dict[tuple[str, str], str] = {}

    def set_password(service: str, username: str, password: str) -> None:
        store[(service, username)] = password

    def get_password(service: str, username: str) -> str | None:
        return store.get((service, username))

    def delete_password(service: str, username: str) -> None:
        if (service, username) not in store:
            raise PasswordDeleteError()
        del store[(service, username)]

    monkeypatch.setattr(keyring, "set_password", set_password)
    monkeypatch.setattr(keyring, "get_password", get_password)
    monkeypatch.setattr(keyring, "delete_password", delete_password)
    return store


def test_no_account_saved_by_default(tmp_path: Path, fake_keyring: dict) -> None:
    assert load_credentials(tmp_path / "auto_login.json") is None


def test_save_and_load(tmp_path: Path, fake_keyring: dict) -> None:
    settings = tmp_path / "auto_login.json"
    save_credentials(Credentials("202600000", "example-pw"), settings)

    assert load_credentials(settings) == Credentials("202600000", "example-pw")
    # 설정 파일에는 비밀번호가 들어가지 않는다.
    assert "example-pw" not in settings.read_text(encoding="utf-8")


def test_delete(tmp_path: Path, fake_keyring: dict) -> None:
    settings = tmp_path / "auto_login.json"
    save_credentials(Credentials("202600000", "example-pw"), settings)

    delete_credentials(settings)

    assert not settings.exists()
    assert fake_keyring == {}
    delete_credentials(settings)  # 이미 꺼져 있어도 오류 없음


def test_password_hidden_in_repr() -> None:
    assert "example-pw" not in repr(Credentials("202600000", "example-pw"))


def test_auto_login_username(tmp_path: Path, fake_keyring: dict) -> None:
    settings = tmp_path / "auto_login.json"
    assert auto_login_username(settings) is None
    save_credentials(Credentials("202600000", "example-pw"), settings)
    assert auto_login_username(settings) == "202600000"


def test_saving_other_username_removes_old_password(
    tmp_path: Path, fake_keyring: dict
) -> None:
    settings = tmp_path / "auto_login.json"
    save_credentials(Credentials("202600000", "old-pw"), settings)
    save_credentials(Credentials("202611111", "new-pw"), settings)

    # 예전 아이디의 비밀번호가 보관함에 남지 않는다.
    assert list(fake_keyring.values()) == ["new-pw"]
    assert load_credentials(settings) == Credentials("202611111", "new-pw")
