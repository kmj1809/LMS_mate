"""gui/watch_view.py에서 창 없이 확인할 수 있는 부분 테스트."""

import json
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from lms_mate.gui import watch_view
from lms_mate.gui.watch_view import WatchView
from lms_mate.settings import Settings


def test_refresh_lists_unwatched_and_hides_watched(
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
        json.dumps({"course_name": course_dir.name, "lectures": lectures}),
        encoding="utf-8",
    )
    monkeypatch.setattr(
        watch_view, "load_settings", lambda: Settings(save_dir=str(tmp_path))
    )
    view = WatchView(run_job=lambda title, job: None, show_progress=lambda f, t: None)

    view.refresh()
    assert [lecture.title for lecture in view.lectures] == ["첫 영상", "둘째 영상"]
    assert "볼 영상 2개" in view.summary_text.value

    view.watched.add(lectures[0]["viewer_url"])
    view.refresh()
    assert [lecture.title for lecture in view.lectures] == ["둘째 영상"]
    assert "이번에 끝까지 본 영상 1개" in view.summary_text.value
