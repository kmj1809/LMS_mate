"""schedules.py 테스트: 공지 본문에서 일정 찾기. 과목·이름·주소는 예시 값이다."""

from datetime import date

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
    # 작성일이 없는 글은 2026-12-07을 기준으로 연도를 정한다.
    return extract_schedules_from_article(
        text, title, URL, "예시과목", "예시과목", today=date(2026, 12, 7)
    )


def start_of(line: str) -> str:
    """시험 공지 한 줄에서 찾은 일정의 시작 시각"""
    [schedule] = extract(line, "시험 안내")
    return schedule.start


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


def test_hour_without_ampm_is_afternoon_up_to_seven() -> None:
    # 수업 공지의 '2시'는 새벽이 아니라 오후 2시다. 8시부터는 오전 그대로.
    assert start_of("12월 15일 2시 시험") == "2026-12-15T14:00:00"
    assert start_of("12월 15일 7시 반 시험") == "2026-12-15T19:30:00"
    assert start_of("12월 15일 8시 시험") == "2026-12-15T08:00:00"
    assert start_of("12월 15일 오전 2시 시험") == "2026-12-15T02:00:00"
    assert start_of("12월 15일 12시 시험") == "2026-12-15T12:00:00"


def test_hours_of_length_are_not_times() -> None:
    # '3시간'·'1:1'은 시각이 아니다. 시각이 없으면 오전 9시.
    assert start_of("12월 15일 시험 (3시간)") == "2026-12-15T09:00:00"
    assert start_of("12월 15일 1:1 면담 후 시험") == "2026-12-15T09:00:00"
    assert start_of("12월 15일 시험 14:30 시작") == "2026-12-15T14:30:00"


def test_midnight_24_is_end_of_day() -> None:
    assert start_of("12월 15일 24:00까지 시험 신청") == "2026-12-15T23:59:00"


def test_year_comes_from_posted_date() -> None:
    # 12월에 쓴 공지의 1월은 다음 해, 1월에 쓴 공지의 12월은 지난해.
    december = (
        "작성자 : 홍길동 작성일 : 2026-12-20 10:00 조회수 : 1\n시험은 1월 5일입니다."
    )
    january = "작성자 : 홍길동 작성일 : 2027-01-03 10:00 조회수 : 1\n시험은 12월 20일이었습니다."
    # 작성일이 오늘(12-07)과 멀어도 작성일 기준: 3월 공지의 4월은 같은 해
    march = (
        "작성자 : 홍길동 작성일 : 2026-03-02 10:00 조회수 : 1\n시험은 4월 10일입니다."
    )

    assert start_of(december).startswith("2027-01-05")
    assert start_of(january).startswith("2026-12-20")
    assert start_of(march).startswith("2026-04-10")


def test_date_hint_word_finds_schedule_without_naming_it() -> None:
    # '일시'는 키워드가 아니어서 이름에 붙지 않는다: 제목 키워드(기말)가 붙는다.
    [named] = extract("1. 일시 :12월 11일 금요일 14:00 ~14:50", "기말공사공지")
    # 제목에도 키워드가 없으면 '일정'
    [plain] = extract("이의 확인 기한: 11월 6일까지", "안내")

    assert named.event_title == "기말공사공지"
    assert named.keyword == "기말"
    assert named.start == "2026-12-11T14:00:00"
    assert plain.event_title == "일정: 안내"
