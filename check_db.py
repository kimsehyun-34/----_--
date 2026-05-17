"""DB 현황 및 샘플 데이터 확인."""
import sys
warnings_import = __import__("warnings")
warnings_import.filterwarnings("ignore")
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, ".")

from storage.database import get_engine, get_post_count, get_session
from storage.database import Post
from sqlalchemy import func

get_engine()

SEP = "=" * 60

# 플랫폼별 현황
counts = get_post_count()
print(f"\n{SEP}")
print("  DB 현황 (플랫폼별)")
print(SEP)
total = 0
for platform, cnt in sorted(counts.items(), key=lambda x: -x[1]):
    print(f"  {platform:<20} {cnt:>10,}건")
    total += cnt
print("-" * 60)
print(f"  {'합계':<20} {total:>10,}건")
print(SEP)

# 네이버 — 종목별 현황
with get_session() as session:
    stock_counts = (
        session.query(Post.stock_code, Post.stock_name, func.count(Post.id))
        .filter(Post.platform == "naver")
        .group_by(Post.stock_code, Post.stock_name)
        .order_by(func.count(Post.id).desc())
        .limit(20)
        .all()
    )

print(f"\n{SEP}")
print("  네이버 — 종목별 게시글 수 (상위 20)")
print(SEP)
for code, name, cnt in stock_counts:
    print(f"  [{code}] {(name or ''):<20} {cnt:>6,}건")

# 샘플 게시글
with get_session() as session:
    samples = (
        session.query(Post)
        .filter(Post.platform == "naver")
        .order_by(Post.id.desc())
        .limit(3)
        .all()
    )

print(f"\n{SEP}")
print("  최근 수집된 네이버 게시글 (샘플 3건)")
print(SEP)
for p in samples:
    print(f"  종목: [{p.stock_code}] {p.stock_name}")
    print(f"  제목: {(p.title or '')[:55]}")
    print(f"  날짜: {p.post_date}  조회: {p.views}  추천: {p.likes}")
    print(f"  URL:  {(p.url or '')[:60]}")
    print()

# DCInside 샘플
with get_session() as session:
    dc_samples = (
        session.query(Post)
        .filter(Post.platform == "dcinside")
        .filter(Post.post_date >= "2026")
        .order_by(Post.id.desc())
        .limit(3)
        .all()
    )

print(f"{SEP}")
print("  최근 수집된 DCInside 게시글 (샘플 3건)")
print(SEP)
for p in dc_samples:
    print(f"  갤러리: {p.gallery_id}")
    print(f"  제목:   {(p.title or '')[:55]}")
    print(f"  날짜:   {p.post_date}  조회: {p.views}")
    print()
