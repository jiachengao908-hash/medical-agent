# 智能医疗问诊 Agent - 技术方案文档

## 一、项目概述

### 1.1 项目背景

本项目是一个基于大语言模型和 RAG（检索增强生成）技术的智能医疗问诊系统。系统通过自然语言对话的方式，理解用户健康问题，从医疗知识库和网络资源中检索相关信息，为用户提供智能化的健康咨询服务。

### 1.2 核心功能

| 功能模块 | 描述 |
|---------|------|
| **智能对话** | 支持多轮对话，理解上下文，提供流畅的交互体验 |
| **知识库检索** | 基于 Elasticsearch 的向量检索，支持用户上传医疗文档 |
| **网络搜索** | 集成 Serper API，获取最新的医疗健康信息 |
| **Agent 智能规划** | 自动规划检索策略，选择最优信息来源 |
| **分诊系统** | 识别高风险症状，提供就医建议 |
| **多模态输出** | 支持文本、图片、视频等多种媒体内容 |
| **流式响应** | SSE 服务器推送事件，实时展示 AI 回复和思考过程 |
| **会话管理** | 支持多会话管理，历史记录查询 |

### 1.3 技术特点

- **双路检索融合**：本地知识库 + 网络搜索，确保信息全面性
- **向量相似度 + 词项相似度混合检索**：提高检索准确性
- **Agent 反思机制**：自动判断是否需要补充检索
- **紧急情况识别**：实时监测高风险症状，提供就医建议
- **结构化问诊**：支持录入年龄、性别、病程等结构化信息

---

## 二、系统架构

### 2.1 整体架构图

```
┌─────────────────────────────────────────────────────────────────────┐
│                        前端层 (React/Vue)                      │
│                    - 对话界面                                    │
│                    - 文件上传                                    │
│                    - 会话管理                                    │
└────────────────────────┬────────────────────────────────────────────┘
                         │ HTTP/SSE
┌────────────────────────▼────────────────────────────────────────────┐
│                        API 网关层 (FastAPI)                     │
│                                                                 │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐         │
│  │  用户认证    │  │  文件管理    │  │  会话管理    │         │
│  │  user_rt.py  │  │ai_serarch_rt │  │history_rt.py │         │
│  └──────────────┘  └──────────────┘  └──────────────┘         │
└────────────────────────┬────────────────────────────────────────────┘
                         │
┌────────────────────────▼────────────────────────────────────────────┐
│                        服务层 (Service)                          │
│                                                                 │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐         │
│  │  文件解析    │  │  RAG 检索   │  │  Agent 规划  │         │
│  │file_parse.py │  │  retrieval   │  │  agent.py    │         │
│  └──────────────┘  └──────────────┘  └──────────────┘         │
│                                                                 │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐         │
│  │  对话服务    │  │  网络搜索    │  │  分诊系统    │         │
│  │  chat.py     │  │ web_search  │  │  triage.py   │         │
│  └──────────────┘  └──────────────┘  └──────────────┘         │
└────────────────────────┬────────────────────────────────────────────┘
                         │
┌────────────────────────▼────────────────────────────────────────────┐
│                        数据存储层                               │
│                                                                 │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐ │
│  │  PostgreSQL  │  │Elasticsearch │  │  ChromaDB   │  │    Redis    │ │
│  │  (用户/会话) │  │(向量检索)   │  │(临时缓存)   │  │(上下文管理) │ │
│  └──────────────┘  └──────────────┘  └──────────────┘  └──────────────┘ │
└────────────────────────┬────────────────────────────────────────────┘
                         │
┌────────────────────────▼────────────────────────────────────────────┐
│                        第三方服务层                             │
│                                                                 │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐         │
│  │  DashScope   │  │  DeepSeek    │  │  Serper API │         │
│  │  (通义千问) │  │  (R1 模型)  │  │  (网络搜索) │         │
│  └──────────────┘  └──────────────┘  └──────────────┘         │
└─────────────────────────────────────────────────────────────────────┘
```

### 2.2 技术栈

| 层级 | 技术选型 | 版本 | 用途 |
|------|---------|------|------|
| **Web 框架** | FastAPI | 0.115.0 | 高性能 API 服务 |
| **ASGI 服务器** | Uvicorn | 0.31.0 | 异步服务器 |
| **关系型数据库** | PostgreSQL | - | 用户、会话、消息存储 |
| **向量数据库** | Elasticsearch | - | 知识库向量检索 |
| **临时向量库** | ChromaDB | - | 网络搜索结果临时存储 |
| **上下文缓存** | Redis | 7.x | 会话上下文管理、结构化问诊信息缓存 |
| **大语言模型** | DashScope (通义千问) | qwen-plus | Agent 规划、推荐问题生成、会话名称生成、结构化信息提取 |
| **大语言模型** | DeepSeek | deepseek-r1 | 流式对话、推理 |
| **Embedding** | DashScope | text-embedding-v4 | 文本向量化（1024维） |
| **网络搜索** | Serper API | - | Google 搜索结果获取 |
| **文档解析** | pdfplumber, pypdf, python-docx | - | PDF/DOCX 文本提取 |
| **认证** | fastapi-jwt | 0.3.0 | JWT 令牌认证 |
| **ORM** | SQLAlchemy | - | 数据库操作 |
| **LLM 框架** | LangChain | 0.3.x | 大语言模型调用、消息处理 |
| **LLM 集成** | langchain-openai | 0.2.x | OpenAI API 兼容接口 |
| **Agent 框架** | LangGraph | 0.2.x | 图工作流、状态管理、循环执行 |

**LangChain/LangGraph 架构说明：**

本系统的 Agent 智能规划模块基于 LangChain/LangGraph 框架构建，采用图工作流（Graph Workflow）架构实现医疗问诊的智能决策流程：

```
┌─────────────────────────────────────────────────────────────┐
│              LangGraph 医疗问诊 Agent 架构                   │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│   ┌─────────┐    ┌─────────┐    ┌─────────┐    ┌────────┐  │
│   │  Plan   │───▶│ Execute │───▶│ Reflect │───▶│ Answer │  │
│   │  规划节点 │    │ 执行节点 │    │ 反思节点 │    │ 输出节点 │  │
│   └─────────┘    └─────────┘    └────┬────┘    └────────┘  │
│                                      │                      │
│                               条件分支: 是否需要迭代          │
│                               └─────────────────────────▶   │
│                                                             │
│   核心组件：                                                  │
│   • StateGraph: 图工作流定义                                  │
│   • AgentState: 状态字典传递                                  │
│   • MemorySaver: 检查点持久化                                 │
│   • conditional_edges: 条件路由                               │
└─────────────────────────────────────────────────────────────┘
```

**使用的 LangChain/LangGraph 核心组件：**

| 组件 | 用途 | 在本系统中的角色 |
|------|------|----------------|
| `langchain_core.messages` | 消息类型定义 | `SystemMessage`, `HumanMessage` 构建 LLM 输入 |
| `langchain_openai.ChatOpenAI` | 大模型调用 | 封装 DashScope/DeepSeek API 调用 |
| `langgraph.graph.StateGraph` | 图工作流构建 | 定义 Plan→Execute→Reflect→Answer 流程 |
| `langgraph.checkpoint.memory.MemorySaver` | 状态持久化 | 支持断点恢复和循环执行 |
| `langgraph.graph.END` | 终止节点 | 标志工作流结束 |

**工作流程：**

1. **Plan 节点** (`plan_node`): 使用 `ChatOpenAI` + `SystemMessage/HumanMessage` 分析用户查询，生成工具调用计划
2. **Execute 节点** (`execute_node`): 并发执行 RAG 和网络搜索工具，聚合结果到 `memory_global`
3. **Reflect 节点** (`reflect_node`): 评估信息充分性，决定是否需要补充检索
4. **Answer 节点** (`answer_node`): 构建最终 Prompt，流式生成回答

**状态管理：**

通过 `AgentState` (继承自 `TypedDict`) 在各节点间传递状态：
- `user_query`: 用户原始查询
- `tasks`: 规划生成的任务列表
- `memory_global`: 全局检索结果
- `need_reflection`: 是否需要反思
- `final_answer`: 最终答案

---

## 三、核心模块设计

### 3.1 API 网关层 (router/)

#### 3.1.1 用户认证路由 (user_rt.py)

**功能描述**：提供用户注册和登录接口。

**接口列表**：

