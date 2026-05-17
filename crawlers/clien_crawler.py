"""
클리앙 주식/재테크 게시판 크롤러
URL: https://www.clien.net/service/board/invest
"""
import re
from datetime import datetime
from typing import Dict, Generator, List

from bs4 import BeautifulSoup

from .base_crawler import BaseCrawler

REFERER = "https://www.clien.net/"

# 클리앙 재테크/주식 관련 게시판
BOARDS = {
    "cm_stock": "주식",
    "jirum":    "지름/재테크",
}


class ClienCrawler(BaseCrawler):

    PLATFORM = "clien"

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.session.headers.update({
            "Referer":        REFERER,
            "Accept-Language":"ko-KR,ko;q=0.9",
        })

    def crawl_board(
        self,
        board_id: str = "cm_stock",
        max_pages: int = 50,
    ) -> Generator[List[Dict], None, None]:
        self.logger.info("클리앙 [%s] 크롤링 시작", board_id)
        url = f"https://www.clien.net/service/board/{board_id}"

        for page in range(0, max_pages):   # 클리앙은 0-indexed
            try:
                posts = self._parse_list_page(url, board_id, page)
            except Exception as e:
                self.logger.error("page %d 오류: %s", page, e)
                break

            if not posts:
                break

            yield posts
            self.logger.debug("[%s] page %d → %d건", board_id, page, len(posts))

    def _parse_list_page(self, url: str, board_id: str, page: int) -> List[Dict]:
        resp = self.get(url, params={"po": page, "od": "T31", "category": "0"})
        soup = BeautifulSoup(resp.text, "lxml")

        posts = []
        for item in soup.select("div.list_item.symph_row"):
            # 제목 & href
            a_tag = item.select_one("a.list_subject")
            if not a_tag:
                continue

            title_span = a_tag.select_one("span.subject_fixed")
            title = (title_span or a_tag).get_text(strip=True)
            href = a_tag.get("href", "")

            # data-board-sn 이 가장 신뢰성 높은 post ID
            board_sn = item.get("data-board-sn", "")
            post_id = board_sn or re.search(r"/(\d+)(?:\?|$)", href)
            if isinstance(post_id, re.Match):
                post_id = post_id.group(1)

            # 닉네임
            nick = item.select_one("span.nickname span[title]")
            author = nick.get("title", "").strip() if nick else ""

            # 타임스탬프
            ts = item.select_one("span.timestamp")
            date_str = ts.get_text(strip=True) if ts else ""

            # 조회수
            hit = item.select_one("span.hit")
            views = self.safe_int(hit.get_text(strip=True)) if hit else 0

            # 공감수
            symph = item.select_one("div.list_symph span")
            likes = self.safe_int(symph.get_text(strip=True)) if symph else 0

            # 댓글수
            cmt = item.get("data-comment-count", "0")
            comments = self.safe_int(cmt)

            full_url = href if href.startswith("http") else "https://www.clien.net" + href

            posts.append({
                "platform":       self.PLATFORM,
                "post_id":        f"clien_{board_id}_{post_id}",
                "stock_code":     None,
                "stock_name":     None,
                "gallery_id":     board_id,
                "title":          title,
                "content":        "",
                "author":         author,
                "post_date":      date_str,
                "views":          views,
                "likes":          likes,
                "dislikes":       0,
                "comments_count": comments,
                "url":            full_url,
                "crawled_at":     datetime.utcnow(),
            })

        return posts
