"""'설정' 탭. 로그인, 알림 시점, 핸드폰 알림, 저장 위치 카드가 있다.

로그인 방식
- 자동 로그인(기본): 아이디·비밀번호를 운영체제 보관함에 저장해 두고 프로그램이 로그인한다.
- 직접 로그인: 비밀번호를 저장하지 않고, 사용자가 브라우저에서 로그인한 세션(쿠키)만 쓴다.
  직접 로그인으로 바꾸면 저장해 둔 비밀번호를 지운다.

핸드폰 알림
- 토픽은 처음에 무작위로 만들어 두고, 사용자가 직접 바꿀 수도 있다.
- 토픽을 아는 사람은 알림을 볼 수 있으므로 토픽 칸은 비밀번호처럼 가려 두고, QR도 'QR 보기'를 눌러야 보인다.
- QR은 안드로이드용(ntfy:// 앱 링크, 찍으면 바로 구독)과 아이폰용(웹 주소)을 단추로 바꾼다.
"""

import sys
import threading
from collections.abc import Callable
from importlib.metadata import PackageNotFoundError
from importlib.metadata import version as pkg_version

import flet as ft

from lms_mate.alerts import sync_phone_reminders
from lms_mate.beta_notify import (
    delete_discord_webhook,
    load_discord_webhook,
    save_discord_webhook,
    send_discord_webhook,
    send_imessage,
    send_windows_phone_link,
)
from lms_mate.config import DEFAULT_SAVE_DIR, STATE_FILE
from lms_mate.gui.widgets import (
    RunJob,
    keep_english_only,
    open_folder,
    section_card,
    small_text,
)
from lms_mate.lms.auth import enable_auto_login, login
from lms_mate.lms.credentials import (
    Credentials,
    auto_login_username,
    delete_credentials,
)
from lms_mate.ntfy import (
    make_random_topic,
    qr_png,
    send_phone_push,
    subscribe_link,
    topic_problem,
    web_link,
)

# QR 화면의 핸드폰 종류별 안내
_QR_GUIDES = {
    "android": (
        "1. 핸드폰에 'ntfy' 앱을 설치합니다.\n"
        "2. 핸드폰 카메라로 왼쪽 QR을 찍으면 ntfy 앱에서 바로 구독됩니다."
    ),
    "iphone": (
        "1. 아이폰에 'ntfy' 앱을 설치합니다.\n"
        "2. 카메라로 왼쪽 QR을 찍으면 사파리에서 ntfy 웹 화면이 열립니다.\n"
        "3. 웹 화면의 '구독용 토픽' 알림에서 '복사' 버튼을 누릅니다.\n"
        "4. ntfy 앱의 + 버튼을 눌러 붙여 넣고 구독합니다.\n"
        "알림이 안 보이면 '토픽 알림 다시 보내기'를 누르세요. "
        "맥과 같은 Apple ID라면 '토픽 복사'를 누른 뒤 아이폰에서 바로 붙여 넣어도 됩니다."
    ),
}
from lms_mate.settings import Settings, load_settings, save_settings


def _app_version() -> str:
    try:
        return f"v{pkg_version('lms-mate')}"
    except PackageNotFoundError:
        return "dev"


