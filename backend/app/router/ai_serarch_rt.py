from fastapi import APIRouter, Body, Depends, UploadFile, File, HTTPException, Query, Security, status
from pathlib import Path, PurePosixPath
import re
import uuid
import json
import zipfile
from schemas.chat import ChatRequest
from fastapi.responses import StreamingResponse
import os
from env_loader import load_project_env
from typing import List
from fastapi_jwt import JwtAuthorizationCredentials
from sqlalchemy import text
from sqlalchemy.orm import Session
from service.auth import access_security, can_upload_common_knowledge
from service.core.file_parse import execute_insert_process, inspect_file_content
from service.core.api.utils.file_utils import get_project_base_directory
from database.knowledgebase_operations import get_user_history_questions
from service.core.retrieval import retrieve_content
from service.core.chat import get_chat_completion
from service.core.rag.nlp.model import rerank_results
from utils import logger
from typing import List, Optional
from database.knowledgebase_operations import insert_knowledgebase, verify_user_knowledgebase
from service.web_search.procss_web_search import store_and_query_snippets
from service.agent.agent import final_answer
from typing import List
from utils.prompt import DirectAnswerPrompt
from service.core.triage import detect_emergency, build_emergency_message
from service.core.knowledge_intent import has_explicit_local_knowledge_intent
from service.context_memory import (
    build_context_prompt,
    end_session_context,
    get_medical_context,
    save_medical_context,
    init_session_context,
    restore_session_context,
)
from service.generation_control import (
    cancel_generation,
    register_generation,
    unregister_generation,
)
from service.session_access import require_session_owner
from utils.database import get_db

# 加载项目环境变量
load_project_env()

router = APIRouter()

MAX_UPLOAD_FILES = 10
MAX_UPLOAD_BYTES = int(os.getenv("MAX_UPLOAD_BYTES", str(20 * 1024 * 1024)))
UPLOAD_CHUNK_BYTES = 1024 * 1024
MAX_DOCX_ENTRIES = int(os.getenv("MAX_DOCX_ENTRIES", "2000"))
MAX_DOCX_UNCOMPRESSED_BYTES = int(
    os.getenv("MAX_DOCX_UNCOMPRESSED_BYTES", str(100 * 1024 * 1024))
)
SAFE_SESSION_ID = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


def _safe_upload_name(raw_name: Optional[str]) -> tuple[str, str]:
    name = (raw_name or "").strip()
    if (
        not name
        or name in {".", ".."}
        or "/" in name
        or "\\" in name
        or "\x00" in name
        or len(name) > 180
    ):
        raise HTTPException(status_code=400, detail="文件名不合法")

    suffix = Path(name).suffix.lower()
    if suffix not in {".pdf", ".docx"}:
        raise HTTPException(
            status_code=400,
            detail=f"不支持的文件类型: {suffix or 'unknown'}，仅支持 .pdf 和 .docx",
        )
    return name, suffix


async def _save_upload_limited(file: UploadFile, target: Path) -> int:
    total = 0
    try:
        with target.open("xb") as buffer:
            while True:
                chunk = await file.read(UPLOAD_CHUNK_BYTES)
                if not chunk:
                    break
                total += len(chunk)
                if total > MAX_UPLOAD_BYTES:
                    raise HTTPException(
                        status_code=413,
                        detail=f"单个文件不能超过 {MAX_UPLOAD_BYTES // (1024 * 1024)} MB",
                    )
                buffer.write(chunk)
        if total == 0:
            raise HTTPException(status_code=400, detail="不能上传空文件")
        return total
    except Exception:
        target.unlink(missing_ok=True)
        raise
    finally:
        await file.close()


def _validate_upload_content(file_path: Path, suffix: str) -> None:
    if suffix == ".pdf":
        with file_path.open("rb") as source:
            if source.read(5) != b"%PDF-":
                raise HTTPException(status_code=400, detail="PDF 文件内容或格式不合法")
        return

    if not zipfile.is_zipfile(file_path):
        raise HTTPException(status_code=400, detail="DOCX 文件内容或格式不合法")

    try:
        with zipfile.ZipFile(file_path) as archive:
            entries = archive.infolist()
            if len(entries) > MAX_DOCX_ENTRIES:
                raise HTTPException(status_code=413, detail="DOCX 内部文件数量过多")

            total_uncompressed = 0
            for entry in entries:
                archive_path = PurePosixPath(entry.filename)
                if archive_path.is_absolute() or ".." in archive_path.parts:
                    raise HTTPException(status_code=400, detail="DOCX 内含不安全路径")
                total_uncompressed += entry.file_size
                if total_uncompressed > MAX_DOCX_UNCOMPRESSED_BYTES:
                    raise HTTPException(status_code=413, detail="DOCX 解压后内容过大")

            required_files = {"[Content_Types].xml", "word/document.xml"}
            if not required_files.issubset(set(archive.namelist())):
                raise HTTPException(status_code=400, detail="DOCX 文件结构不完整")
    except zipfile.BadZipFile as exc:
        raise HTTPException(status_code=400, detail="DOCX 文件内容或格式不合法") from exc


