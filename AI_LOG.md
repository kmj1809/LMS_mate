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

### 2026-11-06 17:25
- 요청: 크롤링할 때 과목 화면의 진도현황(출석·결석 현황)도 확인해 저장
- 변경: feat/gui 위에 feat/attendance 브랜치 생성(feat/gui가 아직 main 병합 전이라). scripts.py에 ATTENDANCE_SUMMARY(과목 첫 화면 .user_attendance_table의 주차별 상태·합계와 각 영상의 출석인정기간)·LECTURE_PROGRESS(온라인출석부 table.user_progress_table, rowspan 처리) 추가. lms/parsing/attendance.py 추가(WeekStatus·LectureProgress, short_period·period_end·still_open, format_attendance_markdown: 아직 볼 수 있는 미출석 강의와 기간 지난 강의를 나눠 맨 위에 표시). lms/collectors/attendance.py 추가(<과목>/출석현황.md 저장, 아직 안 본 강의는 진행 기록에 알림). fetcher.py가 과목 첫 화면에서 진도현황을 읽고 마지막에 저장. tests/lms/parsing/test_attendance.py 추가. README 저장 구조 갱신
- 확인: ruff format·check 통과, pytest 34개 통과. 저장된 세션으로 실제 8개 과목에서 출석 현황만 따로 실행해 확인(진도현황 없는 2개 과목은 건너뜀, 62412의 9주차 미시청 강의가 '아직 안 본 강의(11-08 23:59까지)'로 표시됨). 결과는 임시 폴더에 저장했고 KGU_LMS에는 쓰지 않음. 전체 fetch는 돌려 보지 않음
- 결정: 온라인출석부 페이지의 개인정보 표(학번·이름·휴대전화)와 열람 기록 표(IP 주소)는 저장하지 않음

### 2026-11-06 18:50
- 요청: 영상 강의마다 영상 길이(필요 시간 아님)를 강의 개요 화면에서 가져오고, 강의 영상별의 필요 시간·학습 시간은 빼기
- 변경: scripts.py ATTENDANCE_SUMMARY가 영상 옆 '출석인정기간 : <기간>, <길이>'의 .text-info에서 길이를 읽어 lecture_info(기간·길이)로 돌려줌. LECTURE_PROGRESS에서 요구 시간·학습 시간 읽기 삭제. parsing/attendance.py의 LectureProgress에서 required_time·studied_time 빼고 length 추가, 강의 영상별 표를 '주차 | 강의 | 출석 인정 기간 | 영상 길이 | 출석'으로, 안 본 강의 목록도 '학습/필요' 대신 '영상 길이'로 바꿈. collectors/attendance.py가 과목 첫 화면 값으로 길이와 빠진 기간을 채움. 테스트·README 문구 갱신
- 확인: ruff format·check 통과, pytest 34개 통과. 실제 8개 과목에서 다시 실행해 영상 길이 확인(심화프로그래밍 '2주차 강의(출석 X)' → 02:28:06, 사용자 예시와 같음). 결과는 임시 폴더에 저장

### 2026-11-06 18:55
- 요청: 출석현황.md를 지우고 자료 받기를 다시 했는데 내용이 안 바뀜, 코드 확인
- 변경: 코드 변경 없음
- 확인: 원인은 18:27에 실행된 GUI가 수정 전 코드를 메모리에 올린 채로 18:48에 파일을 다시 쓴 것(프로세스 시작 시각과 파일 저장 시각으로 확인). `uv run kgu-noti fetch --course 62412`로 다시 받아 새 형식(영상 길이 열)으로 저장되는 것 확인. 코드를 고친 뒤에는 GUI를 다시 켜야 반영된다고 안내

### 2026-11-06 19:05
- 요청: 온라인출석부까지 들어가지 않고 강의개요(과목 첫 화면)만으로 출석 정보를 받을 수 없는지
- 변경: 코드 변경 없음
- 확인: 과목 첫 화면 HTML에서 본 영상(입문4)과 안 본 영상(입문9-10)의 활동 항목을 비교. 제목·기간·길이 외에 완료 표시가 없어 영상별 출석 O/X는 첫 화면에서 알 수 없음(주차별 출석만 있음)
- 결정: 영상별 출석을 정확히 알기 위해 지금처럼 과목마다 온라인출석부를 한 번 더 연다(사용자 선택)

### 2026-11-06 19:15
- 요청: 나중에 영상 자동 보기 기능에 쓰도록 영상 강의 링크도 저장, 출석 인정이 안 되는 영상 강의도 가져오기
- 변경: 영상 목록의 기준을 온라인출석부에서 과목 첫 화면으로 바꿈. scripts.py에 COURSE_VIDEOS 추가(xncommons·vod 활동 전부: 주차, 제목, 영상 페이지 url, onclick의 재생 창 viewer_url, 기간, 길이), ATTENDANCE_SUMMARY는 주차별 출석·합계만, LECTURE_PROGRESS는 주차·제목·O/X·기간만 읽음. parsing/attendance.py 재작성(VideoLecture·AttendanceRow, merge_attendance로 제목 기준 합치기 — 온라인출석부에 없는 영상은 attended=None, 첫 화면에 없는 출석부 줄은 링크 없이 뒤에 붙임, week_label·split_period·length_to_seconds, 마크다운은 제목에 링크·출석 '-' 표시, attendance_data로 JSON 구조 생성). collectors/attendance.py가 출석현황.md와 data.json을 함께 저장, 진도현황이 없는 과목도 영상이 있으면 저장. fetcher 연결, 테스트·README 갱신
- 확인: ruff format·check 통과, pytest 37개 통과. 실제 8개 과목에서 실행(임시 폴더 저장): 컴퓨터과학개론 3교시 영상 2개·심화프로그래밍 해설 영상 6개가 '-'로, 진도현황 없는 교수학습개발센터 과목 영상 41개·1개도 저장됨. 온라인출석부 줄이 모두 첫 화면 영상과 맞춰져 링크 없는 항목 0개
- 결정: 프로그램용 데이터는 data.json(키 영어, 날짜 ISO, 길이 초, 출석 true/false/null)으로 저장하고 md는 사람용으로 둠

### 2026-11-06 20:23
- 요청: 출석 작업을 커밋하고, 명령줄 방식을 없애 GUI로만 작동하게 바꾸기
- 변경: feat/attendance에 0.5.0 커밋(ce6e817). 새 브랜치 refactor/gui-only에서 src/kgu_noti/cli.py 삭제, 자료 받기·오류 메시지를 src/kgu_noti/jobs.py로 옮김(SystemExit 대신 JobError, 메시지를 버튼 이름 기준으로). gui.py에 '과목 번호' 칸 추가(숫자·과목 주소, 비우면 전체). pyproject의 kgu-noti가 GUI를 열게 하고 kgu-noti-gui는 예전 바로 가기용으로 남김. 실행기 2개가 kgu-noti 실행. README 사용법·자동 로그인·문제 해결을 버튼 기준으로 다시 씀. tests/test_jobs.py 추가
- 확인: ruff format·check 통과, pytest 44개 통과. uv run kgu-noti로 창이 12초 이상 떠 있는 것 확인(실제 자료 받기는 안 돌림)
- 결정: 명령줄 없이 GUI만 둔다. --headless 옵션은 없앰(LMS가 창 없는 브라우저에 응답하지 않는 경우가 많음)

### 2026-11-06 20:28
- 요청: 헤드리스 옵션을 마지막으로 한 번 더 테스트하고, 안 되면 영구 삭제
- 변경: src/kgu_noti/lms/browser.py의 launch_browser에서 headless 인자를 없애고 항상 창을 띄우게 함(이유와 테스트 결과를 docstring에 기록). jobs.py·auth.py 호출부 정리
- 확인: 과목 62412를 임시 폴더로 받는 스크립트로 비교. 헤드리스는 LMS 첫 화면에서 60초 시간 초과로 실패, 창을 띄운 경우 20초에 성공. ruff format·check 통과, pytest 44개 통과
- 결정: 헤드리스는 다시 넣지 않는다 (LMS가 창 없는 브라우저에 응답하지 않음)

