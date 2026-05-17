"""
한국어 주식 커뮤니티 감성 분석 모듈.
방법 1: 투자 특화 감성 사전 기반 (빠름, 0~100 스코어)
방법 2: TF-IDF + Logistic Regression (감성사전으로 pseudo-label → 학습)
"""
from typing import Dict, List, Tuple

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline

# ── 투자 커뮤니티 감성 어휘 사전 ──────────────────────────────

POSITIVE: Dict[str, float] = {
    # 상승/긍정 투자
    "상승": 1.5, "급등": 2.0, "폭등": 2.0, "급상승": 2.0, "강세": 1.5,
    "반등": 1.5, "돌파": 1.5, "신고가": 2.0, "상한가": 2.5, "대박": 2.0,
    "매수": 1.0, "매집": 1.5, "저점": 1.2, "저가매수": 1.5,
    "호재": 2.0, "기대": 1.2, "추천": 1.5, "강추": 2.0, "매력": 1.5,
    "저평가": 1.5, "성장": 1.2, "흑자": 1.5, "실적개선": 1.5, "배당": 1.2,
    "목표가상향": 2.0, "상향": 1.2, "회복": 1.2, "안정": 1.0, "긍정": 1.2,
    "올랐": 1.5, "오른": 1.5, "올라": 1.2, "뚫었": 1.5, "돌파": 1.5,
    "좋다": 1.0, "좋아": 1.0, "훌륭": 1.5, "우량": 1.2, "건강": 0.8,
    "자사주": 1.0, "소각": 1.2, "증배": 1.5, "분할": 0.8,
    "기술적반등": 1.5, "눌림": 0.8, "매수기회": 1.5, "절호": 1.5,
    "수익": 1.2, "익절": 1.5, "이익": 1.2, "플러스": 1.0,
}

NEGATIVE: Dict[str, float] = {
    # 하락/부정 투자
    "하락": 1.5, "급락": 2.0, "폭락": 2.5, "급하락": 2.0, "하한가": 2.5,
    "약세": 1.5, "무너졌": 2.0, "추락": 2.0, "붕괴": 2.5, "패닉": 2.0,
    "매도": 1.2, "손절": 2.0, "탈출": 1.5, "도망": 1.5, "이탈": 1.5,
    "악재": 2.0, "위험": 1.5, "위기": 2.0, "공포": 2.0, "불안": 1.5,
    "손실": 2.0, "손해": 1.5, "마이너스": 1.5, "적자": 1.5, "영업손실": 2.0,
    "공매도": 1.5, "고평가": 1.5, "거품": 2.0, "버블": 1.5, "과열": 1.2,
    "목표가하향": 2.0, "하향": 1.2, "감소": 1.0, "감익": 1.5,
    "걱정": 1.2, "우려": 1.2, "실망": 1.5, "포기": 1.5, "망했": 2.5,
    "깨졌": 1.5, "무너": 1.5, "폭탄": 2.0, "사기": 2.5, "허위": 2.0,
    "쓰레기": 2.5, "최악": 2.5, "끝났": 2.0, "흑자전환불가": 2.0,
}

INTENSIFIERS = {"매우", "정말", "엄청", "극도로", "완전", "너무", "굉장히"}
NEGATORS = {"안", "못", "아니", "없", "불", "비", "반"}


def score_text(text: str) -> float:
    """
    텍스트의 감성 스코어 반환.
    양수 → 긍정, 음수 → 부정, [-1, +1] 범위로 정규화.
    """
    if not text:
        return 0.0
    words = text.split()
    pos_score = neg_score = 0.0
    intensifier = 1.0

    for i, w in enumerate(words):
        if w in INTENSIFIERS:
            intensifier = 1.5
            continue

        negate = any(words[j] in NEGATORS for j in range(max(0, i - 2), i))

        if w in POSITIVE:
            val = POSITIVE[w] * intensifier
            if negate:
                neg_score += val * 0.7
            else:
                pos_score += val
        elif w in NEGATIVE:
            val = NEGATIVE[w] * intensifier
            if negate:
                pos_score += val * 0.7
            else:
                neg_score += val

        intensifier = 1.0  # reset after use

    total = pos_score + neg_score
    if total == 0:
        return 0.0
    raw = (pos_score - neg_score) / total
    return round(raw, 4)


def score_series(series: pd.Series) -> pd.Series:
    return series.fillna("").apply(score_text)


def label_sentiment(score: float) -> str:
    if score > 0.1:
        return "긍정"
    elif score < -0.1:
        return "부정"
    return "중립"


# ── ML 기반 감성 분류 ─────────────────────────────────────────

def train_sentiment_model(df: pd.DataFrame) -> Pipeline:
    """
    감성 사전 pseudo-label로 TF-IDF + LogReg 모델 학습.
    반환된 모델로 predict_proba() 사용 가능.
    """
    scores = score_series(df["token_text"])
    labels = scores.apply(label_sentiment)

    # 중립 제외하고 긍정/부정만 학습
    mask = labels != "중립"
    X = df.loc[mask, "token_text"]
    y = labels[mask]

    if len(X) < 50:
        return None

    pipe = Pipeline([
        ("tfidf", TfidfVectorizer(max_features=5000, ngram_range=(1, 2))),
        ("clf",   LogisticRegression(max_iter=500, C=1.0, class_weight="balanced")),
    ])
    pipe.fit(X, y)
    return pipe


def add_sentiment(df: pd.DataFrame, model: Pipeline = None) -> pd.DataFrame:
    """DataFrame에 sentiment_score / sentiment_label 컬럼 추가."""
    df = df.copy()
    col = "token_text" if "token_text" in df.columns else "text"
    df["sentiment_score"] = score_series(df[col])
    df["sentiment_label"] = df["sentiment_score"].apply(label_sentiment)

    if model is not None:
        try:
            proba = model.predict_proba(df[col].fillna(""))
            classes = list(model.classes_)
            pos_idx = classes.index("긍정") if "긍정" in classes else 0
            df["ml_pos_prob"] = proba[:, pos_idx]
        except Exception:
            pass

    return df


# ── 종목별 감성 집계 ──────────────────────────────────────────

def stock_sentiment_summary(df: pd.DataFrame) -> pd.DataFrame:
    """종목별 감성 통계 반환."""
    grp = (
        df[df["stock_code"].notna()]
        .groupby(["stock_code", "stock_name"])
        .agg(
            post_count=("sentiment_score", "count"),
            avg_score=("sentiment_score", "mean"),
            pos_ratio=("sentiment_label", lambda s: (s == "긍정").mean()),
            neg_ratio=("sentiment_label", lambda s: (s == "부정").mean()),
        )
        .reset_index()
        .sort_values("avg_score", ascending=False)
    )
    return grp
