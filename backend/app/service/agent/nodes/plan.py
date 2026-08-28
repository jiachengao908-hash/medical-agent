"""
规划节点
"""

import json
from typing import List, Dict, Any
from langchain_core.messages import SystemMessage, HumanMessage

from ..state import AgentState
from service.model_provider import build_chat_openai


PLAN_PROMPT = """你是一个医疗问诊智能助手的规划模块。你的任务：
1. 分析用户查询
2. 判断使用哪些工具补充信息（本地文档搜索或网络搜索）
3. 将用户的原始查询拆解或延伸为1-2个相关问题，以获取更全面的信息

## 可用工具
1. 本地文档搜索：检索院内知识库（疾病科普、检查解读、用药说明、就医流程、术后随访、常见问答）
2. 网络搜索：检索公开且较新的医疗健康信息

## 工具选择规则
- 优先本地文档搜索：当问题是通用科普、流程、院内规则、稳定医学知识。
- 使用网络搜索：当问题涉及最新指南更新、药品监管通告、近期公共卫生信息、或知识库明显缺失。
- 非医疗闲聊可返回空列表。

## 输出格式
只输出 JSON 列表：
[
  {
    "action_name": "本地文档搜索" 或 "网络搜索",
    "prompts": ["原问题", "扩展问题1", "扩展问题2"]
  }
]
如果不需要工具，输出空列表 []。
"""


def plan_node(state: AgentState) -> AgentState:
    """规划节点"""
    user_query = state["user_query"]

    llm = build_chat_openai(temperature=0)

    messages = [
        SystemMessage(content=PLAN_PROMPT),
        HumanMessage(content=f"用户查询：{user_query}")
    ]

    response = llm.invoke(messages)

    tasks = _parse_plan_result(response.content)
    tasks = _adjust_format(tasks)

    print(f"[Plan] 生成 {len(tasks)} 个任务")

    return {**state, "tasks": tasks}


def _parse_plan_result(content: str) -> List[Dict[str, Any]]:
    """解析规划结果"""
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
    """展平任务列表"""
    adjusted = []
    for item in tasks:
        action_name = item.get("action_name")
        prompts = item.get("prompts", [])
        if isinstance(prompts, str):
            prompts = [prompts]
        for prompt in prompts:
            adjusted.append({"action_name": action_name, "prompt": prompt})
    return adjusted
