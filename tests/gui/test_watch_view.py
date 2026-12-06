"""gui/watch_view.py에서 창 없이 확인할 수 있는 부분 테스트."""

import json
from datetime import datetime, timedelta
from pathlib import Path

import flet as ft
import pytest

from lms_mate.gui import watch_view
from lms_mate.gui.watch_view import WatchView
from lms_mate.settings import Settings


def test_watched_lecture_leaves_list_right_away(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    now = datetime.now()
    lectures = [
        {
            "week": "4주차",
            "title": title,
            "viewer_url": f"https://lms.kyonggi.ac.kr/mod/xncommons/viewer.php?i={number}",
            "attended": False,
            "start": (now - timedelta(days=1)).isoformat(),
            "end": (now + timedelta(days=number)).isoformat(),
            "length_seconds": 600,
        }
        for number, title in [(1, "첫 영상"), (2, "둘째 영상")]
    ]
    course_dir = tmp_path / "심화프로그래밍_이은헌"
    course_dir.mkdir()
    (course_dir / "data.json").write_text(
        json.dumps(
            {
                "course_id": "63232",
                "course_name": course_dir.name,
                "course_labels": ["교과", "학부"],
                "lectures": lectures,
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(
        watch_view, "load_settings", lambda: Settings(save_dir=str(tmp_path))
    )
    view = WatchView(
        run_job=lambda title, job: None,
        show_progress=lambda f, t: None,
        on_screen=lambda change: change(),
    )

    view.refresh()
    assert [lecture.title for lecture in view.lectures] == ["첫 영상", "둘째 영상"]
    assert view.count_text.value.startswith("2개 남음")
    # 다 본 뒤 출석을 다시 받을 때 쓸 과목 번호·라벨도 같이 읽는다
    assert view.lectures[0].course_id == "63232"
    assert view.lectures[0].course_labels == ["교과", "학부"]

    # 영상 하나를 끝까지 보면(on_watched) 작업이 끝나기 전에 바로 목록에서 빠진다
    view.on_watched(view.lectures[0])
    assert [lecture.title for lecture in view.lectures] == ["둘째 영상"]
    assert view.count_text.value.startswith("1개 남음")
    assert "이번에 끝까지 본 영상 1개" in view.count_text.value


def test_no_lectures_message_is_inside_list_box(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        watch_view, "load_settings", lambda: Settings(save_dir=str(tmp_path))
    )
    view = WatchView(
        run_job=lambda title, job: None,
        show_progress=lambda f, t: None,
        on_screen=lambda change: change(),
    )

    view.refresh()

    [message] = view.lecture_list.controls
    assert "지금 볼 영상이 없습니다" in message.value
    assert view.count_text.value == "0개 남음"


def make_view_with(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, lectures: list[dict]
) -> WatchView:
    """data.json 하나를 만들고 그 저장 폴더를 읽는 WatchView를 돌려준다."""
    course_dir = tmp_path / "예시과목_홍길동"
    course_dir.mkdir()
    (course_dir / "data.json").write_text(
        json.dumps({"course_id": "1", "lectures": lectures}), encoding="utf-8"
    )
    monkeypatch.setattr(
        watch_view, "load_settings", lambda: Settings(save_dir=str(tmp_path))
    )
    started: list[str] = []
    view = WatchView(
        run_job=lambda title, job: started.append(title),
        show_progress=lambda f, t: None,
        on_screen=lambda change: change(),
    )
    view.started = started  # type: ignore[attr-defined]
    return view


def lecture_item(title: str, end: datetime) -> dict:
    return {
        "week": "4주차",
        "title": title,
        "viewer_url": f"https://lms.example/viewer.php?t={title}",
        "attended": False,
        "start": (end - timedelta(days=7)).isoformat(),
        "end": end.isoformat(),
        "length_seconds": 60,
    }


def test_expired_lectures_are_grey_last_and_watched_only_when_checked(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    now = datetime.now()
    view = make_view_with(
        tmp_path,
        monkeypatch,
        [
            lecture_item("지난 영상", now - timedelta(days=3)),
            lecture_item("볼 영상", now + timedelta(days=2)),
        ],
    )

    view.refresh()

    assert [lecture.title for lecture in view.lectures] == ["볼 영상", "지난 영상"]
    expired_row = view.lecture_list.controls[-1]
    assert expired_row.controls[0].color == ft.Colors.OUTLINE  # 회색 글씨
    assert "출석 기간 지남" in expired_row.controls[1].value
    assert "출석 기간 지난 영상 1개" in view.count_text.value

    # 체크하지 않으면 기간 안 영상만, 체크하면 기간이 지난 영상도 뒤에 이어서 본다.
    assert [lecture.title for lecture in view.lectures_to_watch()] == ["볼 영상"]
    view.include_expired_check.value = True
    assert [lecture.title for lecture in view.lectures_to_watch()] == [
        "볼 영상",
        "지난 영상",
    ]


def test_only_expired_and_not_checked_does_not_start(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    view = make_view_with(
        tmp_path,
        monkeypatch,
        [lecture_item("지난 영상", datetime.now() - timedelta(days=3))],
    )
    view.refresh()

    view.on_start(None)  # type: ignore[arg-type]

    assert view.started == []  # type: ignore[attr-defined]
    assert view.message.visible
    assert "모든 영상 시청" in view.message.value
    assert view.lecture_list.controls[0].value == "지금 출석 기간 안인 영상이 없습니다."
