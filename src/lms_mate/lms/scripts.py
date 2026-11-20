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
# 메인 화면의 과목 카드: 주소, 교수명, 과목 종류 라벨
# labels 예: ['교과', '학부'] (대학 수업), ['eClass', '비교과'] (기초 학습법 특강 같은 비교과)
COURSE_CARDS = """
() => Array.from(document.querySelectorAll('a.course_link')).map(a => {
  const prof = a.querySelector('.prof');
  const labels = Array.from(a.querySelectorAll('.course-label .label'))
    .map(label => label.innerText.trim()).filter(text => text);
  return { href: a.href, professor: prof ? prof.innerText.trim() : '', labels };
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

# 과목 첫 화면의 '진도현황' 칸: 주차별 출석 상태와 합계. 칸이 없는 과목이면 null.
# weeks: [{week: '4', status: '출석'}, ...]  ('-'는 출석 대상이 아닌 주차)
# counts: ['출석 3', '결석 1', '지각 0']
ATTENDANCE_SUMMARY = r"""
() => {
  const box = document.querySelector('.user_attendance_table');
  if (!box) return null;
  const weeks = Array.from(box.querySelectorAll('li.attendance_section')).map(li => {
    const copy = li.cloneNode(true);
    const number = copy.querySelector('.sname');
    const week = number ? number.textContent.trim() : '';
    if (number) number.remove();  // 남은 글자가 상태(출석·결석·지각·-)
    return { week, status: copy.textContent.trim() };
  });
  const counts = Array.from(box.querySelectorAll('.att_count p'))
    .map(p => p.textContent.replace(/\s+/g, ' ').trim());
  return { weeks, counts };
}
"""

# 과목 첫 화면의 영상 강의 전부 (콘텐츠제작도구 xncommons, 동영상 vod). 출석 대상이 아닌 영상도 포함.
# [{section: '4주차 [9월22일 - 9월28일]', title: '입문4',
#   url: '.../mod/xncommons/view.php?id=...',       (영상 페이지)
#   viewer_url: '.../mod/xncommons/viewer.php?i=...', (영상을 누르면 열리는 재생 창)
#   period: '2026-09-22 00:00:00 ~ 2026-09-27 23:59:59', length: '23:34'}, ...]
# 기간·길이는 영상 옆의 '출석인정기간 : <기간>, <길이>'에서 읽는다.
COURSE_VIDEOS = r"""
() => Array.from(document.querySelectorAll(
    '#region-main li.activity.modtype_xncommons, #region-main li.activity.modtype_vod'
  )).map(li => {
  const link = li.querySelector('.activityinstance a');
  const name = li.querySelector('.instancename');
  let title = '';
  if (name) {
    const copy = name.cloneNode(true);
    copy.querySelectorAll('.accesshide').forEach(e => e.remove());
    title = copy.textContent.trim();
  }
  const opener = link ? (link.getAttribute('onclick') || '').match(/window\.open\('([^']+)'/) : null;
  const period = li.querySelector('.displayoptions .text-ubstrap');
  const length = li.querySelector('.displayoptions .text-info');  // 예: ', 02:28:06'
  const section = li.closest('li.section');
  return {
    section: section ? (section.getAttribute('aria-label') || '').trim() : '',
    title,
    url: link ? link.href : '',
    viewer_url: opener ? opener[1] : '',
    period: period ? period.textContent.trim() : '',
    length: length ? length.textContent.replace(/^[\s,]+/, '').trim() : '',
  };
})
"""

# 학습진도현황 표: 출석부가 없는 과목(예: 기초 학습법 특강)의 같은 주소는 이 표로 열린다.
# (report/ubcompletion/progress.php -> user_progress.php, 2026-11-16 확인) 표가 없으면 null.
# 칸: [주제, 강의 자료, 출석인정 요구시간, 총 학습시간]. 출석 O/X 칸은 없다.
# 한 주제에 영상이 여러 개면 주제 칸이 여러 줄에 걸쳐(rowspan) 있어서, 칸이 3개인 줄은 앞 주제를 쓴다.
# 총 학습시간 칸 예: '27:59상세보기 (1)' -> 앞의 시간만, 아직 안 봤으면 빈 칸.
# [{week: '22', title: '2. 대학생을 위한 저작권 노트 2', required: '16:43', studied: '',
#   period: '2026-09-01 00:00:00 ~ 2026-11-29 23:59:00'}, ...]
LEARNING_PROGRESS = r"""
() => {
  const table = document.querySelector('table.user_progress');
  if (!table) return null;
  const rows = [];
  let week = '';
  for (const tr of table.querySelectorAll('tr')) {
    const cells = Array.from(tr.querySelectorAll('td'));
    if (cells.length === 0) continue;  // 머리글 줄
    if (cells.length === 4) week = cells.shift().textContent.trim();
    if (cells.length !== 3) continue;
    const title = cells[0].textContent.trim();
    if (!title) continue;
    const studied = (cells[2].textContent.match(/^\s*(\d+(?::\d+)+)/) || [])[1] || '';
    const button = cells[2].querySelector('button');
    const period = button ? (button.title || '').match(/\(([^()]*~[^()]*)\)\s*$/) : null;
    rows.push({
      week, title,
      required: cells[1].textContent.trim(),
      studied,
      period: period ? period[1].trim() : '',
    });
  }
  return rows;
}
"""

# 온라인출석부(report/ubcompletion) 표: 출석 대상 영상마다 한 줄. 표가 없으면 null.
# 한 주차에 영상이 여러 개면 주차 번호·주차 출석 칸이 여러 줄에 걸쳐(rowspan) 있어서,
# 칸이 6개인 줄에서 주차를 기억해 두고 칸이 4개인 다음 줄들에 이어 붙인다.
# 페이지 위쪽의 개인정보 표와 열람 기록(IP 주소) 표는 읽지 않는다.
LECTURE_PROGRESS = r"""
() => {
  const table = document.querySelector('table.user_progress_table');
  if (!table) return null;
  const rows = [];
  let week = '';
  for (const tr of table.querySelectorAll('tr')) {
    const cells = Array.from(tr.querySelectorAll('td'));
    if (cells.length === 0) continue;  // 머리글 줄
    if (cells.length === 6) {
      week = cells[0].textContent.trim();
      cells.shift();
      cells.pop();
    }
    // 이제 cells = [강의 자료, 출석인정 요구시간, 총 학습시간, 출석]
    const title = cells[0].textContent.trim();
    if (!title) continue;  // 영상이 없는 주차
    const button = cells[2].querySelector('button');
    // 버튼 title 예: '입문4 (2026-09-22 00:00:00 ~ 2026-09-27 23:59:59)'
    const period = button ? (button.title || '').match(/\(([^()]*~[^()]*)\)\s*$/) : null;
    rows.push({
      week, title,
      attended: cells[3].textContent.trim(),
      period: period ? period[1].trim() : '',
    });
  }
  return rows;
}
"""
<<<<<<< HEAD
=======

# 과목 첫 화면의 과제 목록 (#region-main li.activity.modtype_assign)
# [{section: '4주차', title: '과제 1', url: '.../mod/assign/view.php?id=...', info: '마감: 11월 15일'}]
COURSE_ASSIGNMENTS_FROM_PAGE = r"""
() => Array.from(document.querySelectorAll('#region-main li.activity.modtype_assign')).map(li => {
  const link = li.querySelector('.activityinstance a');
  const name = li.querySelector('.instancename');
  let title = '';
  if (name) {
    const copy = name.cloneNode(true);
    copy.querySelectorAll('.accesshide').forEach(e => e.remove());
    title = copy.textContent.trim();
  }
  const section = li.closest('li.section');
  const sectionName = section ? (section.getAttribute('aria-label') || '').trim() : '';
  const infoEl = li.querySelector('.activity_info, .displayoptions');
  const info = infoEl ? infoEl.textContent.trim() : '';
  return {
    section: sectionName,
    title,
    url: link ? link.href : '',
    info
  };
})
"""

# 과목의 과제 목록 페이지 (mod/assign/index.php?id=...)의 전체 과제 표
# rows: [{week: '4주차', title: '과제 1', url: '...', due_date: '2026-11-15 23:59', status: '제출 안 됨'}]
COURSE_ASSIGNMENTS_INDEX = r"""
() => {
  const table = document.querySelector('table.generaltable');
  if (!table) return [];
  const rows = [];
  let currentWeek = '';
  for (const tr of table.querySelectorAll('tbody tr')) {
    const cells = Array.from(tr.querySelectorAll('td'));
    if (cells.length === 0) continue;
    let cellIdx = 0;
    // 일부 Moodle 테마에서 주차가 첫 번째 열이고 rowspan이 있을 수 있음
    let weekText = currentWeek;
    if (cells.length >= 4) {
      const firstText = cells[0].textContent.trim();
      if (firstText.includes('주차') || /^\d+$/.test(firstText)) {
        weekText = firstText;
        currentWeek = firstText;
        cellIdx = 1;
      }
    }
    const nameCell = cells[cellIdx];
    const link = nameCell ? nameCell.querySelector('a') : null;
    const title = link ? link.textContent.trim() : (nameCell ? nameCell.textContent.trim() : '');
    const url = link ? link.href : '';
    
    // 마감일 열과 제출상태 열 찾기
    let dueDate = '';
    let status = '';
    if (cells.length > cellIdx + 1) {
      dueDate = cells[cellIdx + 1].textContent.trim();
    }
    if (cells.length > cellIdx + 2) {
      status = cells[cellIdx + 2].textContent.trim();
    }
    if (title) {
      rows.push({
        week: weekText,
        title,
        url,
        due_date: dueDate,
        status
      });
    }
  }
  return rows;
}
"""

# 과제 상세 페이지 (mod/assign/view.php?id=...)의 제출 상태 표 정보 읽기
ASSIGNMENT_DETAIL = r"""
() => {
  const result = { submitted: false, due_date: '', time_remaining: '', status_text: '' };
  const table = document.querySelector('.submissionstatustable, table.generaltable');
  if (!table) {
    const bodyText = document.body.innerText;
    result.submitted = bodyText.includes('제출 완료') || bodyText.includes('채점을 위해 제출됨') || bodyText.includes('Submitted for grading');
    return result;
  }
  for (const tr of table.querySelectorAll('tr')) {
    const th = tr.querySelector('th');
    const td = tr.querySelector('td');
    if (!th || !td) continue;
    const header = th.textContent.trim();
    const value = td.textContent.trim();
    if (header.includes('제출 여부') || header.includes('Submission status')) {
      result.status_text = value;
      result.submitted = value.includes('제출 완료') || value.includes('채점을 위해 제출됨') || value.includes('Submitted');
    } else if (header.includes('종료 일시') || header.includes('마감 일시') || header.includes('Due date')) {
      result.due_date = value;
    } else if (header.includes('남은 시간') || header.includes('Time remaining')) {
      result.time_remaining = value;
    }
  }
  return result;
}
"""

>>>>>>> b1bdca7 (first_try)
