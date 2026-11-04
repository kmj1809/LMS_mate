"""로그인·수집에서 공통으로 쓰는 브라우저 실행 설정."""

from pathlib import Path

from playwright.sync_api import Browser, BrowserContext, Playwright

from kgu_noti.config import BYPASS_SYSTEM_PROXY, PAGE_TIMEOUT_MS


def launch_browser(playwright: Playwright, headless: bool) -> Browser:
    """설정에 맞춰 Chromium을 실행한다."""
    args = ["--no-proxy-server"] if BYPASS_SYSTEM_PROXY else []
    return playwright.chromium.launch(headless=headless, args=args)


def open_context(browser: Browser, storage_state: Path | None = None) -> BrowserContext:
    """한국어 화면으로 브라우저 탭 묶음(context)을 연다.

    언어를 지정하지 않으면 LMS가 영어로 표시되어 과목명·주차명이 영어로 저장된다.
    """
    context = browser.new_context(
        storage_state=storage_state, locale="ko-KR", timezone_id="Asia/Seoul"
    )
    context.set_default_timeout(PAGE_TIMEOUT_MS)
    return context
