"""schedules.py 테스트: 공지 본문에서 일정 찾기. 과목·이름·주소는 예시 값이다."""

from lms_mate.lms.parsing.schedules import extract_schedules_from_article

URL = "https://lms.example/mod/ubboard/article.php?id=1&bwid=2"

# 실제 공지 모양: 제목 / 글 정보 줄 / 본문 / 이전글·다음글. 본문에는 날짜가 없다.
NOTICE_WITHOUT_DATE = """기말고사 시험범위 공지(수정)
작성자 : 홍길동 작성일 : 2026-12-06 18:35 조회수 : 26

시험범위는 9주차 프로그래밍 언어~ 정보보안까지 입니다

이전글 : 기말고사 공지
2026-12-04
홍길동
목록"""


def extract(text: str, title: str) -> list:
    return extract_schedules_from_article(
        text, title, URL, "예시과목", "예시과목", ref_year=2026
    )


def test_posted_date_and_other_article_dates_are_not_schedules() -> None:
    # 작성일(12-06)과 이전글의 작성일(12-04)을 일정으로 잡으면 안 된다.
    assert extract(NOTICE_WITHOUT_DATE, "기말고사 시험범위 공지(수정)") == []


def test_date_in_body_is_found_with_time() -> None:
    text = (
        "기말고사 안내\n"
        "작성자 : 홍길동 작성일 : 2026-12-01 10:00 조회수 : 3\n"
        "기말고사는 12월 15일 오후 2시에 봅니다.\n"
        "다음글 : 과제 안내\n"
        "2026-12-02"
    )

    [schedule] = extract(text, "기말고사 안내")

    assert schedule.start == "2026-12-15T14:00:00"
    assert schedule.keyword == "기말고사"
    assert schedule.snippet == "기말고사는 12월 15일 오후 2시에 봅니다."


def test_event_title_has_no_course_name_and_keyword_only_once() -> None:
    [same] = extract("시험은 12월 15일입니다.", "기말고사 시험 안내")
    [added] = extract("과제는 11월 20일까지 냅니다.", "공지")

    # 공지 제목에 키워드가 있으면 그대로, 없을 때만 키워드를 앞에 붙인다.
    assert same.event_title == "기말고사 시험 안내"
    assert added.event_title == "과제: 공지"


def test_decimal_number_is_not_a_date() -> None:
    # '6.5~8장'을 6월 5일로 읽으면 안 된다.
    assert extract("과제 분량은 원고지 기준 6.5~8장 정도입니다.", "에세이 과제") == []


def test_dotted_date_needs_weekday() -> None:
    [schedule] = extract("시험은 11.15(금) 10시~12시입니다.", "시험 안내")

    assert schedule.start == "2026-11-15T10:00:00"


def test_hour_range_without_first_si_reads_start_hour() -> None:
    # '9-12시'는 12시가 아니라 9시에 시작한다.
    [schedule] = extract("-일시: 10월 26일 9-12시", "중간고사 관련")

    assert schedule.start == "2026-10-26T09:00:00"
