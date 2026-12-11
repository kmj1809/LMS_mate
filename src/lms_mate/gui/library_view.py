"""'도서관 좌석' 탭: 경기대 중앙도서관 1F 창의토론실(TEAM · 휴게석 · PC석) 빈자리 조회.

Playwright로 좌석 현황 사이트(libgate.kyonggi.ac.kr) 창을 열어 두고,
kyonggi-library-seat-check의 seat-reader.js 로직으로 현재 창의 좌석 표를 읽는다.
"""

import threading
from datetime import datetime

import flet as ft

from lms_mate.beta_notify import dispatch_beta_notifications
from lms_mate.gui.widgets import OnScreen, RunJob, section_card, small_text
from lms_mate.jobs import JobError
from lms_mate.library_seats import (
    LIBRARY_SEAT_URL,
    LibrarySeatError,
    LibrarySeatSession,
    MySeatInfo,
    SeatAvailability,
    cancel_checkout_alert,
    delete_library_credentials,
    library_login_username,
    parse_checkout_time,
    save_library_credentials,
    schedule_checkout_alert,
    send_desktop_notification,
)
from lms_mate.settings import load_settings

_ROOMS: tuple[tuple[str, str, str], ...] = (
    ("team", "TEAM", "1F 창의토론실_TEAM"),
    ("rest", "휴게석", "1F 창의토론실_휴게석"),
    ("pc", "PC석", "1F 창의토론실_PC"),
)


