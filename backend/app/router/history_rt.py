import json
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, Query, Security
from sqlalchemy.orm import Session
from utils.database import get_db
from models.message import KnowledgeBase  
from schemas.message import FilestResponse , SessionListResponse, SessionResponse, DeleteFileRequest
from fastapi_jwt import JwtAuthorizationCredentials
from service.auth import access_security, can_upload_common_knowledge
from service.core.rag.utils.es_conn import ESConnection
from service.context_memory import remove_dialog_from_context
from service.session_access import require_session_owner
from utils import logger
from typing import List
from sqlalchemy import text ,select 

router = APIRouter()


def _parse_recommended_questions(value) -> list[str]:
    if not value:
        return []
    if isinstance(value, list):
        return [str(item).strip().strip('"') for item in value if str(item).strip()]

    raw = str(value).strip()
    if not raw:
        return []

    try:
        parsed = json.loads(raw)
        if isinstance(parsed, list):
            return [str(item).strip().strip('"') for item in parsed if str(item).strip()]
    except json.JSONDecodeError:
        pass

    cleaned = raw.strip('{}"')
    if not cleaned:
        return []
    return [q.strip().strip('"') for q in cleaned.split(",") if q.strip()]


def _format_snapshot_time(timestamp) -> str:
    try:
        return datetime.fromtimestamp(int(timestamp)).strftime("%Y-%m-%d %H:%M:%S")
    except Exception:
        return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _messages_from_context_snapshot(db: Session, session_id: str) -> list[dict]:
    row = db.execute(
        text("""
            SELECT recent_messages
            FROM session_context_snapshots
            WHERE session_id = :session_id
        """),
        {"session_id": session_id},
    ).mappings().fetchone()
    if not row or not row.get("recent_messages"):
        return []

    try:
        raw_messages = json.loads(row["recent_messages"])
    except json.JSONDecodeError:
        return []

    normalized = []
    for raw in raw_messages:
        try:
            msg = json.loads(raw) if isinstance(raw, str) else raw
        except json.JSONDecodeError:
            continue
        if isinstance(msg, dict) and msg.get("role") in {"user", "assistant"}:
            normalized.append(msg)

    messages = []
    pending_user = None
    for index, msg in enumerate(normalized):
        if msg.get("role") == "user":
            pending_user = msg
            continue
        if msg.get("role") == "assistant":
            messages.append({
                "message_id": f"snapshot-{index}",
                "session_id": session_id,
                "user_question": (pending_user or {}).get("content", ""),
                "model_answer": msg.get("content", ""),
                "documents": "[]",
                "recommended_questions": [],
                "think": "",
                "created_at": _format_snapshot_time(msg.get("timestamp")),
            })
            pending_user = None

    return messages

############################
#   获取文档列表
############################

