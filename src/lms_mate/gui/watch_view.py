"""'강의 보기' 탭: 아직 출석이 안 된 영상 강의를 차례로 하나씩 재생한다.

볼 영상 목록은 '자료 받기'로 받아 둔 과목별 data.json에서 읽는다. (saved_courses.py)
출석 인정 기간이 지난 영상도 목록 아래쪽에 회색으로 보이고,
'모든 영상 시청'을 체크했을 때만 기간 안 영상 다음에 이어서 재생한다.
재생은 jobs.watch가 하고, 진행 상황은 창 아래 진행 막대에 보인다.
"""

import threading
from datetime import datetime

import flet as ft

from lms_mate.gui.widgets import (
    OnScreen,
    RunJob,
    ShowProgress,
    section_card,
    small_text,
)
from lms_mate.jobs import watch
from lms_mate.lms.watcher import format_clock
from lms_mate.saved_courses import PendingLecture, list_unwatched_lectures
from lms_mate.settings import load_settings


class WatchView:
    def __init__(
        self, run_job: RunJob, show_progress: ShowProgress, on_screen: OnScreen
    ) -> None:
        self.run_job = run_job
        self.show_progress = show_progress
        self.on_screen = on_screen
        # 중지 버튼을 누르면 켜진다. 재생 작업이 이 값을 보고 멈춘다.
        self.stop_requested = threading.Event()
        self.running = False
        # 이번 작업에서 끝까지 본 영상 (재생 창 주소). 출석을 다시 받기 전(작업 중)에도
        # 목록에서 바로 빼려고 기억한다. 작업이 끝나 출석을 다시 받으면 비운다.
        self.watched: set[str] = set()
        # 화면에 보이는 영상: 기간 안 영상(마감 순) 다음에 기간이 지난 영상(expired)
        self.lectures: list[PendingLecture] = []

        self.lecture_list = ft.Column(spacing=6, scroll=ft.ScrollMode.AUTO)
        # '볼 영상' 제목 옆에 붙는 남은 개수·합친 길이
        self.count_text = small_text("")
        self.start_button = ft.FilledButton(
            content="강의 보기 시작", icon=ft.Icons.PLAY_ARROW, on_click=self.on_start
        )
        # 체크하면 출석 인정 기간이 지난 영상까지 본다. (기본은 기간 안 영상만)
        self.include_expired_check = ft.Checkbox(
            label="모든 영상 시청 (기간 지난 영상 포함)", value=False
        )
        self.stop_button = ft.Button(
            content="중지", icon=ft.Icons.STOP, on_click=self.on_stop, visible=False
        )
        self.message = ft.Text(color=ft.Colors.ERROR, visible=False)

        # 다른 작업이 도는 동안 막아 둘 버튼 (app.py가 사용). 중지 버튼은 막지 않는다.
        self.action_buttons: list[ft.Control] = [
            self.start_button,
            self.include_expired_check,
        ]

        watch_card = section_card(
            "강의 보기",
            small_text(
                "출석이 안 된 영상 강의를 마감이 빠른 순서로 하나씩 1배속으로 끝까지 재생합니다.\n"
                "학교 LMS가 동시 재생을 막아서 한 번에 한 영상만 봅니다. "
                "브라우저 창은 최소화되고 소리는 꺼집니다.\n"
                "다 본 영상은 목록에서 바로 빠지고, 끝나면 그 과목의 출석 현황을 다시 받아 "
                "출석이 인정됐는지 진행 기록에 알려 줍니다.\n"
                "출석 기간이 지난 영상(회색)은 '모든 영상 시청'을 체크했을 때만 "
                "기간 안 영상 다음에 봅니다. 봐도 출석에는 반영되지 않습니다."
            ),
            # 줄바꿈(wrap) 없이 한 줄: 체크박스가 시작 버튼 바로 옆에 오게 한다.
            ft.Row([self.start_button, self.include_expired_check, self.stop_button]),
            self.message,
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
                ft.Row(
                    [
                        ft.Text("볼 영상", size=12, weight=ft.FontWeight.BOLD),
                        self.count_text,
                    ]
                ),
                list_box,
            ],
            expand=True,
            # 볼 영상이 없어도 목록 상자가 좁은 막대로 줄지 않게 양옆을 꽉 채운다.
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
        )

    def refresh(self) -> None:
        """볼 영상 목록을 다시 읽는다. (탭을 열 때·작업이 끝날 때 app.py가 부름)"""
        save_dir = load_settings().save_path()
        self.lectures = [
            lecture
            for lecture in list_unwatched_lectures(
                save_dir, datetime.now(), include_expired=True
            )
            if lecture.viewer_url not in self.watched
        ]
        in_period = [lecture for lecture in self.lectures if not lecture.expired]
        expired = [lecture for lecture in self.lectures if lecture.expired]

        rows: list[ft.Control] = []
        if not in_period:
            # 기간 안 영상이 없으면 빈 상자 대신 상자 안(맨 위)에 안내를 적는다.
            rows.append(
                small_text(
                    "지금 출석 기간 안인 영상이 없습니다."
                    if expired
                    else "지금 볼 영상이 없습니다. (출석 X인 영상만 보입니다)"
                )
            )
        rows += [lecture_row(lecture) for lecture in self.lectures]
        self.lecture_list.controls = rows

        self.count_text.value = f"{len(in_period)}개 남음"
        if in_period:
            total = sum(lecture.length_seconds or 0 for lecture in in_period)
            self.count_text.value += f" · 모두 합쳐 약 {format_clock(total)}"
        if expired:
            self.count_text.value += f" · 출석 기간 지난 영상 {len(expired)}개"
        if self.watched:
            self.count_text.value += (
                f" · 이번에 끝까지 본 영상 {len(self.watched)}개는 목록에서 뺐습니다"
            )
        self.stop_button.visible = self.running

    def lectures_to_watch(self) -> list[PendingLecture]:
        """'강의 보기 시작'으로 볼 영상. 체크하지 않으면 기간이 지난 영상은 뺀다."""
        if self.include_expired_check.value:
            return list(self.lectures)
        return [lecture for lecture in self.lectures if not lecture.expired]

    def on_start(self, _: ft.Event) -> None:
        lectures = self.lectures_to_watch()
        if not lectures and self.lectures:
            # 기간이 지난 영상만 남았는데 체크를 안 한 경우
            self.show_message(
                "출석 기간 안인 영상이 없습니다. "
                "기간이 지난 영상도 보려면 '모든 영상 시청'을 체크하세요."
            )
            return
        self.show_message("")
        settings = load_settings()
        self.stop_requested.clear()
        self.running = True
        self.stop_button.visible = True
        self.stop_button.disabled = False
        self.stop_button.update()

        def job() -> None:
            try:
                watch(
                    lectures,
                    settings.save_path(),
                    settings.login_method,
                    should_stop=self.stop_requested.is_set,
                    on_progress=self.show_progress,
                    on_watched=self.on_watched,
                )
                # 출석 현황을 다시 받았으니, 이제 목록은 data.json대로 보여 준다.
                # (본 영상이 아직 출석 X면 다시 목록에 나온다)
                self.watched.clear()
            finally:
                self.running = False

        self.run_job("강의 보기", job)

    def on_watched(self, lecture: PendingLecture) -> None:
        """영상 하나를 끝까지 봤을 때 (작업 스레드에서 불림): 목록에서 바로 뺀다."""
        self.watched.add(lecture.viewer_url)
        self.on_screen(self.refresh)

    def on_stop(self, _: ft.Event) -> None:
        """지금 영상을 멈추고 끝낸다. (몇 초 안에 브라우저가 닫힌다)"""
        self.stop_requested.set()
        self.stop_button.disabled = True
        self.stop_button.update()

    def show_message(self, text: str) -> None:
        """버튼 아래에 빨간 글자로 알린다. 빈 글자면 숨긴다."""
        self.message.value = text
        self.message.visible = bool(text)
        try:
            self.message.update()
        except RuntimeError:
            pass  # 아직 창에 붙기 전(테스트 등)


def lecture_row(lecture: PendingLecture) -> ft.Control:
    """볼 영상 한 줄: 과목 · 주차 제목 / 길이 · 마감

    출석 기간이 지난 영상은 글씨를 회색으로 하고 '출석 기간 지남'을 붙여 구분한다.
    """
    length = (
        format_clock(lecture.length_seconds)
        if lecture.length_seconds is not None
        else "길이 모름"
    )
    deadline = "출석 기간 지남" if lecture.expired else "마감"
    title_color = ft.Colors.OUTLINE if lecture.expired else None
    detail_color = (
        ft.Colors.OUTLINE if lecture.expired else ft.Colors.ON_SURFACE_VARIANT
    )
    return ft.Column(
        [
            ft.Text(f"{lecture.week} {lecture.title}", size=13, color=title_color),
            ft.Text(
                f"{lecture.course_name} · {length} · {deadline} "
                f"{lecture.end:%m-%d %H:%M}",
                size=12,
                color=detail_color,
            ),
        ],
        spacing=0,
    )
