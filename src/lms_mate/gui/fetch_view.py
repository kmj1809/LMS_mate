"""'자료 받기' 탭: 과목을 정하고 자료를 받는다. (저장 폴더는 설정 탭에서 정한다)"""

import flet as ft

from lms_mate.gui.widgets import (
    RunJob,
    ShowProgress,
    open_folder,
    section_card,
    small_text,
)
from lms_mate.jobs import JobError, fetch, parse_course_ids
from lms_mate.saved_courses import list_saved_courses
from lms_mate.settings import load_settings


class FetchView:
    def __init__(
        self, run_job: RunJob, show_progress: ShowProgress, log_view: ft.ListView
    ) -> None:
        self.run_job = run_job
        self.show_progress = show_progress

        self.save_dir_text = ft.Text(selectable=True)
        # 이미 받아 둔 과목 체크박스 (refresh()가 저장 폴더를 읽어 채운다)
        self.course_checks = ft.Row(wrap=True, spacing=4, run_spacing=0)
        # 과목이 많아져도 카드가 아래 진행 막대·진행 기록을 밀어내지 않게
        # 목록 영역의 최대 높이를 제한하고 안에서 스크롤한다.
        self.course_checks_box = ft.Container(
            ft.Column(
                [self.course_checks],
                scroll=ft.ScrollMode.AUTO,
                tight=True,
            ),
            max_height=200,
            padding=ft.Padding.symmetric(horizontal=6, vertical=4),
            border=ft.Border.all(1, ft.Colors.OUTLINE_VARIANT),
            border_radius=8,
            expand=True,
        )
        self.course_checks_row = ft.Row([self.course_checks_box], visible=False)
        self.no_saved_courses_text = small_text(
            "아직 받은 과목이 없습니다. 한 번 전체를 받으면 여기서 과목을 고를 수 있습니다."
        )
        self.course_field = ft.TextField(
            label="과목 번호 추가 (목록에 없는 과목)",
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

        fetch_card = section_card(
            "자료 받기",
            small_text(
                "강의계획서·공지사항·강의자료·출석 현황을 받습니다. 이미 받은 것은 건너뜁니다.\n"
                "과목을 고르지 않고 번호도 비워 두면 전체 과목을 받습니다."
            ),
            self.course_checks_row,
            self.no_saved_courses_text,
            ft.Row([self.course_field]),
            ft.Row([self.fetch_button, self.open_folder_button]),
            self.message,
            ft.Divider(),
            self.save_dir_text,
            small_text("저장 위치는 설정 탭에서 바꿀 수 있습니다."),
        )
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
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
        )

    def refresh(self) -> None:
        """저장 위치와 받아 둔 과목 목록을 보여 준다. (탭을 열 때·작업이 끝날 때 app.py가 부름)

        목록을 다시 만들어도 이미 체크해 둔 과목은 체크된 채로 둔다.
        """
        save_dir = load_settings().save_path()
        self.save_dir_text.value = f"저장 위치: {save_dir}"

        checked = set(self.checked_course_ids())
        self.course_checks.controls = [
            ft.Checkbox(
                label=course.name,
                value=course.course_id in checked,
                data=course.course_id,
            )
            for course in list_saved_courses(save_dir)
        ]
        has_courses = bool(self.course_checks.controls)
        self.course_checks_row.visible = has_courses
        self.no_saved_courses_text.visible = not has_courses

    def checked_course_ids(self) -> list[str]:
        """체크한 과목의 id 목록."""
        return [
            check.data
            for check in self.course_checks.controls
            if isinstance(check, ft.Checkbox) and check.value
        ]

    def on_fetch(self, _: ft.Event) -> None:
        try:
            typed_ids = parse_course_ids(self.course_field.value or "") or []
        except JobError as error:
            self.show_message(str(error))
            return
        # 체크한 과목 + 칸에 적은 과목 (겹치면 한 번만). 둘 다 없으면 None = 전체 과목
        course_ids = list(dict.fromkeys(self.checked_course_ids() + typed_ids)) or None
        self.show_message("")
        settings = load_settings()
        save_dir = settings.save_path()
        login_method = settings.login_method
        self.run_job(
            "자료 받기",
            lambda: fetch(course_ids, save_dir, login_method, self.show_progress),
        )

    def on_open_folder(self, _: ft.Event) -> None:
        open_folder(load_settings().save_path())

    def show_message(self, text: str) -> None:
        """입력값 문제를 버튼 아래에 빨간 글자로 보여 준다. 빈 글자면 숨긴다."""
        self.message.value = text
        self.message.visible = bool(text)
        self.message.update()