def _managed_sync_stream(generator, session_id: str, request_id: str, cancel_event):
    try:
        yield from generator
    finally:
        close = getattr(generator, "close", None)
        if callable(close):
            close()
        unregister_generation(session_id, request_id, cancel_event)


def _raise_if_cancelled(cancel_event) -> None:
    if cancel_event is not None and cancel_event.is_set():
        raise HTTPException(status_code=499, detail="Generation cancelled")


def _is_local_retrieval_unavailable_error(error: Exception) -> bool:
    message = str(error).lower()
    keywords = [
        "connection refused",
        "failed to establish a new connection",
        "connection error",
        "max retries exceeded",
        "localhost",
    ]
    return any(k in message for k in keywords)


def _compose_medical_question(message: str, medical_context: Optional[dict]) -> str:
    if not medical_context:
        return message

    fields = {
        "age": "年龄",
        "gender": "性别",
        "duration": "病程",
        "temperature": "体温",
        "history": "既往史",
        "allergies": "过敏史",
        "medications": "当前用药",
    }
    lines = []
    for key, label in fields.items():
        value = medical_context.get(key)
        if value not in (None, "", []):
            lines.append(f"{label}: {value}")

    if not lines:
        return message

    context_block = "\n".join(lines)
    return f"{message}\n\n[结构化问诊信息]\n{context_block}"


def _emergency_stream(message: str):
    payload = {"role": "assistant", "content": message, "thinking": False}
    yield f"event: message\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n"
    yield "event: end\ndata: [DONE]\n\n"



##################################
# 创建一个新的对话 Session
##################################

@router.post("/create_session")
async def create_session(
    credentials: JwtAuthorizationCredentials = Security(access_security),
    db: Session = Depends(get_db),
):
    try:
        user_id = str(credentials.subject.get("user_id"))
        if not user_id:
            raise HTTPException(status_code=401, detail="Invalid authentication credentials")

        session_id = str(uuid.uuid4()).replace("-", "")[:16]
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
                "session_name": "新对话",
            },
        )
        db.commit()
        init_session_context(session_id)

        return {
            "session_id": session_id,
            "status": "success",
            "message": "Session created successfully"
        }
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail=str(e)
        )


@router.post("/end_session/")
async def end_session(
    session_id: str = Query(...),
    credentials: JwtAuthorizationCredentials = Security(access_security),
    db: Session = Depends(get_db),
):
    try:
        user_id = str(credentials.subject.get("user_id"))
        if not user_id:
            raise HTTPException(status_code=401, detail="Invalid authentication credentials")
        require_session_owner(db, session_id, user_id)

        persisted = end_session_context(session_id, user_id)
        return {
            "session_id": session_id,
            "status": "success" if persisted else "skipped",
            "message": "Session context persisted and Redis keys cleaned" if persisted else "No active Redis context to persist"
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=str(e)
        )
    
@router.post("/upload_files/")
async def upload_files(
    credentials: JwtAuthorizationCredentials = Security(access_security),
    session_id: Optional[str] = Query(None),
    is_public: bool = Query(False),
    files: List[UploadFile] = File(...),
    db: Session = Depends(get_db),
):
    try:
        user_id = str(credentials.subject.get("user_id"))
        user_name = str(credentials.subject.get("user_name") or "")
        if not user_id:
            raise HTTPException(status_code=401, detail="Invalid authentication credentials")
        if is_public and not can_upload_common_knowledge(user_name):
            raise HTTPException(status_code=403, detail="只有通用知识库管理员可以上传通用知识")
        if not files or len(files) > MAX_UPLOAD_FILES:
            raise HTTPException(status_code=400, detail=f"每次最多上传 {MAX_UPLOAD_FILES} 个文件")
        if session_id is not None:
            if not SAFE_SESSION_ID.fullmatch(session_id):
                raise HTTPException(status_code=400, detail="会话 ID 不合法")
            require_session_owner(db, session_id, user_id)

        storage_root = Path(get_project_base_directory(), "storage", "file").resolve()
        scope_name = (
            "common"
            if is_public
            else f"session-{session_id}" if session_id else f"user-{user_id}"
        )
        session_dir = (storage_root / scope_name).resolve()
        session_dir.relative_to(storage_root)
        session_dir.mkdir(parents=True, exist_ok=True)

        uploaded = []
        target_index = "common" if is_public else user_id
        for file in files:
            file_name, suffix = _safe_upload_name(file.filename)
            file_id = str(uuid.uuid4())
            file_path = session_dir / f"{file_id}{suffix}"
            await _save_upload_limited(file, file_path)
            try:
                _validate_upload_content(file_path, suffix)
                execute_insert_process(str(file_path), file_name, target_index)
                logger.info("数据插入es")
                insert_knowledgebase(target_index, file_name)
                logger.info("数据插入pg")
            except Exception:
                file_path.unlink(missing_ok=True)
                raise
            uploaded.append(
                {
                    "file_id": file_id,
                    "file_name": file_name,
                    "url": f"uploaded:{file_id}",
                }
            )

        return {
            "status": "success",
            "message": "文件解析成功",
            "files": uploaded,
            "file_id": uploaded[0]["file_id"],
            "url": uploaded[0]["url"],
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.exception(e)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )


