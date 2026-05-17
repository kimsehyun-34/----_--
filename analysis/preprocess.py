"""
한국어 텍스트 전처리 모듈.
kiwipiepy 형태소 분석 → 불용어 제거 → TF-IDF 변환
"""
import re
from functools import lru_cache
from typing import List, Optional

import pandas as pd

# ── kiwipiepy (no-Java Korean tokenizer) ──────────────────────
try:
    from kiwipiepy import Kiwi
    _kiwi = Kiwi()
    HAS_KIWI = True
except ImportError:
    _kiwi = None
    HAS_KIWI = False

# ── 불용어 ────────────────────────────────────────────────────
STOPWORDS = {
    # 조사/어미
    "이", "가", "을", "를", "은", "는", "에", "의", "와", "과",
    "도", "로", "으로", "서", "에서", "에게", "한테", "부터", "까지",
    # 일반 불용어
    "그", "저", "것", "수", "더", "좀", "잘", "못", "안", "다",
    "때", "거", "뭐", "왜", "어디", "어떻게", "얼마", "언제", "누가",
    "하다", "되다", "이다", "있다", "없다", "이거", "그거",
    "요", "네", "아", "오", "음", "어", "응", "글", "글쎄",
    # 투자 커뮤니티 공통 불용어 (의미 없는 고빈도어)
    "주식", "종목", "주주", "투자자", "개인", "기관", "외국인",
    "코스피", "코스닥", "나스닥", "증시", "증권", "시장",
    "오늘", "내일", "어제", "이번", "다음", "지난",
    "생각", "느낌", "같다", "보다", "정도", "이상", "이하",
}

# ── 날짜 파싱 ─────────────────────────────────────────────────
def parse_date(date_str: str) -> Optional[pd.Timestamp]:
    """다양한 포맷의 날짜 문자열을 Timestamp로 변환."""
    if not date_str or pd.isna(date_str):
        return None
    date_str = str(date_str).strip()
    for fmt in [
        "%Y.%m.%d %H:%M",
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%d %H:%M",
        "%Y.%m.%d",
        "%Y-%m-%d",
    ]:
        try:
            return pd.Timestamp(date_str, tz=None)
        except Exception:
            pass
    try:
        return pd.to_datetime(date_str, errors="coerce")
    except Exception:
        return None


def parse_dates_series(series: pd.Series) -> pd.Series:
    return pd.to_datetime(series, errors="coerce")


# ── 텍스트 정제 ───────────────────────────────────────────────
def clean_text(text: str) -> str:
    if not text or pd.isna(text):
        return ""
    text = str(text)
    text = re.sub(r"https?://\S+", "", text)       # URL
    text = re.sub(r"[^\w\s가-힣]", " ", text)       # 특수문자 제거
    text = re.sub(r"\s+", " ", text).strip()
    return text


# ── 형태소 분석 ───────────────────────────────────────────────
_POS_KEEP = {"NNG", "NNP", "VA", "VV", "XR", "SL"}

def tokenize(text: str, min_len: int = 2) -> List[str]:
    """형태소 분석 후 명사/동사/형용사 토큰 반환."""
    text = clean_text(text)
    if not text:
        return []

    if HAS_KIWI and _kiwi:
        try:
            tokens = [
                t.form for t in _kiwi.tokenize(text)
                if t.tag in _POS_KEEP
                and len(t.form) >= min_len
                and t.form not in STOPWORDS
            ]
            return tokens
        except Exception:
            pass

    # fallback: regex 기반 한글 단어 추출
    tokens = re.findall(r"[가-힣]{2,}", text)
    return [t for t in tokens if t not in STOPWORDS]


def tokens_to_text(tokens: List[str]) -> str:
    return " ".join(tokens)


# ── 데이터프레임 전처리 ───────────────────────────────────────
def preprocess_df(df: pd.DataFrame) -> pd.DataFrame:
    """
    DB에서 읽어온 DataFrame 전처리.
    - post_date → datetime
    - title / content 정제
    - tokens 컬럼 추가
    """
    df = df.copy()
    df["post_date"] = parse_dates_series(df["post_date"])
    df["title"] = df["title"].fillna("").apply(clean_text)
    df["content"] = df["content"].fillna("").apply(clean_text)
    df["text"] = df["title"]   # 주요 분석 텍스트는 제목 사용
    return df


def add_tokens(df: pd.DataFrame, col: str = "text", n_jobs: int = 1) -> pd.DataFrame:
    """tokens 컬럼 추가 (느릴 수 있음 — 한 번만 실행 후 캐시)."""
    df = df.copy()
    df["tokens"] = df[col].apply(tokenize)
    df["token_text"] = df["tokens"].apply(tokens_to_text)
    return df
