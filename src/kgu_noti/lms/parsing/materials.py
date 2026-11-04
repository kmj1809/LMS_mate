"""강의 자료 고르기 (같은 자료가 PPT·PDF로 함께 있을 때)."""

import re

from kgu_noti.lms.parsing.links import PageLink

# 자료 이름 끝의 파일 형식 표시. 예: '3장 정렬 (PPT)', '4장 탐색 (PPTX)'
_FORMAT_SUFFIX = re.compile(r"\s*[(\[]\s*(pptx?|pdf)\s*[)\]]\s*$", re.IGNORECASE)


def strip_format_suffix(name: str) -> str:
    """자료 이름 끝의 '(PPT)', '(PDF)' 같은 형식 표시를 뗀다."""
    return _FORMAT_SUFFIX.sub("", name).strip()


def prefer_pdf(materials: list[PageLink]) -> list[PageLink]:
    """같은 주차에 같은 이름의 자료가 여러 형식으로 있으면 PDF만 남긴다.

    예: '3장 정렬'(PPT)과 '3장 정렬 (PDF)'가 같은 주차에 있으면 PDF만 남는다.
    PDF가 없는 자료는 그대로 둔다. 원래 순서는 유지한다.
    """
    pdf_keys = {
        (m.section, strip_format_suffix(m.text))
        for m in materials
        if m.file_type == "pdf"
    }
    return [
        m
        for m in materials
        if m.file_type == "pdf"
        or (m.section, strip_format_suffix(m.text)) not in pdf_keys
    ]