| 接口 | 方法 | 描述 |
|------|------|------|
| `/register` | POST | 用户注册 |
| `/login` | POST | 用户登录，返回 JWT Token、用户名和通用知识库权限 |
| `/me` | GET | 获取当前登录用户信息 |

**核心逻辑**：
```python
# 注册流程
register_user(username, password)
    → 密码哈希加密
    → 存入 users 表

# 登录流程
authenticate(username, password)
    → 验证密码
    → 生成 JWT Token
    → 返回 access_token、username、can_upload_common_knowledge
```

#### 3.1.2 AI 搜索路由 (ai_serarch_rt.py)

**功能描述**：核心对话接口，整合知识库检索、网络搜索、Agent 规划等功能。

**接口列表**：

| 接口 | 方法 | 描述 |
|------|------|------|
| `/create_session` | POST | 创建新会话 |
| `/end_session/` | POST | 会话结束，回写上下文快照并清理 Redis |
| `/upload_files/` | POST | 上传医疗文档 |
| `/debug_parse/` | POST | 调试文件解析 |
| `/ai_search/` | POST | 智能搜索（RAG + 网络搜索） |
| `/deep_research/` | POST | 深度研究（Agent 智能规划） |

**知识库类型与权限设计**：

系统底层 RAG 知识库分为两类：

| 类型 | ES 索引/租户标识 | 上传权限 | 使用范围 |
|------|------------------|----------|----------|
| 通用知识库 | `common` | 仅通用知识库管理员 | 所有用户问诊时都会参与召回 |
| 个人知识库 | 当前登录用户 `user_id` | 当前登录用户本人 | 仅当前用户问诊时参与召回 |

权限控制采用“前端引导 + 后端强校验”的方式：

- 后端通过 `COMMON_KB_ADMIN_USERS` 环境变量维护通用知识库管理员白名单，默认可配置为 `admin`。
- 管理员登录后，知识库页面上传弹窗提供“个人知识库 / 通用知识库”两种上传范围。
- 普通用户登录后，只能上传到个人知识库，前端不展示“通用知识库”选项。
- 即使普通用户绕过页面直接请求 `/upload_files/?is_public=true`，后端也会根据 JWT 中的 `user_name` 做权限校验，未授权时返回 403。
- 上传个人知识时，文档写入当前用户 `user_id` 对应的 ES 索引，并在 PostgreSQL 的 `knowledgebases` 表记录 `user_id = 当前用户ID`。
- 上传通用知识时，文档写入 `common` 索引，并在 PostgreSQL 的 `knowledgebases` 表记录 `user_id = common`。
- 管理员可在知识库页面看到个人知识和通用知识；普通用户只看到自己的个人知识。

**前端操作方式**：

1. 用户登录后，左侧导航底部展示当前登录用户名。
2. 进入“知识库”页面，点击“添加文件”。
3. 普通用户直接上传文件，默认进入个人知识库。
4. 通用知识库管理员在上传弹窗中选择“个人知识库”或“通用知识库”，再确认上传。
5. 知识库列表通过“知识库类型”列区分“个人”和“通用”文档。

**上传与检索流程**：

```mermaid
flowchart TD
    A["用户登录"] --> B["进入知识库页面"]
    B --> C{"是否通用知识库管理员"}
    C -- "否" --> D["上传个人文档"]
    C -- "是" --> E{"选择上传范围"}
    E -- "个人知识库" --> D
    E -- "通用知识库" --> F["上传通用文档"]
    D --> G["解析/切分/Embedding"]
    F --> G
    G --> H{"写入哪个 ES 索引"}
    H -- "个人" --> I["user_id 索引"]
    H -- "通用" --> J["common 索引"]
    K["用户发起问诊"] --> L["组合检索范围 common + user_id"]
    L --> M["混合检索 + 重排"]
    M --> N["构建 Prompt 并生成回答"]
```

**核心流程 - `/ai_search/`**：

```
用户提问
   ↓
分诊检测 (detect_emergency)
   ↓ 是否紧急
   ├─ 是 → 返回紧急就医建议
   └─ 否 → 继续处理
   ↓
验证知识库 (verify_user_knowledgebase)
   ↓
知识库检索 (retrieve_content: common + 当前 user_id)
   ├── Elasticsearch 向量检索
   ├── 词项相似度检索
   └── 混合重排
   ↓
历史查询 (get_user_history_questions)
   ↓
网络搜索 (store_and_query_snippets)
   ├── Serper API 获取结果
   ├── ChromaDB 向量化存储
   └── 相似度排序
   ↓
融合检索结果
   ↓
流式对话 (get_chat_completion)
   ├── SSE 实时推送
   ├── 大模型生成回答
   ├── 推荐相关问题
   ├── 图片/视频搜索
   └── 存储对话记录
```

**核心流程 - `/deep_research/`**：

```
用户提问
   ↓
分诊检测 (detect_emergency)
   ↓ 是否紧急
   ├─ 是 → 返回紧急就医建议
   └─ 否 → 继续处理
   ↓
Agent 规划 (agent_plan)
   ├── 分析问题类型
   ├── 选择检索工具（本地/网络）
   ├── 生成扩展查询
   └─ 输出执行计划
   ↓
执行检索 (process_actions)
   ├── 本地文档搜索 (rag)
   ├── 网络搜索 (web_search_answer)
   └─ 记录检索指标
   ↓
反思阶段 (reflection)
   ├── 判断信息是否充分
   └─ 必要时补充检索
   ↓
最终回答 (final_answer)
   ├── SSE 实时推送
   ├── DeepSeek R1 流式生成
   └─ 展示思考过程
```

#### 3.1.3 历史记录路由 (history_rt.py)

**功能描述**：提供会话管理和历史记录查询接口。

**接口列表**：

| 接口 | 方法 | 描述 |
|------|------|------|
| `/get_files/` | GET | 获取用户文档列表 |
| `/delete_file/` | DELETE | 删除文档 |
| `/get_messages/` | GET | 获取会话消息历史 |
| `/get_sessions/` | GET | 获取用户会话列表 |

**删除文档同步策略**：
- 删除个人知识库文件时，目标 ES 索引为当前 `user_id`；删除通用知识库文件时，目标 ES 索引为 `common`。
- 删除流程先按 `doc_id = xxhash(file_name)` 删除 ES chunks，并用 `docnm/docnm_kwd` 作为兜底条件；ES 删除成功后再删除 PostgreSQL `knowledgebases` 记录。
- 普通用户只能删除个人知识库；通用知识库删除需要管理员权限。

---

### 3.2 文件解析模块 (service/core/file_parse.py)

**功能描述**：将 PDF/DOCX 文档解析为文本块，并向量化存储到 Elasticsearch。

**解析流程**：

```
文档文件
   ↓
普通文本解析
   ├── manual Plain Text 解析
   └─ pdfplumber / pypdf / python-docx 简单文本兜底
   ↓
是否提取到正文？
   ├── 是：进入文本分块
   └── 否：OCR 解析 (layout_recognize="DeepDOC")
          ├── OCR 成功：进入文本分块
          └─ OCR 失败/仍为空：写入 placeholder，提示扫描件或图片型文档需处理
   ↓
文本分块 (chunk)
   ├── chunk_size: 900 字符
   ├── overlap: 120 字符
   └─ 智能分段
   ↓
向量化 (generate_embedding)
   ├── DashScope text-embedding-v4
   └─ 1024 维向量
   ↓
构建数据项 (process_item)
   ├── 生成 chunk_id (xxhash)
   ├── 添加元数据（文件名、时间戳）
   └─ 存储向量字段 (q_1024_vec)
   ↓
批量插入 (ESConnection.insert)
   └─ 索引名称: common 或当前 user_id
```

**数据结构**：

```python
{
    "id": "chunk_id (xxhash)",
    "kb_id": "session_id",
    "doc_id": "file_id (xxhash)",
    "docnm_kwd": "文件名",
    "title_tks": "标题",
    "content_ltks": "文本内容",
    "content_with_weight": "加权文本",
    "content_sm_ltks": "小写文本",
    "important_kwd": [],
    "important_tks": [],
    "question_kwd": [],
    "question_tks": [],
    "create_time": "创建时间",
    "create_timestamp_flt": 时间戳,
    "q_1024_vec": [1024维向量]
}
```

---

### 3.3 RAG 检索模块 (service/core/retrieval.py)

