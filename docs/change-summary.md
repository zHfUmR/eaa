# 项目改动总结

> 时间：2026-12-04 ~ 12-05　范围：仓库初始化 → Phase 4 AI 工具闭环跑通
> 仓库：`zHfUmR/eaa`（monorepo）

## 一、这次从 0 到 1 做了什么

| 阶段 | 产出 | 状态 |
| --- | --- | --- |
| 仓库骨架 | monorepo：backend / mobile / deploy / dify / docs / scripts | ✅ |
| Phase 3 后端 | FastAPI + JWT + 工单 CRUD + 状态机 + 幂等 + 审计 | ✅ |
| Phase 1 Dify | Cloud 应用（Chatflow），本地自托管镜像挂起 | ✅（Cloud） |
| Phase 2 知识库 | 6 份脱敏 IT 文档 + 12 题评估集，带来源引用 | ✅ |
| Phase 4 工具闭环 | 意图判断 → 建单/查单/知识问答，工单卡片 | ✅ |
| Phase 5 Flutter | 仅规划，未开工 | ⬜ |
| Phase 6 部署验收 | Nginx 模板与 Compose 已有，未上公网 | 🟡 |

## 二、仓库结构

```
eaa/
├── backend/            FastAPI（Python 3.11 / uv）
│   ├── app/api/v1/     auth / chat / tickets / admin / tools
│   ├── app/services/   工单状态机、Dify 网关、回答整形
│   ├── app/integrations/dify.py
│   ├── migrations/     Alembic（初始 schema）
│   └── tests/          23 passed
├── deploy/             compose（PG/Redis）、Nginx 模板
├── dify/knowledge/     6 份 IT 文档 + eval-set
├── docs/               架构、API、部署、面试手册、ADR、测试报告
├── mobile/             Flutter 规划
└── scripts/            bootstrap / dev / verify_dify / pull-dify-images
```

## 三、后端能力

### 认证与权限

- Argon2 密码哈希，JWT（PyJWT），登录 / 注册 / me
- 角色：`employee` / `it_support` / `admin`
- 工单可见性：owner / assignee / admin，服务端每次校验

### 工单

- 创建、列表（按角色过滤）、详情（含事件时间线）、状态迁移
- 状态机白名单：`open → assigned/in_progress/cancelled` 等，非法迁移 409
- 幂等：`Idempotency-Key` + `(user_id, key)` 唯一约束，重放返回 200 同一单
- 支持人员认领未分派工单

### AI 网关

- `POST /api/v1/chat`：校验身份 → 调 Dify → 整形响应 → 写审计
- 会话映射 `chat_sessions`，跨用户会话返回 404
- `<think>` 思考过程剥离（DeepSeek 推理模型）
- 工具返回的 JSON 自动转成自然语言 + `ticket_created` 卡片
- 来源 `sources` 从 `metadata.retriever_resources` 映射

### 工具接口（供 Dify 调用）

- `POST /tools/tickets`、`GET /tools/tickets/{no}`
- 服务令牌 `X-Tool-Key`
- 身份来自 Dify 系统变量 `X-User-Id`（FastAPI 写入），回退到 `conversation_id` 映射

## 四、数据模型

| 表 | 用途 |
| --- | --- |
| `users` | 用户与角色 |
| `tickets` | 工单主表（含幂等键、状态、优先级） |
| `ticket_events` | 状态迁移与处理轨迹 |
| `chat_sessions` | 内部会话 ↔ Dify conversation_id |
| `ai_call_logs` | AI 调用审计（状态、耗时、run id） |

## 五、Dify 侧配置

- 应用：`Chatflow：IT Helpdesk Assistant`（Cloud）
- 流程：开始 → 意图判断（结构化输出）→ 条件分支 → HTTP 建单 / 知识检索 → 回答
- 知识库：`it-helpdesk-kb`，6 篇文档，引用和归属已开启
- 意图提示词要点：只判断“想做什么”，不判断“能不能做”
- 依赖：Dify Cloud 需通过隧道访问本地 FastAPI（Pinggy/Cloudflare）

## 六、验证结果

