"""프로그램 전체에서 쓰는 주소와 경로 설정."""

from pathlib import Path

# 경기대학교 LMS 주소
LMS_BASE_URL = "https://lms.kyonggi.ac.kr"

# 강의계획서가 있는 학사시스템(kutis) 주소
SYLLABUS_HOST = "kutis.kyonggi.ac.kr"

# 프로젝트 폴더 (이 파일 위치: <프로젝트>/src/lms_mate/config.py)
PROJECT_DIR = Path(__file__).resolve().parents[2]

# 내려받은 자료를 저장할 기본 폴더: <프로젝트>/LMS_Mate_Data/<과목명>_<교수명>/{공지사항, 강의계획서, 자료}/
# 개인 수업 자료이므로 .gitignore로 커밋에서 제외한다.
DEFAULT_SAVE_DIR = PROJECT_DIR / "LMS_Mate_Data"

# 로그인 세션(쿠키)을 저장하는 파일. 비밀번호와 같은 수준으로 민감하므로 저장소 밖에 둔다.
STATE_FILE = Path.home() / ".lms_mate" / "state.json"

# LMS 로그인 페이지 (자동 로그인이 아이디·비밀번호를 입력하는 곳)
LMS_LOGIN_URL = f"{LMS_BASE_URL}/login/index.php"

# 프로그램 설정 파일 (로그인 방식 등). 설정 화면에서 바꾼 값이 저장된다.
SETTINGS_FILE = Path.home() / ".lms_mate" / "settings.json"

# 자동 로그인 계정 파일. 아이디만 들어 있고, 이 파일이 있으면 계정이 저장된 것이다.
# 비밀번호는 여기 두지 않고 운영체제 보관함(맥: 키체인, 윈도우: 자격 증명 관리자)에 둔다.
AUTO_LOGIN_FILE = Path.home() / ".lms_mate" / "auto_login.json"

# 운영체제 보관함에 비밀번호를 저장할 때 쓰는 이름
KEYRING_SERVICE = "lms-mate"

# 자동 로그인 버튼을 누른 뒤 로그인 페이지를 벗어나기까지 기다리는 최대 시간(밀리초)
LOGIN_TIMEOUT_MS = 30_000

# 학교 서버에 부담을 주지 않도록 요청 사이에 쉬는 시간(초)
REQUEST_DELAY_SECONDS = 0.5

# 게시판 목록을 최대 몇 페이지까지 넘겨 볼지
MAX_BOARD_PAGES = 30

# 페이지 하나를 여는 데 기다리는 최대 시간(밀리초). LMS 첫 응답이 느릴 때가 있어 넉넉히 둔다.
PAGE_TIMEOUT_MS = 60_000

# True면 맥 시스템 프록시 설정을 무시하고 LMS에 바로 연결한다.
# 시스템에 응답 없는 프록시가 잡혀 있으면 Chromium이 그 프록시를 따라가다 타임아웃이 나기 때문.
# 프록시를 꼭 거쳐야 하는 네트워크(일부 기관 망 등)라면 False로 바꾼다.
BYPASS_SYSTEM_PROXY = True

# 파일 하나를 받는 데 기다리는 최대 시간(밀리초). 큰 PPT·PDF를 위해 페이지보다 길게 둔다.
DOWNLOAD_TIMEOUT_MS = 180_000

# 받지 않을 파일 확장자. 강의 소개 영상 같은 동영상은 용량이 커서 기본으로 건너뛴다.
SKIP_FILE_EXTENSIONS = {".mp4", ".avi", ".mov", ".wmv", ".mkv", ".m4v"}
<<<<<<< HEAD
<<<<<<< HEAD
=======

# 스마트폰 캘린더 연동용 기본 iCalendar (.ics) 파일 경로
DEFAULT_CALENDAR_FILE = DEFAULT_SAVE_DIR / "lms_mate_calendar.ics"

# 공지사항 일정 파일명
NOTICES_SCHEDULES_FILENAME = "공지일정.json"

>>>>>>> b1bdca7 (first_try)
=======

# ---------- 강의 보기 (영상 자동 재생) ----------

# 강의 보기 때 브라우저 실행 옵션.
# - 소리를 끈다. (영상은 1배속 그대로 재생되고, 컴퓨터 스피커로만 소리가 안 나온다)
# - 창을 최소화해도 Chromium이 영상·타이머를 멈추거나 늦추지 않게 한다.
WATCH_BROWSER_ARGS = [
    "--mute-audio",
    "--disable-background-media-suspend",
    "--disable-renderer-backgrounding",
    "--disable-background-timer-throttling",
    "--disable-backgrounding-occluded-windows",
]

# 재생 상태를 몇 초마다 확인할지
WATCH_CHECK_SECONDS = 5

# 재생 위치가 이 시간(초) 동안 그대로면 재생 버튼을 다시 누른다
WATCH_STALL_SECONDS = 60

# 재생 위치가 이 시간(초) 동안 그대로면 그 영상은 포기하고 다음 영상으로 넘어간다
WATCH_GIVE_UP_SECONDS = 300

# 영상이 끝난 뒤 창을 닫기 전에 기다리는 시간(초). 마지막 진도가 학교 서버에 보고되게 한다.
WATCH_END_WAIT_SECONDS = 15
>>>>>>> fc56fd8d34a0124df9eee0dbb867c66c135d4187