### 2026-11-06 21:02
- 요청: 자동 로그인을 기본으로·쿠키 사용은 사용자 설정으로, 로그인 설정을 따로 만든 설정 화면으로, GUI 폴더 구조 정리
- 변경: settings.py(새, ~/.kgu_noti/settings.json에 login_method 저장, 기본 "auto") 추가, config.py에 SETTINGS_FILE. jobs.fetch가 login_method를 받아 자동(계정 필수·세션 만료 시 재로그인)/직접(세션 필수) 구분. credentials.py는 다른 아이디로 저장하면 예전 비밀번호를 보관함에서 지움. gui.py를 gui/ 폴더로 나눔: app.py(왼쪽 메뉴·진행 기록·run_job), fetch_view.py, settings_view.py(로그인 방식 선택, 계정 저장·지우기, 브라우저에서 로그인, 세션 지우기), widgets.py(section_card 등으로 들여쓰기 줄임). 로그인 준비가 안 됐으면 설정 탭에서 시작. auth.py 설명 수정. README 사용 순서·로그인 방식·문제 해결·개발 구조 갱신. 테스트: tests/test_settings.py, test_jobs.py·test_credentials.py 추가분, tests/test_gui.py → tests/gui/test_widgets.py
- 확인: ruff format·check 통과, pytest 49개 통과. uv run kgu-noti로 창이 15초 이상 오류 없이 떠 있는 것 확인 (버튼 동작과 화면 모양은 직접 확인 못 함)
- 결정: 로그인 방식은 설정에서 선택(자동 기본, 직접은 쿠키만). 설정은 왼쪽 메뉴 탭, 진행 기록은 탭 공용

### 2026-11-06 21:42
- 요청: LMS 비밀번호 입력창에서 영어로 바꾸거나 영어만 입력되게
- 변경: gui/widgets.py에 keep_english_only(ASCII 영어·숫자·기호만 남김) 추가. gui/settings_view.py 비밀번호 칸에 안내 문구(한/영 키)와 on_change 추가: 한글이 들어오면 지우고 칸 아래에 빨간 안내 표시. tests/gui/test_widgets.py에 테스트 2개
- 확인: ruff format·check 통과, pytest 51개 통과. Flet TextField에 helper·error 값이 들어가는 것 확인 (실제 창에서 한글 입력은 직접 확인 못 함)
- 결정: 운영체제 한/영 상태를 프로그램이 직접 바꾸지 않는다 (Flet에 기능이 없고, 운영체제마다 다른 추가 라이브러리가 필요해서). 대신 영어 외 글자를 걸러 낸다

### 2026-11-06 21:45
- 요청: 비밀번호 칸이 아래 안내 글자 때문에 위로 밀려 아이디 칸과 높이가 안 맞는 문제 고치기
- 변경: gui/settings_view.py에서 아이디·비밀번호 칸이 있는 줄을 위쪽 기준 정렬(vertical_alignment=START)로 바꿈
- 확인: ruff format·check 통과, pytest 51개 통과 (화면 모양은 직접 확인 못 함)

### 2026-11-06 21:48
- 요청: 자료 받기 탭의 저장 위치 입력칸을 설정 탭으로 옮기기
- 변경: settings.py에 save_dir(기본 DEFAULT_SAVE_DIR)과 save_path() 추가. gui/settings_view.py에 '저장 위치' 카드(입력하면 바로 저장, 폴더 열기, 기본 폴더로). gui/fetch_view.py는 입력칸 대신 현재 저장 위치를 글자로 보여 주고 받기·폴더 열기에 설정값 사용. gui/app.py는 탭을 열 때마다 그 탭을 refresh해 다른 탭에서 바꾼 설정 반영. README 사용 순서·저장 파일 표 갱신. tests/test_settings.py 테스트 추가
- 확인: ruff format·check 통과, pytest 53개 통과. uv run kgu-noti로 창이 15초 이상 오류 없이 떠 있는 것 확인 (화면 모양은 직접 확인 못 함)
- 결정: 저장 위치는 설정 값으로 저장해 다음 실행에도 유지

### 2026-11-07 21:12
- 요청: 파일명·주소 등 프로젝트 이름을 모두 LMS Mate로 바꾸기 (키체인 이름도 바꾸되, 예전 키체인 삭제는 개인용 임시 코드로만)
- 변경: 팀원이 0.5.0~0.7.0을 main에 병합하고 refactor/gui-only를 지운 것을 확인하고, origin/main에서 새 브랜치 refactor/rename-lms-mate를 만들어 작업. src/kgu_noti → src/lms_mate, KGU_Noti.app/.bat → LMS_Mate.app/.bat(실행 파일·Info.plist 포함, .bat CRLF 유지), pyproject 이름 lms-mate·명령 lms-mate(예전 별칭 kgu-noti-gui 삭제)·설명, 설정 폴더 ~/.kgu_noti → ~/.lms_mate, 키체인 서비스 kgu-noti → lms-mate, 창 제목·README 제목은 'LMS Mate'. 모든 import·테스트·README 갱신. AI_LOG·plan.md의 예전 기록은 그대로 둠. 로컬 원격 주소를 github.com/kmj1809/LMS_Mate.git으로 바꿈. 개인용 remove_old_kgu_noti_keychain.py(예전 키체인 항목 삭제)는 .git/info/exclude로 커밋에서 제외
- 확인: ruff format·check 통과, pytest 53개 통과. uv run lms-mate로 창이 15초 이상 오류 없이 떠 있는 것 확인. Info.plist plutil 검사·실행기 bash 문법 검사 통과. 임시 키체인 삭제 스크립트는 실행하지 않음
- 결정: 이름은 LMS Mate. 예전 설정·키체인을 옮기는 코드는 정식 코드에 넣지 않음 (새 이름에서는 계정을 다시 저장)

### 2026-11-07 21:17
- 요청: 이름 바꾸기 작업을 0.7.1로 커밋, 받아 둔 KGU_LMS 폴더 이름도 바꾸기 (다시 받지 않게)
- 변경: 기본 저장 폴더 KGU_LMS → LMS_Mate_Data (config.py, README). 실제 폴더도 mv로 옮김(과목 8개, 190M, 이미 받은 자료 건너뛰기 그대로 동작). .gitignore에 /LMS_Mate_Data/ 추가, 예전 /KGU_LMS/는 다른 PC용으로 남김
- 확인: git check-ignore로 두 폴더 모두 커밋 제외 확인. ruff format·check, pytest 결과는 커밋 직전 실행 결과 참고

### 2026-11-09 16:53
- 요청: 진행 기록 창 크기 줄이고, 얼마나 진행됐는지 보이는 진행 막대 추가
- 변경: refactor/rename-lms-mate에서 새 브랜치 feat/progress-bar를 만들어 작업. lms/fetcher.py에 overall_progress(과목마다 같은 몫, 과목 안은 강의계획서·공지 게시판·강의 자료·출석 단계로 나눔)와 on_progress 콜백 추가. jobs.fetch가 on_progress를 받아 넘김. gui/app.py는 작은 원형 표시 대신 진행 막대 + 퍼센트 + 지금 하는 일(예: '과목 2/6 … · 강의 자료 3/12'), 진행 기록 높이 220→110·글자 13→12. 비율을 알려 주지 않는 작업(로그인 등)은 막대가 왔다 갔다 움직이고 끝나면 비움. gui/widgets.py에 ShowProgress 타입, fetch_view.py가 show_progress를 받아 fetch에 넘김. tests/lms/test_fetcher_progress.py 추가
- 확인: ruff format·check 통과, pytest 55개 통과. uv run lms-mate로 창이 15초 이상 오류 없이 떠 있는 것 확인 (자료 받기 중 막대 동작과 화면 모양은 직접 확인 못 함)

### 2026-11-09 17:00
- 요청: 진행 기록은 자료 받기 탭 안에서만 보이게 옮기고, 진행 막대만 모든 탭에서 보이게
- 변경: gui/app.py는 log_view를 만들어 모든 작업 출력을 모으기만 하고 창 아래에는 진행 막대·퍼센트·한 줄 글자만 둠. 작업이 끝나면 그 한 줄에 결과(✔ ○○ 끝 / ! 오류 첫 줄)를 보여 줘 설정 탭 작업의 결과도 보이게 함. gui/fetch_view.py가 log_view를 받아 자료 받기 카드 아래에 '진행 기록' 상자로 보여 줌(탭의 남은 높이를 채움). gui/__init__.py 설명 갱신
- 확인: ruff format·check 통과, pytest 55개 통과. uv run lms-mate로 창이 15초 이상 오류 없이 떠 있는 것 확인 (탭 전환·작업 중 화면 모양은 직접 확인 못 함)
- 결정: 진행 기록은 자료 받기 탭에만, 진행 막대는 모든 탭 공통 (2026-11-06 21:02 '진행 기록은 창 아래쪽 공통' 결정을 바꿈)

