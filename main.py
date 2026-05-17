"""
한국 주식 커뮤니티 통합 크롤러
사용법:
  python main.py                           # 전체 플랫폼 크롤링
  python main.py --platform naver daum     # 특정 플랫폼만
  python main.py --platform naver --max-pages 20
  python main.py --fetch-content           # 본문 포함 크롤링 (느림)
  python main.py --stocks top50            # 시가총액 상위 50개 종목
  python main.py --fresh                   # 기존 진행상황 무시하고 처음부터
  python main.py --list-platforms          # 지원 플랫폼 목록
"""
import argparse
import logging
import sys
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional

from tqdm import tqdm

# ── 경로 설정 (패키지 루트를 sys.path 에 추가) ──────────────────────────
sys.path.insert(0, str(Path(__file__).parent))

from config.settings import (
    DC_GALLERIES, LOG_DIR, MAX_PAGES,
    MAJOR_KOSPI_STOCKS, MAJOR_KOSDAQ_STOCKS,
)
from crawlers.naver_finance_crawler import NaverFinanceCrawler
from crawlers.dcinside_crawler import DCInsideCrawler
from crawlers.daum_finance_crawler import DaumFinanceCrawler
from crawlers.paxnet_crawler import PaxnetCrawler
from crawlers.inven_crawler import InvenCrawler
from crawlers.clien_crawler import ClienCrawler
from crawlers.fmkorea_crawler import FMKoreaCrawler
from storage.database import get_engine, save_posts_bulk, upsert_progress, get_post_count
from utils.krx_utils import get_all_stocks


# ──────────────────────────────────────────────────────────
# 로깅 설정
# ──────────────────────────────────────────────────────────

def setup_logging(verbose: bool = False):
    level = logging.DEBUG if verbose else logging.INFO
    log_file = LOG_DIR / f"crawl_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"

    fmt = "%(asctime)s [%(levelname)s] %(name)s: %(message)s"
    # 스트림 핸들러: UTF-8 강제 설정
    stream_handler = logging.StreamHandler(sys.stdout)
    stream_handler.stream.reconfigure(encoding="utf-8", errors="replace")
    file_handler = logging.FileHandler(log_file, encoding="utf-8")
    logging.basicConfig(level=level, format=fmt, handlers=[stream_handler, file_handler])
    # 외부 라이브러리 노이즈 줄이기
    for noisy in ("urllib3", "charset_normalizer", "requests"):
        logging.getLogger(noisy).setLevel(logging.WARNING)


logger = logging.getLogger("main")


# ──────────────────────────────────────────────────────────
# 플랫폼별 크롤러 실행
# ──────────────────────────────────────────────────────────

def run_naver(stocks: Dict[str, Dict], max_pages: int, fetch_content: bool):
    crawler = NaverFinanceCrawler()
    total_saved = 0

    with tqdm(total=len(stocks), desc="네이버 종목토론실", unit="종목") as pbar:
        for code, info in stocks.items():
            name = info["name"]
            pbar.set_postfix({"종목": f"{code} {name}"})
            saved = 0

            try:
                for page_posts in crawler.crawl_stock(
                    code, name, max_pages=max_pages, fetch_content=fetch_content
                ):
                    n = save_posts_bulk(page_posts)
                    saved += n
                    total_saved += n

                upsert_progress("naver", f"stock_{code}", status="done", total_posts=saved)
            except KeyboardInterrupt:
                raise
            except Exception as e:
                logger.error("[네이버 %s] 오류: %s", code, e)
                upsert_progress("naver", f"stock_{code}", status="error")

            pbar.update(1)

    logger.info("네이버 완료 - 저장: %d건", total_saved)
    return total_saved


