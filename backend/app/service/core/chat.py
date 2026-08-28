import json
import uuid
from threading import Thread
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from utils.database import get_db
from fastapi import HTTPException
from utils import logger
from service.web_search.web_search import serper_images, serper_videos
from service.context_memory import on_dialog_complete
from service.model_provider import (
    build_openai_client,
    get_chat_model,
    get_fast_model,
    get_provider_name,
)
def generate_recommended_questions(user_question, retrieved_content):
    """
    根据用户提问和检索到的内容生成推荐问题。

    :param user_question: 用户提问
    :param retrieved_content: 检索到的内容
    :return: 推荐问题列表
    """
    # 示例：基于用户提问和检索内容生成推荐问题

    # 判断 contents 是否为空
    if not retrieved_content:
        formatted_references = "知识库没有找到相关内容, 请结合你自己的知识回答"
    else:
        # 格式化参考内容
        formatted_references = "\n".join([f"[{ref['id']}] {ref['content_with_weight']}" for ref in retrieved_content])

   # 构造提示词
    prompt = f"""
    请根据以下用户提问和检索到的内容，生成 3 个相关的推荐问题：
    用户提问：{user_question}
    检索内容：{formatted_references}

    要求：
    1. 每个问题以“问题X：”开头，X 为问题编号。
    2. 每个问题后面紧跟具体问题内容。
    3. 返回一个 JSON 对象，包含一个字段 "recommended_questions"，值为问题列表。

    输出格式示例：
    {{
      "recommended_questions": [
        "问题1：具体问题内容1",
        "问题2：具体问题内容2",
        "问题3：具体问题内容3"
      ]
    }}
    
    请严格按照上述格式返回 JSON 对象。
    """
    
    # 调用大模型生成推荐问题
    client = build_openai_client()
    model = get_fast_model()
    provider = get_provider_name()
    logger.info(
        "[MODEL_CALL_START] stage=ai_search.recommended_questions model=%s provider=%s",
        model,
        provider,
    )
    try:
        completion = client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": prompt}],
            response_format={"type": "json_object"},
            stream=False,
        )
    except Exception:
        logger.exception(
            "[MODEL_CALL_FAILED] stage=ai_search.recommended_questions model=%s provider=%s",
            model,
            provider,
        )
        raise
    logger.info(
        "[MODEL_CALL_OK] stage=ai_search.recommended_questions model=%s provider=%s",
        model,
        provider,
    )

    # 提取生成的推荐问题
    if completion.choices:
        response = completion.choices[0].message.content
        try:
            # 解析 JSON 响应
            response_json = json.loads(response)
            recommended_questions = response_json.get("recommended_questions")
            print("推荐的问题：\n")
            print(recommended_questions)
            return recommended_questions
        except json.JSONDecodeError:
            print("Failed to parse JSON response.")
            return []
    return []

def generate_session_name(user_question):
    prompt = f"""
    请根据以下用户提问，生成一个简洁且具有代表性的会话名称：
    用户提问：{user_question}

    要求：
    1. 会话名称应简洁明了，能够概括用户提问的主题。
    2. 返回一个 JSON 对象，包含一个字段 "session_name"，值为生成的会话名称。

    输出格式示例：
    {{
      "session_name": "会话名称内容"
    }}

    请严格按照上述格式返回 JSON 对象。
    """
    
    # 调用大模型生成会话名称
    try:
        client = build_openai_client()
        model = get_fast_model()
        provider = get_provider_name()
        logger.info(
            "[MODEL_CALL_START] stage=ai_search.session_name model=%s provider=%s",
            model,
            provider,
        )
        completion = client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": prompt}],
            response_format={"type": "json_object"},
            stream=False,
        )
        logger.info(
            "[MODEL_CALL_OK] stage=ai_search.session_name model=%s provider=%s",
            model,
            provider,
        )

        # 提取生成的会话名称
        if completion.choices:
            response = completion.choices[0].message.content
            try:
                # 解析 JSON 响应
                response_json = json.loads(response)
                session_name = response_json.get("session_name")
                print("生成的会话名称：\n")
                print(session_name)
                return session_name
            except json.JSONDecodeError:
                print("Failed to parse JSON response.")
                return user_question
    except Exception as e:
        logger.exception("[MODEL_CALL_FAILED] stage=ai_search.session_name")
        print(f"An error occurred: {e}")
        return user_question


