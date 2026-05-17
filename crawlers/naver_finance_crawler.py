"""
네이버 금융 종목토론실 크롤러
URL: https://finance.naver.com/item/board.naver?code={code}&page={page}
"""
import re
from datetime import datetime
from typing import Dict, Generator, List, Optional

from bs4 import BeautifulSoup

from .base_crawler import BaseCrawler

BASE_URL = "https://finance.naver.com/item/board.naver"
POST_URL = "https://finance.naver.com/item/board_read.naver"
REFERER  = "https://finance.naver.com"


class NaverFinanceCrawler(BaseCrawler):

    PLATFORM = "naver"

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.session.headers.update({
            "Referer": REFERER,
            "Accept-Language": "ko-KR,ko;q=0.9,en-US;q=0.8,en;q=0.7",
        })

    # ──────────────────────────────────────────
    # 공개 API
    # ──────────────────────────────────────────

    def crawl_stock(
        self,
        code: str,
        name: str = "",
        max_pages: int = 50,
        fetch_content: bool = False,
    ) -> Generator[List[Dict], None, None]:
        """
        한 종목의 종목토론실을 페이지 단위로 yield.
        각 yield 는 List[dict] 형태의 포스트 목록.
        """
        self.logger.info("네이버 [%s %s] 크롤링 시작", code, name)
        last_page = self._get_last_page(code)
        if last_page:
            max_pages = min(max_pages, last_page)

        for page in range(1, max_pages + 1):
            try:
                posts = self._parse_list_page(code, name, page, fetch_content)
            except Exception as e:
                self.logger.error("[%s] page %d 파싱 오류: %s", code, page, e)
                break

            if not posts:
                break

            yield posts
            self.logger.debug("[%s] page %d → %d건", code, page, len(posts))

    # ──────────────────────────────────────────
    # 내부 메서드
    # ──────────────────────────────────────────

    def _get_last_page(self, code: str) -> Optional[int]:
        try:
            resp = self.get(BASE_URL, params={"code": code, "page": 1})
            soup = BeautifulSoup(resp.text, "html.parser")
            pgRR = soup.select_one("td.pgRR a")
            if pgRR:
                m = re.search(r"page=(\d+)", pgRR["href"])
                if m:
                    return int(m.group(1))
        except Exception as e:
            self.logger.warning("[%s] 마지막 페이지 조회 실패: %s", code, e)
        return None

    def _parse_list_page(
        self, code: str, name: str, page: int, fetch_content: bool
    ) -> List[Dict]:
        resp = self.get(BASE_URL, params={"code": code, "page": page})
        soup = BeautifulSoup(resp.text, "html.parser")

        table = soup.find("table", class_="type2")
        if not table:
            return []

        posts = []
        for tr in table.find_all("tr"):
            tds = tr.find_all("td")
            if len(tds) < 5:
                continue

            # 광고/공지 행 제외
            if tr.get("class") and "thead" in tr.get("class", []):
                continue

            title_td = tds[1]
            a_tag = title_td.find("a")
            if not a_tag:
                continue

            title = a_tag.get_text(strip=True)
            href = a_tag.get("href", "")
            aid_m = re.search(r"aID=(\d+)", href)
            post_id = aid_m.group(1) if aid_m else href

            content = ""
            if fetch_content and post_id:
                content = self._fetch_content(code, post_id)

            posts.append({
                "platform":      self.PLATFORM,
                "post_id":       f"naver_{code}_{post_id}",
                "stock_code":    code,
                "stock_name":    name,
                "title":         title,
                "content":       content,
                "author":        tds[2].get_text(strip=True),
                "post_date":     tds[0].get_text(strip=True),
                "views":         self.safe_int(tds[3].get_text(strip=True)),
                "likes":         self.safe_int(tds[4].get_text(strip=True)),
                "dislikes":      0,
                "comments_count": 0,
                "url":           f"https://finance.naver.com{href}",
                "crawled_at":    datetime.utcnow(),
            })

        return posts

    def _fetch_content(self, code: str, aid: str) -> str:
        try:
            resp = self.get(POST_URL, params={"code": code, "aID": aid})
            soup = BeautifulSoup(resp.text, "html.parser")
            body = soup.find("div", id="body") or soup.find("td", class_="view_cnt")
            return body.get_text(separator="\n", strip=True) if body else ""
        except Exception:
            return ""
