"""경기대학교 중앙도서관(수원캠퍼스 1F 창의토론실) 좌석 현황 조회.

kyonggi-library-seat-check의 seat-reader.js 로직을 그대로 내장해,
Playwright로 띄운 경기대 도서관 좌석 현황 창(libgate.kyonggi.ac.kr)에서
TEAM · 휴게석 · PC석의 빈자리 수를 읽어온다.
"""

import json
import queue
import re
import subprocess
import sys
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

import keyring
from keyring.errors import KeyringError, PasswordDeleteError
from playwright.sync_api import (
    Browser,
    BrowserContext,
    Page,
    Playwright,
    sync_playwright,
)
from playwright.sync_api import Error as PlaywrightError

from lms_mate.config import KEYRING_SERVICE
from lms_mate.lms.browser import launch_browser, open_context
from lms_mate.ntfy import cancel_phone_push, send_phone_push

LIBRARY_SEAT_URL = "https://libgate.kyonggi.ac.kr/"
LIBRARY_LOGIN_FILE = Path.home() / ".lms_mate" / "library_login.json"
LIBRARY_STATE_FILE = Path.home() / ".lms_mate" / "library_state.json"
CHECKOUT_ALERT_SEQUENCE_ID = "lms-mate-lib-checkout"
_LIBRARY_KEYRING_PREFIX = "library-password:"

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
      const roomCell = row.cells[roomIndex];
      const name = compact(roomCell?.querySelector('span')?.textContent || roomCell?.textContent);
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

# '통합 이용내역' 화면에서 현재 이용 중인 내 좌석명과 퇴실/종료 시각을 정확히 추출하는 스크립트
# (좌석 현황 표의 '이용가능' 열이 있는 테이블은 제외해 오탐을 방지한다.)
MY_SEAT_READER_SCRIPT = r"""
() => {
  const compact = t => String(t ?? '').replace(/\s+/g, '');
  const clean = t => String(t ?? '').replace(/\s+/g, ' ').trim();
  const TIME_RE = /\d{1,2}\s*[:시]\s*\d{1,2}|\d+\s*분/;

  // 1. 통합 이용내역 테이블 우선 탐색 ('이용가능' 열이 있는 빈자리 현황 표는 제외)
  for (const table of document.querySelectorAll('table')) {
    const rows = Array.from(table.rows);
    const header = rows.find(r => Array.from(r.cells).some(c => c.tagName === 'TH'));
    if (!header) continue;
    const cols = Array.from(header.cells, c => compact(c.textContent));
    if (cols.includes('이용가능')) continue;

    const roomIdx = cols.findIndex(c => /(실명|열람실|시설|공간|구역)/.test(c));
    const seatIdx = cols.findIndex(c => /(좌석|번호)/.test(c));
    const timeIdx = cols.findIndex(c => /(퇴실|종료|만료|반납|이용시간|사용시간|배정시간)/.test(c));
    const statusIdx = cols.findIndex(c => /(상태|구분)/.test(c));
    if (timeIdx < 0 && seatIdx < 0) continue;

    const dataRows = rows.filter(r => r !== header && !r.hidden && !r.closest('[hidden]'));
    const scored = [];
    for (const row of dataRows) {
      const cells = Array.from(row.cells, c => clean(c.textContent));
      const joined = cells.join(' ');
      if (!joined) continue;
      const statusText = statusIdx >= 0 ? cells[statusIdx] || '' : joined;
      // 이미 끝난 내역은 제외
      if (/(반납완료|퇴실완료|강제퇴실|자동퇴실|취소|종료됨|만료됨)/.test(compact(statusText))) {
        continue;
      }
      const isActive = /(이용중|사용중|배정중|입실|연장)/.test(compact(statusText));
      const timeText = timeIdx >= 0 ? (cells[timeIdx] || '') : joined;
      if (!TIME_RE.test(timeText)) continue;

      const roomPart = roomIdx >= 0 ? (cells[roomIdx] || '') : '';
      const seatPart = seatIdx >= 0 ? (cells[seatIdx] || '') : '';
      const seatLabel = [roomPart, seatPart].filter(Boolean).join(' ').slice(0, 50);
      scored.push({isActive, seatLabel, checkoutHint: timeText.slice(0, 80)});
    }
    const active = scored.find(s => s.isActive) || scored[0];
    if (active) {
      return {seatLabel: active.seatLabel, checkoutHint: active.checkoutHint};
    }
  }

  // 2. 카드/목록 형태 통합 이용내역 화면 폴백 ('이용중'/'사용중' 포함 블록만)
  const blocks = Array.from(document.querySelectorAll('li, article, section, div'))
    .filter(el => {
      const txt = clean(el.innerText || '');
      return txt.length >= 10 && txt.length <= 220
        && /(이용중|사용중|배정중|입실중)/.test(compact(txt))
        && TIME_RE.test(txt)
        && !/이용가능/.test(compact(txt));
    })
    .sort((a, b) => (a.innerText?.length || 0) - (b.innerText?.length || 0));

  if (blocks.length > 0) {
    const txt = clean(blocks[0].innerText || '');
    return {seatLabel: txt.slice(0, 45), checkoutHint: txt.slice(0, 100)};
  }

  return {seatLabel: '', checkoutHint: ''};
}
"""


