"""names.py 테스트. 과목명·교수명·파일명은 모두 예시 값이다."""

from lms_mate.config import LMS_BASE_URL
from lms_mate.lms.parsing.names import (
    article_folder_name,
    clean_course_name,
    course_folder_name,
    filename_from_content_disposition,
    filename_from_url,
    sanitize_filename,
)


def test_sanitize_filename_replaces_invalid_characters() -> None:
    assert sanitize_filename('1주차: 소개/개요 "중요"?') == "1주차_ 소개_개요 _중요__"


def test_sanitize_filename_never_returns_empty() -> None:
    assert sanitize_filename("  ...  ") == "제목없음"


def test_clean_course_name() -> None:
    assert clean_course_name("강좌: 자료구조 | 경기대학교") == "자료구조"
    assert clean_course_name("자료구조") == "자료구조"


def test_course_folder_name_drops_code_and_adds_professor() -> None:
    assert course_folder_name("자료구조 (AB123_0001)", "홍길동") == "자료구조_홍길동"
    assert course_folder_name("자료구조 (AB123_0001)", None) == "자료구조"
    assert course_folder_name("학습법 특강", "관리자 / 교수학습개발센터") == (
        "학습법 특강_관리자 _ 교수학습개발센터"
    )


def test_filename_from_url_decodes_korean() -> None:
    url = f"{LMS_BASE_URL}/pluginfile.php/1/mod_ubfile/content/0/%EA%B0%95%EC%9D%98.pdf"
    assert filename_from_url(url) == "강의.pdf"


def test_filename_from_content_disposition() -> None:
    assert (
        filename_from_content_disposition(
            "attachment; filename*=UTF-8''%EA%B0%95%EC%9D%98.pdf"
        )
        == "강의.pdf"
    )
    mojibake = "강의.pptx".encode().decode("latin-1")
    assert (
        filename_from_content_disposition(f'attachment; filename="{mojibake}"')
        == "강의.pptx"
    )
    assert filename_from_content_disposition(None) is None


def test_article_folder_name() -> None:
    assert article_folder_name(1, "예시제목", "09-06") == "1_예시제목_09-06"
    assert article_folder_name(3, "과제/제출", None) == "3_과제_제출"


def test_article_folder_name_keeps_date_when_title_is_long() -> None:
    name = article_folder_name(12, "가" * 200, "11-30")
    assert name.startswith("12_") and name.endswith("_11-30")
