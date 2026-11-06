"""출석 현황과 영상 강의 목록 받기.

- 과목 첫 화면: 진도현황(주차별 출석·결석·지각)과 모든 영상 강의(링크·기간·길이)
- 온라인출석부: 출석 대상 영상의 출석 O/X

저장 (실행할 때마다 최신 상태로 덮어씀)
    <과목>/출석현황.md  사람이 보는 정리본 (강의 제목에 영상 링크)
    <과목>/data.json   다른 기능(캘린더·알림·영상 자동 보기)이 읽는 데이터
"""

import json
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from playwright.sync_api import Error as PlaywrightError

from kgu_noti.config import LMS_BASE_URL
from kgu_noti.lms import scripts
from kgu_noti.lms.client import LmsClient
from kgu_noti.lms.parsing.attendance import (
    AttendanceRow,
    VideoLecture,
    WeekStatus,
    attendance_data,
    format_attendance_markdown,
    merge_attendance,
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


def save_attendance(
    client: LmsClient,
    course_id: str,
    course_page: CoursePageAttendance,
    course_dir: Path,
) -> None:
    """온라인출석부의 출석 O/X를 합쳐 출석현황.md와 data.json으로 저장한다."""
    rows: list[AttendanceRow] = []
    if course_page.has_summary:  # 진도현황이 없는 과목은 온라인출석부도 없다
        try:
            client.open(
                f"{LMS_BASE_URL}/report/ubcompletion/progress.php?id={course_id}"
            )
            found = client.page.evaluate(scripts.LECTURE_PROGRESS) or []
            rows = [AttendanceRow(**row) for row in found]
        except PlaywrightError as error:
            print(f"  ! 온라인출석부를 읽지 못했습니다: {error}")

    videos = merge_attendance(course_page.videos, rows)
    if not course_page.has_summary and not videos:
        return  # 출석도 영상도 없는 과목

    now = datetime.now()
    course_dir.mkdir(parents=True, exist_ok=True)
    (course_dir / ATTENDANCE_FILENAME).write_text(
        format_attendance_markdown(course_page.weeks, course_page.counts, videos, now),
        encoding="utf-8",
    )
    data = attendance_data(
        course_id, course_dir.name, course_page.weeks, course_page.counts, videos, now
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
