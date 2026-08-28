# 医疗问诊AI系统 - 完整部署手册

## 📋 目录

- [系统要求](#系统要求)
- [架构说明](#架构说明)
- [快速启动](#快速启动)
- [详细部署步骤](#详细部署步骤)
- [服务验证](#服务验证)
- [常见问题](#常见问题)
- [日志查看](#日志查看)
- [运维命令](#运维命令)

---

## 系统要求

### 硬件要求
- CPU: 4核及以上
- 内存: 至少8GB（推荐16GB）
- 磁盘: 至少20GB可用空间

### 软件要求
- Docker Engine 20.10+
- Docker Compose 2.0+
- Node.js 18+ (前端开发环境)
- Python 3.11+ (后端开发环境，可选)

---

## 架构说明

### 服务架构

```
┌─────────────────────────────────────────────────────┐
│                    前端 (React + Vite)               │
│                    端口: 5181                        │
└─────────────────────┬───────────────────────────────┘
                      │
                      ↓
┌─────────────────────────────────────────────────────┐
│               后端 API (FastAPI)                     │
│                    端口: 8000                        │
└──────┬────────┬────────┬────────┬──────────────────┘
       │        │        │        │
       ↓        ↓        ↓        ↓
  ┌────────┐ ┌─────┐ ┌────────┐ ┌─────────┐
  │Redis   │ │  ES │ │Postgres│ │ External│
  │:6379   │ │:1200│ │:5432   │ │   APIs  │
  │会话记忆│ │检索 │ │长期记忆│ │         │
  └────────┘ └─────┘ └────────┘ └─────────┘
```

### 核心服务列表

| 服务名 | 容器名 | 端口 | 说明 |
|--------|--------|------|------|
| ai_search | ai_search_api | 8000 | FastAPI后端服务 |
| redis | medical_redis | 6379 | Redis缓存(会话记忆) |
| es01 | gsk-es-01 | 1200 | Elasticsearch搜索引擎 |
| gsk_pg | gsk_pg | 5432 | PostgreSQL数据库 |

---

## 快速启动

### 一键启动所有服务

```bash
# 1. 进入后端目录
cd backend

# 2. 启动所有后端服务
docker-compose up -d

# 3. 验证服务状态
docker-compose ps

# 4. 查看日志
docker-compose logs -f 

# 5. 启动前端（新终端）
cd frontend
npm install
npm run dev
```

### 访问地址

- **前端应用**: http://localhost:5181
- **后端API文档**: http://localhost:8000/docs
- **Elasticsearch**: http://localhost:1200

---

## 详细部署步骤

### 第一步：配置环境变量

#### 1. 后端环境变量

检查 `backend/.env.docker` 文件，确保包含以下配置：

```bash
# Elasticsearch配置
ELASTIC_PASSWORD=infini_rag_flow
ES_PORT=1200
STACK_VERSION=8.11.3
MEM_LIMIT=8073741824
TIMEZONE='Asia/Shanghai'

# API Keys
DASHSCOPE_API_KEY="your_dashscope_api_key_here"
SERPER_API_KEY="your_serper_api_key_here"

# 通用知识库管理员配置，多个用户名用英文逗号分隔
COMMON_KB_ADMIN_USERS="admin"

# 中间件连接配置
DATABASE_URL="postgresql://postgres:pg123456@gsk_pg:5432/gsk"
ES_URL="http://es01:9200"
REDIS_URL="redis://redis:6379/0"
```

**⚠️ 重要**: 必须替换 `DASHSCOPE_API_KEY` 和 `SERPER_API_KEY` 为你的实际API密钥。

**知识库权限说明**:

- `COMMON_KB_ADMIN_USERS` 用来配置“通用知识库管理员”。
- 默认只有用户名为 `admin` 的账号可以上传和删除通用知识库文档。
- 普通用户只能上传和管理自己的个人知识库文档。
- 修改 `.env.docker` 后，需要重新创建后端容器使配置生效：

```bash
cd backend
docker compose up -d --force-recreate ai_search
```

#### 2. 前端环境变量

检查 `frontend/.env` 文件：

```bash
VITE_TITLE = 医疗问诊Agent
VITE_API_BASE = /ai-search
VITE_API_PROXY = http://localhost:8000/
```

### 第二步：清理旧容器（如果有）

```bash
cd backend

# 停止并删除所有容器
docker-compose down

# 删除特定容器（如果存在）
docker rm -f gsk-es-01 gsk_pg ai_search_api medical_redis 2>/dev/null

# 清理未使用的资源
docker system prune -f
```

### 第三步：构建并启动后端服务

```bash
cd backend

# 构建镜像（首次启动或代码更新后）
docker-compose build

# 启动所有服务
docker-compose up -d

# 查看服务状态
docker-compose ps
```

**预期输出**:

```
NAME            STATUS              PORTS
ai_search_api   Up 10 seconds       0.0.0.0:8000->8000/tcp
gsk-es-01       Up 10 seconds       0.0.0.0:1200->9200/tcp
gsk_pg          Up 10 seconds       0.0.0.0:5432->5432/tcp
medical_redis   Up 10 seconds       0.0.0.0:6379->6379/tcp
```

### 第四步：验证后端服务

```bash
# 1. 检查后端API
curl http://localhost:8000/docs

# 2. 验证Redis连接
docker exec medical_redis redis-cli ping
# 预期输出: PONG

# 3. 查看后端日志
docker-compose logs --tail=50 ai_search | grep -E "Started|Uvicorn|Application startup"
# 预期输出:
# INFO:     Started server process [1]
# INFO:     Application startup complete.
# INFO:     Uvicorn running on http://0.0.0.0:8000
```

### 第五步：启动前端服务

```bash
# 1. 进入前端目录
cd frontend

# 2. 安装依赖
npm install

# 3. 启动开发服务器
npm run dev

# 4. 在浏览器访问
open http://localhost:5181
```

---

## 服务验证

### 1. 后端API验证

```bash
# 访问Swagger文档
open http://localhost:8000/docs

# 测试健康检查（如果有）
curl http://localhost:8000/health
```

### 2. Redis验证

```bash
# 连接Redis
docker exec -it medical_redis redis-cli

# 测试命令
127.0.0.1:6379> ping
PONG

127.0.0.1:6379> keys *
(empty list or set)

127.0.0.1:6379> exit
```

### 3. Elasticsearch验证

```bash
# 检查ES状态
curl -u elastic:infini_rag_flow http://localhost:1200/_cluster/health?pretty

# 检查节点信息
curl -u elastic:infini_rag_flow http://localhost:1200
```

### 4. PostgreSQL验证

```bash
# 连接数据库
docker exec -it gsk_pg psql -U postgres -d gsk

# 查看表
\dt

# 退出
\q
```

### 5. 完整集成测试

访问前端应用 http://localhost:5181，测试以下功能：
- 用户登录/注册
- 医疗问诊对话
- 知识库上传
- 历史记录查询

### 6. 前端知识库上传验证

系统的 RAG 知识库分为两类：

| 知识库类型 | 上传权限 | 检索范围 |
|------------|----------|----------|
| 通用知识库 | 仅 `COMMON_KB_ADMIN_USERS` 中配置的管理员账号 | 所有用户问诊时都会检索 |
| 个人知识库 | 当前登录用户本人 | 仅当前用户问诊时检索 |

#### 普通用户操作流程

1. 使用普通用户账号登录前端。
2. 左侧导航底部应显示当前登录用户名。
3. 点击左侧“知识库”入口。
4. 点击“添加文件”。
5. 上传弹窗中只会看到“个人知识库”上传入口，不能选择“通用知识库”。
6. 选择 `.pdf` 或 `.docx` 文件并确认上传。
7. 上传完成后，知识库列表中“知识库类型”应显示为“个人”。
8. 普通用户发起问诊时，后端会检索 `common + 当前用户 user_id`，也就是通用知识库和自己的个人知识库。

#### 通用知识库管理员操作流程

1. 使用 `COMMON_KB_ADMIN_USERS` 中配置的账号登录，例如默认 `admin`。
2. 左侧导航底部应显示当前登录用户名。
3. 点击左侧“知识库”入口。
4. 点击“添加文件”。
5. 上传弹窗中可以选择“个人知识库”或“通用知识库”。
6. 选择“个人知识库”时，文件只对当前管理员账号生效。
7. 选择“通用知识库”时，文件写入 `common` 索引，所有用户问诊时都可以参与召回。
8. 上传完成后，知识库列表中“知识库类型”会显示“个人”或“通用”。

#### 权限验证

前端只负责展示不同操作入口，真正的权限校验在后端完成：

- 普通用户即使绕过页面直接请求 `/upload_files/?is_public=true`，后端也会返回 403。
- 管理员可以上传和删除通用知识库文档。
- 普通用户只能删除自己的个人知识库文档。

#### 常用排查命令

```bash
# 查看当前后端是否读取到通用知识库管理员配置
cd backend
docker compose exec ai_search python -c "import os; print(os.getenv('COMMON_KB_ADMIN_USERS'))"

# 查看 ES 中当前有哪些知识库索引
curl -u elastic:infini_rag_flow http://localhost:1200/_cat/indices?v

# 查看上传和解析日志
docker compose logs -f ai_search
```

---

## 常见问题

### 问题1：端口被占用

**错误信息**:
```
Error: bind: address already in use
```

**解决方案**:
```bash
# 查看端口占用
lsof -i :8000
lsof -i :6379
lsof -i :5432
lsof -i :1200

# 停止占用进程
kill -9 <PID>
```

### 问题2：容器名称冲突

**错误信息**:
```
Error: The container name "/gsk-es-01" is already in use
```

**解决方案**:
```bash
# 删除旧容器
docker rm -f gsk-es-01 gsk_pg ai_search_api medical_redis

# 重新启动
docker-compose up -d
```

### 问题3：镜像拉取超时

**错误信息**:
```
Error: pull access denied / timeout
```

**解决方案**:

已在Dockerfile中配置阿里云镜像源，如果仍有问题：

```bash
# 配置Docker镜像加速器
# Docker Desktop -> Settings -> Docker Engine

{
  "registry-mirrors": [
    "https://docker.m.daocloud.io",
    "https://dockerhub.icu"
  ]
}

# 重启Docker Desktop
```

### 问题4：SSL证书验证失败

**错误信息**:
```
SSLError(SSLCertVerificationError...
```

**解决方案**:

已在Dockerfile中配置信任主机：
```dockerfile
RUN pip config set global.index-url "https://mirrors.aliyun.com/pypi/simple/"
RUN pip config set global.trusted-host "mirrors.aliyun.com"
```

### 问题5：Python依赖缺失

**错误信息**:
```
ModuleNotFoundError: No module named 'xxx'
```

**解决方案**:
```bash
# 添加到 requirements.txt
echo "xxx" >> backend/app/requirements.txt

# 重新构建
docker-compose build ai_search
docker-compose up -d
```

### 问题6：Elasticsearch启动慢

**现象**: ES容器一直显示 `health: starting`

**原因**: Elasticsearch启动需要30-60秒

**解决方案**:
```bash
# 等待1-2分钟后检查
docker-compose ps

# 查看ES日志
docker-compose logs es01 | tail -50
```

---

## 日志查看

### 查看后端日志

```bash
# 实时查看（推荐）
cd backend
docker-compose logs -f ai_search

# 查看最近100行
docker-compose logs --tail=100 ai_search

# 只看错误日志
docker-compose logs ai_search | grep -i error

# 带时间戳查看
docker logs -f --timestamps ai_search_api
```

### 查看其他服务日志

```bash
# Redis日志
docker-compose logs redis

# PostgreSQL日志
docker-compose logs gsk_pg

# Elasticsearch日志
docker-compose logs es01

# 所有服务日志
docker-compose logs -f
```

### 进入容器查看

```bash
# 进入后端容器
docker exec -it ai_search_api /bin/bash

# 进入Redis容器
docker exec -it medical_redis /bin/bash

# 进入PostgreSQL容器
docker exec -it gsk_pg /bin/bash
```

---

## 运维命令

### 服务管理

```bash
# 启动所有服务
docker-compose up -d

# 停止所有服务
docker-compose down

# 重启特定服务
docker-compose restart ai_search

# 重启所有服务
docker-compose restart

# 查看服务状态
docker-compose ps

# 查看资源使用
docker stats
```

### 数据管理

```bash
# 备份PostgreSQL
docker exec gsk_pg pg_dump -U postgres gsk > backup_$(date +%Y%m%d).sql

# 恢复PostgreSQL
cat backup_20250101.sql | docker exec -i gsk_pg psql -U postgres gsk

# 备份Redis
docker exec medical_redis redis-cli BGSAVE
docker cp medical_redis:/data/dump.rdb ./redis_backup_$(date +%Y%m%d).rdb

# 恢复Redis
docker cp ./redis_backup_20250101.rdb medical_redis:/data/dump.rdb
docker-compose restart redis
```

### 清理操作

```bash
# 停止并删除容器（保留数据）
docker-compose down

# 停止并删除容器和数据卷（清空所有数据）
docker-compose down -v

# 清理未使用的镜像
docker image prune -a

# 清理所有未使用资源
docker system prune -a
```

### 更新部署

```bash
# 1. 拉取最新代码
git pull

# 2. 停止服务
docker-compose down

# 3. 重新构建
docker-compose build --no-cache

# 4. 启动服务
docker-compose up -d

# 5. 查看日志
docker-compose logs -f ai_search
```

---

## 已解决的问题

### 1. ✅ 添加Redis服务

**修改文件**: `backend/docker-compose.yml`

添加了Redis服务配置：
```yaml
redis:
  container_name: medical_redis
  image: redis:7-alpine
  ports:
    - "6379:6379"
  volumes:
    - redis_data:/data
  command: redis-server --appendonly yes
  restart: unless-stopped
  healthcheck:
    test: ["CMD", "redis-cli", "ping"]
    interval: 10s
    timeout: 3s
    retries: 5
```

### 2. ✅ 解决SSL证书问题

**修改文件**: `backend/app/Dockerfile`

配置阿里云镜像源：
```dockerfile
RUN pip config set global.index-url "https://mirrors.aliyun.com/pypi/simple/"
RUN pip config set global.trusted-host "mirrors.aliyun.com"
```

### 3. ✅ 添加缺失依赖

**修改文件**: `backend/app/requirements.txt`

添加了：
- `redis==5.0.0` - Redis客户端
- `pytz` - 时区处理

### 4. ✅ 修复语法错误

**修改文件**: `backend/app/utils/prompt.py`

将中文引号 `""` 替换为英文引号 `""`

### 5. ✅ 修正Volume挂载

**修改文件**: `backend/docker-compose.yml`

修正挂载路径：
```yaml
volumes:
  - ./app:/app  # 正确: 挂载到/app
  # - ./app:/app/app  # 错误: 之前的配置
```

### 6. ✅ 配置Redis环境变量

**修改文件**: `backend/.env.docker`

添加Redis连接配置：
```bash
REDIS_URL="redis://redis:6379/0"
```

---

## 开发环境配置

### 本地开发（不使用Docker）

#### 后端

```bash
# 1. 安装Python依赖
cd backend/app
pip install -r requirements.txt

# 2. 配置环境变量
export REDIS_URL="redis://localhost:6379/0"
export DASHSCOPE_API_KEY="your_key"
export DATABASE_URL="postgresql://..."
export ES_URL="http://localhost:9200"

# 3. 启动Redis（Docker）
docker run -d -p 6379:6379 redis:7-alpine

# 4. 启动后端
python app_main.py
# 或
uvicorn app_main:app --reload --port 8000
```

#### 前端

```bash
# 1. 安装依赖
cd frontend
npm install

# 2. 启动开发服务器
npm run dev

# 3. 访问
open http://localhost:5181
```

---

## 生产环境建议

### 1. 安全配置

- 修改所有默认密码
- 使用强密码（至少16位，包含大小写字母、数字、特殊字符）
- 配置防火墙规则
- 启用HTTPS
- 限制API访问频率

### 2. 性能优化

**后端**:
```yaml
# 使用gunicorn启动
command: gunicorn app_main:app -w 4 -k uvicorn.workers.UvicornWorker -b 0.0.0.0:8000
```

**Elasticsearch**:
```yaml
environment:
  - "ES_JAVA_OPTS=-Xms2g -Xmx2g"  # 增加内存
```

**Redis**:
```yaml
command: redis-server --appendonly yes --maxmemory 2gb --maxmemory-policy allkeys-lru
```

### 3. 监控配置

```bash
# 查看容器资源使用
docker stats

# 查看容器健康状态
docker inspect --format='{{.State.Health.Status}}' ai_search_api

# 设置告警（推荐使用Prometheus + Grafana）
```

---

## 附录

### 项目目录结构

```
MedicalAI_2/
├── backend/
│   ├── app/                    # 后端应用代码
│   │   ├── router/            # 路由
│   │   ├── service/           # 业务逻辑
│   │   ├── utils/             # 工具函数
│   │   ├── models/            # 数据模型
│   │   ├── app_main.py        # 主入口
│   │   ├── requirements.txt   # Python依赖
│   │   └── Dockerfile         # 后端镜像
│   ├── docker-compose.yml     # Docker编排文件
│   ├── .env.docker            # 环境变量
│   └── init.sql               # 数据库初始化
├── frontend/
│   ├── src/                   # 前端源代码
│   ├── public/                # 静态资源
│   ├── package.json           # Node依赖
│   ├── vite.config.ts         # Vite配置
│   └── .env                   # 前端环境变量
├── data/                      # 数据目录
├── assets/                    # 资源文件
└── 部署手册.md                # 本文档
```

### 关键配置文件

| 文件路径 | 用途 |
|---------|------|
| `backend/docker-compose.yml` | Docker服务编排 |
| `backend/.env.docker` | 后端环境变量 |
| `backend/app/Dockerfile` | 后端镜像构建 |
| `backend/app/requirements.txt` | Python依赖 |
| `frontend/.env` | 前端环境变量 |
| `frontend/vite.config.ts` | Vite配置 |

### 常用端口号

| 服务 | 端口 | 协议 |
|------|------|------|
| 前端开发服务器 | 5181 | HTTP |
| 后端API | 8000 | HTTP |
| PostgreSQL | 5432 | TCP |
| Redis | 6379 | TCP |
| Elasticsearch | 1200 | HTTP |
| Elasticsearch Transport | 9300 | TCP |

---

## 技术支持

### 相关文档

- [Docker官方文档](https://docs.docker.com/)
- [Docker Compose文档](https://docs.docker.com/compose/)
- [FastAPI文档](https://fastapi.tiangolo.com/)
- [Redis文档](https://redis.io/documentation)
- [Elasticsearch文档](https://www.elastic.co/guide/)

### 问题排查流程

1. 查看服务状态: `docker-compose ps`
2. 查看日志: `docker-compose logs -f ai_search`
3. 检查端口占用: `lsof -i :端口`
4. 重启服务: `docker-compose restart`
5. 重新构建: `docker-compose build --no-cache && docker-compose up -d`

---

**最后更新时间**: 2026-04-11

**部署版本**: v1.0.0

**维护人员**: MedicalAI Team
