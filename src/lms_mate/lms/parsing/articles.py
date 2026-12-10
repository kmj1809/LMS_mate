"""게시글 본문 글자에서 정보 꺼내기."""

import re
from datetime import date

# 게시글 본문 위쪽의 '작성일 : 2026-09-08 11:05'
_POSTED_DATE = re.compile(r"작성일\s*:\s*(\d{4})-(\d{1,2})-(\d{1,2})")


def find_posted_date(article_text: str) -> date | None:
    """게시글 글자에서 작성일을 찾아 돌려준다. 없으면 None.

    예: '작성자 : 홍길동 작성일 : 2026-09-08 11:05' -> 2026-09-08
    """
    match = _POSTED_DATE.search(article_text)
    if not match:
        return None
    try:
        return date(int(match.group(1)), int(match.group(2)), int(match.group(3)))
    except ValueError:
        return None


def find_posted_month_day(article_text: str) -> str | None:
    """게시글 글자에서 작성일을 찾아 'MM-DD'로 돌려준다. 없으면 None.

    예: '작성자 : 홍길동 작성일 : 2026-09-08 11:05' -> '09-08'
    """
    posted = find_posted_date(article_text)
    if posted is None:
        return None
    return f"{posted:%m-%d}"
