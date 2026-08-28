"""
LangGraph 状态定义
"""

from typing import TypedDict, List, Dict, Any, Optional


class AgentState(TypedDict):
    """Agent 状态"""
    user_query: str
    medical_context: Optional[Dict[str, Any]]
    session_id: Optional[str]
    user_id: Optional[str]
    tasks: List[Dict[str, Any]]
    memory_global: List[Dict[str, Any]]
    need_reflection: bool
    reflection_tasks: List[Dict[str, Any]]
    final_answer: str
    warnings: List[Dict[str, Any]]
