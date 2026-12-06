"""jobs.py에서 브라우저 없이 확인할 수 있는 부분 테스트."""

from pathlib import Path

import pytest
from keyring.errors import KeyringError

from lms_mate import jobs
from lms_mate.jobs import JobError, fetch, friendly_errors, parse_course_ids
from lms_mate.lms.errors import BrowserNotInstalledError, LoginFailedError
from lms_mate.settings import Settings


def test_parse_course_ids_empty_means_all_courses() -> None:
    assert parse_course_ids("") is None
    assert parse_course_ids("   ") is None


def test_parse_course_ids_accepts_numbers_and_urls() -> None:
    text = "62412, https://lms.kyonggi.ac.kr/course/view.php?id=64123\n64121"
    assert parse_course_ids(text) == ["62412", "64123", "64121"]


def test_parse_course_ids_rejects_unknown_text() -> None:
    with pytest.raises(JobError, match="과목 번호를 알아볼 수 없습니다"):
        parse_course_ids("자료구조")


def test_auto_login_without_account_asks_for_account(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(jobs, "load_credentials", lambda: None)

    with pytest.raises(JobError, match="아이디·비밀번호를 저장"):
        fetch(None, tmp_path, login_method="auto")


def test_manual_login_without_session_asks_to_log_in(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(jobs, "STATE_FILE", tmp_path / "없는파일.json")

    with pytest.raises(JobError, match="브라우저에서 로그인"):
        fetch(None, tmp_path, login_method="manual")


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


def test_watch_without_lectures_asks_to_fetch_first(tmp_path: Path) -> None:
    with pytest.raises(JobError, match="자료 받기"):
        jobs.watch([], tmp_path, login_method="auto", should_stop=lambda: False)


def test_saved_course_info_reads_data_json_then_assignments(tmp_path: Path) -> None:
    with_data = tmp_path / "출석있는과목"
    with_data.mkdir()
    (with_data / "data.json").write_text(
        '{"course_id": "63208", "course_labels": ["교과", "학부"]}', encoding="utf-8"
    )
    only_assignments = tmp_path / "과제만있는과목"
    only_assignments.mkdir()
    (only_assignments / "assignments.json").write_text(
        '[{"course_id": "64123", "title": "과제 1"}]', encoding="utf-8"
    )

    assert jobs._saved_course_info(with_data) == ("63208", ["교과", "학부"])
    assert jobs._saved_course_info(only_assignments) == ("64123", [])
    assert jobs._saved_course_info(tmp_path / "없는과목") == ("", [])


def test_recheck_without_items_does_not_open_browser(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture
) -> None:
    def no_browser() -> None:
        raise AssertionError("볼 항목이 없으면 브라우저를 열지 않아야 한다")

    settings = Settings(save_dir=str(tmp_path), auto_calendar_export=False)
    monkeypatch.setattr(jobs, "load_settings", lambda: settings)
    monkeypatch.setattr(jobs, "sync_playwright", no_browser)

    jobs.recheck_alerts(tmp_path, login_method="auto")

    assert "다시 확인할 강의·과제가 없습니다" in capsys.readouterr().out


def test_saved_lms_course_name_keeps_name_from_fetch(tmp_path: Path) -> None:
    course_dir = tmp_path / "C프로그래밍_홍길동"
    course_dir.mkdir()
    no_file_name = jobs._saved_lms_course_name(course_dir)
    (course_dir / "assignments.json").write_text(
        '[{"course_name": "C프로그래밍 (DD801_1141)"}]', encoding="utf-8"
    )

    assert jobs._saved_lms_course_name(course_dir) == "C프로그래밍 (DD801_1141)"
    assert no_file_name == "C프로그래밍_홍길동"
