"""
回答节点
"""

import json
from ..state import AgentState
from service.context_memory import build_context_prompt
from utils.domain import MEDICAL_DISCLAIMER


FINAL_ANSWER_PROMPT = """你是一个医疗问诊智能助手。请基于参考内容回答用户问题。
要求：
1. 不给出确定性诊断，不替代医生面诊。
2. 给出可能方向、补充信息建议、就医建议与风险提示。
3. 对高风险症状明确建议立即线下就医。
4. 结尾附加安全提醒。

患者上下文：
{context_prompt}

参考内容：
{memory_global}

用户问题：{user_query}
结构化问诊信息：{medical_context}

安全提醒：{medical_disclaimer}
"""


def answer_node(state: AgentState) -> AgentState:
    """回答节点：准备最终答案"""
    user_query = state["user_query"]
    memory_global = state.get("memory_global", [])
    medical_context = state.get("medical_context", {})
    session_id = state.get("session_id")

    memory_str = _format_memory_for_prompt(memory_global)
    context_prompt = build_context_prompt(session_id) if session_id else ""

    medical_context_str = json.dumps(medical_context, ensure_ascii=False) if medical_context else "无"
    final_prompt = (
        FINAL_ANSWER_PROMPT
        .replace("{context_prompt}", context_prompt)
        .replace("{memory_global}", memory_str)
        .replace("{user_query}", user_query)
        .replace("{medical_context}", medical_context_str)
        .replace("{medical_disclaimer}", MEDICAL_DISCLAIMER)
    )

    print(f"[Answer] 最终Prompt长度: {len(final_prompt)} 字符")

    return {
        **state,
        "final_answer": final_prompt,
    }


def _format_memory_for_prompt(memory_global: list) -> str:
    """格式化记忆列表为Prompt字符串"""
    if not memory_global:
        return "无检索结果"

    parts = []
    for i, item in enumerate(memory_global, 1):
        query = item.get("提问", "")
        results = item.get("结果", [])
        parts.append(f"\n【检索{i}】问题: {query}")

        if isinstance(results, list) and results:
            for j, result in enumerate(results[:3], 1):
                if isinstance(result, dict):
                    content = result.get("content_with_weight", "")
                    doc_name = result.get("document_name", "")
                    parts.append(f"  结果{j} [{doc_name}]: {content[:200]}...")
                else:
                    parts.append(f"  结果{j}: {str(result)[:200]}...")
        elif isinstance(results, str):
            parts.append(f"  结果: {results[:300]}...")

    return "\n".join(parts)
