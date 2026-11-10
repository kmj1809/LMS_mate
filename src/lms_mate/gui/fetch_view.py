"""'자료 받기' 탭: 과목을 정하고 자료를 받는다. (저장 폴더는 설정 탭에서 정한다)"""

import flet as ft

<<<<<<< HEAD
from lms_mate.gui.widgets import (
    RunJob,
    ShowProgress,
    open_folder,
    section_card,
    small_text,
)
=======
from lms_mate.gui.widgets import RunJob, open_folder, section_card, small_text
>>>>>>> b1bdca7 (first_try)
from lms_mate.jobs import JobError, fetch, parse_course_ids
from lms_mate.settings import load_settings


class FetchView:
<<<<<<< HEAD
    def __init__(
        self, run_job: RunJob, show_progress: ShowProgress, log_view: ft.ListView
    ) -> None:
        self.run_job = run_job
        self.show_progress = show_progress
=======
    def __init__(self, run_job: RunJob) -> None:
        self.run_job = run_job
>>>>>>> b1bdca7 (first_try)

        self.save_dir_text = ft.Text(selectable=True)
        self.course_field = ft.TextField(
            label="과목 번호 (비우면 전체 과목)",
            hint_text="예: 62412, 64123 또는 과목 주소",
            expand=True,
        )
        self.fetch_button = ft.FilledButton(
            content="자료 받기", icon=ft.Icons.DOWNLOAD, on_click=self.on_fetch
        )
        self.open_folder_button = ft.Button(
            content="폴더 열기", icon=ft.Icons.FOLDER_OPEN, on_click=self.on_open_folder
        )
        self.message = ft.Text(color=ft.Colors.ERROR, visible=False)

        # 다른 작업이 도는 동안 막아 둘 버튼 (app.py가 사용)
        self.action_buttons: list[ft.Control] = [self.fetch_button]

<<<<<<< HEAD
        fetch_card = section_card(
=======
        self.content = section_card(
>>>>>>> b1bdca7 (first_try)
            "자료 받기",
            small_text(
                "강의계획서·공지사항·강의자료·출석 현황을 받습니다. 이미 받은 것은 건너뜁니다."
            ),
            ft.Row([self.course_field]),
            ft.Row([self.fetch_button, self.open_folder_button]),
            self.message,
            ft.Divider(),
            self.save_dir_text,
            small_text("저장 위치는 설정 탭에서 바꿀 수 있습니다."),
        )
<<<<<<< HEAD
        # 진행 기록 (내용은 app.py가 모든 작업의 출력으로 채운다). 남은 높이를 채운다.
        log_box = ft.Container(
            log_view,
            expand=True,
            padding=8,
            border=ft.Border.all(1, ft.Colors.OUTLINE_VARIANT),
            border_radius=8,
        )
        self.content = ft.Column(
            [
                fetch_card,
                ft.Text("진행 기록", size=12, weight=ft.FontWeight.BOLD),
                log_box,
            ],
            expand=True,
        )
=======
>>>>>>> b1bdca7 (first_try)

    def refresh(self) -> None:
        """설정에 저장된 저장 위치를 보여 준다. (탭을 열 때·작업이 끝날 때 app.py가 부름)"""
        self.save_dir_text.value = f"저장 위치: {load_settings().save_path()}"

    def on_fetch(self, _: ft.Event) -> None:
        try:
            course_ids = parse_course_ids(self.course_field.value or "")
        except JobError as error:
            self.show_message(str(error))
            return
        self.show_message("")
        settings = load_settings()
        save_dir = settings.save_path()
        login_method = settings.login_method
<<<<<<< HEAD
        self.run_job(
            "자료 받기",
            lambda: fetch(course_ids, save_dir, login_method, self.show_progress),
        )
=======
        self.run_job("자료 받기", lambda: fetch(course_ids, save_dir, login_method))
>>>>>>> b1bdca7 (first_try)

    def on_open_folder(self, _: ft.Event) -> None:
        open_folder(load_settings().save_path())

    def show_message(self, text: str) -> None:
        """입력값 문제를 버튼 아래에 빨간 글자로 보여 준다. 빈 글자면 숨긴다."""
        self.message.value = text
        self.message.visible = bool(text)
        self.message.update()
