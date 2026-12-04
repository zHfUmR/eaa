# 测试与验收记录

## 2026-12-04 · Phase 0/3 骨架验证

环境：macOS arm64、Docker Desktop 4.101、Python 3.11.16（uv）、FastAPI 0.13x、
SQLAlchemy 2.1、PostgreSQL 16、Redis 7。

### 自动化

```bash
cd backend && uv run pytest -q
# 14 passed
```

覆盖：

- `/health` 存活探针
- OpenAPI 路径存在（auth / tickets）
- 工单状态机合法迁移 7 条、非法迁移 5 条

### 手工冒烟

| 场景 | 结果 |
| --- | --- |
| `GET /health` | 200 `{"status":"ok"}` |
| `GET /health/ready` | 200，database/redis 均为 ok |
| 注册 + 登录 | 201 / 200，返回 JWT |
| 创建工单 | 201，返回 `IT-20261204-4FD9BF` |
| 相同 `Idempotency-Key` 重放 | 200，返回同一工单，无重复 |
| 员工访问他人工单 | 403 |
| 支持人员认领并改为 `in_progress` | 200，assignee 自动置为自己 |
| 非法迁移 `in_progress -> closed` | 409 |
| `POST /chat`（Dify 未配置） | 503，提示 Phase 4 |

### 待补（Phase 3/6）

- Dify Client 集成测试（使用 mock）
- 越权与幂等的并发测试
- 完整 E2E：Flutter 登录 → 问答 → 创建工单 → 查询 → 状态更新

## 2026-12-04 · Phase 4 `/chat` 网关验证（Dify Cloud）

| 场景 | 结果 |
| --- | --- |
| `POST /api/v1/chat` 首次提问 | 200，返回答案，`<think>` 已剥离 |
| 携带 `conversation_id` 追问 | 200，同一会话上下文 |
| 使用他人的 `conversation_id` | 404 |
| 未配置 Key | 503 |
| 数据库 | `chat_sessions` 1 行，`ai_call_logs` 2 行（status=ok，含 latency） |
| 知识库检索 | ⚠️ `retriever_resources` 为空，Chatflow 未接知识检索节点，待修 |

单元测试新增：`tests/test_chat_service.py`（think 剥离、来源映射），共 18 passed。