**功能描述**：基于 Elasticsearch 实现混合检索（向量相似度 + 词项相似度）。

**检索流程**：

```
用户查询
   ↓
查询预处理 (Dealer.search)
   ├── 构建查询条件
   ├── 分词 (FulltextQueryer.question)
   └─ 生成查询向量 (generate_embedding)
   ↓
Elasticsearch 检索
   ├── 向量检索 (MatchDenseExpr)
   │   ├── 字段: q_1024_vec
   │   ├── 算法: cosine
   │   ├── top_k: 128
   │   └─ similarity: 0.1
   │
   ├── 文本检索 (MatchTextExpr)
   │   ├── 字段: content_ltks, title_tks
   │   ├── 类型: best_fields
   │   └─ minimum_should_match: 30%
   │
   └─ 融合检索 (FusionExpr)
       └─ 加权求和: 0.05 * text + 0.95 * vector
   ↓
重排序 (rerank_by_model)
   ├── DashScope 重排模型
   ├── 词项相似度: 0.4
   └─ 向量相似度: 0.6
   ↓
返回结果 (ranks)
   ├── total: 匹配总数
   ├── chunks: 前 page_size 条结果
   │   ├── chunk_id
   │   ├── content_with_weight
   │   ├── doc_id, docnm_kwd
   │   ├── similarity (综合相似度)
   │   ├── vector_similarity
   │   └─ term_similarity
   └─ doc_aggs: 文档聚合统计
```

**检索参数配置**：

| 参数 | 默认值 | 说明 |
|------|--------|------|
| vector_similarity_weight | 0.6 | 向量相似度权重 |
| page | 1 | 页码 |
| page_size | 5 | 每页数量 |
| similarity | 0.1 | 向量相似度阈值 |
| minimum_should_match | 0.3 | 词项匹配最小比例 |

---

### 3.4 对话服务模块 (service/core/chat.py)

**功能描述**：提供流式对话完成服务，支持推荐问题生成、会话名称生成等。

**核心功能**：

#### 3.4.1 推荐问题生成 (generate_recommended_questions)

```python
输入：用户提问 + 检索内容
  ↓
构建 Prompt
  ├── 格式化检索内容
  └─ 生成 3 个相关问题
  ↓
调用大模型 (qwen-plus)
  └─ response_format: json_object
  ↓
解析返回
  └─ 提取 recommended_questions 列表
```

#### 3.4.2 会话名称生成 (generate_session_name)

```python
输入：用户提问
  ↓
构建 Prompt
  └─ 要求生成简洁的会话名称
  ↓
调用大模型 (qwen-plus)
  └─ response_format: json_object
  ↓
解析返回
  └─ 提取 session_name
```

#### 3.4.3 流式对话完成 (get_chat_completion)

```python
输入：session_id, question, retrieval_content, final_prompt
  ↓
初始化 DeepSeek 客户端
  └─ 模型: deepseek-r1
  ↓
创建流式请求
  ↓
SSE 实时推送
  ├── event: message (检索内容)
  ├── event: message (web_search 结果)
  ├── event: message (assistant 回复)
  │   ├── content: 实际内容
  │   └─ thinking: True/False
  ├── event: message (推荐问题)
  ├── event: message (图片搜索)
  ├── event: message (视频搜索)
  └─ event: end ([DONE])
  ↓
完成时
  ├── 存储对话记录 (write_chat_to_db)
  └─ 生成会话名称 (update_session_name)
```

**SSE 事件格式**：

```json
// 检索内容
{
  "event": "message",
  "data": "{\"documents\": [...]}"
}

// AI 回复
{
  "event": "message",
  "data": "{\"role\": \"assistant\", \"content\": \"...\", \"thinking\": false}"
}

// 思考过程
{
  "event": "message",
  "data": "{\"role\": \"assistant\", \"content\": \"...\", \"thinking\": true}"
}

// 推荐问题
{
  "event": "message",
  "data": "{\"recommended_questions\": [...]}"
}

// 结束
{
  "event": "end",
  "data": "[DONE]"
}
```

---

### 3.5 Agent 智能规划模块 (service/agent/graph.py + nodes/)

**功能描述**：实现智能 Agent，自动规划检索策略，支持反思机制。

**模块职责**：

| 模块 | 职责 |
|------|------|
| `service/agent/graph.py` | 构建 LangGraph 工作流，定义节点和条件边 |
| `service/agent/state.py` | 定义 `AgentState` 状态结构 |
| `service/agent/nodes/plan.py` | 规划节点，生成本地文档搜索/网络搜索任务 |
| `service/agent/nodes/execute.py` | 执行节点，调用 RAG 和网络搜索工具 |
| `service/agent/nodes/reflect.py` | 反思节点，判断是否需要补充检索 |
| `service/agent/nodes/answer.py` | 回答节点，构建最终回答 Prompt |
| `service/agent/agent.py` | 路由层调用的流式入口，只负责驱动图执行、SSE 输出、最终模型调用和落库 |

**Agent 工作流程（LangGraph 实现）**：

```
┌─────────────────────────────────────────────────────────────┐
│                    LangGraph 工作流定义                      │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│   ┌─────────┐      ┌──────────┐      ┌─────────┐            │
│   │  __start__  │──────▶│  plan    │──────▶│ execute │            │
│   └─────────┘      └──────────┘      └────┬────┘            │
│                                           │                 │
│                           ┌───────────────┼───────────────┐ │
│                           │               │               │ │
│                           ▼               │               ▼ │
│                       ┌─────────┐         │          ┌────────┐
│                       │ reflect │◀────────┘          │ answer │
│                       └────┬────┘                    └────┬───┘
│                            │                             │
│                            └──────────────▶                │
│                                            (条件分支)       │
│                                              返回执行      │
│                                                            ▼
│                                                       ┌──────────┐
│                                                       │   END    │
│                                                       └──────────┘
│                                                             │
└─────────────────────────────────────────────────────────────┘

节点说明：
• __start__: 工作流入口（由 LangGraph 自动管理）
• plan: 规划节点 (plan_node) - 分析用户查询，生成工具调用计划
• execute: 执行节点 (execute_node) - 并发执行 RAG 和网络搜索
• reflect: 反思节点 (reflect_node) - 评估信息充分性，决定是否补充检索
• answer: 回答节点 (answer_node) - 构建最终 Prompt，准备流式生成
• END: 工作流结束（由 LangGraph 自动管理）

条件边说明：
• execute ──▶ reflect: 当检索结果较少（≤2条）时进入反思
• execute ──▶ answer: 当检索结果充足时跳过反思
• reflect ──▶ execute: 当需要补充检索时返回执行
• reflect ──▶ answer: 当信息充分时进入回答
```

**完整执行流程**：

```
用户查询
   ↓
[plan 节点]
   ├── 使用 ChatOpenAI + SystemMessage/HumanMessage 构建消息
   ├── 调用通义千问 (qwen-plus) 分析查询意图
   ├── 选择工具类型（本地文档/网络搜索）
   └── 生成工具调用计划 (tasks)
   ↓
[execute 节点]
   ├── 遍历 tasks 列表
   ├── 并发执行工具调用
   │   ├── 本地文档搜索: retrieve_content() (RAG)
   │   └── 网络搜索: serper_search() + process_search_results()
   ├── 聚合结果到 memory_global
   └── 记录检索指标
   ↓
[条件分支 - should_reflect]
   ├── 检索结果充足（>2条）──▶ 跳过反思 ──▶ [answer 节点]
   └── 检索结果较少（≤2条）──▶ 进入反思 ──▶ [reflect 节点]
   ↓
[reflect 节点]
   ├── 使用 ChatOpenAI 评估信息充分性
   ├── 基于 memory_global 和 user_query 进行反思
   └── 决策：
       ├── 信息充分 ──▶ [answer 节点]
       └── 信息不足 ──▶ 生成补充任务 ──▶ 返回 [execute 节点]
   ↓
[answer 节点]
   ├── 整合所有检索结果 (memory_global)
   ├── 构建最终 Prompt (包含上下文、检索结果、安全提示)
   ├── 设置 final_answer 状态
   └── 进入 [END]
   ↓
[流式生成阶段 - final_answer 函数]
   ├── 从 final_state 获取 final_answer
   ├── 初始化 DeepSeek R1 客户端
   ├── 创建流式请求 (stream=True)
   └── SSE 实时推送：
       ├── 检索内容展示
       ├── 思考过程 (thinking=True)
       ├── 实际回答内容 (thinking=False)
       └── 结束标记 [DONE]
```

