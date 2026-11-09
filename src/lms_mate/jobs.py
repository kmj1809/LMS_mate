"""화면 버튼이 실행하는 작업 중, 여러 단계를 묶은 것 (자료 받기)과 오류 메시지 정리.

화면(gui/)과 분리해 두어서, 화면 없이도 테스트·재사용할 수 있다.
작업 중 사용자에게 보여 줄 문제는 JobError(메시지)로 알리고, 화면이 진행 기록에 적는다.
"""

import re
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from keyring.errors import KeyringError
from playwright.sync_api import sync_playwright

from lms_mate.config import STATE_FILE
from lms_mate.lms.auth import log_in_with_password
from lms_mate.lms.browser import launch_browser, open_context
from lms_mate.lms.credentials import load_credentials
from lms_mate.lms.errors import (
    BlockedError,
    BrowserNotInstalledError,
    LoginFailedError,
    SessionExpiredError,
)
from lms_mate.lms.fetcher import LmsFetcher, ProgressCallback
from lms_mate.settings import LoginMethod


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
    credentials = None
    if login_method == "auto":
        credentials = load_credentials()
        if credentials is None:
            raise JobError(
                "자동 로그인할 계정이 없습니다. 설정에서 LMS 아이디·비밀번호를 저장하세요."
            )
    elif not STATE_FILE.exists():
        raise JobError(
            "저장된 로그인 세션이 없습니다. 설정에서 '브라우저에서 로그인'을 하세요."
        )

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
                    raise JobError(
                        "로그인 세션이 만료되었습니다. 설정에서 '브라우저에서 로그인'을 다시 하세요."
                    ) from None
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

    print(f"\n완료: {save_dir}")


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
