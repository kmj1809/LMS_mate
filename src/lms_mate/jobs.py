"""화면 버튼이 실행하는 작업 중, 여러 단계를 묶은 것 (자료 받기, 강의 보기, 알림 새로고침)과
오류 메시지 정리.

화면(gui/)과 분리해 두어서, 화면 없이도 테스트·재사용할 수 있다.
작업 중 사용자에게 보여 줄 문제는 JobError(메시지)로 알리고, 화면이 진행 기록에 적는다.
"""

import json
import re
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import datetime
from functools import partial
from pathlib import Path

from keyring.errors import KeyringError
from playwright.sync_api import BrowserContext, sync_playwright
from playwright.sync_api import Error as PlaywrightError

from lms_mate.alerts import (
    collect_pending_alerts,
    dispatch_phone_notifications,
    sync_phone_reminders,
)
from lms_mate.beta_notify import dispatch_beta_notifications
from lms_mate.calendar_export import generate_ics_calendar
from lms_mate.config import CALENDAR_FILENAME, STATE_FILE, WATCH_BROWSER_ARGS
from lms_mate.lms.auth import log_in_with_password
from lms_mate.lms.browser import launch_browser, open_context
from lms_mate.lms.collectors.assignments import (
    ASSIGNMENTS_DATA_FILENAME,
    fetch_and_save_assignments,
)
from lms_mate.lms.collectors.attendance import DATA_FILENAME
from lms_mate.lms.collectors.notices import rebuild_all_notice_schedules
from lms_mate.lms.credentials import Credentials, load_credentials
from lms_mate.lms.errors import (
    BlockedError,
    BrowserNotInstalledError,
    LoginFailedError,
    MultiplePlaybackError,
    SessionExpiredError,
)
from lms_mate.lms.fetcher import LmsFetcher, ProgressCallback
from lms_mate.lms.watcher import LectureWatcher, ShouldStop, format_clock
from lms_mate.saved_courses import PendingLecture, list_unwatched_lectures
from lms_mate.settings import LoginMethod, load_settings


class JobError(Exception):
    """작업을 멈추고 사용자에게 보여 줄 메시지. (무엇을 하면 되는지까지 담는다)"""


def parse_course_ids(text: str) -> list[str] | None:
    """'과목 번호' 칸의 글자에서 과목 id를 꺼낸다. 비어 있으면 None(전체 과목).

    숫자만 적어도 되고, 과목 주소(course/view.php?id=12345)를 붙여 넣어도 된다.
    여러 개는 쉼표·띄어쓰기·줄바꿈으로 구분한다.
    예: '62412, https://lms.kyonggi.ac.kr/course/view.php?id=64123' -> ['62412', '64123']
    """
    ids: list[str] = []
    for item in re.split(r"[\s,]+", text.strip()):
        if not item:
            continue
        from_url = re.search(r"[?&]id=(\d+)", item)
        if from_url:
            ids.append(from_url.group(1))
        elif item.isdigit():
            ids.append(item)
        else:
            raise JobError(
                f"과목 번호를 알아볼 수 없습니다: {item}\n"
                "숫자(course/view.php?id= 뒤의 숫자)나 과목 주소를 적어 주세요."
            )
    return ids or None