@router.post("/debug_parse/")
async def debug_parse(
    file: UploadFile = File(...),
    credentials: JwtAuthorizationCredentials = Security(access_security),
):
    user_id = str(credentials.subject.get("user_id"))
    if not user_id:
        raise HTTPException(status_code=401, detail="Invalid authentication credentials")
    file_name, suffix = _safe_upload_name(file.filename)
    storage_dir = Path(get_project_base_directory(), "storage", "file", "debug").resolve()
    storage_dir.mkdir(parents=True, exist_ok=True)
    file_path = storage_dir / f"{uuid.uuid4()}{suffix}"
    try:
        await _save_upload_limited(file, file_path)
        _validate_upload_content(file_path, suffix)
        result = inspect_file_content(str(file_path), preview_chars=1200)
        return {
            "status": "success",
            "file_name": file_name,
            **result,
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.exception(e)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e),
        )
    finally:
        file_path.unlink(missing_ok=True)


@router.post("/cancel_generation/")
async def cancel_active_generation(
    session_id: str = Query(...),
    request_id: str = Query(...),
    credentials: JwtAuthorizationCredentials = Security(access_security),
    db: Session = Depends(get_db),
):
    user_id = str(credentials.subject.get("user_id"))
    if not user_id:
        raise HTTPException(status_code=401, detail="Invalid authentication credentials")
    require_session_owner(db, session_id, user_id)
    cancelled = cancel_generation(session_id, request_id)
    return {
        "status": "success",
        "message": "Generation cancellation requested" if cancelled else "Generation already stopped",
        "cancelled": cancelled,
    }
    
##################################
# ai搜索
################################## 

@router.post("/ai_search/")
def ai_search(
    credentials: JwtAuthorizationCredentials = Security(access_security),
    session_id: str = Query(...),
    request: ChatRequest = Body(..., description="User message"),
    db: Session = Depends(get_db),
):
    request_id = None
    cancel_event = None
    try:
        user_id = str(credentials.subject.get("user_id"))
        if not user_id:
            raise HTTPException(status_code=401, detail="Invalid authentication credentials")
        require_session_owner(db, session_id, user_id)
        request_id = str(request.request_id or uuid.uuid4())
        cancel_event = register_generation(session_id, request_id)

        restore_session_context(session_id, user_id)
        _raise_if_cancelled(cancel_event)

        # 保存结构化问诊信息到 Redis，并读取合并后的患者上下文
        save_medical_context(session_id, request.medical_context)
        medical_context = get_medical_context(session_id)

        question = _compose_medical_question(request.message, medical_context)
        emergency_check = detect_emergency(request.message, medical_context)
        if emergency_check["is_emergency"]:
            unregister_generation(session_id, request_id, cancel_event)
            cancel_event = None
            return StreamingResponse(
                _emergency_stream(build_emergency_message(emergency_check["matched_keywords"])),
                media_type="text/event-stream",
            )

        # 验证是否存在可检索知识库：通用知识库或当前用户个人知识库
        has_knowledgebase = (
            verify_user_knowledgebase("common") or verify_user_knowledgebase(user_id)
        )

        knowledgebase_results = []
        if has_knowledgebase:
            try:
                # 执行知识库检索
                explicit_document_request = has_explicit_local_knowledge_intent(request.message)
                references = retrieve_content(
                    f"common,{user_id}",
                    question,
                    similarity_threshold=0.0 if explicit_document_request else 0.25,
                )
                _raise_if_cancelled(cancel_event)
                print("知识库查询结果：\n")
                knowledgebase_results = [ref['content_with_weight'] for ref in references]
                print(knowledgebase_results)
            except Exception as retrieval_exc:
                if _is_local_retrieval_unavailable_error(retrieval_exc):
                    warning_message = "本地知识库检索暂时不可用（向量检索服务连接失败），当前回答将主要基于网络信息。"
                    knowledgebase_results = [warning_message]
                    logger.warning(warning_message)
                else:
                    raise
        else:
            # 如果用户没有知识库，跳过知识库查询，继续执行其他逻辑
            print("知识库未找到相关查询结果：\n")
            pass

        # 从 Redis 加载上下文（替代原有的 PG 查询历史）
        context_prompt = build_context_prompt(session_id)
        # 保留 PG 历史查询作为兜底
        history_questions = get_user_history_questions(session_id)
        _raise_if_cancelled(cancel_event)

        print("上下文 Prompt：\n")
        print(context_prompt)


        # 处理web搜索结果
        top_snippets, related_questions = store_and_query_snippets(question)
        _raise_if_cancelled(cancel_event)
        web_results = [item["content"] for item in top_snippets]

        final_reference = knowledgebase_results + web_results

        # 大模型生成（使用增强的 Prompt 模板，包含结构化上下文）
        final_prompt = DirectAnswerPrompt % (context_prompt, final_reference, history_questions, question)
        
        print(final_prompt)

        # 返回流式响应
        generator = get_chat_completion(
            session_id,
            question,
            knowledgebase_results,
            user_id,
            final_prompt,
            related_questions,
            top_snippets,
            request_id=request_id,
            cancel_event=cancel_event,
        )
        return StreamingResponse(
            _managed_sync_stream(generator, session_id, request_id, cancel_event),
            media_type="text/event-stream"
        )

    
    except HTTPException as e:
        if request_id and cancel_event is not None:
            unregister_generation(session_id, request_id, cancel_event)
        # 捕获 HTTPException 并重新抛出，保持状态码和详情
        raise e
    except Exception as e:
        if request_id and cancel_event is not None:
            unregister_generation(session_id, request_id, cancel_event)
        logger.exception(e)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )

