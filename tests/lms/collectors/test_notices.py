"""notices.py에서 브라우저 없이 동작하는 부분 테스트. 주소·제목은 예시 값이다."""

from pathlib import Path

from kgu_noti.config import LMS_BASE_URL
from kgu_noti.lms.collectors.notices import bwid_sort_key, find_saved_article_ids


def test_bwid_sort_key_sorts_by_number() -> None:
    assert sorted(["100", "99", "1000"], key=bwid_sort_key) == ["99", "100", "1000"]


def test_find_saved_article_ids(tmp_path: Path) -> None:
    article_dir = tmp_path / "1_예시제목_09-06"
    article_dir.mkdir()
    url = f"{LMS_BASE_URL}/mod/ubboard/article.php?id=1&bwid=560191"
    (article_dir / "본문.md").write_text(
        f"# 예시제목\n\n원본: {url}\n\n본문\n", encoding="utf-8"
    )
    (tmp_path / "2_본문없음_09-07").mkdir()  # 받다가 실패한 글은 다시 받아야 한다

    assert find_saved_article_ids(tmp_path) == {"560191"}
