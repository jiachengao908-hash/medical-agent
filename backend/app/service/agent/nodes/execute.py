"""
执行节点
"""

from typing import Dict, Any
from concurrent.futures import ThreadPoolExecutor

from ..state import AgentState
from ..tools import rag_tool, web_search_tool
from service.core.retrieval_metrics import (
    build_retrieval_metrics,
    print_retrieval_metrics,
    record_retrieval_metrics,
)

TOOL_DOC = "本地文档搜索"
TOOL_WEB = "网络搜索"


def execute_node(state: AgentState) -> AgentState:
    """执行节点：执行所有规划阶段生成的任务"""
    # reflect 节点生成的补充任务优先使用，否则使用 plan 节点的原始任务
    reflection_tasks = state.get("reflection_tasks", [])
    tasks = reflection_tasks if reflection_tasks else state.get("tasks", [])
    existing_memory = list(state.get("memory_global", []))

    if not tasks:
        print("[Execute] 没有任务需要执行")
        return {**state, "memory_global": existing_memory, "reflection_tasks": []}

    print(f"[Execute] 开始执行 {len(tasks)} 个任务")

    memory = existing_memory
    warnings = []

    # 使用线程池并发执行任务
    with ThreadPoolExecutor(max_workers=5) as executor:
        for action in tasks:
            if not isinstance(action, dict):
                continue

            action_name = action.get("action_name")
            prompt = action.get("prompt")

            if not action_name or not prompt:
                continue

            print(f'  → 执行 {action_name}: "{prompt[:50]}..."')

            try:
                # 在线程池中执行
                if action_name == TOOL_DOC:
                    user_id = state.get("user_id", "")
                    result = rag_tool(prompt, user_id=user_id)
                elif action_name == TOOL_WEB:
                    result = web_search_tool(prompt)
                else:
                    result = f"未知的动作类型: {action_name}"

                memory.append({"提问": prompt, "结果": result})

                # 记录检索指标
                try:
                    metrics = build_retrieval_metrics(
                        action_name=action_name,
                        prompt=prompt,
                        result=result,
                        top_k=5,
                    )
                    metrics_file = record_retrieval_metrics(metrics)
                    print_retrieval_metrics(metrics, metrics_file=metrics_file)
                except Exception as metrics_exc:
                    print(f"记录检索指标失败: {metrics_exc}")

            except Exception as e:
                print(f"执行失败: {e}")
                if action_name == TOOL_DOC and _is_local_retrieval_unavailable_error(e):
                    warnings.append({
                        "type": "local_retrieval_unavailable",
                        "tool": action_name,
                        "prompt": prompt,
                        "message": "本地知识库检索暂时不可用",
                    })

    print(f"[Execute] 完成，获取 {len(memory)} 条结果")

    return {
        **state,
        "memory_global": memory,
        "warnings": state.get("warnings", []) + warnings,
        "reflection_tasks": [],
    }


def _is_local_retrieval_unavailable_error(error: Exception) -> bool:
    """检查是否为本地检索服务不可用"""
    message = str(error).lower()
    keywords = [
        "connection refused",
        "failed to establish a new connection",
        "connection error",
        "max retries exceeded",
        "localhost",
    ]
    return any(k in message for k in keywords)