### 2026-11-09 17:04
- 요청: 진행 막대가 가만히 보고 있으면 0%로 멈춰 있고, 탭 이동·알트탭을 해야 한 번씩 갱신되는 문제 고치기
- 변경: 원인은 Flet 1.1이 작업 스레드에서 부른 page.update()의 내용을 asyncio 큐에 넣기만 하고 이벤트 루프를 깨우지 않는 것(flet_socket_server.send_message의 put_nowait). gui/app.py에 on_screen(change) 추가: 화면 바꾸기와 page.update()를 page.run_task(어느 스레드에서도 안전)로 이벤트 루프에서 실행. log·show_progress·set_busy가 모두 on_screen을 거치고, 작업 끝의 탭 refresh도 set_busy(False) 안으로 옮김(시작할 때는 refresh하지 않아 직접 로그인의 '로그인 완료' 버튼이 숨지 않게)
- 확인: ruff format·check 통과, pytest 55개 통과. 창을 띄우고 작업 스레드가 0.5초마다 진행 막대를 5번 채우는 임시 스크립트(scratchpad, 커밋 안 함)로, 창을 건드리지 않아도 값이 이벤트 루프에서 바로 반영되는 것 확인 (실제 자료 받기 중 화면은 직접 확인 못 함)

### 2026-11-09 17:09
- 요청: 진행 막대 양 끝을 둥글게
- 변경: gui/app.py의 ProgressBar에 bar_height=8, border_radius=4 (기본 두께 4px에서는 둥근 끝이 거의 안 보여 두께를 8px로 올리고, 반지름을 두께의 절반으로 해 끝을 반원으로)
- 확인: ruff format·check 통과, pytest 55개 통과. uv run lms-mate로 창이 15초 이상 오류 없이 떠 있는 것 확인 (둥근 모양은 직접 확인 못 함)

### 2026-11-09 17:11
- 요청: 진행 막대 두께를 조금 줄이고, 막대를 조금 아래로 내려 아래 글씨와 가깝게
- 변경: gui/app.py 진행 막대 bar_height 8→6, border_radius 4→3. 막대 줄과 아래 글씨를 한 Column(간격 2, 기본은 10)으로 묶고 위쪽 여백 6을 줌
- 확인: ruff format·check 통과, pytest 55개 통과. uv run lms-mate로 창이 15초 이상 오류 없이 떠 있는 것 확인 (모양은 직접 확인 못 함)

### 2026-11-09 17:23
- 요청: 진행 막대 작업을 지금 상태 그대로 커밋
- 변경: uv version --bump minor로 0.7.1 → 0.8.0 (pyproject.toml, uv.lock). feat/progress-bar 브랜치에 진행 막대·진행 기록 이동·실시간 갱신 수정·모양 조정을 한 커밋으로 묶음 (푸시는 안 함)
- 확인: ruff format·check 통과, pytest 55개 통과 (커밋 직전 실행)

### 2026-11-09 16:30
- 요청: 동영상 강의 시청 기간 인식 및 마감 임박 순 알림, 미제출 과제 마감 임박 알림, 알림 시간 공백 사용자 지정, 공지사항 일정 캘린더 추가 및 핸드폰 캘린더/알림 연동 기능 추가 (테스트는 실행하지 않음, 안드로이드 별도 앱 빌드는 제외)
- 변경: 버전 0.7.1 → 0.8.0. src/lms_mate/lms/scripts.py에 과제 목록/상세 스크립트 추가. src/lms_mate/lms/parsing/{assignments,schedules}.py 신규(과제 마감/제출 판별, 공지사항 본문 일정/키워드 추출). src/lms_mate/lms/collectors/assignments.py 신규(과제현황.md, assignments.json 저장). collectors/notices.py에 공지일정.json 연동. src/lms_mate/calendar_export.py 신규(iCalendar .ics 생성, VALARM 스마트폰 알림 트리거 포함). src/lms_mate/alerts.py 신규(마감 임박 순 강의/과제 정렬, 사용자 설정 시간 공백 및 ntfy.sh 스마트폰 푸시 발송). settings.py에 알림 시간 공백/간격 및 핸드폰 토픽 설정 추가. gui/alerts_view.py 신규('알림·캘린더' 탭), gui/settings_view.py에 알림/핸드폰 설정 카드 추가, gui/app.py에 탭 연결. jobs.py가 수집 후 캘린더 생성 및 알림 발송 연동. plan.md 갱신
- 확인: 사용자 명시 요청에 따라 pytest 및 브라우저 테스트는 실행하지 않음. 코드 정적 구조 및 모듈 간 연결 확인 완료
- 결정: 스마트폰 캘린더 연동은 표준 iCalendar(.ics) 파일과 VALARM으로 제공하고, 스마트폰 즉시 푸시 알림은 별도 복잡한 서버 가입 없이 토픽으로 동작하는 ntfy.sh를 활용. 동영상 강의와 과제 알림의 시간 공백(간격) 및 마감 전 기준 시간은 사용자가 설정 탭에서 직접 시간 단위로 지정 가능하도록 함

### 2026-11-09 17:25
- 요청: GUI에서 일정 시간 위에 [시간으로 설정 / 일로 설정 / 둘 다 선택] 단추를 두고, 원하는 일정 시간(예: 3일 전, 6시간 전, 1일 12시간 전 등)을 추가 버튼으로 자유롭게 등록할 수 있도록 구현
- 변경: settings.py에 alert_unit_mode("hours"|"days"|"both") 및 custom_alert_times 목록 모델 추가. gui/settings_view.py에 SegmentedButton([시간으로 설정], [일로 설정], [둘 다 선택]) 및 [일], [시간] 입력창, [원하는 일정 시간 추가] 버튼, 등록된 일정 시간 칩(Chip) 목록 UI 구현. 삭제 기능(on_delete) 및 중복 방지, 내림차순 정렬 적용. calendar_export.py와 alerts.py에 등록된 일정 시간 목록이 VALARM 및 알림 감지에 연동되도록 연결
- 확인: Flet SegmentedButton 모드 전환 및 일/시간/둘 다 추가 기능 테스트 통과, 칩 목록 정상 렌더링 확인

### 2026-11-10 02:50
- 요청: 자료 받기에서 특정 과목을 고를 수 있게 (지금까지 받은 파일 목록 기준)
- 변경: src/lms_mate/saved_courses.py 새로 만듦 (저장 폴더의 과목별 data.json에서 course_id·course_name을 읽어 이름순 목록, 깨진·없는 파일은 건너뜀). gui/fetch_view.py에 받아 둔 과목 체크박스 줄 추가 (refresh 때 다시 읽고 체크 상태 유지). '과목 번호' 칸은 '과목 번호 추가 (목록에 없는 과목)'로 남김. 받을 과목 = 체크한 과목 + 칸에 적은 과목, 둘 다 없으면 전체. tests/test_saved_courses.py 4개 추가
- 확인: ruff format·check 통과, pytest 59개 통과. 실제 LMS_Mate_Data에서 과목 8개를 읽는 것 확인. uv run lms-mate로 창이 15초 이상 오류 없이 떠 있는 것 확인 (체크박스 모양·실제 선택 받기는 직접 확인 못 함)
- 결정: 과목 목록은 data.json 기준 (폴더 이름에는 과목 id가 없어서). 출석·영상이 없어 data.json이 안 생기는 과목은 목록에 안 나오므로 번호 칸으로 받는다

### 2026-11-10 16:15
- 요청: 다른 에이전트와 협업하도록 규칙을 AGENTS.md 한 곳에 두기, 버전 0.9.1
- 변경: AGENTS.md 추가 (기존 CLAUDE.md 내용, 제목만 AGENTS.md로). CLAUDE.md는 `@AGENTS.md` 한 줄로 바꿔 Claude Code가 AGENTS.md를 불러오게 함. uv version --bump patch로 0.9.0 → 0.9.1 (사용자 요청)
- 확인: ruff format·check, pytest 실행 (결과는 아래 커밋 직전 확인과 같음)
- 결정: 에이전트 규칙은 AGENTS.md에만 쓰고 CLAUDE.md는 불러오기만 한다 (Claude Code는 CLAUDE.md만, Codex 등은 AGENTS.md만 자동으로 읽어서 한쪽만 고치면 규칙이 갈라짐)

