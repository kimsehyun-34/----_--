"""
시각화 유틸리티.
- 워드클라우드 생성
- Plotly 차트 팩토리
- matplotlib 정적 차트
"""
from collections import Counter
from pathlib import Path
from typing import Dict, List, Optional

import matplotlib
matplotlib.use("Agg")   # headless
import matplotlib.pyplot as plt
import matplotlib.font_manager as fm
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from wordcloud import WordCloud

# ── 한국어 폰트 설정 ──────────────────────────────────────────
FONT_PATH = r"C:\Windows\Fonts\malgun.ttf"   # 맑은 고딕

def _register_korean_font():
    if Path(FONT_PATH).exists():
        fm.fontManager.addfont(FONT_PATH)
        plt.rcParams["font.family"] = "Malgun Gothic"
    plt.rcParams["axes.unicode_minus"] = False

_register_korean_font()

# ── 색상 팔레트 ───────────────────────────────────────────────
COLORS = {
    "positive": "#E74C3C",   # 빨강 (한국 상승)
    "negative": "#2980B9",   # 파랑 (한국 하락)
    "neutral":  "#95A5A6",
    "naver":    "#03C75A",
    "dcinside": "#FF5500",
    "clien":    "#0C4DA2",
    "fmkorea":  "#FF6B35",
}
PLATFORM_COLORS = {p: c for p, c in COLORS.items() if p in ("naver", "dcinside", "clien", "fmkorea")}

# ── 워드클라우드 ──────────────────────────────────────────────
def make_wordcloud(
    word_freq: Dict[str, int],
    title: str = "",
    max_words: int = 150,
    bg: str = "#0E1117",
    colormap: str = "RdYlGn",
    width: int = 900,
    height: int = 500,
) -> Optional[plt.Figure]:
    if not word_freq:
        return None
    try:
        wc = WordCloud(
            font_path=FONT_PATH if Path(FONT_PATH).exists() else None,
            width=width,
            height=height,
            background_color=bg,
            colormap=colormap,
            max_words=max_words,
            collocations=False,
        ).generate_from_frequencies(word_freq)

        fig, ax = plt.subplots(figsize=(width / 100, height / 100))
        ax.imshow(wc, interpolation="bilinear")
        ax.axis("off")
        if title:
            ax.set_title(title, fontsize=14, color="white", pad=12)
        fig.patch.set_facecolor(bg)
        plt.tight_layout(pad=0)
        return fig
    except Exception as e:
        return None


def tokens_to_freq(token_lists: pd.Series, top_n: int = 200) -> Dict[str, int]:
    """토큰 리스트 시리즈 → 빈도 딕셔너리."""
    counter: Counter = Counter()
    for tokens in token_lists:
        if isinstance(tokens, list):
            counter.update(tokens)
    return dict(counter.most_common(top_n))


# ── Plotly 차트 ───────────────────────────────────────────────
def platform_bar(df: pd.DataFrame) -> go.Figure:
    counts = df["platform"].value_counts().reset_index()
    counts.columns = ["platform", "count"]
    colors = [PLATFORM_COLORS.get(p, "#888") for p in counts["platform"]]
    fig = px.bar(
        counts, x="platform", y="count",
        color="platform",
        color_discrete_map=PLATFORM_COLORS,
        labels={"platform": "플랫폼", "count": "게시글 수"},
        title="플랫폼별 게시글 수",
        template="plotly_dark",
    )
    fig.update_layout(showlegend=False)
    return fig


def daily_trend(df: pd.DataFrame, freq: str = "D") -> go.Figure:
    df2 = df.dropna(subset=["post_date"]).copy()
    df2["date"] = df2["post_date"].dt.to_period(freq).dt.to_timestamp()
    daily = df2.groupby(["date", "platform"]).size().reset_index(name="count")
    fig = px.line(
        daily, x="date", y="count", color="platform",
        color_discrete_map=PLATFORM_COLORS,
        labels={"date": "날짜", "count": "게시글 수", "platform": "플랫폼"},
        title="일별 게시글 추이",
        template="plotly_dark",
    )
    return fig


def top_stocks_bar(df: pd.DataFrame, top_n: int = 20) -> go.Figure:
    stock_df = df[df["stock_name"].notna()].copy()
    cnt = stock_df.groupby("stock_name").size().nlargest(top_n).reset_index(name="count")
    fig = px.bar(
        cnt, x="count", y="stock_name",
        orientation="h",
        labels={"stock_name": "종목", "count": "게시글 수"},
        title=f"가장 많이 언급된 종목 TOP {top_n}",
        template="plotly_dark",
        color="count",
        color_continuous_scale="Reds",
    )
    fig.update_layout(yaxis={"categoryorder": "total ascending"})
    return fig


