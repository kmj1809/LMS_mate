"""'도서관 좌석' 탭: 경기대 중앙도서관 1F 창의토론실(TEAM · 휴게석 · PC석) 빈자리 조회.

Playwright로 좌석 현황 사이트(libgate.kyonggi.ac.kr) 창을 열어 두고,
kyonggi-library-seat-check의 seat-reader.js 로직으로 현재 창의 좌석 표를 읽는다.
"""

from datetime import datetime

import flet as ft

from lms_mate.gui.widgets import OnScreen, RunJob, section_card, small_text
from lms_mate.jobs import JobError
from lms_mate.library_seats import (
    LIBRARY_SEAT_URL,
    LibrarySeatError,
    LibrarySeatSession,
    SeatAvailability,
)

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

        self.action_buttons: list[ft.Control] = [
            self.open_button,
            self.read_button,
            self.reload_button,
            self.close_button,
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
                            self.close_button,
                        ],
                        wrap=True,
                    ),
                ),
                section_card(
                    "실시간 빈자리 현황",
                    ft.Row(room_cards, spacing=12),
                    ft.Divider(),
                    self.status_text,
                    self.updated_text,
                ),
            ],
            scroll=ft.ScrollMode.AUTO,
        )

    def refresh(self) -> None:
        pass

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
