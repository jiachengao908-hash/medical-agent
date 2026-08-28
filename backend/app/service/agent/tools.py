"""
工具函数
"""

from typing import List, Dict, Any
from service.core.retrieval import retrieve_content
from service.web_search.web_search import serper_search, process_search_results


def rag_tool(query: str, user_id: str = None) -> List[Dict[str, Any]]:
    """本地文档搜索"""
    try:
        index_names = f"common,{user_id}" if user_id else "common"
        return retrieve_content(index_names, query)
    except Exception as e:
        print(f"本地搜索失败: {e}")
        if "index_not_found_exception" in str(e) or "no such index" in str(e):
            return [{"error": "知识库未初始化", "content_with_weight": "本地知识库索引不存在，请先上传文档创建知识库。"}]
        return [{"error": str(e), "content_with_weight": f"检索失败: {str(e)}"}]


def web_search_tool(query: str) -> List[str]:
    """网络搜索"""
    try:
        search_results = serper_search(query)
        snippets, _ = process_search_results(search_results)
        return snippets
    except Exception as e:
        print(f"网络搜索失败: {e}")
        return [f"搜索失败: {str(e)}"]