@router.get("/get_files/", response_model=List[FilestResponse])
async def get_documents_by_user_id(
    credentials: JwtAuthorizationCredentials = Security(access_security),
    db: Session = Depends(get_db)
):
    try:
        user_id = str(credentials.subject.get("user_id"))
        user_name = str(credentials.subject.get("user_name") or "")
        if not user_id:
            raise HTTPException(status_code=401, detail="Invalid authentication credentials")

        # 构建查询语句
        visible_user_ids = [user_id]
        if can_upload_common_knowledge(user_name):
            visible_user_ids.append("common")
        stmt = select(KnowledgeBase).where(KnowledgeBase.user_id.in_(visible_user_ids))
        
        # 执行查询
        result = db.execute(stmt).scalars().all()
        print(result)  # 打印查询结果

        # 如果没有找到文档，返回空列表
        if not result:
            return []

        # 将查询结果转换为 Pydantic 模型
        documents = [
            FilestResponse(
                user_id=row.user_id,
                file_name=row.file_name,
                knowledge_scope="common" if row.user_id == "common" else "personal",
                created_at=row.created_at.isoformat(),
                updated_at=row.updated_at.isoformat()
            )
            for row in result
        ]

        return documents

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# 删除文件接口
@router.delete("/delete_file/", status_code=200)
async def delete_file_by_name(
    file_name: str,  # user-provided file name
    scope: str = Query("personal"),
    credentials: JwtAuthorizationCredentials = Security(access_security),
    db: Session = Depends(get_db)
):
    try:
        user_id = str(credentials.subject.get("user_id"))
        user_name = str(credentials.subject.get("user_name") or "")
        if not user_id:
            raise HTTPException(status_code=401, detail="Invalid authentication credentials")
        if scope not in {"personal", "common"}:
            raise HTTPException(status_code=400, detail="Invalid scope")
        if scope == "common" and not can_upload_common_knowledge(user_name):
            raise HTTPException(status_code=403, detail="只有通用知识库管理员可以删除通用知识")

        target_user_id = "common" if scope == "common" else user_id

        # 构建查询语句：查找符合条件的记录
        stmt = select(KnowledgeBase).where(
            KnowledgeBase.user_id == target_user_id,
            KnowledgeBase.file_name == file_name
        )

        # 执行查询
        result = db.execute(stmt).scalars().first()

        # 如果没有找到对应的记录，返回 404 错误
        if not result:
            raise HTTPException(status_code=404, detail="File not found")

        # 先删除 ES 中的文档 chunks，再删除 PG 元数据，避免知识库列表已删但仍可召回
        deleted_chunks = ESConnection().delete_by_doc(target_user_id, file_name)

        # 删除记录
        db.delete(result)
        db.commit()  # 提交事务

        # 返回成功消息
        return {"message": "File deleted successfully", "deleted_chunks": deleted_chunks}

    except HTTPException:
        raise
    except Exception as e:
        # 捕获异常并返回 500 错误
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/get_messages/")
async def get_messages_by_session_id(
    session_id: str,
    credentials: JwtAuthorizationCredentials = Security(access_security),
    db: Session = Depends(get_db)
):
    try:
        user_id = str(credentials.subject.get("user_id"))
        if not user_id:
            raise HTTPException(status_code=401, detail="Invalid authentication credentials")
        require_session_owner(db, session_id, user_id)

        # 查询 messages 表中对应 session_id 的消息
        messages_data = db.execute(
            text("""
                SELECT message_id, session_id, user_question, model_answer, documents, recommended_questions, think, created_at
                FROM messages
                WHERE session_id = :session_id
                ORDER BY created_at ASC
            """),
            {"session_id": session_id}
        ).fetchall()

        # 构造返回数据
        messages = []
        for message in messages_data:
            recommended_questions = _parse_recommended_questions(message.recommended_questions)
            messages.append(
                {
                    "message_id": message.message_id,
                    "session_id": message.session_id,
                    "user_question": message.user_question,
                    "model_answer":message.model_answer,
                    "documents" : message.documents,
                    "recommended_questions" : recommended_questions,
                    "think" : message.think,
                    "created_at": message.created_at.strftime("%Y-%m-%d %H:%M:%S")
                }
            )

        if messages:
            return messages

        return _messages_from_context_snapshot(db, session_id)

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to retrieve messages: {str(e)}"
        )


@router.delete("/delete_message/{message_id}")
async def delete_message(
    message_id: str,
    credentials: JwtAuthorizationCredentials = Security(access_security),
    db: Session = Depends(get_db),
):
    user_id = str(credentials.subject.get("user_id"))
    if not user_id:
        raise HTTPException(status_code=401, detail="Invalid authentication credentials")

    row = db.execute(
        text(
            """
            SELECT m.session_id, m.user_question, m.model_answer
            FROM messages AS m
            JOIN sessions AS s ON s.session_id = m.session_id
            WHERE m.message_id::text = :message_id
              AND s.user_id = :user_id
            """
        ),
        {"message_id": message_id, "user_id": user_id},
    ).mappings().fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Message not found")

    db.execute(
        text("DELETE FROM messages WHERE message_id::text = :message_id"),
        {"message_id": message_id},
    )
    db.execute(
        text(
            """
            UPDATE sessions
            SET updated_at = CURRENT_TIMESTAMP
            WHERE session_id = :session_id AND user_id = :user_id
            """
        ),
        {"session_id": row["session_id"], "user_id": user_id},
    )
    db.commit()
    try:
        remove_dialog_from_context(
            row["session_id"],
            row["user_question"],
            row["model_answer"],
            user_id,
        )
    except Exception as exc:
        logger.warning(
            "消息已删除，但上下文缓存同步失败: session=%s error=%s",
            row["session_id"],
            exc,
        )
    return {"status": "success", "message": "Message deleted"}
    
@router.get("/get_sessions/", response_model=SessionListResponse)
async def get_sessions_by_user_id(
    credentials: JwtAuthorizationCredentials = Security(access_security),
    db: Session = Depends(get_db)
):
    try:
        user_id = str(credentials.subject.get("user_id"))
        if not user_id:
            raise HTTPException(status_code=401, detail="Invalid authentication credentials")


        # 查询 sessions 表中对应 user_id 的所有会话
        sessions_data = db.execute(
            text("""
                SELECT *
                FROM sessions
                WHERE user_id = :user_id
                ORDER BY updated_at DESC, created_at DESC
            """),
            {"user_id": user_id}
        ).fetchall()

        # 构造返回数据
        sessions = []
        for session in sessions_data:
            sessions.append(
                SessionResponse(
                    session_id=session.session_id,
                    session_name=session.session_name,
                    user_id=session.user_id,
                    created_at=session.created_at.strftime("%Y-%m-%d %H:%M:%S"),
                    updated_at=session.updated_at.strftime("%Y-%m-%d %H:%M:%S")
                )
            )

        return {"user_id": user_id, "sessions": sessions}

    except HTTPException as e:
        raise e
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=str(e)
        )