**使用的 LangChain/LangGraph 核心组件**：

| 组件 | 模块 | 用途 | 在本系统中的角色 |
|------|------|------|----------------|
| `langchain_core.messages` | `langchain-core` | 消息类型定义 | `SystemMessage`, `HumanMessage` 构建 LLM 输入 |
| `langchain_openai.ChatOpenAI` | `langchain-openai` | 大模型调用 | 封装 DashScope/DeepSeek API 调用 |
| `langgraph.graph.StateGraph` | `langgraph` | 图工作流构建 | 定义 Plan→Execute→Reflect→Answer 流程 |
| `langgraph.checkpoint.memory.MemorySaver` | `langgraph` | 状态持久化 | 支持断点恢复和循环执行 |
| `langgraph.graph.END` | `langgraph` | 终止节点 | 标志工作流结束 |

**LangChain/LangGraph 实现细节**：

```python
# 核心导入
from langchain_core.messages import SystemMessage, HumanMessage
from langchain_openai import ChatOpenAI
from langgraph.graph import StateGraph, END
from langgraph.checkpoint.memory import MemorySaver

# 状态定义（使用 TypedDict）
class AgentState(dict):
    """Agent 状态字典 - 在各节点间传递"""
    pass

# 状态字段说明：
# - user_query: str          # 用户原始查询
# - medical_context: dict    # 结构化问诊信息
# - session_id: str          # 会话ID
# - tasks: list              # 规划生成的任务列表
# - memory_global: list      # 全局检索结果
# - need_reflection: bool    # 是否需要反思
# - reflection_tasks: list   # 反思生成的补充任务
# - final_answer: str        # 最终答案Prompt
# - warnings: list           # 警告信息

# LLM 初始化
llm = ChatOpenAI(
    model="qwen-plus",
    temperature=0,
    api_key=os.getenv("DASHSCOPE_API_KEY"),
    base_url="https://dashscope.aliyuncs.com/compatible-mode/v1",
)

# 消息构建
messages = [
    SystemMessage(content=PLAN_PROMPT),
    HumanMessage(content=f"用户查询：{user_query}")
]

# LLM 调用
response = llm.invoke(messages)

# 图构建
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

# 条件路由
workflow.add_conditional_edges(
    "execute",
    should_reflect,
    {"reflect": "reflect", "answer": "answer"}
)

workflow.add_conditional_edges(
    "reflect",
    after_reflect,
    {"execute": "execute", "answer": "answer"}
)

workflow.add_edge("answer", END)

# 编译图
memory = MemorySaver()
app = workflow.compile(checkpointer=memory)

# 执行图
config = {"recursion_limit": 10, "configurable": {"thread_id": session_id}}
for event in app.stream(initial_state, config=config):
    for node_name, output in event.items():
        print(f"[Node] {node_name}")
        # 处理节点输出...
```

**工具选择规则**：

| 问题类型 | 优先工具 | 说明 |
|---------|---------|------|
| 通用科普 | 本地文档搜索 | 疾病科普、检查解读 |
| 流程规则 | 本地文档搜索 | 就医流程、院内规则 |
| 稳定医学知识 | 本地文档搜索 | 用药说明、术后随访 |
| 最新指南更新 | 网络搜索 | 最新医疗信息 |
| 药品监管通告 | 网络搜索 | 药品安全信息 |
| 公共卫生信息 | 网络搜索 | 近期健康资讯 |
| 非医疗闲聊 | None | 直接回答或拒绝 |

**Prompt 扩展规则**：

- 本地检索扩展：侧重问题深度
- 网络检索扩展：侧重最新信息、知识库缺失部分

**反思机制**：

```python
反思判断条件：
  ├── 信息是否充分？
  ├── 是否有高风险症状未覆盖？
  ├── 是否有用药细节缺失？
  └─ 是否需要补充检查建议？

反思结果：
  ├── 充分 → None（不补充检索）
  └─ 不充分 → 新增最多 3 个检索问题
```

**去重机制**：

```python
全局去重逻辑：
  ├── 按 content_with_weight 哈希去重
  ├── 保留唯一结果
  └─ 统计去重前后的数量
```

---

### 3.6 分诊系统模块 (service/core/triage.py)

**功能描述**：实时监测用户输入中的高风险症状，提供紧急就医建议。

**紧急关键词库**：

| 关键词 | 风险描述 |
|--------|---------|
| 胸痛 | 可能心肺急症 |
| 呼吸困难 | 可能呼吸循环风险 |
| 喘不过气 | 可能呼吸循环风险 |
| 意识不清 | 可能神经系统急症 |
| 昏迷 | 可能神经系统急症 |
| 抽搐 | 可能神经系统急症 |
| 持续高热 | 存在重症感染风险 |
| 高热不退 | 存在重症感染风险 |
| 大出血 | 存在失血性休克风险 |
| 黑便/便血/呕血 | 可能消化道出血 |
| 突发偏瘫 | 可能脑血管急症 |
| 口角歪斜 | 可能脑血管急症 |
| 剧烈头痛 | 可能颅内急症 |

**检测逻辑**：

```python
def detect_emergency(text: str, medical_context: dict = None) -> Dict:
    """
    检测紧急症状

    输入：用户文本 + 患者上下文（年龄、既往史、过敏史、当前用药等）
    输出：
      - is_emergency: 是否紧急
      - matched_keywords: 匹配的关键词
      - reasons: 风险原因
    """
    matched = [kw for kw in EMERGENCY_KEYWORDS if kw in text]
    # 结合患者上下文做风险修正：
    # - 3 月龄以下婴儿 + 发热
    # - 65 岁以上 + 发热/胸痛/呼吸困难/意识改变
    # - 冠心病、脑卒中、慢阻肺、糖尿病、肾衰等既往史 + 红旗症状

    return {
        "is_emergency": bool(matched),
        "matched_keywords": matched,
        "reasons": [EMERGENCY_KEYWORDS[k] for k in matched]
    }
```

**紧急消息构建**：

```
检测到高风险症状关键词：{关键词}。
这类情况不建议继续线上问答，请立即前往最近急诊或拨打急救电话。
就医前建议：
1. 避免独处，尽量让家属陪同。
2. 准备既往病史、过敏史、当前用药信息。
3. 若出现意识下降、持续胸痛或呼吸加重，请立即呼叫急救。
```

---

### 3.7 网络搜索模块 (service/web_search/)

#### 3.7.1 Serper API 集成 (web_search.py)

**功能描述**：调用 Serper API 获取 Google 搜索结果。

**搜索类型**：

| 类型 | 端点 | 用途 |
|------|-------|------|
| 常规搜索 | /search | 文本搜索结果 |
| 图片搜索 | /images | 图片搜索结果 |
| 视频搜索 | /videos | 视频搜索结果 |

**核心函数**：

```python
def serper_search(q, hl="zh-cn", num=20):
    """
    常规搜索

    参数：
      - q: 搜索关键词
      - hl: 语言 (zh-cn)
      - num: 返回数量

    返回：搜索结果 JSON
    """

def serper_images(q, hl="zh-cn"):
    """
    图片搜索

    返回：图片结果列表
    """

def serper_videos(q, hl="zh-cn"):
    """
    视频搜索

    返回：视频结果列表
    """
```

**结果处理**：

```python
def process_search_results(search_results):
    """
    处理搜索结果

    返回：
      - snippets: 搜索片段
        ├─ title
        ├─ url
        └─ content
      - questions: 相关问题
    """
```

#### 3.7.2 ChromaDB 集成 (procss_web_search.py)

**功能描述**：将网络搜索结果向量化存储到 ChromaDB，进行相似度排序。

**处理流程**：

```
用户问题
   ↓
Serper 搜索
   ├── 获取 snippets
   └─ 获取 related_questions
   ↓
创建临时集合 (ChromaDB)
   └─ name: temp_snippets_{request_uuid}
   ↓
向量化存储
   ├── 生成 embedding (DashScope)
   ├── 存储 documents
   ├── 存储 metadatas (title, url)
   └─ 存储 embeddings
   ↓
相似度查询
   ├── 查询问题向量化
   └─ 返回 top_k 最相关结果
   ↓
清理资源
   └─ 删除临时集合
```

**向量维度**：1024 维（与 DashScope Embedding 一致）

