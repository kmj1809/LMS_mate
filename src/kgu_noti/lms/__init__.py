"""경기대학교 LMS 접속과 자료 수집 (plan.md 기능 1).

- browser.py, auth.py: 브라우저 실행 설정, 로그인
- client.py: 페이지 열기·파일 받기 등 공통 동작
- fetcher.py: 전체 흐름 (과목 목록 → 과목별 수집)
- collectors/: 강의계획서·공지사항·강의자료를 각각 받는 코드
- parsing/: 브라우저 없이 동작하는 순수 함수 (테스트 대상)
"""
