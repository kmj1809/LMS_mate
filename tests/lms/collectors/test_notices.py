"""notices.py에서 브라우저 없이 동작하는 부분 테스트. 주소·제목은 예시 값이다."""

import json
from pathlib import Path

from lms_mate.config import LMS_BASE_URL
from lms_mate.lms.collectors.notices import (
    SCHEDULES_FILENAME,
    bwid_sort_key,
    find_saved_article_ids,
    rebuild_all_notice_schedules,
    split_saved_article,
)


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


def test_split_saved_article() -> None:
    content = "# 예시제목\n\n원본: https://lms.example/a\n\n첫 줄\n둘째 줄\n"

    assert split_saved_article(content) == (
        "예시제목",
        "https://lms.example/a",
        "첫 줄\n둘째 줄",
    )


def test_rebuild_replaces_old_schedules(tmp_path: Path) -> None:
    course_dir = tmp_path / "예시과목"
    article_dir = course_dir / "공지사항" / "1_기말고사 안내_12-01"
    article_dir.mkdir(parents=True)
    (article_dir / "본문.md").write_text(
        "# 기말고사 안내\n\n원본: https://lms.example/a\n\n"
        "작성자 : 홍길동 작성일 : 2026-12-01 10:00 조회수 : 3\n"
        "기말고사는 2026년 12월 15일에 봅니다.\n",
        encoding="utf-8",
    )
    # 예전 규칙으로 잘못 찾았던 일정(작성일)이 남아 있던 파일
    schedules_file = course_dir / SCHEDULES_FILENAME
    schedules_file.write_text('[{"start": "2026-12-01T10:00:00"}]', encoding="utf-8")
    (tmp_path / "공지없는과목").mkdir()  # 공지사항 폴더가 없으면 파일을 만들지 않는다

    assert rebuild_all_notice_schedules(tmp_path) == 1
    saved = json.loads(schedules_file.read_text(encoding="utf-8"))
    assert [item["start"] for item in saved] == ["2026-12-15T09:00:00"]
    assert saved[0]["event_title"] == "기말고사 안내"
    assert not (tmp_path / "공지없는과목" / SCHEDULES_FILENAME).exists()
