"""gui/watch_view.py에서 창 없이 확인할 수 있는 부분 테스트."""

import json
from datetime import datetime, timedelta
from pathlib import Path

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
