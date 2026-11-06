"""jobs.py에서 브라우저 없이 확인할 수 있는 부분 테스트."""

from pathlib import Path

import pytest
from keyring.errors import KeyringError

from kgu_noti import jobs
from kgu_noti.jobs import JobError, fetch, friendly_errors, parse_course_ids
from kgu_noti.lms.errors import BrowserNotInstalledError, LoginFailedError


def test_parse_course_ids_empty_means_all_courses() -> None:
    assert parse_course_ids("") is None
    assert parse_course_ids("   ") is None


def test_parse_course_ids_accepts_numbers_and_urls() -> None:
    text = "62412, https://lms.kyonggi.ac.kr/course/view.php?id=64123\n64121"
    assert parse_course_ids(text) == ["62412", "64123", "64121"]


def test_parse_course_ids_rejects_unknown_text() -> None:
    with pytest.raises(JobError, match="과목 번호를 알아볼 수 없습니다"):
        parse_course_ids("자료구조")


def test_fetch_without_any_login_asks_to_log_in(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(jobs, "STATE_FILE", tmp_path / "없는파일.json")
    monkeypatch.setattr(jobs, "load_credentials", lambda: None)

    with pytest.raises(JobError, match="직접 로그인"):
        fetch(None, tmp_path)


@pytest.mark.parametrize(
    ("error", "message"),
    [
        (LoginFailedError("자동 로그인에 실패했습니다."), "자동 로그인에 실패"),
        (KeyringError("잠김"), "비밀번호 보관함"),
        (BrowserNotInstalledError(), "playwright install chromium"),
    ],
)
def test_friendly_errors_turns_errors_into_messages(
    error: Exception, message: str
) -> None:
    with pytest.raises(JobError, match=message), friendly_errors():
        raise error
