"""LMS 로그인과 로그인 세션(쿠키) 저장.

두 가지 방식이 있다. (어느 쪽을 쓸지는 설정의 로그인 방식, settings.py)
- 자동 로그인(기본): 운영체제 보관함에 저장한 아이디·비밀번호로 로그인 화면을 채운다.
- 직접 로그인: 사용자가 브라우저에서 로그인하고, 세션만 파일로 저장한다.
  이 방식에서는 프로그램이 비밀번호를 전혀 다루지 않는다.
두 방식 모두 로그인한 세션(쿠키)은 파일로 저장해 다음에 다시 쓴다.
"""

from collections.abc import Callable

from playwright.sync_api import BrowserContext, sync_playwright
from playwright.sync_api import TimeoutError as PlaywrightTimeoutError

from kgu_noti.config import (
    LMS_BASE_URL,
    LMS_LOGIN_URL,
    LOGIN_TIMEOUT_MS,
    STATE_FILE,
)
from kgu_noti.lms.browser import launch_browser, open_context
from kgu_noti.lms.credentials import Credentials, save_credentials
from kgu_noti.lms.errors import LoginFailedError
from kgu_noti.lms.parsing.links import is_login_url


def save_session(context: BrowserContext) -> None:
    """로그인된 브라우저의 세션(쿠키)을 STATE_FILE에 저장한다."""
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    context.storage_state(path=STATE_FILE)
    STATE_FILE.chmod(0o600)  # 본인 계정만 읽을 수 있게


def login(wait_for_user: Callable[[], object]) -> None:
    """브라우저 창을 띄워 사용자가 직접 로그인하기를 기다린 뒤 세션을 저장한다.

    wait_for_user: 사용자가 로그인을 마쳤다고 알릴 때까지 기다리는 함수.
        GUI에서는 '로그인 완료' 버튼을 누를 때까지 기다린다.
    """
    with sync_playwright() as playwright:
        browser = launch_browser(playwright)
        context = open_context(browser)
        page = context.new_page()
        try:
            page.goto(LMS_BASE_URL, wait_until="domcontentloaded")
        except PlaywrightTimeoutError:
            # 창은 열어 둔 채로, 사용자가 직접 주소를 열어 로그인할 수 있게 한다.
            print(
                f"LMS 페이지가 제때 열리지 않았습니다. 브라우저 주소창에 {LMS_BASE_URL} 을 직접 입력해 보세요."
            )

        wait_for_user()

        if is_login_url(page.url):
            print(
                "아직 로그인 페이지에 있습니다. 로그인이 안 됐을 수 있으니 확인해 주세요."
            )

        save_session(context)
        browser.close()

    print(f"로그인 세션을 저장했습니다: {STATE_FILE}")


def log_in_with_password(context: BrowserContext, credentials: Credentials) -> None:
    """로그인 화면에 아이디·비밀번호를 넣고 로그인한 뒤 세션을 저장한다.

    로그인 페이지를 벗어나지 못하면(비밀번호 오류 등) LoginFailedError를 낸다.
    """
    page = context.new_page()
    try:
        page.goto(LMS_LOGIN_URL, wait_until="domcontentloaded")
        page.fill("#username", credentials.username)
        page.fill("#password", credentials.password)
        page.click("button[type=submit]")
        try:
            page.wait_for_url(
                lambda url: not is_login_url(url), timeout=LOGIN_TIMEOUT_MS
            )
        except PlaywrightTimeoutError:
            raise LoginFailedError(
                "자동 로그인에 실패했습니다. 아이디·비밀번호를 확인해 주세요."
            ) from None
        save_session(context)
    finally:
        page.close()


def enable_auto_login(credentials: Credentials) -> None:
    """아이디·비밀번호로 실제로 로그인해 보고, 성공하면 보관함에 저장한다. (자동 로그인 계정 저장)"""
    # 틀린 비밀번호를 저장하지 않도록, 로그인에 성공한 뒤에만 저장한다.
    with sync_playwright() as playwright:
        browser = launch_browser(playwright)
        try:
            log_in_with_password(open_context(browser), credentials)
        finally:
            browser.close()

    save_credentials(credentials)
    print("계정을 저장했습니다. 비밀번호는 운영체제 보관함에 있습니다.")
