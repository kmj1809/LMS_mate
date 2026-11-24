"""여러 화면에서 같이 쓰는 부품."""

import os
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

import flet as ft

# 화면이 오래 걸리는 작업을 맡길 때 쓰는 함수 모양: run_job("작업 이름", 작업 함수)
# (app.py의 LmsMateApp.run_job이 실제 구현)
RunJob = Callable[[str, Callable[[], None]], None]

# 진행 막대를 채우는 함수 모양: show_progress(끝난 비율 0.0~1.0, 지금 하는 일)
# (app.py의 LmsMateApp.show_progress가 실제 구현)
ShowProgress = Callable[[float, str], None]

# 작업 스레드에서 화면을 바꿀 때 쓰는 함수 모양: on_screen(화면을 바꾸는 함수)
# 바꾼 뒤 창에 바로 보이게 해 준다. (app.py의 LmsMateApp.on_screen이 실제 구현)
OnScreen = Callable[[Callable[[], None]], None]


def section_card(title: str, *rows: ft.Control) -> ft.Card:
    """제목이 붙은 카드 하나. 화면의 영역(로그인, 자료 받기 등)마다 같은 모양으로 쓴다."""
    heading = ft.Text(title, size=18, weight=ft.FontWeight.BOLD)
    return ft.Card(ft.Container(ft.Column([heading, *rows]), padding=16))


def small_text(text: str) -> ft.Text:
    """설명용 작은 글자."""
    return ft.Text(text, size=12, color=ft.Colors.ON_SURFACE_VARIANT)


def keep_english_only(text: str) -> str:
    """키보드로 칠 수 있는 영어·숫자·기호(ASCII)만 남긴다. 한글 등은 지운다.

    예: 'pass워드12!' -> 'pass12!'
    """
    return "".join(char for char in text if char.isascii() and char.isprintable())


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
