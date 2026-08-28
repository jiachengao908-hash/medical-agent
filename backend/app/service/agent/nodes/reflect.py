"""
反思节点
"""

import json
from typing import List, Dict, Any
from langchain_core.messages import SystemMessage, HumanMessage

from ..state import AgentState
from service.model_provider import build_chat_openai


REFLECT_PROMPT = """你是一个医疗问诊智能助手的反思模块。你的任务：
1. 分析用户查询
2. 基于当前信息判断是否还需要补充检索

## 当前信息
{memory_global}

## 规则
- 如果信息充分，返回空列表 []
- 如果信息不足，最多新增 3 个检索问题
- 使用以下工具名：本地文档搜索 / 网络搜索

只输出 JSON 列表：
[
  {"action_name": "工具名称", "prompts": "单个新增问题"}
]
"""


def reflect_node(state: AgentState) -> AgentState:
    """反思节点：基于当前检索结果判断是否需要补充检索"""
    user_query = state["user_query"]
    memory_global = state.get("memory_global", [])

    if not memory_global:
        print("[Reflect] 无检索结果，跳过反思")
        return {
            **state,
            "need_reflection": False,
            "reflection_tasks": [],
        }

    llm = build_chat_openai(temperature=0)

    memory_str = json.dumps(memory_global, ensure_ascii=False, indent=2)
    prompt = REFLECT_PROMPT.replace("{memory_global}", memory_str)

    messages = [
        SystemMessage(content=prompt),
        HumanMessage(content=f"用户查询：{user_query}")
    ]

    response = llm.invoke(messages)
    reflection_tasks = _adjust_format(_parse_reflection_result(response.content))

    need_reflection = len(reflection_tasks) > 0

    print(f"[Reflect] 需要补充检索 = {need_reflection}")

    return {
        **state,
        "need_reflection": need_reflection,
        "reflection_tasks": reflection_tasks,
    }


def _parse_reflection_result(content: str) -> List[Dict[str, Any]]:
    """解析反思结果"""
    try:
        result = json.loads(content.strip())
        if isinstance(result, list):
            return result
        return []
    except json.JSONDecodeError:
        import re
        match = re.search(r'(\[.*?\])', content, re.DOTALL)
        if match:
            try:
                return json.loads(match.group(1))
            except json.JSONDecodeError:
                pass
        return []


def _adjust_format(tasks: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Normalize reflection output to the format consumed by execute_node."""
    adjusted = []
    for item in tasks:
        action_name = item.get("action_name")
        prompts = item.get("prompts", item.get("prompt", []))
        if isinstance(prompts, str):
            prompts = [prompts]
        for prompt in prompts:
            if action_name and prompt:
                adjusted.append({"action_name": action_name, "prompt": prompt})
    return adjusted
