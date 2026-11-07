"""강의계획서 받기.

저장: <과목>/강의계획서/강의계획서.pdf(뷰어 저장 실패 시 .html), 강의계획서.txt
"""

from pathlib import Path

from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import TimeoutError as PlaywrightTimeoutError

from lms_mate.config import DOWNLOAD_TIMEOUT_MS
from lms_mate.lms.client import LmsClient
from lms_mate.lms.parsing.links import PageLink, find_syllabus_url

# 강의계획서 내용이 다 뜰 때까지 기다리는 최대 시간(밀리초)
SYLLABUS_WAIT_MS = 20_000

# 강의계획서 뷰어(Crownix) 상단 툴바의 '저장' 버튼과 그 아래 'PDF' 항목.
# 사람이 저장 버튼 → PDF를 누르는 것과 같은 동작으로, 학사시스템이 만든 원본 PDF를 받는다.
SAVE_BUTTON = "#crownix-toolbar-save button"
PDF_BUTTON = "#crownix-toolbar-pdf button"
BUTTON_TIMEOUT_MS = 10_000  # 버튼이 없을 때 오래 기다리지 않도록


def save_syllabus(
    client: LmsClient, course_html: str, links: list[PageLink], folder: Path
) -> None:
    """과목 페이지에서 강의계획서 주소를 찾아 PDF와 txt로 저장한다."""
    pdf_file = folder / "강의계획서.pdf"
    text_file = folder / "강의계획서.txt"
    if pdf_file.exists() and text_file.exists():
        return

    url = _find_syllabus_url(client, course_html, links)
    if url is None:
        print("  ! 강의계획서 링크를 찾지 못했습니다.")
        return

    client.open(url)
    try:
        # 강의계획서는 처음에 'Loading'만 보이고 내용을 나중에 불러오므로, 통신이 멈출 때까지 기다린다.
        client.page.wait_for_load_state("networkidle", timeout=SYLLABUS_WAIT_MS)
    except PlaywrightTimeoutError:
        print("  ! 강의계획서가 늦게 열려 일부만 저장될 수 있습니다.")

    folder.mkdir(parents=True, exist_ok=True)
    # txt는 다음 단계(AI 요약)에 쓰려고 글자만 따로 저장한다.
    text_file.write_text(client.page.inner_text("body"), encoding="utf-8")

    html_file = folder / "강의계획서.html"
    if _download_pdf(client, pdf_file):
        html_file.unlink(missing_ok=True)  # 예전 방식으로 저장했던 HTML은 PDF로 대체
        print("  강의계획서 저장 (PDF)")
    else:
        html_file.write_text(client.page.content(), encoding="utf-8")
        print("  ! 강의계획서 PDF 저장에 실패해 HTML로 저장했습니다.")


def _find_syllabus_url(
    client: LmsClient, course_html: str, links: list[PageLink]
) -> str | None:
    url = find_syllabus_url(course_html)
    if url is not None:
        return url
    # 과목 페이지에 바로 없으면 '강의계획서' 메뉴를 한 번 따라가 본다.
    menu = next((link for link in links if "강의계획서" in link.text), None)
    if menu is None or not menu.href.startswith("http"):
        return None
    client.open(menu.href)
    return find_syllabus_url(client.page.content()) or client.page.url


def _download_pdf(client: LmsClient, pdf_file: Path) -> bool:
    """열려 있는 강의계획서 뷰어에서 저장 → PDF를 눌러 내려받는다. 성공하면 True."""
    try:
        client.page.click(SAVE_BUTTON, timeout=BUTTON_TIMEOUT_MS)
        with client.page.expect_download(timeout=DOWNLOAD_TIMEOUT_MS) as download_info:
            client.page.click(PDF_BUTTON, timeout=BUTTON_TIMEOUT_MS)
        download_info.value.save_as(pdf_file)
    except PlaywrightError:  # 버튼이 없거나(시간 초과 포함) 다운로드가 안 된 경우
        return False
    return True
