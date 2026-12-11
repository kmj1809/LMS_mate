"""발표 시연용 예시 데이터 만들기.

실행한 시각을 기준으로 마감 날짜를 정해, 가짜 과목 4개를 demo/LMS_Mate_Demo_Data/ 에 만든다.
(알림·캘린더 탭은 지금부터 72시간 안의 마감만 보여 주므로, 날짜를 고정해 두면 발표 날에 안 보인다.)

    uv run python demo/make_demo_data.py

실행하면 LMS Mate의 저장 위치도 이 폴더로 바꿔서, 강의 보기·알림·캘린더 탭에 예시가 바로 보인다.
시연이 끝나면 설정 탭의 '기본 폴더로'를 눌러 원래 저장 위치(LMS_Mate_Data)로 돌린다.
과목·교수·링크는 모두 가짜다. 다시 실행하면 그 폴더만 지우고 새로 만든다.
"""

import json
import shutil
from datetime import date, datetime, timedelta
from pathlib import Path

from lms_mate.settings import load_settings, save_settings

OUT_DIR = Path(__file__).parent / "LMS_Mate_Demo_Data"
SEMESTER_FIRST_MONDAY = date(
    2026, 8, 31
)  # 1주차 [9월01일 - 9월07일]이 들어 있는 주의 월요일
FAKE_LMS = (
    "https://lms.kyonggi.ac.kr"  # 가짜 번호라 눌러도 LMS에서 '찾을 수 없음'이 뜬다
)


# ---------- 날짜·문자열 도우미 ----------


