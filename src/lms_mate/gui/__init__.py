"""LMS Mate 프로그램 화면 (`uv run lms-mate`). Flet으로 만든 창 하나.

<<<<<<< HEAD
- app.py           창 틀: 왼쪽 메뉴, 진행 막대, 진행 기록 모으기, 오래 걸리는 작업 실행
- fetch_view.py    '자료 받기' 탭 (진행 기록도 여기에 보인다)
=======
- app.py           창 틀: 왼쪽 메뉴, 진행 기록, 오래 걸리는 작업 실행
- fetch_view.py    '자료 받기' 탭
>>>>>>> b1bdca7 (first_try)
- settings_view.py '설정' 탭 (로그인 방식, 계정, 세션)
- widgets.py       여러 화면이 같이 쓰는 부품

로그인·수집은 시간이 오래 걸리므로 별도 스레드에서 돌리고,
그동안 나오는 print 출력을 진행 기록 창으로 옮긴다.
"""

import flet as ft

from lms_mate.gui.app import LmsMateApp


def start(page: ft.Page) -> None:
    LmsMateApp(page).build()


def main() -> None:
    ft.run(start)