| 场景 | 结果 |
| --- | --- |
| 帮我装个 Zoom | 建单 + 卡片，文案“已为你创建工单 IT-…——申请安装 Zoom” |
| 邮件附件最大能发多大 | 25MB + 4 条来源 |
| VPN 怎么连 | 回答 + 来源（01-vpn / 05-network） |
| 公司年假有几天 | 正确拒答 |
| 越权 / 非法迁移 / 幂等 | 403 / 409 / 重放不重复 |
| 单测 | 23 passed |

## 七、运行方式

```bash
make up                 # PG + Redis
cd backend && uv sync && uv run alembic upgrade head
uv run uvicorn app.main:app --reload
```

Dify Cloud 配置写在 `backend/.env`（不入库）：
`DIFY_BASE_URL=https://api.dify.ai`、`DIFY_APP_API_KEY`、`DIFY_PROXY`、`TOOL_API_KEY`。

本地演示需要隧道：

```bash
ssh -tt -p 443 -R0:localhost:8000 a.pinggy.io
```

## 八、已知问题

1. 本地 Dify 镜像未拉全（网络原因），交付形态暂只有文档与脚本。
2. Pinggy 免费隧道 60 分钟过期，地址变化后需更新 Dify HTTP 节点 URL。
3. 知识库分段较碎，VPN“连接步骤”偶发召回不全，重建索引时建议 1000/100。
4. 工具接口身份依赖 Dify 应用 Key 的保密性；生产应改为短期签名令牌。
5. 未做 Flutter 客户端、未上公网部署。

## 九、下一步

1. Phase 5：Flutter 登录 / 对话 / 工单页
2. 知识库重建索引，修召回
3. 生产化：签名令牌替代服务密钥、Nginx + TLS、备份与监控

（与 bus-agent-backend 的架构对比见文末第十节）

## 十、与 bus-agent-backend 的对比

`bus-agent-backend` 是 FastAPI + LangGraph 手写的 Agent；本项目用 Dify 承担同一层职责。
两者不是替代关系，而是「自研 runtime」与「平台编排」的两种落地方式。

### 10.1 Dify 接管的部分（Agent 运行时）

| bus-agent（LangGraph） | eaa（Dify） |
| --- | --- |
| `agent_node` 调 DeepSeek 选工具 | 意图判断 LLM + 条件分支 |
| LLM 生成工具参数 | 结构化输出（JSON Schema） |
| `ToolNode` 执行 Mock Tool | HTTP 节点回调 FastAPI 工具接口 |
| 多轮 `session_id` + 最近 3 轮历史 | Dify 会话 + `chat_sessions` 映射 |
| BM25 + 向量混合检索 | 知识库 + 知识检索节点 |
| 提示词写在代码里 | 编排画布 + 提示词管理 |
| 自建执行轨迹 | Dify 运行日志 + `ai_call_logs` |

### 10.2 仍然留在 FastAPI 的部分

| 能力 | 原因 |
| --- | --- |
| 工具实现 | Dify 只负责调用，业务逻辑仍在后端 |
| 身份、权限、越权校验 | 平台没有业务用户模型 |
| 持久化、状态机、幂等 | 业务规则必须服务端控制 |
| 审计 | Dify 日志只覆盖 AI 侧 |
| 复杂计算/算法 | 工作流 DSL 不适合写重逻辑 |

### 10.3 Chatflow 与 Agent 应用的取舍

| | Chatflow（本项目） | Agent 应用 |
| --- | --- | --- |
| 控制力 | 强，流程固定 | 弱，模型自主 |
| 可解释性 | 高，节点可见 | 低，依赖日志 |
| 适合场景 | 业务流程明确（建单/查单） | 开放式任务 |
| 与 bus-agent 的关系 | 显式编排，更接近工程化流程 | 更接近 LangGraph 的自主决策 |

### 10.4 一句话定位

- **bus-agent**：自己实现 Agent runtime，能讲清楚 function calling、状态图、超时重试、评估。
- **eaa**：把 runtime 交给 Dify，专注业务边界、权限、数据一致性与企业集成。

面试叙事上两者互补：一个证明"懂原理"，一个证明"能落地"。
