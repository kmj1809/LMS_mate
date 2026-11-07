"""파일·폴더 이름 만들기."""

import re
from urllib.parse import unquote, urlparse

_INVALID_FILENAME_CHARS = re.compile(r'[\\/:*?"<>|\r\n\t]')

# 과목명 끝의 과목 코드. 예: '자료구조 (AB123_0001)'의 ' (AB123_0001)'
_COURSE_CODE_SUFFIX = re.compile(r"\s*\(\s*[A-Za-z0-9]+_\d+\s*\)\s*$")


def sanitize_filename(name: str, max_length: int = 100) -> str:
    """파일·폴더 이름으로 쓸 수 없는 문자를 '_'로 바꾸고 길이를 제한한다."""
    cleaned = _INVALID_FILENAME_CHARS.sub("_", name)
    cleaned = re.sub(r"\s+", " ", cleaned).strip().strip(".")
    return cleaned[:max_length].strip() or "제목없음"


def clean_course_name(raw: str) -> str:
    """'강좌: 자료구조 | 경기대학교' 같은 페이지 제목에서 과목명만 남긴다."""
    name = raw.split(" | ")[0].strip()
    for prefix in ("강좌:", "Course:"):
        name = name.removeprefix(prefix)
    return name.strip()


def course_folder_name(course_name: str, professor: str | None) -> str:
    """과목 폴더 이름을 '<과목명>_<교수명>'으로 만든다. 과목 코드는 뗀다.

    예: ('자료구조 (AB123_0001)', '홍길동') -> '자료구조_홍길동'
    """
    name = _COURSE_CODE_SUFFIX.sub("", course_name).strip()
    if professor and professor.strip():
        name = f"{name}_{professor.strip()}"
    return sanitize_filename(name)


def article_folder_name(number: int, title: str, month_day: str | None) -> str:
    """공지 폴더 이름을 '<공지번호>_<제목>_<MM-DD>'로 만든다. 날짜를 모르면 뺀다.

    제목만 길이를 줄여서, 제목이 길어도 번호와 날짜는 잘리지 않게 한다.
    예: (1, '예시제목', '09-06') -> '1_예시제목_09-06'
    """
    name = f"{number}_{sanitize_filename(title, max_length=80)}"
    if month_day:
        name = f"{name}_{month_day}"
    return name


def filename_from_url(url: str) -> str:
    """URL 경로의 마지막 부분을 디코딩해서 파일명으로 쓴다."""
    last_part = urlparse(url).path.rstrip("/").rsplit("/", 1)[-1]
    return sanitize_filename(unquote(last_part))


def filename_from_content_disposition(header: str | None) -> str | None:
    """Content-Disposition 헤더에서 파일명을 꺼낸다. 없으면 None."""
    if not header:
        return None

    # RFC 5987 형식: filename*=UTF-8''%EC%82%AC...
    encoded = re.search(r"filename\*\s*=\s*[\w-]+''([^;]+)", header, re.IGNORECASE)
    if encoded:
        return sanitize_filename(unquote(encoded.group(1).strip().strip('"')))

    plain = re.search(r'filename\s*=\s*"?([^";]+)"?', header, re.IGNORECASE)
    if not plain:
        return None
    name = unquote(plain.group(1).strip())
    # 서버가 UTF-8 바이트를 그대로 보내면 latin-1로 잘못 읽히는 경우가 있어 되돌려 본다.
    try:
        name = name.encode("latin-1").decode("utf-8")
    except UnicodeError:
        pass
    return sanitize_filename(name)