class LibraryView:
    def __init__(self, run_job: RunJob, on_screen: OnScreen) -> None:
        self.run_job = run_job
        self.on_screen = on_screen
        self.session = LibrarySeatSession()

        self.count_texts: dict[str, ft.Text] = {}
        room_cards: list[ft.Control] = []
        for room_id, label, site_name in _ROOMS:
            count_text = ft.Text(
                "—",
                size=26,
                weight=ft.FontWeight.BOLD,
                color=ft.Colors.ON_SURFACE_VARIANT,
            )
            self.count_texts[room_id] = count_text
            room_cards.append(
                ft.Container(
                    content=ft.Column(
                        [
                            ft.Text(label, size=16, weight=ft.FontWeight.BOLD),
                            small_text(site_name),
                            ft.Container(height=6),
                            count_text,
                        ],
                        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                        spacing=2,
                    ),
                    bgcolor=ft.Colors.SURFACE_CONTAINER_LOW,
                    border=ft.Border.all(1, ft.Colors.OUTLINE_VARIANT),
                    border_radius=10,
                    padding=16,
                    expand=True,
                )
            )

        self.status_text = ft.Text(
            "좌석 현황 창을 열면 1F 창의토론실(TEAM · 휴게석 · PC석) 빈자리 수를 읽어옵니다.",
            size=12,
            color=ft.Colors.ON_SURFACE_VARIANT,
        )
        self.updated_text = small_text("")

        self.open_button = ft.FilledButton(
            content="좌석 현황 창 열기",
            icon=ft.Icons.OPEN_IN_BROWSER,
            on_click=self.on_open_window,
        )
        self.read_button = ft.FilledButton(
            content="현재 창에서 읽기",
            icon=ft.Icons.REFRESH,
            on_click=self.on_read_current,
        )
        self.reload_button = ft.Button(
            content="새로고침 후 읽기",
            icon=ft.Icons.SYNC,
            on_click=self.on_reload_and_read,
        )
        self.close_button = ft.Button(
            content="창 닫기",
            icon=ft.Icons.CLOSE,
            on_click=self.on_close_window,
        )
        self.toggle_account_button = ft.Button(
            content="계정 설정",
            icon=ft.Icons.KEY,
            on_click=self.on_toggle_account,
        )
        self.auto_login_button = ft.Button(
            content="창에서 자동 로그인",
            icon=ft.Icons.LOGIN,
            on_click=self.on_auto_login,
        )

        # ---------- 도서관 계정 보관 (OS 키체인 암호화) ----------
        self.lib_account_status = small_text("")
        self.lib_username_field = ft.TextField(label="도서관 아이디", width=220)
        self.lib_password_field = ft.TextField(
            label="도서관 비밀번호",
            password=True,
            can_reveal_password=True,
            width=220,
        )
        self.save_lib_account_button = ft.FilledButton(
            content="계정 저장",
            icon=ft.Icons.SAVE,
            on_click=self.on_save_account,
        )
        self.delete_lib_account_button = ft.Button(
            content="계정 삭제",
            icon=ft.Icons.DELETE,
            on_click=self.on_delete_account,
        )
        self.lib_account_feedback = ft.Text(size=12, visible=False)
        self.lib_account_box = ft.Column(
            [
                ft.Divider(),
                self.lib_account_status,
                ft.Row(
                    [self.lib_username_field, self.lib_password_field],
                    wrap=True,
                ),
                ft.Row(
                    [
                        self.save_lib_account_button,
                        self.delete_lib_account_button,
                        self.auto_login_button,
                    ],
                    wrap=True,
                ),
                small_text(
                    "비밀번호는 LMS 계정과 동일하게 운영체제 보관함(키체인/자격 증명 관리자)에 암호화 저장됩니다."
                ),
                self.lib_account_feedback,
            ],
            visible=False,
        )

        # ---------- 내 좌석 퇴실 알림 ----------
        self._alarm_stop = threading.Event()
        self.my_seat_field = ft.TextField(
            label="내 좌석 (선택)",
            hint_text="예: 1F 창의토론실 PC-12",
            width=220,
        )
        self.checkout_time_field = ft.TextField(
            label="퇴실 시각",
            hint_text="예: 20:30 또는 45분",
            width=180,
        )
        self.alert_before_field = ft.TextField(
            label="몇 분 전 알림",
            value="15",
            width=110,
            keyboard_type=ft.KeyboardType.NUMBER,
        )
        self.read_my_seat_button = ft.Button(
            content="창에서 내 자리 읽기",
            icon=ft.Icons.EVENT_SEAT,
            on_click=self.on_read_my_seat,
        )
        self.start_alarm_button = ft.FilledButton(
            content="퇴실 알림 예약",
            icon=ft.Icons.ALARM_ADD,
            on_click=self.on_schedule_checkout_alert,
        )
        self.cancel_alarm_button = ft.Button(
            content="알림 취소",
            icon=ft.Icons.ALARM_OFF,
            on_click=self.on_cancel_checkout_alert,
        )
        self.alarm_status_text = ft.Text(
            "도서관 창에서 내 좌석 화면을 띄우고 '창에서 내 자리 읽기'를 누르거나, 퇴실 시각을 직접 입력해 알림을 예약하세요.",
            size=12,
            color=ft.Colors.ON_SURFACE_VARIANT,
        )

        self.action_buttons: list[ft.Control] = [
            self.open_button,
            self.read_button,
            self.reload_button,
            self.close_button,
            self.auto_login_button,
            self.save_lib_account_button,
            self.delete_lib_account_button,
            self.read_my_seat_button,
            self.start_alarm_button,
            self.cancel_alarm_button,
        ]

        self.content = ft.Column(
            [
                section_card(
                    "경기대 중앙도서관 1F 창의토론실 빈자리",
                    small_text(
                        f"수원캠퍼스 좌석 현황 사이트 ({LIBRARY_SEAT_URL})를 띄워 놓고 빈자리 수를 조회합니다.\n"
                        "창에서 수원캠퍼스 좌석 현황 화면이 보일 때 '현재 창에서 읽기'를 누르세요."
                    ),
                    ft.Row(
                        [
                            self.open_button,
                            self.read_button,
                            self.reload_button,
                            self.toggle_account_button,
                            self.close_button,
                        ],
                        wrap=True,
                    ),
                    self.lib_account_box,
                ),
                section_card(
                    "실시간 빈자리 현황",
                    ft.Row(room_cards, spacing=12),
                    ft.Divider(),
                    self.status_text,
                    self.updated_text,
                ),
                section_card(
                    "내 좌석 퇴실 알림",
                    small_text(
                        "퇴실 시각이 임박하면 PC 알림과 핸드폰 푸시(설정에서 ntfy 토픽 연동 시)로 알려줍니다."
                    ),
                    ft.Row(
                        [
                            self.my_seat_field,
                            self.checkout_time_field,
                            self.alert_before_field,
                        ],
                        wrap=True,
                    ),
                    ft.Row(
                        [
                            self.read_my_seat_button,
                            self.start_alarm_button,
                            self.cancel_alarm_button,
                        ],
                        wrap=True,
                    ),
                    self.alarm_status_text,
                ),
            ],
            scroll=ft.ScrollMode.AUTO,
        )

    def refresh(self) -> None:
        uid = library_login_username()
        if uid:
            self.lib_account_status.value = f"저장된 도서관 계정: {uid} (비밀번호 OS 보관함 암호화)"
            if not self.lib_username_field.value:
                self.lib_username_field.value = uid
        else:
            self.lib_account_status.value = "저장된 도서관 계정이 없습니다."

    def on_toggle_account(self, _: ft.Event) -> None:
        self.lib_account_box.visible = not self.lib_account_box.visible
        self.toggle_account_button.content = (
            "계정 닫기" if self.lib_account_box.visible else "계정 설정"
        )
        self.refresh()
        self.content.update()

    def _show_account_feedback(self, msg: str, ok: bool) -> None:
        self.lib_account_feedback.value = msg
        self.lib_account_feedback.color = ft.Colors.PRIMARY if ok else ft.Colors.ERROR
        self.lib_account_feedback.visible = True
        self.content.update()

    def on_save_account(self, _: ft.Event) -> None:
        uid = (self.lib_username_field.value or "").strip()
        pw = self.lib_password_field.value or ""
        try:
            save_library_credentials(uid, pw)
        except LibrarySeatError as error:
            self._show_account_feedback(str(error), False)
            return
        self.lib_password_field.value = ""
        self.refresh()
        self._show_account_feedback(
            "도서관 계정을 OS 보관함에 암호화 저장했습니다.", True
        )

    def on_delete_account(self, _: ft.Event) -> None:
        delete_library_credentials()
        self.lib_username_field.value = ""
        self.lib_password_field.value = ""
        self.refresh()
        self._show_account_feedback("도서관 계정과 세션을 삭제했습니다.", True)

    def on_auto_login(self, _: ft.Event) -> None:
        def job() -> None:
            try:
                logged_in = self.session.auto_login_in_window()
            except LibrarySeatError as error:
                raise JobError(str(error)) from None

            def update_ui() -> None:
                if logged_in:
                    self._show_account_feedback(
                        "도서관 로그인 폼을 자동으로 채워 로그인했습니다.", True
                    )
                else:
                    self._show_account_feedback(
                        "현재 창에 로그인 화면이 보이지 않습니다. 도서관 창에서 로그인 페이지로 이동한 뒤 다시 눌러 주세요.",
                        False,
                    )

            self.on_screen(update_ui)

        self.run_job("도서관 자동 로그인", job)

    def _apply_results(self, seats: list[SeatAvailability]) -> None:
        by_id = {seat.room_id: seat for seat in seats}
        any_found = False
        for room_id, _, _ in _ROOMS:
            seat = by_id.get(room_id)
            text = self.count_texts[room_id]
            if seat is None or seat.available is None:
                text.value = "확인 불가"
                text.color = ft.Colors.ON_SURFACE_VARIANT
            elif seat.available == 0:
                any_found = True
                text.value = "만석 (0석)"
                text.color = ft.Colors.ERROR
            else:
                any_found = True
                text.value = f"{seat.available}석"
                text.color = ft.Colors.PRIMARY

        now_str = datetime.now().strftime("%H:%M:%S")
        if any_found:
            self.status_text.value = (
                "현재 창에 표시된 좌석 수입니다. 최신 현황은 '새로고침 후 읽기'를 누르세요."
            )
            self.status_text.color = ft.Colors.PRIMARY
        else:
            self.status_text.value = (
                "좌석 표가 아직 표시되지 않았습니다. 열린 창에서 수원캠퍼스 좌석 현황 화면으로 이동한 뒤 '현재 창에서 읽기'를 누르세요."
            )
            self.status_text.color = ft.Colors.ON_SURFACE_VARIANT
        self.updated_text.value = f"마지막 확인: {now_str}"

    def on_open_window(self, _: ft.Event) -> None:
        def job() -> None:
            try:
                seats = self.session.open_window()
            except LibrarySeatError as error:
                raise JobError(str(error)) from None
            self.on_screen(lambda: self._apply_results(seats))

        self.run_job("도서관 좌석 창 열기", job)

    def on_read_current(self, _: ft.Event) -> None:
        def job() -> None:
            try:
                seats = self.session.read_current(reload_page=False)
            except LibrarySeatError as error:
                raise JobError(str(error)) from None
            self.on_screen(lambda: self._apply_results(seats))

        self.run_job("도서관 좌석 읽기", job)

    def on_reload_and_read(self, _: ft.Event) -> None:
        def job() -> None:
            try:
                seats = self.session.read_current(reload_page=True)
            except LibrarySeatError as error:
                raise JobError(str(error)) from None
            self.on_screen(lambda: self._apply_results(seats))

        self.run_job("도서관 좌석 새로고침", job)

    def on_close_window(self, _: ft.Event) -> None:
        def job() -> None:
            self.session.close()

            def reset() -> None:
                for text in self.count_texts.values():
                    text.value = "—"
                    text.color = ft.Colors.ON_SURFACE_VARIANT
                self.status_text.value = "도서관 좌석 창을 닫았습니다."
                self.status_text.color = ft.Colors.ON_SURFACE_VARIANT
                self.updated_text.value = ""

            self.on_screen(reset)

        self.run_job("도서관 창 닫기", job)

    # ---------- 내 좌석 퇴실 알림 ----------

    def _apply_my_seat(self, info: MySeatInfo) -> None:
        if info.seat_label:
            self.my_seat_field.value = info.seat_label
        if info.checkout_time is not None:
            self.checkout_time_field.value = info.checkout_time.strftime("%H:%M")
            self.alarm_status_text.value = (
                f"내 좌석 퇴실 예정 시각({info.checkout_time.strftime('%H:%M')})을 찾았습니다. "
                "'퇴실 알림 예약'을 눌러 알림을 켜세요."
            )
            self.alarm_status_text.color = ft.Colors.PRIMARY
        else:
            self.alarm_status_text.value = (
                "열린 창에서 퇴실 시각을 자동으로 찾지 못했습니다. "
                "도서관 창에서 로그인 후 '내 좌석/이용현황' 화면을 열거나, 퇴실 시각(예: 20:30)을 직접 입력하세요."
            )
            self.alarm_status_text.color = ft.Colors.ON_SURFACE_VARIANT

    def on_read_my_seat(self, _: ft.Event) -> None:
        def job() -> None:
            try:
                info = self.session.read_my_seat()
            except LibrarySeatError as error:
                raise JobError(str(error)) from None
            self.on_screen(lambda: self._apply_my_seat(info))

        self.run_job("내 좌석 정보 읽기", job)

    def _start_local_alarm_thread(
        self, seat_label: str, checkout_dt: datetime, alert_at: datetime, mins: int
    ) -> None:
        self._alarm_stop.set()
        stop_event = threading.Event()
        self._alarm_stop = stop_event

        def waiter() -> None:
            wait_sec = max(0.0, (alert_at - datetime.now()).total_seconds())
            if stop_event.wait(timeout=wait_sec):
                return
            seat_name = seat_label.strip() or "중앙도서관 내 좌석"
            title = f"도서관 퇴실 {mins}분 전!"
            msg = f"{seat_name} 퇴실 예정 시각({checkout_dt.strftime('%H:%M')})까지 {mins}분 남았습니다."
            send_desktop_notification(title, msg)
            dispatch_beta_notifications(title, msg, load_settings())

            def notify_ui() -> None:
                self.alarm_status_text.value = f"⏰ {msg}"
                self.alarm_status_text.color = ft.Colors.ERROR

            self.on_screen(notify_ui)

        threading.Thread(
            target=waiter, name="library-checkout-alarm", daemon=True
        ).start()

    def on_schedule_checkout_alert(self, _: ft.Event) -> None:
        raw_time = (self.checkout_time_field.value or "").strip()
        checkout_dt = parse_checkout_time(raw_time)
        if checkout_dt is None:
            self.alarm_status_text.value = (
                "퇴실 시각을 '20:30' 또는 '45분' 형식으로 입력하세요."
            )
            self.alarm_status_text.color = ft.Colors.ERROR
            self.content.update()
            return

        try:
            mins = int((self.alert_before_field.value or "15").strip())
        except ValueError:
            self.alarm_status_text.value = "알림 시점은 숫자(분)로 입력하세요."
            self.alarm_status_text.color = ft.Colors.ERROR
            self.content.update()
            return

        seat_label = (self.my_seat_field.value or "").strip()
        settings = load_settings()
        topics = settings.phone_alert_topics() if settings.enable_phone_alert else []

        def job() -> None:
            phone_ok = False
            alert_at = checkout_dt
            try:
                if topics:
                    for idx, topic in enumerate(topics):
                        cur_alert_at, ok = schedule_checkout_alert(
                            seat_label=seat_label,
                            checkout_time=checkout_dt,
                            minutes_before=mins,
                            phone_topic=topic,
                        )
                        if idx == 0:
                            alert_at = cur_alert_at
                        phone_ok = phone_ok or ok
                else:
                    alert_at, phone_ok = schedule_checkout_alert(
                        seat_label=seat_label,
                        checkout_time=checkout_dt,
                        minutes_before=mins,
                        phone_topic="",
                    )
            except LibrarySeatError as error:
                raise JobError(str(error)) from None

            self._start_local_alarm_thread(seat_label, checkout_dt, alert_at, mins)
            phone_note = (
                f" · 핸드폰 푸시 예약 완료 ({len(topics)}개 토픽)"
                if phone_ok
                else (" · PC 알림만 활성 (핸드폰 알림 미설정)" if not topics else "")
            )
            msg = (
                f"퇴실 알림 예약됨: {checkout_dt.strftime('%H:%M')} 퇴실 "
                f"({mins}분 전인 {alert_at.strftime('%H:%M')}에 알림{phone_note})"
            )

            def update_ui() -> None:
                self.alarm_status_text.value = msg
                self.alarm_status_text.color = ft.Colors.PRIMARY

            self.on_screen(update_ui)

        self.run_job("도서관 퇴실 알림 예약", job)

    def on_cancel_checkout_alert(self, _: ft.Event) -> None:
        self._alarm_stop.set()
        settings = load_settings()
        topics = settings.phone_alert_topics() if settings.enable_phone_alert else []

        def job() -> None:
            for topic in topics:
                cancel_checkout_alert(topic)

            def update_ui() -> None:
                self.alarm_status_text.value = "예약된 도서관 퇴실 알림을 취소했습니다."
                self.alarm_status_text.color = ft.Colors.ON_SURFACE_VARIANT

            self.on_screen(update_ui)

        self.run_job("도서관 퇴실 알림 취소", job)
