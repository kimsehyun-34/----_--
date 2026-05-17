"""
에펨코리아(FMKorea) 주식/경제 게시판 크롤러
URL: https://www.fmkorea.com/index.php?mid=stock
"""
import re
from datetime import datetime
from typing import Dict, Generator, List

from bs4 import BeautifulSoup

from .base_crawler import BaseCrawler

BASE_URL = "https://www.fmkorea.com"
REFERER  = f"{BASE_URL}/"

# FMKorea 경제/투자 관련 게시판
FM_BOARDS = {
    "stock":    "주식",
    "economy":  "경제",
    "finance":  "재테크",
}


class FMKoreaCrawler(BaseCrawler):

    PLATFORM = "fmkorea"

    def __init__(self, **kwargs):
        # FMKorea는 빠른 반복 요청 차단 — 딜레이를 길게 설정
        kwargs.setdefault("delay", 2.5)
        super().__init__(**kwargs)
        self.session.headers.update({
            "Referer":          REFERER,
            "Accept":           "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
            "Accept-Language":  "ko-KR,ko;q=0.9,en-US;q=0.8,en;q=0.7",
            "Accept-Encoding":  "gzip, deflate, br",
            "Connection":       "keep-alive",
            "Upgrade-Insecure-Requests": "1",
            "Sec-Fetch-Dest":   "document",
            "Sec-Fetch-Mode":   "navigate",
            "Sec-Fetch-Site":   "same-origin",
        })
        # 첫 요청으로 세션 쿠키 획득
        try:
            self.session.get(BASE_URL, timeout=10)
        except Exception:
            pass

    # ──────────────────────────────────────────
    # 공개 API
    # ──────────────────────────────────────────

    def crawl_board(
        self,
        board_id: str = "stock",
        max_pages: int = 100,
    ) -> Generator[List[Dict], None, None]:
        self.logger.info("FMKorea [%s] 크롤링 시작", board_id)

        for page in range(1, max_pages + 1):
            try:
                posts = self._parse_list_page(board_id, page)
            except Exception as e:
                self.logger.error("[%s] page %d 오류: %s", board_id, page, e)
                break

            if not posts:
                break

            yield posts
            self.logger.debug("[%s] page %d → %d건", board_id, page, len(posts))

    # ──────────────────────────────────────────
    # 내부 메서드
    # ──────────────────────────────────────────

    def _parse_list_page(self, board_id: str, page: int) -> List[Dict]:
        # 페이지마다 세션 갱신 (FMKorea 반복 차단 우회)
        if page > 1:
            try:
                self.session = self._make_session()
                self.session.headers.update({
                    "Referer":         REFERER,
                    "Accept-Language": "ko-KR,ko;q=0.9",
                })
                self.session.get(BASE_URL, timeout=10)
            except Exception:
                pass

        resp = self.get(
            f"{BASE_URL}/index.php",
            params={"mid": board_id, "page": page},
        )
        soup = BeautifulSoup(resp.text, "lxml")

        table = soup.select_one("table.bd_lst")
        if not table:
            return []

        posts = []
        for tr in table.select("tbody tr"):
            # 공지/광고 제외
            tr_class = " ".join(tr.get("class", []))
            if "notice" in tr_class or "ad" in tr_class:
                continue

            title_td = tr.select_one("td.title")
            if not title_td:
                continue

            a_tag = title_td.select_one("a[href]")
            if not a_tag:
                continue

            title = a_tag.get_text(strip=True)
            href = a_tag.get("href", "")

            # FMKorea 포스트 ID (예: /6455944248)
            post_id_m = re.search(r"/(\d{8,})", href)
            post_id = post_id_m.group(1) if post_id_m else href.strip("/")

            tds = tr.find_all("td")
            author = ""
            date_str = ""
            views = 0
            likes = 0

            author_td = tr.select_one("td.author")
            if author_td:
                a_author = author_td.find("a")
                author = (a_author or author_td).get_text(strip=True)

            # td 순서: cate / title / author / 날짜 / 조회 / 추천
            if len(tds) >= 4:
                date_str = tds[3].get_text(strip=True)
            if len(tds) >= 5:
                views = self.safe_int(tds[4].get_text(strip=True))
            if len(tds) >= 6:
                likes = self.safe_int(tds[5].get_text(strip=True))

            full_url = href if href.startswith("http") else BASE_URL + href

            posts.append({
                "platform":       self.PLATFORM,
                "post_id":        f"fm_{board_id}_{post_id}",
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
                "comments_count": 0,
                "url":            full_url,
                "crawled_at":     datetime.utcnow(),
            })

        return posts
