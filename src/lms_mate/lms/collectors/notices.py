"""공지사항 게시판 받기와, 받아 둔 공지에서 일정 찾기.

저장: <과목>/공지사항/<공지번호>_<제목>_<MM-DD>/본문.md, 첨부파일들
공지번호는 게시판에 올라온 순서다. (가장 오래된 글이 1)

공지 일정(<과목>/공지일정.json)은 글을 받을 때 만들지 않고, 자료 받기가 끝날 때마다
받아 둔 본문.md 전체에서 처음부터 다시 만든다. (rebuild_all_notice_schedules)
일정 찾는 규칙을 고쳐도 예전에 받은 공지까지 바로 반영되고, 잘못 찾았던 일정도 남지 않는다.
"""

import json
from pathlib import Path

from lms_mate.config import MAX_BOARD_PAGES, NOTICES_SCHEDULES_FILENAME
from lms_mate.lms import scripts
from lms_mate.lms.client import LmsClient
from lms_mate.lms.parsing.articles import find_posted_month_day
from lms_mate.lms.parsing.links import (
    PageLink,
    find_pluginfile_urls,
    get_query_param,
    is_board_article,
    is_board_page,
)
from lms_mate.lms.parsing.names import article_folder_name
from lms_mate.lms.parsing.schedules import (
    NoticeSchedule,
    extract_schedules_from_article,
    schedules_to_data,
)

BODY_FILENAME = "본문.md"
NOTICES_FOLDER = "공지사항"
SCHEDULES_FILENAME = NOTICES_SCHEDULES_FILENAME


def save_board(client: LmsClient, board_id: str, board: PageLink, folder: Path) -> None:
    """게시판 목록의 모든 페이지를 넘기며 글을 모은 뒤, 글마다 저장한다."""
    articles: dict[str, PageLink] = {}  # 글 주소번호(bwid) -> 링크
    pages_to_visit = [board.href]
    visited: set[str] = set()

    while pages_to_visit and len(visited) < MAX_BOARD_PAGES:
        url = pages_to_visit.pop(0)
        if url in visited:
            continue
        client.open(url)
        visited.add(url)
        for link in client.collect_links():
            if is_board_article(link.href):
                bwid = get_query_param(link.href, "bwid") or link.href
                articles.setdefault(bwid, link)
            elif is_board_page(link.href, board_id) and link.href not in visited:
                pages_to_visit.append(link.href)

    print(f"  {board.text}: 글 {len(articles)}개")
    saved_ids = find_saved_article_ids(folder)
    # 주소번호(bwid)는 글이 올라온 순서대로 커지므로, 작은 것부터 1, 2, 3... 번호를 붙인다.
    for number, bwid in enumerate(sorted(articles, key=bwid_sort_key), start=1):
        if bwid in saved_ids:
            continue
        client.run_safely(save_article, articles[bwid], number, folder)


def bwid_sort_key(bwid: str) -> tuple[int, str]:
    """주소번호를 숫자 크기순으로 정렬하기 위한 키. 숫자가 아니면 맨 뒤로 보낸다."""
    if bwid.isdigit():
        return (int(bwid), "")
    return (1 << 62, bwid)


def find_saved_article_ids(folder: Path) -> set[str]:
    """이미 저장한 글의 주소번호(bwid)를 본문.md의 '원본:' 줄에서 모은다.

    폴더 이름에 날짜가 들어가서 글을 열기 전에는 폴더 이름을 알 수 없으므로,
    폴더 이름 대신 본문.md에 적어 둔 원본 주소로 이미 받은 글인지 판단한다.
    """
    saved: set[str] = set()
    for body_file in folder.glob(f"*/{BODY_FILENAME}"):
        for line in body_file.read_text(encoding="utf-8").splitlines():
            if line.startswith("원본:"):
                bwid = get_query_param(line.removeprefix("원본:").strip(), "bwid")
                if bwid:
                    saved.add(bwid)
                break
    return saved


def save_article(
    client: LmsClient, article: PageLink, number: int, folder: Path
) -> None:
    """게시글 하나의 본문과 첨부파일을 '<공지번호>_<제목>_<MM-DD>' 폴더에 저장한다."""
    title = article.text or "제목없음"
    client.open(article.href)
    text = client.page.evaluate(scripts.ARTICLE_TEXT)
    page_html = client.page.content()

    article_dir = folder / article_folder_name(
        number, title, find_posted_month_day(text)
    )
    article_dir.mkdir(parents=True, exist_ok=True)
    for file_url in find_pluginfile_urls(page_html):
        client.download_file(file_url, article_dir)

    # 첨부파일까지 받은 뒤 본문을 쓴다. (중간에 실패하면 다음 실행 때 다시 시도)
    (article_dir / BODY_FILENAME).write_text(
        f"# {title}\n\n원본: {article.href}\n\n{text}\n", encoding="utf-8"
    )
    print(f"    + 공지: {article_dir.name}")


def split_saved_article(content: str) -> tuple[str, str, str]:
    """저장한 본문.md 글자를 (제목, 원본 주소, 게시글 글자)로 나눈다.

    본문.md 모양: '# 제목' / 빈 줄 / '원본: 주소' / 빈 줄 / 게시글 글자 (save_article이 씀)
    """
    title = ""
    url = ""
    lines = content.splitlines()
    for index, line in enumerate(lines):
        if line.startswith("# ") and not title:
            title = line.removeprefix("# ").strip()
        elif line.startswith("원본:"):
            url = line.removeprefix("원본:").strip()
            return title, url, "\n".join(lines[index + 1 :]).strip()
    return title, url, ""


def rebuild_notice_schedules(course_dir: Path) -> list[NoticeSchedule]:
    """과목 하나의 받아 둔 공지를 모두 다시 읽어 공지일정.json을 처음부터 새로 쓴다.

    LMS에 접속하지 않는다. 받아 둔 공지가 없으면(공지사항 폴더가 없으면) 아무것도 쓰지 않는다.
    """
    notices_dir = course_dir / NOTICES_FOLDER
    if not notices_dir.is_dir():
        return []

    schedules: list[NoticeSchedule] = []
    for body_file in sorted(notices_dir.glob(f"*/{BODY_FILENAME}")):
        title, url, text = split_saved_article(body_file.read_text(encoding="utf-8"))
        schedules += extract_schedules_from_article(
            text=text,
            notice_title=title,
            notice_url=url,
            course_id=course_dir.name,
            course_name=course_dir.name,
        )

    # 일정이 하나도 없어도 빈 목록으로 써서, 예전에 잘못 찾았던 일정을 지운다.
    (course_dir / SCHEDULES_FILENAME).write_text(
        json.dumps(schedules_to_data(schedules), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return schedules


def rebuild_all_notice_schedules(save_dir: Path) -> int:
    """저장 폴더의 모든 과목에서 공지일정.json을 다시 만들고, 찾은 일정 수를 돌려준다."""
    if not save_dir.is_dir():
        return 0
    total = 0
    for course_dir in sorted(save_dir.iterdir()):
        if course_dir.is_dir():
            total += len(rebuild_notice_schedules(course_dir))
    return total
