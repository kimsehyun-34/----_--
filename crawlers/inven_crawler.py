"""
인벤 주식/재테크 게시판 크롤러
URL: https://www.inven.co.kr/board/economy/stock
"""
import re
from datetime import datetime
from typing import Dict, Generator, List

from bs4 import BeautifulSoup

from .base_crawler import BaseCrawler

BOARD_URL = "https://www.inven.co.kr/board/economy/stock"
REFERER   = "https://www.inven.co.kr/"


class InvenCrawler(BaseCrawler):

    PLATFORM = "inven"

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.session.headers.update({
            "Referer":        REFERER,
            "Accept-Language":"ko-KR,ko;q=0.9",
        })

    # ──────────────────────────────────────────
    # 공개 API
    # ──────────────────────────────────────────

    def crawl_board(
        self,
        max_pages: int = 100,
    ) -> Generator[List[Dict], None, None]:
        self.logger.info("인벤 주식게시판 크롤링 시작")

        for page in range(1, max_pages + 1):
            try:
                posts = self._parse_list_page(page)
            except Exception as e:
                self.logger.error("page %d 오류: %s", page, e)
                break

            if not posts:
                break

            yield posts
            self.logger.debug("page %d → %d건", page, len(posts))

    # ──────────────────────────────────────────
    # 내부 메서드
    # ──────────────────────────────────────────

    def _parse_list_page(self, page: int) -> List[Dict]:
        resp = self.get(BOARD_URL, params={"p": page, "iskin": "", "mskin": ""})
        soup = BeautifulSoup(resp.text, "lxml")

        posts = []
        # 인벤 게시판 리스트 테이블
        for tr in soup.select("table#board-list tbody tr, table.board-list tbody tr"):
            tds = tr.find_all("td")
            if len(tds) < 3:
                continue

            # 제목 컬럼 찾기
            title_td = tr.select_one("td.subject, td.tit, td.title")
            if not title_td:
                continue

            a_tag = title_td.find("a", href=True)
            if not a_tag:
                continue

            title = a_tag.get_text(strip=True)
            href = a_tag["href"]
            post_id_m = re.search(r"(\d{5,})", href)
            post_id = post_id_m.group(1) if post_id_m else href

            author = ""
            author_td = tr.select_one("td.user, td.nick, td.writer")
            if author_td:
                author = author_td.get_text(strip=True)

            date_str = ""
            date_td = tr.select_one("td.date, td.time")
            if date_td:
                date_str = date_td.get_text(strip=True)

            views = 0
            view_td = tr.select_one("td.view, td.hit, td.read")
            if view_td:
                views = self.safe_int(view_td.get_text(strip=True))

            likes = 0
            like_td = tr.select_one("td.recommend, td.like, td.up")
            if like_td:
                likes = self.safe_int(like_td.get_text(strip=True))

            full_url = href if href.startswith("http") else "https://www.inven.co.kr" + href

            posts.append({
                "platform":       self.PLATFORM,
                "post_id":        f"inven_{post_id}",
                "stock_code":     None,
                "stock_name":     None,
                "gallery_id":     "stock",
                "title":          title,
                "content":        "",
                "author":         author,
                "post_date":      date_str,
                "views":          views,
                "likes":          likes,
                "dislikes":       0,
                "comments_count": 0,
                "url":            full_url,
                "crawled_at":     datetime.utcnow(),
            })

        return posts
