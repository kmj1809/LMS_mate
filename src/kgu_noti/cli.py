"""명령줄 진입점 (`uv run kgu-noti ...`).

사용법:
    uv run kgu-noti login                     # 브라우저에서 직접 로그인 (처음 한 번, 세션 만료 시)
    uv run kgu-noti auto-login on             # 자동 로그인 켜기 (아이디·비밀번호를 운영체제 보관함에 저장)
    uv run kgu-noti auto-login off            # 자동 로그인 끄기 (보관함에서 삭제)
    uv run kgu-noti fetch                     # 메인 화면의 모든 과목 자료 받기
    uv run kgu-noti fetch --course 12345      # 특정 과목만 (course/view.php?id= 뒤의 숫자)
    uv run kgu-noti fetch --headless          # 브라우저 창 없이 실행 (LMS가 응답하지 않을 수 있음)

GUI(`uv run kgu-noti-gui`, gui.py)도 이 파일의 fetch·friendly_errors를 그대로 쓴다.
"""

import argparse
import getpass
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from keyring.errors import KeyringError
from playwright.sync_api import sync_playwright

from kgu_noti.config import DEFAULT_SAVE_DIR, STATE_FILE
from kgu_noti.lms.auth import enable_auto_login, log_in_with_password, login
from kgu_noti.lms.browser import launch_browser, open_context
from kgu_noti.lms.credentials import (
    Credentials,
    delete_credentials,
    load_credentials,
)
from kgu_noti.lms.errors import (
    BlockedError,
    BrowserNotInstalledError,
    LoginFailedError,
    SessionExpiredError,
)
from kgu_noti.lms.fetcher import LmsFetcher


def fetch(course_ids: list[str] | None, save_dir: Path, headless: bool) -> None:
    """저장된 세션(쿠키)으로 자료를 받는다.

    자동 로그인을 켰다면, 세션이 없거나 만료됐을 때 저장된 아이디·비밀번호로 다시 로그인한다.
    """
    credentials = load_credentials()
    if not STATE_FILE.exists() and credentials is None:
        raise SystemExit(
            "저장된 로그인 세션이 없습니다. 먼저 `uv run kgu-noti login`을 실행하세요."
        )

    with sync_playwright() as playwright:
        browser = launch_browser(playwright, headless=headless)
        context = open_context(
            browser, storage_state=STATE_FILE if STATE_FILE.exists() else None
        )
        try:
            if not STATE_FILE.exists() and credentials is not None:
                print("저장된 세션이 없어 자동 로그인합니다.")
                log_in_with_password(context, credentials)
            try:
                LmsFetcher(context, save_dir).fetch_all(course_ids)
            except SessionExpiredError:
                if credentials is None:
                    raise SystemExit(
                        "로그인 세션이 만료되었습니다. `uv run kgu-noti login`을 다시 실행하세요."
                    ) from None
                # 다시 로그인한 뒤 처음부터 돈다. 이미 받은 파일·글은 건너뛰므로 이어받기와 같다.
                print("\n로그인 세션이 만료되어 자동 로그인 후 이어서 받습니다.")
                log_in_with_password(context, credentials)
                LmsFetcher(context, save_dir).fetch_all(course_ids)
        except LoginFailedError as error:
            raise SystemExit(
                f"{error}\n비밀번호를 바꿨다면 `uv run kgu-noti auto-login on`을 다시 실행하세요."
            ) from None
        except BlockedError as error:
            raise SystemExit(
                f"{error}\n`--headless` 없이(브라우저 창을 띄워) 다시 시도해 보세요."
            )
        finally:
            browser.close()

    print(f"\n완료: {save_dir}")


def set_auto_login(turn_on: bool) -> None:
    """자동 로그인을 켜거나 끈다."""
    if not turn_on:
        delete_credentials()
        print("자동 로그인을 껐습니다. 보관함의 비밀번호를 삭제했습니다.")
        return
    username = input("LMS 아이디: ").strip()
    password = getpass.getpass("LMS 비밀번호 (입력해도 화면에 보이지 않습니다): ")
    try:
        enable_auto_login(Credentials(username, password))
    except LoginFailedError as error:
        raise SystemExit(f"{error}\n자동 로그인은 켜지지 않았습니다.") from None


def wait_for_enter() -> None:
    """명령줄에서 직접 로그인할 때, 사용자가 Enter를 누를 때까지 기다린다."""
    input("열린 브라우저에서 LMS 로그인을 마친 뒤, 여기서 Enter를 누르세요... ")


@contextmanager
def friendly_errors() -> Iterator[None]:
    """설치·환경 문제로 난 오류를 사용자가 할 일을 알려 주는 메시지(SystemExit)로 바꾼다."""
    try:
        yield
    except KeyringError as error:
        raise SystemExit(
            f"운영체제 비밀번호 보관함을 쓸 수 없습니다: {error}\n"
            "직접 로그인을 사용해 주세요."
        ) from None
    except BrowserNotInstalledError:
        raise SystemExit(
            "Playwright용 브라우저가 이 PC에 설치되어 있지 않습니다.\n"
            "먼저 `uv run playwright install chromium`을 실행한 뒤 다시 시도하세요."
        ) from None


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="kgu-noti", description="경기대학교 LMS 도우미"
    )
    commands = parser.add_subparsers(dest="command", required=True)

    commands.add_parser("login", help="브라우저에서 직접 로그인하고 세션을 저장")

    auto_login_parser = commands.add_parser(
        "auto-login", help="자동 로그인 켜기·끄기 (기본은 꺼짐)"
    )
    auto_login_parser.add_argument(
        "switch",
        choices=["on", "off"],
        help="on: 아이디·비밀번호를 운영체제 보관함에 저장 / off: 보관함에서 삭제",
    )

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
    with friendly_errors():
        if args.command == "login":
            login(wait_for_user=wait_for_enter)
        elif args.command == "auto-login":
            set_auto_login(args.switch == "on")
        elif args.command == "fetch":
            fetch(args.course, args.out, args.headless)