def iso(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%dT%H:%M:%S")


def week_number(day: date) -> int:
    return (day - SEMESTER_FIRST_MONDAY).days // 7 + 1


def week_section(day: date) -> str:
    """예: '15주차 [12월07일 - 12월13일]' (LMS 주차 제목 모양)"""
    monday = SEMESTER_FIRST_MONDAY + timedelta(weeks=week_number(day) - 1)
    sunday = monday + timedelta(days=6)
    return (
        f"{week_number(day)}주차 [{monday.month}월{monday.day:02d}일 - "
        f"{sunday.month}월{sunday.day:02d}일]"
    )


def length_text(seconds: int) -> str:
    hours, rest = divmod(seconds, 3600)
    minutes, secs = divmod(rest, 60)
    if hours:
        return f"{hours:02d}:{minutes:02d}:{secs:02d}"
    return f"{minutes:02d}:{secs:02d}"


def end_of_day(base: datetime, days: int) -> datetime:
    """base에서 days일 뒤 23:59:59."""
    return (base + timedelta(days=days)).replace(hour=23, minute=59, second=59)


def korean_date(dt: datetime) -> str:
    weekday = "월화수목금토일"[dt.weekday()]
    return f"{dt.month}월 {dt.day}일({weekday}) {dt.hour}시"


# ---------- data.json 항목 만들기 ----------


def lecture(
    title: str,
    end: datetime,
    length_seconds: int,
    attended: bool | None,
    video_id: int,
    days_open: int = 7,
) -> dict:
    """영상 하나. 출석 인정 기간은 마감 days_open일 전부터 마감까지."""
    start = (end - timedelta(days=days_open)).replace(hour=0, minute=0, second=0)
    section = week_section(end.date())
    return {
        "section": section,
        "title": title,
        "url": f"{FAKE_LMS}/mod/xncommons/view.php?id={video_id}",
        "viewer_url": f"{FAKE_LMS}/mod/xncommons/viewer.php?i={video_id}",
        "period": f"{start:%Y-%m-%d %H:%M:%S} ~ {end:%Y-%m-%d %H:%M:%S}",
        "length": length_text(length_seconds),
        "attended": attended,
        "week": f"{week_number(end.date())}주차",
        "start": iso(start),
        "end": iso(end),
        "length_seconds": length_seconds,
    }


def assignment(
    course_id: str,
    course_name: str,
    title: str,
    due: datetime,
    submitted: bool,
    assign_id: int,
) -> dict:
    return {
        "course_id": course_id,
        "course_name": course_name,
        "title": title,
        "url": f"{FAKE_LMS}/mod/assign/view.php?id={assign_id}",
        "section": week_section(due.date()),
        "due_date_raw": f"{due:%Y-%m-%d %H:%M}",
        "due_date": iso(due),
        "submitted": submitted,
        "status": "제출 완료" if submitted else "미제출",
    }


def notice(title: str, number: int, posted: datetime, body_lines: list[str]) -> dict:
    return {"title": title, "number": number, "posted": posted, "body": body_lines}


def schedule(
    folder: str,
    notice_title: str,
    article_id: int,
    keyword: str,
    start: datetime,
    snippet: str,
) -> dict:
    """공지일정.json 항목 하나 (공지 본문에서 찾은 날짜)."""
    return {
        "course_id": folder,
        "course_name": folder,
        "notice_title": notice_title,
        "notice_url": f"{FAKE_LMS}/mod/ubboard/article.php?id=900000&bwid={article_id}",
        "event_title": f"{keyword}: {notice_title}",
        "start": iso(start),
        "end": None,
        "keyword": keyword,
        "snippet": snippet,
    }


# ---------- 파일 쓰기 ----------


def write_json(path: Path, data: object) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def write_course(
    folder: str,
    course_id: str,
    labels: list[str],
    weeks: list[dict],
    lectures: list[dict],
    assignments: list[dict],
    notices: list[dict],
    schedules: list[dict],
    now: datetime,
) -> None:
    course_dir = OUT_DIR / folder
    course_dir.mkdir(parents=True)
    counts = {
        status: sum(1 for w in weeks if w["status"] == status)
        for status in ("출석", "결석", "지각")
    }
    write_json(
        course_dir / "data.json",
        {
            "version": 1,
            "course_id": course_id,
            "course_name": folder,
            "fetched_at": iso(now),
            "course_labels": labels,
            "extracurricular": "비교과" in labels,
            "attendance": {"counts": counts, "weeks": weeks},
            "lectures": lectures,
        },
    )
    write_attendance_md(course_dir, labels, counts, weeks, lectures, now)
    if assignments:
        write_json(course_dir / "assignments.json", assignments)
        write_assignments_md(course_dir, assignments, now)
    write_json(course_dir / "공지일정.json", schedules)
    for item in notices:
        posted: datetime = item["posted"]
        notice_dir = (
            course_dir / "공지사항" / f"{item['number']}_{item['title']}_{posted:%m-%d}"
        )
        notice_dir.mkdir(parents=True)
        body = "\n".join(item["body"])
        (notice_dir / "본문.md").write_text(
            f"# {item['title']}\n\n"
            f"원본: {FAKE_LMS}/mod/ubboard/article.php?id=900000\n\n"
            f"{item['title']}\n"
            f"작성자 : 담당교수 작성일 : {posted:%Y-%m-%d %H:%M} 조회수 : 42\n"
            f"{body}\n",
            encoding="utf-8",
        )


def write_attendance_md(
    course_dir: Path,
    labels: list[str],
    counts: dict[str, int],
    weeks: list[dict],
    lectures: list[dict],
    now: datetime,
) -> None:
    def line(lec: dict) -> str:
        start = datetime.fromisoformat(lec["start"])
        end = datetime.fromisoformat(lec["end"])
        mark = {True: "O", False: "X", None: "-"}[lec["attended"]]
        return (
            f"- {lec['week']} [{lec['title']}]({lec['url']}) "
            f"(인정 기간 {start:%m-%d %H:%M} ~ {end:%m-%d %H:%M}, "
            f"영상 길이 {lec['length']}, 출석 {mark})"
        )

    todo = [
        lec
        for lec in lectures
        if lec["attended"] is False and datetime.fromisoformat(lec["end"]) >= now
    ]
    lines = [
        "# 출석 현황",
        "",
        f"확인 시각: {now:%Y-%m-%d %H:%M}",
        "",
        f"과목 종류: {' '.join(labels)}",
        "",
        f"출석 {counts['출석']} · 결석 {counts['결석']} · 지각 {counts['지각']}",
        "",
    ]
    if todo:
        lines += ["## 아직 안 본 강의", ""] + [line(lec) for lec in todo] + [""]
    lines += ["## 주차별 출석", "", "| 주차 | 출석 |", "|---|---|"]
    lines += [f"| {w['week']} | {w['status']} |" for w in weeks]
    lines += ["", "## 영상 강의", ""] + [line(lec) for lec in lectures]
    (course_dir / "출석현황.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_assignments_md(
    course_dir: Path, assignments: list[dict], now: datetime
) -> None:
    lines = [
        "# 과제 현황",
        "",
        f"확인 시각: {now:%Y-%m-%d %H:%M}",
        "",
        "## 전체 과제 목록",
        "",
        "| 주차 | 과제명 | 마감 일시 | 제출 여부 | 상태 |",
        "|---|---|---|---|---|",
    ]
    for a in assignments:
        done = "✅ 제출 완료" if a["submitted"] else "❌ 미제출"
        lines.append(
            f"| {a['section']} | [{a['title']}]({a['url']}) | "
            f"{a['due_date_raw']}:00 | {done} | {a['status']} |"
        )
    (course_dir / "과제현황.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def weeks_until(now: datetime, statuses: list[str]) -> list[dict]:
    """1주차부터 이번 주 전까지는 statuses를 돌려 쓰고, 그 뒤 주차는 '-'(아직 안 함)."""
    current = week_number(now.date())
    weeks = []
    for n in range(1, 16):
        status = statuses[(n - 1) % len(statuses)] if n < current else "-"
        weeks.append({"week": str(n), "status": status})
    return weeks


# ---------- 과목 4개 ----------


def build(now: datetime) -> None:
    hour = now.replace(minute=0, second=0, microsecond=0)

    # 1. 자료구조: 마감 임박 영상, 기간 지난 영상, 오늘 마감 과제, 기말고사 공지
    folder = "자료구조_김데모"
    exam = (hour + timedelta(days=5)).replace(hour=10)
    write_course(
        folder,
        "900001",
        ["교과", "학부"],
        weeks_until(now, ["출석", "출석", "결석", "출석"]),
        [
            lecture(
                "트리와 이진 탐색 트리", hour - timedelta(days=12), 2710, True, 990101
            ),
            lecture("힙과 우선순위 큐", hour - timedelta(days=4), 3125, False, 990102),
            lecture(
                "그래프 탐색 (BFS·DFS)", hour + timedelta(hours=5), 3340, False, 990103
            ),
            lecture(
                "연습 문제 풀이 (출석 대상 아님)",
                hour + timedelta(hours=5),
                1488,
                None,
                990104,
            ),
            lecture("최단 경로 (다익스트라)", end_of_day(hour, 2), 2950, False, 990105),
        ],
        [
            assignment(
                "900001",
                folder,
                "과제 2: 연결 리스트 구현",
                hour - timedelta(days=10),
                True,
                880101,
            ),
            assignment(
                "900001",
                folder,
                "과제 3: 그래프 탐색 구현",
                hour + timedelta(hours=20),
                False,
                880102,
            ),
        ],
        [
            notice(
                "기말고사 안내",
                7,
                hour - timedelta(days=2),
                [
                    "1. 일시: " + korean_date(exam) + " ~ 12시",
                    "2. 장소: 8강의동 8201호",
                    "3. 범위: 9주차 정렬 ~ 15주차 최단 경로",
                    "4. 준비물: 학생증, 필기구",
                ],
            )
        ],
        [
            schedule(
                folder,
                "기말고사 안내",
                990701,
                "시험",
                exam,
                "1. 일시: " + korean_date(exam) + " ~ 12시",
            )
        ],
        now,
    )

    # 2. 웹프로그래밍: 내일 마감 영상, 팀 프로젝트 과제, 휴강 공지
    folder = "웹프로그래밍_박시연"
    no_class = (hour + timedelta(days=3)).replace(hour=13)
    write_course(
        folder,
        "900002",
        ["교과", "학부"],
        weeks_until(now, ["출석", "출석", "출석", "지각"]),
        [
            lecture("React 상태 관리", hour - timedelta(days=5), 2405, True, 990201),
            lecture("REST API 연동", end_of_day(hour, 1), 2890, False, 990202),
        ],
        [
            assignment(
                "900002",
                folder,
                "중간 과제: 포트폴리오 페이지",
                hour - timedelta(days=20),
                True,
                880201,
            ),
            assignment(
                "900002",
                folder,
                "팀 프로젝트 최종 보고서",
                end_of_day(hour, 2),
                False,
                880202,
            ),
        ],
        [
            notice(
                "휴강 및 보강 안내",
                5,
                hour - timedelta(days=1),
                [
                    korean_date(no_class) + " 수업은 학과 행사로 휴강합니다.",
                    "보강은 녹화 영상으로 대체하며, 다음 주에 올립니다.",
                ],
            )
        ],
        [
            schedule(
                folder,
                "휴강 및 보강 안내",
                990501,
                "휴강",
                no_class,
                korean_date(no_class) + " 수업은 학과 행사로 휴강합니다.",
            )
        ],
        now,
    )

    # 3. 대학영어: 영상 없는 대면 수업, 곧 마감인 과제, 발표 일정 공지
    folder = "대학영어_이예시"
    presentation = (hour + timedelta(days=2)).replace(hour=15)
    write_course(
        folder,
        "900003",
        ["교과", "학부"],
        weeks_until(now, ["출석"]),
        [],
        [
            assignment(
                "900003",
                folder,
                "Essay 2: My Campus Life",
                hour + timedelta(hours=3),
                False,
                880301,
            ),
        ],
        [
            notice(
                "기말 발표 일정",
                4,
                hour - timedelta(days=3),
                [
                    "기말 발표는 "
                    + korean_date(presentation)
                    + "부터 조별로 진행합니다.",
                    "발표 자료는 전날까지 과제 게시판에 올려 주세요.",
                ],
            )
        ],
        [
            schedule(
                folder,
                "기말 발표 일정",
                990401,
                "발표",
                presentation,
                "기말 발표는 " + korean_date(presentation) + "부터 조별로 진행합니다.",
            )
        ],
        now,
    )

    # 4. 비교과: 기간이 긴 영상 (알림에는 안 뜨고 강의 보기 목록에만 보임)
    folder = "2026-2학기 학습법 특강_교수학습개발센터"
    write_course(
        folder,
        "900004",
        ["eClass", "비교과"],
        [],
        [
            lecture(
                "1-1. 시험 대비 전략",
                end_of_day(hour, 6),
                1670,
                True,
                990401,
                days_open=60,
            ),
            lecture(
                "1-2. 시간 관리", end_of_day(hour, 6), 1601, False, 990402, days_open=60
            ),
            lecture(
                "2-1. 노트 정리법",
                end_of_day(hour, 6),
                1422,
                False,
                990403,
                days_open=60,
            ),
        ],
        [],
        [],
        [],
        now,
    )


def main() -> None:
    if OUT_DIR.exists():
        shutil.rmtree(OUT_DIR)
    OUT_DIR.mkdir(parents=True)
    now = datetime.now()
    build(now)
    settings = load_settings()
    settings.save_dir = str(OUT_DIR.resolve())
    save_settings(settings)
    print(f"시연용 예시 데이터를 만들었습니다: {OUT_DIR.resolve()}")
    print(
        "LMS Mate의 저장 위치를 이 폴더로 바꿨습니다. 켜 둔 창은 탭을 한 번 옮기면 반영됩니다."
    )
    print("시연이 끝나면 설정 탭의 '기본 폴더로'를 눌러 원래 위치로 돌리세요.")
    print(
        f"기준 시각: {now:%Y-%m-%d %H:%M} (알림 탭에는 이때부터 72시간 안의 마감이 보입니다)"
    )


if __name__ == "__main__":
    main()
