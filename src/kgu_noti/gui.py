"""KGU_Noti 프로그램 화면 (`uv run kgu-noti`). Flet으로 만든 창 하나.

할 수 있는 일
- 로그인 관리: 직접 로그인, 자동 로그인 켜기·끄기, 현재 로그인 상태 보기
- 자료 받기: 저장 폴더·과목(비우면 전체)을 정하고 받기, 진행 기록 표시, 저장 폴더 열기

로그인·수집은 시간이 오래 걸리므로 별도 스레드에서 돌리고,
그동안 나오는 print 출력을 진행 기록 창으로 옮긴다. 자료 받기 작업 자체는 jobs.py에 있다.
"""

import os
import subprocess
import sys
import threading
from collections.abc import Callable
from contextlib import redirect_stdout
from pathlib import Path

import flet as ft

from kgu_noti.config import DEFAULT_SAVE_DIR, STATE_FILE
from kgu_noti.jobs import JobError, fetch, friendly_errors, parse_course_ids
from kgu_noti.lms.auth import enable_auto_login, login
from kgu_noti.lms.credentials import (
    Credentials,
    auto_login_username,
    delete_credentials,
)


class LineWriter:
    """print 출력을 한 줄씩 모아 함수(on_line)로 넘긴다. redirect_stdout에 쓴다."""

    def __init__(self, on_line: Callable[[str], None]) -> None:
        self._on_line = on_line
        self._buffer = ""

    def write(self, text: str) -> int:
        self._buffer += text
        while "\n" in self._buffer:
            line, self._buffer = self._buffer.split("\n", 1)
            self._on_line(line)
        return len(text)

    def flush(self) -> None:
        if self._buffer:
            self._on_line(self._buffer)
            self._buffer = ""


def open_folder(folder: Path) -> None:
    """운영체제 파일 탐색기(맥: Finder, 윈도우: 탐색기)로 폴더를 연다."""
    folder.mkdir(parents=True, exist_ok=True)
    if sys.platform == "win32":
        os.startfile(folder)
    elif sys.platform == "darwin":
        subprocess.run(["open", str(folder)], check=False)
    else:
        subprocess.run(["xdg-open", str(folder)], check=False)


