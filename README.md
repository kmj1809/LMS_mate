# KGU_Noti

경기대학교 LMS 도우미. 수강 중인 모든 과목의 강의계획서·공지사항·강의자료를 한 번에 내려받아 과목별 폴더에 정리합니다.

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

### GUI로 쓰기

프로젝트 폴더의 실행기를 더블클릭하면 바로 열립니다. (위 "처음 설정하기"는 먼저 해 두어야 합니다.)

| 운영체제 | 실행기 | 자주 쓰려면 |
|---|---|---|
| 맥 | `KGU_Noti.app` | Dock으로 끌어다 놓기 |
| 윈도우 | `KGU_Noti.bat` | 오른쪽 클릭 → 바로 가기 만들기 → 바탕화면으로 옮기기 |

- 실행기는 프로젝트 폴더 안에서 `uv run kgu-noti-gui`를 대신 실행해 줍니다. 그래서 실행기 파일 자체는 프로젝트 폴더 밖으로 옮기면 안 됩니다. (Dock·바로 가기는 괜찮음)
- 터미널에서 `uv run kgu-noti-gui`로 열어도 같습니다.
- 처음 실행할 때는 Flet 화면 프로그램을 내려받느라 조금 걸립니다.
- 맥에서 창이 안 뜨면 `~/.kgu_noti/gui.log`에 기록이 남습니다.

창 하나에서 직접 로그인, 자동 로그인 켜기·끄기, 자료 받기, 저장 폴더 열기를 할 수 있고 진행 기록이 창 안에 표시됩니다.

### 저장 구조

```
KGU_LMS/
└── <과목명>_<교수명>/
    ├── 강의계획서/
    ├── 공지사항/
    │   └── <공지번호>_<제목>_<MM-DD>/     예: 1_강의 안내_09-06
    │       ├── 본문.md
    │       └── 첨부파일들
    ├── 자료/
    │   └── <주차>/
    ├── 출석현황.md          사람이 보는 출석·영상 강의 정리
    └── data.json           프로그램이 읽는 같은 내용 (영상 링크 포함)
```

- 같은 자료가 PPT와 PDF로 둘 다 있으면 PDF만 받습니다.
- `출석현황.md`에는 주차별 출석·결석·지각과 모든 영상 강의(출석 인정 기간·영상 길이·출석 여부)가 들어갑니다. 강의 제목을 누르면 영상 페이지로 이동합니다. 출석에 반영되지 않는 영상은 출석 칸이 `-`입니다.
- 아직 출석 인정 기간이 남은 안 본 강의는 맨 위에 따로 모아 보여 주고, 받는 도중 진행 기록에도 `! 아직 안 본 강의`로 알려 줍니다.
- `data.json`은 나중에 캘린더·알림·영상 자동 보기 기능이 읽는 파일입니다. 날짜는 ISO 형식(`2026-11-08T23:59:59`), 영상 길이는 초(`length_seconds`), 출석은 `true`/`false`/`null`(출석 대상 아님)이고, 영상마다 페이지 주소(`url`)와 재생 창 주소(`viewer_url`)가 있습니다.
- 두 파일 모두 받을 때마다 최신 상태로 덮어씁니다.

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
├── gui.py              데스크톱 GUI (Flet). 로그인·수집은 cli.py와 같은 코드 사용
├── config.py           주소·경로·시간 설정
└── lms/
    ├── auth.py         직접 로그인·자동 로그인, 세션 저장
    ├── credentials.py  자동 로그인용 아이디·비밀번호 보관 (keyring)
    ├── fetcher.py      전체 수집 흐름
    ├── client.py       페이지 열기·파일 받기
    ├── collectors/     강의계획서·공지사항·강의자료 저장
    └── parsing/        브라우저 없이 테스트할 수 있는 순수 함수
```

