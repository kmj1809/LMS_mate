# KGU_Noti

경기대학교 LMS 도우미. 수강 중인 모든 과목의 강의계획서·공지사항·강의자료를 한 번에 내려받아 과목별 폴더에 정리합니다.

## 기능

- [x] 과목마다 강의계획서·공지사항(본문과 첨부파일)·강의자료(PDF·PPT) 자동 수집
- [x] 이미 받은 글·파일은 건너뛰어, 다시 실행하면 새로 올라온 것만 받음
- [x] 로그인 세션(쿠키) 저장, 원하면 아이디·비밀번호 자동 로그인
- [ ] AI로 자료 요약·정리
- [ ] 시험·과제 기한 캘린더와 알림
- [ ] 출석 안 된 동영상 강의 모아 보기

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
uv run kgu-noti fetch --course 12345    # 특정 과목만 (course/view.php?id= 뒤의 숫자, 여러 번 쓸 수 있음)
uv run kgu-noti fetch --out 다른폴더     # 저장 폴더 바꾸기 (기본: 프로젝트 안 KGU_LMS)
```

브라우저 창이 뜬 채로 진행됩니다. `--headless`로 창 없이 실행할 수 있지만, LMS가 응답하지 않는 경우가 많습니다.

### 저장 구조

```
KGU_LMS/
└── <과목명>_<교수명>/
    ├── 강의계획서/
    ├── 공지사항/
    │   └── <공지번호>_<제목>_<MM-DD>/     예: 1_강의 안내_09-06
    │       ├── 본문.md
    │       └── 첨부파일들
    └── 자료/
        └── <주차>/
```

- 공지번호는 게시판에 올라온 순서입니다. (가장 오래된 글이 1)
- 같은 자료가 PPT와 PDF로 둘 다 있으면 PDF만 받습니다. 동영상은 용량이 커서 건너뜁니다.
- `KGU_LMS` 폴더는 개인 수업 자료라 git에 올라가지 않습니다.

### 자동 로그인 (선택)

기본은 위의 직접 로그인(쿠키 저장) 방식입니다. 자동 로그인을 켜면 세션이 없거나 만료됐을 때 프로그램이 직접 로그인하고 이어서 받습니다.

```bash
uv run kgu-noti auto-login on     # 아이디·비밀번호 입력 → 실제로 로그인해 보고 성공하면 저장
uv run kgu-noti auto-login off    # 저장한 비밀번호 삭제
```

- 비밀번호는 운영체제 보관함에 암호화되어 저장됩니다. (맥: 키체인, 윈도우: 자격 증명 관리자) 프로젝트 폴더나 설정 파일에는 남지 않습니다.
- 아이디만 `~/.kgu_noti/auto_login.json`에 저장됩니다.
- 맥에서는 처음에 키체인 접근 허용 창이 뜰 수 있습니다.
- LMS 비밀번호를 바꿨다면 `auto-login on`을 다시 실행하세요.

## 문제 해결

| 증상 | 해결 |
|---|---|
| `Playwright용 브라우저가 이 PC에 설치되어 있지 않습니다` | `uv run playwright install chromium` |
| `저장된 로그인 세션이 없습니다` | `uv run kgu-noti login` (또는 `auto-login on`) |
| `로그인 세션이 만료되었습니다` | `uv run kgu-noti login` 다시 실행 (자동 로그인을 켰다면 알아서 다시 로그인) |
| `자동 로그인에 실패했습니다` | 비밀번호를 바꿨다면 `uv run kgu-noti auto-login on` 다시 실행 |
| `학교 보안 시스템이 접속을 차단했습니다` | `--headless` 없이 다시 실행 |
| `SyntaxError: multiple exception types must be parenthesized` | Python이 3.14 시험판(a, b)입니다. 아래 방법으로 정식 3.14로 바꾸세요. |

## Python 버전 맞추기

이 프로젝트는 Python 3.14를 씁니다. uv로 3.14 중 최신 정식 버전을 받으려면:

```bash
uv self update            # uv 먼저 최신으로 (uv 버전마다 아는 Python 목록이 다름)
uv python upgrade 3.14    # 3.14 최신 패치로
uv run python --version   # 확인
```

`uv self update`가 "다른 방법으로 설치됨" 오류를 내면 설치한 방법으로 업데이트하세요. (윈도우 winget: `winget upgrade astral-sh.uv`)

## 개발

```
src/kgu_noti/
├── cli.py              명령줄 (login, auto-login, fetch)
├── config.py           주소·경로·시간 설정
└── lms/
    ├── auth.py         직접 로그인·자동 로그인, 세션 저장
    ├── credentials.py  자동 로그인용 아이디·비밀번호 보관 (keyring)
    ├── fetcher.py      전체 수집 흐름
    ├── client.py       페이지 열기·파일 받기
    ├── collectors/     강의계획서·공지사항·강의자료 저장
    └── parsing/        브라우저 없이 테스트할 수 있는 순수 함수
```

작업 규칙은 [CLAUDE.md](CLAUDE.md), 목표와 정해진 결정은 [plan.md](plan.md)에 있습니다. 커밋 전에 아래를 실행합니다.

```bash
uv run ruff format . && uv run ruff check . && uv run pytest
```