class KguNotiApp:
    """창에 들어가는 화면 요소와 버튼 동작을 모은 클래스."""

    def __init__(self, page: ft.Page) -> None:
        self.page = page
        self.login_done = (
            threading.Event()
        )  # 직접 로그인에서 '로그인 완료' 버튼을 누르면 켜짐

        # ---------- 로그인 영역 ----------
        self.session_text = ft.Text()
        self.auto_login_text = ft.Text()
        self.manual_login_button = ft.Button(
            content="직접 로그인", icon=ft.Icons.LOGIN, on_click=self.on_manual_login
        )
        self.login_done_button = ft.FilledButton(
            content="로그인 완료",
            icon=ft.Icons.CHECK,
            visible=False,
            on_click=self.on_login_done,
        )
        # 글자와 아이콘은 refresh_status에서 상태에 맞게 바꾼다.
        self.auto_login_button = ft.Button(
            content="자동 로그인 켜기",
            icon=ft.Icons.KEY,
            on_click=self.on_toggle_auto_login,
        )

        # ---------- 자료 받기 영역 ----------
        self.save_dir_field = ft.TextField(
            label="저장 폴더", value=str(DEFAULT_SAVE_DIR), expand=True
        )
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
        self.progress = ft.ProgressRing(width=18, height=18, visible=False)

        # ---------- 진행 기록 ----------
        self.log_view = ft.ListView(expand=True, spacing=2, auto_scroll=True)

        # ---------- 자동 로그인 입력창 ----------
        self.username_field = ft.TextField(label="LMS 아이디", autofocus=True)
        self.password_field = ft.TextField(
            label="LMS 비밀번호", password=True, can_reveal_password=True
        )
        self.auto_login_dialog = ft.AlertDialog(
            title=ft.Text("자동 로그인 켜기"),
            content=ft.Column(
                [
                    ft.Text(
                        "실제로 로그인해 보고 성공하면 비밀번호를\n"
                        "운영체제 보관함(맥: 키체인, 윈도우: 자격 증명 관리자)에 저장합니다.",
                        size=12,
                    ),
                    self.username_field,
                    self.password_field,
                ],
                tight=True,
            ),
            actions=[
                ft.TextButton(content="취소", on_click=self.on_cancel_auto_login),
                ft.FilledButton(content="켜기", on_click=self.on_confirm_auto_login),
            ],
        )

        # 작업 중에 막아 둘 버튼들
        self.action_buttons = [
            self.manual_login_button,
            self.auto_login_button,
            self.fetch_button,
        ]

    def build(self) -> None:
        """창에 화면 요소를 배치한다."""
        page = self.page
        page.title = "KGU_Noti - 경기대 LMS 도우미"
        page.window.width = 640
        page.window.height = 820
        page.padding = 20

        login_card = ft.Card(
            ft.Container(
                ft.Column(
                    [
                        ft.Text("로그인", size=18, weight=ft.FontWeight.BOLD),
                        self.session_text,
                        self.auto_login_text,
                        ft.Row(
                            [
                                self.manual_login_button,
                                self.login_done_button,
                                self.auto_login_button,
                            ],
                            wrap=True,
                        ),
                    ]
                ),
                padding=16,
            )
        )
        fetch_card = ft.Card(
            ft.Container(
                ft.Column(
                    [
                        ft.Text("자료 받기", size=18, weight=ft.FontWeight.BOLD),
                        ft.Text(
                            "강의계획서·공지사항·강의자료·출석 현황을 받습니다. 이미 받은 것은 건너뜁니다.",
                            size=12,
                        ),
                        ft.Row([self.save_dir_field]),
                        ft.Row([self.course_field]),
                        ft.Row(
                            [
                                self.fetch_button,
                                self.open_folder_button,
                                self.progress,
                            ]
                        ),
                    ]
                ),
                padding=16,
            )
        )
        log_box = ft.Container(
            self.log_view,
            expand=True,
            padding=10,
            border=ft.Border.all(1, ft.Colors.OUTLINE_VARIANT),
            border_radius=8,
        )
        page.add(
            ft.Column(
                [
                    login_card,
                    fetch_card,
                    ft.Text("진행 기록", weight=ft.FontWeight.BOLD),
                    log_box,
                ],
                expand=True,
            )
        )
        self.refresh_status()

    # ---------- 화면 갱신 ----------

    def refresh_status(self) -> None:
        """로그인 상태 글자와 자동 로그인 버튼을 현재 상태에 맞춘다."""
        if STATE_FILE.exists():
            self.session_text.value = "세션(쿠키): 저장됨"
        else:
            self.session_text.value = "세션(쿠키): 없음 — 먼저 로그인하세요"

        username = auto_login_username()
        if username:
            self.auto_login_text.value = f"자동 로그인: 켜짐 ({username})"
            self.auto_login_button.content = "자동 로그인 끄기"
            self.auto_login_button.icon = ft.Icons.KEY_OFF
        else:
            self.auto_login_text.value = "자동 로그인: 꺼짐"
            self.auto_login_button.content = "자동 로그인 켜기"
            self.auto_login_button.icon = ft.Icons.KEY
        self.page.update()

    def log(self, line: str) -> None:
        """진행 기록에 한 줄 추가한다."""
        self.log_view.controls.append(ft.Text(line, size=13, selectable=True))
        self.page.update()

    def set_busy(self, busy: bool) -> None:
        """작업 중이면 버튼을 막고 진행 표시를 보인다."""
        for button in self.action_buttons:
            button.disabled = busy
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
                self.login_done_button.visible = False
                self.set_busy(False)
                self.refresh_status()

        self.page.run_thread(work)

    # ---------- 버튼 동작 ----------

    def on_manual_login(self, _: ft.Event) -> None:
        self.login_done.clear()
        self.login_done_button.visible = True

        def wait_for_button() -> None:
            self.log(
                "열린 브라우저에서 LMS 로그인을 마친 뒤 '로그인 완료' 버튼을 누르세요."
            )
            self.login_done.wait()

        self.run_job("직접 로그인", lambda: login(wait_for_user=wait_for_button))

    def on_login_done(self, _: ft.Event) -> None:
        self.login_done.set()

    def on_toggle_auto_login(self, _: ft.Event) -> None:
        if auto_login_username():
            delete_credentials()
            self.log("자동 로그인을 껐습니다. 보관함의 비밀번호를 삭제했습니다.")
            self.refresh_status()
        else:
            self.page.show_dialog(self.auto_login_dialog)

    def on_cancel_auto_login(self, _: ft.Event) -> None:
        self.password_field.value = ""
        self.page.pop_dialog()

    def on_confirm_auto_login(self, _: ft.Event) -> None:
        username = (self.username_field.value or "").strip()
        password = self.password_field.value or ""
        if not username or not password:
            self.log("! 아이디와 비밀번호를 모두 입력하세요.")
            return
        self.password_field.value = ""  # 입력창에 비밀번호를 남겨 두지 않는다
        self.page.pop_dialog()
        credentials = Credentials(username, password)
        self.run_job("자동 로그인 켜기", lambda: enable_auto_login(credentials))

    def on_fetch(self, _: ft.Event) -> None:
        save_dir = Path(self.save_dir_field.value or DEFAULT_SAVE_DIR).expanduser()
        try:
            course_ids = parse_course_ids(self.course_field.value or "")
        except JobError as error:
            self.log(f"! {error}")
            return
        self.run_job("자료 받기", lambda: fetch(course_ids, save_dir))

    def on_open_folder(self, _: ft.Event) -> None:
        open_folder(Path(self.save_dir_field.value or DEFAULT_SAVE_DIR).expanduser())


def start(page: ft.Page) -> None:
    KguNotiApp(page).build()


def main() -> None:
    ft.run(start)
