"""주차별 강의자료 받기. (자료 하나짜리 링크와, 파일 여러 개가 든 폴더 모두)

저장: <과목>/자료/<주차>/파일들
"""

from pathlib import Path

from lms_mate.lms.client import LmsClient
from lms_mate.lms.parsing.links import PageLink, find_pluginfile_urls
from lms_mate.lms.parsing.materials import prefer_pdf_urls


def save_material(client: LmsClient, material: PageLink, folder: Path) -> None:
    """강의자료 링크 하나를 받는다. 이미 받은 자료는 건너뛴다."""
    if material.href in client.downloaded:
        return

    response = client.get(material.href)
    if not response.ok:
        print(f"  ! {material.text}: 응답 코드 {response.status}")
        return

    if "text/html" in response.headers.get("content-type", ""):
        # 자료 안내 페이지나 폴더가 열린 경우: 페이지 안의 실제 파일 링크를 받는다.
        file_urls = find_pluginfile_urls(response.text())
        if not file_urls:
            print(f"  ! {material.text}: 파일 링크를 찾지 못했습니다 ({material.href})")
            return
        # 폴더 안에 같은 이름의 PDF와 PPT가 함께 있으면 PDF만 받는다.
        for file_url in prefer_pdf_urls(file_urls):
            client.download_file(file_url, folder)
    else:
        # 보통은 링크가 바로 파일로 연결된다.
        client.save_response(response, folder)

    client.downloaded.add(material.href)
