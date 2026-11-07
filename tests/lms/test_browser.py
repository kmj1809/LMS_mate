"""browser.py 테스트 (브라우저를 실제로 띄우지 않는 부분만)."""

from lms_mate.lms.browser import is_browser_missing

# Windows에서 실제로 나온 Playwright 오류 메시지 첫 줄 (사용자 폴더명은 예시로 바꿈)
MISSING_MESSAGE = (
    "BrowserType.launch: Executable doesn't exist at "
    r"C:\Users\user\AppData\Local\ms-playwright\chromium-1248\chrome-win64\chrome.exe"
)


def test_is_browser_missing() -> None:
    assert is_browser_missing(MISSING_MESSAGE)
    assert not is_browser_missing("BrowserType.launch: Timeout 30000ms exceeded.")
