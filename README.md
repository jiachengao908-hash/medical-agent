# Medical Agent（智能医疗问诊 Agent）

一个基于 FastAPI、React、LangGraph 与 RAG 的智能医疗问诊项目。系统将本地知识库检索、网络搜索、Agent 规划与反思、多轮会话和风险分诊组合为完整的前后端应用。

> [!IMPORTANT]
> 本项目仅用于技术研究、学习和演示，不构成医疗诊断或治疗建议。遇到急症或持续不适，请及时联系专业医疗机构。

## 主要能力

- LangGraph 驱动的 `Plan → Execute → Reflect → Answer` Agent 工作流
- Elasticsearch 向量与词项混合检索
- Serper 网络搜索与本地知识库双路信息融合
- PDF、DOCX、PPTX、XLSX、Markdown、HTML、TXT 等文档解析
- 高风险症状识别与结构化问诊信息提取
- PostgreSQL 会话持久化、Redis 上下文记忆与 JWT 认证
- SSE 流式回答、知识库管理和 React 对话界面
- OpenAI-compatible 模型服务，可配置 OpenRouter、DashScope 等提供方

## 技术栈

| 层级 | 组件 |
| --- | --- |
| 前端 | React 18、TypeScript、Vite、Ant Design、Valtio |
| 后端 | Python 3.11、FastAPI、Uvicorn |
| Agent | LangChain、LangGraph |
| 数据 | PostgreSQL、Elasticsearch、Redis、ChromaDB |
| 文档解析 | RAGFlow DeepDoc 派生组件、ONNX Runtime |
| 部署 | Docker Compose |

## 项目结构

```text
.
├── backend/
│   ├── app/                 # FastAPI、Agent、RAG、认证与测试
│   ├── docker-compose.yml   # 完整后端服务编排
│   └── .env.docker.sample   # 后端配置模板
├── frontend/                # React + Vite 前端
├── Agent评测方案.md
├── 智能医疗问诊Agent评测体系方案.md
├── 智能医疗问诊Agent-技术方案文档.md
└── 智能医疗问诊Agent-部署手册.md
```

## 快速开始

### 1. 配置后端

```bash
cp backend/.env.docker.sample backend/.env.docker
```

编辑 `backend/.env.docker`，至少设置：

- `OPENAI_API_KEY`：OpenAI-compatible 模型服务密钥
- `OPENAI_BASE_URL`：模型服务地址
- `CHAT_MODEL`、`FAST_MODEL`：对话与轻量任务模型
- `EMBEDDING_MODEL`、`EMBEDDING_DIMENSIONS`：向量模型及维度
- `SERPER_API_KEY`：启用网络搜索时需要
- `JWT_SECRET_KEY`：部署时务必替换为随机强密钥

示例文件中的数据库密码只适用于本地开发，请勿用于公网环境。

### 2. 启动后端及依赖服务

```bash
cd backend
docker compose up -d --build
```

启动后可访问：

- API 文档：<http://localhost:8000/docs>
- Elasticsearch：<http://localhost:1200>
- PostgreSQL：`localhost:5432`
- Redis：`localhost:6380`

### 3. 启动前端

```bash
cd frontend
cp .env.example .env
npm install
npm run dev
```

前端默认连接 `http://localhost:8000/`，开发服务器地址以 Vite 输出为准。

## 测试与构建

```bash
# 后端核心规则测试
cd backend/app
PYTHONPATH=. python -m unittest discover -s tests -v

# 前端检查与构建
cd ../../frontend
npm run lint
npm run build
```

## 进一步阅读

- [技术方案](./智能医疗问诊Agent-技术方案文档.md)
- [部署手册](./智能医疗问诊Agent-部署手册.md)
- [Agent 评测方案](./Agent评测方案.md)
- [完整评测体系](./智能医疗问诊Agent评测体系方案.md)
- [Harness Engineering 实践](./Harness%20Engineering如何应用在项目中.md)

## 安全与隐私

- `.env`、运行时存储、日志及本地知识库不会被 Git 跟踪。
- 请勿向仓库提交真实 API Key、患者信息、会话记录或上传文档。
- 公开部署前应替换所有默认密码、启用 HTTPS，并按实际法规完成隐私与医疗合规评估。

## 开源许可与第三方组件

本项目采用 [Apache License 2.0](./LICENSE)。部分文档解析和检索代码派生自 [InfiniFlow RAGFlow](https://github.com/infiniflow/ragflow)，相关源文件保留了原始版权及 Apache-2.0 许可头，详情见 [NOTICE](./NOTICE)。
