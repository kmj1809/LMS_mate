"""'설정' 탭. 지금은 로그인 설정만 있다. (다른 설정은 카드를 하나씩 추가)

로그인 방식
- 자동 로그인(기본): 아이디·비밀번호를 운영체제 보관함에 저장해 두고 프로그램이 로그인한다.
- 직접 로그인: 비밀번호를 저장하지 않고, 사용자가 브라우저에서 로그인한 세션(쿠키)만 쓴다.
  직접 로그인으로 바꾸면 저장해 둔 비밀번호를 지운다.
"""

import threading

import flet as ft

from lms_mate.alerts import send_phone_push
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
from lms_mate.settings import Settings, load_settings, save_settings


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
        self.phone_topic_field = ft.TextField(
            label="핸드폰 수신 토픽 (ntfy.sh)",
            expand=True,
            helper="스마트폰에 'ntfy' 앱을 설치하고 동일한 토픽 이름을 구독하면 실시간 팝업 알림을 받습니다.",
            on_change=self.on_change_phone_settings,
        )
        self.test_phone_button = ft.FilledButton(
            content="핸드폰 테스트 알림 보내기",
            icon=ft.Icons.SEND_TO_MOBILE,
            on_click=self.on_test_phone_alert,
        )
        self.phone_status_text = ft.Text(size=12, color=ft.Colors.PRIMARY)
        # 다른 작업이 도는 동안 막아 둘 버튼 (app.py가 사용)
        self.action_buttons: list[ft.Control] = [
            self.method_group,
            self.save_account_button,
            self.delete_account_button,
            self.manual_login_button,
            self.delete_session_button,
            self.add_time_button,
            self.test_phone_button,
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
                        "📌 설정된 마감 알림 시점 (스마트폰 캘린더 알림 및 푸시 알림에 자동 반영):"
                    ),
                    self.chips_row,
                    ft.Divider(),
                    small_text("⏱️ 알림 시간 공백 (반복 알림 간격):"),
                    ft.Row(
                        [self.lecture_interval_field, self.assignment_interval_field],
                        wrap=True,
                    ),
                ),
                section_card(
                    "핸드폰(스마트폰) 알림",
                    small_text(
                        "핸드폰으로 마감 임박 강의와 미제출 과제 알림을 즉시 수신합니다."
                    ),
                    self.enable_phone_switch,
                    ft.Row([self.phone_topic_field]),
                    ft.Row([self.test_phone_button, self.phone_status_text]),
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

        # 알림 단위 모드 및 일정 시간 칩 갱신
        self.unit_mode_button.selected = [settings.alert_unit_mode]
        self._update_unit_inputs_visibility(settings.alert_unit_mode)
        self._render_chips(settings)

        self.lecture_interval_field.value = str(settings.lecture_interval_hours)
        self.assignment_interval_field.value = str(settings.assignment_interval_hours)
        self.enable_phone_switch.value = settings.enable_phone_alert
        self.phone_topic_field.value = settings.phone_alert_topic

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
        """핸드폰 알림 활성화 여부 및 ntfy 수신 토픽 저장."""
        settings = load_settings()
        settings.enable_phone_alert = bool(self.enable_phone_switch.value)
        settings.phone_alert_topic = (self.phone_topic_field.value or "").strip()
        save_settings(settings)

    def on_test_phone_alert(self, _: ft.Event) -> None:
        """핸드폰 테스트 알림 전송."""
        settings = load_settings()
        topic = settings.phone_alert_topic
        if not topic:
            self.phone_status_text.value = "⚠️ 수신 토픽을 먼저 입력하세요."
            self.phone_status_text.color = ft.Colors.ERROR
            self.phone_status_text.update()
            return

        self.phone_status_text.value = "테스트 알림 전송 중..."
        self.phone_status_text.color = ft.Colors.PRIMARY
        self.phone_status_text.update()

        success = send_phone_push(
            topic=topic,
            title="🔔 LMS Mate 테스트 알림",
            message=(
                "핸드폰 알림이 정상적으로 연동되었습니다! "
                "마감 임박 강의와 과제 알림을 이 토픽으로 수신합니다."
            ),
        )
        if success:
            self.phone_status_text.value = "✅ 핸드폰으로 테스트 알림이 발송되었습니다!"
            self.phone_status_text.color = ft.Colors.PRIMARY
        else:
            self.phone_status_text.value = "❌ 발송 실패 (인터넷 연결 또는 토픽 확인)"
            self.phone_status_text.color = ft.Colors.ERROR
        self.phone_status_text.update()
