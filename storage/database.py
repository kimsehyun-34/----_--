from datetime import datetime
from typing import List, Optional, Dict, Any

from sqlalchemy import (
    Column, Integer, String, Text, DateTime,
    UniqueConstraint, create_engine, event
)
from sqlalchemy.orm import declarative_base, sessionmaker, Session
from sqlalchemy.dialects.sqlite import insert as sqlite_insert

from config.settings import DATABASE_URL

Base = declarative_base()


class Post(Base):
    __tablename__ = "posts"

    id = Column(Integer, primary_key=True, autoincrement=True)
    platform = Column(String(50), nullable=False, index=True)   # naver, dcinside, daum, paxnet ...
    post_id = Column(String(150), nullable=False)               # 플랫폼 내 고유 ID
    stock_code = Column(String(20), index=True)                 # 종목코드 (없으면 NULL)
    stock_name = Column(String(100))
    gallery_id = Column(String(80))                             # DCInside 갤러리 ID 등
    title = Column(Text)
    content = Column(Text)
    author = Column(String(200))
    post_date = Column(String(50))
    views = Column(Integer, default=0)
    likes = Column(Integer, default=0)
    dislikes = Column(Integer, default=0)
    comments_count = Column(Integer, default=0)
    url = Column(Text)
    crawled_at = Column(DateTime, default=datetime.utcnow)

    __table_args__ = (
        UniqueConstraint("platform", "post_id", name="uq_platform_post_id"),
    )

    def to_dict(self) -> Dict[str, Any]:
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}


class Stock(Base):
    __tablename__ = "stocks"

    id = Column(Integer, primary_key=True, autoincrement=True)
    code = Column(String(10), unique=True, nullable=False)
    name = Column(String(100))
    market = Column(String(20))   # KOSPI, KOSDAQ
    sector = Column(String(100))
    updated_at = Column(DateTime, default=datetime.utcnow)


class CrawlProgress(Base):
    __tablename__ = "crawl_progress"

    id = Column(Integer, primary_key=True, autoincrement=True)
    platform = Column(String(50), nullable=False)
    task_key = Column(String(200), nullable=False)   # e.g. "naver_005930"
    last_page = Column(Integer, default=0)
    total_posts = Column(Integer, default=0)
    status = Column(String(20), default="pending")   # pending / running / done / error
    updated_at = Column(DateTime, default=datetime.utcnow)

    __table_args__ = (
        UniqueConstraint("platform", "task_key", name="uq_platform_task_key"),
    )


# ──────────────────────────────────────────────
# Engine / Session
# ──────────────────────────────────────────────

_engine = None
_SessionFactory = None


def get_engine():
    global _engine
    if _engine is None:
        _engine = create_engine(
            DATABASE_URL,
            connect_args={"check_same_thread": False},
            echo=False,
        )
        # WAL 모드로 동시 읽기/쓰기 성능 개선
        @event.listens_for(_engine, "connect")
        def set_sqlite_pragma(dbapi_conn, _):
            cursor = dbapi_conn.cursor()
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.execute("PRAGMA synchronous=NORMAL")
            cursor.execute("PRAGMA cache_size=-64000")
            cursor.close()

        Base.metadata.create_all(_engine)
    return _engine


def get_session() -> Session:
    global _SessionFactory
    if _SessionFactory is None:
        _SessionFactory = sessionmaker(bind=get_engine(), expire_on_commit=False)
    return _SessionFactory()


# ──────────────────────────────────────────────
# DB 헬퍼
# ──────────────────────────────────────────────

def save_posts_bulk(posts: List[Dict[str, Any]]) -> int:
    """중복 무시 bulk insert. 실제 저장된 건수를 반환."""
    if not posts:
        return 0
    with get_session() as session:
        stmt = sqlite_insert(Post).values(posts)
        stmt = stmt.on_conflict_do_nothing(index_elements=["platform", "post_id"])
        result = session.execute(stmt)
        session.commit()
        return result.rowcount


def save_stocks_bulk(stocks: List[Dict[str, Any]]) -> int:
    if not stocks:
        return 0
    with get_session() as session:
        stmt = sqlite_insert(Stock).values(stocks)
        stmt = stmt.on_conflict_do_update(
            index_elements=["code"],
            set_={"name": stmt.excluded.name, "market": stmt.excluded.market,
                  "sector": stmt.excluded.sector, "updated_at": datetime.utcnow()},
        )
        result = session.execute(stmt)
        session.commit()
        return result.rowcount


def upsert_progress(platform: str, task_key: str, **kwargs):
    with get_session() as session:
        stmt = sqlite_insert(CrawlProgress).values(
            platform=platform, task_key=task_key, **kwargs
        )
        stmt = stmt.on_conflict_do_update(
            index_elements=["platform", "task_key"],
            set_={k: v for k, v in kwargs.items()} | {"updated_at": datetime.utcnow()},
        )
        session.execute(stmt)
        session.commit()


def get_progress(platform: str, task_key: str) -> Optional[CrawlProgress]:
    with get_session() as session:
        return (
            session.query(CrawlProgress)
            .filter_by(platform=platform, task_key=task_key)
            .first()
        )


def get_post_count(platform: Optional[str] = None) -> Dict[str, int]:
    with get_session() as session:
        from sqlalchemy import func
        q = session.query(Post.platform, func.count(Post.id))
        if platform:
            q = q.filter(Post.platform == platform)
        return {row[0]: row[1] for row in q.group_by(Post.platform).all()}