def fetch(
    course_ids: list[str] | None,
    save_dir: Path,
    login_method: LoginMethod,
    on_progress: ProgressCallback | None = None,
) -> None:
    """자료를 받는다. course_ids가 None이면 전체 과목. on_progress로 진행 비율을 알린다.

    - 자동 로그인: 저장된 세션(쿠키)이 있으면 쓰고, 없거나 만료되면 저장한 계정으로 로그인한다.
    - 직접 로그인: 저장된 세션만 쓴다. 없거나 만료되면 설정에서 다시 로그인하라고 알린다.
    """
    credentials = _login_credentials(login_method)

    with sync_playwright() as playwright:
        browser = launch_browser(playwright)
        context = open_context(
            browser, storage_state=STATE_FILE if STATE_FILE.exists() else None
        )
        try:
            if not STATE_FILE.exists() and credentials is not None:
                print("저장된 세션이 없어 자동 로그인합니다.")
                log_in_with_password(context, credentials)
            try:
                LmsFetcher(context, save_dir, on_progress).fetch_all(course_ids)
            except SessionExpiredError:
                if credentials is None:
                    raise JobError(_SESSION_EXPIRED_MESSAGE) from None
                # 다시 로그인한 뒤 처음부터 돈다. 이미 받은 파일·글은 건너뛰므로 이어받기와 같다.
                print("\n로그인 세션이 만료되어 자동 로그인 후 이어서 받습니다.")
                log_in_with_password(context, credentials)
                LmsFetcher(context, save_dir, on_progress).fetch_all(course_ids)
        except LoginFailedError as error:
            raise JobError(
                f"{error}\n비밀번호를 바꿨다면 설정에서 계정을 다시 저장하세요."
            ) from None
        except BlockedError as error:
            raise JobError(f"{error}\n잠시 뒤에 다시 시도해 보세요.") from None
        finally:
            browser.close()

    # 받아 둔 공지 전체에서 공지 일정을 다시 만든다. (캘린더·알림이 이 파일을 읽는다)
    schedule_count = rebuild_all_notice_schedules(save_dir)
    print(f"\n공지에서 찾은 일정: {schedule_count}개")

    settings = load_settings()
    if settings.auto_calendar_export:
        cal_file = save_dir / CALENDAR_FILENAME
        cal_count = generate_ics_calendar(save_dir, cal_file, settings)
        print(f"\n캘린더 생성 완료 ({cal_count}개 일정): {cal_file}")

    # 마감 임박 강의 및 미제출 과제 점검
    lectures, assignments, _ = collect_pending_alerts(save_dir, settings)
    if lectures or assignments:
        print("\n" + "=" * 50)
        print("[마감 임박 알림]")
        for lec in lectures[:5]:
            print(
                f"  - 강의: {lec.title} ({lec.course_name}) -> "
                f"{lec.deadline_str} 마감 ({lec.time_remaining_str})"
            )
        for assign in assignments[:5]:
            print(
                f"  - 과제: {assign.title} ({assign.course_name}) -> "
                f"{assign.deadline_str} 마감 ({assign.time_remaining_str})"
            )
        print("=" * 50)

    # 핸드폰 알림 전송 (시간 공백 확인 후 발송)
    if settings.enable_phone_alert and settings.phone_alert_topic:
        _, msg = dispatch_phone_notifications(save_dir, settings)
        print(f"핸드폰 알림: {msg}")
    # 마감 전 알림을 ntfy.sh에 미리 예약 (PC가 꺼져 있어도 울림). 꺼져 있으면 예약 취소
    print(sync_phone_reminders(save_dir, settings))

    # Beta 알림 채널(iMessage / Windows 휴대폰 연결 / Discord) 발송
    if settings.enable_beta_features and (lectures or assignments):
        summary_lines = [
            f"• [강의] {lec.course_name} - {lec.title} ({lec.time_remaining_str})"
            for lec in lectures[:3]
        ] + [
            f"• [과제] {a.course_name} - {a.title} ({a.time_remaining_str})"
            for a in assignments[:3]
        ]
        for res in dispatch_beta_notifications(
            "[LMS Mate] 마감 임박 알림",
            "\n".join(summary_lines),
            settings,
        ):
            print(f"Beta 알림: {res}")

    print(f"\n완료: {save_dir}")


_SESSION_EXPIRED_MESSAGE = (
    "로그인 세션이 만료되었습니다. 설정에서 '브라우저에서 로그인'을 다시 하세요."
)


def _login_credentials(login_method: LoginMethod) -> Credentials | None:
    """작업에 쓸 로그인 정보를 준비한다. 자동 로그인이면 계정, 직접 로그인이면 None.

    로그인할 방법이 없으면(계정·세션이 없음) 무엇을 하면 되는지 JobError로 알린다.
    """
    if login_method == "auto":
        credentials = load_credentials()
        if credentials is None:
            raise JobError(
                "자동 로그인할 계정이 없습니다. 설정에서 LMS 아이디·비밀번호를 저장하세요."
            )
        return credentials
    if not STATE_FILE.exists():
        raise JobError(
            "저장된 로그인 세션이 없습니다. 설정에서 '브라우저에서 로그인'을 하세요."
        )
    return None


