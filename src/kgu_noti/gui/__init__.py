"""KGU_Noti 프로그램 화면 (`uv run kgu-noti`). Flet으로 만든 창 하나.

- app.py           창 틀: 왼쪽 메뉴, 진행 기록, 오래 걸리는 작업 실행
- fetch_view.py    '자료 받기' 탭
- settings_view.py '설정' 탭 (로그인 방식, 계정, 세션)
- widgets.py       여러 화면이 같이 쓰는 부품

로그인·수집은 시간이 오래 걸리므로 별도 스레드에서 돌리고,
그동안 나오는 print 출력을 진행 기록 창으로 옮긴다.
"""

import flet as ft

from kgu_noti.gui.app import KguNotiApp


def start(page: ft.Page) -> None:
    KguNotiApp(page).build()


def main() -> None:
    ft.run(start)