def sentiment_pie(df: pd.DataFrame) -> go.Figure:
    if "sentiment_label" not in df.columns:
        return go.Figure()
    counts = df["sentiment_label"].value_counts()
    color_map = {"긍정": COLORS["positive"], "부정": COLORS["negative"], "중립": COLORS["neutral"]}
    fig = go.Figure(go.Pie(
        labels=counts.index,
        values=counts.values,
        marker_colors=[color_map.get(l, "#888") for l in counts.index],
        hole=0.4,
    ))
    fig.update_layout(
        title="전체 감성 분포",
        template="plotly_dark",
        showlegend=True,
    )
    return fig


def sentiment_by_stock(df: pd.DataFrame, top_n: int = 20) -> go.Figure:
    if "sentiment_score" not in df.columns:
        return go.Figure()
    stock_sent = (
        df[df["stock_name"].notna()]
        .groupby("stock_name")
        .agg(avg_score=("sentiment_score", "mean"), count=("sentiment_score", "count"))
        .query("count >= 10")
        .nlargest(top_n * 2, "count")   # 충분한 데이터 있는 것만
        .nlargest(top_n, "avg_score")
        .reset_index()
    )
    fig = px.bar(
        stock_sent, x="avg_score", y="stock_name",
        orientation="h",
        color="avg_score",
        color_continuous_scale="RdYlGn",
        color_continuous_midpoint=0,
        labels={"stock_name": "종목", "avg_score": "감성 스코어"},
        title="종목별 평균 감성 스코어 (빨강=긍정, 파랑=부정)",
        template="plotly_dark",
    )
    fig.update_layout(yaxis={"categoryorder": "total ascending"})
    return fig


def sentiment_trend(df: pd.DataFrame, freq: str = "D") -> go.Figure:
    if "sentiment_score" not in df.columns:
        return go.Figure()
    df2 = df.dropna(subset=["post_date"]).copy()
    df2["date"] = df2["post_date"].dt.to_period(freq).dt.to_timestamp()
    trend = df2.groupby("date")["sentiment_score"].mean().reset_index()
    trend.columns = ["date", "avg_score"]
    fig = go.Figure(go.Scatter(
        x=trend["date"],
        y=trend["avg_score"],
        mode="lines+markers",
        line=dict(color="#E74C3C", width=2),
        fill="tozeroy",
        fillcolor="rgba(231,76,60,0.15)",
    ))
    fig.add_hline(y=0, line_dash="dash", line_color="gray")
    fig.update_layout(
        title="감성 스코어 시계열 추이",
        xaxis_title="날짜",
        yaxis_title="평균 감성 스코어",
        template="plotly_dark",
    )
    return fig


def topic_bar(topics: dict, topic_labels: dict, dist: pd.DataFrame) -> go.Figure:
    """토픽별 게시글 수 + 키워드."""
    dist = dist.copy()
    dist["label"] = dist["topic_id"].map(topic_labels)
    fig = px.bar(
        dist.sort_values("count", ascending=True),
        x="count", y="label",
        orientation="h",
        labels={"label": "토픽", "count": "게시글 수"},
        title="토픽별 게시글 분포",
        template="plotly_dark",
        color="count",
        color_continuous_scale="Blues",
    )
    return fig


def keyword_freq_bar(word_freq: Dict[str, int], top_n: int = 30) -> go.Figure:
    items = sorted(word_freq.items(), key=lambda x: -x[1])[:top_n]
    words, counts = zip(*items) if items else ([], [])
    fig = go.Figure(go.Bar(
        x=list(counts)[::-1],
        y=list(words)[::-1],
        orientation="h",
        marker_color="#E74C3C",
    ))
    fig.update_layout(
        title=f"상위 {top_n} 키워드",
        xaxis_title="빈도",
        template="plotly_dark",
    )
    return fig


def heatmap_stock_platform(df: pd.DataFrame) -> go.Figure:
    """종목 × 플랫폼 게시글 수 히트맵."""
    top_stocks = df["stock_name"].value_counts().head(15).index.tolist()
    sub = df[df["stock_name"].isin(top_stocks)]
    pivot = sub.pivot_table(index="stock_name", columns="platform", values="title", aggfunc="count", fill_value=0)
    fig = go.Figure(go.Heatmap(
        z=pivot.values,
        x=pivot.columns.tolist(),
        y=pivot.index.tolist(),
        colorscale="Reds",
        text=pivot.values,
        texttemplate="%{text}",
    ))
    fig.update_layout(
        title="종목 × 플랫폼 게시글 수",
        template="plotly_dark",
        xaxis_title="플랫폼",
        yaxis_title="종목",
    )
    return fig
