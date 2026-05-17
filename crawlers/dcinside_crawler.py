"""
DCInside 주식 갤러리 크롤러
갤러리 목록: stock(국내주식), stockus(해외주식), kospi, etf, bitcoin
"""
import re
from datetime import datetime
from typing import Dict, Generator, List, Optional

from bs4 import BeautifulSoup

from .base_crawler import BaseCrawler

BOARD_LIST_URL = "https://gall.dcinside.com/board/lists/"
MGALL_LIST_URL = "https://gall.dcinside.com/mgallery/board/lists/"
BOARD_VIEW_URL = "https://gall.dcinside.com/board/view/"


class DCInsideCrawler(BaseCrawler):

    PLATFORM = "dcinside"

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.session.headers.update({
            "Referer":        "https://gall.dcinside.com/",
            "Accept":         "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language":"ko-KR,ko;q=0.8,en-US;q=0.5,en;q=0.3",
        })

    # ──────────────────────────────────────────
    # 공개 API
    # ──────────────────────────────────────────

    def crawl_gallery(
        self,
        gallery_id: str,
        gallery_name: str = "",
        max_pages: int = 200,
        fetch_content: bool = False,
        is_minor: bool = False,
    ) -> Generator[List[Dict], None, None]:
        """갤러리를 페이지 단위로 yield."""
        list_url = MGALL_LIST_URL if is_minor else BOARD_LIST_URL
        self.logger.info("DCInside [%s] 크롤링 시작", gallery_id)

        for page in range(1, max_pages + 1):
            try:
                posts = self._parse_list_page(
                    gallery_id, gallery_name, page, list_url, fetch_content
                )
            except Exception as e:
                self.logger.error("[%s] page %d 오류: %s", gallery_id, page, e)
                break

            if not posts:
                self.logger.info("[%s] page %d: 포스트 없음, 중단", gallery_id, page)
                break

            yield posts
            self.logger.debug("[%s] page %d → %d건", gallery_id, page, len(posts))

    # ──────────────────────────────────────────
    # 내부 메서드
    # ──────────────────────────────────────────

    def _parse_list_page(
        self,
        gallery_id: str,
        gallery_name: str,
        page: int,
        list_url: str,
        fetch_content: bool,
    ) -> List[Dict]:
        resp = self.get(list_url, params={"id": gallery_id, "page": page})
        soup = BeautifulSoup(resp.text, "lxml")

        tbody = soup.select_one("table.gall_list tbody")
        if not tbody:
            return []

        posts = []
        for tr in tbody.find_all("tr", class_="ub-content"):
            # 공지/광고 제외
            data_type = tr.get("data-type", "")
            if "icon_notice" in data_type or "icon_ad" in data_type:
                continue

            no = tr.get("data-no", "")
            if not no:
                continue

            title_td = tr.select_one("td.gall_tit a")
            if not title_td:
                continue

            title = title_td.get_text(strip=True)

            # 댓글 수 파싱
            reply_tag = tr.select_one("td.gall_tit em.reply_num")
            comments = 0
            if reply_tag:
                comments = self.safe_int(
                    re.sub(r"[\[\]]", "", reply_tag.get_text(strip=True))
                )

            writer_td = tr.select_one("td.gall_writer")
            author = ""
            if writer_td:
                nick = writer_td.select_one(".nickname")
                author = nick.get_text(strip=True) if nick else writer_td.get_text(strip=True)

            date_td = tr.select_one("td.gall_date")
            post_date = date_td.get("title", date_td.get_text(strip=True)) if date_td else ""

            views = self.safe_int(
                tr.select_one("td.gall_count").get_text(strip=True) if tr.select_one("td.gall_count") else "0"
            )
            likes = self.safe_int(
                tr.select_one("td.gall_recommend").get_text(strip=True) if tr.select_one("td.gall_recommend") else "0"
            )

            content = ""
            if fetch_content and no:
                content = self._fetch_content(gallery_id, no)

            post_url = f"{BOARD_VIEW_URL}?id={gallery_id}&no={no}"
            posts.append({
                "platform":       self.PLATFORM,
                "post_id":        f"dc_{gallery_id}_{no}",
                "stock_code":     None,
                "stock_name":     None,
                "gallery_id":     gallery_id,
                "title":          title,
                "content":        content,
                "author":         author,
                "post_date":      post_date,
                "views":          views,
                "likes":          likes,
                "dislikes":       0,
                "comments_count": comments,
                "url":            post_url,
                "crawled_at":     datetime.utcnow(),
            })

        return posts

    def _fetch_content(self, gallery_id: str, no: str) -> str:
        try:
            resp = self.get(BOARD_VIEW_URL, params={"id": gallery_id, "no": no})
            soup = BeautifulSoup(resp.text, "lxml")
            write_div = soup.select_one("div.write_div")
            if write_div:
                return write_div.get_text(separator="\n", strip=True)
        except Exception as e:
            self.logger.debug("본문 가져오기 실패 [%s/%s]: %s", gallery_id, no, e)
        return ""