class LibrarySeatError(Exception):
    """도서관 좌석 조회 중 사용자에게 알릴 오류."""


# ---------- 도서관 계정 보관 (OS 자격 증명 보관함 암호화) ----------


def library_login_username(settings_file: Path = LIBRARY_LOGIN_FILE) -> str | None:
    """저장된 도서관 아이디. 보관함(키체인)은 열지 않는다."""
    if not settings_file.exists():
        return None
    try:
        data = json.loads(settings_file.read_text(encoding="utf-8"))
        username = str(data.get("username", "")).strip()
        return username or None
    except (OSError, ValueError):
        return None


def save_library_credentials(
    username: str,
    password: str,
    settings_file: Path = LIBRARY_LOGIN_FILE,
) -> None:
    """도서관 비밀번호는 OS 보관함(keyring)에, 아이디는 저장소 외부 파일(chmod 600)에 저장한다."""
    uid = username.strip()
    pw = password
    if not uid or not pw:
        raise LibrarySeatError("도서관 아이디와 비밀번호를 모두 입력하세요.")

    old_user = library_login_username(settings_file)
    if old_user and old_user != uid:
        _delete_library_password(old_user)

    try:
        keyring.set_password(KEYRING_SERVICE, f"{_LIBRARY_KEYRING_PREFIX}{uid}", pw)
    except KeyringError as error:
        raise LibrarySeatError(
            f"운영체제 보관함에 도서관 비밀번호를 저장하지 못했습니다: {error}"
        ) from None

    settings_file.parent.mkdir(parents=True, exist_ok=True)
    settings_file.write_text(
        json.dumps({"username": uid}, ensure_ascii=False),
        encoding="utf-8",
    )
    settings_file.chmod(0o600)


def load_library_credentials(
    settings_file: Path = LIBRARY_LOGIN_FILE,
) -> tuple[str, str] | None:
    """저장된 도서관 (아이디, 비밀번호)를 꺼낸다. 없으면 None."""
    uid = library_login_username(settings_file)
    if not uid:
        return None
    try:
        pw = keyring.get_password(KEYRING_SERVICE, f"{_LIBRARY_KEYRING_PREFIX}{uid}")
    except KeyringError:
        return None
    if not pw:
        return None
    return uid, pw


def delete_library_credentials(
    settings_file: Path = LIBRARY_LOGIN_FILE,
    state_file: Path = LIBRARY_STATE_FILE,
) -> None:
    """저장된 도서관 계정·비밀번호와 세션 쿠키를 지운다."""
    uid = library_login_username(settings_file)
    if uid:
        _delete_library_password(uid)
    settings_file.unlink(missing_ok=True)
    state_file.unlink(missing_ok=True)


def _delete_library_password(username: str) -> None:
    try:
        keyring.delete_password(
            KEYRING_SERVICE, f"{_LIBRARY_KEYRING_PREFIX}{username}"
        )
    except (PasswordDeleteError, KeyringError):
        pass


