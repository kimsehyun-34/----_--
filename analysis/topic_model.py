"""
LDA 토픽 모델링 모듈.
sklearn LatentDirichletAllocation + pyLDAvis 시각화
"""
from typing import Dict, List, Tuple

import numpy as np
import pandas as pd
from sklearn.decomposition import LatentDirichletAllocation
from sklearn.feature_extraction.text import CountVectorizer


def build_lda(
    texts: pd.Series,
    n_topics: int = 10,
    max_features: int = 3000,
    n_iter: int = 20,
    random_state: int = 42,
) -> Tuple[LatentDirichletAllocation, CountVectorizer, np.ndarray]:
    """
    LDA 모델 학습.

    Returns:
        (lda, vectorizer, doc_topic_matrix)
    """
    texts = texts.fillna("").astype(str)
    texts = texts[texts.str.strip() != ""]

    vec = CountVectorizer(
        max_features=max_features,
        min_df=2,
        max_df=0.95,
        token_pattern=r"[가-힣a-zA-Z0-9]{2,}",
    )
    dtm = vec.fit_transform(texts)

    lda = LatentDirichletAllocation(
        n_components=n_topics,
        max_iter=n_iter,
        learning_method="online",
        random_state=random_state,
        n_jobs=-1,
    )
    doc_topic = lda.fit_transform(dtm)
    return lda, vec, doc_topic


def get_topic_keywords(
    lda: LatentDirichletAllocation,
    vectorizer: CountVectorizer,
    n_words: int = 10,
) -> Dict[int, List[str]]:
    """각 토픽의 상위 키워드 반환."""
    feature_names = vectorizer.get_feature_names_out()
    topics = {}
    for idx, comp in enumerate(lda.components_):
        top_idx = comp.argsort()[: -n_words - 1 : -1]
        topics[idx] = [feature_names[i] for i in top_idx]
    return topics


def assign_topics(doc_topic: np.ndarray) -> np.ndarray:
    """각 문서에 주요 토픽 할당."""
    return doc_topic.argmax(axis=1)


def get_topic_labels(topics: Dict[int, List[str]]) -> Dict[int, str]:
    """토픽 상위 3 키워드를 레이블로 사용."""
    return {idx: " / ".join(words[:3]) for idx, words in topics.items()}


def topic_distribution(df: pd.DataFrame, doc_topic: np.ndarray) -> pd.DataFrame:
    """토픽별 게시글 수 집계."""
    topic_ids = assign_topics(doc_topic)
    topic_series = pd.Series(topic_ids, index=df.index[:len(topic_ids)], name="topic_id")
    dist = topic_series.value_counts().sort_index().reset_index()
    dist.columns = ["topic_id", "count"]
    return dist


def get_pyldavis_data(
    lda: LatentDirichletAllocation,
    vectorizer: CountVectorizer,
    dtm,
):
    """pyLDAvis prepare 입력값 반환."""
    try:
        import pyLDAvis
        import pyLDAvis.lda_model as lda_vis
        vis = lda_vis.prepare(lda, dtm, vectorizer)
        return vis
    except Exception as e:
        return None
