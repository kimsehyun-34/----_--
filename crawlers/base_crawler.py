import logging
import random
import time
from typing import Optional

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from config.settings import USER_AGENTS, CRAWL_DELAY

logger = logging.getLogger(__name__)


class BaseCrawler:
    """모든 크롤러의 공통 기반 클래스."""

    PLATFORM = "base"

    def __init__(self, delay: float = CRAWL_DELAY):
        self.delay = delay
        self._last_request_time = 0.0
        self.session = self._make_session()
        self.logger = logging.getLogger(self.__class__.__name__)

    # ──────────────────────────────────────────
    # Session 초기화
    # ──────────────────────────────────────────

    def _make_session(self) -> requests.Session:
        session = requests.Session()
        retry = Retry(
            total=3,
            backoff_factor=1.5,
            status_forcelist=[429, 500, 502, 503, 504],
            allowed_methods=["GET", "POST"],
        )
        adapter = HTTPAdapter(max_retries=retry)
        session.mount("https://", adapter)
        session.mount("http://", adapter)
        self._rotate_ua(session)
        return session

    def _rotate_ua(self, session: Optional[requests.Session] = None):
        s = session or self.session
        s.headers.update({"User-Agent": random.choice(USER_AGENTS)})

    # ──────────────────────────────────────────
    # Rate-limited GET
    # ──────────────────────────────────────────

    def get(self, url: str, **kwargs) -> requests.Response:
        elapsed = time.time() - self._last_request_time
        wait = self.delay - elapsed
        if wait > 0:
            time.sleep(wait + random.uniform(0, 0.4))

        self._rotate_ua()
        try:
            resp = self.session.get(url, timeout=15, **kwargs)
            resp.raise_for_status()
        except requests.RequestException as e:
            self.logger.warning("GET 실패 [%s]: %s", url, e)
            raise
        finally:
            self._last_request_time = time.time()
        return resp

    def post(self, url: str, **kwargs) -> requests.Response:
        elapsed = time.time() - self._last_request_time
        wait = self.delay - elapsed
        if wait > 0:
            time.sleep(wait + random.uniform(0, 0.3))

        self._rotate_ua()
        try:
            resp = self.session.post(url, timeout=15, **kwargs)
            resp.raise_for_status()
        except requests.RequestException as e:
            self.logger.warning("POST 실패 [%s]: %s", url, e)
            raise
        finally:
            self._last_request_time = time.time()
        return resp

    # ──────────────────────────────────────────
    # 공통 유틸
    # ──────────────────────────────────────────

    @staticmethod
    def safe_int(value, default: int = 0) -> int:
        try:
            return int(str(value).replace(",", "").strip())
        except (ValueError, TypeError):
            return default