def write_chat_to_db(
    session_id: str,
    user_question: str,
    model_answer: str,
    retrieval_content,
    recommended_questions,
    think,
    message_id: str = None,
) -> str:
    """
    将对话数据写入数据库。

    :param session_id: 会话 ID
    :param user_question: 用户问题
    :param model_answer: 大模型的回答
    :param retrieval_content: 检索内容
    """
    db = next(get_db())  # 获取数据库会话
    try:
        documents_json = json.dumps(retrieval_content, ensure_ascii=False)
        recommended_questions_json = json.dumps(recommended_questions or [], ensure_ascii=False)

        persisted_message_id = message_id or str(uuid.uuid4())
        db.execute(
            text(
                """
                INSERT INTO messages (
                    message_id, session_id, user_question, model_answer,
                    documents, recommended_questions, think
                )
                VALUES (
                    CAST(:message_id AS UUID), :session_id, :user_question,
                    :model_answer, :documents, :recommended_questions, :think
                )
                """
            ),
            {
                "message_id": persisted_message_id,
                "session_id": session_id,
                "user_question": user_question,
                "model_answer": model_answer,
                "documents": documents_json,
                "recommended_questions": recommended_questions_json,
                "think": think,
            }
        )
        db.commit()
        logger.info("对话数据插入成功。。。")
        return persisted_message_id
    except Exception as e:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail=f"Failed to write to database: {str(e)}"
        )
    finally:
        db.close()

def update_session_name(session_id: str, question: str, user_id: str):
    """
    根据 session_id 查数据库的表 sessions，有的话直接跳过，没有的话先生成 session_name，再插入。

    :param session_id: 会话 ID
    :param user_id: 用户 ID
    """
    db = next(get_db())  # 获取数据库会话
    try:
        # 查询 sessions 表中是否存在该 session_id
        query_result = db.execute(
            text("""
                SELECT session_name
                FROM sessions
                WHERE session_id = :session_id AND user_id = :user_id
            """),
            {"session_id": session_id, "user_id": user_id}
        ).fetchone()

        if query_result:
            current_name = query_result[0]
            session_name = current_name
            if question and current_name in (None, "", "新对话"):
                session_name = generate_session_name(question) or question[:80]
            db.execute(
                text("""
                    UPDATE sessions
                    SET session_name = :session_name,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE session_id = :session_id AND user_id = :user_id
                """),
                {
                    "session_id": session_id,
                    "user_id": user_id,
                    "session_name": session_name,
                }
            )
            db.commit()
            logger.info(f"Session {session_id} already exists, refreshed updated_at.")
        else:
            if question:
                session_name = generate_session_name(question)
                db.execute(
                    text(
                        """
                        INSERT INTO sessions (session_id, user_id, session_name)
                        VALUES (:session_id, :user_id, :session_name)
                        """
                    ),
                    {
                        "session_id": session_id,
                        "user_id": user_id,
                        "session_name": session_name
                    }
                )
                db.commit()
                logger.info("会话数据插入成功。。。")
                print(f"New session {session_id} inserted with name: {session_name}")
            else:
                print(f"Failed to retrieve question for session {session_id}, skipping insertion.")
    except SQLAlchemyError as e:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail=f"Database operation failed: {str(e)}"
        )
    finally:
        db.close()

def schedule_dialog_postprocessing(
    session_id: str,
    question: str,
    model_answer: str,
    user_id: str,
) -> None:
    """Run expensive context extraction and session naming off the SSE path."""
    def worker():
        try:
            on_dialog_complete(session_id, question, model_answer, user_id)
        except Exception as exc:
            logger.warning("对话上下文后处理失败: session=%s error=%s", session_id, exc)
        try:
            update_session_name(session_id, question, user_id)
        except Exception as exc:
            logger.warning("会话命名失败: session=%s error=%s", session_id, exc)

    Thread(target=worker, daemon=True, name=f"dialog-post-{session_id}").start()