**并发隔离设计**：
- 每次 `store_and_query_snippets()` 调用都会创建独立临时集合，集合名形如 `temp_snippets_{request_uuid}`。
- 查询完成或发生异常时通过 `finally` 删除该临时集合，释放内存。
- 不再复用固定 `temp_snippets`，避免并发请求互相删除集合或把不同用户的网络检索片段混在一起。

---

### 3.8 知识库操作模块 (database/knowledgebase_operations.py)

**功能描述**：操作 PostgreSQL 数据库中的知识库相关表。

**核心函数**：

#### 3.8.1 插入知识库记录

```python
def insert_knowledgebase(user_id: str, file_name: str):
    """
    插入知识库记录

    操作：INSERT INTO knowledgebases (user_id, file_name)
    """
```

#### 3.8.2 验证知识库

```python
def verify_user_knowledgebase(user_id: str) -> bool:
    """
    验证用户是否有知识库

    返回：True/False
    """
```

#### 3.8.3 获取历史问题

```python
def get_user_history_questions(session_id: str) -> List[str]:
    """
    获取会话历史问题

    返回：问题列表
    """
```

---

### 3.9 数据库模型 (models/)

#### 3.9.1 用户表 (User)

```python
class User(Base):
    __tablename__ = 'users'

    id = Column(Integer, primary_key=True)
    username = Column(String(50), unique=True, nullable=False)
    password_hash = Column(String(100), nullable=False)
```

#### 3.9.2 消息表 (Message)

```python
class Message(Base):
    __tablename__ = "messages"

    message_id = Column(UUID(as_uuid=True), primary_key=True)
    session_id = Column(String(16), nullable=False)
    user_question = Column(Text, nullable=False)
    model_answer = Column(Text, nullable=False)
    create_time = Column(TIMESTAMP, server_default=func.now())
    retrieval_content = Column(Text)
```

#### 3.9.3 知识库表 (KnowledgeBase)

```python
class KnowledgeBase(Base):
    __tablename__ = 'knowledgebases'

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(String(255), nullable=False)
    file_name = Column(String(255), nullable=False)
    created_at = Column(TIMESTAMP, nullable=False)
    updated_at = Column(TIMESTAMP, nullable=False)
```

---

### 3.10 Elasticsearch 连接模块 (service/core/rag/utils/es_conn.py)

**功能描述**：提供 Elasticsearch 连接和操作接口。

**初始化配置**：

```python
@singleton
class ESConnection():
    def __init__(self):
        self.es = Elasticsearch(
            ES_URL,
            basic_auth=("elastic", "infini_rag_flow"),
            verify_certs=False,
            timeout=600
        )
```

**核心方法**：

| 方法 | 描述 |
|------|------|
| `insert(documents, indexName)` | 批量插入文档 |
| `search(selectFields, highlightFields, condition, ...)` | 执行检索 |
| `getTotal(res)` | 获取结果总数 |
| `getChunkIds(res)` | 获取 chunk ID 列表 |
| `getHighlight(res, keywords, fieldnm)` | 获取高亮结果 |
| `getAggregation(res, fieldnm)` | 获取聚合结果 |
| `getFields(res, fields)` | 获取指定字段 |

---

## 四、RAG 技术实现

### 4.1 RAG 原理

RAG（Retrieval-Augmented Generation）结合了检索和生成两种能力：

1. **检索阶段**：将用户查询转换为向量，在向量数据库中检索最相关的文档片段
2. **生成阶段**：将检索到的文档作为上下文，输入大语言模型生成更准确的回答

### 4.2 本项目 RAG 流程

```
用户提问
   ↓
向量化 (DashScope text-embedding-v4)
   ↓ 1024维向量
确定检索范围
   ├── common 通用知识库
   └── 当前 user_id 个人知识库
   ↓
混合检索 (Elasticsearch)
   ├── 向量检索 (cosine 相似度)
   ├── 词项检索 (BM25)
   └─ 融合 (weighted_sum: 0.05 * text + 0.95 * vector)
   ↓
重排序 (DashScope Rerank Model)
   ├── 词项相似度: 0.4
   └─ 向量相似度: 0.6
   ↓
Top-K 结果 (默认 5 条)
   ├── content_with_weight
   ├── similarity (综合相似度)
   ├── vector_similarity
   └─ term_similarity
   ↓
构建 Prompt
   ├── 检索结果
   ├── 历史对话
   └─ 用户问题
   ↓
大模型生成 (DeepSeek R1)
   ├── 流式输出
   ├── 思考过程展示
   └─ 推荐相关问题
   ↓
返回给前端 (SSE)
```

### 4.3 检索融合策略

**混合检索公式**：

```
final_score = 0.05 * text_score + 0.95 * vector_score
```

**重排序公式**：

```
rerank_score = 0.4 * term_similarity + 0.6 * vector_similarity
```

**参数说明**：

| 参数 | 值 | 说明 |
|------|-----|------|
| text_score_weight | 0.05 | 文本检索权重 |
| vector_score_weight | 0.95 | 向量检索权重 |
| rerank_term_weight | 0.4 | 重排词项权重 |
| rerank_vector_weight | 0.6 | 重排向量权重 |

---

## 五、Prompt 工程

### 5.1 直接回答 Prompt (DirectAnswerPrompt)

````python
DirectAnswerPrompt = """
你是一个医疗问诊智能助手。请结合"患者上下文"、"检索结果"和"历史对话"回答用户问题。

回答必须遵守以下规则：
1. 仅基于给定内容和可靠医学常识回答，不编造检查结果或诊断结论。
2. 输出结构优先包含：
   - 可能情况（按常见性排序）
   - 建议补充信息（如症状持续时间、既往史、过敏史、当前用药）
   - 居家处理建议（如适用）
   - 何时线下就医（包含红旗症状）
3. 严禁给出确定性诊断、处方剂量或替代医生决策的结论。
4. 若信息不足，明确说明"不足以判断"，并提出最多 5 个澄清问题。
5. 回答末尾必须附上简短安全提示：
   "仅供参考，不能替代医生面诊；如症状加重或出现紧急情况请立即就医。"
6. 保持和用户同语种输出。

【检索结果】
```
%s
```

【历史对话】
```
%s
```

【用户问题】
```
%s
```
"""
````

### 5.2 Agent 规划 Prompt

```python
agent_plan_prompt = '''
你是一个医疗问诊智能助手的规划模块。你的任务：
1. 分析用户查询：{0}
2. 判断使用哪些工具补充信息（本地文档搜索或网络搜索）
3. 将用户的原始查询拆解或延伸为1-2个相关问题，以获取更全面的信息

## 可用工具
1. 本地文档搜索：检索院内知识库（疾病科普、检查解读、用药说明、就医流程、术后随访、常见问答）
2. 网络搜索：检索公开且较新的医疗健康信息

## 工具选择规则
- 优先本地文档搜索：当问题是通用科普、流程、院内规则、稳定医学知识。
- 使用网络搜索：当问题涉及最新指南更新、药品监管通告、近期公共卫生信息、或知识库明显缺失。
- 非医疗闲聊可返回 None。

## prompt延伸的规则
- 本地检索的查询扩展侧重于问题的深度查询
- 网络检索的查询扩展侧重于本地无法检索到的信息，或最新指南更新、药品监管通告、近期公共卫生信息

## 输出格式
只输出 JSON 列表：
[
  {{
    "action_name": "本地文档搜索 或 网络搜索",
    "prompts": ["原问题", "扩展问题1", "扩展问题2"]
  }}
]
如果不需要工具，输出 None。
'''
```

### 5.3 反思 Prompt

```python
reflection_prompt = '''
你是一个医疗问诊智能助手的反思模块。你的任务：
1. 分析用户查询：{0}
2. 基于当前信息判断是否还需要补充检索

当前信息：
{1}

规则：
- 如果信息充分，返回 None。
- 如果信息不足，最多新增 3 个检索问题。
- 使用以下工具名：本地文档搜索 / 网络搜索。

只输出 JSON 列表：
[
  {{"action_name": "工具名称", "prompts": "单个新增问题"}}
]
'''
```

---

## 六、API 接口设计

### 6.1 用户认证接口

#### 6.1.1 注册

**接口地址**：`POST /register`

**请求体**：
```json
{
  "username": "string",
  "password": "string"
}
```

**响应**：
```json
{
  "message": "User registered successfully"
}
```

#### 6.1.2 登录