def run_dcinside(max_pages: int, fetch_content: bool, galleries: Optional[List[str]] = None):
    crawler = DCInsideCrawler()
    total_saved = 0
    target_galleries = galleries or list(DC_GALLERIES.keys())

    with tqdm(total=len(target_galleries), desc="DCInside 갤러리", unit="갤러리") as pbar:
        for gid in target_galleries:
            ginfo = DC_GALLERIES.get(gid, (gid, False))
            gname, is_minor = (ginfo if isinstance(ginfo, tuple) else (ginfo, False))
            pbar.set_postfix({"갤러리": gname})
            saved = 0

            try:
                for page_posts in crawler.crawl_gallery(
                    gid, gname, max_pages=max_pages, fetch_content=fetch_content, is_minor=is_minor
                ):
                    n = save_posts_bulk(page_posts)
                    saved += n
                    total_saved += n

                upsert_progress("dcinside", f"gallery_{gid}", status="done", total_posts=saved)
            except KeyboardInterrupt:
                raise
            except Exception as e:
                logger.error("[DCInside %s] 오류: %s", gid, e)
                upsert_progress("dcinside", f"gallery_{gid}", status="error")

            pbar.update(1)

    logger.info("DCInside 완료 - 저장: %d건", total_saved)
    return total_saved


def run_daum(stocks: Dict[str, Dict], max_pages: int):
    crawler = DaumFinanceCrawler()
    total_saved = 0

    with tqdm(total=len(stocks), desc="다음금융 토론실", unit="종목") as pbar:
        for code, info in stocks.items():
            name = info["name"]
            pbar.set_postfix({"종목": f"{code} {name}"})
            saved = 0

            try:
                for page_posts in crawler.crawl_stock(code, name, max_pages=max_pages):
                    n = save_posts_bulk(page_posts)
                    saved += n
                    total_saved += n

                upsert_progress("daum", f"stock_{code}", status="done", total_posts=saved)
            except KeyboardInterrupt:
                raise
            except Exception as e:
                logger.error("[다음 %s] 오류: %s", code, e)
                upsert_progress("daum", f"stock_{code}", status="error")

            pbar.update(1)

    logger.info("다음금융 완료 - 저장: %d건", total_saved)
    return total_saved


def run_paxnet(max_pages: int):
    crawler = PaxnetCrawler()
    total_saved = 0
    try:
        for page_posts in tqdm(
            crawler.crawl_board(max_pages=max_pages),
            desc="팍스넷",
            unit="page",
        ):
            total_saved += save_posts_bulk(page_posts)
        upsert_progress("paxnet", "board_main", status="done", total_posts=total_saved)
    except KeyboardInterrupt:
        raise
    except Exception as e:
        logger.error("[팍스넷] 오류: %s", e)
        upsert_progress("paxnet", "board_main", status="error")

    logger.info("팍스넷 완료 - 저장: %d건", total_saved)
    return total_saved


def run_inven(max_pages: int):
    crawler = InvenCrawler()
    total_saved = 0
    try:
        for page_posts in tqdm(
            crawler.crawl_board(max_pages=max_pages),
            desc="인벤 주식게시판",
            unit="page",
        ):
            total_saved += save_posts_bulk(page_posts)
        upsert_progress("inven", "board_stock", status="done", total_posts=total_saved)
    except KeyboardInterrupt:
        raise
    except Exception as e:
        logger.error("[인벤] 오류: %s", e)

    logger.info("인벤 완료 - 저장: %d건", total_saved)
    return total_saved


def run_fmkorea(max_pages: int):
    crawler = FMKoreaCrawler()
    total_saved = 0
    for board_id in ["stock"]:
        try:
            for page_posts in tqdm(
                crawler.crawl_board(board_id=board_id, max_pages=max_pages),
                desc=f"FMKorea [{board_id}]",
                unit="page",
            ):
                total_saved += save_posts_bulk(page_posts)
            upsert_progress("fmkorea", f"board_{board_id}", status="done", total_posts=total_saved)
        except KeyboardInterrupt:
            raise
        except Exception as e:
            logger.error("[FMKorea %s] 오류: %s", board_id, e)

    logger.info("FMKorea 완료 - 저장: %d건", total_saved)
    return total_saved


