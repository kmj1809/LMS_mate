"""'강의 보기' 탭: 아직 출석이 안 된 영상 강의를 차례로 하나씩 재생한다.

볼 영상 목록은 '자료 받기'로 받아 둔 과목별 data.json에서 읽는다. (saved_courses.py)
재생은 jobs.watch가 하고, 진행 상황은 창 아래 진행 막대에 보인다.
"""

import threading
from datetime import datetime

import flet as ft

from lms_mate.gui.widgets import RunJob, ShowProgress, section_card, small_text
from lms_mate.jobs import watch
from lms_mate.lms.watcher import format_clock
from lms_mate.saved_courses import PendingLecture, list_unwatched_lectures
from lms_mate.settings import load_settings


class WatchView:
    def __init__(self, run_job: RunJob, show_progress: ShowProgress) -> None:
        self.run_job = run_job
        self.show_progress = show_progress
        # 중지 버튼을 누르면 켜진다. 재생 작업이 이 값을 보고 멈춘다.
        self.stop_requested = threading.Event()
        self.running = False
        # 이번에 끝까지 본 영상 (재생 창 주소). data.json은 '자료 받기'를 다시 해야 바뀌므로,
        # 그 전까지 목록에서 빼 두려고 기억한다.
        self.watched: set[str] = set()
        self.lectures: list[PendingLecture] = []

        self.lecture_list = ft.Column(spacing=6, scroll=ft.ScrollMode.AUTO)
        self.summary_text = small_text("")
        self.start_button = ft.FilledButton(
            content="강의 보기 시작", icon=ft.Icons.PLAY_ARROW, on_click=self.on_start
        )
        self.stop_button = ft.Button(
            content="중지", icon=ft.Icons.STOP, on_click=self.on_stop, visible=False
        )

        # 다른 작업이 도는 동안 막아 둘 버튼 (app.py가 사용). 중지 버튼은 막지 않는다.
        self.action_buttons: list[ft.Control] = [self.start_button]

        watch_card = section_card(
            "강의 보기",
            small_text(
                "출석이 안 된 영상 강의를 마감이 빠른 순서로 하나씩 1배속으로 끝까지 재생합니다.\n"
                "학교 LMS가 동시 재생을 막아서 한 번에 한 영상만 봅니다. "
                "브라우저 창은 최소화되고 소리는 꺼집니다.\n"
                "목록은 마지막 '자료 받기' 기준입니다. 다 본 뒤 '자료 받기'를 하면 출석이 반영됩니다."
            ),
            ft.Row([self.start_button, self.stop_button]),
            self.summary_text,
        )
        list_box = ft.Container(
            self.lecture_list,
            expand=True,
            padding=8,
            border=ft.Border.all(1, ft.Colors.OUTLINE_VARIANT),
            border_radius=8,
        )
        self.content = ft.Column(
            [
                watch_card,
                ft.Text("볼 영상", size=12, weight=ft.FontWeight.BOLD),
                list_box,
            ],
            expand=True,
        )

    def refresh(self) -> None:
        """볼 영상 목록을 다시 읽는다. (탭을 열 때·작업이 끝날 때 app.py가 부름)"""
        save_dir = load_settings().save_path()
        self.lectures = [
            lecture
            for lecture in list_unwatched_lectures(save_dir, datetime.now())
            if lecture.viewer_url not in self.watched
        ]
        self.lecture_list.controls = [lecture_row(lecture) for lecture in self.lectures]

        total = sum(lecture.length_seconds or 0 for lecture in self.lectures)
        if self.lectures:
            self.summary_text.value = (
                f"볼 영상 {len(self.lectures)}개, 모두 합쳐 약 {format_clock(total)}"
            )
        else:
            self.summary_text.value = (
                "지금 볼 영상이 없습니다. (출석 X이고 아직 기간 안인 영상만 보입니다)"
            )
        if self.watched:
            self.summary_text.value += (
                f" · 이번에 끝까지 본 영상 {len(self.watched)}개는 목록에서 뺐습니다"
            )
        self.stop_button.visible = self.running

    def on_start(self, _: ft.Event) -> None:
        lectures = list(self.lectures)
        login_method = load_settings().login_method
        self.stop_requested.clear()
        self.running = True
        self.stop_button.visible = True
        self.stop_button.disabled = False
        self.stop_button.update()

        def job() -> None:
            try:
                watch(
                    lectures,
                    login_method,
                    should_stop=self.stop_requested.is_set,
                    on_progress=self.show_progress,
                    on_watched=lambda lecture: self.watched.add(lecture.viewer_url),
                )
            finally:
                self.running = False

        self.run_job("강의 보기", job)

    def on_stop(self, _: ft.Event) -> None:
        """지금 영상을 멈추고 끝낸다. (몇 초 안에 브라우저가 닫힌다)"""
        self.stop_requested.set()
        self.stop_button.disabled = True
        self.stop_button.update()


def lecture_row(lecture: PendingLecture) -> ft.Control:
    """볼 영상 한 줄: 과목 · 주차 제목 / 길이 · 마감"""
    length = (
        format_clock(lecture.length_seconds)
        if lecture.length_seconds is not None
        else "길이 모름"
    )
    return ft.Column(
        [
            ft.Text(f"{lecture.week} {lecture.title}", size=13),
            small_text(
                f"{lecture.course_name} · {length} · 마감 {lecture.end:%m-%d %H:%M}"
            ),
        ],
        spacing=0,
    )
