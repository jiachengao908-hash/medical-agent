"""
LangGraph 图构建
"""

from typing import Literal
from langgraph.graph import StateGraph, END
from langgraph.checkpoint.memory import MemorySaver

from .state import AgentState
from .nodes import plan_node, execute_node, reflect_node, answer_node


def should_reflect(state: AgentState) -> Literal["reflect", "answer"]:
    """条件路由：判断是否需要反思"""
    memory_global = state.get("memory_global", [])

    if not memory_global:
        print("[Router] 无检索结果，跳过反思")
        return "answer"

    # 已经完成一轮反思，不再继续循环
    if state.get("need_reflection", False):
        print("[Router] 已完成反思，跳过反思")
        return "answer"

    total_results = sum(
        len(item.get("结果", [])) if isinstance(item.get("结果"), list) else 1
        for item in memory_global
    )

    if total_results <= 2:
        print(f"[Router] 检索结果较少 ({total_results} 条)，进入反思")
        return "reflect"

    print(f"[Router] 检索结果充足 ({total_results} 条)，跳过反思")
    return "answer"


def after_reflect(state: AgentState) -> Literal["execute", "answer"]:
    """反思后的路由决策"""
    reflection_tasks = state.get("reflection_tasks", [])

    if reflection_tasks:
        print(f"[Router] 有 {len(reflection_tasks)} 个补充任务，返回执行")
        # 将反思任务合并到主任务列表
        return "execute"

    print("[Router] 无补充任务，进入回答")
    return "answer"


def build_medical_agent():
    """构建医疗问诊 Agent 工作流图"""
    workflow = StateGraph(AgentState)

    # 添加节点
    workflow.add_node("plan", plan_node)
    workflow.add_node("execute", execute_node)
    workflow.add_node("reflect", reflect_node)
    workflow.add_node("answer", answer_node)

    # 设置入口点
    workflow.set_entry_point("plan")

    # 添加边
    workflow.add_edge("plan", "execute")

    # 条件路由：执行后判断是否反思
    workflow.add_conditional_edges(
        "execute",
        should_reflect,
        {"reflect": "reflect", "answer": "answer"}
    )

    # 反思后的条件路由
    workflow.add_conditional_edges(
        "reflect",
        after_reflect,
        {"execute": "execute", "answer": "answer"}
    )

    # 结束边
    workflow.add_edge("answer", END)

    # 编译图
    memory = MemorySaver()
    return workflow.compile(checkpointer=memory)
