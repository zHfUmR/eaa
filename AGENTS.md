# AGENTS.md

企业内部 IT 服务台智能助手。**Dify 负责 AI 编排，FastAPI 负责业务与数据，Flutter 负责体验。**

当前不是"能聊天就算完"的阶段，而是：

```text
Flutter（Phase 5，未开工）
  ↓ HTTPS + JWT
FastAPI  /api/v1/chat          AI 网关：鉴权 → 调 Dify → 整形 → 审计
  ↓ Dify API
Dify Chatflow                 意图判断 → 条件分支
  ├─ create_ticket → HTTP ──► FastAPI /api/v1/tools/tickets → PostgreSQL
  └─ knowledge_qa  → 知识检索 → LLM → 带 sources 返回
```

## 项目定位

- 项目名：`eaa`（Enterprise AI Assistant）
- Python：3.11.16（`backend/.venv`，uv 管理）
- 技术栈：FastAPI 0.165 / SQLAlchemy 2.1 / Alembic / asyncpg / Redis / PyJWT / pwdlib(Argon2) / httpx / pytest
- AI：Dify Cloud Chatflow（开发期）＋ 自托管 Compose（交付形态，镜像未拉全）
- 客户端：Flutter 3.47（iOS + Android，Phase 5 才开始）
- 当前阶段：**Phase 0–4 完成**，下一步 Phase 5

使用者是有一年多 Flutter 经验、Python 后端在学的开发者。修改代码时优先保证：

- 业务规则写在 service 层，**不要塞进 router**
- 每步改动都能用 `pytest` 或 `/docs` 验证
- 中文注释解释"为什么"，不写"是什么"的废话
- 不为了显得高级而过度抽象

## 三条硬边界（改代码前先记住）

1. **Flutter 不直连 Dify**，不持有 Dify Key / 模型 Key / 数据库凭据。
2. **Dify 不碰数据库**。所有写操作只能走 FastAPI 的受控接口，参数由后端重新校验。
3. **模型可以建议，后端决定**。身份、权限、状态迁移、幂等一律服务端判定。

违反这三条的 PR 一律不接受，哪怕功能"能跑"。

## 请求链路

### 知识问答

```text
POST /api/v1/chat  {message, conversation_id?}
  ↓ get_current_user（JWT → User）
  ↓ 有 conversation_id 则查 chat_sessions，必须属于当前用户，否则 404
  ↓ DifyClient.chat(query, user_id=str(user.id), conversation_id)
  ↓ Dify 返回 answer + metadata.retriever_resources
  ↓ clean_answer：剥离 </think> 与 <!--dify-deepseek-reasoning-->
  ↓ decorate_answer：若 answer 是工具返回的 JSON，转成中文 + ticket_created 卡片
  ↓ DifyClient._extract_sources → sources[]
  ↓ 写 ai_call_logs（status / latency_ms / workflow_run_id）
  ↓ ChatResponse{message_id, conversation_id, answer, sources, actions}
```

### 建单（Dify 反向回调）

```text
Dify HTTP 节点 POST /api/v1/tools/tickets
  Header: X-Tool-Key（服务令牌） + X-User-Id（sys.user_id）
  ↓ verify_tool_key：secrets.compare_digest
  ↓ _resolve_user：X-User-Id 能转 int 且存在 → 用它；
  │                否则回退 conversation_id → chat_sessions 映射
  ↓ 幂等键 = sha256(conversation_id or user_id + ":" + title)[:32]
  ↓ ticket_service.create_ticket：同事务写 tickets + 首条 ticket_events
  ↓ 返回 {ticket_no, title, status, priority, created}
```

`created=false` 表示命中幂等键复用已有工单，**不是错误**。

### 状态迁移

`PATCH /api/v1/tickets/{ticket_no}/status`，只允许 `it_support` / `admin`。

```text
OPEN → ASSIGNED / IN_PROGRESS / CANCELLED
ASSIGNED → IN_PROGRESS / WAITING_USER / CANCELLED
IN_PROGRESS → WAITING_USER / RESOLVED / CANCELLED
WAITING_USER → IN_PROGRESS / RESOLVED / CANCELLED
RESOLVED → CLOSED / IN_PROGRESS
CLOSED / CANCELLED → 终态
```

规则在 `app/services/ticket_state.py` 的 `ALLOWED_TRANSITIONS`，非法迁移抛 `TicketStateError` → 409。
`it_support` 更新未分派工单时会自动认领（`assignee_id` 置为自己）。

## 目录职责

```text
backend/app/
├── main.py                 FastAPI 入口，挂 CORS + 健康检查 + /api/v1
├── api/
│   ├── deps.py             get_current_user / require_roles
│   ├── health.py           /health（不依赖外部）· /health/ready（DB+Redis）
│   └── v1/
│       ├── auth.py         注册（仅 dev）/ 登录 / me
│       ├── chat.py         AI 网关入口，未配 Key 时 503
│       ├── tickets.py      工单 CRUD + 状态迁移
│       ├── admin.py        AI 调用日志（admin）
│       ├── tools.py        Dify 调用的工具接口（X-Tool-Key 鉴权）
│       └── router.py       路由汇总
├── core/
│   ├── config.py           pydantic-settings，全部来自环境变量
│   └── security.py         Argon2 哈希、JWT 签发/解码
├── db/
│   ├── base.py             DeclarativeBase + 约束命名规范（保证迁移稳定）
│   └── session.py          async engine + get_db（FastAPI 依赖）
├── models/                 ORM：User / Ticket / TicketEvent / ChatSession / AICallLog
├── schemas/                Pydantic 请求响应（客户端契约）
├── repositories/           数据访问，不写业务规则
├── services/
│   ├── ticket_service.py   建单（幂等）/ 状态迁移（写事件）
│   ├── ticket_state.py     状态机白名单
│   └── chat_service.py     Dify 网关编排、回答整形、审计
└── integrations/
    └── dify.py             Dify HTTP 适配，唯一持有 Dify Key 的地方
```