def watch(
    lectures: list[PendingLecture],
    save_dir: Path,
    login_method: LoginMethod,
    should_stop: ShouldStop,
    on_progress: ProgressCallback | None = None,
    on_watched: Callable[[PendingLecture], None] | None = None,
) -> None:
    """영상 강의를 차례로 하나씩 1배속으로 끝까지 재생한다. (강의 보기)

    - 학교 LMS가 같은 계정의 동시 재생을 막아서, 한 번에 한 영상만 재생한다.
    - should_stop()이 True가 되면(중지 버튼) 지금 영상을 멈추고 끝낸다.
    - 끝까지 본 영상은 on_watched로 바로 알린다. (화면 목록에서 빼도록)
    - 다 끝나면(중지해도) 본 영상이 있는 과목만 출석 현황을 다시 받아, 출석이 인정됐는지 알린다.
    """
    if not lectures:
        raise JobError("볼 영상이 없습니다. 먼저 '자료 받기'로 출석 현황을 받으세요.")
    credentials = _login_credentials(login_method)

    def report(
        index: int, lecture: PendingLecture, position: float, duration: float
    ) -> None:
        if on_progress is None:
            return
        part = position / duration if duration > 0 else 0.0
        on_progress(
            (index + part) / len(lectures),
            f"영상 {index + 1}/{len(lectures)} · {lecture.title} "
            f"{format_clock(position)} / {format_clock(duration)}",
        )

    watched: list[PendingLecture] = []
    with sync_playwright() as playwright:
        browser = launch_browser(playwright, WATCH_BROWSER_ARGS)
        context = open_context(
            browser, storage_state=STATE_FILE if STATE_FILE.exists() else None
        )
        try:
            if not STATE_FILE.exists() and credentials is not None:
                print("저장된 세션이 없어 자동 로그인합니다.")
                log_in_with_password(context, credentials)

            for index, lecture in enumerate(lectures):
                if should_stop():
                    break
                deadline = "출석 기간 지남" if lecture.expired else "마감"
                print(
                    f"\n[{index + 1}/{len(lectures)}] {lecture.course_name} · "
                    f"{lecture.week} {lecture.title} "
                    f"({deadline} {lecture.end:%m-%d %H:%M})"
                )

                # 재생 위치가 바뀔 때마다 진행 막대를 채운다. (report의 앞 두 칸을 이 영상으로 고정)
                on_tick = partial(report, index, lecture)

                watcher = LectureWatcher(context, lecture)
                try:
                    finished = watcher.watch(should_stop, on_tick)
                except SessionExpiredError:
                    if credentials is None:
                        raise JobError(_SESSION_EXPIRED_MESSAGE) from None
                    print(
                        "  로그인 세션이 만료되어 자동 로그인 후 이 영상을 다시 엽니다."
                    )
                    log_in_with_password(context, credentials)
                    finished = watcher.watch(should_stop, on_tick)

                if finished:
                    watched.append(lecture)
                    print("  끝까지 재생했습니다.")
                    if on_watched is not None:
                        on_watched(lecture)

            if watched:
                _check_attendance(context, save_dir, watched)
        except MultiplePlaybackError:
            raise JobError(
                "학교 LMS가 동시 재생을 감지해 재생을 멈췄습니다.\n"
                "다른 기기·브라우저에서 영상을 보고 있다면 닫고 다시 시작하세요."
            ) from None
        except LoginFailedError as error:
            raise JobError(
                f"{error}\n비밀번호를 바꿨다면 설정에서 계정을 다시 저장하세요."
            ) from None
        finally:
            browser.close()

    if should_stop():
        print(f"\n중지했습니다. 끝까지 본 영상 {len(watched)}개")
    else:
        print(f"\n영상 {len(lectures)}개 중 {len(watched)}개를 끝까지 재생했습니다.")


