"""공지사항 게시판 받기.

저장: <과목>/공지사항/<글번호>_<제목>/본문.md, 첨부파일들
"""

from pathlib import Path

from kgu_noti.config import MAX_BOARD_PAGES
from kgu_noti.lms import scripts
from kgu_noti.lms.client import LmsClient
from kgu_noti.lms.parsing.links import (
    PageLink,
    find_pluginfile_urls,
    get_query_param,
    is_board_article,
    is_board_page,
)
from kgu_noti.lms.parsing.names import sanitize_filename


def save_board(client: LmsClient, board_id: str, board: PageLink, folder: Path) -> None:
    """게시판 목록의 모든 페이지를 넘기며 글을 모은 뒤, 글마다 저장한다."""
    articles: dict[str, PageLink] = {}  # 글번호(bwid) -> 링크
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
    for bwid, article in articles.items():
        client.run_safely(save_article, article, bwid, folder)


def save_article(client: LmsClient, article: PageLink, bwid: str, folder: Path) -> None:
    """게시글 하나의 본문과 첨부파일을 저장한다. 이미 저장한 글은 건너뛴다."""
    title = article.text or "제목없음"
    article_dir = folder / sanitize_filename(f"{bwid}_{title}")
    body_file = article_dir / "본문.md"
    if body_file.exists():
        return

    client.open(article.href)
    text = client.page.evaluate(scripts.ARTICLE_TEXT)
    page_html = client.page.content()

    article_dir.mkdir(parents=True, exist_ok=True)
    for file_url in find_pluginfile_urls(page_html):
        client.download_file(file_url, article_dir)

    # 첨부파일까지 받은 뒤 본문을 쓴다. (중간에 실패하면 다음 실행 때 다시 시도)
    body_file.write_text(
        f"# {title}\n\n원본: {article.href}\n\n{text}\n", encoding="utf-8"
    )
    print(f"    + 공지: {title}")
