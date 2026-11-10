"""이미 받아 둔 과목 목록 읽기. ('자료 받기' 탭의 과목 고르기 칸에 쓴다)

자료를 받으면 과목 폴더마다 data.json이 생긴다. (lms/collectors/attendance.py)
그 안의 course_id·course_name을 읽어, 다음에 받을 때 과목을 고를 수 있게 한다.
"""

import json
from dataclasses import dataclass
from pathlib import Path

DATA_FILENAME = "data.json"


@dataclass
class SavedCourse:
    course_id: str
    name: str  # 과목 폴더 이름 (<과목명>_<교수명>)


def list_saved_courses(save_dir: Path) -> list[SavedCourse]:
    """저장 폴더에서 받아 둔 과목을 이름순으로 찾는다.

    data.json이 없거나 깨진 폴더는 건너뛴다. 같은 과목 id가 여러 폴더에 있으면 하나만 남긴다.
    """
    if not save_dir.is_dir():
        return []

    courses: dict[str, SavedCourse] = {}
    for data_file in sorted(save_dir.glob(f"*/{DATA_FILENAME}")):
        try:
            data = json.loads(data_file.read_text(encoding="utf-8"))
        except OSError, ValueError:
            continue
        if not isinstance(data, dict):
            continue
        course_id = str(data.get("course_id") or "")
        if not course_id.isdigit():
            continue
        name = data.get("course_name") or data_file.parent.name
        courses.setdefault(course_id, SavedCourse(course_id, str(name)))
    return sorted(courses.values(), key=lambda course: course.name)