### 2026-11-16 15:40
- 요청: 출석 안 된 영상 강의를 자동으로 봐 주는 '강의 보기' 탭 (배속·건너뛰기 없이 백그라운드, 가능하면 과목끼리 동시 시청)
- 변경: saved_courses.py에 list_unwatched_lectures 추가 (data.json에서 출석 X이고 아직 인정 기간 안인 영상, 마감 순). lms/watcher.py 새로 만듦 (재생 창 열기 → 가운데 재생 버튼을 실제 마우스로 누름 → 창 최소화 → 5초마다 재생 위치 확인, 60초 멈추면 재생 버튼 다시, 5분 멈추면 포기, 끝나면 15초 기다린 뒤 닫기, 동시 재생 경고 감지). jobs.py에 watch 추가와 로그인 준비 공통화(_login_credentials). browser.launch_browser에 extra_args, config.py에 WATCH_* 설정(소리 끄기, 백그라운드 재생 멈춤 방지 옵션 등). errors.py에 MultiplePlaybackError. gui/watch_view.py 새 탭 (볼 영상 목록, 시작·중지 버튼, 이번에 본 영상은 목록에서 뺌), app.py에 탭 추가. 테스트: test_saved_courses 2개, lms/test_watcher 4개, test_jobs 1개, gui/test_watch_view 1개 추가
- 확인: ruff format·check 통과, pytest 67개 통과. 저장된 세션으로 실제 재생 확인 (scratchpad 임시 스크립트, 커밋 안 함): vod 영상(튜터링 오리엔테이션 1:51, 출석 대상 아님)을 jobs.watch로 1배속 끝까지 재생하고 끝 감지까지 확인. xncommons 영상(일본어입문 '입문4', 이미 출석 O)은 40초 재생·최소화 중 재생 계속·중지 버튼 동작 확인. xncommons 영상을 끝까지 재생했을 때 동작과 출석 인정 여부는 확인 못 함. uv run lms-mate로 창이 15초 이상 오류 없이 뜨는 것 확인 (지금 데이터로는 볼 영상이 0개라 목록이 채워진 화면은 못 봄)
- 결정: 학교 LMS(coursemos learningChecker)가 같은 계정의 동시 재생을 감지해 멈추므로, 과목별 동시 시청 대신 한 번에 한 영상씩 마감 순으로 본다. 감지를 우회하는 코드는 넣지 않는다. 브라우저 창은 재생 버튼을 누른 뒤 최소화하고 소리는 끈다. 대상은 출석 X이고 인정 기간 안인 영상 전부

### 2026-11-16 16:20
- 요청: 출석부는 없고 학습진도현황만 있는 기초 학습법 특강도 안 본 영상을 찾아 강의 보기로 보게
- 변경: 같은 주소(report/ubcompletion/progress.php)가 이 과목에서는 user_progress.php의 학습진도현황 표(table.user_progress, 칸: 주제·강의 자료·출석인정 요구시간·총 학습시간)로 열리는 것을 확인. lms/scripts.py에 LEARNING_PROGRESS 추가. parsing/attendance.py에 LearningProgressRow와 progress_to_attendance(학습시간 ≥ 요구시간이면 O, 아니면 X) 추가. collectors/attendance.py: read_progress_page로 온라인출석부 표가 없으면 학습진도현황 표를 읽고, 진도현황 칸이 없어도 영상이 있는 과목이면 진도 페이지를 연다. 테스트 1개 추가
- 확인: ruff format·check 통과, pytest 68개 통과. 실제로 64123(기초 학습법 특강)만 자료 받기를 돌려 41개 중 27개 O, 14개(저작권 노트 2~15) X로 data.json에 저장되고 list_unwatched_lectures가 14개를 돌려주는 것 확인. uv run lms-mate로 창이 15초 이상 오류 없이 뜨는 것 확인 (강의 보기 탭 화면과 이 14개의 실제 재생은 직접 확인 못 함)
- 결정: 학습진도현황만 있는 과목은 총 학습시간이 출석인정 요구시간 이상인 영상을 본 것(O)으로 본다

### 2026-11-16 16:45
- 요청: 메인 화면 과목 카드의 '교과 학부'/'eClass 비교과' 라벨을 저장해 두고, 그걸로 출석을 어느 형식(온라인출석부/학습진도현황)으로 읽을지 정하기
- 변경: scripts.COURSE_CARDS가 카드의 라벨(.course-label .label)도 읽음. fetcher가 과목별 라벨을 기억해 save_attendance에 넘김. parsing/attendance.py에 is_extracurricular(라벨 → 비교과 True/교과 False/모름 None) 추가, data.json에 course_labels·extracurricular, 출석현황.md에 '과목 종류' 줄 추가. collectors/attendance.read_progress_page가 비교과면 학습진도현황 표, 교과·모름이면 온라인출석부 표를 먼저 읽고, 그 표가 없으면 다른 표를 읽으며 라벨과 안 맞았다고 알림. 테스트 3개 추가
- 확인: ruff format·check 통과, pytest 71개 통과. 실제로 64123(기초 학습법 특강)·63232(심화프로그래밍)만 자료 받기: data.json에 각각 ['eClass','비교과'] true / ['교과','학부'] false 저장, 출석은 O27·X14 / O2·X1·출석 대상 아님 7로 이전과 같게 읽히고 형식 불일치 알림 없음. 나머지 과목은 다시 받기 전까지 라벨이 비어 있음
- 결정: 과목 종류 라벨로 읽을 표의 순서만 정하고, 맞는 표가 없으면 다른 표로 읽는다 (라벨 문구가 바뀌거나 예외 과목이 있어도 출석을 놓치지 않게)

### 2026-11-24 09:25
- 요청: 폴더 안에 올라온 자료(예: C프로그래밍)도 받기, 강의 보기에서 본 영상은 목록에서 바로 빼거나 끝나면 영상 관련 자료만 다시 받기
- 변경: parsing/links.classify_link가 폴더(mod/folder/view.php)를 강의 자료로 분류 (폴더 페이지 안의 pluginfile 링크를 기존 save_material이 받음). parsing/materials.py에 prefer_pdf_urls 추가, collectors/materials.py가 폴더 안에 같은 이름의 PDF·PPT가 있으면 PDF만 받음. 강의 보기: saved_courses.PendingLecture에 course_id·course_labels 추가, LmsFetcher.refresh_attendance(과목 첫 화면 + 출석 페이지만 다시 받기) 추가, jobs.watch가 save_dir를 받고 다 끝나면(중지해도) 본 영상이 있는 과목만 출석 현황을 다시 받아 출석 인정 개수와 아직 X인 영상을 알림. gui/watch_view.py는 on_watched에서 바로 목록을 다시 그리고(widgets.OnScreen, app.on_screen 전달), 작업이 끝나면 watched를 비워 data.json대로 보여 줌. 테스트: 폴더 분류 1줄, prefer_pdf_urls 1개, watch_view 테스트를 on_watched로 바꾸고 과목 번호·라벨 확인 추가
- 확인: ruff format·check 통과, pytest 72개 통과. 실제로 C프로그래밍(63208)만 자료 받기: 폴더 3개(14장, 15장 (1)·(2))에서 PDF 3개를 받고 같은 이름 PPTX는 건너뜀. 튜터링 오리엔테이션 영상(1:51, 출석 대상 아님)으로 jobs.watch 실행: 끝나자마자 on_watched 호출, 그 과목만 출석 현황을 다시 받아 data.json 갱신, '출석 인정: 본 영상 1개 중 1개' 출력. uv run lms-mate로 창이 15초 이상 오류 없이 뜨는 것 확인 (목록에서 바로 빠지는 화면은 직접 확인 못 함, 테스트로만 확인)
- 결정: 강의 보기가 끝나면 전체 자료 받기 대신 본 영상이 있는 과목의 출석 현황만 다시 받는다 (빠르고, 출석 인정 여부를 바로 알 수 있어서)

