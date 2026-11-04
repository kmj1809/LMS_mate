"""LMS 접속 공통 동작: 페이지 열기, 파일 받기, 이미 받은 파일 기록."""

import json
import time
from collections.abc import Callable
from pathlib import Path

from playwright.sync_api import APIResponse, BrowserContext
from playwright.sync_api import Error as PlaywrightError

from kgu_noti.config import (
    DOWNLOAD_TIMEOUT_MS,
    LMS_BASE_URL,
    REQUEST_DELAY_SECONDS,
    SKIP_FILE_EXTENSIONS,
)
from kgu_noti.lms import scripts
from kgu_noti.lms.errors import BlockedError, SessionExpiredError
from kgu_noti.lms.parsing.links import PageLink, is_blocked_url, is_login_url
from kgu_noti.lms.parsing.names import (
    filename_from_content_disposition,
    filename_from_url,
)


class DownloadIndex:
    """과목 폴더의 .downloaded.json에 이미 받은 주소를 기록해, 다음 실행 때 다시 받지 않게 한다."""

    def __init__(self) -> None:
        self._urls: set[str] = set()
        self._file: Path | None = None

    def load(self, course_dir: Path) -> None:
        """과목 폴더의 기록을 읽는다. 과목이 바뀔 때마다 호출한다."""
        self._file = course_dir / ".downloaded.json"
        if self._file.exists():
            self._urls = set(json.loads(self._file.read_text(encoding="utf-8")))
        else:
            self._urls = set()

    def __contains__(self, url: str) -> bool:
        return url in self._urls

    def add(self, url: str) -> None:
        self._urls.add(url)
        if self._file is not None:
            self._file.parent.mkdir(parents=True, exist_ok=True)
            self._file.write_text(
                json.dumps(sorted(self._urls), ensure_ascii=False, indent=2),
                encoding="utf-8",
            )


class LmsClient:
    """브라우저 탭 하나로 LMS 페이지를 열고 파일을 받는다. 수집 코드(collectors)가 함께 쓴다."""

    def __init__(self, context: BrowserContext, save_dir: Path) -> None:
        self.context = context
        self.page = context.new_page()
        self.save_dir = save_dir
        self.downloaded = DownloadIndex()

    # ---------- 페이지 열기 ----------

    def _check_url(self, url: str) -> None:
        if is_blocked_url(url):
            raise BlockedError(f"학교 보안 시스템이 접속을 차단했습니다: {url}")
        if url.startswith(LMS_BASE_URL) and is_login_url(url):
            raise SessionExpiredError("로그인 세션이 만료되었습니다.")

    def open(self, url: str) -> None:
        """탭에서 페이지를 연다. 세션 만료·차단이면 오류를 낸다."""
        time.sleep(REQUEST_DELAY_SECONDS)
        self.page.goto(url, wait_until="domcontentloaded")
        self._check_url(self.page.url)

    def get(self, url: str) -> APIResponse:
        """브라우저 세션(쿠키)을 그대로 써서 주소를 요청한다. (파일 받기용)"""
        time.sleep(REQUEST_DELAY_SECONDS)
        response = self.context.request.get(url, timeout=DOWNLOAD_TIMEOUT_MS)
        self._check_url(response.url)
        return response

    def collect_links(self) -> list[PageLink]:
        """지금 열린 페이지의 링크를 모두 모은다."""
        return [PageLink(**item) for item in self.page.evaluate(scripts.COLLECT_LINKS)]

    # ---------- 파일 받기 ----------

    def download_file(self, url: str, folder: Path) -> None:
        """첨부파일 주소 하나를 받아 folder에 저장한다. 이미 받았거나 동영상이면 건너뛴다."""
        if url in self.downloaded:
            return
        name = filename_from_url(url)
        if Path(name).suffix.lower() in SKIP_FILE_EXTENSIONS:
            print(f"    - 건너뜀(동영상): {name}")
            return
        response = self.get(url)
        if not response.ok:
            print(f"  ! 파일 응답 코드 {response.status}: {url}")
            return
        self.save_response(response, folder)
        self.downloaded.add(url)

    def save_response(self, response: APIResponse, folder: Path) -> None:
        """응답 본문을 서버가 알려준 파일명(없으면 주소의 파일명)으로 저장한다."""
        name = filename_from_content_disposition(
            response.headers.get("content-disposition")
        ) or filename_from_url(response.url)
        path = folder / name
        if path.exists():
            return
        folder.mkdir(parents=True, exist_ok=True)
        path.write_bytes(response.body())
        print(f"    + 파일: {path.relative_to(self.save_dir)}")

    # ---------- 오류 처리 ----------

    def run_safely(
        self, func: Callable[..., None], link: PageLink, *args: object
    ) -> None:
        """항목 하나가 실패해도 나머지는 계속 받도록 오류를 출력만 한다.

        세션 만료·차단은 계속해도 소용없으므로 그대로 위로 올린다.
        """
        try:
            func(self, link, *args)
        except (SessionExpiredError, BlockedError):
            raise
        except (PlaywrightError, OSError) as error:
            print(f"  ! 실패: {link.text or link.href} ({error})")
