"""attendance.py 테스트. 강의명·주소·시간은 예시 값이다."""

from datetime import datetime

from lms_mate.lms.parsing.attendance import (
    AttendanceRow,
    LearningProgressRow,
    VideoLecture,
    WeekStatus,
    attendance_data,
    format_attendance_markdown,
    is_extracurricular,
    length_to_seconds,
    merge_attendance,
    progress_to_attendance,
    short_period,
    split_period,
    still_open,
    week_label,
)

PERIOD = "2026-11-02 00:00:00 ~ 2026-11-08 23:59:59"
OLD_PERIOD = "2026-09-22 00:00:00 ~ 2026-09-28 23:59:59"
NOW = datetime(2026, 11, 6, 17, 0)


def video(
    title: str, period: str = PERIOD, section: str = "9주차 [10월27일 - 11월02일]"
) -> VideoLecture:
    return VideoLecture(
        section=section,
        title=title,
        url=f"https://example.com/view.php?id={title}",
        viewer_url=f"https://example.com/viewer.php?i={title}",
        period=period,
        length="02:28:06",
    )


def test_week_label() -> None:
    assert week_label("4주차 [9월22일 - 9월28일]") == "4주차"
    assert week_label("오리엔테이션 & 튜터교육") == "오리엔테이션 & 튜터교육"


def test_periods() -> None:
    assert split_period(PERIOD) == (
        datetime(2026, 11, 2, 0, 0, 0),
        datetime(2026, 11, 8, 23, 59, 59),
    )
    assert split_period("모르는 형식") == (None, None)
    assert short_period(PERIOD) == "11-02 00:00 ~ 11-08 23:59"
    assert short_period("") == ""
    assert still_open(PERIOD, NOW)
    assert not still_open(PERIOD, datetime(2026, 11, 9, 0, 0))
    assert not still_open("", NOW)


def test_length_to_seconds() -> None:
    assert length_to_seconds("02:28:06") == 2 * 3600 + 28 * 60 + 6
    assert length_to_seconds("23:34") == 23 * 60 + 34
    assert length_to_seconds("") is None


def test_merge_marks_untracked_videos() -> None:
    videos = [video("본 강의"), video("안 본 강의"), video("해설(출석 X)")]
    rows = [
        AttendanceRow(week="9", title="본 강의", attended="O", period=PERIOD),
        AttendanceRow(week="9", title="안 본 강의", attended="X", period=""),
        AttendanceRow(week="3", title="첫 화면에 없는 강의", attended="X", period=""),
    ]

    merged = merge_attendance(videos, rows)

    assert [v.attended for v in merged] == [True, False, None, False]
    assert merged[1].period == PERIOD  # 첫 화면의 기간이 남는다
    assert merged[3].title == "첫 화면에 없는 강의" and merged[3].url == ""
    assert merged[3].section == "3주차"


def test_markdown_lists_watchable_and_links() -> None:
    videos = merge_attendance(
        [video("지난 강의", OLD_PERIOD), video("볼 강의"), video("해설")],
        [
            AttendanceRow("4", "지난 강의", "X", OLD_PERIOD),
            AttendanceRow("9", "볼 강의", "X", ""),
        ],
    )
    text = format_attendance_markdown(
        weeks=[WeekStatus("4", "결석"), WeekStatus("5", "-")],
        counts=["출석 0", "결석 1", "지각 0"],
        videos=videos,
        checked_at=NOW,
    )

    watch_part = text.split("## 아직 안 본 강의")[1].split("##")[0]
    missed_part = text.split("## 출석 인정 기간이 지난 강의")[1].split("##")[0]
    assert "볼 강의" in watch_part and "지난 강의" not in watch_part
    assert "지난 강의" in missed_part
    assert "| 5 |" not in text  # 출석 대상이 아닌 주차('-')는 표에서 뺀다
    assert (
        "| 9주차 | [해설](https://example.com/view.php?id=해설) "
        "| 11-02 00:00 ~ 11-08 23:59 | 02:28:06 | - |"
    ) in text


def test_markdown_without_anything() -> None:
    assert "## " not in format_attendance_markdown([], [], [], NOW)


def test_attendance_data_is_machine_friendly() -> None:
    videos = merge_attendance(
        [video("볼 강의"), video("해설")], [AttendanceRow("9", "볼 강의", "X", "")]
    )
    data = attendance_data(
        "62412",
        "일본어입문_박재환",
        [WeekStatus("9", "결석")],
        ["출석 3", "결석 1"],
        videos,
        NOW,
    )

    assert data["version"] == 1
    assert data["fetched_at"] == "2026-11-06T17:00:00"
    assert data["attendance"]["counts"] == {"출석": 3, "결석": 1}
    first = data["lectures"][0]
    assert first["week"] == "9주차"
    assert first["start"] == "2026-11-02T00:00:00"
    assert first["end"] == "2026-11-08T23:59:59"
    assert first["length_seconds"] == 8886
    assert first["attended"] is False
    assert first["viewer_url"] == "https://example.com/viewer.php?i=볼 강의"
    assert data["lectures"][1]["attended"] is None  # 출석 대상 아님


def test_progress_to_attendance_uses_studied_time() -> None:
    # 기초 학습법 특강 학습진도현황에서 본 모양 (2026-11-16)
    period = "2026-09-01 00:00:00 ~ 2026-11-29 23:59:00"
    rows = [
        LearningProgressRow("1", "1-1. 시험대비", "25:03", "27:59", period),
        LearningProgressRow("22", "2. 저작권 노트 2", "16:43", "", ""),
        LearningProgressRow("22", "3. 저작권 노트 3", "12:49", "05:00", period),
        LearningProgressRow("23", "요구시간 모름", "", "01:00", period),
    ]

    converted = progress_to_attendance(rows)

    assert [row.attended for row in converted] == ["O", "X", "X", "O"]
    assert converted[0] == AttendanceRow("1", "1-1. 시험대비", "O", period)


def test_is_extracurricular_from_card_labels() -> None:
    # 메인 화면 과목 카드의 라벨 (2026-11-16 확인)
    assert is_extracurricular(["eClass", "비교과"]) is True
    assert is_extracurricular(["교과", "학부"]) is False
    assert is_extracurricular([]) is None


def test_course_labels_saved_in_data_and_markdown() -> None:
    labels = ["eClass", "비교과"]

    data = attendance_data("64123", "기초 학습법 특강", [], [], [], NOW, labels)
    text = format_attendance_markdown([], [], [], NOW, labels)

    assert data["course_labels"] == ["eClass", "비교과"]
    assert data["extracurricular"] is True
    assert "과목 종류: eClass 비교과" in text


def test_course_labels_unknown_when_not_given() -> None:
    data = attendance_data("1", "과목", [], [], [], NOW)

    assert data["course_labels"] == []
    assert data["extracurricular"] is None
