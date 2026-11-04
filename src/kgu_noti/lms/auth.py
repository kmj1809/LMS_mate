"""LMS 로그인: 사용자가 브라우저에서 직접 로그인하고, 그 세션(쿠키)을 파일로 저장한다.

비밀번호는 프로그램이 전혀 다루지 않는다.
"""

from playwright.sync_api import TimeoutError as PlaywrightTimeoutError
from playwright.sync_api import sync_playwright

from kgu_noti.config import LMS_BASE_URL, STATE_FILE
from kgu_noti.lms.browser import launch_browser, open_context
from kgu_noti.lms.parsing.links import is_login_url


def login() -> None:
    """브라우저 창을 띄워 로그인을 기다린 뒤 세션을 STATE_FILE에 저장한다."""
    with sync_playwright() as playwright:
        browser = launch_browser(playwright, headless=False)
        context = open_context(browser)
        page = context.new_page()
        try:
            page.goto(LMS_BASE_URL, wait_until="domcontentloaded")
        except PlaywrightTimeoutError:
            # 창은 열어 둔 채로, 사용자가 직접 주소를 열어 로그인할 수 있게 한다.
            print(
                f"LMS 페이지가 제때 열리지 않았습니다. 브라우저 주소창에 {LMS_BASE_URL} 을 직접 입력해 보세요."
            )

        input("열린 브라우저에서 LMS 로그인을 마친 뒤, 여기서 Enter를 누르세요... ")

        if is_login_url(page.url):
            print(
                "아직 로그인 페이지에 있습니다. 로그인이 안 됐을 수 있으니 확인해 주세요."
            )

        STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
        context.storage_state(path=STATE_FILE)
        STATE_FILE.chmod(0o600)  # 본인 계정만 읽을 수 있게
        browser.close()

    print(f"로그인 세션을 저장했습니다: {STATE_FILE}")
