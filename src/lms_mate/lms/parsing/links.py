"""링크 정보와 URL 분류·판별, HTML에서 주소 찾기."""

import html
import re
from dataclasses import dataclass
from enum import Enum
from urllib.parse import parse_qs, urlparse

from lms_mate.config import LMS_BASE_URL, SYLLABUS_HOST

_LMS_HOST = urlparse(LMS_BASE_URL).netloc  # 'lms.kyonggi.ac.kr'

# 학사시스템 강의계획서 주소 (gwamok_no=과목번호 가 들어 있음)
_SYLLABUS_URL = re.compile(
    rf"https?://{re.escape(SYLLABUS_HOST)}/[^\"'\s<>]*gwamok_no=[^\"'\s<>]*"
)
# LMS 첨부파일 주소
_PLUGINFILE_URL = re.compile(
    rf"https?://{re.escape(_LMS_HOST)}/pluginfile\.php/[^\"'\s<>]+"
)


@dataclass
class PageLink:
    """페이지에서 모은 링크 하나."""

    href: str
    text: str  # 화면에 보이는 이름
    section: str  # 소속 주차 이름 (없으면 빈 문자열)
    in_course: bool  # 과목 본문의 주차 영역 안에 있는지
    file_type: str = ""  # 자료 아이콘으로 본 파일 종류 (pdf, powerpoint 등)


class LinkKind(Enum):
    BOARD = "board"  # 게시판 (mod/ubboard/view.php)
    MATERIAL = "material"  # 강의 자료 (mod/ubfile, mod/resource, 폴더 mod/folder)
    FILE = "file"  # 바로 받을 수 있는 파일 (pluginfile.php)


def get_query_param(url: str, key: str) -> str | None:
    """URL의 쿼리 파라미터 값을 하나 꺼낸다. 없으면 None."""
    values = parse_qs(urlparse(url).query).get(key)
    return values[0] if values else None


def is_login_url(url: str) -> bool:
    """로그인 페이지로 튕겨났는지(세션 만료) 확인한다."""
    return "login" in urlparse(url).path


def is_blocked_url(url: str) -> bool:
    """학교 보안 시스템이 접속을 막고 안내 페이지로 보냈는지 확인한다."""
    return "/paper/etc/security" in url


def extract_course_ids(hrefs: list[str]) -> list[str]:
    """링크 목록에서 과목 id(course/view.php?id=...)만 중복 없이 순서대로 뽑는다."""
    ids: list[str] = []
    for href in hrefs:
        if "/course/view.php" not in href:
            continue
        course_id = get_query_param(href, "id")
        if course_id and course_id not in ids:
            ids.append(course_id)
    return ids


def classify_link(href: str) -> LinkKind | None:
    """과목 페이지의 링크가 게시판·자료·파일 중 무엇인지 분류한다."""
    path = urlparse(href).path
    if path.endswith("/mod/ubboard/view.php"):
        return LinkKind.BOARD
    # 폴더(mod/folder)는 열면 안에 든 파일 링크가 보이는 페이지라, 자료 안내 페이지처럼 받는다.
    if path.endswith(
        ("/mod/ubfile/view.php", "/mod/resource/view.php", "/mod/folder/view.php")
    ):
        return LinkKind.MATERIAL
    if "/pluginfile.php/" in path:
        return LinkKind.FILE
    return None


def is_board_article(href: str) -> bool:
    """게시글 링크(mod/ubboard/article.php?...&bwid=...)인지 확인한다."""
    return (
        "/mod/ubboard/article.php" in href and get_query_param(href, "bwid") is not None
    )


def is_board_page(href: str, board_id: str) -> bool:
    """같은 게시판의 다른 목록 페이지 링크인지 확인한다."""
    return (
        "/mod/ubboard/view.php" in href
        and get_query_param(href, "id") == board_id
        and get_query_param(href, "page") is not None
    )


def find_syllabus_url(page_html: str) -> str | None:
    """과목 페이지 HTML에서 학사시스템(kutis) 강의계획서 주소를 찾는다."""
    match = _SYLLABUS_URL.search(page_html)
    return html.unescape(match.group(0)) if match else None


def find_pluginfile_urls(page_html: str) -> list[str]:
    """HTML 안에 있는 강의 활동 첨부파일(pluginfile.php) 주소를 중복 없이 모두 찾는다.

    pluginfile 주소는 /pluginfile.php/<번호>/<구성요소>/... 형태다.
    프로필 사진(user)이나 과목 표지(course) 같은 이미지를 빼기 위해
    구성요소가 'mod_'로 시작하는 것(게시판·자료 첨부)만 남긴다.
    """
    urls: list[str] = []
    for match in _PLUGINFILE_URL.finditer(page_html):
        url = html.unescape(match.group(0))
        # 경로를 나누면 ['', 'pluginfile.php', 번호, 구성요소, ...]
        parts = urlparse(url).path.split("/")
        is_activity_file = len(parts) > 3 and parts[3].startswith("mod_")
        if is_activity_file and url not in urls:
            urls.append(url)
    return urls
