"""saved_courses.py 테스트: 저장 폴더의 data.json에서 받아 둔 과목 목록 읽기."""

import json
from pathlib import Path

from lms_mate.saved_courses import SavedCourse, list_saved_courses


def write_data(save_dir: Path, folder: str, data: object) -> None:
    course_dir = save_dir / folder
    course_dir.mkdir(parents=True)
    (course_dir / "data.json").write_text(
        json.dumps(data, ensure_ascii=False), encoding="utf-8"
    )


def test_lists_courses_by_name(tmp_path: Path) -> None:
    write_data(
        tmp_path,
        "일본어입문_박재환",
        {"course_id": "2", "course_name": "일본어입문_박재환"},
    )
    write_data(
        tmp_path,
        "C프로그래밍_이정빈",
        {"course_id": "1", "course_name": "C프로그래밍_이정빈"},
    )

    assert list_saved_courses(tmp_path) == [
        SavedCourse("1", "C프로그래밍_이정빈"),
        SavedCourse("2", "일본어입문_박재환"),
    ]


def test_skips_broken_or_missing_data(tmp_path: Path) -> None:
    (tmp_path / "data.json 없는 과목").mkdir()
    (tmp_path / "깨진 과목").mkdir()
    (tmp_path / "깨진 과목" / "data.json").write_text("{", encoding="utf-8")
    write_data(tmp_path, "id 없는 과목", {"course_name": "id 없는 과목"})
    write_data(tmp_path, "목록인 과목", [1, 2])

    assert list_saved_courses(tmp_path) == []


def test_uses_folder_name_when_course_name_missing(tmp_path: Path) -> None:
    write_data(tmp_path, "사고와표현_윤대선", {"course_id": "5"})

    assert list_saved_courses(tmp_path) == [SavedCourse("5", "사고와표현_윤대선")]


def test_missing_save_dir_means_no_courses(tmp_path: Path) -> None:
    assert list_saved_courses(tmp_path / "없는 폴더") == []
