"""
한국 주식 커뮤니티 분석 대시보드 (Streamlit)

실행:
    C:\\Users\\AISW0\\AppData\\Local\\Programs\\Python\\Python310\\python.exe -m streamlit run dashboard.py
"""
import sys
import os
sys.path.insert(0, os.path.dirname(__file__))

from datetime import date, timedelta
from typing import Optional

import numpy as np
import pandas as pd
import streamlit as st
import plotly.graph_objects as go
from plotly.subplots import make_subplots

# ── 페이지 설정 ───────────────────────────────────────────────
st.set_page_config(
    page_title="한국 주식 커뮤니티 분석",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── DB 로드 ───────────────────────────────────────────────────
@st.cache_data(ttl=300)
def load_raw_data() -> pd.DataFrame:
    from storage.database import get_engine
    engine = get_engine()
    df = pd.read_sql(
        "SELECT platform, post_id, stock_code, stock_name, title, content, "
        "post_date, views, likes, comments_count, url FROM posts",
        engine,
    )
    df["post_date"] = pd.to_datetime(df["post_date"], errors="coerce")
    return df


@st.cache_data(ttl=600, show_spinner="전처리 중...")
def get_preprocessed(_df: pd.DataFrame) -> pd.DataFrame:
    from analysis.preprocess import preprocess_df, add_tokens
    df = preprocess_df(_df)
    df = add_tokens(df, col="text")
    return df


@st.cache_data(ttl=600, show_spinner="감성 분석 중...")
def get_sentiment(_df: pd.DataFrame) -> pd.DataFrame:
    from analysis.sentiment import add_sentiment, train_sentiment_model
    model = None
    if len(_df) >= 50:
        try:
            model = train_sentiment_model(_df)
        except Exception:
            pass
    return add_sentiment(_df, model=model)


@st.cache_data(ttl=600, show_spinner="토픽 모델링 중...")
def get_lda(_df: pd.DataFrame, n_topics: int):
    from analysis.topic_model import (
        build_lda, get_topic_keywords, get_topic_labels,
        topic_distribution, assign_topics,
    )
    texts = _df["token_text"].fillna("")
    valid = texts[texts.str.strip() != ""]
    if len(valid) < 20:
        return None, None, None, None, None
    lda, vec, doc_topic = build_lda(texts, n_topics=n_topics)
    topics = get_topic_keywords(lda, vec, n_words=10)
    labels = get_topic_labels(topics)
    topic_ids = assign_topics(doc_topic)
    dist = topic_distribution(_df, doc_topic)
    return lda, vec, topics, labels, dist, topic_ids


# ── 사이드바 필터 ─────────────────────────────────────────────
st.sidebar.title("필터")

with st.sidebar:
    raw_df = load_raw_data()

    total_posts = len(raw_df)
    st.metric("총 게시글", f"{total_posts:,}건")

    platforms = sorted(raw_df["platform"].dropna().unique().tolist())
    sel_platforms = st.multiselect(
        "플랫폼",
        options=platforms,
        default=platforms,
    )

    stock_options = ["전체"] + sorted(
        raw_df["stock_name"].dropna().unique().tolist()
    )
    sel_stock = st.selectbox("종목 필터", stock_options)

    min_date = raw_df["post_date"].min()
    max_date = raw_df["post_date"].max()
    if pd.isna(min_date):
        min_date = date.today() - timedelta(days=90)
    if pd.isna(max_date):
        max_date = date.today()

    date_range = st.date_input(
        "날짜 범위",
        value=(min_date.date() if hasattr(min_date, "date") else min_date,
               max_date.date() if hasattr(max_date, "date") else max_date),
    )

    n_topics = st.slider("LDA 토픽 수", min_value=5, max_value=20, value=10, step=1)
    freq_opt = st.radio("집계 주기", ["일별 (D)", "주별 (W)", "월별 (M)"],
                        index=0, horizontal=True)
    freq = freq_opt.split("(")[1].rstrip(")")


# ── 필터 적용 ─────────────────────────────────────────────────
def apply_filters(df: pd.DataFrame) -> pd.DataFrame:
    if sel_platforms:
        df = df[df["platform"].isin(sel_platforms)]
    if sel_stock != "전체":
        df = df[df["stock_name"] == sel_stock]
    if len(date_range) == 2:
        start, end = date_range
        mask = (
            df["post_date"].dt.date >= start
        ) & (
            df["post_date"].dt.date <= end
        )
        df = df[mask]
    return df


filtered_raw = apply_filters(raw_df)

if len(filtered_raw) == 0:
    st.warning("선택한 조건에 맞는 데이터가 없습니다. 필터를 조정해 주세요.")
    st.stop()

# ── 전처리 + 감성 분석 (필터 전체에 적용) ─────────────────────
with st.spinner("분석 데이터 준비 중..."):
    prep_df = get_preprocessed(filtered_raw)
    sent_df = get_sentiment(prep_df)

# ── 탭 ───────────────────────────────────────────────────────
tab1, tab2, tab3, tab4, tab5 = st.tabs([
    "📊 개요",
    "☁️ 워드클라우드",
    "😊 감성 분석",
    "🎯 토픽 모델링",
    "📈 트렌드 분석",
])


# ═══════════════════════════════════════════════════════════════
# TAB 1 — 개요
# ═══════════════════════════════════════════════════════════════
with tab1:
    from analysis.viz import platform_bar, daily_trend, top_stocks_bar, heatmap_stock_platform

    st.header("개요")

    # KPI 행
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("필터 결과", f"{len(filtered_raw):,}건")
    c2.metric("플랫폼 수", len(filtered_raw["platform"].unique()))
    c3.metric("언급 종목 수", int(filtered_raw["stock_name"].nunique()))
    avg_views = int(filtered_raw["views"].fillna(0).mean())
    c4.metric("평균 조회수", f"{avg_views:,}")

    st.divider()

    col_a, col_b = st.columns(2)
    with col_a:
        st.plotly_chart(platform_bar(filtered_raw), use_container_width=True)
    with col_b:
        st.plotly_chart(top_stocks_bar(filtered_raw, top_n=20), use_container_width=True)

    st.plotly_chart(daily_trend(filtered_raw, freq=freq), use_container_width=True)

    if filtered_raw["stock_name"].nunique() >= 2:
        st.plotly_chart(heatmap_stock_platform(filtered_raw), use_container_width=True)


# ═══════════════════════════════════════════════════════════════
# TAB 2 — 워드클라우드
# ═══════════════════════════════════════════════════════════════
with tab2:
    from analysis.viz import make_wordcloud, tokens_to_freq, keyword_freq_bar

    st.header("워드클라우드")

    wc_col1, wc_col2 = st.columns([2, 1])

    with wc_col1:
        wc_title = f"{'전체' if sel_stock == '전체' else sel_stock} 키워드 워드클라우드"
        word_freq = tokens_to_freq(prep_df["tokens"], top_n=200)

        if word_freq:
            fig_wc = make_wordcloud(word_freq, title=wc_title, max_words=150)
            if fig_wc is not None:
                st.pyplot(fig_wc, use_container_width=True)
            else:
                st.info("워드클라우드 생성 실패 (폰트 확인 필요)")
        else:
            st.info("토큰이 없습니다. 필터를 조정해 주세요.")

    with wc_col2:
        top_n_kw = st.slider("상위 키워드 수", 10, 50, 30, key="kw_slider")
        if word_freq:
            st.plotly_chart(
                keyword_freq_bar(word_freq, top_n=top_n_kw),
                use_container_width=True,
            )

    # 플랫폼별 워드클라우드
    if len(sel_platforms) > 1 and st.checkbox("플랫폼별 워드클라우드 비교"):
        cols = st.columns(min(len(sel_platforms), 3))
        for i, plat in enumerate(sel_platforms[:3]):
            plat_df = prep_df[prep_df["platform"] == plat]
            plat_freq = tokens_to_freq(plat_df["tokens"], top_n=150)
            fig_p = make_wordcloud(plat_freq, title=plat, max_words=100,
                                   width=500, height=300)
            with cols[i]:
                if fig_p is not None:
                    st.pyplot(fig_p, use_container_width=True)
                else:
                    st.write(f"{plat}: 데이터 없음")


# ═══════════════════════════════════════════════════════════════
# TAB 3 — 감성 분석
# ═══════════════════════════════════════════════════════════════
with tab3:
    from analysis.viz import sentiment_pie, sentiment_by_stock, sentiment_trend
    from analysis.sentiment import stock_sentiment_summary

    st.header("감성 분석")

    col3a, col3b = st.columns(2)
    with col3a:
        st.plotly_chart(sentiment_pie(sent_df), use_container_width=True)
    with col3b:
        # 감성 점수 분포 히스토그램
        fig_hist = go.Figure(go.Histogram(
            x=sent_df["sentiment_score"],
            nbinsx=40,
            marker_color="#E74C3C",
            opacity=0.8,
        ))
        fig_hist.update_layout(
            title="감성 스코어 분포",
            xaxis_title="스코어",
            yaxis_title="게시글 수",
            template="plotly_dark",
        )
        st.plotly_chart(fig_hist, use_container_width=True)

    st.plotly_chart(sentiment_trend(sent_df, freq=freq), use_container_width=True)

    if sent_df["stock_name"].nunique() >= 2:
        top_n_sent = st.slider("종목 감성 TOP N", 5, 30, 15, key="sent_slider")
        st.plotly_chart(sentiment_by_stock(sent_df, top_n=top_n_sent), use_container_width=True)

    st.divider()

    col_pos, col_neg = st.columns(2)
    with col_pos:
        st.subheader("상위 긍정 게시글")
        top_pos = (
            sent_df[sent_df["sentiment_label"] == "긍정"]
            .sort_values("sentiment_score", ascending=False)
            .head(10)[["platform", "stock_name", "title", "sentiment_score", "post_date"]]
        )
        st.dataframe(top_pos, use_container_width=True)

    with col_neg:
        st.subheader("상위 부정 게시글")
        top_neg = (
            sent_df[sent_df["sentiment_label"] == "부정"]
            .sort_values("sentiment_score", ascending=True)
            .head(10)[["platform", "stock_name", "title", "sentiment_score", "post_date"]]
        )
        st.dataframe(top_neg, use_container_width=True)

    # 종목별 감성 요약 테이블
    if st.checkbox("종목별 감성 요약 테이블 보기"):
        summary = stock_sentiment_summary(sent_df)
        if not summary.empty:
            summary["avg_score"] = summary["avg_score"].round(4)
            summary["pos_ratio"] = (summary["pos_ratio"] * 100).round(1)
            summary["neg_ratio"] = (summary["neg_ratio"] * 100).round(1)
            summary.columns = ["코드", "종목명", "게시글 수", "평균 스코어", "긍정 비율(%)", "부정 비율(%)"]
            st.dataframe(summary, use_container_width=True)

    # ML 확률 컬럼이 있으면 추가 표시
    if "ml_pos_prob" in sent_df.columns:
        st.info("ML 모델(TF-IDF + LogReg) 긍정 확률도 함께 계산되었습니다.")
        fig_ml = go.Figure(go.Histogram(
            x=sent_df["ml_pos_prob"],
            nbinsx=30,
            marker_color="#03C75A",
            opacity=0.8,
        ))
        fig_ml.update_layout(
            title="ML 긍정 확률 분포",
            xaxis_title="긍정 확률",
            yaxis_title="게시글 수",
            template="plotly_dark",
        )
        st.plotly_chart(fig_ml, use_container_width=True)


# ═══════════════════════════════════════════════════════════════
# TAB 4 — 토픽 모델링
# ═══════════════════════════════════════════════════════════════
with tab4:
    from analysis.viz import topic_bar

    st.header("LDA 토픽 모델링")

    lda_result = get_lda(prep_df, n_topics=n_topics)

    if lda_result[0] is None:
        st.warning("토큰 데이터가 부족하여 토픽 모델링을 실행할 수 없습니다. (최소 20개 필요)")
    else:
        lda, vec, topics, labels, dist, topic_ids = lda_result

        st.plotly_chart(topic_bar(topics, labels, dist), use_container_width=True)

        st.subheader("토픽별 주요 키워드")
        kw_cols = st.columns(min(n_topics, 5))
        for topic_idx in range(n_topics):
            col_i = kw_cols[topic_idx % 5]
            with col_i:
                label = labels.get(topic_idx, f"토픽 {topic_idx}")
                kws = topics.get(topic_idx, [])
                st.markdown(f"**{label}**")
                for kw in kws[:8]:
                    st.markdown(f"- {kw}")

        st.divider()

        # 토픽별 게시글 샘플
        st.subheader("토픽별 게시글 샘플")
        sel_topic = st.selectbox(
            "토픽 선택",
            options=list(range(n_topics)),
            format_func=lambda x: f"토픽 {x}: {labels.get(x, '')}",
        )

        # topic_ids는 prep_df의 앞부분에만 할당됨 (빈 텍스트 제외됨에 주의)
        valid_mask = prep_df["token_text"].str.strip() != ""
        valid_idx = prep_df[valid_mask].index
        topic_id_series = pd.Series(topic_ids, index=valid_idx[:len(topic_ids)])
        sample_idx = topic_id_series[topic_id_series == sel_topic].index

        sample_posts = sent_df.loc[sent_df.index.isin(sample_idx)].head(10)
        if not sample_posts.empty:
            st.dataframe(
                sample_posts[["platform", "stock_name", "title", "sentiment_label", "post_date"]],
                use_container_width=True,
            )
        else:
            st.info("해당 토픽에 게시글 샘플이 없습니다.")

        # pyLDAvis 인터랙티브 시각화 (설치된 경우)
        if st.checkbox("pyLDAvis 인터랙티브 시각화 (설치 필요)"):
            try:
                from analysis.topic_model import get_pyldavis_data
                from sklearn.feature_extraction.text import CountVectorizer

                texts = prep_df["token_text"].fillna("")
                cv = CountVectorizer(
                    max_features=3000, min_df=2, max_df=0.95,
                    token_pattern=r"[가-힣a-zA-Z0-9]{2,}",
                )
                dtm = cv.fit_transform(texts[texts.str.strip() != ""])
                vis_data = get_pyldavis_data(lda, cv, dtm)
                if vis_data is not None:
                    import pyLDAvis
                    html_str = pyLDAvis.prepared_data_to_html(vis_data)
                    st.components.v1.html(html_str, height=800, scrolling=True)
                else:
                    st.warning("pyLDAvis 데이터 준비 실패")
            except ImportError:
                st.info("pyLDAvis가 설치되지 않았습니다: pip install pyldavis")
            except Exception as e:
                st.error(f"pyLDAvis 오류: {e}")


# ═══════════════════════════════════════════════════════════════
# TAB 5 — 트렌드 분석
# ═══════════════════════════════════════════════════════════════
with tab5:
    st.header("트렌드 분석")

    # 게시글 수 + 감성 스코어 이중 축 차트
    df_trend = sent_df.dropna(subset=["post_date"]).copy()
    df_trend["period"] = df_trend["post_date"].dt.to_period(freq).dt.to_timestamp()

    vol = df_trend.groupby("period").size().reset_index(name="count")
    sent_trend_data = df_trend.groupby("period")["sentiment_score"].mean().reset_index(name="avg_score")
    trend_merged = vol.merge(sent_trend_data, on="period", how="left")

    fig_dual = make_subplots(specs=[[{"secondary_y": True}]])
    fig_dual.add_trace(
        go.Bar(x=trend_merged["period"], y=trend_merged["count"],
               name="게시글 수", marker_color="rgba(41,128,185,0.6)"),
        secondary_y=False,
    )
    fig_dual.add_trace(
        go.Scatter(x=trend_merged["period"], y=trend_merged["avg_score"],
                   name="평균 감성", mode="lines+markers",
                   line=dict(color="#E74C3C", width=2)),
        secondary_y=True,
    )
    fig_dual.add_hline(y=0, line_dash="dash", line_color="gray", secondary_y=True)
    fig_dual.update_layout(
        title="게시글 수 & 감성 스코어 추이",
        template="plotly_dark",
        hovermode="x unified",
    )
    fig_dual.update_yaxes(title_text="게시글 수", secondary_y=False)
    fig_dual.update_yaxes(title_text="감성 스코어", secondary_y=True)
    st.plotly_chart(fig_dual, use_container_width=True)

    # 플랫폼별 감성 추이
    st.subheader("플랫폼별 감성 추이")
    platform_sent = (
        df_trend.groupby(["period", "platform"])["sentiment_score"]
        .mean().reset_index(name="avg_score")
    )
    import plotly.express as px
    from analysis.viz import PLATFORM_COLORS
    fig_plat = px.line(
        platform_sent, x="period", y="avg_score", color="platform",
        color_discrete_map=PLATFORM_COLORS,
        labels={"period": "날짜", "avg_score": "평균 감성", "platform": "플랫폼"},
        template="plotly_dark",
    )
    fig_plat.add_hline(y=0, line_dash="dash", line_color="gray")
    st.plotly_chart(fig_plat, use_container_width=True)

    # 종목별 시계열 감성 (상위 종목 선택)
    st.subheader("종목별 감성 시계열")
    top_stocks_list = (
        sent_df["stock_name"].dropna().value_counts().head(10).index.tolist()
    )
    if top_stocks_list:
        sel_stocks_trend = st.multiselect(
            "종목 선택 (최대 5개)",
            options=top_stocks_list,
            default=top_stocks_list[:min(3, len(top_stocks_list))],
        )
        if sel_stocks_trend:
            stock_trend = (
                df_trend[df_trend["stock_name"].isin(sel_stocks_trend)]
                .groupby(["period", "stock_name"])["sentiment_score"]
                .mean().reset_index(name="avg_score")
            )
            fig_st = px.line(
                stock_trend, x="period", y="avg_score", color="stock_name",
                labels={"period": "날짜", "avg_score": "평균 감성", "stock_name": "종목"},
                template="plotly_dark",
            )
            fig_st.add_hline(y=0, line_dash="dash", line_color="gray")
            st.plotly_chart(fig_st, use_container_width=True)
    else:
        st.info("종목 데이터가 없습니다.")

    # 상위 조회수 게시글 테이블
    st.subheader("고조회수 게시글")
    top_views = (
        sent_df[sent_df["views"] > 0]
        .sort_values("views", ascending=False)
        .head(20)[["platform", "stock_name", "title", "views", "likes",
                    "sentiment_label", "post_date"]]
    )
    if not top_views.empty:
        st.dataframe(top_views, use_container_width=True)
    else:
        st.info("조회수 데이터가 없습니다.")
