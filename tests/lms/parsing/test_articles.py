"""articles.py 테스트. 작성자·날짜는 예시 값이다."""

from lms_mate.lms.parsing.articles import find_posted_month_day


def test_find_posted_month_day() -> None:
    text = "성적 평가 방법\n작성자 : 홍길동 작성일 : 2026-09-08 11:05 조회수 : 170"
    assert find_posted_month_day(text) == "09-08"


def test_find_posted_month_day_pads_single_digit() -> None:
    assert find_posted_month_day("작성일: 2026-9-6") == "09-06"


def test_find_posted_month_day_missing() -> None:
    assert find_posted_month_day("본문만 있는 글") is None