def _try_fill_login_form(page: Page, username: str, password: str) -> bool:
    """열려 있는 페이지(메인 + iframe)에 로그인 폼이 있으면 아이디·비밀번호를 입력하고 제출한다."""
    frames = getattr(page, "frames", None) or [page]
    id_selectors = (
        'input[name*="id" i]',
        'input[id*="id" i]',
        'input[name*="user" i]',
        'input[type="text"]',
    )
    for frame in frames:
        try:
            pw_input = frame.locator('input[type="password"]').first
            if pw_input.count() == 0 or not pw_input.is_visible():
                continue
            id_input = None
            for sel in id_selectors:
                cand = frame.locator(sel).first
                if cand.count() > 0 and cand.is_visible():
                    id_input = cand
                    break
            if id_input is None:
                continue
            id_input.fill(username)
            pw_input.fill(password)
            submit = frame.locator(
                'button[type="submit"], input[type="submit"], button:has-text("로그인"), a:has-text("로그인")'
            ).first
            if submit.count() > 0 and submit.is_visible():
                submit.click()
            else:
                pw_input.press("Enter")
            return True
        except PlaywrightError:
            continue
    return False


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


@dataclass(frozen=True)
class MySeatInfo:
    """도서관 창에서 읽은 내 좌석 및 퇴실 예정 시각."""

    seat_label: str
    checkout_time: datetime | None
    raw_text: str


_FULL_DT_RE = re.compile(
    r"(?P<y>\d{4})[-./](?P<m>\d{1,2})[-./](?P<d>\d{1,2})\s+(?P<h>\d{1,2}):(?P<mi>\d{2})"
)
_HHMM_RE = re.compile(r"(?P<h>\d{1,2})\s*[:시]\s*(?P<mi>\d{1,2})")
_REL_RE = re.compile(r"(?:(?P<h>\d{1,2})\s*시간\s*)?(?P<mi>\d{1,3})\s*분")


def parse_checkout_time(text: str, now: datetime | None = None) -> datetime | None:
    """퇴실 시각 문자열('20:30', '18:00 ~ 21:00', '1시간 20분 남음' 등)을 datetime으로 변환한다."""
    if now is None:
        now = datetime.now()
    cleaned = text.strip()
    if not cleaned:
        return None

    # 1. 'YYYY-MM-DD HH:MM' (범위면 마지막 시각이 퇴실 시각)
    full_matches = list(_FULL_DT_RE.finditer(cleaned))
    if full_matches:
        m = full_matches[-1]
        try:
            return datetime(
                int(m.group("y")),
                int(m.group("m")),
                int(m.group("d")),
                int(m.group("h")),
                int(m.group("mi")),
            )
        except ValueError:
            return None

    # 2. 'HH:MM' 또는 'HH시 MM분' (예: '17:00 ~ 21:00' -> 마지막 21:00을 퇴실 시각으로)
    hhmm_matches = list(_HHMM_RE.finditer(cleaned))
    if hhmm_matches:
        m = hhmm_matches[-1]
        hour, minute = int(m.group("h")), int(m.group("mi"))
        if 0 <= hour <= 23 and 0 <= minute <= 59:
            candidate = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
            if candidate < now - timedelta(minutes=5):
                candidate += timedelta(days=1)
            return candidate
        return None

    # 3. 남은 시간 표현 ('1시간 20분', '45분')
    rel = _REL_RE.search(cleaned)
    if rel:
        hours = int(rel.group("h") or 0)
        minutes = int(rel.group("mi"))
        if hours > 0 or minutes > 0:
            return (now + timedelta(hours=hours, minutes=minutes)).replace(
                second=0, microsecond=0
            )
    return None


def send_desktop_notification(title: str, message: str) -> None:
    """macOS 알림 센터에 데스크톱 알림을 띄운다. (실패해도 무시)"""
    if sys.platform != "darwin":
        return
    safe_title = title.replace("\\", "\\\\").replace('"', '\\"')
    safe_msg = message.replace("\\", "\\\\").replace('"', '\\"')
    script = f'display notification "{safe_msg}" with title "{safe_title}"'
    try:
        subprocess.run(["osascript", "-e", script], check=False)
    except OSError:
        pass