def _check_attendance(
    context: BrowserContext, save_dir: Path, watched: list[PendingLecture]
) -> None:
    """본 영상의 출석 인정 여부를 알린다.

    기간 안 영상이 있는 과목만 출석 현황을 다시 받는다. 기간이 지난 영상은 봐도 출석에
    반영되지 않으므로 출석을 확인하지 않고 몇 개를 봤는지만 알린다.
    """
    in_period = [lecture for lecture in watched if not lecture.expired]
    expired_count = len(watched) - len(in_period)
    if expired_count:
        print(
            f"\n출석 인정 기간이 지난 영상 {expired_count}개를 봤습니다. "
            "(기간이 지나 출석에는 반영되지 않습니다)"
        )
    if not in_period:
        return

    print("\n본 영상의 출석 현황을 다시 받습니다.")
    fetcher = LmsFetcher(context, save_dir)
    courses = {lecture.course_name: lecture for lecture in in_period}
    for course_name, lecture in courses.items():
        if not lecture.course_id:
            print(
                f"  ! {course_name}: 과목 번호를 몰라 건너뜁니다. ('자료 받기'를 해 주세요)"
            )
            continue
        print(f"[{course_name}]")
        try:
            fetcher.refresh_attendance(
                lecture.course_id, save_dir / course_name, lecture.course_labels
            )
        except (PlaywrightError, SessionExpiredError) as error:
            print(f"  ! 출석 현황을 받지 못했습니다: {error}")

    still_open = {
        lecture.viewer_url
        for lecture in list_unwatched_lectures(save_dir, datetime.now())
    }
    not_counted = [lecture for lecture in in_period if lecture.viewer_url in still_open]
    print(
        f"출석 인정: 기간 안 영상 {len(in_period)}개 중 "
        f"{len(in_period) - len(not_counted)}개"
    )
    for lecture in not_counted:
        print(f"  ! 아직 출석 X: {lecture.course_name} · {lecture.title}")
    if not_counted:
        print(
            "  (학교 서버 반영이 늦을 수 있습니다. 잠시 뒤 '자료 받기'로 다시 확인해 보세요)"
        )


def recheck_alerts(
    save_dir: Path,
    login_method: LoginMethod,
    on_progress: ProgressCallback | None = None,
) -> None:
    """알림·캘린더 탭에 보이는 강의·과제가 있는 과목만 LMS에서 다시 확인한다. (새로고침)

    - 과제가 보이는 과목: 과제 목록(제출 여부)을 다시 받는다.
    - 강의가 보이는 과목: 출석 현황을 다시 받는다.
    - 공지 일정은 공지 글이 바뀌지 않으므로 다시 받지 않는다.
    끝나면 캘린더(.ics)를 다시 만들고, 목록에서 빠진 항목(제출·출석 확인됨)을 알린다.
    """
    settings = load_settings()
    lectures, assignments, _ = collect_pending_alerts(save_dir, settings)
    lecture_courses = {item.course_name for item in lectures}
    assignment_courses = {item.course_name for item in assignments}
    course_names = sorted(lecture_courses | assignment_courses)

    if not course_names:
        print("다시 확인할 강의·과제가 없습니다.")
    else:
        credentials = _login_credentials(login_method)
        print(f"보이는 강의·과제가 있는 과목 {len(course_names)}개를 다시 확인합니다.")
        with sync_playwright() as playwright:
            browser = launch_browser(playwright)
            context = open_context(
                browser, storage_state=STATE_FILE if STATE_FILE.exists() else None
            )
            try:
                if not STATE_FILE.exists() and credentials is not None:
                    print("저장된 세션이 없어 자동 로그인합니다.")
                    log_in_with_password(context, credentials)
                fetcher = LmsFetcher(context, save_dir)
                for index, course_name in enumerate(course_names):
                    if on_progress is not None:
                        on_progress(
                            index / len(course_names),
                            f"과목 {index + 1}/{len(course_names)} {course_name}",
                        )
                    print(f"[{course_name}]")
                    recheck = partial(
                        _recheck_course,
                        fetcher,
                        save_dir / course_name,
                        course_name in lecture_courses,
                        course_name in assignment_courses,
                    )
                    try:
                        recheck()
                    except SessionExpiredError:
                        if credentials is None:
                            raise JobError(_SESSION_EXPIRED_MESSAGE) from None
                        print(
                            "  로그인 세션이 만료되어 자동 로그인 후 다시 확인합니다."
                        )
                        log_in_with_password(context, credentials)
                        recheck()
                    except PlaywrightError as error:
                        print(f"  ! 다시 확인하지 못했습니다: {error}")
            except LoginFailedError as error:
                raise JobError(
                    f"{error}\n비밀번호를 바꿨다면 설정에서 계정을 다시 저장하세요."
                ) from None
            except BlockedError as error:
                raise JobError(f"{error}\n잠시 뒤에 다시 시도해 보세요.") from None
            finally:
                browser.close()

    if settings.auto_calendar_export:
        generate_ics_calendar(save_dir, save_dir / CALENDAR_FILENAME, settings)

    # 제출·출석이 확인된 항목의 예약 알림은 취소된다.
    print(sync_phone_reminders(save_dir, settings))

    # 다시 받은 뒤 목록에서 빠진 항목 = 이번에 제출·출석이 확인된 것
    new_lectures, new_assignments, _ = collect_pending_alerts(save_dir, settings)
    still_shown = {
        (item.course_name, item.title) for item in new_lectures + new_assignments
    }
    done = [
        item
        for item in lectures + assignments
        if (item.course_name, item.title) not in still_shown
    ]
    if done:
        print(f"\n목록에서 빠진 항목 {len(done)}개 (제출·출석 확인됨)")
        for item in done:
            kind = "과제" if item.item_type == "assignment" else "강의"
            print(f"  - {kind}: [{item.course_name}] {item.title}")
    elif course_names:
        print(
            "\n바뀐 항목이 없습니다. (학교 서버 반영이 늦을 수 있으니 잠시 뒤 다시 눌러 보세요)"
        )


