"""'AI 비서' 탭: BAZE / Gemini API 연동 채팅 및 '지금 해야 할 일' 자동 정리.

- API 키는 설정 파일이 아닌 운영체제 보관함(keyring)에 암호화 저장한다.
- 모든 질문에는 현재 수집된 LMS 강의·과제·공지 일정 컨텍스트를 함께 전달해
  실제 수강 현황에 맞춘 답변과 할 일 정리를 제공한다.
"""

import flet as ft

from lms_mate.ai_assistant import (
    DEFAULT_BAZE_BASE_URL,
    DEFAULT_BAZE_MODEL,
    DEFAULT_GEMINI_MODEL,
    AiError,
    AiMessage,
    AiProvider,
    ask_ai,
    build_chat_system_prompt,
    build_study_context,
    delete_api_key,
    load_api_key,
    save_api_key,
    summarize_todo,
)
from lms_mate.gui.widgets import OnScreen, RunJob, section_card, small_text
from lms_mate.jobs import JobError
from lms_mate.settings import load_settings, save_settings


def _provider_label(provider: AiProvider) -> str:
    return "BAZE" if provider == "baze" else "Gemini"


class AiView:
    def __init__(self, run_job: RunJob, on_screen: OnScreen) -> None:
        self.run_job = run_job
        self.on_screen = on_screen
        self.history: list[AiMessage] = []

        # ---------- 상단: 제공자 선택 & 주요 버튼 ----------
        self.provider_button = ft.SegmentedButton(
            selected={"baze"},
            allow_empty_selection=False,
            segments=[
                ft.Segment(value="baze", label=ft.Text("BAZE")),
                ft.Segment(value="gemini", label=ft.Text("Gemini")),
            ],
            on_change=self.on_change_provider,
        )
        self.key_status_text = ft.Text(size=12)

        self.todo_button = ft.FilledButton(
            content="지금 해야 할 일 정리",
            icon=ft.Icons.AUTO_AWESOME,
            on_click=self.on_summarize_todo,
        )
        self.toggle_config_button = ft.Button(
            content="API 키 설정",
            icon=ft.Icons.KEY,
            on_click=self.on_toggle_config,
        )
        self.clear_chat_button = ft.Button(
            content="대화 지우기",
            icon=ft.Icons.DELETE_OUTLINE,
            on_click=self.on_clear_chat,
        )

        # ---------- 접이식 API 키 & 모델 설정 영역 ----------
        self.api_key_field = ft.TextField(
            label="API 키",
            password=True,
            can_reveal_password=True,
            expand=True,
            helper="운영체제 보관함(맥: 키체인, 윈도우: 자격 증명 관리자)에 암호화 저장됩니다.",
        )
        self.model_field = ft.TextField(
            label="모델명",
            width=220,
            on_change=self.on_change_model_or_url,
        )
        self.base_url_field = ft.TextField(
            label="BAZE API Gateway 주소",
            expand=True,
            on_change=self.on_change_model_or_url,
        )
        self.save_key_button = ft.FilledButton(
            content="키 저장",
            icon=ft.Icons.SAVE,
            on_click=self.on_save_key,
        )
        self.delete_key_button = ft.Button(
            content="키 삭제",
            icon=ft.Icons.DELETE,
            on_click=self.on_delete_key,
        )
        self.config_feedback = ft.Text(size=12, visible=False)
        self.config_box = ft.Column(
            [
                ft.Divider(),
                ft.Row([self.api_key_field]),
                ft.Row(
                    [self.model_field, self.base_url_field],
                    wrap=True,
                ),
                ft.Row(
                    [
                        self.save_key_button,
                        self.delete_key_button,
                        self.config_feedback,
                    ],
                    wrap=True,
                ),
            ],
            visible=False,
        )

        # ---------- 채팅 영역 ----------
        self.chat_list = ft.ListView(expand=True, spacing=10, auto_scroll=True)
        self.prompt_field = ft.TextField(
            hint_text="LMS 일정·과제·공지에 대해 물어보세요... (예: 오늘 제일 급한 강의 뭐야?)",
            expand=True,
            on_submit=self.on_send,
        )
        self.send_button = ft.FilledButton(
            content="보내기",
            icon=ft.Icons.SEND,
            on_click=self.on_send,
        )

        # 작업 실행 중 비활성화할 컨트롤 (app.py가 사용)
        self.action_buttons: list[ft.Control] = [
            self.provider_button,
            self.todo_button,
            self.save_key_button,
            self.delete_key_button,
            self.clear_chat_button,
            self.send_button,
            self.prompt_field,
        ]

        self.content = ft.Column(
            [
                section_card(
                    "AI 비서 (BAZE · Gemini)",
                    small_text(
                        "수집된 LMS 강의·과제·공지 일정을 바탕으로 지금 해야 할 일을 정리하고 자유롭게 대화합니다."
                    ),
                    ft.Row(
                        [self.provider_button, self.key_status_text],
                        wrap=True,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    ),
                    ft.Row(
                        [
                            self.todo_button,
                            self.toggle_config_button,
                            self.clear_chat_button,
                        ],
                        wrap=True,
                    ),
                    self.config_box,
                ),
                ft.Container(
                    content=self.chat_list,
                    expand=True,
                    border=ft.Border.all(1, ft.Colors.OUTLINE_VARIANT),
                    border_radius=10,
                    padding=12,
                ),
                ft.Row([self.prompt_field, self.send_button]),
            ],
            expand=True,
        )

    # ---------- 상태 갱신 ----------

    def _current_provider(self) -> AiProvider:
        selected = self.provider_button.selected
        return "gemini" if selected and "gemini" in selected else "baze"

    def refresh(self) -> None:
        settings = load_settings()
        provider: AiProvider = settings.ai_provider
        self.provider_button.selected = {provider}
        self._sync_provider_fields(provider, settings)
        if not self.chat_list.controls:
            self._append_system_notice(
                "안녕하세요! '지금 해야 할 일 정리'를 누르거나 아래 입력창에 질문을 입력해 보세요."
            )

    def _sync_provider_fields(self, provider: AiProvider, settings=None) -> None:
        if settings is None:
            settings = load_settings()
        has_key = load_api_key(provider) is not None
        label = _provider_label(provider)
        if has_key:
            self.key_status_text.value = f"{label} API 키 저장됨 (OS 보관함)"
            self.key_status_text.color = ft.Colors.PRIMARY
        else:
            self.key_status_text.value = f"{label} API 키 미설정 — 'API 키 설정'에서 입력하세요"
            self.key_status_text.color = ft.Colors.ERROR

        self.api_key_field.label = f"{label} API 키"
        if provider == "baze":
            self.model_field.value = settings.baze_model or DEFAULT_BAZE_MODEL
            self.base_url_field.value = settings.baze_base_url or DEFAULT_BAZE_BASE_URL
            self.base_url_field.visible = True
        else:
            self.model_field.value = settings.gemini_model or DEFAULT_GEMINI_MODEL
            self.base_url_field.visible = False

    # ---------- 설정 이벤트 ----------

    def on_change_provider(self, _: ft.Event) -> None:
        provider = self._current_provider()
        settings = load_settings()
        settings.ai_provider = provider
        save_settings(settings)
        self.api_key_field.value = ""
        self.config_feedback.visible = False
        self._sync_provider_fields(provider, settings)
        self.content.update()

    def on_toggle_config(self, _: ft.Event) -> None:
        self.config_box.visible = not self.config_box.visible
        self.toggle_config_button.content = (
            "설정 닫기" if self.config_box.visible else "API 키 설정"
        )
        self.content.update()

    def on_change_model_or_url(self, _: ft.Event) -> None:
        settings = load_settings()
        provider = self._current_provider()
        model = (self.model_field.value or "").strip()
        if provider == "baze":
            if model:
                settings.baze_model = model
            url = (self.base_url_field.value or "").strip()
            if url:
                settings.baze_base_url = url
        else:
            if model:
                settings.gemini_model = model
        save_settings(settings)

    def on_save_key(self, _: ft.Event) -> None:
        provider = self._current_provider()
        raw_key = (self.api_key_field.value or "").strip()
        try:
            save_api_key(provider, raw_key)
        except AiError as error:
            self._show_feedback(str(error), ft.Colors.ERROR)
            return
        self.api_key_field.value = ""
        self._sync_provider_fields(provider)
        self._show_feedback(
            f"{_provider_label(provider)} API 키를 OS 보관함에 암호화 저장했습니다.",
            ft.Colors.PRIMARY,
        )

    def on_delete_key(self, _: ft.Event) -> None:
        provider = self._current_provider()
        delete_api_key(provider)
        self.api_key_field.value = ""
        self._sync_provider_fields(provider)
        self._show_feedback(
            f"{_provider_label(provider)} API 키를 삭제했습니다.",
            ft.Colors.ON_SURFACE_VARIANT,
        )

    def _show_feedback(self, text: str, color: str) -> None:
        self.config_feedback.value = text
        self.config_feedback.color = color
        self.config_feedback.visible = True
        self.content.update()

    # ---------- 채팅 & 할 일 정리 ----------

    def on_clear_chat(self, _: ft.Event) -> None:
        self.history.clear()
        self.chat_list.controls.clear()
        self._append_system_notice("대화를 초기화했습니다.")
        self.content.update()

    def _append_system_notice(self, text: str) -> None:
        self.chat_list.controls.append(
            ft.Container(
                content=ft.Text(
                    text, size=12, color=ft.Colors.ON_SURFACE_VARIANT, selectable=True
                ),
                alignment=ft.Alignment.CENTER,
                padding=6,
            )
        )

    def _append_bubble(self, role: str, text: str) -> None:
        is_user = role == "user"
        bubble = ft.Container(
            content=ft.Column(
                [
                    ft.Text(
                        "나" if is_user else f"AI 비서 ({_provider_label(self._current_provider())})",
                        size=11,
                        weight=ft.FontWeight.BOLD,
                        color=ft.Colors.PRIMARY if is_user else ft.Colors.SECONDARY,
                    ),
                    ft.Text(text, size=13, selectable=True),
                ],
                spacing=4,
                tight=True,
            ),
            bgcolor=(
                ft.Colors.PRIMARY_CONTAINER
                if is_user
                else ft.Colors.SURFACE_CONTAINER_HIGHEST
            ),
            border_radius=10,
            padding=12,
            width=540,
        )
        row = ft.Row(
            [bubble],
            alignment=(
                ft.MainAxisAlignment.END if is_user else ft.MainAxisAlignment.START
            ),
        )
        self.chat_list.controls.append(row)

    def _require_api_key(self, provider: AiProvider) -> str:
        key = load_api_key(provider)
        if not key:
            self.config_box.visible = True
            self.toggle_config_button.content = "설정 닫기"
            self._show_feedback(
                f"{_provider_label(provider)} API 키를 먼저 저장하세요.",
                ft.Colors.ERROR,
            )
            raise JobError(
                f"{_provider_label(provider)} API 키가 없습니다. 'API 키 설정'에서 입력해 주세요."
            )
        return key

    def on_summarize_todo(self, _: ft.Event) -> None:
        settings = load_settings()
        provider = self._current_provider()
        try:
            api_key = self._require_api_key(provider)
        except JobError:
            return

        self._append_bubble("user", "지금 내가 해야 할 일을 우선순위대로 정리해 줘.")
        self.content.update()

        def job() -> None:
            model = (
                settings.baze_model if provider == "baze" else settings.gemini_model
            )
            try:
                reply = summarize_todo(
                    provider=provider,
                    api_key=api_key,
                    save_dir=settings.save_path(),
                    settings=settings,
                    model=model,
                    baze_base_url=settings.baze_base_url,
                )
            except AiError as error:
                raise JobError(str(error)) from None

            self.history.append(
                AiMessage(role="user", content="지금 내가 해야 할 일을 정리해 줘.")
            )
            self.history.append(AiMessage(role="assistant", content=reply))
            self.on_screen(lambda: self._append_bubble("assistant", reply))

        self.run_job(f"{_provider_label(provider)} 할 일 정리", job)

    def on_send(self, _: ft.Event) -> None:
        text = (self.prompt_field.value or "").strip()
        if not text:
            return
        settings = load_settings()
        provider = self._current_provider()
        try:
            api_key = self._require_api_key(provider)
        except JobError:
            return

        self.prompt_field.value = ""
        self._append_bubble("user", text)
        self.content.update()

        request_messages = [*self.history, AiMessage(role="user", content=text)]

        def job() -> None:
            context = build_study_context(settings.save_path(), settings)
            system_prompt = build_chat_system_prompt(context)
            model = (
                settings.baze_model if provider == "baze" else settings.gemini_model
            )
            try:
                reply = ask_ai(
                    provider=provider,
                    api_key=api_key,
                    messages=request_messages,
                    system_prompt=system_prompt,
                    model=model,
                    baze_base_url=settings.baze_base_url,
                )
            except AiError as error:
                raise JobError(str(error)) from None

            self.history.append(AiMessage(role="user", content=text))
            self.history.append(AiMessage(role="assistant", content=reply))
            self.on_screen(lambda: self._append_bubble("assistant", reply))

        self.run_job(f"{_provider_label(provider)} AI 응답", job)
