# KGU_Noti
ouo


## 처음 설정하기

[uv](https://docs.astral.sh/uv/)가 설치되어 있어야 합니다. 맥과 윈도우 모두 같은 순서입니다.

```bash
uv sync                               # 1. Python 패키지 설치
uv run playwright install chromium    # 2. 자동화용 브라우저 설치 (PC마다 한 번)
uv run kgu-noti login                 # 3. 열린 브라우저에서 LMS 로그인 후 터미널에서 Enter
```

- 2번은 `uv sync`로 설치되지 않습니다. PC마다 따로 해야 하고, Playwright 버전이 바뀌면 다시 해야 합니다.
- 3번에서 저장되는 로그인 세션(쿠키)은 `~/.kgu_noti/state.json`(윈도우: `C:\Users\<사용자명>\.kgu_noti\state.json`)에 있습니다. 비밀번호처럼 다루고 다른 사람에게 보내지 마세요.

## 사용법

```bash
uv run kgu-noti fetch                   # 메인 화면의 모든 과목 자료 받기
uv run kgu-noti fetch --course 12345    # 특정 과목만 (course/view.php?id= 뒤의 숫자)
```

### 자동 로그인 (선택)

기본은 위의 직접 로그인(쿠키 저장) 방식입니다. 자동 로그인을 켜면 세션이 없거나 만료됐을 때 프로그램이 직접 로그인합니다.

```bash
uv run kgu-noti auto-login on     # 아이디·비밀번호 입력 → 실제로 로그인해 보고 성공하면 저장
uv run kgu-noti auto-login off    # 저장한 비밀번호 삭제
```

- 비밀번호는 운영체제 보관함에 암호화되어 저장됩니다. (맥: 키체인, 윈도우: 자격 증명 관리자) 프로젝트 폴더나 설정 파일에는 남지 않습니다.
- 아이디만 `~/.kgu_noti/auto_login.json`에 저장됩니다.
- LMS 비밀번호를 바꿨다면 `auto-login on`을 다시 실행하세요.

받은 자료는 프로젝트 안 `KGU_LMS/<과목명>_<교수명>/`에 저장됩니다. 이 폴더는 git에 올라가지 않습니다.

## 문제 해결

| 증상 | 해결 |
|---|---|
| `Playwright용 브라우저가 이 PC에 설치되어 있지 않습니다` | `uv run playwright install chromium` |
| `로그인 세션이 만료되었습니다` | `uv run kgu-noti login` 다시 실행 (자동 로그인을 켰다면 알아서 다시 로그인) |
| `자동 로그인에 실패했습니다` | 비밀번호를 바꿨다면 `uv run kgu-noti auto-login on` 다시 실행 |
| `SyntaxError: multiple exception types must be parenthesized` | Python이 3.14 시험판(a, b)입니다. 아래 방법으로 정식 3.14로 바꾸세요. |

## Python 버전 맞추기

이 프로젝트는 Python 3.14를 씁니다. uv로 3.14 중 최신 정식 버전을 받으려면:

```bash
uv self update            # uv 먼저 최신으로 (uv 버전마다 아는 Python 목록이 다름)
uv python upgrade 3.14    # 3.14 최신 패치로
uv run python --version   # 확인
```

`uv self update`가 "다른 방법으로 설치됨" 오류를 내면 설치한 방법으로 업데이트하세요. (윈도우 winget: `winget upgrade astral-sh.uv`)
