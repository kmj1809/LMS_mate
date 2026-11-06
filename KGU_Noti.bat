@echo off
chcp 65001 >nul
rem KGU_Noti GUI 실행기 (윈도우). 더블클릭하면 이 폴더에서 `uv run kgu-noti-gui`를 실행한다.
rem 이 파일은 프로젝트 폴더 바로 안에 있어야 한다. 바탕화면에는 "바로 가기"를 만들어 두면 된다.

cd /d "%~dp0"

rem uvw: 검은 명령 창 없이 실행하는 uv (윈도우 전용). 없으면 uv를 최소화 창으로 실행한다.
where uvw >nul 2>&1
if %errorlevel%==0 (
    start "" uvw run kgu-noti-gui
    exit /b 0
)
if exist "%USERPROFILE%\.local\bin\uvw.exe" (
    start "" "%USERPROFILE%\.local\bin\uvw.exe" run kgu-noti-gui
    exit /b 0
)
where uv >nul 2>&1
if %errorlevel%==0 (
    start "" /min uv run kgu-noti-gui
    exit /b 0
)

echo uv를 찾을 수 없습니다. README의 "처음 설정하기"대로 uv를 먼저 설치하세요.
pause
