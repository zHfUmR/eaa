<div align="center">

# Enterprise AI Assistant

**企业内部 IT 服务台智能助手 · Dify + FastAPI + PostgreSQL + Flutter**

知识问答 / 软件申请 / 工单查询 / 转人工 —— 一条能跑通、能演示、能讲清楚的 AI 业务闭环

[![Python](https://img.shields.io/badge/Python-3.11.16-3776AB?logo=python&logoColor=white)](#)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.165.1-009688?logo=fastapi&logoColor=white)](#)
[![SQLAlchemy](https://img.shields.io/badge/SQLAlchemy-2.1.9-D71F00?logo=sqlalchemy&logoColor=white)](#)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?logo=postgresql&logoColor=white)](#)
[![Redis](https://img.shields.io/badge/Redis-7-DC382D?logo=redis&logoColor=white)](#)
[![Dify](https://img.shields.io/badge/Dify-Cloud-1C64F2?logo=dify&logoColor=white)](https://cloud.dify.ai)
[![Flutter](https://img.shields.io/badge/Flutter-3.47.3-02569B?logo=flutter&logoColor=white)](#)
[![Docker](https://img.shields.io/badge/Docker%20Compose-v5.8.1-2496ED?logo=docker&logoColor=white)](#)
[![License](https://img.shields.io/badge/license-private-lightgrey)](#)

</div>

---

> **项目定位**
> 不是聊天 Demo，而是一个**有权限、有状态机、有审计、有降级**的企业内部 AI 应用。
> 模型负责理解与检索，业务后端负责身份、规则与数据一致性。

## 它能做什么

| 场景 | 用户说 | 系统做 |
| --- | --- | --- |
| 知识问答 | “macOS 怎么连 VPN” | 检索企业知识库，回答并给出**来源文档** |
| 软件申请 | “帮我装个 Zoom” | 意图识别 → 工具调用 → 落库 → 返回**工单号 + 卡片** |
| 工单查询 | “我的工单到哪一步了” | 校验收件人权限后返回状态与时间线 |
| 无依据拒答 | “公司年假几天” | 明确说“资料不足”，不编造 |
| 越权访问 | 查他人工单 | 服务端判定，返回 **403** |
| AI 不可用 | Dify 挂了 | `/chat` 快速返回 503，**工单链路照常可用** |

## 架构

```text
┌──────────────── Flutter（iOS + Android，Phase 5） ─────────────────┐
│  登录 · 对话 · 来源引用 · 工单卡片 · 工单列表/详情                 │
└──────────────────────────────────┬─────────────────────────────────┘
                                   │ HTTPS + JWT
┌─────────────────────── FastAPI · AI Gateway ───────────────────────┐
│  Auth │ /chat │ Tickets │ Tools │ Admin │ Audit                    │
│  校验身份 → 调 Dify → 整形响应 → 写审计                            │
└──────┬──────────────────────────────────┬──────────────────────────┘
       │ Dify API                         │ SQLAlchemy
┌──────▼──────────────────┐    ┌──────────▼──────────────────────────┐
│ Dify Cloud Chatflow     │    │ PostgreSQL 16 · Redis 7             │
│ 意图判断 → 条件分支     │    │ users / tickets / ticket_events     │
│ ├─ 建单 ── HTTP ──►     │    │ chat_sessions / ai_call_logs        │
│ └─ 问答 → 检索 → LLM    │    │                                     │
└─────────────────────────┘    └─────────────────────────────────────┘
```

**三条不可越过的边界**

1. Flutter 只调 FastAPI，**不直连 Dify、不持有任何密钥**
2. Dify 不碰数据库，写操作只能走 FastAPI 的受控工具接口
3. 模型可以建议，**状态迁移与权限由后端最终决定**

## 进度

| 阶段 | 内容 | 状态 |
| :--: | --- | --- |
| 0 | 环境与 monorepo 骨架 | ✅ |
| 1 | Dify 接入（Cloud） | ✅ |
| 2 | 知识库 RAG + 引用来源 | ✅ |
| 3 | FastAPI 认证 / 工单 / 状态机 / 幂等 | ✅ |
| 4 | Dify ↔ FastAPI 工具闭环 | ✅ |
| 5 | Flutter 客户端 | ⬜ |
| 6 | 部署验收（Nginx / TLS / 备份） | ⬜ |

## 快速开始

```bash
# 1. 配置（JWT_SECRET 换成 openssl rand -hex 32 的输出）
cp deploy/.env.example deploy/.env
cp backend/.env.example backend/.env

# 2. 起基础设施（PostgreSQL + Redis）
make up

# 3. 装依赖 + 建表 + 起服务
cd backend && uv sync && uv run alembic upgrade head
uv run uvicorn app.main:app --reload
```

| 入口 | 地址 |
| --- | --- |
| Swagger | http://127.0.0.1:8000/docs |
| 存活探针 | http://127.0.0.1:8000/health |
| 就绪探针 | http://127.0.0.1:8000/health/ready（检查 DB + Redis） |

一键版：`make bootstrap`　测试：`make test`（23 passed）　检查：`make lint`

## 仓库结构

```text
eaa/
├── backend/                FastAPI（uv 管理）
│   ├── app/
│   │   ├── api/v1/         auth · chat · tickets · admin · tools
│   │   ├── core/           配置 · JWT · 密码哈希
│   │   ├── db/             引擎与 Base
│   │   ├── models/         User · Ticket · TicketEvent · ChatSession · AICallLog
│   │   ├── schemas/        Pydantic 契约
│   │   ├── repositories/   数据访问
│   │   ├── services/       状态机 · 工单编排 · AI 网关 · 回答整形
│   │   └── integrations/   Dify 客户端
│   ├── migrations/         Alembic
│   └── tests/              pytest
├── mobile/                 Flutter 客户端（Phase 5）
├── deploy/                 compose（PG/Redis/API）· Nginx 模板
├── dify/                   知识库样例 · 评估集 · DSL（不含 Dify 源码）
├── docs/                   架构 · API · 部署 · ADR · 测试报告 · 面试手册
└── scripts/                bootstrap · dev · verify_dify · pull-dify-images
```

## Dify 配置

开发期走 **Cloud**（[ADR 0003](docs/adr/0003-dify-cloud-for-development.md)），交付保留自托管形态。

```dotenv
# backend/.env（不入库）
DIFY_BASE_URL=https://api.dify.ai
DIFY_APP_API_KEY=app-xxxxxxxx
DIFY_PROXY=http://127.0.0.1:7897
TOOL_API_KEY=<openssl rand -hex 24>
```

Chatflow 拓扑与工具节点配置见 **[docs/dify-tools.md](docs/dify-tools.md)**。

> ⚠️ Cloud 访问不到 `localhost`，演示时需开隧道（`cloudflared` 或 `ssh -R`），并把 Dify HTTP 节点的 URL 换成隧道地址。

## 端口

| 服务 | 端口 |
| --- | --- |
| Dify（自托管 Nginx） | 80 |
| FastAPI | 8000 |
| PostgreSQL | 5432 |
| Redis | 6379 |

## 文档

| 文档 | 内容 |
| --- | --- |
| [改动总结](docs/change-summary.md) | 本次全部改动 + 与 LangGraph 方案的对比 |
| [部署与面试手册](docs/local-deployment-and-interview.md) | 从零复现、踩坑记录、面试讲稿 |
| [架构](docs/architecture.md) | 组件职责、请求链路、安全边界 |
| [API](docs/api.md) | 接口契约与错误码 |
| [Dify 工具](docs/dify-tools.md) | Chatflow 节点与工具接口配置 |
| [部署](docs/deployment.md) | 本地 / 容器 / 生产拓扑 |
| [测试记录](docs/test-report.md) | 每轮验证结果 |
| [ADR](docs/adr/) | 单仓 · Dify 独立部署 · Cloud 优先 |
| [AGENTS.md](AGENTS.md) | 给 AI 协作者的项目规则：边界、契约、约定、踩坑 |

## 安全与工程约束

- 密码 Argon2 哈希，JWT 有时效；**明文密码永不落库**
- 工单可见性 owner / assignee / admin，**每次请求都校验**
- 创建工单支持 `Idempotency-Key`，**重试不产生重复单**
- 状态机白名单 + 事件表留痕，**非法迁移返回 409**
- AI 调用只记录诊断字段（状态 / 耗时 / run id），**不落提问原文**
- 密钥全部来自环境变量，`.env` 已在 `.gitignore`

---

<div align="center">
<sub>Enterprise AI Assistant · Dify + FastAPI + PostgreSQL + Redis + Flutter</sub>
</div>