**接口地址**：`POST /login`

**请求体**：
```json
{
  "username": "string",
  "password": "string"
}
```

**响应**：
```json
{
  "access_token": "string",
  "token_type": "bearer",
  "username": "admin",
  "can_upload_common_knowledge": true
}
```

#### 6.1.3 当前用户

**接口地址**：`GET /me`

**响应**：
```json
{
  "user_id": "1",
  "username": "admin",
  "can_upload_common_knowledge": true
}
```

### 6.2 会话管理接口

#### 6.2.1 创建会话

**接口地址**：`POST /create_session`

**响应**：
```json
{
  "session_id": "40e2743ccffa4207",
  "status": "success",
  "message": "Session created successfully"
}
```

#### 6.2.2 结束会话

**接口地址**：`POST /end_session/`

**请求参数**：
- `session_id` (query): 会话 ID

**行为说明**：
- 先将 Redis 中的 `medical_context`、`entities`、`summary`、`recent_messages` 回写到 PostgreSQL 的 `session_context_snapshots` 表。
- 回写成功后删除当前会话的 Redis Key，释放短期上下文缓存。

**响应**：
```json
{
  "session_id": "40e2743ccffa4207",
  "status": "success",
  "message": "Session context persisted and Redis keys cleaned"
}
```

### 6.3 文件上传接口

#### 6.3.1 上传文件

**接口地址**：`POST /upload_files/`

**请求参数**：
- `session_id` (query): 会话 ID
- `is_public` (query): 是否上传到通用知识库，默认 `false`
- `files` (form-data): 文件列表

**支持格式**：.pdf, .docx

**权限说明**：
- `is_public=false`：上传到当前用户个人知识库。
- `is_public=true`：上传到通用知识库，仅 `COMMON_KB_ADMIN_USERS` 配置内的管理员可用；普通用户请求会返回 403。

**响应**：
```json
{
  "status": "success",
  "message": "文件解析成功"
}
```

### 6.4 智能搜索接口

#### 6.4.1 AI 搜索

**接口地址**：`POST /ai_search/`

**请求参数**：
- `session_id` (query): 会话 ID
- `request` (body):
  ```json
  {
    "message": "string",
    "medical_context": {
      "age": "string",
      "gender": "string",
      "duration": "string",
      "temperature": "string",
      "history": "string",
      "allergies": "string",
      "medications": "string"
    }
  }
  ```

  **响应**：SSE 流式响应

  **事件类型**：
- `message`: 检索内容、AI 回复、推荐问题、图片/视频结果
- `end`: 对话结束
- `error`: 错误信息

#### 6.4.2 深度研究

**接口地址**：`POST /deep_research/`

**请求参数**：同 AI 搜索

**响应**：SSE 流式响应（包含 Agent 思考过程）

### 6.5 历史记录接口

#### 6.5.1 获取文件列表

**接口地址**：`GET /get_files/`

**响应**：
```json
[
  {
    "user_id": "1",
    "file_name": "医学文档.pdf",
    "knowledge_scope": "personal",
    "created_at": "2024-01-01T00:00:00",
    "updated_at": "2024-01-01T00:00:00"
  }
]
```

#### 6.5.2 删除文件

**接口地址**：`DELETE /delete_file/`

**请求参数**：
- `file_name` (query): 文件名称
- `scope` (query): 删除范围，`personal` 或 `common`，默认 `personal`

**行为说明**：
- 个人知识库删除当前用户 ES 索引与 PG 元数据。
- 通用知识库删除 `common` ES 索引与 PG 元数据，仅管理员可操作。
- ES 删除按上传时的 `doc_id = xxhash(file_name)` 命中，同时用 `docnm/docnm_kwd` 做兜底匹配，确保对应 chunks 不再被 RAG 召回。

**响应**：
```json
{
  "message": "File deleted successfully",
  "deleted_chunks": 12
}
```

#### 6.5.3 获取会话消息

**接口地址**：`GET /get_messages/`

**请求参数**：
- `session_id` (query): 会话 ID

**响应**：
```json
[
  {
    "message_id": "uuid",
    "session_id": "40e2743ccffa4207",
    "user_question": "string",
    "model_answer": "string",
    "documents": "[...]",
    "recommended_questions": "[...]",
    "think": "string",
    "created_at": "2024-01-01 00:00:00"
  }
]
```

#### 6.5.4 获取会话列表

**接口地址**：`GET /get_sessions/`

**响应**：
```json
{
  "user_id": "1",
  "sessions": [
    {
      "session_id": "40e2743ccffa4207",
      "session_name": "感冒咨询",
      "user_id": "1",
      "created_at": "2024-01-01 00:00:00",
      "updated_at": "2024-01-01 00:00:00"
    }
  ]
}
```

---

## 八、Context Memory 管理机制

### 8.1 设计背景与动机

医疗问诊是典型的长对话场景：用户可能分多轮描述症状、补充既往史、追问用药细节。系统采用 **Redis 为主，PG 历史兜底** 的上下文管理方式：活跃会话优先从 Redis 读取结构化上下文和近期对话；Redis Key 过期、服务重启或会话恢复时，再从 PostgreSQL 的上下文快照和历史消息中兜底恢复。

如果每轮对话都直接查询 PostgreSQL 的 messages 表并把原始历史传给 Prompt，会存在两个问题：

1. **DB 查询延迟**：每轮对话都查 PG，高并发时成为瓶颈
2. **上下文利用不充分**：历史对话以原始文本形式传入 Prompt，LLM 需要从大段文本中自行提取关键医疗信息（既往史、用药、过敏史），容易遗漏

因此引入 Redis 作为会话级上下文缓存层，配合结构化信息提取、PG 快照回写和恢复逻辑，实现分层记忆管理。

### 8.2 分层记忆架构

```
┌─────────────────────────────────────────────────────┐
│              工作记忆（Working Memory）                │
│        当前轮次 Prompt 内的即时上下文                   │
│        来源：Redis 加载 → 注入 System Prompt           │
├─────────────────────────────────────────────────────┤
│              短期记忆（Short-term Memory）             │
│        会话级：最近 N 轮对话 + 结构化问诊信息           │
│        存储：Redis，TTL = 会话超时时间                  │
├─────────────────────────────────────────────────────┤
│              长期记忆（Long-term Memory）              │
│        用户级：完整对话历史、知识库文档                  │
│        存储：PostgreSQL + Elasticsearch，持久化         │
└─────────────────────────────────────────────────────┘
```

**分层职责：**

| 层级 | 存储 | 数据内容 | 生命周期 |
|------|------|---------|---------|
| 工作记忆 | Prompt 内 | 当前轮次的检索结果 + 结构化上下文摘要 | 单轮 |
| 短期记忆 | Redis | 最近对话、结构化问诊信息、提取的医疗实体 | 会话级（TTL 2h） |
| 长期记忆 | PostgreSQL | 完整对话历史、用户信息、会话上下文快照 | 永久 |

### 8.3 Redis 数据结构与 Key 设计

#### 8.3.1 对话历史缓存（List）

```
Key:    session:{session_id}:messages
Type:   List
TTL:    7200s（2小时）

# 每轮对话完成后追加
RPUSH session:40e2743ccffa4207:messages '{
  "role": "user",
  "content": "我最近总是头疼，已经持续三天了",
  "timestamp": 1712736000
}'
RPUSH session:40e2743ccffa4207:messages '{
  "role": "assistant",
  "content": "头痛持续三天需要关注...",
  "timestamp": 1712736005
}'

# 获取最近 N 轮对话（滑动窗口，取最近 10 轮 = 20 条消息）
LRANGE session:40e2743ccffa4207:messages -20 -1
```

选择 List 的原因：对话天然有序，RPUSH 追加 O(1)，LRANGE 按范围取最近 N 轮效率高，作为活跃会话的主读路径；PG `messages` 表保留完整历史，作为 Redis 缺失时的兜底来源。

#### 8.3.2 结构化问诊信息（Hash）

```
Key:    session:{session_id}:medical_context
Type:   Hash
TTL:    7200s

# 用户通过前端表单填写时直接写入
HSET session:40e2743ccffa4207:medical_context
  age           "35"
  gender        "男"
  duration      "3天"
  temperature   "37.5"
  history       "高血压病史5年"
  allergies     "青霉素过敏"
  medications   "氨氯地平 5mg 每日一次"

# 从对话中提取到新信息时增量更新
HSET session:40e2743ccffa4207:medical_context
  history       "高血压病史5年；2024年胃镜检查正常"

# 每轮对话前读取完整上下文
HGETALL session:40e2743ccffa4207:medical_context
```