def schedule_checkout_alert(
    seat_label: str,
    checkout_time: datetime,
    minutes_before: int,
    phone_topic: str = "",
    now: datetime | None = None,
) -> tuple[datetime, bool]:
    """퇴실 N분 전 알림 시각을 계산하고, ntfy 토픽이 있으면 핸드폰 푸시도 예약한다.

    반환: (알림 예정 시각, 핸드폰 푸시 예약/발송 성공 여부)
    """
    if now is None:
        now = datetime.now()
    if minutes_before < 1:
        raise LibrarySeatError("알림 시점은 1분 이상으로 입력하세요.")
    if checkout_time <= now:
        raise LibrarySeatError("이미 지난 퇴실 시각입니다. 퇴실 시각을 다시 확인하세요.")

    alert_at = checkout_time - timedelta(minutes=minutes_before)
    seat_name = seat_label.strip() or "중앙도서관 내 좌석"
    checkout_str = checkout_time.strftime("%H:%M")

    phone_ok = False
    topic = phone_topic.strip()
    if topic:
        title = f"[도서관 퇴실 알림] {checkout_str} 퇴실 예정"
        msg = (
            f"{seat_name} 퇴실까지 {minutes_before}분 남았습니다.\n"
            f"연장 또는 퇴실 처리를 잊지 마세요!"
        )
        # 이미 알림 시점이 지났거나 10초 이내면 즉시 발송, 아니면 ntfy 서버에 예약
        deliver_at = alert_at if alert_at > now + timedelta(seconds=10) else None
        phone_ok = send_phone_push(
            topic=topic,
            title=title,
            message=msg,
            click_url=LIBRARY_SEAT_URL,
            deliver_at=deliver_at,
            sequence_id=CHECKOUT_ALERT_SEQUENCE_ID,
        )
    return alert_at, phone_ok


def cancel_checkout_alert(phone_topic: str = "") -> bool:
    """예약된 도서관 퇴실 핸드폰 푸시 알림을 취소한다."""
    topic = phone_topic.strip()
    if not topic:
        return False
    return cancel_phone_push(topic, CHECKOUT_ALERT_SEQUENCE_ID)


def _open_usage_history_menu(page: Page) -> bool:
    """도서관 페이지에서 '통합 이용내역' 메뉴를 찾아 자동으로 클릭한다."""
    frames = getattr(page, "frames", None) or [page]
    menu_selectors = (
        'a:has-text("통합 이용내역")',
        'button:has-text("통합 이용내역")',
        'a:has-text("통합이용내역")',
        'button:has-text("통합이용내역")',
        'li:has-text("통합 이용내역")',
        'a:has-text("이용내역")',
        'button:has-text("이용내역")',
    )
    for frame in frames:
        for sel in menu_selectors:
            try:
                loc = frame.locator(sel).first
                if loc.count() > 0 and loc.is_visible():
                    loc.click()
                    return True
            except PlaywrightError:
                continue
    return False


def read_my_seat_from_page(page: Page, now: datetime | None = None) -> MySeatInfo:
    """열려 있는 도서관 페이지(메인 + iframe)에서 내 좌석과 퇴실 시각을 찾는다."""
    frames = getattr(page, "frames", None) or [page]
    best_seat = ""
    best_raw = ""
    for frame in frames:
        try:
            raw = frame.evaluate(MY_SEAT_READER_SCRIPT)
        except PlaywrightError:
            continue
        if not isinstance(raw, dict):
            continue
        seat = str(raw.get("seatLabel", "")).strip()
        hint = str(raw.get("checkoutHint", "")).strip()
        if seat and not best_seat:
            best_seat = seat
        if hint:
            parsed = parse_checkout_time(hint, now=now)
            if parsed is not None:
                return MySeatInfo(
                    seat_label=seat or best_seat,
                    checkout_time=parsed,
                    raw_text=hint,
                )
            if not best_raw:
                best_raw = hint
    return MySeatInfo(seat_label=best_seat, checkout_time=None, raw_text=best_raw)


