"""브라우저 안에서 실행하는 JavaScript 모음 (page.evaluate에 넘긴다)."""

# 페이지의 모든 링크를 PageLink(parsing/links.py) 형태로 모은다.
# in_course: 과목 본문(#region-main)의 주차 영역 안에 있는 링크인지.
#   왼쪽 메뉴에도 'KG-MOOC 공지사항'처럼 학교 전체 게시판 링크가 있어서 이것으로 구분한다.
# file_type: 자료 아이콘 주소(.../f/pdf-24, .../f/powerpoint-24)에서 읽은 파일 종류.
COLLECT_LINKS = r"""
() => Array.from(document.querySelectorAll('a[href]')).map(a => {
  const inCourse = !!a.closest('#region-main li.section');
  const section = a.closest('li.section, [id^="section-"]');
  let sectionName = '';
  if (section) {
    const nameEl = section.querySelector('.sectionname');
    sectionName = nameEl ? nameEl.textContent : (section.getAttribute('aria-label') || '');
  }
  const icon = a.querySelector('img.activityicon');
  const typeMatch = icon ? (icon.getAttribute('src') || '').match(/\/f\/([a-z]+)-\d+/) : null;
  let text = a.innerText || '';
  const instance = a.querySelector('.instancename');
  if (instance) {
    // Moodle은 화면에 안 보이는 ' 파일' 같은 설명을 이름 뒤에 붙여 두므로 지운다.
    const copy = instance.cloneNode(true);
    copy.querySelectorAll('.accesshide').forEach(e => e.remove());
    text = copy.textContent || '';
  }
  return { href: a.href, text: text.trim(), section: sectionName.trim(),
           in_course: inCourse, file_type: typeMatch ? typeMatch[1] : '' };
})
"""

# 과목 페이지 상단의 과목명 (예: '자료구조 (AB123_0001)')
COURSE_NAME = """
() => {
  const el = document.querySelector('.coursename h1');
  return el ? el.innerText : document.title;
}
"""

# 메인 화면의 과목 카드에서 (과목 링크, 교수명)을 모은다.
COURSE_CARDS = """
() => Array.from(document.querySelectorAll('a.course_link')).map(a => {
  const prof = a.querySelector('.prof');
  return { href: a.href, professor: prof ? prof.innerText.trim() : '' };
})
"""

# 게시글 본문 영역의 글자 (앞쪽 선택자일수록 우선)
ARTICLE_TEXT = """
() => {
  for (const selector of ['.ubboard_view', '.board_view', '#region-main', '[role="main"]']) {
    const el = document.querySelector(selector);
    if (el) return el.innerText;
  }
  return document.body.innerText;
}
"""
