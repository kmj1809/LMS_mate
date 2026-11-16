"""lms/watcher.py에서 브라우저 없이 확인할 수 있는 부분 테스트."""

from lms_mate.lms.watcher import format_clock, is_finished, is_vod_player


def test_is_vod_player() -> None:
    assert is_vod_player("https://lms.kyonggi.ac.kr/mod/vod/viewer.php?id=1092779")
    assert not is_vod_player(
        "https://lms.kyonggi.ac.kr/mod/xncommons/viewer.php?i=349594"
    )


def test_is_finished() -> None:
    assert is_finished(0, 100, ended=True, expected_length=100)
    assert is_finished(99.5, 100, ended=False, expected_length=100)  # 끝 1초 전
    assert not is_finished(50, 100, ended=False, expected_length=100)
    assert not is_finished(0, 0, ended=False, expected_length=None)  # 길이를 모름


def test_intro_video_end_is_not_lecture_end() -> None:
    # 23분 34초 강의 앞의 4초짜리 인트로가 끝났을 때 (2026-11-16 실제로 본 상황)
    assert not is_finished(4, 4, ended=True, expected_length=1414)
    # 강의 길이를 모를 때도 30초 미만 영상은 인트로로 본다
    assert not is_finished(4, 4, ended=True, expected_length=None)
    assert is_finished(1414, 1414, ended=True, expected_length=None)


def test_format_clock() -> None:
    assert format_clock(65) == "01:05"
    assert format_clock(8886) == "2:28:06"
    assert format_clock(12.9) == "00:12"
