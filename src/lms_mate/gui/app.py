"""창 틀: 왼쪽 메뉴(탭), 가운데 화면, 아래 진행 기록, 오래 걸리는 작업 실행.

새 탭을 추가하려면
1. xxx_view.py에 화면 클래스를 만든다. (content, action_buttons, refresh()를 갖게)
2. 아래 LmsMateApp.__init__의 self.tabs에 (메뉴 이름, 아이콘, 화면)을 한 줄 추가한다.
"""

from collections.abc import Callable
from contextlib import redirect_stdout

import flet as ft

from lms_mate.gui.fetch_view import FetchView
from lms_mate.gui.settings_view import SettingsView
from lms_mate.gui.widgets import LineWriter
from lms_mate.jobs import JobError, friendly_errors


class LmsMateApp:
    def __init__(self, page: ft.Page) -> None:
        self.page = page
        self.settings_view = SettingsView(self.run_job)
        # (메뉴 이름, 아이콘, 화면)
        self.tabs = [
            ("자료 받기", ft.Icons.DOWNLOAD, FetchView(self.run_job)),
            ("설정", ft.Icons.SETTINGS, self.settings_view),
        ]

        self.menu = ft.NavigationRail(
            destinations=[
                ft.NavigationRailDestination(icon=icon, label=name)
                for name, icon, _ in self.tabs
            ],
            label_type=ft.NavigationRailLabelType.ALL,
            on_change=self.on_change_tab,
        )
        self.tab_area = ft.Container(expand=True)
        self.progress = ft.ProgressRing(width=16, height=16, visible=False)
        self.log_view = ft.ListView(expand=True, spacing=2, auto_scroll=True)

    def build(self) -> None:
        """창에 화면 요소를 배치한다."""
        page = self.page
        page.title = "LMS Mate - 경기대 LMS 수강 도우미"
        page.window.width = 760
        page.window.height = 820
        page.padding = 12

        log_box = ft.Container(
            self.log_view,
            height=220,
            padding=10,
            border=ft.Border.all(1, ft.Colors.OUTLINE_VARIANT),
            border_radius=8,
        )
        right_side = ft.Column(
            [
                self.tab_area,
                ft.Row(
                    [ft.Text("진행 기록", weight=ft.FontWeight.BOLD), self.progress]
                ),
                log_box,
            ],
            expand=True,
        )
        page.add(
            ft.Row(
                [self.menu, ft.VerticalDivider(width=1), right_side],
                expand=True,
            )
        )

        for _, _, view in self.tabs:
            view.refresh()
        # 로그인 준비가 안 됐으면(계정·세션 없음) 설정 탭에서 시작한다.
        views = [view for _, _, view in self.tabs]
        start_view = (
            self.settings_view if not self.settings_view.is_ready() else views[0]
        )
        self.show_tab(views.index(start_view))

    # ---------- 탭 ----------

    def show_tab(self, index: int) -> None:
        view = self.tabs[index][2]
        view.refresh()  # 다른 탭에서 바꾼 설정이 반영되게
        self.menu.selected_index = index
        self.tab_area.content = view.content
        self.page.update()

    def on_change_tab(self, event: ft.Event) -> None:
        self.show_tab(event.control.selected_index)

    # ---------- 진행 기록과 작업 실행 ----------

    def log(self, line: str) -> None:
        """진행 기록에 한 줄 추가한다."""
        self.log_view.controls.append(ft.Text(line, size=13, selectable=True))
        self.page.update()

    def set_busy(self, busy: bool) -> None:
        """작업 중이면 모든 탭의 버튼을 막고 진행 표시를 보인다."""
        for _, _, view in self.tabs:
            for control in view.action_buttons:
                control.disabled = busy
        self.progress.visible = busy
        self.page.update()

    def run_job(self, title: str, job: Callable[[], None]) -> None:
        """오래 걸리는 작업을 별도 스레드에서 돌리고, 출력과 결과를 진행 기록에 남긴다."""
        self.set_busy(True)
        self.log(f"▶ {title}")

        def work() -> None:
            writer = LineWriter(self.log)
            try:
                with redirect_stdout(writer), friendly_errors():
                    job()
                self.log(f"✔ {title} 끝")
            # JobError: 사용자에게 보여 줄 메시지 (jobs.py)
            except JobError as error:
                self.log(f"! {error}")
            # 예상 못 한 오류도 창에 남겨, 아무 말 없이 멈춘 것처럼 보이지 않게 한다.
            except Exception as error:  # noqa: BLE001
                self.log(f"! 오류: {error}")
            finally:
                writer.flush()
                for _, _, view in self.tabs:
                    view.refresh()
                self.set_busy(False)

        self.page.run_thread(work)
