"""
Context Memory 管理模块
实现分层记忆架构：工作记忆 / 短期记忆(Redis) / 长期记忆(PostgreSQL)
"""
import json
import asyncio
from sqlalchemy import text
from utils.redis_client import redis_client as redis
from utils import logger
from service.model_provider import (
    build_openai_client,
    get_fast_model,
    get_provider_name,
)

SESSION_TTL = 7200  # 2小时
MAX_MESSAGES_BEFORE_COMPRESS = 30  # 超过15轮(30条)触发压缩
SLIDING_WINDOW_SIZE = 20  # 保留最近10轮(20条)
PROMPT_INJECT_SIZE = 6  # 注入最近3轮(6条)到Prompt

# ─── 实体抽取 Prompt ───

ENTITY_EXTRACTION_PROMPT = """从以下医疗对话中提取结构化信息。只提取本轮新出现的信息，不要重复已有内容。

## 本轮对话
用户：{user_message}
助手：{assistant_message}

## 已有信息
{existing_entities}

## 提取规则
1. 症状：名称、持续时间、部位、严重程度
2. 用药：药名、剂量、频次、用药原因
3. 既往史：疾病名称、确诊时间、当前状态
4. 过敏史：过敏原、反应类型
5. 时间线：症状出现/变化的时间节点
6. 如果本轮无新信息，返回空对象

请输出 JSON：
{{"symptoms": [], "medications": [], "history": [], "allergies": [], "timeline": []}}
仅包含本轮新增内容。"""

SUMMARY_PROMPT = """请将以下医疗问诊对话压缩为摘要，保留所有关键医疗信息：
1. 患者描述的所有症状及变化
2. 已讨论的可能原因
3. 已给出的建议
4. 待确认的信息

对话内容：
{messages}

请输出简洁的摘要（不超过300字）。"""


# ─── Key 生成 ───

def _msg_key(session_id: str) -> str:
    return f"session:{session_id}:messages"

def _ctx_key(session_id: str) -> str:
    return f"session:{session_id}:medical_context"

def _ent_key(session_id: str) -> str:
    return f"session:{session_id}:entities"

def _summary_key(session_id: str) -> str:
    return f"session:{session_id}:summary"


def _has_redis_context(session_id: str) -> bool:
    return any(redis.exists(key_fn(session_id)) for key_fn in (_msg_key, _ctx_key, _ent_key, _summary_key))


def _get_db_session():
    from utils.database import get_db

    return next(get_db())


def _ensure_snapshot_table(db):
    db.execute(text("""
        CREATE TABLE IF NOT EXISTS session_context_snapshots (
            session_id VARCHAR(16) PRIMARY KEY,
            user_id VARCHAR(255),
            medical_context TEXT,
            entities TEXT,
            summary TEXT,
            recent_messages TEXT,
            updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
    """))


def _json_dumps(value) -> str:
    return json.dumps(value or {}, ensure_ascii=False)


def _snapshot_from_redis(session_id: str) -> dict:
    return {
        "medical_context": redis.hgetall(_ctx_key(session_id)),
        "entities": redis.hgetall(_ent_key(session_id)),
        "summary": redis.get(_summary_key(session_id)) or "",
        "recent_messages": redis.lrange(_msg_key(session_id), 0, -1),
    }


# ─── 会话初始化 ───

def init_session_context(session_id: str, medical_context: dict = None):
    """创建会话时初始化 Redis Keys"""
    if medical_context:
        for key, value in medical_context.items():
            if value not in (None, "", []):
                redis.hset(_ctx_key(session_id), key, str(value))
        redis.expire(_ctx_key(session_id), SESSION_TTL)


# ─── 对话历史缓存 ───

def append_message(session_id: str, role: str, content: str):
    """追加一条对话消息到 Redis"""
    import time
    msg = json.dumps({"role": role, "content": content, "timestamp": int(time.time())}, ensure_ascii=False)
    redis.rpush(_msg_key(session_id), msg)
    _refresh_ttl(session_id)


def get_recent_messages(session_id: str, count: int = SLIDING_WINDOW_SIZE) -> list:
    """获取最近 N 条消息"""
    return redis.lrange(_msg_key(session_id), -count, -1)