def read_seats_from_page(page: Page) -> list[SeatAvailability]:
    """열려 있는 좌석 현황 페이지(메인 문서 + 모든 iframe)에서 빈자리 수를 읽는다."""
    frames = getattr(page, "frames", None) or [page]
    last_result: list[SeatAvailability] | None = None
    last_error: PlaywrightError | None = None
    for frame in frames:
        try:
            raw = frame.evaluate(SEAT_READER_SCRIPT)
            seats = parse_seat_results(raw)
            last_result = seats
            if any(seat.available is not None for seat in seats):
                return seats
        except (PlaywrightError, LibrarySeatError) as error:
            if isinstance(error, PlaywrightError):
                last_error = error
            continue
    if last_result is not None:
        return last_result
    if last_error is not None:
        raise LibrarySeatError(
            f"좌석 표를 읽는 중 오류가 발생했습니다: {last_error}"
        ) from None
    raise LibrarySeatError("좌석 현황 데이터를 읽지 못했습니다.")


def _read_seats_from_context(
    context: BrowserContext, wait_seconds: float = 0.0
) -> list[SeatAvailability]:
    """열려 있는 모든 탭(최신 탭 우선)과 iframe에서 좌석 표를 찾는다.

    JS 렌더링이 끝나기를 wait_seconds 동안 0.4초 간격으로 기다린다.
    """
    deadline = time.monotonic() + max(0.0, wait_seconds)
    last_result: list[SeatAvailability] | None = None
    while True:
        open_pages = [p for p in context.pages if not p.is_closed()]
        for page in reversed(open_pages):
            try:
                seats = read_seats_from_page(page)
                last_result = seats
                if any(seat.available is not None for seat in seats):
                    return seats
            except LibrarySeatError:
                continue
        if time.monotonic() >= deadline:
            break
        time.sleep(0.4)

    if last_result is not None:
        return last_result
    return [
        SeatAvailability("team", "TEAM", "1F 창의토론실_TEAM", None),
        SeatAvailability("rest", "휴게석", "1F 창의토론실_휴게석", None),
        SeatAvailability("pc", "PC석", "1F 창의토론실_PC", None),
    ]


