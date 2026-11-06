"""settings.py 테스트."""

from pathlib import Path

from kgu_noti.config import DEFAULT_SAVE_DIR
from kgu_noti.settings import Settings, load_settings, save_settings


def test_default_is_auto_login(tmp_path: Path) -> None:
    assert load_settings(tmp_path / "settings.json").login_method == "auto"


def test_default_save_dir_is_project_folder(tmp_path: Path) -> None:
    settings = load_settings(tmp_path / "settings.json")
    assert settings.save_path() == DEFAULT_SAVE_DIR


def test_save_and_load(tmp_path: Path) -> None:
    settings_file = tmp_path / "settings.json"
    saved = Settings(login_method="manual", save_dir="/tmp/수업자료")
    save_settings(saved, settings_file)
    assert load_settings(settings_file) == saved


def test_save_path_expands_home() -> None:
    assert Settings(save_dir="~/수업자료").save_path() == Path.home() / "수업자료"


def test_broken_file_falls_back_to_defaults(tmp_path: Path) -> None:
    settings_file = tmp_path / "settings.json"

    settings_file.write_text("{깨진 파일", encoding="utf-8")
    assert load_settings(settings_file) == Settings()

    settings_file.write_text(
        '{"login_method": "이상한 값", "save_dir": ""}', encoding="utf-8"
    )
    assert load_settings(settings_file) == Settings()
