"""전체 수집 흐름: 과목 목록 → 과목마다 강의계획서·공지사항·강의자료 받기.

저장 구조 (<과목> = <과목명>_<교수명>):
    <저장폴더>/<과목>/강의계획서/  → collectors/syllabus.py
    <저장폴더>/<과목>/공지사항/    → collectors/notices.py
    <저장폴더>/<과목>/자료/<주차>/ → collectors/materials.py
    <저장폴더>/<과목>/출석현황.md, data.json → collectors/attendance.py
"""

from pathlib import Path

from playwright.sync_api import BrowserContext

from kgu_noti.config import LMS_BASE_URL
from kgu_noti.lms import scripts
from kgu_noti.lms.client import LmsClient
from kgu_noti.lms.collectors.attendance import (
    read_course_page_attendance,
    save_attendance,
)
from kgu_noti.lms.collectors.materials import save_material
from kgu_noti.lms.collectors.notices import save_board
from kgu_noti.lms.collectors.syllabus import save_syllabus
from kgu_noti.lms.parsing.links import (
    LinkKind,
    PageLink,
    classify_link,
    extract_course_ids,
    get_query_param,
)
from kgu_noti.lms.parsing.materials import prefer_pdf
from kgu_noti.lms.parsing.names import (
    clean_course_name,
    course_folder_name,
    sanitize_filename,
)


class LmsFetcher:
    def __init__(self, context: BrowserContext, save_dir: Path) -> None:
        self.client = LmsClient(context, save_dir)
        self.save_dir = save_dir
        self._professors: dict[str, str] = {}  # 과목 id -> 교수명 (메인 화면에서 읽음)

    def fetch_all(self, course_ids: list[str] | None = None) -> None:
        """course_ids가 없으면 메인 화면에 보이는 모든 과목을 받는다."""
        # LMS 메뉴의 '한국어' 선택과 같다. 세션 언어가 영어로 잡혀 있어도 과목명·주차명이 한국어로 나온다.
        self.client.open(f"{LMS_BASE_URL}/?lang=ko")

        # 메인 화면의 과목 카드에서 교수명을 읽어 둔다. (폴더 이름에 사용)
        for card in self.client.page.evaluate(scripts.COURSE_CARDS):
            card_id = get_query_param(card["href"], "id")
            if card_id:
                self._professors[card_id] = card["professor"]

        if not course_ids:
            course_ids = list(self._professors) or extract_course_ids(
                [link.href for link in self.client.collect_links()]
            )
            print(f"메인 화면에서 과목 {len(course_ids)}개를 찾았습니다.")

        for course_id in course_ids:
            self.fetch_course(course_id)

    def fetch_course(self, course_id: str) -> None:
        client = self.client
        client.open(f"{LMS_BASE_URL}/course/view.php?id={course_id}")
        course_name = (
            clean_course_name(client.page.evaluate(scripts.COURSE_NAME))
            or f"과목_{course_id}"
        )
        professor = self._professors.get(course_id)
        course_dir = self.save_dir / course_folder_name(course_name, professor)
        print(f"\n[{course_dir.name}] (id={course_id})")

        client.downloaded.load(course_dir)
        course_html = client.page.content()
        links = client.collect_links()
        # 다른 페이지로 이동하기 전에, 과목 첫 화면의 진도현황과 영상 강의 목록을 읽어 둔다.
        course_page_attendance = read_course_page_attendance(client)
        boards, materials = _split_course_links(links)

        save_syllabus(client, course_html, links, course_dir / "강의계획서")

        for board_id, board in boards.items():
            save_board(client, board_id, board, course_dir / "공지사항")

        # 같은 자료가 PPT·PDF 두 가지로 올라와 있으면 PDF만 받는다.
        chosen = prefer_pdf(materials)
        skipped = len(materials) - len(chosen)
        print(
            f"  강의 자료 {len(chosen)}개 확인 중... (PDF가 있어 건너뛴 PPT {skipped}개)"
        )
        for material in chosen:
            week = sanitize_filename(material.section) if material.section else "기타"
            client.run_safely(save_material, material, course_dir / "자료" / week)

        save_attendance(client, course_id, course_page_attendance, course_dir)


def _split_course_links(
    links: list[PageLink],
) -> tuple[dict[str, PageLink], list[PageLink]]:
    """과목 페이지 링크에서 공지 게시판(게시판 id별)과 강의자료(중복 없이)를 골라낸다.

    과목 본문 안의 링크만 쓴다. (왼쪽 메뉴의 학교 전체 게시판 제외)
    """
    boards: dict[str, PageLink] = {}
    materials: dict[str, PageLink] = {}
    for link in links:
        if not link.in_course:
            continue
        kind = classify_link(link.href)
        if kind == LinkKind.BOARD and "공지" in link.text:
            boards.setdefault(get_query_param(link.href, "id") or link.href, link)
        elif kind == LinkKind.MATERIAL:
            materials.setdefault(link.href, link)
    return boards, list(materials.values())