选择 Hash 的原因：问诊信息包含多个独立字段，Hash 支持单字段原子更新（HSET），避免读取-修改-写回的竞态问题；HGETALL 一次性获取完整状态用于 Prompt 注入。

#### 8.3.3 提取的医疗实体（Hash）

```
Key:    session:{session_id}:entities
Type:   Hash
TTL:    7200s

# 从对话中 LLM 自动提取的结构化实体，逐轮累积
HSET session:40e2743ccffa4207:entities
  symptoms      '["头痛-持续3天-前额部位", "恶心-偶发"]'
  medications   '["氨氯地平 5mg qd", "布洛芬 400mg prn"]'
  history       '["高血压5年", "2024年胃镜正常"]'
  timeline      '["3天前开始头痛", "昨天出现恶心"]'
```

#### 8.3.4 Key 命名规范

```
统一前缀:  session:{session_id}:
命名规则:  session:{session_id}:{数据类别}

完整 Key 清单:
  session:{sid}:messages         → List   对话历史缓存
  session:{sid}:medical_context  → Hash   结构化问诊信息
  session:{sid}:entities         → Hash   提取的医疗实体
  session:{sid}:summary          → String 历史摘要缓存
```

- `session_id` 复用现有的 16 位 hex 字符串（如 `40e2743ccffa4207`）
- 所有 Key 统一 TTL=7200s，会话活跃时通过心跳续期
- 会话正常结束时先回写 PG 快照，再主动 DEL 清理 Redis；异常断开由 TTL 兜底回收，下次请求可从 PG 快照恢复

#### 8.3.5 PostgreSQL 上下文快照

Redis 负责活跃会话的低延迟读写，但 Redis TTL 到期或服务重启后可能丢失短期上下文，因此增加 `session_context_snapshots` 表作为恢复兜底：

```sql
CREATE TABLE IF NOT EXISTS session_context_snapshots (
    session_id VARCHAR(16) PRIMARY KEY,
    user_id VARCHAR(255),
    medical_context TEXT,
    entities TEXT,
    summary TEXT,
    recent_messages TEXT,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

**写入时机**：
- 每轮对话完成后，将 Redis 中的 `medical_context`、`entities`、`summary`、`recent_messages` upsert 到 PG 快照表。
- 异步实体抽取成功后再次回写，确保新增过敏史、既往史等结构化信息可恢复。
- 摘要压缩成功后再次回写，确保长对话摘要可恢复。
- 用户显式结束会话时，先回写快照，再删除 Redis Key。

**恢复时机**：
- `/ai_search/` 和 `/deep_research/` 收到请求后，先检查 Redis 是否已有当前 `session_id` 的上下文。
- 如果 Redis 缺失，则按 `session_id + user_id` 查询 PG 快照，恢复到 Redis Hash/List/String，并重新设置 TTL。
- 如果 PG 快照也不存在，则按新会话继续处理，PG `messages` 历史仍可作为 Prompt 的轻量兜底。

### 8.4 结构化信息提取

#### 8.4.1 双通道信息采集

```
信息来源 ①：前端表单显式填写
  用户填写 age/gender/history/allergies/medications
      │
      ▼
  直接写入 Redis session:{sid}:medical_context

信息来源 ②：对话中隐式提取
  用户说："我之前吃过阿莫西林，后来过敏了"
      │
      ▼
  LLM 实体抽取（每轮对话后异步执行）
      │
      ▼
  增量更新 Redis session:{sid}:entities
  + 更新 session:{sid}:medical_context 的 allergies 字段
```

#### 8.4.2 对话实体抽取

每轮对话完成后，异步调用 LLM 从最新一轮对话中提取医疗实体，增量更新到 Redis：

```python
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
```

```python
async def extract_entities_async(session_id: str, user_msg: str, assistant_msg: str):
    """异步提取实体，不阻塞主对话流程"""
    # 读取已有实体
    existing = redis.hgetall(f"session:{session_id}:entities")

    result = await llm.ainvoke(ENTITY_EXTRACTION_PROMPT.format(
        user_message=user_msg,
        assistant_message=assistant_msg,
        existing_entities=json.dumps(existing, ensure_ascii=False)
    ))
    new_entities = json.loads(result.content)

    # 增量合并到 Redis
    for field, values in new_entities.items():
        if values:
            existing_values = json.loads(existing.get(field, "[]"))
            merged = existing_values + values
            redis.hset(f"session:{session_id}:entities", field, json.dumps(merged, ensure_ascii=False))

    # 同步更新 medical_context 中的关键字段
    if new_entities.get("allergies"):
        current = redis.hget(f"session:{session_id}:medical_context", "allergies") or ""
        new_allergies = "；".join([a["allergen"] for a in new_entities["allergies"]])
        redis.hset(f"session:{session_id}:medical_context", "allergies",
                   f"{current}；{new_allergies}" if current else new_allergies)
```

**关键设计决策：** 实体抽取采用异步执行（`asyncio.create_task`），不阻塞当前轮的响应返回。抽取结果在下一轮对话时生效。

### 8.5 上下文注入 Prompt

每轮对话前，从 Redis 加载上下文并格式化注入 System Prompt：

```python
async def build_context_prompt(session_id: str) -> str:
    """从 Redis 构建上下文 Prompt 片段"""
    # 1. 读取结构化问诊信息
    medical_ctx = redis.hgetall(f"session:{session_id}:medical_context")

    # 2. 读取提取的实体
    entities = redis.hgetall(f"session:{session_id}:entities")

    # 3. 读取最近对话（滑动窗口）
    recent_messages = redis.lrange(f"session:{session_id}:messages", -20, -1)

    # 4. 格式化
    context_parts = []

    if medical_ctx:
        context_parts.append("【患者基本信息】")
        field_names = {"age": "年龄", "gender": "性别", "duration": "病程",
                       "temperature": "体温", "history": "既往史",
                       "allergies": "过敏史", "medications": "当前用药"}
        for key, label in field_names.items():
            if medical_ctx.get(key):
                context_parts.append(f"- {label}：{medical_ctx[key]}")

    if entities:
        symptoms = json.loads(entities.get("symptoms", "[]"))
        timeline = json.loads(entities.get("timeline", "[]"))
        if symptoms:
            context_parts.append("\n【已采集症状】")
            for s in symptoms:
                context_parts.append(f"- {s}")
        if timeline:
            context_parts.append("\n【症状时间线】")
            for t in timeline:
                context_parts.append(f"- {t}")

    if recent_messages:
        context_parts.append(f"\n【近期对话】（最近{len(recent_messages)//2}轮）")
        for msg_json in recent_messages[-6:]:  # 注入最近 3 轮到 Prompt
            msg = json.loads(msg_json)
            role = "用户" if msg["role"] == "user" else "助手"
            context_parts.append(f"{role}：{msg['content'][:200]}")

    return "\n".join(context_parts)
```

**注入后的 Prompt 示例：**

```
【患者基本信息】
- 年龄：35
- 性别：男
- 病程：3天
- 体温：37.5℃
- 既往史：高血压病史5年
- 过敏史：青霉素过敏
- 当前用药：氨氯地平 5mg 每日一次

【已采集症状】
- 头痛-持续3天-前额部位
- 恶心-偶发

【症状时间线】
- 3天前开始头痛
- 昨天出现恶心

【近期对话】（最近3轮）
用户：我最近总是头疼，已经持续三天了
助手：头痛持续三天需要关注，请问是什么部位的疼痛...
用户：前额这里，而且昨天开始有点恶心
助手：前额头痛伴恶心，结合您的高血压病史...
```

### 8.6 上下文压缩策略

长对话场景下，对话历史可能超出 LLM 上下文窗口，采用滑动窗口 + 摘要压缩：

```python
async def compress_context_if_needed(session_id: str):
    """对话历史超过阈值时触发摘要压缩"""
    msg_count = redis.llen(f"session:{session_id}:messages")

    if msg_count > 30:  # 超过 15 轮
        # 取出早期对话
        old_messages = redis.lrange(f"session:{session_id}:messages", 0, -21)

        # LLM 生成摘要
        summary = await llm.ainvoke(SUMMARY_PROMPT.format(
            messages=format_messages(old_messages)
        ))

        # 缓存摘要
        redis.set(f"session:{session_id}:summary", summary.content)

        # 裁剪早期消息，只保留最近 10 轮
        redis.ltrim(f"session:{session_id}:messages", -20, -1)

