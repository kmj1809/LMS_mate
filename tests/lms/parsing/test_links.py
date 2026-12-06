"""links.py 테스트. 과목·게시글 번호와 파일명은 모두 실제와 상관없는 예시 값이다."""

from lms_mate.config import LMS_BASE_URL, SYLLABUS_HOST
from lms_mate.lms.parsing.links import (
    LinkKind,
    classify_link,
    extract_course_ids,
    find_pluginfile_urls,
    find_syllabus_url,
    is_blocked_url,
    is_board_article,
    is_board_page,
    is_login_url,
)

LMS = LMS_BASE_URL
ATTACHMENT_URL = (
    f"{LMS}/pluginfile.php/111/mod_ubboard/attachment/222/"
    "%EC%98%88%EC%8B%9C%20%EC%9E%90%EB%A3%8C.pdf?forcedownload=1"  # '예시 자료.pdf'
)


def test_extract_course_ids_dedupes_in_order() -> None:
    hrefs = [
        f"{LMS}/course/view.php?id=1001",
        f"{LMS}/mod/ubboard/view.php?id=2001",
        f"{LMS}/course/view.php?id=1002",
        f"{LMS}/course/view.php?id=1001#section-1",
    ]
    assert extract_course_ids(hrefs) == ["1001", "1002"]


def test_classify_link() -> None:
    assert classify_link(f"{LMS}/mod/ubboard/view.php?id=2001") == LinkKind.BOARD
    assert classify_link(f"{LMS}/mod/ubfile/view.php?id=4001") == LinkKind.MATERIAL
    assert classify_link(f"{LMS}/mod/resource/view.php?id=4002") == LinkKind.MATERIAL
    assert classify_link(f"{LMS}/mod/folder/view.php?id=4004") == LinkKind.MATERIAL
    assert classify_link(ATTACHMENT_URL) == LinkKind.FILE
    assert classify_link(f"{LMS}/mod/vod/view.php?id=4003") is None


def test_board_article_and_page_links() -> None:
    assert is_board_article(f"{LMS}/mod/ubboard/article.php?id=2001&bwid=3001")
    assert not is_board_article(f"{LMS}/mod/ubboard/view.php?id=2001")
    assert is_board_page(f"{LMS}/mod/ubboard/view.php?id=2001&page=2", "2001")
    assert not is_board_page(f"{LMS}/mod/ubboard/view.php?id=9999&page=2", "2001")


def test_login_and_blocked_urls() -> None:
    assert is_login_url(f"{LMS}/login/index.php")
    assert not is_login_url(f"{LMS}/course/view.php?id=1001")
    assert is_blocked_url("http://www.example.ac.kr/paper/etc/security1.html")


def test_find_syllabus_url_unescapes_html() -> None:
    syllabus = f"http://{SYLLABUS_HOST}/syllabus.jsp?year=2026&hakgi=10&gwamok_no=0001"
    page = f'<a href="{syllabus.replace("&", "&amp;")}">강의계획서</a>'
    assert find_syllabus_url(page) == syllabus
    assert find_syllabus_url("<p>없음</p>") is None


def test_find_pluginfile_urls_keeps_only_activity_files() -> None:
    page = f"""
        <img src="{LMS}/pluginfile.php/5/user/icon/f1">
        <a href="{ATTACHMENT_URL.replace("&", "&amp;")}">첨부</a>
        <a href="{ATTACHMENT_URL}">같은 첨부</a>
    """
    assert find_pluginfile_urls(page) == [ATTACHMENT_URL]
