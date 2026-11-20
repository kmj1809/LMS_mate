"""영상 강의 하나를 처음부터 끝까지 1배속으로 재생한다. ('강의 보기' 탭)

재생 창 종류 (2026-11-16 확인)
- xncommons (대부분의 강의): 재생 창 안에 iframe이 두 겹 있고, 그 안의 학교 CMS 플레이어가
  재생한다. 자동 재생은 안 되고, 가운데 재생 버튼(.vc-front-screen-play-btn)을 눌러야 한다.
- vod: 재생 창에 jwplayer가 바로 있다. 가운데 재생 아이콘(.jw-icon-display)을 누른다.

학교 LMS는 같은 계정으로 영상이 동시에 둘 이상 재생되면 "다중 동영상 플레이가 감지되었습니다"
경고를 띄우고 재생을 멈춘다. 그래서 영상은 한 번에 하나씩만 본다.
배속·건너뛰기는 하지 않는다. 플레이어가 재생하는 그대로 둔다.
"""

import time
from collections.abc import Callable

from playwright.sync_api import BrowserContext, Dialog, FrameLocator, Locator, Page
from playwright.sync_api import Error as PlaywrightError

from lms_mate.config import (
    WATCH_CHECK_SECONDS,
    WATCH_END_WAIT_SECONDS,
    WATCH_GIVE_UP_SECONDS,
    WATCH_STALL_SECONDS,
)
from lms_mate.lms.errors import MultiplePlaybackError, SessionExpiredError
from lms_mate.lms.parsing.links import is_login_url
from lms_mate.saved_courses import PendingLecture

# 재생 상태를 알리는 함수 모양: on_tick(지금 재생 위치(초), 영상 길이(초))
TickCallback = Callable[[float, float], None]
# 중지 버튼이 눌렸는지 묻는 함수 모양
ShouldStop = Callable[[], bool]

# 동시 재생 경고에 들어 있는 문구
_MULTIPLE_PLAYBACK_MESSAGE = "다중 동영상"

# 재생 창 안의 진짜 영상 하나의 (재생 위치, 길이, 끝남). 로딩 영상(preloader)은 뺀다.
# 영상이 아직 없으면 null.
_VIDEO_STATE = r"""
els => {
  const real = els.filter(v => v.currentSrc && !v.currentSrc.includes('preloader')
                               && isFinite(v.duration) && v.duration > 0);
  if (real.length === 0) return null;
  const v = real.reduce((a, b) => (b.duration > a.duration ? b : a));
  return {time: v.currentTime, duration: v.duration, ended: v.ended};
}
"""


def is_vod_player(viewer_url: str) -> bool:
    """재생 창 주소가 vod(jwplayer) 방식인지. 아니면 xncommons 방식으로 본다."""
    return "/mod/vod/" in viewer_url


# 강의 길이를 모를 때, 이보다 짧은 영상은 본 강의 앞의 인트로로 본다. (초)
_INTRO_MAX_SECONDS = 30


def is_main_video(duration: float, expected_length: int | None) -> bool:
    """지금 재생 중인 영상이 본 강의인지. (xncommons는 본 강의 앞에 몇 초짜리 인트로를 먼저 튼다)

    강의 길이를 알면 그 90% 이상 길이여야 본 강의, 모르면 30초 이상이면 본 강의로 본다.
    """
    if expected_length:
        return duration >= expected_length * 0.9
    return duration >= _INTRO_MAX_SECONDS


def is_finished(
    position: float, duration: float, ended: bool, expected_length: int | None
) -> bool:
    """본 강의가 끝났는지. 끝 1초 전까지 왔으면 끝난 것으로 본다. (플레이어마다 마지막 위치가 조금 달라서)

    인트로 영상이 끝난 것은 끝난 것으로 치지 않는다.
    """
    if not is_main_video(duration, expected_length):
        return False
    return ended or position >= duration - 1


def format_clock(seconds: float) -> str:
    """초를 '12:05' 또는 '1:02:05' 꼴로."""
    total = int(seconds)
    hours, rest = divmod(total, 3600)
    minutes, secs = divmod(rest, 60)
    if hours:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes:02d}:{secs:02d}"