## 对外契约（改之前先想清楚）

### `/api/v1/chat` 响应

```json
{
  "message_id": "uuid",
  "conversation_id": "uuid",
  "answer": "给用户看的文字",
  "sources": [{"title": "01-vpn.md", "section": null, "score": 0.69, "snippet": "..."}],
  "actions": [{"type": "ticket_created", "ticket_no": "IT-20261204-EBEB8E", "label": "查看工单"}],
  "created_at": "2026-12-04T17:38:08Z"
}
```

- `sources` / `actions` 可为空数组，**Flutter 不应解析 answer 文本猜工单号**。
- 工具分支返回的原始 JSON 已经在网关里转成自然语言并生成 `actions`，不要再让前端解析。

### 工具接口

```json
POST /api/v1/tools/tickets   → {"ticket_no","title","status","priority","created"}
GET  /api/v1/tools/tickets/{no} → 追加 {"updated_at","events":[{type,old,new,comment,at}]}
```

错误码：`401` 令牌无效 · `400` 缺少身份 · `404` 会话/工单不存在 · `403` 越权或用户禁用。

### 状态码约定（全局）

`401` 未认证 · `403` 角色不足/越权 · `404` 不存在 · `409` 邮箱重复或非法状态迁移 · `503` Dify 未配置/不可用。

## 开发约定

### 配置

- 所有配置走 `app/core/config.py` 的 `Settings`，新增配置项要同步 `.env.example`
- `.env` 不入库；`DIFY_APP_API_KEY`、`JWT_SECRET`、`TOOL_API_KEY` 只在服务端
- 改完 `.env` **必须重启 uvicorn**，否则还是旧配置（踩过：503 排查了半小时）

### 数据库

- 用 Alembic 迁移，禁止手改表结构；`uv run alembic revision --autogenerate -m "..."`
- 时间统一 `DateTime(timezone=True)`
- 写工单 + 首条事件必须在同一事务

### 测试

```bash
cd backend && uv run pytest -q     # 23 passed
uv run ruff check . && uv run ruff format .
```

- 单测不联网、不连库（`TestClient` + 纯函数）
- 状态机改动必须补 `tests/test_ticket_state.py` 的用例
- 契约改动补 `tests/test_chat_service.py` / `tests/test_tools.py`

### 提交

Conventional Commits，正文写清"为什么"：

```text
feat(tools): accept Dify sys.user_id identity via X-User-Id header
docs: record Phase 4 tool loop verified end-to-end
```

## 常见坑

| 现象 | 原因 | 处理 |
| --- | --- | --- |
| Dify 调用 503 | 改 `.env` 没重启，或代理配置不对 | 重启 uvicorn；确认 `DIFY_PROXY` |
| `httpx.InvalidURL: Invalid port ':1]'` | 环境变量 `NO_PROXY` 里有 `[::1]` | 用显式 proxy + `trust_env=False`（已在 DifyClient 处理） |
| 工具接口 400 | 没传 `X-User-Id` 也没传 `conversation_id` | 画布测试时写死 `X-User-Id: 1` |
| 画布能建单、API 不能 | 没发布 / 编辑的和 Key 对应的不是同一个应用 | 发布更新；用 `/v1/info` 确认应用 |
| 回答里带"已为你创建工单：" 但没号 | Dify 回答节点手打了 `{{#...#}}`，没走变量选择器 | 用选择器插入 `HTTP 请求.body` |
| 知识问答没有 sources | 应用「功能」里引用和归属关闭 | 打开后重新发布，`/v1/parameters` 里 `retriever_resource.enabled=true` |
| Dify Cloud 调不到 localhost | Cloud 从公网发起请求 | 开隧道（cloudflared / `ssh -R`），更新 HTTP 节点 URL |

## 命令速查

```bash
make up / down / ps / logs     # 基础设施
make migrate                   # alembic upgrade head
make revision m="说明"          # 自动生成迁移
make api                       # 本地起 FastAPI（热重载）
make test / lint / fmt
make shell-db                  # 进 psql

cd backend && .venv/bin/python ../scripts/verify_dify.py "VPN 怎么连"   # 直接验证 Dify
```

## 当前缺口（按优先级）

1. **Phase 5 Flutter**：登录 / 对话（来源卡片 + 工单卡片）/ 工单列表 / 工单详情
2. 知识库分段改成 1000/100 重建索引，修 VPN "连接步骤" 召回不全
3. 工具接口改用短期签名令牌，替代长期服务密钥
4. 生产化：Nginx + TLS、备份演练、日志轮转
5. 本地 Dify 镜像补齐（网络恢复后 `scripts/pull-dify-images.sh --up`）

## 参考

- 架构与边界：`docs/architecture.md`
- 接口契约：`docs/api.md`
- Dify 节点配置：`docs/dify-tools.md`
- 全部改动与架构对比：`docs/change-summary.md`
- 部署与面试讲稿：`docs/local-deployment-and-interview.md`