### 2026-11-29 14:46
- 요청: 프로그램이 실행되지 않는 문제 해결(기존 모든 기능 유지) 및 GitHub 업로드용 브랜치 정리·푸시
- 변경: origin/main 기준 fix/merge-conflicts 브랜치 생성 및 `uv version --bump patch`(0.10.0 → 0.10.1). uv.lock, config.py, settings.py, jobs.py, gui/{__init__,app,fetch_view,settings_view,widgets}.py, lms/{scripts,fetcher,collectors/notices}.py, README.md, plan.md, AI_LOG.md에 남아 있던 Git 병합 충돌 마커 해소 및 양쪽 기능(자료 받기+진행 막대+과목 선택, 강의 보기, 알림·캘린더, 과제/공지일정 수집, 설정 탭 알림·핸드폰 푸시 설정) 통합. gui/alerts_view.py의 Flet 1.1 API·action_buttons·run_job 인자·section_card 호출 오류와 gui/settings_view.py의 누락된 Settings 임포트 수정. alerts.py, calendar_export.py, gui/alerts_view.py, gui/settings_view.py의 ruff 린트 오류 정리. plan.md 기능 체크박스 갱신
- 확인: uv run ruff format --check src tests 통과(52개), uv run ruff check src tests 통과, uv run pytest 71개 통과. uv run lms-mate로 GUI가 오류 없이 6초 이상 실행 유지되는 것과 4개 탭(자료 받기·강의 보기·알림·캘린더·설정) 빌드·전환 정상 동작 확인 (실제 LMS 로그인 및 Playwright 크롤링은 계정 미입력으로 미실행)

### 2026-12-07 05:59
- 요청: main(0.10.1, 병합 충돌 해결본)을 feat/folder-and-watch-refresh(0.11.0)에 병합하고 0.12.0으로 커밋
- 변경: feat/folder-and-watch-refresh에서 origin/main 병합. 충돌 4개 해결: AI_LOG.md(양쪽 기록을 날짜순으로 모두 남김), jobs.py import(list_unwatched_lectures와 load_settings 둘 다), pyproject.toml·uv.lock 버전(0.11.0으로 맞춘 뒤 uv version --bump minor로 0.12.0). app.py(강의 보기 on_screen 전달 + 알림·캘린더 탭), fetcher.py(refresh_attendance + 과제 현황 단계), plan.md는 자동 병합. 병합 전에 main 새 코드가 0.11.0에서 바뀐 jobs.watch(save_dir 인자)·PendingLecture 필드를 쓰지 않는 것 확인
- 확인: uv run ruff format .(58개 변경 없음), uv run ruff check .(통과), uv run pytest(72개 통과). uv run lms-mate로 창이 15초 동안 오류 없이 뜨는 것 확인 (탭 전환·실제 LMS 동작은 직접 확인 못 함)

### 2026-12-07 06:09
- 요청: 알림·캘린더 탭이 회색으로 아무것도 안 보이는 문제 고치고 0.12.1로 커밋
- 변경: gui/alerts_view.py 머리글 Row(wrap=True)에서 ft.Container(expand=True) 한 줄 삭제. 줄바꿈 Row 안의 expand 칸은 Flutter가 배치하지 못해 탭 전체가 회색 박스로 그려졌음 (alignment=SPACE_BETWEEN이 이미 버튼을 벌려 줘서 빈 칸이 필요 없음). uv version --bump patch로 0.12.0 → 0.12.1
- 확인: uv run ruff format .(58개 변경 없음), uv run ruff check .(통과), uv run pytest(72개 통과). scratchpad 예제로 wrap Row + expand 칸이면 회색, 빼면 정상인 것을 창 캡처로 비교. 실제 앱을 알림·캘린더 탭으로 띄워 캡처: 머리글 버튼과 강의·과제·공지 카드가 정상으로 보임 (핸드폰 알림 보내기·캘린더 열기 버튼은 눌러 보지 않음)

### 2026-12-07 06:12
- 요청: 강의 보기 탭에서 볼 영상이 없을 때 '볼 영상' 아래 상자가 어색함, 상자 기본 크기를 양옆으로 늘리기
- 변경: gui/watch_view.py의 탭 전체 Column에 horizontal_alignment=STRETCH 추가. 목록 상자가 내용 너비로 줄어 영상이 없을 때 좁은 세로 막대처럼 보이던 것을 양옆 꽉 차게 바꿈 (위 강의 보기 카드도 같은 너비로 맞춰짐)
- 확인: uv run ruff format .(58개 변경 없음), uv run ruff check .(통과), uv run pytest(72개 통과). 실제 앱을 강의 보기 탭으로 띄워 고치기 전·후 캡처 비교 (볼 영상 0개 상태만 확인, 목록이 있을 때 화면은 직접 확인 못 함)

### 2026-12-07 06:14
- 요청: 창 아래 진행 막대 길이가 위 상자들과 안 맞으니 늘리고, 강의 보기 상자 너비 수정과 함께 커밋
- 변경: gui/app.py에서 퍼센트 글자(폭 40)를 막대 옆에서 빼고 아래 글줄(지금 하는 일) 오른쪽 끝으로 옮김. 막대는 혼자 한 줄을 차지해 위 상자들과 같은 너비가 됨. progress_text에 expand=True, progress_percent의 고정 폭 제거. uv version --bump patch로 0.12.1 → 0.12.2 (바로 위 강의 보기 상자 너비 수정과 한 커밋)
- 확인: uv run ruff format .(58개 변경 없음), uv run ruff check .(통과), uv run pytest(72개 통과). 실제 앱을 강의 보기 탭으로 띄워 대기 중 상태와 진행 42% 상태를 캡처: 두 경우 모두 막대 오른쪽 끝이 목록 상자와 맞고, 42%는 아래 글줄 오른쪽 끝에 보임

### 2026-12-07 06:17
- 요청: 알림·캘린더 탭을 자료 받기·강의 보기 탭처럼 맨 위 회색 카드 + 설명문으로 바꾸고 버튼은 그 아래로
- 변경: gui/alerts_view.py: 제목 줄(제목 + 버튼 3개)과 구분선을 없애고 맨 위에 section_card('알림·캘린더')를 둠. 카드 안에 설명 두 줄(small_text), 그 아래 버튼 줄(핸드폰으로 알림 보내기·캘린더(.ics) 파일 열기·새로고침), 결과 문구. 버튼 글자의 이모지는 빼고 아이콘만 둠, 캘린더 버튼은 OutlinedButton → Button(자료 받기의 '폴더 열기'와 같은 모양). 결과 문구는 처음에 숨기고 버튼을 누르면 보이게. 탭 전체와 아래 카드 세 개 목록에 horizontal_alignment=STRETCH를 넣어 카드 너비를 맞춤
- 확인: uv run ruff format .(58개 변경 없음), uv run ruff check .(통과), uv run pytest(72개 통과). 실제 앱을 알림·캘린더 탭으로 띄워 캡처: 맨 위 카드에 제목·설명·버튼이 보이고, 아래 카드 네 개 너비가 같음 (버튼을 눌러 결과 문구가 나오는 것은 직접 확인 못 함)