def get_chat_completion(
    session_id,
    question,
    retrieved_content,
    user_id,
    final_prompt,
    related_questions,
    snippets,
    request_id=None,
    cancel_event=None,
):
    """
    获取流式聊天完成结果，并按照指定格式输出。

    :param session_id: 会话 ID（可选，如需区分不同会话可传入）
    :param question: 用户问题
    :return: 流式输出的生成器，每个元素为符合 SSE 格式的字符串
    """

    completion = None
    request_id = request_id or str(uuid.uuid4())
    try:
        if cancel_event is not None and cancel_event.is_set():
            return
        # 初始化 OpenAI 客户端
        client = build_openai_client()
        model = get_chat_model()
        provider = get_provider_name()

        # 创建聊天完成请求
        logger.info(
            "[MODEL_CALL_START] stage=ai_search.final_answer model=%s provider=%s",
            model,
            provider,
        )
        completion = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "user", "content": final_prompt}
            ],
            stream=True,
        )
        logger.info(
            "[MODEL_CALL_OK] stage=ai_search.final_answer model=%s provider=%s",
            model,
            provider,
        )
        yield f"event: message\ndata: {json.dumps({'request_id': request_id})}\n\n"

        # 返回知识库检索内容
        message = {
            "documents": retrieved_content,
        }
        json_message = json.dumps(message)
        yield f"event: message\ndata: {json_message}\n\n"

        # 返回web搜索内容
        message = {
            "web_search": snippets,
        }
        json_message = json.dumps(message)
        yield f"event: message\ndata: {json_message}\n\n"

        # 处理流式响应
        model_answer = ""  # 用于存储大模型的回答
        think = "" # 用于存储思考过程
        for chunk in completion:
            if cancel_event is not None and cancel_event.is_set():
                logger.info("生成已取消: session=%s request=%s", session_id, request_id)
                return
            # print("原始 chunk 数据:", chunk)
            if chunk.choices[0].finish_reason:
                # 返回推荐问题
                message = {
                    "recommended_questions": related_questions,
                }
                json_message = json.dumps(message)
                yield f"event: message\ndata: {json_message}\n\n"

                # 返回图片视频搜索结果
                if cancel_event is not None and cancel_event.is_set():
                    return
                image_results = serper_images(q=question, hl="zh-cn")
                video_results = serper_videos(q=question, hl="zh-cn")
                message = {
                    "image_results": image_results,
                }
                json_message = json.dumps(message)
                yield f"event: message\ndata: {json_message}\n\n"
                message = {
                    "video_results": video_results,
                }
                json_message = json.dumps(message)
                yield f"event: message\ndata: {json_message}\n\n"

                if cancel_event is not None and cancel_event.is_set():
                    return
                message_id = write_chat_to_db(
                    session_id,
                    question,
                    model_answer,
                    retrieved_content,
                    related_questions,
                    think,
                    message_id=request_id,
                )
                yield f"event: message\ndata: {json.dumps({'message_id': message_id})}\n\n"
                schedule_dialog_postprocessing(
                    session_id,
                    question,
                    model_answer,
                    user_id,
                )
                yield "event: end\ndata: [DONE]\n\n"
                break
            else:
                # 实时输出消息
                delta = chunk.choices[0].delta
                if delta.content:
                    model_answer += delta.content  # 累加大模型的回答
                    message = {
                        "role": "assistant",
                        "content": delta.content,
                        "thinking": False,
                    }
                    json_message = json.dumps(message)
                    yield f"event: message\ndata: {json_message}\n\n"
                elif getattr(delta, "reasoning_content", None):
                    think += delta.reasoning_content
                    message = {
                        "role": "assistant",
                        "content": delta.reasoning_content,
                        "thinking": True,
                    }
                    json_message = json.dumps(message)
                    yield f"event: message\ndata: {json_message}\n\n"

    except GeneratorExit:
        if cancel_event is not None:
            cancel_event.set()
        raise
    except Exception as e:
        if cancel_event is not None and cancel_event.is_set():
            return
        logger.exception("[MODEL_CALL_FAILED] stage=ai_search.final_answer")
        # 发生错误时返回错误信息
        error_message = {
            "role": "error",
            "content": str(e)
        }
        json_error_message = json.dumps(error_message)
        yield f"event: error\ndata: {json_error_message}\n\n"
        yield "event: end\ndata: [DONE]\n\n"
    finally:
        close = getattr(completion, "close", None)
        if callable(close):
            try:
                close()
            except Exception:
                pass
