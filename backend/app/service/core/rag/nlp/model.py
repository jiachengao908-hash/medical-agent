from llama_index.core.data_structs import Node
from llama_index.core.schema import NodeWithScore
from llama_index.postprocessor.dashscope_rerank import DashScopeRerank
import numpy as np

import os
from env_loader import load_project_env
from utils import logger
from service.model_provider import (
    build_openai_client,
    get_embedding_dimensions,
    get_embedding_model,
    get_provider_name,
)

load_project_env()


def _fallback_scores(count: int):
    if count <= 0:
        return np.array([])
    if count == 1:
        return np.array([1.0])
    return np.linspace(1.0, 0.8, num=count)


def rerank_similarity(query, texts):
    if not texts:
        return np.array([]), None

    api_key = os.getenv("DASHSCOPE_API_KEY")
    if not api_key:
        logger.info("[MODEL_CALL_FALLBACK] stage=rag.rerank_similarity reason=no_dashscope_key")
        return _fallback_scores(len(texts)), None
    # 创建节点列表
    nodes = [NodeWithScore(node=Node(text=text), score=1.0) for text in texts]

    # 初始化 DashScopeRerank
    dashscope_rerank = DashScopeRerank(top_n=len(texts), api_key=api_key) 

    # 执行重排序
    logger.info("[MODEL_CALL_START] stage=rag.rerank_similarity model=DashScopeRerank provider=dashscope")
    try:
        results = dashscope_rerank.postprocess_nodes(nodes, query_str=query)
    except Exception as exc:
        logger.warning(
            "[MODEL_CALL_FALLBACK] stage=rag.rerank_similarity model=DashScopeRerank provider=dashscope reason=%s",
            exc,
        )
        return _fallback_scores(len(texts)), None
    if not results:
        logger.warning(
            "[MODEL_CALL_FALLBACK] stage=rag.rerank_similarity model=DashScopeRerank provider=dashscope reason=empty_result"
        )
        return _fallback_scores(len(texts)), None
    logger.info("[MODEL_CALL_OK] stage=rag.rerank_similarity model=DashScopeRerank provider=dashscope")

    # 提取分数
    scores = [res.score for res in results]
    if len(scores) != len(texts):
        logger.warning(
            "[MODEL_CALL_FALLBACK] stage=rag.rerank_similarity model=DashScopeRerank provider=dashscope reason=score_count_mismatch expected=%s actual=%s",
            len(texts),
            len(scores),
        )
        return _fallback_scores(len(texts)), None
    scores = np.array(scores)

    # 返回分数和一个占位符
    return scores, None

# 知识库和web搜索重拍序
def rerank_results(query, texts):
    if not texts:
        return np.array([]), []

    api_key = os.getenv("DASHSCOPE_API_KEY")
    if not api_key:
        top_texts = texts[:5]
        logger.info("[MODEL_CALL_FALLBACK] stage=rag.rerank_results reason=no_dashscope_key")
        return _fallback_scores(len(top_texts)), top_texts
    
    # 创建节点列表
    nodes = [NodeWithScore(node=Node(text=text), score=1.0) for text in texts]

    # 初始化 DashScopeRerank，设置 top_n 为 5，表示返回 top 5 的结果
    dashscope_rerank = DashScopeRerank(top_n=5, api_key=api_key)

    # 执行重排序
    logger.info("[MODEL_CALL_START] stage=rag.rerank_results model=DashScopeRerank provider=dashscope")
    try:
        results = dashscope_rerank.postprocess_nodes(nodes, query_str=query)
    except Exception as exc:
        logger.warning(
            "[MODEL_CALL_FALLBACK] stage=rag.rerank_results model=DashScopeRerank provider=dashscope reason=%s",
            exc,
        )
        top_texts = texts[:5]
        return _fallback_scores(len(top_texts)), top_texts
    if not results:
        logger.warning(
            "[MODEL_CALL_FALLBACK] stage=rag.rerank_results model=DashScopeRerank provider=dashscope reason=empty_result"
        )
        top_texts = texts[:5]
        return _fallback_scores(len(top_texts)), top_texts
    logger.info("[MODEL_CALL_OK] stage=rag.rerank_results model=DashScopeRerank provider=dashscope")

    # 提取分数和对应的文本
    top_scores = [res.score for res in results]
    top_texts = [res.node.text for res in results]

    # 将分数转换为 NumPy 数组
    top_scores = np.array(top_scores)

    # 返回 top 5 的分数和对应的文本
    return top_scores, top_texts


def generate_embedding(
    text: str,
    api_key: str = None,
    base_url: str = None,
    model_name: str = None,
    dimensions: int = None,
    encoding_format: str = "float",
):
    model_name = model_name or get_embedding_model()
    dimensions = dimensions or get_embedding_dimensions()
    client = build_openai_client()
    provider = get_provider_name()

    # 调用 OpenAI 的嵌入接口
    try:
        logger.info(
            "[MODEL_CALL_START] stage=rag.embedding model=%s provider=%s dimensions=%s",
            model_name,
            provider,
            dimensions,
        )
        completion = client.embeddings.create(
            model=model_name,
            input=text,
            dimensions=dimensions,
            encoding_format=encoding_format
        )
        logger.info(
            "[MODEL_CALL_OK] stage=rag.embedding model=%s provider=%s dimensions=%s",
            model_name,
            provider,
            dimensions,
        )
        embedding = completion.data[0].embedding
        return embedding
    except Exception as e:
        logger.exception(
            "[MODEL_CALL_FAILED] stage=rag.embedding model=%s provider=%s dimensions=%s",
            model_name,
            provider,
            dimensions,
        )
        print(f"OpenAI API 请求失败: {e}")
        return None
