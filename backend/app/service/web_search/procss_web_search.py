from service.web_search.web_search import serper_search, process_search_results
import chromadb
import uuid
from typing import List, Optional
from service.core.rag.nlp.model import generate_embedding

# 初始化 ChromaDB 客户端（内存模式）
chroma_client = chromadb.Client()


def _normalize_embedding(vec) -> Optional[List[float]]:
    if vec is None:
        return None
    if hasattr(vec, "tolist"):
        vec = vec.tolist()
    if not isinstance(vec, list):
        return None
    # 兼容异常嵌套结构，确保返回一维 float 列表
    if vec and isinstance(vec[0], list):
        vec = vec[0]
    try:
        normalized = [float(x) for x in vec]
    except Exception:
        return None
    if not normalized:
        return None
    return normalized


def _embed_text(text: str) -> List[float]:
    vec = _normalize_embedding(generate_embedding(text))
    if vec is None:
        # 使用固定维度零向量兜底，避免 Chroma 参数类型异常
        return [0.0] * 1024
    return vec

def store_and_query_snippets(question: str, top_k: int = 5):
    """
    将 snippets 存储到 ChromaDB，并与 question 计算相似度，返回前 top_k 条最相关的结果。

    参数:
        snippets (List[Dict]): 包含 title, url, content 的 snippets 列表
        question (str): 查询问题
        top_k (int): 返回的最相关结果数量，默认为 5

    返回:
        List[Dict]: 最相关的前 top_k 条结果，包含 title, url, content
    """
    search_results = serper_search(question)
    snippets, related_questions = process_search_results(search_results)
    if not snippets:
        return [], related_questions

    collection_name = f"temp_snippets_{uuid.uuid4().hex}"
    collection_created = False
    try:
        # 每次请求创建独立临时集合，避免并发请求互相删除或污染检索结果
        collection = chroma_client.create_collection(name=collection_name)
        collection_created = True

        # 将 snippets 存储到 ChromaDB
        for idx, snippet in enumerate(snippets):
            embedding = _embed_text(snippet["content"])
            collection.add(
                documents=[snippet["content"]],  # 存储 content 作为文档
                metadatas=[{"title": snippet["title"], "url": snippet["url"]}],  # 存储元数据
                ids=[str(idx)],  # 唯一 ID
                embeddings=[embedding],
            )

        # 使用 question 查询最相关的结果
        query_embedding = _embed_text(question)
        results = collection.query(
            query_embeddings=[query_embedding],  # 查询问题向量
            n_results=top_k  # 返回前 top_k 条结果
        )

        # 解析查询结果
        top_snippets = []
        for i in range(len(results["ids"][0])):
            content = results["documents"][0][i]
            metadata = results["metadatas"][0][i]
            top_snippets.append({
                "title": metadata["title"],
                "url": metadata["url"],
                "content": content
            })

        return top_snippets, related_questions
    finally:
        if collection_created:
            try:
                chroma_client.delete_collection(name=collection_name)
            except Exception:
                pass