SUMMARY_PROMPT = """请将以下医疗问诊对话压缩为摘要，保留所有关键医疗信息：
1. 患者描述的所有症状及变化
2. 已讨论的可能原因
3. 已给出的建议
4. 待确认的信息

对话内容：
{messages}

请输出简洁的摘要（不超过300字）。"""
```

### 8.7 会话生命周期管理

```
会话创建（create_session）
    │
    ▼
Redis 初始化 Key（medical_context / messages / entities）
    │
    ▼
对话进行中 ←──────────────────────────────┐
    │                                      │
    ├── 每轮对话：                          │
    │   ├── 若 Redis 缺失 → 从 PG 快照恢复    │
    │   ├── 合并前端 medical_context         │
    │   ├── 分诊检测读取年龄/既往史等上下文    │
    │   ├── 从 Redis 加载上下文 → 注入 Prompt │
    │   ├── LLM 生成回答                    │
    │   ├── RPUSH 对话到 Redis messages     │
    │   ├── 异步提取实体 → 更新 Redis entities│
    │   ├── 写入 PG messages 表（持久化）     │
    │   ├── upsert PG 上下文快照             │
    │   └── EXPIRE 续期所有 Key              │
    │                                      │
    ├── 对话历史 > 30 条 → 触发摘要压缩并回写快照 ─┘
    │
    ▼
会话结束 / TTL 过期
    │
    ├── 正常结束：/end_session/ → PG 快照回写成功 → DEL Redis Keys
    └── 异常断开：TTL 兜底回收 → 下次请求 restore_session_context() 从 PG 快照恢复
```

### 8.8 与现有模块的集成

Context Memory 机制需要与现有模块对接：

| 现有模块 | 集成方式 |
|---------|---------|
| `ai_serarch_rt.py` `/ai_search/` | 请求进入后先调用 `restore_session_context()`；保存前端 `medical_context` 后，从 Redis 构建上下文 Prompt；PG 历史问题保留为兜底 |
| `ai_serarch_rt.py` `/deep_research/` | 请求进入后先恢复上下文，Agent 规划时注入结构化问诊信息，提升规划准确性 |
| `ai_serarch_rt.py` `/end_session/` | 正常结束会话时，先回写 PG 上下文快照，再清理 Redis Key |
| `chat.py` `get_chat_completion()` | 对话完成后调用 `on_dialog_complete()`，写入 Redis 并回写 PG 快照，异步触发实体抽取 |
| `chat.py` `write_chat_to_db()` | 保持不变，PG 仍作为持久化存储 |
| `context_memory.py` | 提供 `persist_session_context()`、`restore_session_context()`、`end_session_context()`，实现 Redis 主读写与 PG 兜底恢复 |
| `triage.py` `detect_emergency()` | 结合 Redis/request 中的 `medical_context`，把年龄、既往史、妊娠等风险因素纳入分诊 |
| `utils/prompt.py` `DirectAnswerPrompt` | Prompt 模板中增加结构化上下文占位符 |

**改造后的对话流程：**

```
用户提问
   ↓
恢复 Redis 上下文（Redis 缺失时从 PG 快照恢复）
   ↓
保存/合并前端结构化问诊信息
   ↓
分诊检测（结合年龄、既往史、妊娠等上下文，提升准确性）
   ↓
从 Redis 加载上下文（medical_context + entities + recent messages）
   ↓
构建增强 Prompt（结构化上下文 + 检索结果 + 用户问题）
   ↓
LLM 生成回答（流式输出）
   ↓
并行执行：
  ├── RPUSH 对话到 Redis
  ├── 写入 PG messages 表
  ├── 异步实体抽取 → 更新 Redis
  ├── upsert PG 上下文快照
  └── 检查是否需要摘要压缩，摘要成功后再次回写快照
```

---

## 九、性能优化

### 9.1 检索性能优化

**优化策略**：

| 策略 | 实现 | 效果 |
|------|------|------|
| 索引优化 | Elasticsearch 向量索引 | 检索速度提升 50% |
| 缓存机制 | Redis 缓存热门查询 | 减少重复检索 |
| 批量操作 | 批量插入文档 | 减少网络开销 |
| 连接池 | 数据库连接池 | 减少连接建立时间 |

### 9.2 API 性能优化

**优化策略**：

| 策略 | 实现 | 效果 |
|------|------|------|
| 异步处理 | FastAPI 异步路由 | 提升并发能力 |
| 流式响应 | SSE 实时推送 | 降低首字延迟 |
| 重试机制 | API 调用失败自动重试 | 提高可靠性 |
| 速率限制 | 限制 API 调用频率 | 防止资源耗尽 |

### 9.3 成本优化

**优化策略**：

| 策略 | 实现 | 效果 |
|------|------|------|
| Token 优化 | 精简 Prompt | 减少 LLM 调用成本 |
| 缓存复用 | 缓存 Embedding 结果 | 减少 Embedding 调用 |
| 模型选择 | 根据场景选择模型 | 平衡成本和质量 |

---

## 十、安全考虑

### 10.1 数据安全

| 风险 | 防护措施 |
|------|---------|
| SQL 注入 | SQLAlchemy 参数化查询 |
| XSS 攻击 | 输入验证 + 输出转义 |
| CSRF 攻击 | JWT Token 认证 |
| 数据泄露 | 敏感信息加密存储 |

### 10.2 API 安全

| 风险 | 防护措施 |
|------|---------|
| 未授权访问 | JWT Token 验证 |
| API 滥用 | 速率限制 |
| 重放攻击 | Token 过期机制 |
| 中间人攻击 | HTTPS 加密传输 |

### 10.3 医疗安全

| 风险 | 防护措施 |
|------|---------|
| 错误诊断 | 明确免责声明 |
| 紧急情况 | 分诊系统识别 |
| 处方建议 | 严禁提供剂量信息 |
| 隐私泄露 | 用户数据隔离 |

---

## 十一、扩展性设计

### 11.1 多模型支持

系统设计支持切换不同的 LLM 和 Embedding 模型：

| 模型类型 | 当前实现 | 可扩展 |
|---------|---------|--------|
| LLM | DashScope, DeepSeek | OpenAI, Anthropic, 本地模型 |
| Embedding | DashScope | OpenAI, Cohere, 本地模型 |
| Rerank | DashScope | BGE, Cohere Rerank |

### 11.2 功能扩展

**可扩展功能**：

| 功能 | 优先级 | 说明 |
|------|--------|------|
| 语音输入 | 中 | 语音转文字 |
| 图片识别 | 中 | 症状图片分析 |
| 视频通话 | 低 | 实时视频问诊 |
| 健康档案 | 中 | 长期健康数据跟踪 |
| 用药提醒 | 低 | 定时服药提醒 |
| 预约挂号 | 中 | 医院预约集成 |

### 11.3 多租户支持

**设计思路**：

- 用户级别数据隔离
- Elasticsearch 索引隔离（按 user_id 分索引）
- 知识库独立管理
- 会话数据独立存储

---

## 十二、项目总结

### 12.1 技术亮点

1. **双路检索融合**：本地知识库 + 网络搜索，确保信息全面性
2. **Agent 智能规划**：自动选择检索策略，提升效率
3. **反思机制**：自动判断信息是否充分，补充检索
4. **分诊系统**：识别高风险症状，提供就医建议
5. **流式响应**：SSE 实时推送，提升用户体验
6. **混合检索**：向量相似度 + 词项相似度，提高准确性
7. **Context Memory 管理**：Redis 分层记忆 + 结构化信息提取，显著提升长对话的逻辑连贯性

### 12.2 适用场景

- 院内智能问诊系统
- 在线健康咨询平台
- 医疗知识库检索
- 健康教育问答
- 用药咨询助手

### 12.3 后续优化方向

| 方向 | 说明 |
|------|------|
| 性能优化 | 增加缓存层，提升检索速度 |
| 用户体验 | 增加语音输入、多轮对话优化 |
| 数据扩展 | 支持更多数据源（医学文献、临床指南） |
| 推荐算法 | 结合用户历史行为优化推荐精度 |
| 多语言 | 支持多语言问答 |
| 离线模式 | 本地知识库离线检索 |
