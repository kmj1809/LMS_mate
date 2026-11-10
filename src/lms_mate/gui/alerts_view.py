"""'알림 및 캘린더' 탭: 마감 임박 강의·미제출 과제·공지 일정 확인 및 핸드폰 알림·캘린더 내보내기."""

from collections.abc import Callable
from datetime import datetime
from pathlib import Path
import os
import subprocess
import sys

import flet as ft

from lms_mate.alerts import (
    AlertItem,
    collect_pending_alerts,
    dispatch_phone_notifications,
)
from lms_mate.calendar_export import generate_ics_calendar
from lms_mate.gui.widgets import section_card
from lms_mate.settings import load_settings


class AlertsView:
    def __init__(self, run_job: Callable[[Callable[[], None]], None]) -> None:
        self.run_job = run_job

        # 동영상 강의 목록 UI
        self.lectures_col = ft.Column(spacing=6)
        # 과제 목록 UI
        self.assignments_col = ft.Column(spacing=6)
        # 공지 일정 목록 UI
        self.notices_col = ft.Column(spacing=6)

        # 상태 및 핸드폰 알림 상태 문구
        self.status_text = ft.Text(size=13, color=ft.Colors.PRIMARY)

        self.content = ft.Column(
            [
                ft.Row(
                    [
                        ft.Text("알림 및 캘린더", size=20, weight=ft.FontWeight.BOLD),
                        ft.Container(expand=True),
                        ft.FilledButton(
                            "📱 핸드폰으로 알림 보내기",
                            icon=ft.Icons.PHONELINK_RING,
                            on_click=self.on_send_phone_alert,
                        ),
                        ft.OutlinedButton(
                            "📅 캘린더(.ics) 파일 열기",
                            icon=ft.Icons.CALENDAR_MONTH,
                            on_click=self.on_open_calendar,
                        ),
                        ft.IconButton(
                            icon=ft.Icons.REFRESH,
                            tooltip="새로고침",
                            on_click=lambda _: self.refresh(),
                        ),
                    ],
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                ),
                self.status_text,
                ft.Divider(height=1),
                ft.Container(
                    ft.Column(
                        [
                            section_card(
                                "🎬 마감 임박 동영상 강의 (우선순위 순)",
                                [
                                    ft.Text(
                                        "아직 시청하지 않은 강의 중 마감이 얼마 남지 않은 강의입니다.",
                                        size=12,
                                        color=ft.Colors.OUTLINE,
                                    ),
                                    self.lectures_col,
                                ],
                            ),
                            section_card(
                                "⚠️ 미제출 과제 (마감 임박 순)",
                                [
                                    ft.Text(
                                        "제출되지 않은 상태에서 마감 시간이 다가오는 과제입니다.",
                                        size=12,
                                        color=ft.Colors.OUTLINE,
                                    ),
                                    self.assignments_col,
                                ],
                            ),
                            section_card(
                                "📅 공지사항 감지 일정 (캘린더 연동)",
                                [
                                    ft.Text(
                                        "공지사항에서 감지된 시험, 퀴즈, 휴강 등의 일정입니다.",
                                        size=12,
                                        color=ft.Colors.OUTLINE,
                                    ),
                                    self.notices_col,
                                ],
                            ),
                        ],
                        scroll=ft.ScrollMode.AUTO,
                    ),
                    expand=True,
                ),
            ],
            expand=True,
            spacing=10,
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
                ft.Text("현재 마감 임박한 미시청 강의가 없습니다. 🎉", size=13, color=ft.Colors.OUTLINE)
            )
        else:
            for item in lectures:
                self.lectures_col.controls.append(self._build_item_row(item, ft.Colors.AMBER_700))

        # 2. 과제 목록 갱신
        self.assignments_col.controls.clear()
        if not assignments:
            self.assignments_col.controls.append(
                ft.Text("현재 마감 임박한 미제출 과제가 없습니다. 🎉", size=13, color=ft.Colors.OUTLINE)
            )
        else:
            for item in assignments:
                self.assignments_col.controls.append(self._build_item_row(item, ft.Colors.RED_700))

        # 3. 공지 일정 갱신
        self.notices_col.controls.clear()
        if not notices:
            self.notices_col.controls.append(
                ft.Text("감지된 공지 일정이 없습니다.", size=13, color=ft.Colors.OUTLINE)
            )
        else:
            for item in notices:
                self.notices_col.controls.append(self._build_item_row(item, ft.Colors.BLUE_700))

        try:
            self.content.update()
        except RuntimeError:
            pass


    def _build_item_row(self, item: AlertItem, badge_color: str) -> ft.Container:
        """개별 알림 항목 카드 컴포넌트."""
        return ft.Container(
            content=ft.Row(
                [
                    ft.Container(
                        content=ft.Text(item.time_remaining_str, size=11, color=ft.Colors.WHITE, weight=ft.FontWeight.BOLD),
                        bgcolor=badge_color,
                        padding=ft.Padding.symmetric(horizontal=8, vertical=4),
                        border_radius=6,
                    ),
                    ft.Column(
                        [
                            ft.Text(f"[{item.course_name}] {item.title}", size=13, weight=ft.FontWeight.W_600),
                            ft.Text(f"마감: {item.deadline_str}  |  {item.details}", size=11, color=ft.Colors.OUTLINE),
                        ],
                        expand=True,
                        spacing=2,
                    ),
                    ft.TextButton(
                        "바로가기",
                        url=item.url if item.url else None,
                        icon=ft.Icons.OPEN_IN_NEW,
                    ) if item.url else ft.Container(),
                ],
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            padding=8,
            border=ft.Border.all(1, ft.Colors.OUTLINE_VARIANT),
            border_radius=8,
        )

    def on_send_phone_alert(self, _: ft.ControlEvent) -> None:
        """핸드폰으로 즉시 알림 전송."""
        settings = load_settings()
        if not settings.phone_alert_topic:
            self.status_text.value = "⚠️ 설정 탭에서 '핸드폰 알림 토픽'을 먼저 입력해 주세요."
            self.status_text.color = ft.Colors.ERROR
            self.status_text.update()
            return

        def job() -> None:
            self.status_text.value = "핸드폰으로 알림 전송 중..."
            self.status_text.update()
            count, msg = dispatch_phone_notifications(settings.save_path(), settings, force=True)
            self.status_text.value = f"📱 {msg}"
            self.status_text.color = ft.Colors.PRIMARY if count > 0 else ft.Colors.OUTLINE
            self.status_text.update()

        self.run_job(job)

    def on_open_calendar(self, _: ft.ControlEvent) -> None:
        """생성된 캘린더 ics 파일 열기."""
        settings = load_settings()
        cal_path = settings.save_path() / "lms_mate_calendar.ics"
        if not cal_path.exists():
            # 캘린더 파일 즉시 생성
            generate_ics_calendar(settings.save_path(), cal_path, settings)

        try:
            if sys.platform == "win32":
                os.startfile(str(cal_path))
            elif sys.platform == "darwin":
                subprocess.run(["open", str(cal_path)], check=False)
            else:
                subprocess.run(["xdg-open", str(cal_path)], check=False)
            self.status_text.value = f"📅 캘린더 파일을 열었습니다: {cal_path.name}"
        except Exception as e:
            self.status_text.value = f"캘린더 파일 열기 실패: {e}"
        self.status_text.update()

