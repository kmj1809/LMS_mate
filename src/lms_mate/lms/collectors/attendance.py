"""출석 현황과 영상 강의 목록 받기.

- 과목 첫 화면: 진도현황(주차별 출석·결석·지각)과 모든 영상 강의(링크·기간·길이)
- 온라인출석부: 출석 대상 영상의 출석 O/X
  (출석부가 없는 과목은 같은 주소의 학습진도현황에서 학습시간으로 O/X를 정한다)

저장 (실행할 때마다 최신 상태로 덮어씀)
    <과목>/출석현황.md  사람이 보는 정리본 (강의 제목에 영상 링크)
    <과목>/data.json   다른 기능(캘린더·알림·영상 자동 보기)이 읽는 데이터
"""

import json
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from playwright.sync_api import Error as PlaywrightError

from lms_mate.config import LMS_BASE_URL
from lms_mate.lms import scripts
from lms_mate.lms.client import LmsClient
from lms_mate.lms.parsing.attendance import (
    AttendanceRow,
    LearningProgressRow,
    VideoLecture,
    WeekStatus,
    attendance_data,
    format_attendance_markdown,
    is_extracurricular,
    merge_attendance,
    progress_to_attendance,
    short_period,
    still_open,
    week_label,
)

ATTENDANCE_FILENAME = "출석현황.md"
DATA_FILENAME = "data.json"


@dataclass
class CoursePageAttendance:
    """과목 첫 화면에서 읽은 출석 관련 정보."""

    weeks: list[WeekStatus]
    counts: list[str]
    videos: list[VideoLecture]
    has_summary: bool  # 진도현황 칸이 있는 과목인지


def read_course_page_attendance(client: LmsClient) -> CoursePageAttendance:
    """지금 열린 과목 첫 화면에서 진도현황과 영상 강의 목록을 읽는다."""
    summary = client.page.evaluate(scripts.ATTENDANCE_SUMMARY)
    videos = client.page.evaluate(scripts.COURSE_VIDEOS)
    return CoursePageAttendance(
        weeks=[WeekStatus(**week) for week in summary["weeks"]] if summary else [],
        counts=summary["counts"] if summary else [],
        videos=[VideoLecture(**video) for video in videos],
        has_summary=summary is not None,
    )


def read_progress_page(
    client: LmsClient, course_id: str, extracurricular: bool | None
) -> list[AttendanceRow]:
    """과목의 영상별 출석 O/X를 읽는다.

    같은 주소(report/ubcompletion/progress.php)가 과목 종류에 따라 다른 표로 열린다.
    - 교과(대학 수업): 온라인출석부. 출석 O/X 칸이 있다.
    - 비교과(기초 학습법 특강 등): 학습진도현황. 학습시간이 요구시간 이상이면 O로 본다.
    종류에 맞는 표를 먼저 읽고, 그 표가 없으면 다른 표를 읽는다. (라벨과 표가 안 맞으면 알림)
    종류를 모르면(None) 온라인출석부부터 본다. 둘 다 없으면 빈 목록.
    """
    client.open(f"{LMS_BASE_URL}/report/ubcompletion/progress.php?id={course_id}")
    readers = [_read_attendance_table, _read_learning_progress_table]
    if extracurricular:
        readers.reverse()
    for number, reader in enumerate(readers):
        rows = reader(client)
        if rows is None:
            continue
        if number > 0 and extracurricular is not None:
            expected = "학습진도현황" if extracurricular else "온라인출석부"
            print(f"  ! {expected} 표가 없어 다른 형식의 표로 출석을 읽었습니다.")
        return rows
    return []


def _read_attendance_table(client: LmsClient) -> list[AttendanceRow] | None:
    """온라인출석부 표. 표가 없으면 None."""
    found = client.page.evaluate(scripts.LECTURE_PROGRESS)
    if found is None:
        return None
    return [AttendanceRow(**row) for row in found]


def _read_learning_progress_table(client: LmsClient) -> list[AttendanceRow] | None:
    """학습진도현황 표를 출석 O/X로 바꿔서. 표가 없으면 None."""
    found = client.page.evaluate(scripts.LEARNING_PROGRESS)
    if found is None:
        return None
    return progress_to_attendance([LearningProgressRow(**row) for row in found])


def save_attendance(
    client: LmsClient,
    course_id: str,
    course_page: CoursePageAttendance,
    course_dir: Path,
    course_labels: list[str] | None = None,
) -> None:
    """온라인출석부의 출석 O/X를 합쳐 출석현황.md와 data.json으로 저장한다."""
    rows: list[AttendanceRow] = []
    # 진도현황 칸도 영상도 없는 과목은 온라인출석부·학습진도현황도 없다
    if course_page.has_summary or course_page.videos:
        try:
            rows = read_progress_page(
                client, course_id, is_extracurricular(course_labels or [])
            )
        except PlaywrightError as error:
            print(f"  ! 온라인출석부를 읽지 못했습니다: {error}")

    videos = merge_attendance(course_page.videos, rows)
    if not course_page.has_summary and not videos:
        return  # 출석도 영상도 없는 과목

    now = datetime.now()
    course_dir.mkdir(parents=True, exist_ok=True)
    (course_dir / ATTENDANCE_FILENAME).write_text(
        format_attendance_markdown(
            course_page.weeks, course_page.counts, videos, now, course_labels
        ),
        encoding="utf-8",
    )
    data = attendance_data(
        course_id,
        course_dir.name,
        course_page.weeks,
        course_page.counts,
        videos,
        now,
        course_labels,
    )
    (course_dir / DATA_FILENAME).write_text(
        json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    summary_text = ", ".join(course_page.counts) or "출석 없음"
    print(f"  출석 현황: {summary_text} (영상 {len(videos)}개)")
    for video in videos:
        if video.attended is False and still_open(video.period, now):
            print(
                f"    ! 아직 안 본 강의: {week_label(video.section)} {video.title} "
                f"({short_period(video.period).split(' ~ ')[1]}까지)"
            )
