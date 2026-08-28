"""
LangGraph 医疗问诊 Agent 流式入口。

主工作流由 graph.py 和 nodes/ 下的模块化节点实现；本文件只负责：
1. 初始化 AgentState 并驱动图执行
2. 将节点进度转换为 SSE
3. 调用最终回答模型流式输出
4. 对话完成后的历史落库与上下文记忆回写
"""

import json
from typing import Generator

from service.agent.graph import build_medical_agent
from service.agent.state import AgentState
from service.core.chat import schedule_dialog_postprocessing, write_chat_to_db
from service.model_provider import (
    build_openai_client,
    get_chat_model,
    get_provider_name,
)
from utils import logger


def _format_model_error(error: Exception) -> str:
    """Convert upstream model errors into a user-facing SSE message."""
    raw = str(error)
    if "Arrearage" in raw or "overdue-payment" in raw or "Access denied" in raw:
        return (
            "模型服务暂时不可用：DashScope/百炼账号当前处于欠费或不可用状态。"
            "请检查阿里云百炼控制台的账户余额、API Key 状态和模型调用权限。"
        )
    return f"模型服务调用失败：{raw}"


def _history_documents_from_memory(memory_global: list) -> list[dict]:
    documents = []
    for item in memory_global or []:
        if not isinstance(item, dict):
            continue
        query = item.get("提问") or ""
        result = item.get("结果")
        entries = result if isinstance(result, list) else [result]
        for entry in entries:
            if isinstance(entry, dict):
                content = entry.get("content_with_weight") or entry.get("content") or entry.get("error") or ""
                documents.append({
                    "document_id": str(entry.get("document_id") or entry.get("doc_id") or entry.get("url") or ""),
                    "document_name": str(entry.get("document_name") or entry.get("title") or query),
                    "content_with_weight": str(content),
                })
            elif entry:
                documents.append({
                    "document_id": "",
                    "document_name": str(query),
                    "content_with_weight": str(entry),
                })
    return documents


def final_answer(
    user_query: str,
    medical_context: dict = None,
    session_id: str = None,
    user_id: str = None,
    local_references: list = None,
    request_id: str = None,
    cancel_event=None,
) -> Generator[str, None, None]:
    """执行模块化 LangGraph 工作流，并流式生成最终回答。"""
    initial_memory = []
    if local_references:
        initial_memory.append({
            "提问": "用户本地知识库预检索",
            "结果": local_references,
        })

    initial_state: AgentState = {
        "user_query": user_query,
        "medical_context": medical_context or {},
        "session_id": session_id,
        "user_id": user_id or "",
        "tasks": [],
        "memory_global": initial_memory,
        "need_reflection": False,
        "reflection_tasks": [],
        "final_answer": "",
        "warnings": [],
    }

    app = build_medical_agent()
    config = {"recursion_limit": 10, "configurable": {"thread_id": session_id or "default"}}

    final_state = None
    history_documents = _history_documents_from_memory(initial_memory)
    request_id = request_id or ""

    if local_references:
        yield _sse_message({
            "role": "agent",
            "content": f"本地知识库预检索完成，获取 {len(local_references)} 条结果",
            "thinking": False,
        })

    try:
        if cancel_event is not None and cancel_event.is_set():
            return
        for event in app.stream(initial_state, config=config):
            if cancel_event is not None and cancel_event.is_set():
                logger.info("深度问诊已取消: session=%s request=%s", session_id, request_id)
                return
            for node_name, output in event.items():
                print(f"[Node] {node_name}")

                if node_name == "plan":
                    tasks = output.get("tasks", [])
                    yield _sse_message({"role": "agent", "content": f"规划完成，生成 {len(tasks)} 个检索任务", "thinking": False})

                elif node_name == "execute":
                    memory = output.get("memory_global", [])
                    history_documents = _history_documents_from_memory(memory)
                    yield _sse_message({"role": "agent", "content": f"检索完成，获取 {len(memory)} 组结果", "thinking": False})

                elif node_name == "reflect" and output.get("need_reflection", False):
                    yield _sse_message({"role": "agent", "content": "反思阶段：发现信息不足，补充检索", "thinking": False})

                elif node_name == "answer":
                    final_state = output
    except Exception as e:
        if cancel_event is not None and cancel_event.is_set():
            return
        yield f"event: error\ndata: {json.dumps({'role': 'error', 'content': _format_model_error(e)}, ensure_ascii=False)}\n\n"
        yield "event: end\ndata: [DONE]\n\n"
        return

    final_prompt = (final_state or {}).get("final_answer", "")
    if cancel_event is not None and cancel_event.is_set():
        return
    if not final_prompt:
        yield f"event: error\ndata: {json.dumps({'role': 'error', 'content': '未能生成回答'}, ensure_ascii=False)}\n\n"
        yield "event: end\ndata: [DONE]\n\n"
        return

    client = build_openai_client()
    model = get_chat_model()
    provider = get_provider_name()
    system_prompt = """你是一个专业的医疗问诊智能助手。请遵循以下原则：
1. 不给出确定性诊断，不替代医生面诊
2. 给出可能方向、补充信息建议、就医建议与风险提示
3. 对高风险症状明确建议立即线下就医
4. 保持专业、友善、清晰的语气
5. 引用参考内容时注明来源"""

    completion = None
    try:
        logger.info(
            "[MODEL_CALL_START] stage=deep_research.final_answer model=%s provider=%s",
            model,
            provider,
        )
        completion = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": final_prompt},
            ],
            stream=True,
        )
        logger.info(
            "[MODEL_CALL_OK] stage=deep_research.final_answer model=%s provider=%s",
            model,
            provider,
        )
        yield _sse_message({"request_id": request_id})

        model_answer = ""
        think = ""
        for chunk in completion:
            if cancel_event is not None and cancel_event.is_set():
                logger.info("深度回答已取消: session=%s request=%s", session_id, request_id)
                return
            if chunk.choices[0].finish_reason:
                if session_id:
                    try:
                        message_id = write_chat_to_db(
                            session_id,
                            user_query,
                            model_answer,
                            history_documents,
                            [],
                            think,
                            message_id=request_id or None,
                        )
                        yield _sse_message({"message_id": message_id})
                        schedule_dialog_postprocessing(
                            session_id,
                            user_query,
                            model_answer,
                            user_id or "",
                        )
                    except Exception as db_exc:
                        logger.warning(f"deep_research 历史落库失败: session={session_id}, error={db_exc}")
                yield "event: end\ndata: [DONE]\n\n"
                break

            delta = chunk.choices[0].delta
            if delta.content:
                model_answer += delta.content
                yield _sse_message({"role": "assistant", "content": delta.content, "thinking": False})
            elif getattr(delta, "reasoning_content", None):
                think += delta.reasoning_content
                yield _sse_message({"role": "assistant", "content": delta.reasoning_content, "thinking": True})

    except Exception as e:
        if cancel_event is not None and cancel_event.is_set():
            return
        logger.exception(
            "[MODEL_CALL_FAILED] stage=deep_research.final_answer model=%s provider=%s",
            model,
            provider,
        )
        yield f"event: error\ndata: {json.dumps({'role': 'error', 'content': str(e)}, ensure_ascii=False)}\n\n"
        yield "event: end\ndata: [DONE]\n\n"
    finally:
        close = getattr(completion, "close", None)
        if callable(close):
            try:
                close()
            except Exception:
                pass


def _sse_message(payload: dict) -> str:
    return f"event: message\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n"
