"""'설정' 탭. 지금은 로그인 설정만 있다. (다른 설정은 카드를 하나씩 추가)

로그인 방식
- 자동 로그인(기본): 아이디·비밀번호를 운영체제 보관함에 저장해 두고 프로그램이 로그인한다.
- 직접 로그인: 비밀번호를 저장하지 않고, 사용자가 브라우저에서 로그인한 세션(쿠키)만 쓴다.
  직접 로그인으로 바꾸면 저장해 둔 비밀번호를 지운다.
"""

import threading

import flet as ft

from kgu_noti.config import DEFAULT_SAVE_DIR, STATE_FILE
from kgu_noti.gui.widgets import (
    RunJob,
    keep_english_only,
    open_folder,
    section_card,
    small_text,
)
from kgu_noti.lms.auth import enable_auto_login, login
from kgu_noti.lms.credentials import (
    Credentials,
    auto_login_username,
    delete_credentials,
)
from kgu_noti.settings import load_settings, save_settings


class SettingsView:
    def __init__(self, run_job: RunJob) -> None:
        self.run_job = run_job
        # 직접 로그인 중 '로그인 완료' 버튼을 누르면 켜진다.
        self.login_done = threading.Event()

        # ---------- 로그인 방식 ----------
        self.method_group = ft.RadioGroup(
            content=ft.Column(
                [
                    ft.Radio(value="auto", label="자동 로그인 (추천)"),
                    ft.Radio(value="manual", label="직접 로그인"),
                ],
                spacing=0,
            ),
            on_change=self.on_change_method,
        )

        # ---------- 자동 로그인: 계정 ----------
        self.account_text = ft.Text()
        self.username_field = ft.TextField(label="LMS 아이디", width=260)
        self.password_field = ft.TextField(
            label="LMS 비밀번호",
            password=True,
            can_reveal_password=True,
            width=260,
            helper="영어 입력 상태에서 입력하세요 (한/영 키)",
            on_change=self.on_password_change,
        )
        self.save_account_button = ft.FilledButton(
            content="계정 저장", icon=ft.Icons.SAVE, on_click=self.on_save_account
        )
        self.delete_account_button = ft.Button(
            content="계정 지우기", icon=ft.Icons.DELETE, on_click=self.on_delete_account
        )
        self.message = ft.Text(color=ft.Colors.ERROR, visible=False)
        self.auto_box = ft.Column(
            [
                self.account_text,
                # 위쪽 기준 정렬: 비밀번호 칸 아래 안내 글자 때문에 칸이 위로 밀리지 않게
                ft.Row(
                    [self.username_field, self.password_field],
                    wrap=True,
                    vertical_alignment=ft.CrossAxisAlignment.START,
                ),
                ft.Row([self.save_account_button, self.delete_account_button]),
                self.message,
                small_text(
                    "계정 저장을 누르면 실제로 로그인해 보고, 성공했을 때만 저장합니다.\n"
                    "비밀번호는 운영체제 보관함(맥: 키체인, 윈도우: 자격 증명 관리자)에 암호화되어 저장됩니다."
                ),
            ]
        )

        # ---------- 직접 로그인 ----------
        self.manual_login_button = ft.FilledButton(
            content="브라우저에서 로그인",
            icon=ft.Icons.LOGIN,
            on_click=self.on_manual_login,
        )
        self.login_done_button = ft.FilledButton(
            content="로그인 완료",
            icon=ft.Icons.CHECK,
            visible=False,
            on_click=lambda _: self.login_done.set(),
        )
        self.manual_box = ft.Column(
            [
                ft.Row([self.manual_login_button, self.login_done_button]),
                small_text(
                    "열린 브라우저에서 LMS에 로그인한 뒤 '로그인 완료'를 누르세요.\n"
                    "비밀번호는 저장하지 않습니다. 세션이 만료되면 다시 로그인해야 합니다."
                ),
            ]
        )

        # ---------- 세션(쿠키) ----------
        self.session_text = ft.Text()
        self.delete_session_button = ft.Button(
            content="세션 지우기 (로그아웃)",
            icon=ft.Icons.LOGOUT,
            on_click=self.on_delete_session,
        )

        # ---------- 저장 위치 ----------
        self.save_dir_field = ft.TextField(
            label="저장 폴더", expand=True, on_change=self.on_change_save_dir
        )
        self.open_save_dir_button = ft.Button(
            content="폴더 열기",
            icon=ft.Icons.FOLDER_OPEN,
            on_click=lambda _: open_folder(load_settings().save_path()),
        )
        self.reset_save_dir_button = ft.Button(
            content="기본 폴더로",
            icon=ft.Icons.RESTART_ALT,
            on_click=self.on_reset_save_dir,
        )

        # 다른 작업이 도는 동안 막아 둘 버튼 (app.py가 사용)
        self.action_buttons: list[ft.Control] = [
            self.method_group,
            self.save_account_button,
            self.delete_account_button,
            self.manual_login_button,
            self.delete_session_button,
        ]

        self.content = ft.Column(
            [
                section_card(
                    "로그인",
                    small_text("로그인 방식"),
                    self.method_group,
                    ft.Divider(),
                    self.auto_box,
                    self.manual_box,
                    ft.Divider(),
                    ft.Row([self.session_text, self.delete_session_button], wrap=True),
                ),
                section_card(
                    "저장 위치",
                    small_text(
                        "받은 자료를 저장할 폴더입니다. 입력하면 바로 저장됩니다."
                    ),
                    ft.Row([self.save_dir_field]),
                    ft.Row([self.open_save_dir_button, self.reset_save_dir_button]),
                ),
            ],
            scroll=ft.ScrollMode.AUTO,
        )

    # ---------- 화면 갱신 ----------

    def refresh(self) -> None:
        """저장된 설정·계정·세션에 맞춰 화면을 바꾼다. (작업이 끝날 때마다 app.py가 부름)"""
        settings = load_settings()
        method = settings.login_method
        self.method_group.value = method
        self.save_dir_field.value = settings.save_dir
        self.auto_box.visible = method == "auto"
        self.manual_box.visible = method == "manual"
        self.login_done_button.visible = False

        username = auto_login_username()  # 파일만 읽는다 (키체인 창이 뜨지 않음)
        if username:
            self.account_text.value = f"저장된 계정: {username}"
            self.username_field.value = self.username_field.value or username
        else:
            self.account_text.value = "저장된 계정 없음 — 아이디·비밀번호를 저장하세요"
        self.delete_account_button.visible = username is not None

        self.session_text.value = (
            "세션(쿠키): 저장됨" if STATE_FILE.exists() else "세션(쿠키): 없음"
        )
        self.delete_session_button.visible = STATE_FILE.exists()

    def is_ready(self) -> bool:
        """바로 자료를 받을 수 있는 상태인지. (아니면 프로그램을 설정 탭에서 시작한다)"""
        if load_settings().login_method == "auto":
            return auto_login_username() is not None
        return STATE_FILE.exists()

    def show_message(self, text: str) -> None:
        self.message.value = text
        self.message.visible = bool(text)
        self.message.update()

    # ---------- 버튼 동작 ----------

    def on_change_method(self, _: ft.Event) -> None:
        settings = load_settings()
        settings.login_method = (
            "manual" if self.method_group.value == "manual" else "auto"
        )
        save_settings(settings)

        if settings.login_method == "manual" and auto_login_username():
            # 직접 로그인은 비밀번호를 저장하지 않는 방식이므로 보관함에서도 지운다.
            self.run_job(
                "직접 로그인으로 바꾸기 (저장된 계정 삭제)", delete_credentials
            )
        else:
            self.refresh()
            self.content.update()

    def on_password_change(self, _: ft.Event) -> None:
        """비밀번호 칸에는 영어·숫자·기호만 남긴다. 한글이 들어오면 지우고 알려 준다.

        (운영체제의 한/영 입력 상태는 프로그램이 바꿀 수 없어서, 들어온 글자를 거른다)
        """
        typed = self.password_field.value or ""
        cleaned = keep_english_only(typed)
        if cleaned != typed:
            self.password_field.value = cleaned
            self.password_field.error = (
                "영어만 입력됩니다. 한/영 키를 눌러 영어로 바꾸세요."
            )
        else:
            self.password_field.error = None
        self.password_field.update()

    def on_change_save_dir(self, _: ft.Event) -> None:
        typed = (self.save_dir_field.value or "").strip()
        if not typed:
            return  # 다 지운 중간 상태는 저장하지 않는다 (예전 값 유지)
        settings = load_settings()
        settings.save_dir = typed
        save_settings(settings)

    def on_reset_save_dir(self, _: ft.Event) -> None:
        settings = load_settings()
        settings.save_dir = str(DEFAULT_SAVE_DIR)
        save_settings(settings)
        self.save_dir_field.value = settings.save_dir
        self.save_dir_field.update()

    def on_save_account(self, _: ft.Event) -> None:
        username = (self.username_field.value or "").strip()
        password = self.password_field.value or ""
        if not username or not password:
            self.show_message("아이디와 비밀번호를 모두 입력하세요.")
            return
        self.show_message("")
        self.password_field.value = ""  # 입력창에 비밀번호를 남겨 두지 않는다
        credentials = Credentials(username, password)
        self.run_job("계정 저장 (로그인 확인)", lambda: enable_auto_login(credentials))

    def on_delete_account(self, _: ft.Event) -> None:
        self.username_field.value = ""
        self.run_job("계정 지우기", delete_credentials)

    def on_manual_login(self, _: ft.Event) -> None:
        self.login_done.clear()
        self.login_done_button.visible = True

        def wait_for_button() -> None:
            print(
                "열린 브라우저에서 LMS 로그인을 마친 뒤 '로그인 완료' 버튼을 누르세요."
            )
            self.login_done.wait()

        self.run_job("직접 로그인", lambda: login(wait_for_user=wait_for_button))

    def on_delete_session(self, _: ft.Event) -> None:
        def delete_session() -> None:
            STATE_FILE.unlink(missing_ok=True)
            print("로그인 세션을 지웠습니다.")

        self.run_job("세션 지우기", delete_session)
