"""
팍스넷 주식 게시판 크롤러
URL: https://www.paxnet.co.kr/stock/forum/list
"""
import re
from datetime import datetime
from typing import Dict, Generator, List

from bs4 import BeautifulSoup

from .base_crawler import BaseCrawler

BASE_URL = "https://www.paxnet.co.kr"
BOARD_URL = f"{BASE_URL}/stock/forum/list"
REFERER = f"{BASE_URL}/"


class PaxnetCrawler(BaseCrawler):

    PLATFORM = "paxnet"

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
        self.logger.info("팍스넷 게시판 크롤링 시작")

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
        resp = self.get(BOARD_URL, params={"page": page})
        soup = BeautifulSoup(resp.text, "lxml")

        posts = []
        # 팍스넷 게시판 테이블 파싱 (구조가 바뀔 수 있음)
        for row in soup.select("table.board-list tr, ul.board-list li, div.post-item"):
            a_tag = row.find("a", href=True)
            if not a_tag:
                continue

            href = a_tag["href"]
            title = a_tag.get_text(strip=True)
            if not title:
                continue

            post_id_m = re.search(r"/(\d+)(?:\?|$|/)", href)
            post_id = post_id_m.group(1) if post_id_m else href

            author_tag = row.select_one(".writer, .author, .nick")
            date_tag = row.select_one(".date, .time, .reg_date")
            view_tag = row.select_one(".view, .cnt, .hit")

            posts.append({
                "platform":       self.PLATFORM,
                "post_id":        f"paxnet_{post_id}",
                "stock_code":     None,
                "stock_name":     None,
                "gallery_id":     None,
                "title":          title,
                "content":        "",
                "author":         author_tag.get_text(strip=True) if author_tag else "",
                "post_date":      date_tag.get_text(strip=True) if date_tag else "",
                "views":          self.safe_int(view_tag.get_text(strip=True)) if view_tag else 0,
                "likes":          0,
                "dislikes":       0,
                "comments_count": 0,
                "url":            href if href.startswith("http") else BASE_URL + href,
                "crawled_at":     datetime.utcnow(),
            })

        return posts
