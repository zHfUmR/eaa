# API 说明

Base URL：`http://127.0.0.1:8000`　交互式文档：`/docs`　OpenAPI：`/openapi.json`

统一前缀 `/api/v1`，除注册/登录外均需 `Authorization: Bearer <JWT>`。

## 认证

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| POST | `/auth/register` | 演示环境注册，默认角色 `employee`；非 dev 环境返回 403 |
| POST | `/auth/login` | 邮箱 + 密码，返回 JWT |
| GET | `/auth/me` | 当前用户 |

登录响应：

```json
{"access_token": "eyJ...", "token_type": "bearer", "expires_in": 7200}
```

## 工单

| 方法 | 路径 | 权限 | 说明 |
| --- | --- | --- | --- |
| POST | `/tickets` | 登录用户 | 创建工单，可带 `Idempotency-Key` 头 |
| GET | `/tickets?status=&limit=&offset=` | 登录用户 | 员工看自己；支持看自己+被指派；管理员看全部 |
| GET | `/tickets/{ticket_no}` | owner / assignee / admin | 含事件时间线 |
| PATCH | `/tickets/{ticket_no}/status` | `it_support` / `admin` | 状态迁移，非法迁移返回 409 |

创建示例：

```bash
curl -X POST http://127.0.0.1:8000/api/v1/tickets \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -H "Idempotency-Key: demo-001" \
  -d '{"title":"申请安装 VS Code","description":"用于 Go 开发","category":"software","priority":"normal"}'
```

- 首次创建返回 `201`，带 `ticket_no`（如 `IT-20261204-4FD9BF`）。
- 同一用户 + 同一 `Idempotency-Key` 重放返回 `200` 和同一张工单。
- 支持人员更新未分派工单时会自动认领（`assignee_id` 置为自己），再指派他人则返回 403。

状态值：`open` `assigned` `in_progress` `waiting_user` `resolved` `closed` `cancelled`。

## AI 对话

| 方法 | 路径 | 状态 |
| --- | --- | --- |
| POST | `/chat` | ✅ 已接入 Dify（Cloud 或自托管），未配置 Key 返回 503 |

- 首次调用会创建 `chat_sessions` 记录，后续带同一个 `conversation_id` 即多轮；
  传入不属于当前用户的会话返回 404。
- Dify 返回的 `metadata.retriever_resources` 会映射成 `sources`（标题、片段、分数）。
- DeepSeek 推理模型的 `<think>` 内容在返回前被剥离，客户端拿到的 `answer` 是干净文本。
- 每次调用写 `ai_call_logs`（状态、耗时、会话 ID），失败返回 503 降级提示。

响应契约（Flutter 依赖这个结构，不依赖 Dify 原始响应）：

```json
{
  "message_id": "msg_xxx",
  "conversation_id": "conv_xxx",
  "answer": "请先检查 VPN 客户端配置……",
  "sources": [{"title": "VPN 使用指南", "section": "连接步骤"}],
  "actions": [{"type": "ticket_created", "ticket_no": "IT-20261204-4FD9BF"}],
  "created_at": "2026-12-04T10:00:00Z"
}
```

`sources` / `actions` 为可选字段，前端不要通过解析回答文本获取工单号。

## 内部工具接口（供 Dify 调用）

前缀 `/api/v1/tools`，用 `X-Tool-Key` 服务令牌鉴权，身份由 `conversation_id` 反查，
不使用模型传入的用户身份。配置说明见 [dify-tools.md](dify-tools.md)。

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| POST | `/tools/tickets` | 创建工单，同会话同标题幂等 |
| GET | `/tools/tickets/{ticket_no}?conversation_id=` | 查询工单状态与事件 |

## 管理

| 方法 | 路径 | 权限 |
| --- | --- | --- |
| GET | `/admin/ai-logs?limit=` | `admin` |

## 健康检查

| 路径 | 说明 |
| --- | --- |
| `/health` | 存活探针，不依赖外部服务 |
| `/health/ready` | 就绪探针，检查 PostgreSQL 与 Redis，异常返回 503 |

## 错误码约定

| 状态码 | 场景 |
| --- | --- |
| 401 | 未带 token / token 过期 / 用户禁用 |
| 403 | 角色不足、越权访问他人工单、非 dev 环境注册 |
| 404 | 工单不存在 |
| 409 | 邮箱已注册、非法状态迁移 |
| 503 | Dify 未接入或不可用 |
