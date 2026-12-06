"""saved_courses.py 테스트: 저장 폴더의 data.json에서 받아 둔 과목·안 본 영상 읽기."""

import json
from datetime import datetime
from pathlib import Path

from lms_mate.saved_courses import (
    SavedCourse,
    list_saved_courses,
    list_unwatched_lectures,
)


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


def lecture(**changes: object) -> dict:
    """data.json의 영상 하나 (기본: 출석 X, 9월 22일~28일, 길이 60초)."""
    item = {
        "week": "4주차",
        "title": "4주차 강의",
        "viewer_url": "https://lms.kyonggi.ac.kr/mod/xncommons/viewer.php?i=1",
        "attended": False,
        "start": "2026-09-22T00:00:00",
        "end": "2026-09-28T23:59:59",
        "length_seconds": 60,
    }
    item.update(changes)
    return item


NOW = datetime(2026, 9, 25, 12, 0)


def test_unwatched_lectures_only_absent_and_still_open(tmp_path: Path) -> None:
    write_data(
        tmp_path,
        "심화프로그래밍_이은헌",
        {
            "course_name": "심화프로그래밍_이은헌",
            "lectures": [
                lecture(title="볼 영상"),
                lecture(title="이미 출석", attended=True),
                lecture(title="출석 대상 아님", attended=None),
                lecture(title="기간 끝남", end="2026-09-24T23:59:59"),
                lecture(title="아직 시작 전", start="2026-09-26T00:00:00"),
                lecture(title="재생 주소 없음", viewer_url=""),
                lecture(title="기간 모름", start=None, end=None),
            ],
        },
    )

    found = list_unwatched_lectures(tmp_path, NOW)

    assert [item.title for item in found] == ["볼 영상"]
    assert found[0].course_name == "심화프로그래밍_이은헌"
    assert found[0].end == datetime(2026, 9, 28, 23, 59, 59)
    assert found[0].length_seconds == 60


def test_unwatched_lectures_sorted_by_deadline(tmp_path: Path) -> None:
    write_data(
        tmp_path,
        "A",
        {"course_name": "A", "lectures": [lecture(title="늦은 마감")]},
    )
    write_data(
        tmp_path,
        "B",
        {
            "course_name": "B",
            "lectures": [lecture(title="빠른 마감", end="2026-09-26T00:00:00")],
        },
    )

    found = list_unwatched_lectures(tmp_path, NOW)

    assert [item.title for item in found] == ["빠른 마감", "늦은 마감"]


def test_expired_lectures_come_last_only_when_asked(tmp_path: Path) -> None:
    write_data(
        tmp_path,
        "A",
        {
            "course_name": "A",
            "lectures": [
                lecture(title="기간 지남 (늦게 끝남)", end="2026-09-24T23:59:59"),
                lecture(title="기간 지남 (먼저 끝남)", end="2026-09-20T23:59:59"),
                lecture(title="기간 안 (늦은 마감)"),
                lecture(title="기간 안 (빠른 마감)", end="2026-09-26T00:00:00"),
                lecture(
                    title="지났지만 출석함", end="2026-09-20T23:59:59", attended=True
                ),
            ],
        },
    )

    default = list_unwatched_lectures(tmp_path, NOW)
    found = list_unwatched_lectures(tmp_path, NOW, include_expired=True)

    assert [item.title for item in default] == [
        "기간 안 (빠른 마감)",
        "기간 안 (늦은 마감)",
    ]
    # 기간이 지난 영상은 마감과 상관없이 항상 기간 안 영상보다 뒤에 온다.
    assert [item.title for item in found] == [
        "기간 안 (빠른 마감)",
        "기간 안 (늦은 마감)",
        "기간 지남 (먼저 끝남)",
        "기간 지남 (늦게 끝남)",
    ]
    assert [item.expired for item in found] == [False, False, True, True]