def run_clien(max_pages: int):
    crawler = ClienCrawler()
    total_saved = 0
    for board_id in ["cm_stock", "jirum"]:
        try:
            for page_posts in tqdm(
                crawler.crawl_board(board_id=board_id, max_pages=max_pages),
                desc=f"클리앙 [{board_id}]",
                unit="page",
            ):
                total_saved += save_posts_bulk(page_posts)
            upsert_progress("clien", f"board_{board_id}", status="done", total_posts=total_saved)
        except KeyboardInterrupt:
            raise
        except Exception as e:
            logger.error("[클리앙 %s] 오류: %s", board_id, e)

    logger.info("클리앙 완료 - 저장: %d건", total_saved)
    return total_saved


# ──────────────────────────────────────────────────────────
# 종목 목록 선택
# ──────────────────────────────────────────────────────────

def select_stocks(mode: str) -> Dict[str, Dict]:
    logger.info("종목 목록 준비 중 (%s)…", mode)

    if mode == "all":
        stocks = get_all_stocks(["KOSPI", "KOSDAQ"])
        if not stocks:
            stocks = {**{k: {"name": v, "market": "KOSPI", "sector": ""} for k, v in MAJOR_KOSPI_STOCKS.items()},
                      **{k: {"name": v, "market": "KOSDAQ", "sector": ""} for k, v in MAJOR_KOSDAQ_STOCKS.items()}}
    elif mode == "kospi":
        stocks = get_all_stocks(["KOSPI"]) or {k: {"name": v, "market": "KOSPI", "sector": ""} for k, v in MAJOR_KOSPI_STOCKS.items()}
    elif mode == "kosdaq":
        stocks = get_all_stocks(["KOSDAQ"]) or {k: {"name": v, "market": "KOSDAQ", "sector": ""} for k, v in MAJOR_KOSDAQ_STOCKS.items()}
    elif mode == "top50":
        # 하드코딩된 주요 종목만 (빠른 테스트용)
        combined = {**MAJOR_KOSPI_STOCKS, **MAJOR_KOSDAQ_STOCKS}
        stocks = {k: {"name": v, "market": "MIXED", "sector": ""} for k, v in list(combined.items())[:50]}
    elif mode == "major":
        combined = {**MAJOR_KOSPI_STOCKS, **MAJOR_KOSDAQ_STOCKS}
        stocks = {k: {"name": v, "market": "MIXED", "sector": ""} for k, v in combined.items()}
    else:
        stocks = {**MAJOR_KOSPI_STOCKS, **MAJOR_KOSDAQ_STOCKS}
        stocks = {k: {"name": v, "market": "MIXED", "sector": ""} for k, v in stocks.items()}

    logger.info("대상 종목: %d개", len(stocks))
    return stocks


# ──────────────────────────────────────────────────────────
# CLI
# ──────────────────────────────────────────────────────────

SUPPORTED_PLATFORMS = ["naver", "dcinside", "daum", "paxnet", "inven", "clien", "fmkorea"]