def remove_dialog_from_context(
    session_id: str,
    user_message: str,
    assistant_message: str,
    user_id: str = None,
) -> bool:
    """Remove one exact user/assistant pair from short-term context."""
    raw_messages = redis.lrange(_msg_key(session_id), 0, -1)
    parsed = []
    for raw in raw_messages:
        try:
            parsed.append(json.loads(raw))
        except (TypeError, json.JSONDecodeError):
            parsed.append(None)

    pair_index = None
    for index in range(len(parsed) - 2, -1, -1):
        user_item = parsed[index]
        assistant_item = parsed[index + 1]
        if (
            isinstance(user_item, dict)
            and isinstance(assistant_item, dict)
            and user_item.get("role") == "user"
            and assistant_item.get("role") == "assistant"
            and user_item.get("content") == user_message
            and assistant_item.get("content") == assistant_message
        ):
            pair_index = index
            break

    if pair_index is None:
        return False

    remaining = raw_messages[:pair_index] + raw_messages[pair_index + 2:]
    redis.delete(_msg_key(session_id))
    if remaining:
        redis.rpush(_msg_key(session_id), *remaining)
        redis.expire(_msg_key(session_id), SESSION_TTL)
    persist_session_context(session_id, user_id)
    return True


# ─── 结构化问诊信息 ───

def save_medical_context(session_id: str, medical_context: dict):
    """保存/更新前端表单提交的结构化问诊信息"""
    if not medical_context:
        return
    for key, value in medical_context.items():
        if value not in (None, "", []):
            redis.hset(_ctx_key(session_id), key, str(value))
    redis.expire(_ctx_key(session_id), SESSION_TTL)


def get_medical_context(session_id: str) -> dict:
    return redis.hgetall(_ctx_key(session_id))


def persist_session_context(session_id: str, user_id: str = None) -> bool:
    """将 Redis 中的会话上下文快照回写到 PostgreSQL，用作恢复兜底。"""
    if not session_id or not _has_redis_context(session_id):
        return False

    snapshot = _snapshot_from_redis(session_id)
    db = _get_db_session()
    try:
        _ensure_snapshot_table(db)
        db.execute(
            text("""
                INSERT INTO session_context_snapshots (
                    session_id, user_id, medical_context, entities, summary, recent_messages, updated_at
                )
                VALUES (
                    :session_id, :user_id, :medical_context, :entities, :summary, :recent_messages, CURRENT_TIMESTAMP
                )
                ON CONFLICT (session_id) DO UPDATE SET
                    user_id = COALESCE(EXCLUDED.user_id, session_context_snapshots.user_id),
                    medical_context = EXCLUDED.medical_context,
                    entities = EXCLUDED.entities,
                    summary = EXCLUDED.summary,
                    recent_messages = EXCLUDED.recent_messages,
                    updated_at = CURRENT_TIMESTAMP
            """),
            {
                "session_id": session_id,
                "user_id": user_id,
                "medical_context": _json_dumps(snapshot["medical_context"]),
                "entities": _json_dumps(snapshot["entities"]),
                "summary": snapshot["summary"],
                "recent_messages": json.dumps(snapshot["recent_messages"], ensure_ascii=False),
            },
        )
        db.commit()
        return True
    except Exception as e:
        db.rollback()
        logger.warning(f"会话上下文快照回写失败: session={session_id}, error={e}")
        return False
    finally:
        db.close()


