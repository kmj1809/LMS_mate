"""로그인·수집에서 공통으로 쓰는 브라우저 실행 설정."""

from pathlib import Path

from playwright.sync_api import Browser, BrowserContext, Playwright
from playwright.sync_api import Error as PlaywrightError

from lms_mate.config import BYPASS_SYSTEM_PROXY, PAGE_TIMEOUT_MS
from lms_mate.lms.errors import BrowserNotInstalledError

# 브라우저 파일이 없을 때 Playwright 오류 메시지에 들어 있는 문구
_BROWSER_MISSING_MESSAGE = "Executable doesn't exist"


def is_browser_missing(error_message: str) -> bool:
    """Playwright 오류가 '브라우저가 설치되지 않음' 때문인지 확인한다."""
    return _BROWSER_MISSING_MESSAGE in error_message


def launch_browser(
    playwright: Playwright, extra_args: list[str] | None = None
) -> Browser:
    """설정에 맞춰 Chromium을 창을 띄워서 실행한다.

    창 없는(headless) 브라우저에는 LMS가 응답하지 않아서 항상 창을 띄운다.
    (2026-11-06 확인: 창 없이는 첫 화면에서 60초 시간 초과, 창을 띄우면 같은 과목을 20초에 받음)

    Chromium이 설치되지 않았으면 BrowserNotInstalledError를 낸다.
    (`uv sync`는 Playwright 패키지만 설치하고, 브라우저는 PC마다 따로 받아야 한다.)
    extra_args: Chromium 실행 옵션을 더 줄 때 (예: 강의 보기의 소리 끄기)
    """
    args = ["--no-proxy-server"] if BYPASS_SYSTEM_PROXY else []
    args += extra_args or []
    try:
        return playwright.chromium.launch(headless=False, args=args)
    except PlaywrightError as error:
        if is_browser_missing(str(error)):
            raise BrowserNotInstalledError() from None
        raise


def open_context(browser: Browser, storage_state: Path | None = None) -> BrowserContext:
    """한국어 화면으로 브라우저 탭 묶음(context)을 연다.

    언어를 지정하지 않으면 LMS가 영어로 표시되어 과목명·주차명이 영어로 저장된다.
    """
    context = browser.new_context(
        storage_state=storage_state, locale="ko-KR", timezone_id="Asia/Seoul"
    )
    context.set_default_timeout(PAGE_TIMEOUT_MS)
    return context