class LectureWatcher:
    """영상 하나를 재생 창에서 끝까지 재생한다."""

    def __init__(self, context: BrowserContext, lecture: PendingLecture) -> None:
        self.context = context
        self.lecture = lecture
        self.vod = is_vod_player(lecture.viewer_url)
        self._multiple_playback = False

    def watch(self, should_stop: ShouldStop, on_tick: TickCallback) -> bool:
        """끝까지 재생했으면 True, 멈춰서 포기했거나 중지 버튼을 눌렀으면 False.

        동시 재생 경고가 뜨면 MultiplePlaybackError를 낸다. (계속해도 소용없음)
        """
        page = self.context.new_page()
        page.on("dialog", self._on_dialog)
        try:
            page.goto(self.lecture.viewer_url, wait_until="domcontentloaded")
            if is_login_url(page.url):
                raise SessionExpiredError("로그인 세션이 만료되었습니다.")
            videos = self._videos(page)
            self._press_play(page)
            # 재생 버튼을 누른 뒤에 최소화한다. (최소화한 창에서는 누르기가 안 될 수 있음)
            minimize_window(page)
            finished = self._wait_until_end(page, videos, should_stop, on_tick)
            if finished:
                # 마지막 진도가 학교 서버에 보고될 시간을 준 뒤 닫는다.
                self._sleep(WATCH_END_WAIT_SECONDS, should_stop)
            return finished
        finally:
            page.close()

    # ---------- 재생 창 다루기 ----------

    def _player_frame(self, page: Page) -> Page | FrameLocator:
        """플레이어가 들어 있는 곳. vod는 재생 창 자체, xncommons는 iframe 두 겹 안."""
        if self.vod:
            return page
        return page.frame_locator("iframe").first.frame_locator("iframe").first

    def _videos(self, page: Page) -> Locator:
        return self._player_frame(page).locator("video")

    def _press_play(self, page: Page) -> None:
        """가운데 재생 버튼을 실제 마우스로 누른다. 버튼이 안 보이면(이미 재생 중 등) 넘어간다.

        jwplayer는 재생 버튼 위에 투명한 조작 영역이 덮여 있어서, Playwright가 '가려진 버튼'으로
        보고 누르지 않는다. 그래서 버튼이 보이는지만 기다린 뒤 그 자리를 그대로 누른다(force).
        """
        selector = ".jw-icon-display" if self.vod else ".vc-front-screen-play-btn"
        button = self._player_frame(page).locator(selector).first
        try:
            button.wait_for(state="visible", timeout=30_000)
            button.click(force=True)
        except PlaywrightError:
            print("    (재생 버튼을 찾지 못해 넘어갑니다)")

    def _wait_until_end(
        self,
        page: Page,
        videos: Locator,
        should_stop: ShouldStop,
        on_tick: TickCallback,
    ) -> bool:
        last_position = -1.0
        last_moved = time.monotonic()
        pressed_again = False
        while True:
            if self._multiple_playback:
                raise MultiplePlaybackError()
            if should_stop():
                return False

            state = self._read_state(videos)
            if state is not None:
                position, duration = state["time"], state["duration"]
                on_tick(position, duration)
                expected = self.lecture.length_seconds
                if is_finished(position, duration, state["ended"], expected):
                    return True
                if position != last_position:
                    last_position = position
                    last_moved = time.monotonic()
                    pressed_again = False

            stalled = time.monotonic() - last_moved
            if stalled >= WATCH_GIVE_UP_SECONDS:
                print(
                    f"    ! {format_clock(stalled)} 동안 재생이 멈춰 있어 넘어갑니다."
                )
                return False
            if stalled >= WATCH_STALL_SECONDS and not pressed_again:
                print("    재생이 멈춘 것 같아 재생 버튼을 다시 누릅니다.")
                self._press_play(page)
                pressed_again = True

            self._sleep(WATCH_CHECK_SECONDS, should_stop)

    def _read_state(self, videos: Locator) -> dict | None:
        """지금 재생 위치·길이·끝남. 플레이어가 아직 준비 중이면 None."""
        try:
            return videos.evaluate_all(_VIDEO_STATE)
        except PlaywrightError:
            return None

    def _on_dialog(self, dialog: Dialog) -> None:
        """재생 창의 알림창. 동시 재생 경고면 기억해 두고, 나머지(이어 보기 등)는 '확인'을 누른다."""
        if _MULTIPLE_PLAYBACK_MESSAGE in dialog.message:
            self._multiple_playback = True
        print(f"    (알림창: {dialog.message.strip()})")
        dialog.accept()

    @staticmethod
    def _sleep(seconds: float, should_stop: ShouldStop) -> None:
        """seconds초 쉰다. 중지 버튼을 누르면 바로 멈출 수 있게 1초씩 나눠 쉰다."""
        end = time.monotonic() + seconds
        while time.monotonic() < end and not should_stop():
            time.sleep(1)


def minimize_window(page: Page) -> None:
    """page가 있는 브라우저 창을 최소화한다. (Chromium 개발자 도구 명령 사용)"""
    try:
        cdp = page.context.new_cdp_session(page)
        window = cdp.send("Browser.getWindowForTarget")
        cdp.send(
            "Browser.setWindowBounds",
            {"windowId": window["windowId"], "bounds": {"windowState": "minimized"}},
        )
        cdp.detach()
    except PlaywrightError:
        pass  # 최소화는 편의 기능이라 실패해도 재생은 계속한다