class SettingsView:
    def __init__(
        self,
        run_job: RunJob,
        on_beta_changed: Callable[[bool], None] | None = None,
        on_auto_alert_changed: Callable[[bool], None] | None = None,
    ) -> None:
        self.run_job = run_job
        self._on_beta_changed = on_beta_changed
        self._on_auto_alert_changed = on_auto_alert_changed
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

        # ---------- 알림 단위 모드 단추 (시간 / 일 / 둘 다 선택) ----------
        self.unit_mode_button = ft.SegmentedButton(
            segments=[
                ft.Segment(
                    value="hours",
                    label=ft.Text("시간으로 설정"),
                    icon=ft.Icons.ACCESS_TIME,
                ),
                ft.Segment(
                    value="days",
                    label=ft.Text("일로 설정"),
                    icon=ft.Icons.CALENDAR_TODAY,
                ),
                ft.Segment(
                    value="both",
                    label=ft.Text("둘 다 선택"),
                    icon=ft.Icons.AUTO_AWESOME_MOTION,
                ),
            ],
            selected=["both"],
            on_change=self.on_change_unit_mode,
        )

        # 원하는 일정 시간 추가 입력 영역
        self.input_days = ft.TextField(
            label="일",
            width=90,
            keyboard_type=ft.KeyboardType.NUMBER,
            hint_text="예: 3",
        )
        self.input_hours = ft.TextField(
            label="시간",
            width=90,
            keyboard_type=ft.KeyboardType.NUMBER,
            hint_text="예: 6",
        )
        self.add_time_button = ft.FilledButton(
            content="원하는 일정 시간 추가",
            icon=ft.Icons.ADD_ALARM,
            on_click=self.on_add_custom_time,
        )
        self.add_time_msg = ft.Text(size=12, color=ft.Colors.ERROR, visible=False)

        # 설정된 알림 일정 시간 칩 목록
        self.chips_row = ft.Row(wrap=True, spacing=8)

        # 알림 시간 공백 (반복 간격)
        self.lecture_interval_field = ft.TextField(
            label="강의 알림 시간 공백 (간격, 시간)",
            width=220,
            keyboard_type=ft.KeyboardType.NUMBER,
            on_change=self.on_change_interval_settings,
        )
        self.assignment_interval_field = ft.TextField(
            label="과제 알림 시간 공백 (간격, 시간)",
            width=220,
            keyboard_type=ft.KeyboardType.NUMBER,
            on_change=self.on_change_interval_settings,
        )

        # ---------- 핸드폰 푸시 알림 설정 ----------
        self.enable_phone_switch = ft.Switch(
            label="핸드폰 알림 활성화",
            on_change=self.on_change_phone_settings,
        )
        # 토픽을 아는 사람은 알림을 볼 수 있으므로 비밀번호처럼 가리고, 눈 단추로 보게 한다.
        self.phone_topic_field = ft.TextField(
            label="핸드폰 수신 토픽 1 (ntfy.sh · 아이폰/기본)",
            expand=True,
            password=True,
            can_reveal_password=True,
            helper="토픽을 아는 사람은 누구나 알림을 볼 수 있습니다. 무작위 토픽을 추천합니다.",
            on_change=self.on_change_phone_topic,
        )
        self.phone_topic_2_field = ft.TextField(
            label="핸드폰 수신 토픽 2 (갤럭시 / 테스트용 · 선택)",
            expand=True,
            password=True,
            can_reveal_password=True,
            helper="2개 기기(아이폰·갤럭시)에서 동시에 알림을 받을 때 두 번째 토픽을 입력하세요.",
            on_change=self.on_change_phone_topic_2,
        )
        self.new_topic_2_button = ft.Button(
            content="2번 새 토픽",
            icon=ft.Icons.AUTORENEW,
            on_click=self.on_new_topic_2,
        )
        self.copy_topic_2_button = ft.Button(
            content="2번 토픽 복사",
            icon=ft.Icons.COPY,
            on_click=self.on_copy_topic_2,
        )
        self.new_topic_button = ft.Button(
            content="새 무작위 토픽",
            icon=ft.Icons.AUTORENEW,
            on_click=self.on_new_topic,
        )
        self.copy_topic_button = ft.Button(
            content="토픽 복사",
            icon=ft.Icons.COPY,
            on_click=self.on_copy_topic,
        )
        # 핸드폰으로 찍어 이 토픽을 구독하는 QR 코드. 'QR 보기'를 눌러야 보인다.
        self.show_qr_button = ft.Button(
            content="QR 보기", icon=ft.Icons.QR_CODE, on_click=self.on_toggle_qr
        )
        self.qr_phone_button = ft.SegmentedButton(
            segments=[
                ft.Segment(
                    value="android", label=ft.Text("안드로이드"), icon=ft.Icons.ANDROID
                ),
                ft.Segment(
                    value="iphone",
                    label=ft.Text("아이폰"),
                    icon=ft.Icons.PHONE_IPHONE,
                ),
            ],
            selected=["android"],
            on_change=self.on_change_qr_phone,
        )
        self.topic_qr = ft.Image(src=qr_png("lms-mate"), width=180)
        self.qr_guide_text = small_text(_QR_GUIDES["android"])
        self.topic_link_text = ft.Text(size=12, selectable=True)
        # 아이폰용: QR로 연 웹 화면에서 토픽을 복사할 수 있게 토픽을 알림으로 보낸다.
        self.resend_topic_button = ft.Button(
            content="토픽 알림 다시 보내기",
            icon=ft.Icons.SEND,
            visible=False,
            on_click=lambda _: self._send_topic_notice(force=True),
        )
        # 이번에 켠 동안 '구독용 토픽' 알림을 이미 보낸 토픽 (QR을 열 때마다 또 보내지 않게)
        self._topic_notice_sent: set[str] = set()
        self.qr_box = ft.Column(
            [
                ft.Row([self.qr_phone_button], wrap=True),
                ft.Row(
                    [
                        self.topic_qr,
                        ft.Column(
                            [
                                self.qr_guide_text,
                                self.topic_link_text,
                                self.resend_topic_button,
                            ],
                            expand=True,
                        ),
                    ],
                    vertical_alignment=ft.CrossAxisAlignment.START,
                ),
            ],
            visible=False,
        )
        self.test_phone_button = ft.FilledButton(
            content="핸드폰 테스트 알림 보내기",
            icon=ft.Icons.SEND_TO_MOBILE,
            on_click=self.on_test_phone_alert,
        )
        self.auto_phone_switch = ft.Switch(
            label="자동 알림 발송 (앱 실행 중 주기적 점검)",
            value=False,
            on_change=self.on_change_auto_phone_alert,
        )
        self.auto_phone_interval_field = ft.TextField(
            label="자동 점검 주기 (분)",
            value="30",
            width=150,
            keyboard_type=ft.KeyboardType.NUMBER,
            on_change=self.on_change_auto_phone_alert,
        )
        self.phone_status_text = ft.Text(size=12, color=ft.Colors.PRIMARY)

        # ---------- Beta 기능 (AI 비서 · 도서관 좌석 · Beta 알림) ----------
        self.beta_switch = ft.Switch(
            label="Beta 기능 활성화 (AI 비서 · 도서관 좌석 · Beta 알림)",
            value=False,
            on_change=self.on_toggle_beta,
        )
        self.beta_imessage_switch = ft.Switch(
            label="macOS iMessage 문자 알림 (iOS/Apple ID)",
            value=False,
            on_change=self.on_change_beta_notify,
        )
        self.beta_imessage_field = ft.TextField(
            label="iMessage 수신 대상 (전화번호 또는 Apple ID)",
            hint_text="예: 010-1234-5678 또는 me@icloud.com",
            expand=True,
            on_change=self.on_change_beta_notify,
        )
        self.test_imessage_button = ft.Button(
            content="iMessage 테스트",
            icon=ft.Icons.SMS,
            on_click=self.on_test_imessage,
        )
        self.beta_imessage_box = ft.Column(
            [
                self.beta_imessage_switch,
                ft.Row([self.beta_imessage_field, self.test_imessage_button]),
            ],
            visible=(sys.platform == "darwin"),
        )

        self.beta_win_link_switch = ft.Switch(
            label="Windows 휴대폰 연결(Phone Link) 알림",
            value=False,
            on_change=self.on_change_beta_notify,
        )
        self.test_win_link_button = ft.Button(
            content="휴대폰 연결 테스트",
            icon=ft.Icons.PHONELINK_RING,
            on_click=self.on_test_win_link,
        )
        self.beta_win_link_box = ft.Column(
            [
                ft.Row(
                    [self.beta_win_link_switch, self.test_win_link_button],
                    wrap=True,
                ),
                small_text(
                    "Windows 알림 센터(Toast)로 발송되며, Windows '휴대폰 연결' 앱이 연결되어 있으면 휴대폰으로 함께 전달됩니다."
                ),
            ],
            visible=(sys.platform == "win32"),
        )

        self.beta_discord_switch = ft.Switch(
            label="Discord 웹훅 알림",
            value=False,
            on_change=self.on_change_beta_notify,
        )
        self.beta_discord_field = ft.TextField(
            label="Discord 웹훅 URL",
            hint_text="https://discord.com/api/webhooks/...",
            password=True,
            can_reveal_password=True,
            expand=True,
            helper="운영체제 보관함(키체인/자격 증명 관리자)에 암호화 저장됩니다.",
        )
        self.save_discord_button = ft.FilledButton(
            content="웹훅 저장",
            icon=ft.Icons.SAVE,
            on_click=self.on_save_discord_webhook,
        )
        self.delete_discord_button = ft.Button(
            content="웹훅 삭제",
            icon=ft.Icons.DELETE,
            on_click=self.on_delete_discord_webhook,
        )
        self.test_discord_button = ft.Button(
            content="Discord 테스트",
            icon=ft.Icons.SEND,
            on_click=self.on_test_discord,
        )
        self.beta_discord_status = small_text("")
        self.beta_notify_status = ft.Text(size=12, color=ft.Colors.PRIMARY)
        self.beta_notify_box = ft.Column(
            [
                ft.Divider(),
                ft.Text("Beta 알림 방법", size=14, weight=ft.FontWeight.BOLD),
                small_text(
                    "현재 OS에 맞는 기본 알림(macOS: iMessage / Windows: 휴대폰 연결)과 Discord 웹훅을 추가로 사용할 수 있습니다."
                ),
                self.beta_imessage_box,
                self.beta_win_link_box,
                self.beta_discord_switch,
                ft.Row([self.beta_discord_field]),
                ft.Row(
                    [
                        self.save_discord_button,
                        self.delete_discord_button,
                        self.test_discord_button,
                    ],
                    wrap=True,
                ),
                self.beta_discord_status,
                self.beta_notify_status,
            ],
            visible=False,
        )

        # 다른 작업이 도는 동안 막아 둘 버튼 (app.py가 사용)
        self.action_buttons: list[ft.Control] = [
            self.method_group,
            self.save_account_button,
            self.delete_account_button,
            self.manual_login_button,
            self.delete_session_button,
            self.add_time_button,
            self.test_phone_button,
            self.enable_phone_switch,
            self.beta_switch,
            self.test_imessage_button,
            self.test_win_link_button,
            self.save_discord_button,
            self.delete_discord_button,
            self.test_discord_button,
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
                    "알림 일정 시간 및 주기 설정 (시간 / 일 / 둘 다 선택)",
                    small_text(
                        "상단 단추에서 시간, 일, 둘 다 선택 중 원하는 단위를 고르고 원하는 일정 시간을 추가하세요."
                    ),
                    ft.Row([self.unit_mode_button], wrap=True),
                    ft.Row(
                        [
                            self.input_days,
                            self.input_hours,
                            self.add_time_button,
                        ],
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        wrap=True,
                    ),
                    self.add_time_msg,
                    ft.Divider(),
                    small_text(
                        "설정된 마감 알림 시점 (스마트폰 캘린더 알림 및 푸시 알림에 자동 반영):"
                    ),
                    self.chips_row,
                    ft.Divider(),
                    small_text("알림 시간 공백 (반복 알림 간격):"),
                    ft.Row(
                        [self.lecture_interval_field, self.assignment_interval_field],
                        wrap=True,
                    ),
                ),
                section_card(
                    "핸드폰(스마트폰) 알림",
                    small_text(
                        "마감이 다가오는 강의와 미제출 과제를 핸드폰 알림으로 받습니다.\n"
                        "'자료 받기'나 알림 탭의 새로고침이 끝날 때 위의 알림 시점마다 "
                        "알림을 ntfy.sh에 미리 예약해 두어서, PC가 꺼져 있어도 제시간에 울립니다. "
                        "(3일보다 먼 알림은 다음 실행 때 예약합니다)"
                    ),
                    self.enable_phone_switch,
                    ft.Row([self.phone_topic_field]),
                    ft.Row(
                        [
                            self.show_qr_button,
                            self.copy_topic_button,
                            self.new_topic_button,
                        ],
                        wrap=True,
                    ),
                    self.qr_box,
                    ft.Row([self.phone_topic_2_field]),
                    ft.Row(
                        [
                            self.copy_topic_2_button,
                            self.new_topic_2_button,
                        ],
                        wrap=True,
                    ),
                    ft.Row([self.test_phone_button, self.phone_status_text]),
                    ft.Divider(),
                    ft.Row(
                        [self.auto_phone_switch, self.auto_phone_interval_field],
                        wrap=True,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    ),
                    small_text(
                        "켜 두면 버튼을 누르지 않아도 설정한 주기마다 마감 임박 강의·과제를 확인해 핸드폰(ntfy 및 Beta 채널)으로 자동 발송합니다."
                    ),
                ),
                section_card(
                    "저장 위치",
                    small_text(
                        "받은 자료를 저장할 폴더입니다. 입력하면 바로 저장됩니다."
                    ),
                    ft.Row([self.save_dir_field]),
                    ft.Row([self.open_save_dir_button, self.reset_save_dir_button]),
                ),
                section_card(
                    "Beta 기능",
                    small_text(
                        "실험 중인 확장 기능(AI 비서 · 도서관 좌석 · Beta 알림 채널)을 활성화합니다."
                    ),
                    self.beta_switch,
                    self.beta_notify_box,
                ),
                ft.Container(
                    content=ft.Text(
                        f"LMS Mate {_app_version()}",
                        size=11,
                        color=ft.Colors.ON_SURFACE_VARIANT,
                    ),
                    alignment=ft.Alignment.CENTER,
                    padding=ft.Padding.only(top=8, bottom=12),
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
        self.beta_switch.value = settings.enable_beta_features
        self.beta_notify_box.visible = settings.enable_beta_features
        self.beta_imessage_switch.value = settings.beta_imessage_enabled
        self.beta_imessage_field.value = settings.beta_imessage_recipient
        self.beta_win_link_switch.value = settings.beta_windows_phone_link_enabled
        self.beta_discord_switch.value = settings.beta_discord_enabled
        self._refresh_discord_status()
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

        # 알림 단위 모드 및 일정 시간 칩 갱신
        self.unit_mode_button.selected = [settings.alert_unit_mode]
        self._update_unit_inputs_visibility(settings.alert_unit_mode)
        self._render_chips(settings)

        self.lecture_interval_field.value = str(settings.lecture_interval_hours)
        self.assignment_interval_field.value = str(settings.assignment_interval_hours)
        self.enable_phone_switch.value = settings.enable_phone_alert
        self.auto_phone_switch.value = settings.auto_phone_alert_enabled
        self.auto_phone_interval_field.value = str(
            settings.auto_phone_alert_interval_minutes
        )
        if not settings.phone_alert_topic:
            # 처음에는 짐작할 수 없는 무작위 토픽을 만들어 둔다. (사용자가 바꿀 수 있음)
            settings.phone_alert_topic = make_random_topic()
            save_settings(settings)
        self.phone_topic_field.value = settings.phone_alert_topic
        self.phone_topic_2_field.value = settings.phone_alert_topic_2
        self._show_topic(settings.phone_alert_topic)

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

    def on_change_auto_phone_alert(self, _: ft.Event) -> None:
        settings = load_settings()
        enabled = bool(self.auto_phone_switch.value)
        settings.auto_phone_alert_enabled = enabled
        raw_mins = (self.auto_phone_interval_field.value or "").strip()
        if raw_mins.isdigit() and int(raw_mins) >= 1:
            settings.auto_phone_alert_interval_minutes = int(raw_mins)
        save_settings(settings)
        if self._on_auto_alert_changed is not None:
            self._on_auto_alert_changed(enabled)
        if enabled:
            self._set_phone_status(
                f"자동 알림 발송 켜짐 ({settings.auto_phone_alert_interval_minutes}분마다 자동 점검)",
                ft.Colors.PRIMARY,
            )
        else:
            self._set_phone_status("자동 알림 발송이 꺼졌습니다.", ft.Colors.ON_SURFACE_VARIANT)
        self.phone_status_text.update()

    def on_toggle_beta(self, _: ft.Event) -> None:
        enabled = bool(self.beta_switch.value)
        settings = load_settings()
        settings.enable_beta_features = enabled
        save_settings(settings)
        self.beta_notify_box.visible = enabled
        if self._on_beta_changed is not None:
            self._on_beta_changed(enabled)
        else:
            self.content.update()

    def _refresh_discord_status(self) -> None:
        if load_discord_webhook():
            self.beta_discord_status.value = "Discord 웹훅 저장됨 (OS 보관함 암호화)"
        else:
            self.beta_discord_status.value = "저장된 Discord 웹훅 없음"

    def on_change_beta_notify(self, _: ft.Event) -> None:
        settings = load_settings()
        settings.beta_imessage_enabled = bool(self.beta_imessage_switch.value)
        settings.beta_imessage_recipient = (self.beta_imessage_field.value or "").strip()
        settings.beta_windows_phone_link_enabled = bool(
            self.beta_win_link_switch.value
        )
        settings.beta_discord_enabled = bool(self.beta_discord_switch.value)
        save_settings(settings)

    def _set_beta_notify_status(self, message: str, ok: bool) -> None:
        self.beta_notify_status.value = message
        self.beta_notify_status.color = ft.Colors.PRIMARY if ok else ft.Colors.ERROR
        self.content.update()

    def on_save_discord_webhook(self, _: ft.Event) -> None:
        url = (self.beta_discord_field.value or "").strip()
        try:
            save_discord_webhook(url)
        except ValueError as error:
            self._set_beta_notify_status(str(error), False)
            return
        self.beta_discord_field.value = ""
        self._refresh_discord_status()
        self._set_beta_notify_status(
            "Discord 웹훅을 OS 보관함에 암호화 저장했습니다.", True
        )

    def on_delete_discord_webhook(self, _: ft.Event) -> None:
        delete_discord_webhook()
        self.beta_discord_field.value = ""
        self._refresh_discord_status()
        self._set_beta_notify_status("Discord 웹훅을 삭제했습니다.", True)

    def on_test_imessage(self, _: ft.Event) -> None:
        recipient = (self.beta_imessage_field.value or "").strip()
        ok, msg = send_imessage(
            recipient,
            "[LMS Mate] macOS iMessage Beta 알림 테스트입니다.",
        )
        self._set_beta_notify_status(msg, ok)

    def on_test_win_link(self, _: ft.Event) -> None:
        ok, msg = send_windows_phone_link(
            "LMS Mate 테스트 알림",
            "Windows 휴대폰 연결(Phone Link) Beta 알림이 정상 작동합니다.",
        )
        self._set_beta_notify_status(msg, ok)

    def on_test_discord(self, _: ft.Event) -> None:
        webhook = (self.beta_discord_field.value or "").strip() or (
            load_discord_webhook() or ""
        )
        ok, msg = send_discord_webhook(
            webhook,
            "LMS Mate 테스트 알림",
            "Discord 웹훅 Beta 알림이 정상적으로 연동되었습니다!",
        )
        self._set_beta_notify_status(msg, ok)

    # ---------- 알림 단위 모드 및 일정 시간 관리 ----------

    def _update_unit_inputs_visibility(self, mode: str) -> None:
        """단위 모드('hours', 'days', 'both')에 따라 일/시간 입력칸 노출 조절."""
        self.input_days.visible = mode in ("days", "both")
        self.input_hours.visible = mode in ("hours", "both")
        try:
            self.input_days.update()
            self.input_hours.update()
        except RuntimeError:
            pass

    def on_change_unit_mode(self, _: ft.Event) -> None:
        """단추 클릭으로 단위 모드('hours', 'days', 'both') 변경."""
        sel = self.unit_mode_button.selected
        if isinstance(sel, (list, tuple, set)) and len(sel) > 0:
            selected = str(next(iter(sel)))
        else:
            selected = "both"
        settings = load_settings()
        settings.alert_unit_mode = selected
        save_settings(settings)

        self._update_unit_inputs_visibility(selected)
        self.add_time_msg.visible = False
        try:
            self.content.update()
        except RuntimeError:
            pass

    def _render_chips(self, settings: Settings) -> None:
        """등록된 알림 일정 시간 칩들을 렌더링."""
        self.chips_row.controls.clear()
        times = getattr(settings, "custom_alert_times", [])
        if not times:
            self.chips_row.controls.append(
                ft.Text(
                    "등록된 알림 시간이 없습니다. 위에서 시간을 추가하세요.",
                    size=12,
                    color=ft.Colors.OUTLINE,
                )
            )
        else:
            for item in times:
                chip = ft.Chip(
                    label=ft.Text(item.get("label", "")),
                    delete_icon=ft.Icons.CLOSE,
                    delete_icon_color=ft.Colors.ERROR,
                    on_delete=lambda _, t=item: self.on_delete_custom_time(t),
                )
                self.chips_row.controls.append(chip)
        try:
            self.chips_row.update()
        except RuntimeError:
            pass

    def on_add_custom_time(self, _: ft.Event) -> None:
        """원하는 일정 시간 추가 버튼 클릭."""
        settings = load_settings()
        mode = settings.alert_unit_mode

        days_val = 0
        hours_val = 0

        days_str = (self.input_days.value or "").strip()
        hours_str = (self.input_hours.value or "").strip()

        if mode in ("days", "both") and days_str:
            if not days_str.isdigit():
                self._show_add_msg("일 수는 숫자만 입력하세요.")
                return
            days_val = int(days_str)

        if mode in ("hours", "both") and hours_str:
            if not hours_str.isdigit():
                self._show_add_msg("시간은 숫자만 입력하세요.")
                return
            hours_val = int(hours_str)

        total_hours = days_val * 24 + hours_val
        if total_hours <= 0:
            self._show_add_msg("0보다 큰 시간을 입력해 주세요.")
            return

        # 레이블 생성
        if days_val > 0 and hours_val > 0:
            label = f"{days_val}일 {hours_val}시간 전"
        elif days_val > 0:
            label = f"{days_val}일 전"
        else:
            label = f"{hours_val}시간 전"

        # 중복 체크
        existing_hours = {t.get("total_hours") for t in settings.custom_alert_times}
        if total_hours in existing_hours:
            self._show_add_msg(f"'{label}'은 이미 추가되어 있습니다.")
            return

        self.add_time_msg.visible = False
        settings.custom_alert_times.append(
            {
                "days": days_val,
                "hours": hours_val,
                "total_hours": total_hours,
                "label": label,
            }
        )
        # 큰 시간부터 순서대로 정렬
        settings.custom_alert_times.sort(
            key=lambda t: t.get("total_hours", 0), reverse=True
        )
        # 최대 알림 기준 시간도 갱신
        settings.lecture_alert_hours = max(settings.lecture_alert_hours, total_hours)
        settings.assignment_alert_hours = max(
            settings.assignment_alert_hours, total_hours
        )

        save_settings(settings)

        self.input_days.value = ""
        self.input_hours.value = ""
        try:
            self.input_days.update()
            self.input_hours.update()
        except RuntimeError:
            pass
        self._render_chips(settings)

    def _show_add_msg(self, msg: str) -> None:
        self.add_time_msg.value = msg
        self.add_time_msg.visible = True
        try:
            self.add_time_msg.update()
        except RuntimeError:
            pass

    def on_delete_custom_time(self, item: dict) -> None:
        """칩의 X를 눌러 알림 일정 시간 삭제."""
        settings = load_settings()
        target_h = item.get("total_hours")
        settings.custom_alert_times = [
            t for t in settings.custom_alert_times if t.get("total_hours") != target_h
        ]
        save_settings(settings)
        self._render_chips(settings)

    def on_change_interval_settings(self, _: ft.Event) -> None:
        """알림 시간 공백(간격) 설정 저장."""
        settings = load_settings()
        try:
            val = int((self.lecture_interval_field.value or "").strip())
            if val > 0:
                settings.lecture_interval_hours = val
        except ValueError:
            pass
        try:
            val = int((self.assignment_interval_field.value or "").strip())
            if val > 0:
                settings.assignment_interval_hours = val
        except ValueError:
            pass
        save_settings(settings)

    def on_change_phone_settings(self, _: ft.Event) -> None:
        """핸드폰 알림 켜기·끄기 저장. 예약해 둔 알림도 바로 맞춘다. (끄면 모두 취소)"""
        settings = load_settings()
        settings.enable_phone_alert = bool(self.enable_phone_switch.value)
        save_settings(settings)
        self.run_job(
            "핸드폰 예약 알림 맞추기",
            lambda: print(sync_phone_reminders(settings.save_path(), settings)),
        )

    def on_change_phone_topic(self, _: ft.Event) -> None:
        """입력한 토픽을 검사해서 쓸 수 있으면 저장하고 QR을 바꾼다.

        쓸 수 없는 토픽(빈 칸, 쓸 수 없는 글자)은 저장하지 않는다. (예전 토픽 유지)
        예전 토픽의 예약 알림은 다음 '자료 받기'·새로고침 때 취소하고 새 토픽으로 다시 예약한다.
        """
        topic = (self.phone_topic_field.value or "").strip()
        problem, unusable = topic_problem(topic)
        self.phone_topic_field.error = problem or None
        if not unusable:
            settings = load_settings()
            settings.phone_alert_topic = topic
            save_settings(settings)
            self._show_topic(topic)
        self.content.update()

    def on_new_topic(self, _: ft.Event) -> None:
        """새 무작위 토픽으로 바꿀지 먼저 묻는다. (바꾸면 핸드폰에서 다시 구독해야 함)"""
        dialog = ft.AlertDialog(
            modal=True,
            title=ft.Text("토픽을 새로 만들까요?"),
            content=ft.Text(
                "토픽을 바꾸면 지금 구독한 핸드폰에는 더 이상 알림이 오지 않습니다.\n"
                "바꾼 뒤 'QR 보기'로 핸드폰에서 다시 구독해야 합니다.\n"
                "예약해 둔 마감 알림도 새 토픽으로 옮깁니다."
            ),
            actions=[
                ft.TextButton(
                    content="취소", on_click=lambda _: self.content.page.pop_dialog()
                ),
                ft.FilledButton(
                    content="새로 만들기", on_click=self._confirm_new_topic
                ),
            ],
        )
        self.content.page.show_dialog(dialog)

    def _confirm_new_topic(self, _: ft.Event) -> None:
        self.content.page.pop_dialog()
        topic = make_random_topic()
        settings = load_settings()
        settings.phone_alert_topic = topic
        save_settings(settings)
        self.phone_topic_field.value = topic
        self.phone_topic_field.error = None
        self._show_topic(topic)
        self._set_phone_status(
            "새 토픽을 만들었습니다. 'QR 보기'로 핸드폰에서 다시 구독하세요.",
            ft.Colors.PRIMARY,
        )
        self.content.update()
        # 예전 토픽에 예약해 둔 알림을 취소하고 새 토픽으로 다시 예약한다.
        self.run_job(
            "예약 알림을 새 토픽으로 옮기기",
            lambda: print(sync_phone_reminders(settings.save_path(), settings)),
        )

    async def on_copy_topic(self, _: ft.Event) -> None:
        topic = load_settings().phone_alert_topic
        await ft.Clipboard().set(topic)
        self._set_phone_status("토픽을 복사했습니다.", ft.Colors.PRIMARY)
        self.phone_status_text.update()

    def on_toggle_qr(self, _: ft.Event) -> None:
        """QR 보기 ↔ 숨기기."""
        self.qr_box.visible = not self.qr_box.visible
        self.show_qr_button.content = "QR 숨기기" if self.qr_box.visible else "QR 보기"
        self.content.update()
        if self.qr_box.visible:
            self._send_topic_notice()

    def on_change_qr_phone(self, _: ft.Event) -> None:
        """QR을 안드로이드용 ↔ 아이폰용으로 바꾼다."""
        self._show_topic(load_settings().phone_alert_topic)
        self.content.update()
        self._send_topic_notice()

    def _send_topic_notice(self, force: bool = False) -> None:
        """아이폰용 QR을 볼 때, 토픽을 알림으로 보내 둔다.

        아이폰은 QR을 찍으면 ntfy 웹 화면이 열리는데, 거기 이 알림이 보여서
        토픽을 바로 복사할 수 있다. (ntfy.sh는 보낸 알림을 12시간 보관)
        같은 토픽으로는 한 번만 보낸다. force=True면 다시 보낸다.
        """
        topic = load_settings().phone_alert_topic
        if self._qr_phone() != "iphone" or not self.qr_box.visible:
            return
        if topic in self._topic_notice_sent and not force:
            return
        sent = send_phone_push(
            topic,
            "LMS Mate 구독용 토픽",
            f"'복사'를 눌러 ntfy 앱의 + 버튼에 붙여 넣으세요.\n\n{topic}",
            copy_text=topic,
        )
        if sent:
            self._topic_notice_sent.add(topic)
            self._set_phone_status(
                "아이폰에서 QR을 찍으면 '구독용 토픽' 알림이 보입니다.",
                ft.Colors.PRIMARY,
            )
        else:
            self._set_phone_status(
                "구독용 토픽 알림을 보내지 못했습니다 (인터넷 연결 확인)",
                ft.Colors.ERROR,
            )
        self.phone_status_text.update()

    def _qr_phone(self) -> str:
        """QR 화면에서 고른 핸드폰 종류. ('android' 또는 'iphone')"""
        selected = self.qr_phone_button.selected
        return "iphone" if selected and "iphone" in selected else "android"

    def _show_topic(self, topic: str) -> None:
        """QR 코드·안내·링크 글자를 토픽과 고른 핸드폰 종류에 맞춘다."""
        phone = self._qr_phone()
        link = web_link(topic) if phone == "iphone" else subscribe_link(topic)
        self.topic_qr.src = qr_png(link)
        self.qr_guide_text.value = _QR_GUIDES[phone]
        self.topic_link_text.value = link
        self.resend_topic_button.visible = phone == "iphone"

    def _set_phone_status(self, message: str, color: str) -> None:
        self.phone_status_text.value = message
        self.phone_status_text.color = color

    def on_change_phone_topic_2(self, _: ft.Event) -> None:
        settings = load_settings()
        settings.phone_alert_topic_2 = (self.phone_topic_2_field.value or "").strip()
        save_settings(settings)

    def on_new_topic_2(self, _: ft.Event) -> None:
        topic = make_random_topic()
        settings = load_settings()
        settings.phone_alert_topic_2 = topic
        save_settings(settings)
        self.phone_topic_2_field.value = topic
        self._set_phone_status("2번 보조 토픽을 새로 만들었습니다.", ft.Colors.PRIMARY)
        self.content.update()

    async def on_copy_topic_2(self, _: ft.Event) -> None:
        topic = load_settings().phone_alert_topic_2
        if not topic:
            self._set_phone_status("복사할 2번 토픽이 없습니다.", ft.Colors.ERROR)
            self.phone_status_text.update()
            return
        await ft.Clipboard().set(topic)
        self._set_phone_status("2번 토픽을 복사했습니다.", ft.Colors.PRIMARY)
        self.phone_status_text.update()

    def on_test_phone_alert(self, _: ft.Event) -> None:
        """핸드폰 테스트 알림 전송 (저장된 1번·2번 토픽 모두 발송)."""
        settings = load_settings()
        topics = settings.phone_alert_topics()
        if not topics:
            self.phone_status_text.value = "수신 토픽을 먼저 입력하세요."
            self.phone_status_text.color = ft.Colors.ERROR
            self.phone_status_text.update()
            return

        self.phone_status_text.value = f"테스트 알림 전송 중... ({len(topics)}개 토픽)"
        self.phone_status_text.color = ft.Colors.PRIMARY
        self.phone_status_text.update()

        sent_ok = sum(
            1
            for topic in topics
            if send_phone_push(
                topic=topic,
                title="LMS Mate 테스트 알림",
                message=(
                    "핸드폰 알림이 정상적으로 연동되었습니다! "
                    "마감 임박 강의와 과제 알림을 이 토픽으로 수신합니다."
                ),
            )
        )
        if sent_ok > 0:
            self.phone_status_text.value = (
                f"핸드폰으로 테스트 알림이 발송되었습니다! ({sent_ok}/{len(topics)}개 토픽)"
            )
            self.phone_status_text.color = ft.Colors.PRIMARY
        else:
            self.phone_status_text.value = "발송 실패 (인터넷 연결 또는 토픽 확인)"
            self.phone_status_text.color = ft.Colors.ERROR
        self.phone_status_text.update()
