"""materials.py 테스트. 자료 이름은 모두 예시 값이다."""

from lms_mate.config import LMS_BASE_URL
from lms_mate.lms.parsing.links import PageLink
from lms_mate.lms.parsing.materials import (
    prefer_pdf,
    prefer_pdf_urls,
    strip_format_suffix,
)


def _material(text: str, file_type: str, section: str = "1주차") -> PageLink:
    return PageLink(
        href=f"{LMS_BASE_URL}/mod/ubfile/view.php?id={text}",
        text=text,
        section=section,
        in_course=True,
        file_type=file_type,
    )


def test_strip_format_suffix() -> None:
    assert strip_format_suffix("3장 정렬 (PPT)") == "3장 정렬"
    assert strip_format_suffix("4장 탐색 (PPTX)") == "4장 탐색"
    assert strip_format_suffix("3장 정렬 (pdf)") == "3장 정렬"
    assert strip_format_suffix("강의 소개") == "강의 소개"


def test_prefer_pdf_keeps_only_pdf_when_both_exist() -> None:
    ppt = _material("3장 정렬", "powerpoint")
    pdf = _material("3장 정렬 (PDF)", "pdf")
    intro = _material("강의 소개", "powerpoint")
    assert prefer_pdf([intro, ppt, pdf]) == [intro, pdf]


def test_prefer_pdf_compares_only_within_same_week() -> None:
    ppt_week1 = _material("5장 그래프", "powerpoint", section="1주차")
    pdf_week2 = _material("5장 그래프 (PDF)", "pdf", section="2주차")
    assert prefer_pdf([ppt_week1, pdf_week2]) == [ppt_week1, pdf_week2]


def test_prefer_pdf_urls_drops_ppt_with_same_name() -> None:
    # C프로그래밍 폴더 안 모양 (2026-11-24 확인). 파일 이름은 예시 값이다.
    folder = f"{LMS_BASE_URL}/pluginfile.php/1/mod_folder/content/0"
    urls = [
        f"{folder}/15%EC%9E%A5.pdf?forcedownload=1",  # 15장.pdf
        f"{folder}/15%EC%9E%A5.pptx?forcedownload=1",  # 15장.pptx
        f"{folder}/practice.pptx?forcedownload=1",  # PDF가 없는 PPT
        f"{folder}/code.c?forcedownload=1",
    ]

    assert prefer_pdf_urls(urls) == [urls[0], urls[2], urls[3]]
