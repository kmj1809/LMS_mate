"""lms/fetcher.py의 진행 비율 계산 테스트."""

from lms_mate.lms.fetcher import overall_progress


def test_overall_progress_splits_by_course_then_step() -> None:
    assert overall_progress(0, 4, 0, 10) == 0.0
    assert overall_progress(1, 4, 5, 10) == 0.375
    assert overall_progress(3, 4, 10, 10) == 1.0


def test_overall_progress_handles_zero_counts() -> None:
    assert overall_progress(0, 0, 0, 0) == 1.0  # 받을 과목이 없으면 끝난 것
    assert overall_progress(1, 2, 0, 0) == 0.5