def restore_session_context(session_id: str, user_id: str = None) -> bool:
    """Redis 上下文缺失时，从 PostgreSQL 快照恢复到 Redis。"""
    if not session_id:
        return False
    if _has_redis_context(session_id):
        _refresh_ttl(session_id)
        return True

    db = _get_db_session()
    try:
        _ensure_snapshot_table(db)
        if user_id:
            row = db.execute(
                text("""
                    SELECT medical_context, entities, summary, recent_messages
                    FROM session_context_snapshots
                    WHERE session_id = :session_id
                      AND (user_id IS NULL OR user_id = :user_id)
                """),
                {"session_id": session_id, "user_id": user_id},
            ).mappings().fetchone()
        else:
            row = db.execute(
                text("""
                    SELECT medical_context, entities, summary, recent_messages
                    FROM session_context_snapshots
                    WHERE session_id = :session_id
                """),
                {"session_id": session_id},
            ).mappings().fetchone()

        if not row:
            return False

        medical_context = json.loads(row.get("medical_context") or "{}")
        entities = json.loads(row.get("entities") or "{}")
        recent_messages = json.loads(row.get("recent_messages") or "[]")
        summary = row.get("summary") or ""

        if medical_context:
            redis.hset(_ctx_key(session_id), mapping={k: str(v) for k, v in medical_context.items()})
        if entities:
            redis.hset(_ent_key(session_id), mapping={k: str(v) for k, v in entities.items()})
        if summary:
            redis.set(_summary_key(session_id), summary)
        if recent_messages:
            redis.delete(_msg_key(session_id))
            for msg in recent_messages:
                redis.rpush(_msg_key(session_id), msg if isinstance(msg, str) else json.dumps(msg, ensure_ascii=False))

        _refresh_ttl(session_id)
        logger.info(f"会话上下文已从 PG 快照恢复: session={session_id}")
        return True
    except Exception as e:
        logger.warning(f"会话上下文恢复失败: session={session_id}, error={e}")
        return False
    finally:
        db.close()


# ─── 实体抽取（异步） ───

async def extract_entities_async(session_id: str, user_msg: str, assistant_msg: str):
    """异步提取实体，不阻塞主对话流程"""
    try:
        existing = redis.hgetall(_ent_key(session_id))

        client = build_openai_client()
        model = get_fast_model()
        provider = get_provider_name()
        prompt = ENTITY_EXTRACTION_PROMPT.format(
            user_message=user_msg,
            assistant_message=assistant_msg,
            existing_entities=json.dumps(existing, ensure_ascii=False) if existing else "{}",
        )
        logger.info(
            "[MODEL_CALL_START] stage=context_memory.entity_extraction model=%s provider=%s",
            model,
            provider,
        )
        completion = client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": prompt}],
            response_format={"type": "json_object"},
        )
        logger.info(
            "[MODEL_CALL_OK] stage=context_memory.entity_extraction model=%s provider=%s",
            model,
            provider,
        )
        raw = completion.choices[0].message.content
        new_entities = json.loads(raw)

        # 增量合并
        for field, values in new_entities.items():
            if values:
                existing_values = json.loads(existing.get(field, "[]"))
                merged = existing_values + values
                redis.hset(_ent_key(session_id), field, json.dumps(merged, ensure_ascii=False))

        # 同步更新 medical_context 中的过敏史
        if new_entities.get("allergies"):
            current = redis.hget(_ctx_key(session_id), "allergies") or ""
            new_items = []
            for a in new_entities["allergies"]:
                if isinstance(a, dict):
                    new_items.append(a.get("allergen", str(a)))
                else:
                    new_items.append(str(a))
            new_allergies = "；".join(new_items)
            updated = f"{current}；{new_allergies}" if current else new_allergies
            redis.hset(_ctx_key(session_id), "allergies", updated)

        redis.expire(_ent_key(session_id), SESSION_TTL)
        persist_session_context(session_id)
        logger.info(f"实体抽取完成: session={session_id}")
    except Exception as e:
        logger.exception("[MODEL_CALL_FAILED] stage=context_memory.entity_extraction")
        logger.warning(f"实体抽取失败(不影响主流程): {e}")


# ─── 上下文 Prompt 构建 ───

