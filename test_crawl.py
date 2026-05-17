"""빠른 크롤링 테스트 스크립트 (각 플랫폼 1~2페이지)."""
import sys
import warnings
import logging

warnings.filterwarnings("ignore")
sys.stdout.reconfigure(encoding="utf-8")
logging.basicConfig(level=logging.WARNING)

from crawlers.naver_finance_crawler import NaverFinanceCrawler
from crawlers.dcinside_crawler import DCInsideCrawler
from crawlers.clien_crawler import ClienCrawler
from crawlers.fmkorea_crawler import FMKoreaCrawler
from storage.database import get_engine, save_posts_bulk, get_post_count

get_engine()

SEP = "=" * 55


def run_test(label, gen, max_pages=1):
    print(f"\n{SEP}\n  {label}\n{SEP}")
    posts = []
    count = 0
    try:
        for pp in gen:
            posts.extend(pp)
            count += 1
            if count >= max_pages:
                break
        saved = save_posts_bulk(posts)
        print(f"  수집: {len(posts)}건 / 저장(신규): {saved}건")
        if posts:
            p = posts[0]
            print(f"  [샘플] {p['title'][:45]}")
            print(f"         날짜={p['post_date']}  조회={p['views']}")
    except Exception as e:
        print(f"  [실패] {e}")
    return len(posts)


if __name__ == "__main__":
    total = 0

    # 네이버 금융 — 삼성전자 1페이지
    naver = NaverFinanceCrawler()
    total += run_test(
        "네이버 금융 종목토론실 — 삼성전자",
        naver.crawl_stock("005930", "삼성전자", max_pages=1),
    )

    # 네이버 금융 — SK하이닉스 1페이지
    total += run_test(
        "네이버 금융 종목토론실 — SK하이닉스",
        naver.crawl_stock("000660", "SK하이닉스", max_pages=1),
    )

    # DCInside 국내주식 1페이지
    dc = DCInsideCrawler()
    total += run_test(
        "DCInside 국내주식 갤러리",
        dc.crawl_gallery("stock", "국내주식", max_pages=1),
    )

    # DCInside 해외주식 1페이지 (마이너 갤러리)
    total += run_test(
        "DCInside 해외주식 갤러리 (마이너)",
        dc.crawl_gallery("stockus", "해외주식", max_pages=1, is_minor=True),
    )

    # 클리앙 주식 게시판
    clien = ClienCrawler()
    total += run_test(
        "클리앙 주식(cm_stock) 게시판",
        clien.crawl_board(board_id="cm_stock", max_pages=1),
    )

    # FMKorea 주식
    fm = FMKoreaCrawler()
    total += run_test(
        "FMKorea 주식 게시판",
        fm.crawl_board(board_id="stock", max_pages=1),
    )

    # DB 전체 현황
    counts = get_post_count()
    print(f"\n{SEP}\n  DB 현황\n{SEP}")
    for platform, cnt in sorted(counts.items()):
        print(f"  {platform:<15} {cnt:>8,}건")
    print(f"  {'합계':<15} {sum(counts.values()):>8,}건")
    print(f"{SEP}\n\n  이번 테스트 수집 합계: {total}건")