def _recheck_course(
    fetcher: LmsFetcher,
    course_dir: Path,
    check_lectures: bool,
    check_assignments: bool,
) -> None:
    """과목 하나의 출석 현황·과제 목록 중 필요한 것만 다시 받는다."""
    course_id, course_labels = _saved_course_info(course_dir)
    if not course_id:
        print("  ! 과목 번호를 몰라 건너뜁니다. ('자료 받기'를 해 주세요)")
        return
    if check_lectures:
        fetcher.refresh_attendance(course_id, course_dir, course_labels)
    if check_assignments:
        fetch_and_save_assignments(
            fetcher.client, course_id, _saved_lms_course_name(course_dir), course_dir
        )


def _saved_lms_course_name(course_dir: Path) -> str:
    """자료 받기가 과제 목록에 적어 둔 LMS 과목 이름. 없으면 폴더 이름.

    새로고침도 자료 받기와 같은 이름을 저장하려고 쓴다. (예: 'C프로그래밍 (DD801_1141)')
    """
    try:
        assignments = json.loads(
            (course_dir / ASSIGNMENTS_DATA_FILENAME).read_text(encoding="utf-8")
        )
        return str(assignments[0]["course_name"])
    except OSError, ValueError, LookupError:
        return course_dir.name


def _saved_course_info(course_dir: Path) -> tuple[str, list[str]]:
    """받아 둔 과목 폴더에서 과목 번호와 과목 종류 라벨을 읽는다. 모르면 ('', [])."""
    for filename in (DATA_FILENAME, ASSIGNMENTS_DATA_FILENAME):
        try:
            data = json.loads((course_dir / filename).read_text(encoding="utf-8"))
        except OSError, ValueError:
            continue
        # assignments.json은 과제 목록이라, 첫 과제에 적힌 과목 번호를 쓴다.
        if isinstance(data, list):
            data = data[0] if data else {}
        course_id = str(data.get("course_id") or "")
        if course_id:
            labels = [str(label) for label in data.get("course_labels") or []]
            return course_id, labels
    return "", []


@contextmanager
def friendly_errors() -> Iterator[None]:
    """설치·환경 문제로 난 오류를 사용자가 할 일을 알려 주는 JobError로 바꾼다."""
    try:
        yield
    except LoginFailedError as error:
        raise JobError(str(error)) from None
    except KeyringError as error:
        raise JobError(
            f"운영체제 비밀번호 보관함을 쓸 수 없습니다: {error}\n"
            "직접 로그인을 사용해 주세요."
        ) from None
    except BrowserNotInstalledError:
        raise JobError(
            "Playwright용 브라우저가 이 PC에 설치되어 있지 않습니다.\n"
            "터미널에서 `uv run playwright install chromium`을 실행한 뒤 다시 시도하세요."
        ) from None
