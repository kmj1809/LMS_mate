"""gui/widgets.py에서 창 없이 확인할 수 있는 부분 테스트."""

from kgu_noti.gui.widgets import LineWriter, keep_english_only


def test_line_writer_splits_lines() -> None:
    lines: list[str] = []
    writer = LineWriter(lines.append)

    print("첫째 줄\n둘째", file=writer, end="")
    assert lines == ["첫째 줄"]  # 줄바꿈 전까지는 모아 둔다

    print(" 줄", file=writer)
    print(file=writer)
    assert lines == ["첫째 줄", "둘째 줄", ""]


def test_line_writer_flush_sends_rest() -> None:
    lines: list[str] = []
    writer = LineWriter(lines.append)
    writer.write("끝나지 않은 줄")
    writer.flush()
    assert lines == ["끝나지 않은 줄"]


def test_keep_english_only_removes_korean() -> None:
    assert keep_english_only("pass워드12!") == "pass12!"
    assert keep_english_only("ㅔㅁㄴㄴ") == ""


def test_keep_english_only_keeps_symbols() -> None:
    password = "Ab1 !@#$%^&*()_+-=[]{};':\",./<>?`~|\\"
    assert keep_english_only(password) == password
