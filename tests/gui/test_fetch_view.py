"""gui/fetch_view.py에서 창 없이 확인할 수 있는 부분 테스트."""

import json
from pathlib import Path

import flet as ft
import pytest

from lms_mate.gui import fetch_view
from lms_mate.gui.fetch_view import FetchView
from lms_mate.settings import Settings


def _make_view(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> FetchView:
    monkeypatch.setattr(
        fetch_view, "load_settings", lambda: Settings(save_dir=str(tmp_path))
    )
    return FetchView(
        run_job=lambda title, job: None,
        show_progress=lambda f, t: None,
        log_view=ft.ListView(expand=True),
    )


def test_no_saved_courses_hides_scroll_box(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    view = _make_view(tmp_path, monkeypatch)

    view.refresh()

    assert not view.course_checks_row.visible
    assert view.no_saved_courses_text.visible


def test_many_saved_courses_use_bounded_scrollable_box(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    for i in range(12):
        course_dir = tmp_path / f"과목{i:02d}_교수{i:02d}"
        course_dir.mkdir()
        (course_dir / "data.json").write_text(
            json.dumps({"course_id": str(1000 + i), "course_name": course_dir.name}),
            encoding="utf-8",
        )

    view = _make_view(tmp_path, monkeypatch)
    view.refresh()

    assert len(view.course_checks.controls) == 12
    assert view.course_checks_row.visible
    assert not view.no_saved_courses_text.visible
    # 과목이 많아도 카드가 진행 막대와 겹치지 않도록 최대 높이와 스크롤이 설정되어 있어야 한다.
    assert view.course_checks_box.max_height is not None
    assert view.course_checks_box.max_height <= 240
    scroll_col = view.course_checks_box.content
    assert isinstance(scroll_col, ft.Column)
    assert scroll_col.scroll == ft.ScrollMode.AUTO