def build_context_prompt(session_id: str) -> str:
    """从 Redis 构建上下文 Prompt 片段，替代原有的 get_user_history_questions"""
    medical_ctx = get_medical_context(session_id)
    entities = redis.hgetall(_ent_key(session_id))
    recent_messages = get_recent_messages(session_id)
    summary = redis.get(_summary_key(session_id))

    parts = []

    # 患者基本信息
    if medical_ctx:
        parts.append("【患者基本信息】")
        field_names = {
            "age": "年龄", "gender": "性别", "duration": "病程",
            "temperature": "体温", "history": "既往史",
            "allergies": "过敏史", "medications": "当前用药",
        }
        for key, label in field_names.items():
            if medical_ctx.get(key):
                parts.append(f"- {label}：{medical_ctx[key]}")

    # 已采集症状 & 时间线
    if entities:
        symptoms = json.loads(entities.get("symptoms", "[]"))
        timeline = json.loads(entities.get("timeline", "[]"))
        if symptoms:
            parts.append("\n【已采集症状】")
            for s in symptoms:
                parts.append(f"- {s}")
        if timeline:
            parts.append("\n【症状时间线】")
            for t in timeline:
                parts.append(f"- {t}")

    # 历史摘要
    if summary:
        parts.append(f"\n【历史对话摘要】\n{summary}")

    # 近期对话
    if recent_messages:
        parts.append(f"\n【近期对话】（最近{min(len(recent_messages), PROMPT_INJECT_SIZE) // 2}轮）")
        for msg_json in recent_messages[-PROMPT_INJECT_SIZE:]:
            try:
                msg = json.loads(msg_json)
                role = "用户" if msg["role"] == "user" else "助手"
                parts.append(f"{role}：{msg['content'][:200]}")
            except (json.JSONDecodeError, KeyError):
                continue

    return "\n".join(parts)


# ─── 上下文压缩 ───

async def compress_context_if_needed(session_id: str):
    """对话历史超过阈值时触发摘要压缩"""
    msg_count = redis.llen(_msg_key(session_id))
    if msg_count <= MAX_MESSAGES_BEFORE_COMPRESS:
        return

    old_messages = redis.lrange(_msg_key(session_id), 0, -SLIDING_WINDOW_SIZE - 1)
    if not old_messages:
        return

    formatted = []
    for m in old_messages:
        try:
            msg = json.loads(m)
            role = "用户" if msg["role"] == "user" else "助手"
            formatted.append(f"{role}：{msg['content']}")
        except (json.JSONDecodeError, KeyError):
            continue

    try:
        client = build_openai_client()
        model = get_fast_model()
        provider = get_provider_name()
        logger.info(
            "[MODEL_CALL_START] stage=context_memory.summary_compression model=%s provider=%s",
            model,
            provider,
        )
        completion = client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": SUMMARY_PROMPT.format(messages="\n".join(formatted))}],
        )
        logger.info(
            "[MODEL_CALL_OK] stage=context_memory.summary_compression model=%s provider=%s",
            model,
            provider,
        )
        summary_text = completion.choices[0].message.content
        redis.set(_summary_key(session_id), summary_text, ex=SESSION_TTL)
        # 裁剪早期消息
        redis.ltrim(_msg_key(session_id), -SLIDING_WINDOW_SIZE, -1)
        persist_session_context(session_id)
        logger.info(f"上下文压缩完成: session={session_id}")
    except Exception as e:
        logger.exception("[MODEL_CALL_FAILED] stage=context_memory.summary_compression")
        logger.warning(f"上下文压缩失败: {e}")


# ─── TTL 续期 ───

def _refresh_ttl(session_id: str):
    """活跃会话续期所有 Key"""
    for key_fn in (_msg_key, _ctx_key, _ent_key, _summary_key):
        k = key_fn(session_id)
        if redis.exists(k):
            redis.expire(k, SESSION_TTL)


# ─── 会话清理 ───

def cleanup_session_context(session_id: str):
    """会话正常结束时清理 Redis Keys"""
    for key_fn in (_msg_key, _ctx_key, _ent_key, _summary_key):
        redis.delete(key_fn(session_id))


def end_session_context(session_id: str, user_id: str = None) -> bool:
    """正常结束会话：先回写 PostgreSQL 快照，再清理 Redis 短期上下文。"""
    persisted = persist_session_context(session_id, user_id)
    if persisted:
        cleanup_session_context(session_id)
    return persisted


# ─── 对话完成后的后处理 ───

def on_dialog_complete(session_id: str, user_msg: str, assistant_msg: str, user_id: str = None):
    """每轮对话完成后调用：缓存消息 + 异步抽取实体 + 检查压缩"""
    append_message(session_id, "user", user_msg)
    append_message(session_id, "assistant", assistant_msg)
    persist_session_context(session_id, user_id)

    async def _run_postprocessing():
        await extract_entities_async(session_id, user_msg, assistant_msg)
        await compress_context_if_needed(session_id)

    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        asyncio.run(_run_postprocessing())
    else:
        loop.create_task(_run_postprocessing())
