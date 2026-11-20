<<<<<<< HEAD
"""창 틀: 왼쪽 메뉴(탭), 가운데 화면, 아래 진행 막대, 오래 걸리는 작업 실행.

진행 기록(log_view)은 여기서 모으고, 보여 주는 곳은 '자료 받기' 탭이다.
진행 막대와 그 아래 한 줄(지금 하는 일·결과)은 모든 탭에서 보인다.
=======
"""창 틀: 왼쪽 메뉴(탭), 가운데 화면, 아래 진행 기록, 오래 걸리는 작업 실행.
>>>>>>> b1bdca7 (first_try)

새 탭을 추가하려면
1. xxx_view.py에 화면 클래스를 만든다. (content, action_buttons, refresh()를 갖게)
2. 아래 LmsMateApp.__init__의 self.tabs에 (메뉴 이름, 아이콘, 화면)을 한 줄 추가한다.
"""

from collections.abc import Callable
from contextlib import redirect_stdout

import flet as ft

<<<<<<< HEAD
=======
from lms_mate.gui.alerts_view import AlertsView
>>>>>>> b1bdca7 (first_try)
from lms_mate.gui.fetch_view import FetchView
from lms_mate.gui.settings_view import SettingsView
from lms_mate.gui.watch_view import WatchView
from lms_mate.gui.widgets import LineWriter
from lms_mate.jobs import JobError, friendly_errors


class LmsMateApp:
    def __init__(self, page: ft.Page) -> None:
        self.page = page
<<<<<<< HEAD
        # 진행 기록: 모든 작업의 출력이 쌓인다. 화면에는 '자료 받기' 탭에만 보인다.
        self.log_view = ft.ListView(expand=True, spacing=1, auto_scroll=True)
        self.settings_view = SettingsView(self.run_job)
        # (메뉴 이름, 아이콘, 화면)
        self.tabs = [
            (
                "자료 받기",
                ft.Icons.DOWNLOAD,
                FetchView(self.run_job, self.show_progress, self.log_view),
            ),
            (
                "강의 보기",
                ft.Icons.SMART_DISPLAY,
                WatchView(self.run_job, self.show_progress),
            ),
            ("설정", ft.Icons.SETTINGS, self.settings_view),
        ]

=======
        self.settings_view = SettingsView(self.run_job)
        self.alerts_view = AlertsView(self.run_job)
        # (메뉴 이름, 아이콘, 화면)
        self.tabs = [
            ("자료 받기", ft.Icons.DOWNLOAD, FetchView(self.run_job)),
            ("알림·캘린더", ft.Icons.NOTIFICATIONS_ACTIVE, self.alerts_view),
            ("설정", ft.Icons.SETTINGS, self.settings_view),
        ]


>>>>>>> b1bdca7 (first_try)
        self.menu = ft.NavigationRail(
            destinations=[
                ft.NavigationRailDestination(icon=icon, label=name)
                for name, icon, _ in self.tabs
            ],
            label_type=ft.NavigationRailLabelType.ALL,
            on_change=self.on_change_tab,
        )
        self.tab_area = ft.Container(expand=True)
<<<<<<< HEAD
        # 진행 막대: 비율을 모르는 동안(로그인 등)은 왔다 갔다 움직이고(value=None),
        # 자료 받기처럼 비율을 알려 주는 작업이면 그만큼 채운다.
        # 양 끝을 둥글게: 반지름을 막대 두께의 절반으로 하면 끝이 반원이 된다.
        self.progress_bar = ft.ProgressBar(
            value=0, expand=True, bar_height=6, border_radius=3
        )
        self.progress_text = ft.Text(
            "대기 중", size=12, color=ft.Colors.ON_SURFACE_VARIANT
        )
        self.progress_percent = ft.Text("", size=12, width=40)
=======
        self.progress = ft.ProgressRing(width=16, height=16, visible=False)
        self.log_view = ft.ListView(expand=True, spacing=2, auto_scroll=True)
>>>>>>> b1bdca7 (first_try)

    def build(self) -> None:
        """창에 화면 요소를 배치한다."""
        page = self.page
        page.title = "LMS Mate - 경기대 LMS 수강 도우미"
<<<<<<< HEAD
        page.window.width = 760
        page.window.height = 820
        page.padding = 12

        right_side = ft.Column(
            [
                self.tab_area,
                # 진행 막대와 그 아래 글씨는 붙여서(간격 2) 한 덩어리로 보이게,
                # 위쪽 여백(6)으로 막대를 살짝 아래로 내린다.
                ft.Container(
                    ft.Column(
                        [
                            ft.Row([self.progress_bar, self.progress_percent]),
                            self.progress_text,
                        ],
                        spacing=2,
                    ),
                    padding=ft.Padding.only(top=6),
                ),
=======
        page.window.width = 800
        page.window.height = 840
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
>>>>>>> b1bdca7 (first_try)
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

<<<<<<< HEAD
    def on_screen(self, change: Callable[[], None]) -> None:
        """화면을 바꾸는 일(change)을 Flet 이벤트 루프에 맡기고, 끝나면 화면을 갱신한다.

        작업 스레드에서 page.update()를 바로 부르면, Flet(1.1)이 보낼 내용을 쌓아 두기만 하고
        창에 다른 일(탭 이동, 알트탭 등)이 생길 때까지 보내지 않는다. 그래서 진행 막대가
        멈춘 것처럼 보였다. run_task는 어느 스레드에서 불러도 이벤트 루프를 깨워 바로 실행한다.
        """

        async def change_and_update() -> None:
            change()
            self.page.update()

        self.page.run_task(change_and_update)

    def log(self, line: str) -> None:
        """진행 기록에 한 줄 추가한다."""
        text = ft.Text(line, size=12, selectable=True)
        self.on_screen(lambda: self.log_view.controls.append(text))

    def show_progress(self, fraction: float, label: str) -> None:
        """진행 막대를 fraction(0.0~1.0)만큼 채우고, 지금 하는 일을 아래에 적는다."""

        def change() -> None:
            self.progress_bar.value = fraction
            self.progress_percent.value = f"{round(fraction * 100)}%"
            self.progress_text.value = label

        self.on_screen(change)

    def set_busy(self, busy: bool, text: str) -> None:
        """작업 중이면 모든 탭의 버튼을 막고 진행 막대를 움직인다.

        text: 시작할 때는 작업 이름, 끝날 때는 결과 한 줄(진행 막대 아래에 보인다)
        """

        def change() -> None:
            for _, _, view in self.tabs:
                if not busy:
                    view.refresh()  # 작업 결과(계정·세션 등)가 화면에 반영되게
                for control in view.action_buttons:
                    control.disabled = busy
            if busy:
                # 작업이 비율을 알려 주기 전까지는 '진행 중'만 보이게 한다.
                self.progress_bar.value = None
                self.progress_percent.value = ""
                self.progress_text.value = f"{text} 진행 중..."
            else:
                if self.progress_bar.value is None:
                    # 비율을 알려 주지 않은 작업(로그인 등)이 끝나면 막대를 비운다.
                    self.progress_bar.value = 0
                # 진행 기록은 자료 받기 탭에만 보이므로, 결과는 어느 탭에서든 보이게 적는다.
                self.progress_text.value = text

        self.on_screen(change)

    def run_job(self, title: str, job: Callable[[], None]) -> None:
        """오래 걸리는 작업을 별도 스레드에서 돌리고, 출력과 결과를 진행 기록에 남긴다."""
        self.set_busy(True, title)
=======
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
>>>>>>> b1bdca7 (first_try)
        self.log(f"▶ {title}")

        def work() -> None:
            writer = LineWriter(self.log)
<<<<<<< HEAD
            result = f"✔ {title} 끝"
            try:
                with redirect_stdout(writer), friendly_errors():
                    job()
            # JobError: 사용자에게 보여 줄 메시지 (jobs.py)
            except JobError as error:
                result = f"! {error}"
            # 예상 못 한 오류도 창에 남겨, 아무 말 없이 멈춘 것처럼 보이지 않게 한다.
            except Exception as error:  # noqa: BLE001
                result = f"! 오류: {error}"
            finally:
                writer.flush()
                self.log(result)
                # 진행 막대 아래에는 결과의 첫 줄만 (자세한 내용은 진행 기록에)
                self.set_busy(False, result.splitlines()[0])
=======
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
>>>>>>> b1bdca7 (first_try)

        self.page.run_thread(work)