### 2026-12-07 06:26
- 요청: 알림·캘린더의 공지사항 감지 일정에 같은 글자가 여러 번 나오는 문제 확인 → 모두 고치고 공지 일정은 자동으로 다시 만들게, 앞의 알림·캘린더 화면 정리와 같이 커밋
- 변경: 원인 세 가지. (1) parsing/schedules.py가 공지 제목에 키워드가 있으면 본문 모든 줄을 일정 후보로 봐서 '작성자 : … 작성일 : …' 줄(공지 올린 시각)과 '이전글 : …' 아래 날짜(다른 글 작성일)를 일정으로 잡음 → 글 정보 줄은 건너뛰고 이전글·다음글 줄에서 멈춤. (2) event_title에 '[과목] 키워드: 제목'을 넣어 화면이 과목을 한 번 더 붙이고 키워드가 세 번 나옴 → event_title은 공지 제목(제목에 키워드가 없을 때만 '키워드: 제목'), alerts.py 상세는 '요약: …'만, calendar_export.py 제목은 '[공지일정] 과목 - 일정'(과제 마감과 같은 모양). (3) 일정은 글을 처음 받을 때만 덧붙여서 잘못 찾은 일정이 계속 남음 → collectors/notices.py에 split_saved_article·rebuild_notice_schedules·rebuild_all_notice_schedules 추가, save_article의 일정 찾기와 _append_schedules 삭제, jobs.fetch가 자료 받기 끝에(캘린더 만들기 전에) 저장 폴더 전체의 공지일정.json을 다시 만듦. 테스트: tests/lms/parsing/test_schedules.py 새로(3개), test_notices.py에 2개. uv version --bump patch로 0.12.2 → 0.12.3 (바로 위 알림·캘린더 화면 정리와 한 커밋)
- 확인: uv run ruff format .(59개 변경 없음), uv run ruff check .(통과), uv run pytest(77개 통과). 받아 둔 공지 45개에 새 규칙을 돌려 일정 10개 확인 (작성일·이전글 날짜로 잡힌 것 없음), 실제 저장 폴더의 공지일정.json을 다시 만듦 (컴퓨터과학개론 2개 → 0개). 앱 알림·캘린더 탭 캡처: '[C프로그래밍_이정빈] 시험: 기말고사 안내 및 힌트 / 요약: 일시: 2026년 12월 8일 10시~12시 …'로 과목·키워드가 한 번씩만 보임. 남은 문제(이번에 안 고침): '11.15'식 날짜 규칙이 다른 숫자를 날짜로 잡는 경우(사고와표현 06-05), '9-12시'를 12시로 읽는 경우(일본어입문). 캘린더(.ics) 파일은 다음 자료 받기 때 다시 만들어짐 (지금 파일에는 예전 가짜 일정이 남아 있음)
- 결정: 공지 일정은 자료 받기가 끝날 때마다 받아 둔 본문.md 전체에서 다시 만든다 (일정 찾는 규칙을 고쳐도 예전 공지까지 반영되고, 잘못 찾은 일정이 남지 않게)

### 2026-12-07 06:35
- 요청: 남은 문제(캘린더 파일이 예전 일정 그대로, 소수를 날짜로 읽음, '9-12시'를 12시로 읽음) 모두 고치기 + 새로고침을 누르면 알림·캘린더에 보이는 항목만 LMS에서 다시 확인하게 (과제를 제출하고 새로고침해도 그대로였음), 커밋
- 변경: jobs.py에 recheck_alerts 추가: collect_pending_alerts로 지금 보이는 강의·과제를 모아 그 과목만 로그인해 강의 있으면 LmsFetcher.refresh_attendance, 과제 있으면 fetch_and_save_assignments를 다시 돌리고(세션 만료 시 자동 로그인 후 한 번 더), 캘린더를 다시 만든 뒤 목록에서 빠진 항목(제출·출석 확인됨)을 진행 기록에 알림. 보이는 항목이 없으면 브라우저를 열지 않음. 과목 번호·라벨은 data.json(없으면 assignments.json)에서, 과제 파일의 과목 이름은 자료 받기가 적어 둔 LMS 이름을 그대로 씀(_saved_course_info, _saved_lms_course_name). gui/alerts_view.py: 새로고침을 아이콘 버튼 → '새로고침' 버튼(run_job으로 recheck_alerts 실행, 작업 중 막음), 설명에 새로고침 한 줄 추가, 진행 막대용 show_progress를 받음(app.py에서 넘김). 캘린더 열기는 파일이 있어도 매번 새로 만듦. config.py: DEFAULT_CALENDAR_FILE(쓰는 곳 없음) → CALENDAR_FILENAME, jobs·alerts_view가 같이 씀. parsing/schedules.py: 'M.D'는 뒤에 (요일)이 있을 때만 날짜('M/D'는 그대로), 시간 규칙이 '9-12시'·'10~11시' 범위의 앞 숫자를 시작 시각으로 읽음. 테스트: test_schedules 3개, test_jobs 3개 추가. uv version --bump minor로 0.12.3 → 0.13.0
- 확인: uv run ruff format .(59개 변경 없음), uv run ruff check .(통과), uv run pytest(83개 통과). 받아 둔 공지로 일정 다시 만들기: 9개(사고와표현 06-05 사라짐, 일본어입문 중간고사 12:00 → 09:00). 실제 LMS로 recheck_alerts 실행: 지금은 보이는 항목이 없어 '다시 확인할 강의·과제가 없습니다'(사용자가 06:30에 자료 받기를 해서 C프로그래밍 과제가 이미 제출 완료로 저장돼 있었음). 확인용 스크립트(scratchpad, 커밋 안 함)로 'C프로그래밍에 강의·과제가 보인다'고 가정하고 실행: 로그인 → 출석 현황·과제 현황 다시 받기 → '목록에서 빠진 항목 2개' 출력까지 동작 (이때 과제 파일의 과목 이름이 폴더 이름으로 바뀌는 것을 발견해 고치고 파일 값도 되돌림). 앱 알림·캘린더 탭 캡처: 설명 세 줄과 새로고침 버튼 확인 (GUI에서 새로고침 버튼을 직접 눌러 보지는 않음)
- 결정: 새로고침은 보이는 강의·과제가 있는 과목만 LMS에서 다시 확인한다 (전체 자료 받기보다 빠르고, 방금 제출·시청한 결과를 바로 볼 수 있게)

### 2026-12-07 06:39
- 요청: 강의 보기 탭에서 '지금 볼 영상이 없습니다'를 볼 영상 상자 안에, 남은 영상 개수는 상자 밖 '볼 영상' 옆에 보이게 (+ 앞으로 코드를 고쳤을 때 앱이 실행 중이면 최신 버전으로 다시 켜기)
- 변경: gui/watch_view.py: 카드 안의 summary_text를 없애고 '볼 영상' 제목 옆에 count_text('N개 남음 · 모두 합쳐 약 H:MM', 영상이 없으면 '0개 남음', 이번에 본 영상이 있으면 '· 이번에 끝까지 본 영상 N개는 목록에서 뺐습니다')를 둠. 볼 영상이 없으면 목록 상자 안에 '지금 볼 영상이 없습니다. (…)' 안내. tests/gui/test_watch_view.py를 count_text로 바꾸고 빈 목록 테스트 1개 추가. 앱 다시 켜기 요청은 에이전트 메모리에 저장(코드 아님)
- 확인: uv run ruff format .(59개 변경 없음), uv run ruff check .(통과), uv run pytest(84개 통과). 실제 앱을 강의 보기 탭으로 띄워 캡처: 상자 안에 안내 문구, '볼 영상' 옆에 개수 (영상이 있을 때 화면은 직접 확인 못 함). 실행 중이던 앱을 닫고 uv run lms-mate로 다시 켬

### 2026-12-07 06:43
- 요청: 강의 보기 수정 커밋(0.13.1) 후, 알림·캘린더 탭과 자료 받기가 끝날 때 나오는 글자 옆의 이모지 없애기
- 변경: gui/alerts_view.py 카드 제목 🎬⚠️📅, '없습니다 🎉', 결과 문구 📱📅⚠️ 삭제. alerts.py 남은 시간 '(⚠️ 즉시 필요!)' → '(즉시 필요!)'. jobs.py 자료 받기 끝 문구(📅 캘린더 생성 완료, 🔔 [마감 임박 긴급 알림] → [마감 임박 알림], 🎬 강의, ⚠️ 과제, 📱 핸드폰 알림)와 새로고침 결과의 ✔ 삭제. gui/app.py 진행 막대 아래 결과 '✔ 자료 받기 끝' → '자료 받기 끝'. 그대로 둔 것: 핸드폰 푸시 제목(📢⚠️), 설정 탭(📌⏱️⚠️🔔✅❌), 과제현황.md(⚠️✅❌), 진행 기록의 작업 시작 표시 ▶
- 확인: uv run ruff format .(59개 변경 없음), uv run ruff check .(통과), uv run pytest(84개 통과). 실제 앱을 알림·캘린더 탭으로 띄워 캡처: 이모지 없이 보임 (자료 받기를 실제로 돌려 끝 문구를 보지는 않음). 실행 중이던 앱을 닫고 uvw run lms-mate로 다시 켬 (0.13.1)

