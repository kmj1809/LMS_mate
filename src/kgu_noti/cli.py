"""명령줄 진입점 (`uv run kgu-noti ...`).

사용법:
    uv run kgu-noti login                     # 브라우저에서 직접 로그인 (처음 한 번, 세션 만료 시)
    uv run kgu-noti fetch                     # 메인 화면의 모든 과목 자료 받기
    uv run kgu-noti fetch --course 12345      # 특정 과목만 (course/view.php?id= 뒤의 숫자)
    uv run kgu-noti fetch --headless          # 브라우저 창 없이 실행 (LMS가 응답하지 않을 수 있음)
"""

import argparse
from pathlib import Path

from playwright.sync_api import sync_playwright

from kgu_noti.config import DEFAULT_SAVE_DIR, STATE_FILE
from kgu_noti.lms.auth import login
from kgu_noti.lms.browser import launch_browser, open_context
from kgu_noti.lms.errors import (
    BlockedError,
    BrowserNotInstalledError,
    SessionExpiredError,
)
from kgu_noti.lms.fetcher import LmsFetcher


def fetch(course_ids: list[str] | None, save_dir: Path, headless: bool) -> None:
    if not STATE_FILE.exists():
        raise SystemExit(
            "저장된 로그인 세션이 없습니다. 먼저 `uv run kgu-noti login`을 실행하세요."
        )

    with sync_playwright() as playwright:
        browser = launch_browser(playwright, headless=headless)
        context = open_context(browser, storage_state=STATE_FILE)
        try:
            LmsFetcher(context, save_dir).fetch_all(course_ids)
        except SessionExpiredError:
            raise SystemExit(
                "로그인 세션이 만료되었습니다. `uv run kgu-noti login`을 다시 실행하세요."
            )
        except BlockedError as error:
            raise SystemExit(
                f"{error}\n`--headless` 없이(브라우저 창을 띄워) 다시 시도해 보세요."
            )
        finally:
            browser.close()

    print(f"\n완료: {save_dir}")


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="kgu-noti", description="경기대학교 LMS 도우미"
    )
    commands = parser.add_subparsers(dest="command", required=True)

    commands.add_parser("login", help="브라우저에서 직접 로그인하고 세션을 저장")

    fetch_parser = commands.add_parser(
        "fetch", help="강의계획서·공지사항·강의자료 받기"
    )
    fetch_parser.add_argument(
        "--course",
        action="append",
        metavar="ID",
        help="과목 id (course/view.php?id= 뒤의 숫자). 여러 번 쓸 수 있고, 생략하면 전체 과목",
    )
    fetch_parser.add_argument(
        "--out",
        type=Path,
        default=DEFAULT_SAVE_DIR,
        help=f"저장 폴더 (기본: {DEFAULT_SAVE_DIR})",
    )
    # 창 없는(headless) 브라우저에는 LMS가 응답하지 않는 경우가 많아, 창을 띄우는 것을 기본으로 한다.
    fetch_parser.add_argument(
        "--headless",
        action="store_true",
        help="브라우저 창 없이 실행 (LMS가 응답하지 않을 수 있음)",
    )

    args = parser.parse_args()
    try:
        if args.command == "login":
            login()
        elif args.command == "fetch":
            fetch(args.course, args.out, args.headless)
    except BrowserNotInstalledError:
        raise SystemExit(
            "Playwright용 브라우저가 이 PC에 설치되어 있지 않습니다.\n"
            "먼저 `uv run playwright install chromium`을 실행한 뒤 다시 시도하세요."
        ) from None
