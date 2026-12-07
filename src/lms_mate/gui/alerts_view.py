"""'알림 및 캘린더' 탭: 마감 임박 강의·미제출 과제·공지 일정 확인 및 핸드폰 알림·캘린더 내보내기."""

import os
import subprocess
import sys
from collections.abc import Callable
from datetime import datetime

import flet as ft

from lms_mate.alerts import (
    AlertItem,
    collect_pending_alerts,
    dispatch_phone_notifications,
    sync_phone_reminders,
)
from lms_mate.calendar_export import generate_ics_calendar
from lms_mate.config import CALENDAR_FILENAME
from lms_mate.gui.widgets import RunJob, ShowProgress, section_card, small_text
from lms_mate.jobs import recheck_alerts
from lms_mate.settings import load_settings


class AlertsView:
    def __init__(
        self,
        run_job: RunJob,
        show_progress: ShowProgress,
        on_screen: Callable[[Callable[[], None]], None] | None = None,
    ) -> None:
        self.run_job = run_job
        self.show_progress = show_progress
        self._on_screen = on_screen

        # 동영상 강의 목록 UI
        self.lectures_col = ft.Column(spacing=6)
        # 과제 목록 UI
        self.assignments_col = ft.Column(spacing=6)
        # 공지 일정 목록 UI
        self.notices_col = ft.Column(spacing=6)

        # 핸드폰 알림·캘린더 버튼을 누른 결과 문구 (처음에는 숨김)
        self.status_text = ft.Text(size=13, color=ft.Colors.PRIMARY, visible=False)

        # 다른 탭과 같은 모양: 아이콘만 쓰고 글자에는 이모지를 넣지 않는다.
        self.send_phone_button = ft.FilledButton(
            content="핸드폰으로 알림 보내기",
            icon=ft.Icons.PHONELINK_RING,
            on_click=self.on_send_phone_alert,
        )
        self.open_calendar_button = ft.Button(
            content="캘린더(.ics) 파일 열기",
            icon=ft.Icons.CALENDAR_MONTH,
            on_click=self.on_open_calendar,
        )
        # 새로고침: 지금 보이는 강의·과제만 LMS에서 다시 확인한다. (jobs.recheck_alerts)
        self.refresh_button = ft.Button(
            content="새로고침",
            icon=ft.Icons.REFRESH,
            tooltip="보이는 강의·과제만 LMS에서 출석·제출 여부를 다시 확인합니다",
            on_click=self.on_recheck,
        )
        # 다른 작업이 도는 동안 막아 둘 버튼 (app.py가 사용)
        self.action_buttons: list[ft.Control] = [
            self.send_phone_button,
            self.refresh_button,
        ]

        # 맨 위 카드: 자료 받기·강의 보기 탭처럼 제목, 설명, 그 아래 버튼
        alerts_card = section_card(
            "알림·캘린더",
            small_text(
                "'자료 받기'로 받아 둔 자료에서 마감이 다가오는 강의·미제출 과제와 "
                "공지사항 속 일정을 모아 보여 줍니다.\n"
                "핸드폰 알림은 설정 탭에 적은 토픽(ntfy.sh)으로 보내고, "
                "캘린더(.ics) 파일은 휴대폰·구글 캘린더에 가져올 수 있습니다.\n"
                "새로고침은 아래에 보이는 강의·과제가 있는 과목만 LMS에서 "
                "출석·제출 여부를 다시 확인합니다."
            ),
            ft.Row(
                [
                    self.send_phone_button,
                    self.open_calendar_button,
                    self.refresh_button,
                ],
                wrap=True,
            ),
            self.status_text,
        )

        self.content = ft.Column(
            [
                alerts_card,
                ft.Container(
                    ft.Column(
                        [
                            section_card(
                                "마감 임박 동영상 강의 (우선순위 순)",
                                ft.Text(
                                    "아직 시청하지 않은 강의 중 마감이 얼마 남지 않은 강의입니다.",
                                    size=12,
                                    color=ft.Colors.OUTLINE,
                                ),
                                self.lectures_col,
                            ),
                            section_card(
                                "미제출 과제 (마감 임박 순)",
                                ft.Text(
                                    "제출되지 않은 상태에서 마감 시간이 다가오는 과제입니다.",
                                    size=12,
                                    color=ft.Colors.OUTLINE,
                                ),
                                self.assignments_col,
                            ),
                            section_card(
                                "공지사항 감지 일정 (캘린더 연동)",
                                ft.Text(
                                    "공지사항에서 감지된 시험, 퀴즈, 휴강 등의 일정입니다.",
                                    size=12,
                                    color=ft.Colors.OUTLINE,
                                ),
                                self.notices_col,
                            ),
                        ],
                        scroll=ft.ScrollMode.AUTO,
                        # 카드 세 개가 내용 길이와 상관없이 같은 너비가 되게 한다.
                        horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
                    ),
                    expand=True,
                ),
            ],
            expand=True,
            spacing=10,
            # 맨 위 카드도 강의 보기 탭처럼 양옆을 꽉 채운다.
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
        )

    def refresh(self) -> None:
        """저장된 데이터를 읽어 마감 임박 목록을 갱신한다."""
        settings = load_settings()
        save_dir = settings.save_path()

        now = datetime.now()
        lectures, assignments, notices = collect_pending_alerts(save_dir, settings, now)

        # 1. 강의 목록 갱신
        self.lectures_col.controls.clear()
        if not lectures:
            self.lectures_col.controls.append(
                ft.Text(
                    "현재 마감 임박한 미시청 강의가 없습니다.",
                    size=13,
                    color=ft.Colors.OUTLINE,
                )
            )
        else:
            for item in lectures:
                self.lectures_col.controls.append(
                    self._build_item_row(item, ft.Colors.AMBER_700)
                )

        # 2. 과제 목록 갱신
        self.assignments_col.controls.clear()
        if not assignments:
            self.assignments_col.controls.append(
                ft.Text(
                    "현재 마감 임박한 미제출 과제가 없습니다.",
                    size=13,
                    color=ft.Colors.OUTLINE,
                )
            )
        else:
            for item in assignments:
                self.assignments_col.controls.append(
                    self._build_item_row(item, ft.Colors.RED_700)
                )

        # 3. 공지 일정 갱신
        self.notices_col.controls.clear()
        if not notices:
            self.notices_col.controls.append(
                ft.Text(
                    "감지된 공지 일정이 없습니다.", size=13, color=ft.Colors.OUTLINE
                )
            )
        else:
            for item in notices:
                self.notices_col.controls.append(
                    self._build_item_row(item, ft.Colors.BLUE_700)
                )

        try:
            self.content.update()
        except RuntimeError:
            pass

    def on_recheck(self, _: ft.Event) -> None:
        """보이는 강의·과제만 LMS에서 다시 확인한다. 끝나면 app.py가 refresh()로 목록을 다시 그린다."""
        settings = load_settings()
        save_dir = settings.save_path()
        login_method = settings.login_method
        self.run_job(
            "알림 새로고침",
            lambda: recheck_alerts(save_dir, login_method, self.show_progress),
        )

    def _build_item_row(self, item: AlertItem, badge_color: str) -> ft.Container:
        """개별 알림 항목 카드 컴포넌트."""
        return ft.Container(
            content=ft.Row(
                [
                    ft.Container(
                        content=ft.Text(
                            item.time_remaining_str,
                            size=11,
                            color=ft.Colors.WHITE,
                            weight=ft.FontWeight.BOLD,
                        ),
                        bgcolor=badge_color,
                        padding=ft.Padding.symmetric(horizontal=8, vertical=4),
                        border_radius=6,
                    ),
                    ft.Column(
                        [
                            ft.Text(
                                f"[{item.course_name}] {item.title}",
                                size=13,
                                weight=ft.FontWeight.W_600,
                            ),
                            ft.Text(
                                f"마감: {item.deadline_str}  |  {item.details}",
                                size=11,
                                color=ft.Colors.OUTLINE,
                            ),
                        ],
                        expand=True,
                        spacing=2,
                    ),
                    ft.TextButton(
                        content="바로가기",
                        url=item.url if item.url else None,
                        icon=ft.Icons.OPEN_IN_NEW,
                    )
                    if item.url
                    else ft.Container(),
                ],
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            padding=8,
            border=ft.Border.all(1, ft.Colors.OUTLINE_VARIANT),
            border_radius=8,
        )

    def _set_status(self, message: str, color: str = ft.Colors.PRIMARY) -> None:
        def apply() -> None:
            self.status_text.value = message
            self.status_text.color = color
            self.status_text.visible = True

        if self._on_screen is not None:
            self._on_screen(apply)
        else:
            apply()
            try:
                self.status_text.update()
            except RuntimeError:
                pass

    def on_send_phone_alert(self, _: ft.Event) -> None:
        """핸드폰으로 즉시 알림 전송."""
        settings = load_settings()
        if not settings.phone_alert_topic:
            self._set_status(
                "설정 탭에서 '핸드폰 알림 토픽'을 먼저 입력해 주세요.",
                ft.Colors.ERROR,
            )
            return

        def job() -> None:
            self._set_status("핸드폰으로 알림 전송 중...")
            count, msg = dispatch_phone_notifications(
                settings.save_path(), settings, force=True
            )
            print(msg)
            # 마감 전 알림 예약도 지금 자료에 맞춘다.
            print(sync_phone_reminders(settings.save_path(), settings))
            self._set_status(
                msg,
                ft.Colors.PRIMARY if count > 0 else ft.Colors.OUTLINE,
            )

        self.run_job("핸드폰 알림 보내기", job)

    def on_open_calendar(self, _: ft.Event) -> None:
        """캘린더 ics 파일을 지금 데이터로 새로 만든 뒤 연다.

        예전 파일이 있어도 다시 만든다. (지난 일정·잘못 찾은 일정이 휴대폰으로 넘어가지 않게)
        """
        settings = load_settings()
        cal_path = settings.save_path() / CALENDAR_FILENAME
        generate_ics_calendar(settings.save_path(), cal_path, settings)

        try:
            if sys.platform == "win32":
                os.startfile(str(cal_path))
            elif sys.platform == "darwin":
                subprocess.run(["open", str(cal_path)], check=False)
            else:
                subprocess.run(["xdg-open", str(cal_path)], check=False)
            self.status_text.value = f"캘린더 파일을 열었습니다: {cal_path.name}"
        except OSError as e:
            self.status_text.value = f"캘린더 파일 열기 실패: {e}"
        self.status_text.visible = True
        self.status_text.update()