### 2026-12-07 06:49
- 요청: 설정 탭 이모지도 모두 없애고, 바로 위 알림·캘린더·자료 받기 이모지 삭제와 함께 커밋
- 변경: gui/settings_view.py의 📌⏱️⚠️🔔✅❌ 삭제 (알림 시점 안내, 알림 시간 공백 안내, 토픽 안내·테스트 알림 제목·발송 결과 문구). uv version --bump patch --no-sync로 0.13.1 → 0.13.2 (앱이 실행 중이라 lms-mate.exe가 잠겨 있어 --no-sync)
- 확인: uv run ruff format .(59개 변경 없음), uv run ruff check .(통과), uv run pytest(84개 통과). 실제 앱을 설정 탭으로 띄워 캡처: 이모지 없음 (테스트 알림 발송은 눌러 보지 않음)

### 2026-12-07 06:52
- 요청: 강의 보기에 출석 인정 기간이 지났지만 출석 못 한 영상도 보이게(회색으로 구분, 기간 안 영상보다 무조건 아래), '강의 보기 시작'만 누르면 그 영상은 안 보고 옆 '모든 영상 시청' 체크 시에만 보기, 완성하면 커밋·푸시
- 변경: saved_courses.py: PendingLecture에 expired 추가, list_unwatched_lectures(…, include_expired=False)가 True면 기간 안 영상(마감 순) 뒤에 기간이 지난 출석 X 영상(마감 순, expired=True)을 붙임. 기본 동작은 그대로(기간 안만). _pending_lecture → _unattended_lecture(기간 판단은 호출하는 쪽에서). gui/watch_view.py: 기간 지난 영상까지 읽어 맨 아래에 회색 글씨(ft.Colors.OUTLINE)와 '출석 기간 지남 MM-DD HH:MM'로 표시, '강의 보기 시작' 옆에 '모든 영상 시청 (기간 지난 영상 포함)' 체크박스(작업 중 막음), lectures_to_watch()가 체크 안 하면 기간 지난 영상을 뺌, 기간 안 영상이 없는데 체크 없이 시작하면 빨간 안내만 하고 시작 안 함, 개수 옆에 '출석 기간 지난 영상 N개', 기간 안 영상이 없으면 상자 맨 위에 '지금 출석 기간 안인 영상이 없습니다.'. 설명에 한 줄 추가. jobs.py: _check_attendance가 기간 안 영상만 출석을 다시 받아 세고, 기간 지난 영상은 '봤지만 출석에 반영 안 됨'만 알림(기간 지난 영상만 봤으면 브라우저 작업 없이 끝). watch의 영상별 출력에 '출석 기간 지남' 표시. 테스트 4개 추가(saved_courses 1, watch_view 2, jobs 1). uv version --bump minor --no-sync로 0.13.2 → 0.14.0
- 확인: uv run ruff format .(59개 변경 없음), uv run ruff check .(통과), uv run pytest(88개 통과). 실제 앱을 강의 보기 탭으로 띄워 캡처: 기간 안 영상 0개, 기간 지난 영상 12개가 회색·'출석 기간 지남'으로 보이고, 체크박스가 시작 버튼 옆에 있음. 기간 지난 영상을 실제로 재생해 보지는 않음 (LMS가 기간이 지난 영상 재생을 막는지는 확인 못 함)
- 결정: 기간이 지난 영상은 기본으로 보지 않고 '모든 영상 시청'을 체크했을 때만 기간 안 영상 다음에 본다 (봐도 출석에 반영되지 않으므로)