class LibrarySeatSession:
    """경기대 도서관 좌석 현황 브라우저 창을 띄워 두고 반복 조회하는 세션.

    Playwright sync API는 브라우저를 만든 같은 스레드에서만 호출해야 하므로,
    전용 데몬 스레드 하나가 브라우저를 소유하고 명령 큐로 요청을 처리한다.
    """

    def __init__(self) -> None:
        self._playwright: Playwright | None = None
        self._browser: Browser | None = None
        self._context: BrowserContext | None = None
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
        if self._context is None:
            return False
        try:
            return any(not p.is_closed() for p in self._context.pages)
        except PlaywrightError:
            return False

    @property
    def is_open(self) -> bool:
        if self._worker is None or not self._worker.is_alive():
            return False
        return bool(self._run_on_worker(self._is_open_on_worker))

    def open_window(self, url: str = LIBRARY_SEAT_URL) -> list[SeatAvailability]:
        """좌석 현황 브라우저 창을 열고, 저장된 계정이 있으면 자동 로그인을 시도한 뒤 빈자리를 읽는다."""

        def _do_open() -> list[SeatAvailability]:
            if not self._is_open_on_worker():
                self._close_on_worker()
                self._playwright = sync_playwright().start()
                self._browser = launch_browser(self._playwright)
                storage = LIBRARY_STATE_FILE if LIBRARY_STATE_FILE.exists() else None
                self._context = open_context(self._browser, storage_state=storage)
                self._page = self._context.new_page()
                try:
                    self._page.goto(url, wait_until="domcontentloaded")
                except PlaywrightError:
                    pass
                creds = load_library_credentials()
                if creds is not None:
                    uid, pw = creds
                    if _try_fill_login_form(self._page, uid, pw):
                        time.sleep(1.5)
                        self._save_library_state()
            assert self._context is not None
            return _read_seats_from_context(self._context, wait_seconds=4.0)

        result = self._run_on_worker(_do_open)
        assert isinstance(result, list)
        return result

    def auto_login_in_window(self) -> bool:
        """열려 있는 도서관 창에서 저장된 계정으로 로그인을 시도하고 세션을 저장한다."""
        creds = load_library_credentials()
        if creds is None:
            raise LibrarySeatError(
                "저장된 도서관 계정이 없습니다. 먼저 '계정 설정'에서 아이디·비밀번호를 저장하세요."
            )
        uid, pw = creds

        def _do_login() -> bool:
            if not self._is_open_on_worker() or self._context is None:
                raise LibrarySeatError(
                    "도서관 창이 열려 있지 않습니다. 먼저 '좌석 현황 창 열기'를 누르세요."
                )
            open_pages = [p for p in self._context.pages if not p.is_closed()]
            for page in reversed(open_pages):
                if _try_fill_login_form(page, uid, pw):
                    time.sleep(1.5)
                    self._save_library_state()
                    return True
            return False

        return bool(self._run_on_worker(_do_login))

    def _save_library_state(self) -> None:
        if self._context is None:
            return
        try:
            LIBRARY_STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
            self._context.storage_state(path=LIBRARY_STATE_FILE)
            LIBRARY_STATE_FILE.chmod(0o600)
        except (PlaywrightError, OSError):
            pass

    def read_current(self, reload_page: bool = False) -> list[SeatAvailability]:
        """열려 있는 좌석 현황 창(모든 탭·iframe 포함)에서 빈자리 수를 다시 읽는다."""

        def _do_read() -> list[SeatAvailability]:
            if not self._is_open_on_worker() or self._context is None:
                raise LibrarySeatError(
                    "도서관 좌석 창이 열려 있지 않습니다. 먼저 '좌석 현황 창 열기'를 누르세요."
                )
            if reload_page:
                open_pages = [p for p in self._context.pages if not p.is_closed()]
                target = open_pages[-1]
                try:
                    target.reload(wait_until="domcontentloaded")
                except PlaywrightError as error:
                    raise LibrarySeatError(
                        f"페이지를 새로고침하지 못했습니다: {error}"
                    ) from None
                return _read_seats_from_context(self._context, wait_seconds=4.0)
            return _read_seats_from_context(self._context, wait_seconds=1.2)

        result = self._run_on_worker(_do_read)
        assert isinstance(result, list)
        return result

    def read_my_seat(self) -> MySeatInfo:
        """열려 있는 도서관 창에서 '통합 이용내역'으로 자동 이동해 내 좌석과 퇴실 시각을 읽는다."""

        def _do_read_my_seat() -> MySeatInfo:
            if not self._is_open_on_worker() or self._context is None:
                raise LibrarySeatError(
                    "도서관 창이 열려 있지 않습니다. 먼저 '좌석 현황 창 열기'를 누르세요."
                )
            open_pages = [p for p in self._context.pages if not p.is_closed()]
            # 1. 현재 화면이 이미 통합 이용내역이면 바로 읽기 시도
            for page in reversed(open_pages):
                info = read_my_seat_from_page(page)
                if info.checkout_time is not None:
                    return info

            # 2. 아니면 '통합 이용내역' 메뉴를 자동으로 클릭 후 렌더링 대기
            target_page = open_pages[-1]
            if _open_usage_history_menu(target_page):
                deadline = time.monotonic() + 3.5
                while time.monotonic() < deadline:
                    time.sleep(0.4)
                    current_pages = [
                        p for p in self._context.pages if not p.is_closed()
                    ]
                    for page in reversed(current_pages):
                        info = read_my_seat_from_page(page)
                        if info.checkout_time is not None:
                            return info

            return MySeatInfo("", None, "")

        result = self._run_on_worker(_do_read_my_seat)
        assert isinstance(result, MySeatInfo)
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
        self._context = None
        self._browser = None
        self._playwright = None

    def close(self) -> None:
        """열어 둔 도서관 브라우저 창과 Playwright를 정리한다."""
        if self._worker is None or not self._worker.is_alive():
            return
        self._run_on_worker(self._close_on_worker)
