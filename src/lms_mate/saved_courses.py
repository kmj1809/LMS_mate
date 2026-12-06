"""이미 받아 둔 자료(과목별 data.json) 읽기.

자료를 받으면 과목 폴더마다 data.json이 생긴다. (lms/collectors/attendance.py)
- list_saved_courses: 과목 id·이름 ('자료 받기' 탭의 과목 고르기)
- list_unwatched_lectures: 아직 출석 안 된 영상 ('강의 보기' 탭, 기간 지난 영상은 골라서)
"""

import json
from dataclasses import dataclass, field
from datetime import datetime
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
    courses: dict[str, SavedCourse] = {}
    for data_file, data in _read_data_files(save_dir):
        course_id = str(data.get("course_id") or "")
        if not course_id.isdigit():
            continue
        name = data.get("course_name") or data_file.parent.name
        courses.setdefault(course_id, SavedCourse(course_id, str(name)))
    return sorted(courses.values(), key=lambda course: course.name)


@dataclass
class PendingLecture:
    """아직 출석이 안 된 영상 하나."""

    course_name: str  # 과목 폴더 이름 (<과목명>_<교수명>)
    week: str  # 예: '4주차'
    title: str
    viewer_url: str  # 재생 창 주소 (mod/xncommons/viewer.php 또는 mod/vod/viewer.php)
    end: datetime  # 출석 인정 기간이 끝나는 때
    length_seconds: int | None  # 영상 길이(초). 모르면 None
    # 다 본 뒤 출석을 다시 확인할 때 쓴다 (data.json의 course_id·course_labels)
    course_id: str = ""
    course_labels: list[str] = field(default_factory=list)
    # 출석 인정 기간이 이미 지난 영상. 봐도 출석에는 반영되지 않는다.
    expired: bool = False


def list_unwatched_lectures(
    save_dir: Path, now: datetime, include_expired: bool = False
) -> list[PendingLecture]:
    """출석이 X인 영상을 찾는다.

    - 기본: 아직 출석 인정 기간 안인 영상만, 마감이 빠른 순서로.
    - include_expired=True: 그 뒤에 기간이 이미 지난 영상(expired=True)도 마감이 빠른 순서로 붙인다.
      기간이 지난 영상은 항상 기간 안 영상보다 뒤에 온다.
    - 출석 대상이 아닌 영상(attended가 null)과 이미 출석한 영상은 뺀다.
    - 재생 창 주소가 없거나 기간을 모르는 영상, 아직 기간이 시작 안 한 영상도 뺀다.
    - data.json은 마지막으로 자료를 받은 때의 상태다. 최신 출석은 '자료 받기'로 다시 받아야 반영된다.
    """
    in_period: list[PendingLecture] = []
    expired: list[PendingLecture] = []
    for data_file, data in _read_data_files(save_dir):
        course_name = str(data.get("course_name") or data_file.parent.name)
        course_id = str(data.get("course_id") or "")
        labels = [str(label) for label in data.get("course_labels") or []]
        for item in data.get("lectures") or []:
            found = _unattended_lecture(course_name, item)
            if found is None:
                continue
            lecture, start = found
            lecture.course_id = course_id
            lecture.course_labels = labels
            if start <= now <= lecture.end:
                in_period.append(lecture)
            elif lecture.end < now and include_expired:
                lecture.expired = True
                expired.append(lecture)

    def by_deadline(lecture: PendingLecture) -> tuple[datetime, str]:
        return (lecture.end, lecture.course_name)

    return sorted(in_period, key=by_deadline) + sorted(expired, key=by_deadline)


def _unattended_lecture(
    course_name: str, item: object
) -> tuple[PendingLecture, datetime] | None:
    """data.json의 영상 하나가 출석 X이고 재생할 수 있으면 (영상, 기간 시작), 아니면 None."""
    if not isinstance(item, dict) or item.get("attended") is not False:
        return None
    viewer_url = item.get("viewer_url") or ""
    try:
        start = datetime.fromisoformat(item.get("start") or "")
        end = datetime.fromisoformat(item.get("end") or "")
    except ValueError:
        return None
    if not viewer_url:
        return None
    length = item.get("length_seconds")
    lecture = PendingLecture(
        course_name=course_name,
        week=str(item.get("week") or ""),
        title=str(item.get("title") or ""),
        viewer_url=str(viewer_url),
        end=end,
        length_seconds=length if isinstance(length, int) else None,
    )
    return lecture, start


def _read_data_files(save_dir: Path) -> list[tuple[Path, dict]]:
    """저장 폴더의 과목별 data.json을 (파일 위치, 내용)으로 읽는다. 없거나 깨진 파일은 건너뛴다."""
    if not save_dir.is_dir():
        return []
    found: list[tuple[Path, dict]] = []
    for data_file in sorted(save_dir.glob(f"*/{DATA_FILENAME}")):
        try:
            data = json.loads(data_file.read_text(encoding="utf-8"))
        except OSError, ValueError:
            continue
        if isinstance(data, dict):
            found.append((data_file, data))
    return found
