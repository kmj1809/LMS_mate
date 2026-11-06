### 2026-11-05 04:40
- 요청: 경기대 LMS에서 강의계획서·공지사항·PDF(PPT) 자료를 자동으로 내려받는 기능
- 변경: feat/lms-fetcher 브랜치 생성. playwright 의존성과 ruff·pytest 개발 의존성 추가. src/kgu_noti/{config,parsing,auth,fetcher}.py 신규 작성, __init__.py에 `login`·`fetch` 명령 추가, tests/test_parsing.py 작성. plan.md 설계 결정 2건 추가
- 확인: ruff format·check 통과, pytest 11개 통과, 가짜 Moodle HTML로 브라우저 스크립트 동작 확인. 실제 LMS 로그인·다운로드는 계정이 없어 실행하지 못함

### 2026-11-05 05:10
- 요청: __init__.py를 가볍게 하고 기능을 다른 파일로 분리, `kgu-noti login` 타임아웃 해결
- 변경: 명령줄 코드를 src/kgu_noti/cli.py로 옮기고 __init__.py는 설명만 남김(pyproject 진입점 kgu_noti.cli:main). browser.py 신규(공통 실행 설정, 시스템 프록시 무시). config.py에 PAGE_TIMEOUT_MS(60초)·BYPASS_SYSTEM_PROXY 추가. auth.py는 첫 페이지가 시간 초과돼도 창을 닫지 않음. plan.md 설계 결정 1건 추가
- 확인: ruff·pytest 11개 통과, `kgu-noti --help` 동작. 프록시를 끄면 LMS 로그인 페이지 응답 확인(4번 중 2번 성공). 나머지는 서버가 HTML에 응답하지 않아 시간 초과, 원인 미확정

