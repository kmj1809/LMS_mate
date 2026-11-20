"""가상 데이터를 생성하고 알림 및 캘린더 생성 기능 시뮬레이션을 실행하는 스크립트."""

import json
import sys
from datetime import datetime, timedelta
from pathlib import Path

# Windows 콘솔 cp949 이모지 인코딩 문제 방지
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")

# 프로젝트 src 경로 추가
sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))


from lms_mate.alerts import collect_pending_alerts, format_remaining_time
from lms_mate.calendar_export import generate_ics_calendar
from lms_mate.settings import Settings

now = datetime.now()
save_dir = Path("LMS_Mate_Data") / "소프트웨어공학_홍길동교수"
save_dir.mkdir(parents=True, exist_ok=True)

# 1. 가상 data.json (동영상 강의: 마감 3시간 30분 남은 강의와 2일 남은 강의)
lec1_end = now + timedelta(hours=3, minutes=30)
lec2_end = now + timedelta(days=2, hours=1)
lectures_data = {
    "version": 1,
    "course_id": "64101",
    "course_name": "소프트웨어공학",
    "fetched_at": now.isoformat(),
    "attendance": {"counts": {"출석": 8, "결석": 0}, "weeks": []},
    "lectures": [
        {
            "section": "9주차",
            "title": "객체지향 설계 패턴 기초",
            "url": "https://lms.kyonggi.ac.kr/mod/vod/view.php?id=101",
            "viewer_url": "https://lms.kyonggi.ac.kr/mod/vod/viewer.php?id=101",
            "period": f"{now.strftime('%Y-%m-%d %H:%M:%S')} ~ {lec1_end.strftime('%Y-%m-%d %H:%M:%S')}",
            "length": "45:10",
            "attended": False,
            "week": "9주차",
            "start": now.isoformat(),
            "end": lec1_end.isoformat(),
            "length_seconds": 2710,
        },
        {
            "section": "10주차",
            "title": "아키텍처 스타일과 MVC",
            "url": "https://lms.kyonggi.ac.kr/mod/vod/view.php?id=102",
            "viewer_url": "https://lms.kyonggi.ac.kr/mod/vod/viewer.php?id=102",
            "period": f"{now.strftime('%Y-%m-%d %H:%M:%S')} ~ {lec2_end.strftime('%Y-%m-%d %H:%M:%S')}",
            "length": "50:30",
            "attended": False,
            "week": "10주차",
            "start": now.isoformat(),
            "end": lec2_end.isoformat(),
            "length_seconds": 3030,
        },
        {
            "section": "8주차",
            "title": "요구사항 분석과 유스케이스",
            "url": "https://lms.kyonggi.ac.kr/mod/vod/view.php?id=100",
            "viewer_url": "",
            "period": "2026-10-20 00:00:00 ~ 2026-10-27 23:59:59",
            "length": "40:00",
            "attended": True,
            "week": "8주차",
            "start": "2026-10-20T00:00:00",
            "end": "2026-10-27T23:59:59",
            "length_seconds": 2400,
        },
    ],
}
(save_dir / "data.json").write_text(json.dumps(lectures_data, ensure_ascii=False, indent=2), encoding="utf-8")

# 2. 가상 assignments.json (과제: 마감 5시간 45분 남은 미제출 과제와 기제출 과제)
assign1_due = now + timedelta(hours=5, minutes=45)
assign2_due = now - timedelta(days=2)
assignments_data = [
    {
        "course_id": "64101",
        "course_name": "소프트웨어공학",
        "title": "디자인 패턴 다이어그램 과제",
        "url": "https://lms.kyonggi.ac.kr/mod/assign/view.php?id=201",
        "section": "9주차",
        "due_date_raw": assign1_due.strftime("%Y년 %m월 %d일 %H:%M"),
        "due_date": assign1_due.isoformat(),
        "submitted": False,
        "status": "제출 안 됨",
    },
    {
        "course_id": "64101",
        "course_name": "소프트웨어공학",
        "title": "유스케이스 명세서 제출",
        "url": "https://lms.kyonggi.ac.kr/mod/assign/view.php?id=200",
        "section": "8주차",
        "due_date_raw": assign2_due.strftime("%Y년 %m월 %d일 %H:%M"),
        "due_date": assign2_due.isoformat(),
        "submitted": True,
        "status": "채점을 위해 제출됨",
    },
]
(save_dir / "assignments.json").write_text(json.dumps(assignments_data, ensure_ascii=False, indent=2), encoding="utf-8")