### 2026-12-08 01:40
- 요청: 핸드폰 알림(ntfy.sh)의 세 가지 문제 해결. ① PC가 켜져 있을 때만 알림이 감 ② 한글 제목을 헤더로 보내 깨질 수 있음 ③ 토픽이 공개라 짐작하기 쉬우면 남이 봄. 토픽은 기본 무작위 + QR로 쉽게 구독하고, 설정에서 직접 바꿀 수도 있게
- 변경: 새 ntfy.py: send_phone_push(JSON으로 https://ntfy.sh에 POST, priority 4, deliver_at·sequence_id로 예약), cancel_phone_push(DELETE /토픽/sequence_id), make_random_topic(lms-mate-+소문자·숫자 12자), topic_problem(쓸 수 없는 글자는 거부, 12자 미만은 경고), subscribe_link(ntfy://ntfy.sh/토픽), qr_png(segno). alerts.py: send_phone_push를 ntfy.py로 옮김, collect_pending_alerts에 max_ahead 추가, plan_phone_reminders(설정의 알림 시점마다 3일 안에 울릴 '마감 N시간 전' 알림, 최대 60개)와 sync_phone_reminders(~/.lms_mate/phone_schedule.json에 예약 기록. 새 예약 보내기, 필요 없어진 예약 취소, 토픽이 바뀌면 예전 토픽 예약 전부 취소 후 새 토픽으로, 알림이 꺼지면 모두 취소, 이미 울린 예약은 기록에서만 뺌). jobs.py: 자료 받기 끝과 새로고침 끝에 sync_phone_reminders. gui/alerts_view.py: '핸드폰 알림 보내기'에서도 예약 맞춤. gui/settings_view.py: 토픽이 비어 있으면 무작위 토픽을 만들어 저장, QR·앱 링크 표시, '새 무작위 토픽'·'토픽 복사' 버튼, 토픽 입력은 검사 후 쓸 수 있을 때만 저장, 알림 켜기·끄기 때 예약 맞춤. README 핸드폰 알림 안내 갱신. 테스트 tests/test_ntfy.py(6개), tests/test_phone_reminders.py(6개). 의존성 segno 추가
- 확인: uv run ruff format .(62개 변경 없음), uv run ruff check .(통과), uv run pytest(100개 통과). 설정 탭 객체를 만들어 QR PNG·링크 생성 확인. 개인 정보 없는 임시 무작위 토픽으로 실제 ntfy.sh에 보내 봄: 한글 제목 예약 메시지가 정한 시각으로 예약되고, 취소하면 message_delete로 지워짐. 앱 창을 띄워 화면을 보지는 않았고, 핸드폰(아이폰)으로 QR을 찍어 보는 것은 사용자가 할 예정
- 결정: QR 라이브러리는 segno(의존성 없음, PNG 바로 생성). QR 내용은 ntfy:// 앱 링크(안드로이드는 찍으면 바로 구독, 아이폰은 사용자가 찍어 확인 예정. 안 되면 토픽 복사로 대신). 알림 서비스는 ntfy.sh 유지

### 2026-12-08 01:47
- 요청: 맥에서 앱이 실행되지 않는 문제 확인, flet-desktop을 의존성에 추가
- 변경: 원인은 segno를 넣을 때 실행한 uv add가 잠금 파일에 없던 flet-desktop(Flet이 처음 실행할 때 스스로 설치하던 창 패키지)을 지운 것. Flet이 pip로 다시 설치하려다 uv 가상환경에 pip가 없어 실패함 (~/.lms_mate/gui.log). uv pip install flet-desktop==1.1.0으로 먼저 되살린 뒤, pyproject.toml의 flet>=1.1.0을 flet[desktop]>=1.1.0으로 바꿈 (uv.lock에 flet-desktop 추가)
- 확인: LMS_Mate.app을 열어 Flet 창 프로세스가 뜬 것 확인. uv sync 후에도 flet-desktop 1.1.0이 남아 있음. uv run ruff format .(62개 변경 없음), uv run ruff check .(통과), uv run pytest(100개 통과)
- 결정: flet은 flet[desktop]으로 적는다 (창 패키지가 uv sync·uv add 때 지워지지 않고, flet과 버전이 같이 맞춰지게)

### 2026-12-08 01:50
- 요청: 아이폰은 ntfy:// QR이 안 열리고 안드로이드는 됨. QR을 안드로이드용·아이폰용으로 나눠 QR 화면에서 단추로 바꾸기, QR은 처음부터 보이지 않고 'QR 보기'를 눌러야 보이기, 토픽은 비밀번호처럼 기본으로 가리고 보기 단추로 보이기
- 변경: ntfy.py에 web_link(https://ntfy.sh/토픽) 추가. gui/settings_view.py: 토픽 칸을 password=True·can_reveal_password=True로 가림, 'QR 보기'↔'QR 숨기기' 단추로 QR 상자(qr_box, 기본 숨김)를 보이고 숨김, QR 상자 안 안드로이드/아이폰 SegmentedButton(안드로이드: ntfy:// 앱 링크, 아이폰: 웹 주소)과 종류별 안내 문구, 토픽 복사 결과 문구에서 토픽을 뺌. alerts.py: 핸드폰 알림 결과 문구에서 토픽을 뺌. README 안내 갱신. 테스트 1개 추가(web_link)
- 확인: uv run ruff format .(62개 변경 없음), uv run ruff check .(통과), uv run pytest(101개 통과). 설정 탭 객체로 QR 상자 기본 숨김, 토픽 칸 가림, 아이폰 선택 시 웹 주소·안내로 바뀌는 것 확인. 앱을 다시 켜 실행 확인(화면 캡처는 안 함). 아이폰에서 웹 주소 QR을 찍어 보는 것은 아직 안 함
- 결정: 아이폰 QR은 ntfy 웹 주소(https://ntfy.sh/토픽)로 한다 (아이폰 ntfy 앱이 ntfy:// 링크를 열지 못함, 사용자가 확인)

### 2026-12-08 01:57
- 요청: '새 무작위 토픽'이 바로 바뀌면 핸드폰에서 다시 구독해야 하니 확인 창 띄우기, '토픽 복사'와 '새 무작위 토픽' 위치 바꾸기, 아이폰 QR로 연 화면에서 테스트 알림으로 토픽을 복사할 수 있게 하기
- 변경: gui/settings_view.py: '새 무작위 토픽'은 AlertDialog로 묻고 '새로 만들기'를 눌러야 바뀜, 바꾸면 sync_phone_reminders로 예약을 새 토픽으로 옮김. 단추 순서 QR 보기 → 토픽 복사 → 새 무작위 토픽. 아이폰용 QR을 열 때(또는 아이폰으로 바꿀 때) 토픽마다 한 번 'LMS Mate 구독용 토픽' 알림을 복사 버튼과 함께 보냄, '토픽 알림 다시 보내기' 단추(아이폰일 때만). 아이폰 안내 문구 갱신. ntfy.py: send_phone_push에 copy_text(ntfy copy 액션 버튼) 추가. README 갱신. 테스트 1개 추가
- 확인: uv run ruff format .(1개 정리), uv run ruff check .(통과), uv run pytest(102개 통과). 임시 무작위 토픽으로 ntfy.sh에 copy 액션을 보내 보니 받아 주고 poll 결과에 액션이 남음. ntfy 웹 앱 소스(GitHub)로 처음 연 토픽은 서버에 남은 알림을 불러오고 copy 액션을 복사 단추로 보여 줌을 확인. 앱 다시 켜 실행 확인. 확인 창과 아이폰 웹 화면은 직접 눈으로 보지 않음

### 2026-12-08 02:00
- 요청: 핸드폰 알림 개선 작업 커밋
- 변경: uv version --bump minor로 0.14.0 → 0.15.0, feat/ntfy-push-upgrade 브랜치에 커밋 (푸시는 안 함)
- 확인: uv run ruff format .(62개 변경 없음), uv run ruff check .(통과), uv run pytest(102개 통과)

### 2026-12-07 07:15
- 요청: 공지 일정 규칙의 약점 중 1(오전·오후 없는 '2시'를 새벽으로 읽음), 2('3시간'·'1:1'을 시각으로 읽음), 4(해가 바뀔 때 연도) 고치기, 추가할 키워드 제안 → 응시·기말·일시·기한 추가
- 변경: fix/notice-schedule-time 브랜치(main이 이미 병합돼 있어 새로 만듦). lms/parsing/schedules.py: 시간 정규식을 ':두 자리 분' / '-끝시' / '시 (N분|반)'으로 나누고 '시간'의 '시'는 제외, read_time()이 오전·오후 없는 1~7시를 오후로, '24:00'을 23:59로 읽음. guess_year()가 연도 없는 날짜를 기준일(본문의 작성일, 없으면 오늘)에서 6달 넘게 떨어지면 앞뒤 해로 봄. ref_year 인자를 today로 바꿈. 키워드에 '기말'·'응시' 추가, DATE_HINT_WORDS('일시'·'기한')가 있는 줄도 일정으로 보되 이름은 제목 키워드나 '일정'. lms/parsing/articles.py: find_posted_date() 추가(find_posted_month_day가 사용). 테스트 5개 추가(오후 추정, 시간 길이 제외, 24:00, 작성일 기준 연도, 일시·기한)
- 확인: uv run ruff format .(59개 변경 없음), uv run ruff check .(통과), uv run pytest(93개 통과). 받아 둔 공지 45개를 새 규칙으로 읽어 지금 공지일정.json과 비교: 기존 일정 9개는 그대로, 새로 4개(TOPCIT 응시 안내 08-31·09-08·10-10, 컴퓨터과학개론 기말 12-11 14:00). 공지일정.json은 다음 자료 받기 때 다시 만들어짐 (이번에 직접 바꾸지 않음)
- 결정: 오전·오후 없는 1~7시는 오후, 8~12시는 그대로. 연도 기준은 공지 작성일. '중간'·'신청'은 흔히 쓰는 말이라 키워드에서 뺌. '일시'·'기한'은 일정 이름에 쓰지 않음

### 2026-12-11 (0.15.1)
- 요청: 깃허브 main에 올라온 0.15.0(핸드폰 알림 예약 전송·QR)과 공지 일정 수정을 합쳐 0.15.1로 올리기
- 변경: fix/notice-schedule-time 브랜치를 origin/main(0.15.0)으로 빨리 감기(fast-forward)한 뒤 공지 일정 수정을 다시 얹음. 겹친 곳은 AI_LOG.md·plan.md 맨 아래 추가분뿐이라 두 쪽을 다 남김(0.15.0 기록 다음에 공지 일정 기록). uv sync로 0.15.0의 새 의존성 segno 설치. uv version --bump patch로 0.15.0 → 0.15.1
- 확인: uv run ruff format .(62개 변경 없음), uv run ruff check .(통과), uv run pytest(107개 통과)

### 2026-12-11 09:25
- 요청: 발표 시연에서 쓸 공지사항·영상 강의 등 예시 JSON 파일 만들기
- 변경: demo/make_demo_data.py 새로 만듦. 실행 시각 기준으로 마감 날짜를 정해 demo/LMS_Mate_Demo_Data/에 가짜 과목 4개(자료구조·웹프로그래밍·대학영어·비교과 특강)의 data.json·assignments.json·공지일정.json·공지사항/본문.md·출석현황.md·과제현황.md를 만듦 (마감 임박 영상, 기간 지난 영상, 출석 대상 아닌 영상, 미제출 과제, 시험·휴강·발표 공지 포함). 링크는 가짜 번호. 앱 코드는 바꾸지 않음
- 확인: 생성 후 list_saved_courses·list_unwatched_lectures·collect_pending_alerts로 읽어 과목 4개, 볼 영상 5개+기간 지난 영상 1개, 알림 강의 3·과제 3·공지 3개가 나옴을 확인. uv run ruff format .(73개 변경 없음), uv run ruff check .(통과), uv run pytest(102개 통과). 앱 화면에 띄워 보지는 않음

### 2026-12-11 09:35
- 요청: 예시 데이터를 만들어도 앱에 안 보이는 문제
- 변경: 원인은 ~/.lms_mate/settings.json의 저장 위치가 그대로 LMS_Mate_Data였던 것 (앱 코드 문제 아님). demo/make_demo_data.py가 데이터를 만든 뒤 load_settings/save_settings로 저장 위치를 예시 폴더로 바꾸고, 원래대로는 설정 탭 '기본 폴더로'로 돌린다고 안내하게 함
- 확인: 스크립트 실행 후 settings.json의 save_dir가 demo/LMS_Mate_Demo_Data로 바뀐 것 확인. uv run ruff format .(1개 정리), uv run ruff check .(통과), uv run pytest(102개 통과). 앱 화면은 직접 보지 않음

### 2026-12-11 09:45
- 요청: 시연용 예시 자료를 포함해 브랜치를 새로 만들어 올리기
- 변경: origin/main(0.15.1)에서 chore/demo-data 브랜치를 만들고 demo/make_demo_data.py와 생성된 demo/LMS_Mate_Demo_Data/, AI_LOG.md를 커밋해 푸시. AI_LOG.md는 main의 새 기록 뒤에 이번 기록을 이어 붙여 충돌 정리. 'Claude outputs/'(발표 pptx)는 넣지 않음. 앱 코드가 아니라 버전은 안 올림
- 확인: uv run ruff format .(73개 변경 없음), uv run ruff check .(통과), uv run pytest(107개 통과), 예시 데이터 다시 생성 성공
