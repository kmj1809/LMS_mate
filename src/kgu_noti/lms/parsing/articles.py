"""게시글 본문 글자에서 정보 꺼내기."""

import re

# 게시글 본문 위쪽의 '작성일 : 2026-09-08 11:05'
_POSTED_DATE = re.compile(r"작성일\s*:\s*(\d{4})-(\d{1,2})-(\d{1,2})")


def find_posted_month_day(article_text: str) -> str | None:
    """게시글 글자에서 작성일을 찾아 'MM-DD'로 돌려준다. 없으면 None.

    예: '작성자 : 홍길동 작성일 : 2026-09-08 11:05' -> '09-08'
    """
    match = _POSTED_DATE.search(article_text)
    if not match:
        return None
    month, day = int(match.group(2)), int(match.group(3))
    return f"{month:02d}-{day:02d}"