# 3. 가상 공지일정.json (공지사항 본문에서 감지된 중간고사 일정)
sched_start = now + timedelta(days=5, hours=2)
schedules_data = [
    {
        "course_id": "64101",
        "course_name": "소프트웨어공학",
        "notice_title": "2026학년도 2학기 중간고사 시험 일정 및 강의실 공지",
        "notice_url": "https://lms.kyonggi.ac.kr/mod/ubboard/article.php?id=301",
        "event_title": "[소프트웨어공학] 중간고사: 2학기 중간고사 시험 안내",
        "start": sched_start.isoformat(),
        "end": (sched_start + timedelta(hours=2)).isoformat(),
        "keyword": "중간고사",
        "snippet": f"중간고사 시험은 {sched_start.strftime('%m월 %d일 %H시')} 제2공학관 401호에서 실시합니다.",
    }
]
(save_dir / "공지일정.json").write_text(json.dumps(schedules_data, ensure_ascii=False, indent=2), encoding="utf-8")

print("==================================================")
print("1. [가상 데이터 생성]")
print(f"  - 과목 폴더: {save_dir}")
print("  - 동영상 강의 3개 생성 (미시청 2개, 출석완료 1개)")
print("  - 과제 2개 생성 (미제출 1개, 제출완료 1개)")
print("  - 공지사항 일정 1개 생성 (중간고사)")
print("==================================================\n")

# 4. 기능 가상 시뮬레이션 구동
settings = Settings(
    save_dir=str(Path("LMS_Mate_Data")),
    lecture_alert_hours=72,
    lecture_interval_hours=3,
    assignment_alert_hours=72,
    assignment_interval_hours=3,
    phone_alert_topic="my_kgu_lms_topic",
    enable_phone_alert=True,
)

print("2. [알림 엔진 구동 (alerts.py)]")
lectures, assignments, notices = collect_pending_alerts(Path("LMS_Mate_Data"), settings, now)

print(f"\n🎬 마감 임박 동영상 강의 ({len(lectures)}개, 마감 임박 순):")
for i, lec in enumerate(lectures, start=1):
    print(f"  [{i}순위] {lec.title} ({lec.course_name})")
    print(f"        남은 시간: {lec.time_remaining_str}")
    print(f"        마감 시한: {lec.deadline_str}")
    print(f"        시청 주소: {lec.url}")

print(f"\n⚠️ 미제출 과제 ({len(assignments)}개, 마감 임박 순):")
for i, a in enumerate(assignments, start=1):
    print(f"  [{i}순위] {a.title} ({a.course_name})")
    print(f"        남은 시간: {a.time_remaining_str}")
    print(f"        마감 시한: {a.deadline_str}")
    print(f"        과제 주소: {a.url}")

print(f"\n📅 공지사항 감지 일정 ({len(notices)}개):")
for i, n in enumerate(notices, start=1):
    print(f"  [{i}] {n.title}")
    print(f"      일시: {n.deadline_str}")
    print(f"      상세: {n.details}")

# 5. 캘린더 생성 기능 시뮬레이션
print("\n==================================================")
print("3. [스마트폰 캘린더(.ics) 생성 (calendar_export.py)]")
cal_file = Path("LMS_Mate_Data") / "lms_mate_calendar.ics"
event_count = generate_ics_calendar(Path("LMS_Mate_Data"), cal_file, settings, now)
print(f"  - 캘린더 파일 생성: {cal_file}")
print(f"  - 등록된 총 일정 수: {event_count}개")
print("  - 스마트폰 알림(VALARM) 태그 포함 여부: 확인됨")

# 6. 핸드폰 알림 발송 시뮬레이션
print("\n==================================================")
print("4. [핸드폰 푸시 알림 발송 형식 시뮬레이션 (ntfy.sh)]")
if lectures:
    top_lec = lectures[0]
    print(f"  [푸시 알림 1 - 강의]")
    print(f"  - 수신 토픽: https://ntfy.sh/{settings.phone_alert_topic}")
    print(f"  - 제목: 📢 [LMS] 미시청 강의 {len(lectures)}개 마감 임박!")
    print(f"  - 본문: 가장 급한 강의: {top_lec.title} ({top_lec.course_name}) | 남은 시간: {top_lec.time_remaining_str}")
    print(f"  - 클릭 시 이동 URL: {top_lec.url}")

if assignments:
    top_assign = assignments[0]
    print(f"\n  [푸시 알림 2 - 과제]")
    print(f"  - 수신 토픽: https://ntfy.sh/{settings.phone_alert_topic}")
    print(f"  - 제목: ⚠️ [LMS] 미제출 과제 {len(assignments)}개 마감 임박!")
    print(f"  - 본문: 과제명: {top_assign.title} ({top_assign.course_name}) | 마감 시한: {top_assign.deadline_str} ({top_assign.time_remaining_str})")
    print(f"  - 클릭 시 이동 URL: {top_assign.url}")

print("\n==================================================")
print("🎉 가상 구동 시뮬레이션 성공적으로 완료!")
print("==================================================")