### 2026-11-05 05:40
- 요청: 로그인 성공 후 실제 수집 테스트
- 변경: fetcher.py는 과목 본문(#region-main 주차 영역) 안의 링크만 사용(왼쪽 메뉴의 학교 전체 게시판 제외), 과목명을 .coursename h1에서 읽음, 강의계획서는 networkidle까지 대기, 동영상 첨부 건너뜀, 파일 요청 제한시간 180초. browser.py에 open_context 추가(ko-KR·서울 시간대·제한시간). cli.py는 창 띄우기를 기본으로 하고 `--show` 대신 `--headless` 옵션 제공. login의 첫 페이지 대기를 domcontentloaded로 변경. plan.md 설계 결정 1건 추가
- 확인: ruff·pytest 11개 통과. 실제 LMS에서 `fetch --course <과목 id>` 성공(18초, 공지 5개, 첨부 6개, 강의계획서 텍스트 정상, PDF 155쪽·12쪽 정상). 강의자료(ubfile) 다운로드는 이 과목에 자료가 없어 아직 확인 못 함. 창 없는 실행은 이번 수정 후 다시 시험하지 않음

### 2026-11-05 06:00
- 요청: PPT·PDF가 같이 있으면 PDF만 받기, 잘못 받은 폴더 삭제, 저장 위치 안내
- 변경: parsing.py에 PageLink 이동·file_type 추가, strip_format_suffix·prefer_pdf 추가. fetcher.py는 자료 아이콘으로 파일 종류를 읽고, 시작할 때 `/?lang=ko`로 LMS 언어를 한국어로 전환. 테스트 3개 추가. plan.md 기능 1 체크, 설계 결정 1건 추가. 사용자 허락을 받고 ~/KGU_LMS의 잘못 받은 폴더 2개(262MB) 삭제
- 확인: ruff·pytest 14개 통과. 실제 LMS에서 테스트 과목 2개 수집 성공(40초, 과목명 한국어, PDF 7개+PPT 1개, PPT 7개 건너뜀). 재실행 때 새로 받는 파일 없음 확인. 창 없는 실행은 이번에도 시험하지 않음

### 2026-11-05 06:20
- 요청: 저장 폴더를 프로젝트 안으로 옮기고 git에서 제외, 과목 폴더명을 <과목명>_<교수명>으로, 커밋·푸시
- 변경: config.py 기본 저장 폴더를 <프로젝트>/KGU_LMS로 변경, .gitignore에 /KGU_LMS/ 추가. parsing.py에 course_folder_name 추가(과목 코드 제거 + 교수명). fetcher.py는 메인 화면 과목 카드(.prof)에서 교수명을 읽음. 테스트 1개 추가. 기존 ~/KGU_LMS 자료를 새 이름으로 프로젝트 안으로 옮기고 빈 옛 폴더 삭제. plan.md 설계 결정 1건 추가
- 확인: ruff·pytest 15개 통과, git check-ignore로 KGU_LMS 제외 확인. 실제 LMS 재실행에서 새 폴더명(<과목명>_<교수명> 형식) 사용, 다시 받는 파일 없음 확인

### 2026-11-05 06:50
- 요청: CLAUDE.md 커밋, 쿠키 저장 위치 안내, 강의계획서를 PDF로 저장하는 방법 찾기(뷰어 저장 버튼 → 안 되면 kutis 직접 접속)
- 변경: fetcher.py 강의계획서 저장을 뷰어 '저장 → PDF' 버튼 클릭 + 다운로드 방식으로 변경(실패 시 HTML), 예전 HTML은 PDF로 대체, LmsFetcher의 headless 인자 제거. cli.py 도움말 수정. plan.md 설계 결정 1건 추가. kutis 직접 접속은 첫 방법이 성공해 시도하지 않음
- 확인: ruff·pytest 15개 통과. 실제 실행에서 두 과목 강의계획서 PDF 저장 성공(5쪽·3쪽, 첫 페이지 이미지로 내용 확인), 기존 HTML 삭제 확인

### 2026-11-05 07:20
- 요청: 테스트에서 실제 LMS 링크 빼기, 커진 모듈을 폴더별로 나누기
- 변경: src/kgu_noti/lms/ 패키지로 재구성(browser·auth·errors·client·scripts·fetcher, collectors/{syllabus,notices,materials}, parsing/{links,names,materials}). git mv로 기존 파일 이력 유지. config.py에 SYLLABUS_HOST 추가, 정규식이 config 주소를 사용. 테스트를 tests/lms/parsing/{test_links,test_names,test_materials}.py로 나누고 실제 과목·글 번호·교수명·파일명을 예시 값으로 교체. 코드 주석의 실제 과목 예시도 교체. plan.md 설계 결정 1건 추가
- 확인: ruff·pytest 15개 통과, src·tests에서 실제 값 검색 결과 없음. 실제 LMS에서 임시 폴더로 한 과목 전체를 새로 받아 재구성 전과 같은 파일 20개 확인

### 2026-11-05 07:40
- 요청: 구조 정리분을 커밋하며 버전 0.2.0으로 올리기, 이미 푸시된 기록의 개인정보 지우기
- 변경: 사용자 요청으로 위 기록 3곳의 실제 과목 id·교수명을 일반 표현으로 바꿈(내용 의미는 유지). `uv version --bump minor`로 0.1.0 → 0.2.0. feat/lms-fetcher 브랜치 기록을 main 기준 커밋 2개(CLAUDE.md 브랜치 규칙 / LMS 수집 기능 전체)로 다시 만들어 강제 푸시. 이전 기록은 로컬 백업 브랜치에 보관
- 확인: (아래 커밋 직전 검증 결과 참고) ruff·pytest 15개 통과, 새 기록 전체에서 실제 과목·글 번호·교수명 검색 결과 없음

### 2026-11-05 08:10
- 요청: Windows에서 `uv run kgu-noti login` 실행 시 SyntaxError(multiple exception types must be parenthesized) 해결
- 변경: src/kgu_noti/lms/client.py의 `except SessionExpiredError, BlockedError:`(Python 3.14 전용 문법)를 괄호로 감싼 형태로 수정. pyproject.toml에 `[tool.ruff] target-version = "py313"` 추가해 ruff format이 다시 괄호를 지우지 않게 하고, ruff check가 3.14 전용 문법을 오류로 잡게 함
- 확인: ruff format·check 통과, pytest 15개 통과, ruff format 뒤에도 괄호 유지 확인, 예전 문법 예시 파일을 ruff가 invalid-syntax로 잡는 것 확인. Windows에서 직접 실행은 못 함(이 PC는 macOS)

### 2026-11-05 08:30
- 요청: 수정 코드 커밋·푸시, 하네스(CLAUDE.md)만 올릴 브랜치를 따로 만들어 푸시
- 변경: feat/lms-fetcher가 이미 main에 병합되어 main 기준 새 브랜치 fix/except-syntax에 위 SyntaxError 수정을 커밋하고 `uv version --bump patch`로 0.2.0 → 0.2.1. 사용자가 고친 CLAUDE.md(docs/plan.md → plan.md 경로 수정)는 main 기준 새 브랜치 chore/harness에 따로 커밋
- 확인: ruff format·check 통과, pytest 15개 통과. Windows Python이 3.14.0a6(괄호 없는 except 문법은 3.14.0b1부터 지원)이라 오류가 났던 것으로 원인 확인

### 2026-11-05 09:00
- 요청: 처음 설정 순서를 README에 적고, 브라우저 미설치 오류를 한 줄 안내로 바꾸기
- 변경: fix/except-syntax 위에 fix/browser-install-guide 브랜치 생성(fix/except-syntax가 아직 main에 병합 전이라 버전 충돌을 피하려고). lms/errors.py에 BrowserNotInstalledError 추가, lms/browser.py가 Playwright의 "Executable doesn't exist" 오류를 이 오류로 바꿈, cli.py가 login·fetch 모두에서 `uv run playwright install chromium` 안내 후 종료. tests/lms/test_browser.py 추가. README.md에 처음 설정·사용법·문제 해결·Python 버전 맞추기 추가(기존 두 줄 유지)
- 확인: ruff format·check 통과, pytest 16개 통과. 빈 브라우저 폴더(PLAYWRIGHT_BROWSERS_PATH)로 미설치 상황을 재현해 안내 문구와 종료 코드 1 확인, 브라우저가 있을 때 정상 실행 확인. Windows에서 직접 실행은 못 함

### 2026-11-05 09:15
- 요청: 따로 올렸던 0.2.1(fix/except-syntax)은 취소하고, 이번 작업을 0.2.1로 올리기
- 변경: fix/browser-install-guide를 main 기준으로 다시 만들어 except 문법 수정·ruff 설정·브라우저 미설치 안내·README를 커밋 하나(0.2.0 → 0.2.1)로 묶음. 원격·로컬 fix/except-syntax 브랜치 삭제. 위 08:30 기록의 fix/except-syntax 커밋은 이 커밋으로 대체됨
- 확인: ruff format·check 통과, pytest 16개 통과, main 대비 변경 파일이 의도한 것만인지 확인

### 2026-11-05 09:25
- 요청: 기존 0.2.1 변경사항(except 괄호·ruff 설정)은 취소하고 이번 작업만 적용
- 변경: src/kgu_noti/lms/client.py를 main과 같게 되돌리고(괄호 없는 except), pyproject.toml의 `[tool.ruff] target-version = "py313"` 삭제. 브라우저 미설치 안내·README·버전 0.2.1은 유지
- 확인: ruff format·check 통과, pytest 16개 통과, main 대비 남은 변경이 이번 작업 파일뿐인지 확인


### 2026-11-06 10:00
- 요청: 공지사항 저장 폴더 이름을 (주소번호)_(제목)에서 (공지번호)_(제목)_(올라온 날짜 MM-DD)로 바꾸기
- 변경: feat/notice-folder-name 브랜치 생성(fix/browser-install-guide 위). lms/parsing/articles.py 추가(본문의 '작성일 : YYYY-MM-DD'에서 MM-DD 추출), parsing/names.py에 article_folder_name 추가(제목만 줄여 번호·날짜 보존), collectors/notices.py가 bwid 오름차순으로 1부터 공지번호를 붙이고 글을 연 뒤 날짜로 폴더 이름을 만듦. 폴더 이름으로는 이미 받은 글을 알 수 없어 본문.md의 '원본:' 주소의 bwid로 건너뛰기 판단. 테스트 test_articles.py, collectors/test_notices.py, test_names.py에 추가
- 확인: ruff format·check 통과, pytest 23개 통과. 실제 LMS 접속 실행은 못 함

### 2026-11-06 10:15
- 요청: 이미 받아 둔 공지 폴더 이름을 새 형식으로 바꾸기
- 변경: KGU_LMS/*/공지사항 아래 폴더 36개를 '<공지번호>_<제목>_<MM-DD>'로 이름만 변경(내용은 그대로). 번호는 과목별로 bwid 오름차순, 제목은 본문.md 첫 줄, 날짜는 본문의 작성일에서 가져옴. 일회성 스크립트는 프로젝트 밖(임시 폴더)에서 실행
- 확인: 미리보기로 36개 모두 새 이름·충돌 없음 확인 후 적용, 적용 뒤 36개 모두 새 형식인지 확인

### 2026-11-06 10:30
- 요청: 공지 폴더 이름 변경 작업을 0.2.2로 커밋
- 변경: feat/notice-folder-name에서 `uv version --bump patch`(0.2.1 → 0.2.2) 후 커밋 12baafb. 푸시는 안 함
- 확인: 커밋 전 ruff format·check 통과, pytest 23개 통과(이전 기록)
- 결정: 새 기능 규칙(minor) 대신 사용자 요청대로 patch(0.2.2)로 올림. 폴더 구조만 바뀐 변경이라서

### 2026-11-06 10:40
- 요청: 아이디·비밀번호로 로그인 자동화(암호화 저장). 기본은 쿠키 로그인, 사용자가 옵션을 켜면 자동 로그인
- 변경: feat/notice-folder-name 위에 feat/auto-login 브랜치 생성. `uv add keyring`. config.py에 LMS_LOGIN_URL·AUTO_LOGIN_FILE·KEYRING_SERVICE·LOGIN_TIMEOUT_MS 추가. lms/credentials.py 추가(비밀번호는 keyring, 아이디는 ~/.kgu_noti/auto_login.json, 파일이 있으면 자동 로그인 켜짐). lms/auth.py에 save_session·log_in_with_password(#username·#password 입력 후 로그인 페이지를 벗어나는지 확인)·enable_auto_login(로그인 성공 뒤에만 저장) 추가. errors.py에 LoginFailedError. cli.py에 `auto-login on|off` 추가, fetch가 세션 없음·만료 시 자동 로그인 켜져 있으면 재로그인 후 이어받기. tests/lms/test_credentials.py 추가(가짜 keyring). README에 자동 로그인 설명
- 확인: ruff format·check 통과, pytest 27개 통과, `auto-login --help` 출력 확인. LMS 로그인 폼 구조는 실제 페이지를 열어 확인(username·password 입력칸, submit 버튼). 실제 아이디·비밀번호로 로그인은 못 해 봄, 윈도우 실행도 못 해 봄
- 결정: 비밀번호 암호화는 직접 하지 않고 keyring으로 운영체제 보관함에 맡김(열쇠를 같은 PC에 두는 자체 암호화는 보호 효과가 거의 없어서). 쿠키 로그인이 기본이고 자동 로그인은 `auto-login on`으로 켰을 때만 사용

### 2026-11-06 11:00
- 요청: 자동 로그인 커밋하고 전부 푸시
- 변경: feat/auto-login에서 `uv version --bump minor`(0.2.2 → 0.3.0) 후 커밋 b3a6e67. feat/notice-folder-name·feat/auto-login 두 브랜치를 origin에 푸시(fix/browser-install-guide는 이미 원격과 같음). main에는 병합·푸시하지 않음
- 확인: 사용자가 실제 자동 로그인 동작 확인. 푸시 후 두 브랜치가 원격을 추적하는지 확인

### 2026-11-06 11:15
- 요청: README 작성하고 3.1로 푸시
- 변경: README.md 전체 정리(소개, 기능 체크리스트, 처음 설정, 사용법·옵션, 저장 구조, 자동 로그인, 문제 해결 표, Python 버전, 개발용 폴더 구조·검증 명령). 작업 중 로컬이 main(0.3.0 병합 완료)으로 바뀌어 있어, main 기준 새 브랜치 docs/readme에서 `uv version --bump patch`(0.3.0 → 0.3.1) 후 커밋·푸시. main에는 푸시하지 않음
- 확인: README의 동작 설명(PDF 우선, 저장 구조, 옵션)을 코드와 대조. 코드 변경이 없어 ruff·pytest는 다시 돌리지 않음
- 결정: 문서만 바뀐 작업은 버전을 올리지 않는 규칙이지만 사용자 요청대로 0.3.1로 올림("3.1"을 0.3.1로 해석)

### 2026-11-06 11:40
- 요청: GUI로도 쓸 수 있게 만들기
- 변경: main(0.3.1 병합 완료) 기준 feat/gui 브랜치 생성. `uv add flet`(1.1.0). src/kgu_noti/gui.py 추가(로그인 상태 표시, 직접 로그인 + '로그인 완료' 버튼, 자동 로그인 켜기 입력창·끄기, 저장 폴더 지정, 자료 받기, 폴더 열기, 진행 기록. 작업은 page.run_thread로 별도 스레드에서 돌리고 print 출력을 LineWriter로 진행 기록에 옮김). pyproject에 `kgu-noti-gui` 실행 명령 추가. 터미널 입력을 auth.py에서 cli.py로 옮김(login은 wait_for_user 함수를 받고, enable_auto_login은 Credentials를 받음). cli.py의 오류 안내를 friendly_errors()로 묶어 GUI도 같이 씀. credentials.py에 키체인을 열지 않고 아이디만 읽는 auto_login_username 추가. tests/test_gui.py, test_credentials.py에 테스트 추가. README에 GUI 실행법, plan.md에 결정 추가
- 확인: ruff format·check 통과, pytest 30개 통과, `kgu-noti --help` 정상. `uv run kgu-noti-gui`로 창이 오류 없이 뜨는 것 확인(처음 실행 때 버튼 내용 없음 검증 오류를 고침). 창 안에서 로그인·자료 받기 버튼을 실제로 눌러 보는 것은 못 함
- 결정: GUI 라이브러리는 Flet(사용자 선택), 첫 범위는 로그인 관리와 자료 받기 + 진행 기록(사용자 선택)

### 2026-11-06 16:25
- 요청: 명령줄은 터미널에서 쓰고, GUI는 더블클릭으로 바로 실행할 수 있게 실행 파일 만들기
- 변경: 프로젝트 폴더에 맥 실행기 KGU_Noti.app 추가(Contents/Info.plist, Contents/MacOS/KGU_Noti 셸 스크립트: uv를 흔한 설치 위치에서 찾아 `uv run kgu-noti-gui`를 백그라운드로 실행, 출력은 ~/.kgu_noti/gui.log, 8초 안에 실패로 끝나면 오류 창. LSUIElement로 실행기 자체는 Dock에 안 뜸). 윈도우 실행기 KGU_Noti.bat 추가(uvw가 있으면 명령 창 없이, 없으면 uv를 최소화 창으로 실행). .gitattributes 추가(*.bat은 CRLF). README의 GUI 사용법 갱신
- 확인: `open KGU_Noti.app`으로 실행해 GUI 창(Flet)과 kgu-noti-gui 프로세스가 뜨는 것 확인(터미널 PATH 없이 실행되는 상황). Info.plist는 plutil 검사 통과. 윈도우 .bat은 윈도우가 없어 실행해 보지 못함
- 결정: 독립 실행 파일(.exe/.app 빌드) 대신 프로젝트 폴더의 uv를 부르는 바로가기 실행기로 만듦(사용자 선택). 코드 수정이 바로 반영되고 빌드가 필요 없어서

### 2026-11-06 16:40
- 요청: .gitattributes 역할 설명, GUI·실행기 작업 커밋·푸시
- 변경: feat/gui에서 `uv version --bump minor`(0.3.1 → 0.4.0) 후 GUI(gui.py)·실행기(KGU_Noti.app, KGU_Noti.bat)·.gitattributes·관련 리팩터링을 한 커밋으로 묶어 origin/feat/gui에 푸시. main에는 푸시하지 않음
- 확인: 커밋 전 ruff format·check 통과, pytest 30개 통과(직전 실행)
