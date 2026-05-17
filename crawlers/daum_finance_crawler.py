"""
다음 금융 종목토론 크롤러
API: https://finance.daum.net/api/discussions/A{code}?page={page}&perPage=20&sort=latest
"""
from datetime import datetime
from typing import Dict, Generator, List

from .base_crawler import BaseCrawler

API_BASE  = "https://finance.daum.net/api/discussions"
REFERER   = "https://finance.daum.net/"


class DaumFinanceCrawler(BaseCrawler):

    PLATFORM = "daum"

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.session.headers.update({
            "Referer":        REFERER,
            "Accept":         "application/json, text/plain, */*",
            "Accept-Language":"ko-KR,ko;q=0.9",
            "Origin":         "https://finance.daum.net",
        })

    # ──────────────────────────────────────────
    # 공개 API
    # ──────────────────────────────────────────

    def crawl_stock(
        self,
        code: str,
        name: str = "",
        max_pages: int = 50,
    ) -> Generator[List[Dict], None, None]:
        """한 종목의 다음금융 토론 페이지를 yield."""
        self.logger.info("다음금융 [%s %s] 크롤링 시작", code, name)
        url = f"{API_BASE}/A{code}"

        for page in range(1, max_pages + 1):
            try:
                data = self._fetch_page(url, page)
            except Exception as e:
                self.logger.error("[%s] page %d 오류: %s", code, page, e)
                break

            if not data:
                break

            posts = self._parse(data, code, name)
            if not posts:
                break

            yield posts
            self.logger.debug("[%s] page %d → %d건", code, page, len(posts))

            if not data.get("hasNext", False):
                break

    # ──────────────────────────────────────────
    # 내부 메서드
    # ──────────────────────────────────────────

    def _fetch_page(self, url: str, page: int) -> dict:
        resp = self.get(
            url,
            params={"page": page, "perPage": 30, "sort": "latest"},
        )
        return resp.json()

    def _parse(self, data: dict, code: str, name: str) -> List[Dict]:
        items = data.get("data", [])
        posts = []
        for item in items:
            post_id = str(item.get("id", ""))
            posts.append({
                "platform":       self.PLATFORM,
                "post_id":        f"daum_{code}_{post_id}",
                "stock_code":     code,
                "stock_name":     name,
                "gallery_id":     None,
                "title":          item.get("title", ""),
                "content":        item.get("content", ""),
                "author":         item.get("nicknameOrName") or item.get("userId", ""),
                "post_date":      item.get("createdAt", ""),
                "views":          self.safe_int(item.get("viewCount", 0)),
                "likes":          self.safe_int(item.get("likeCount", 0)),
                "dislikes":       self.safe_int(item.get("dislikeCount", 0)),
                "comments_count": self.safe_int(item.get("commentCount", 0)),
                "url":            f"https://finance.daum.net/discussions/A{code}/{post_id}",
                "crawled_at":     datetime.utcnow(),
            })
        return posts
