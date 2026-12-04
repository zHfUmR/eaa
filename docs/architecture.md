# 架构

## 组件职责

| 组件 | 负责 | 不负责 |
| --- | --- | --- |
| Flutter（Phase 5） | 登录、对话、来源展示、工单确认与查询 | 不直连 Dify、不持有任何密钥、不解析回答文本猜工单号 |
| FastAPI | 身份认证、权限、工单状态机、幂等、审计、Dify 网关 | 不做 Prompt 管理与检索策略 |
| Dify | 意图识别、知识检索、Prompt、工具编排、模型调用 | 不直接写业务数据库 |
| PostgreSQL | 用户、工单、工单事件、会话映射、AI 调用审计 | — |
| Redis | 缓存、限流计数、临时状态 | 不作为工单事实来源 |

## 部署视图

```
Flutter (iOS/Android)
        │ HTTPS + JWT
        ▼
   FastAPI (8000) ──► Dify API (80) ──► LLM / Embedding Provider
        │                  │
        │                  └──► Knowledge（IT 文档向量库）
        ├──► PostgreSQL (5432)
        └──► Redis (6379)
```

Dify 与业务服务是两个 Composable 单元：

- `deploy/compose.yaml`：postgres / redis /（可选）api
- `~/Projects/dify/docker/docker-compose.yaml`：Dify 官方全栈

两者独立升级，业务库与 Dify 内部库逻辑隔离。

## 分层（backend）

| 层 | 目录 | 职责 |
| --- | --- | --- |
| Router | `app/api/v1` | HTTP 协议、依赖注入、状态码 |
| Schema | `app/schemas` | 请求/响应校验与序列化 |
| Service | `app/services` | 业务规则、事务编排、状态机 |
| Repository | `app/repositories` | 数据访问 |
| Model | `app/models` | SQLAlchemy ORM |
| Integration | `app/integrations` | Dify 适配 |

## 关键链路

### 知识问答（Phase 4）

1. Flutter 携带 JWT 请求 `POST /api/v1/chat`。
2. FastAPI 校验身份，生成 `request_id`，从 `chat_sessions` 取 `dify_conversation_id`。
3. FastAPI 调 Dify Chatflow，Workflow 路由到知识检索节点。
4. Dify 返回答案与来源，FastAPI 转成稳定结构（`answer` + `sources` + `actions`）并写 `ai_call_logs`。
5. Flutter 渲染来源；无依据时展示“资料不足”，不编造。

### 创建工单（已实现）

1. 模型/用户提交结构化参数，Flutter 展示确认卡片。
2. `POST /api/v1/tickets`，可带 `Idempotency-Key`。
3. `TicketService` 在同一事务中写 `tickets` + 首条 `ticket_events`。
4. 重放同一幂等键返回已有工单（HTTP 200），不产生重复。

### 状态迁移（已实现）

状态由后端状态机校验，模型无法自由决定：

```
OPEN ──► ASSIGNED ──► IN_PROGRESS ──► WAITING_USER
  │           │             │              │
  │           └─────────────┴──────────────┴──► RESOLVED ──► CLOSED
  └──────────────────────────────────────────► CANCELLED
```

非法迁移返回 409；每次迁移写 `ticket_events`（操作者、旧值、新值、备注、时间）。

## 安全边界

- JWT 由 FastAPI 签发与校验；Flutter 只保存 token。
- 工单可见性：owner / assignee / admin，服务端每次校验。
- 写操作必须经过后端；模型不能持有数据库凭据。
- 检索文档视为不可信输入，工具调用参数由后端二次校验。
- Dify Key、JWT Secret、数据库密码只存在于服务端环境变量。

## 当前实现范围

- 已实现：认证、工单创建/查询/状态迁移、幂等、健康检查、迁移脚本、状态机单测。
- 待实现：Dify 网关（Phase 4）、知识库与评估集（Phase 2）、Flutter（Phase 5）、Nginx/TLS 与验收（Phase 6）。