@router.post("/deep_research/")
def deep_research(
    credentials: JwtAuthorizationCredentials = Security(access_security),
    session_id: str = Query(...),
    request: ChatRequest = Body(..., description="User message"),
    db: Session = Depends(get_db),
):
    request_id = None
    cancel_event = None
    try:
        user_id = str(credentials.subject.get("user_id"))
        if not user_id:
            raise HTTPException(status_code=401, detail="Invalid authentication credentials")
        require_session_owner(db, session_id, user_id)
        request_id = str(request.request_id or uuid.uuid4())
        cancel_event = register_generation(session_id, request_id)

        restore_session_context(session_id, user_id)
        _raise_if_cancelled(cancel_event)

        # 保存结构化问诊信息到 Redis，并读取合并后的患者上下文
        save_medical_context(session_id, request.medical_context)
        medical_context = get_medical_context(session_id)

        question = _compose_medical_question(request.message, medical_context)
        emergency_check = detect_emergency(request.message, medical_context)
        if emergency_check["is_emergency"]:
            unregister_generation(session_id, request_id, cancel_event)
            cancel_event = None
            return StreamingResponse(
                _emergency_stream(build_emergency_message(emergency_check["matched_keywords"])),
                media_type="text/event-stream",
            )

        local_references = []
        explicit_document_request = has_explicit_local_knowledge_intent(request.message)
        has_knowledgebase = (
            verify_user_knowledgebase("common") or verify_user_knowledgebase(user_id)
        )
        if explicit_document_request and has_knowledgebase:
            try:
                local_references = retrieve_content(
                    f"common,{user_id}",
                    question,
                    similarity_threshold=0.0,
                )
                _raise_if_cancelled(cancel_event)
                logger.info(
                    "深度问诊本地知识库预检索完成: user=%s count=%s",
                    user_id,
                    len(local_references),
                )
            except Exception as retrieval_exc:
                if _is_local_retrieval_unavailable_error(retrieval_exc):
                    logger.warning("深度问诊本地知识库暂时不可用: %s", retrieval_exc)
                else:
                    raise
        elif has_knowledgebase:
            logger.info(
                "深度问诊未检测到明确文档意图，跳过强制知识库预检索: user=%s",
                user_id,
            )

        print("处理问题：")
        print(question)
        # 返回流式响应
        _raise_if_cancelled(cancel_event)
        generator = final_answer(
                question,
                medical_context,
                session_id,
                user_id=user_id,
                local_references=local_references,
                request_id=request_id,
                cancel_event=cancel_event,
            )
        return StreamingResponse(
            _managed_sync_stream(generator, session_id, request_id, cancel_event),
            media_type="text/event-stream"
        )

    
    except HTTPException as e:
        if request_id and cancel_event is not None:
            unregister_generation(session_id, request_id, cancel_event)
        # 捕获 HTTPException 并重新抛出，保持状态码和详情
        raise e
    except Exception as e:
        if request_id and cancel_event is not None:
            unregister_generation(session_id, request_id, cancel_event)
        logger.exception(e)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )
