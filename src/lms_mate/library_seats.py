"""경기대학교 중앙도서관(수원캠퍼스 1F 창의토론실) 좌석 현황 조회.

kyonggi-library-seat-check의 seat-reader.js 로직을 그대로 내장해,
Playwright로 띄운 경기대 도서관 좌석 현황 창(libgate.kyonggi.ac.kr)에서
TEAM · 휴게석 · PC석의 빈자리 수를 읽어온다.
"""

import queue
import threading
from collections.abc import Callable
from dataclasses import dataclass

from playwright.sync_api import Browser, Page, Playwright, sync_playwright
from playwright.sync_api import Error as PlaywrightError

from lms_mate.lms.browser import launch_browser, open_context

LIBRARY_SEAT_URL = "https://libgate.kyonggi.ac.kr/"

# seat-reader.js (v1.0.0) 로직: 렌더링된 좌석 현황 표에서 TEAM / 휴게석 / PC석 빈자리 수를 읽는다.
SEAT_READER_SCRIPT = r"""
() => {
  const rooms = Object.freeze({
    team: Object.freeze({label: 'TEAM', siteName: '1F 창의토론실_TEAM'}),
    rest: Object.freeze({label: '휴게석', siteName: '1F 창의토론실_휴게석'}),
    pc: Object.freeze({label: 'PC석', siteName: '1F 창의토론실_PC'}),
  });
  const compact = text => String(text ?? '').replace(/\s+/g, '');

  const counts = new Map();
  for (const table of document.querySelectorAll('table')) {
    const rows = Array.from(table.rows);
    const header = rows.find(row => Array.from(row.cells).some(cell =>
      cell.tagName === 'TH' && compact(cell.textContent) === '이용가능'));
    if (!header) continue;
    const columns = Array.from(header.cells, cell => compact(cell.textContent));
    const roomIndex = columns.indexOf('실명');
    const availableIndex = columns.indexOf('이용가능');
    if (roomIndex < 0 || availableIndex < 0) continue;

    for (const row of rows) {
      if (row === header || row.hidden || row.closest('[hidden]')) continue;
      const name = compact(row.cells[roomIndex]?.querySelector('span')?.textContent);
      const match = Object.entries(rooms).find(([, room]) => compact(room.siteName) === name);
      if (!match) continue;
      const id = match[0];
      const raw = compact(row.cells[availableIndex]?.textContent).replace(/석$/, '');
      const count = /^\d+$/.test(raw) ? Number(raw) : NaN;
      counts.set(id, !counts.has(id) && Number.isSafeInteger(count) ? count : null);
    }
  }
  return Object.entries(rooms).map(([id, room]) => ({
    id,
    label: room.label,
    siteName: room.siteName,
    available: counts.get(id) ?? null,
  }));
}
"""


class LibrarySeatError(Exception):
    """도서관 좌석 조회 중 사용자에게 알릴 오류."""


@dataclass(frozen=True)
class SeatAvailability:
    """개별 공간의 빈자리 조회 결과."""

    room_id: str
    label: str
    site_name: str
    available: int | None  # 0이면 만석, None이면 표에서 읽지 못함

    def status_text(self) -> str:
        if self.available is None:
            return "확인 불가"
        if self.available == 0:
            return "만석 (0석)"
        return f"{self.available}석"


def parse_seat_results(raw: object) -> list[SeatAvailability]:
    """JS 평가 결과 배열을 SeatAvailability 리스트로 변환한다."""
    if not isinstance(raw, list):
        raise LibrarySeatError("좌석 현황 데이터를 읽지 못했습니다.")

    items: list[SeatAvailability] = []
    for entry in raw:
        if not isinstance(entry, dict):
            continue
        room_id = str(entry.get("id", ""))
        label = str(entry.get("label", room_id))
        site_name = str(entry.get("siteName", ""))
        avail_raw = entry.get("available")
        available = (
            avail_raw
            if isinstance(avail_raw, int) and not isinstance(avail_raw, bool)
            else None
        )
        items.append(
            SeatAvailability(
                room_id=room_id,
                label=label,
                site_name=site_name,
                available=available,
            )
        )
    if not items:
        raise LibrarySeatError("좌석 현황 항목이 비어 있습니다.")
    return items


