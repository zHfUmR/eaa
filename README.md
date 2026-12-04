# Enterprise AI Assistant

企业内部 IT 服务台智能助手：**Dify + FastAPI + PostgreSQL + Redis + Flutter**。

目标不是聊天 Demo，而是一个具备真实业务闭环（知识问答 → 软件申请 → 工单查询 → 转人工 → 审计）的项目。

## 当前进度

| 阶段 | 内容 | 状态 |
| --- | --- | --- |
| Phase 0 | 环境、仓库骨架 | ✅ 完成 |
| Phase 1 | Dify 接入 | 🟡 开发期使用 **Dify Cloud**（`https://api.dify.ai`）；本地自托管镜像挂起，网络恢复后可续传 |
| Phase 2 | 知识库 RAG、评估集 | 🟡 Cloud 知识库已索引，6 份文档命中正常；连接步骤召回待调 Top K |
| Phase 3 | FastAPI 认证 / 工单 / 状态机 | 🟡 骨架已可运行，待补集成测试 |
| Phase 4 | Dify ↔ FastAPI 工具闭环 | ✅ 完成：意图判断 → 建单/查单/知识问答，带来源与工单卡片 |
| Phase 5 | Flutter 客户端（iOS + Android） | ⬜ 待开始 |
| Phase 6 | Compose / Nginx / 验收 | ⬜ 待开始 |

## 仓库结构

```
.
├── backend/            FastAPI 服务（uv 管理，Python 3.11）
│   ├── app/
│   │   ├── api/        路由与依赖（auth / chat / tickets / admin）
│   │   ├── core/       配置、JWT、密码哈希
│   │   ├── db/         SQLAlchemy 引擎与 Base
│   │   ├── models/     User / Ticket / TicketEvent / ChatSession / AICallLog
│   │   ├── schemas/    Pydantic 请求响应
│   │   ├── repositories/ 数据访问
│   │   ├── services/   工单状态机与业务编排
│   │   └── integrations/ Dify 适配层（Phase 4）
│   ├── migrations/     Alembic
│   └── tests/
├── mobile/             Flutter 客户端（Phase 5，先放规划）
├── deploy/             Postgres / Redis / API 的 Compose 与 Nginx
├── dify/               Dify DSL 导出与知识库样例（不包含 Dify 源码）
├── docs/               架构、API、部署、ADR
└── scripts/            一键初始化脚本
```

Dify 本体部署在独立目录 `~/Projects/dify`，升级走官方 Compose，不随本仓库发布。

## 快速开始

前置：Docker Desktop（已启动）、`uv`、Python 3.11（`uv python install 3.11`）。

```bash
# 1. 生成本地配置（已生成过可跳过）
cp deploy/.env.example deploy/.env
cp backend/.env.example backend/.env
# 两个 .env 里的 JWT_SECRET 换成 openssl rand -hex 32

# 2. 启动 Postgres + Redis
make up

# 3. 安装后端依赖并建表
cd backend
uv sync
uv run alembic upgrade head

# 4. 启动 API
uv run uvicorn app.main:app --reload
```

- API 文档：http://127.0.0.1:8000/docs
- 健康检查：http://127.0.0.1:8000/health 、`/health/ready`（含 DB/Redis）

也可以一键：`make bootstrap`。

## Dify

当前采用 **Cloud 优先**（见 `docs/adr/0003-dify-cloud-for-development.md`）：

```bash
# backend/.env
DIFY_BASE_URL=https://api.dify.ai
DIFY_APP_API_KEY=app-xxxx
```

本地自托管仍保留为交付形态（Phase 6）：

```bash
cd ~/Projects/dify/docker
docker compose up -d
open http://localhost/install
# 网络不好时用 scripts/pull-dify-images.sh 续传镜像
```

Dify 应用 Key 只写进 `backend/.env` 的 `DIFY_APP_API_KEY`，**绝不进入 Flutter、仓库或截图**。

## 端口

| 服务 | 端口 |
| --- | --- |
| Dify（Nginx） | 80 |
| FastAPI | 8000 |
| PostgreSQL | 5432 |
| Redis | 6379 |

## 已验证

- `docker compose -f deploy/compose.yaml up -d` 启动 Postgres/Redis
- `alembic upgrade head` 生成全部业务表
- `pytest` 覆盖健康检查与工单状态机

（Phase 3 完成后补充端到端验收记录到 `docs/test-report.md`。）

## 文档

- [项目改动总结](docs/change-summary.md)（本次全部改动）
- [本地部署全流程与面试手册](docs/local-deployment-and-interview.md) ← 从零复现 + 面试讲稿
- [架构](docs/architecture.md) · [API](docs/api.md) · [部署](docs/deployment.md) · [测试记录](docs/test-report.md)
- [Dify 工具调用配置](docs/dify-tools.md) · [ADR 0001 单仓](docs/adr/0001-monorepo.md) · [ADR 0002 Dify 独立部署](docs/adr/0002-dify-external-deployment.md) · [ADR 0003 Cloud 优先](docs/adr/0003-dify-cloud-for-development.md)

## 关键约束

1. Flutter 只调用 FastAPI，不直连 Dify，不持有任何模型/数据库密钥。
2. 写操作（创建工单、改状态）必须由后端校验权限与状态机，模型无权直接改库。
3. 所有密钥走环境变量；`.env` 已加入 `.gitignore`。
4. Dify 与业务容器分属两个 Compose 单元，升级互不影响。
