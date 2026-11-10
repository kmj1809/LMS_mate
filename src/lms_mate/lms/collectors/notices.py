"""공지사항 게시판 받기.

저장: <과목>/공지사항/<공지번호>_<제목>_<MM-DD>/본문.md, 첨부파일들
공지번호는 게시판에 올라온 순서다. (가장 오래된 글이 1)
"""

<<<<<<< HEAD
=======
import json
>>>>>>> b1bdca7 (first_try)
from pathlib import Path

from lms_mate.config import MAX_BOARD_PAGES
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
<<<<<<< HEAD

BODY_FILENAME = "본문.md"
=======
from lms_mate.lms.parsing.schedules import (
    NoticeSchedule,
    extract_schedules_from_article,
    schedules_to_data,
)

BODY_FILENAME = "본문.md"
SCHEDULES_FILENAME = "공지일정.json"

>>>>>>> b1bdca7 (first_try)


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
<<<<<<< HEAD
) -> None:
    """게시글 하나의 본문과 첨부파일을 '<공지번호>_<제목>_<MM-DD>' 폴더에 저장한다."""
=======
) -> list[NoticeSchedule]:
    """게시글 하나의 본문과 첨부파일을 '<공지번호>_<제목>_<MM-DD>' 폴더에 저장하고 일정을 감지한다."""
>>>>>>> b1bdca7 (first_try)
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
<<<<<<< HEAD
=======

    # 공지사항 본문에서 일정 감지
    course_name = folder.parent.name
    schedules = extract_schedules_from_article(
        text=text,
        notice_title=title,
        notice_url=article.href,
        course_id=folder.parent.name,
        course_name=course_name,
    )
    if schedules:
        for s in schedules:
            print(f"      📅 공지 일정 감지: [{s.keyword}] {s.start.replace('T', ' ')} - {title}")
        _append_schedules(folder.parent / SCHEDULES_FILENAME, schedules)

    return schedules


def _append_schedules(filepath: Path, new_schedules: list[NoticeSchedule]) -> None:
    """공지일정.json에 새 일정을 중복 없이 병합하여 저장한다."""
    existing_list = []
    if filepath.exists():
        try:
            existing_list = json.loads(filepath.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            existing_list = []

    seen = {(item.get("notice_url"), item.get("start"), item.get("keyword")) for item in existing_list}
    for s in new_schedules:
        key = (s.notice_url, s.start, s.keyword)
        if key not in seen:
            seen.add(key)
            existing_list.append(
                {
                    "course_id": s.course_id,
                    "course_name": s.course_name,
                    "notice_title": s.notice_title,
                    "notice_url": s.notice_url,
                    "event_title": s.event_title,
                    "start": s.start,
                    "end": s.end,
                    "keyword": s.keyword,
                    "snippet": s.snippet,
                }
            )

    filepath.write_text(json.dumps(existing_list, ensure_ascii=False, indent=2), encoding="utf-8")

>>>>>>> b1bdca7 (first_try)