def read_seats_from_page(page: Page) -> list[SeatAvailability]:
    """열려 있는 좌석 현황 페이지에서 빈자리 수를 읽는다."""
    try:
        raw = page.evaluate(SEAT_READER_SCRIPT)
    except PlaywrightError as error:
        raise LibrarySeatError(f"좌석 표를 읽는 중 오류가 발생했습니다: {error}") from None
    return parse_seat_results(raw)


class LibrarySeatSession:
    """경기대 도서관 좌석 현황 브라우저 창을 띄워 두고 반복 조회하는 세션.

    Playwright sync API는 브라우저를 만든 같은 스레드에서만 호출해야 하므로,
    전용 데몬 스레드 하나가 브라우저를 소유하고 명령 큐로 요청을 처리한다.
    """

    def __init__(self) -> None:
        self._playwright: Playwright | None = None
        self._browser: Browser | None = None
        self._page: Page | None = None
        self._queue: queue.Queue[
            tuple[Callable[[], object], queue.Queue[tuple[bool, object]]] | None
        ] = queue.Queue()
        self._worker: threading.Thread | None = None
        self._lock = threading.Lock()

    def _ensure_worker(self) -> None:
        with self._lock:
            if self._worker is None or not self._worker.is_alive():
                self._worker = threading.Thread(
                    target=self._worker_loop, name="library-seat-browser", daemon=True
                )
                self._worker.start()

    def _worker_loop(self) -> None:
        while True:
            item = self._queue.get()
            if item is None:
                self._close_on_worker()
                return
            action, reply_q = item
            try:
                reply_q.put((True, action()))
            except Exception as error:  # noqa: BLE001
                reply_q.put((False, error))

    def _run_on_worker(self, action: Callable[[], object]) -> object:
        self._ensure_worker()
        reply_q: queue.Queue[tuple[bool, object]] = queue.Queue(maxsize=1)
        self._queue.put((action, reply_q))
        ok, payload = reply_q.get()
        if not ok:
            assert isinstance(payload, Exception)
            raise payload
        return payload

    def _is_open_on_worker(self) -> bool:
        return self._page is not None and not self._page.is_closed()

    @property
    def is_open(self) -> bool:
        if self._worker is None or not self._worker.is_alive():
            return False
        return bool(self._run_on_worker(self._is_open_on_worker))

    def open_window(self, url: str = LIBRARY_SEAT_URL) -> list[SeatAvailability]:
        """좌석 현황 브라우저 창을 열고 현재 표시된 빈자리를 읽어 반환한다."""

        def _do_open() -> list[SeatAvailability]:
            if not self._is_open_on_worker():
                self._close_on_worker()
                self._playwright = sync_playwright().start()
                self._browser = launch_browser(self._playwright)
                context = open_context(self._browser)
                self._page = context.new_page()
                try:
                    self._page.goto(url, wait_until="domcontentloaded")
                except PlaywrightError:
                    # 창은 열어 두어 사용자가 직접 좌석 현황 화면으로 이동할 수 있게 한다.
                    pass
            assert self._page is not None
            return read_seats_from_page(self._page)

        result = self._run_on_worker(_do_open)
        assert isinstance(result, list)
        return result

    def read_current(self, reload_page: bool = False) -> list[SeatAvailability]:
        """열려 있는 좌석 현황 창에서 빈자리 수를 다시 읽는다."""

        def _do_read() -> list[SeatAvailability]:
            if not self._is_open_on_worker() or self._page is None:
                raise LibrarySeatError(
                    "도서관 좌석 창이 열려 있지 않습니다. 먼저 '좌석 현황 창 열기'를 누르세요."
                )
            if reload_page:
                try:
                    self._page.reload(wait_until="domcontentloaded")
                except PlaywrightError as error:
                    raise LibrarySeatError(
                        f"페이지를 새로고침하지 못했습니다: {error}"
                    ) from None
            return read_seats_from_page(self._page)

        result = self._run_on_worker(_do_read)
        assert isinstance(result, list)
        return result

    def _close_on_worker(self) -> None:
        try:
            if self._browser is not None:
                self._browser.close()
        except PlaywrightError:
            pass
        try:
            if self._playwright is not None:
                self._playwright.stop()
        except PlaywrightError:
            pass
        self._page = None
        self._browser = None
        self._playwright = None

    def close(self) -> None:
        """열어 둔 도서관 브라우저 창과 Playwright를 정리한다."""
        if self._worker is None or not self._worker.is_alive():
            return
        self._run_on_worker(self._close_on_worker)