PLATFORM_INFO = {
    "naver":    "네이버 금융 종목토론실 (종목별 - 핵심)",
    "dcinside": "DCInside 주식 갤러리 (국내주식, 해외주식, ETF 등)",
    "daum":     "다음 금융 종목토론 (종목별 - 인증 필요로 제한적)",
    "paxnet":   "팍스넷 주식 게시판",
    "inven":    "인벤 주식/재테크 게시판",
    "clien":    "클리앙 주식/투자 게시판 (cm_stock)",
    "fmkorea":  "에펨코리아 주식/경제 게시판",
}


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="한국 주식 커뮤니티 통합 크롤러",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p.add_argument(
        "--platform", "-p",
        nargs="+",
        choices=SUPPORTED_PLATFORMS,
        default=SUPPORTED_PLATFORMS,
        help="크롤링할 플랫폼 (기본값: 전체)",
    )
    p.add_argument(
        "--stocks",
        choices=["all", "kospi", "kosdaq", "major", "top50"],
        default="major",
        help="종목 범위 (기본값: major - 주요 종목 60개)",
    )
    p.add_argument(
        "--max-pages",
        type=int,
        default=None,
        help="플랫폼당 최대 페이지 수 (기본값: settings.MAX_PAGES 값 사용)",
    )
    p.add_argument(
        "--fetch-content",
        action="store_true",
        help="본문 내용 포함 크롤링 (느림)",
    )
    p.add_argument(
        "--dc-galleries",
        nargs="+",
        choices=list(DC_GALLERIES.keys()),
        default=None,
        help="DCInside 갤러리 선택 (기본값: 전체)",
    )
    p.add_argument(
        "--fresh",
        action="store_true",
        help="기존 진행상황 무시하고 처음부터",
    )
    p.add_argument(
        "--list-platforms",
        action="store_true",
        help="지원 플랫폼 목록 출력 후 종료",
    )
    p.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="상세 로그 출력",
    )
    return p


def print_summary():
    counts = get_post_count()
    total = sum(counts.values())
    print("\n" + "=" * 50)
    print("  크롤링 결과 요약")
    print("=" * 50)
    for platform, count in sorted(counts.items()):
        print(f"  {platform:<15} {count:>10,}건")
    print("-" * 50)
    print(f"  {'합계':<15} {total:>10,}건")
    print("=" * 50)


# ──────────────────────────────────────────────────────────
# 진입점
# ──────────────────────────────────────────────────────────

def main():
    parser = build_parser()
    args = parser.parse_args()

    if args.list_platforms:
        print("\n지원 플랫폼:")
        for pid, desc in PLATFORM_INFO.items():
            print(f"  {pid:<12} {desc}")
        return

    setup_logging(args.verbose)

    # DB 초기화
    get_engine()
    logger.info("데이터베이스 준비 완료")

    platforms = args.platform
    max_pages_override = args.max_pages
    fetch_content = args.fetch_content

    logger.info("크롤링 시작 - 플랫폼: %s", ", ".join(platforms))
    logger.info("시작 시각: %s", datetime.now().strftime("%Y-%m-%d %H:%M:%S"))

    # 종목이 필요한 플랫폼이 있으면 미리 로드
    need_stocks = any(p in platforms for p in ["naver", "daum"])
    stocks: Dict[str, Dict] = {}
    if need_stocks:
        stocks = select_stocks(args.stocks)

    grand_total = 0

    try:
        if "naver" in platforms:
            mp = max_pages_override or MAX_PAGES["naver"]
            grand_total += run_naver(stocks, mp, fetch_content)

        if "dcinside" in platforms:
            mp = max_pages_override or MAX_PAGES["dcinside"]
            grand_total += run_dcinside(mp, fetch_content, args.dc_galleries)

        if "daum" in platforms:
            mp = max_pages_override or MAX_PAGES["daum"]
            grand_total += run_daum(stocks, mp)

        if "paxnet" in platforms:
            mp = max_pages_override or MAX_PAGES["paxnet"]
            grand_total += run_paxnet(mp)

        if "inven" in platforms:
            mp = max_pages_override or MAX_PAGES["inven"]
            grand_total += run_inven(mp)

        if "clien" in platforms:
            mp = max_pages_override or MAX_PAGES["clien"]
            grand_total += run_clien(mp)

        if "fmkorea" in platforms:
            mp = max_pages_override or MAX_PAGES.get("fmkorea", 100)
            grand_total += run_fmkorea(mp)

    except KeyboardInterrupt:
        logger.info("사용자 중단 - 지금까지 저장된 데이터는 유지됩니다.")

    logger.info("종료 시각: %s", datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    print_summary()


if __name__ == "__main__":
    main()
