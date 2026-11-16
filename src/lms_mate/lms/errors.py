"""LMS 수집 중에 멈춰야 하는 오류."""


class SessionExpiredError(RuntimeError):
    """로그인 세션이 만료되어 로그인 페이지로 이동된 경우."""


class BlockedError(RuntimeError):
    """학교 보안 시스템이 접속을 차단한 경우."""


class BrowserNotInstalledError(RuntimeError):
    """Playwright용 Chromium이 이 PC에 아직 설치되지 않은 경우."""


class LoginFailedError(RuntimeError):
    """자동 로그인에서 아이디·비밀번호를 넣었는데도 로그인 페이지를 벗어나지 못한 경우."""


class MultiplePlaybackError(RuntimeError):
    """학교 LMS가 같은 계정의 동시 재생을 감지해 재생을 멈춘 경우."""
