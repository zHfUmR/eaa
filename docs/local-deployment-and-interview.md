# 本地部署全流程与面试手册

> 项目：Enterprise AI Assistant（企业内部 IT 服务台智能助手）
> 日期：2026-12-04　适用：macOS Apple Silicon
> 用途：把本地这套环境从零复现出来，并在面试/答辩时讲清楚每个决策。

---

## 1. 当前状态（一页看懂）

| 模块 | 状态 | 证据 |
| --- | --- | --- |
| 仓库骨架（monorepo） | ✅ 完成 | `backend/ mobile/ deploy/ dify/ docs/` |
| FastAPI 认证 | ✅ 可运行 | 注册/登录/me，JWT，Argon2 |
| 工单业务 | ✅ 可运行 | 创建、列表、详情、状态迁移、幂等、越权拦截 |
| 数据库 | ✅ 已迁移 | 6 张表：users / tickets / ticket_events / chat_sessions / ai_call_logs / alembic_version |
| 自动化测试 | ✅ 14 passed | 健康检查 + 状态机 12 条用例 |
| 基础设施 | ✅ 运行中 | `eaa-postgres-1`、`eaa-redis-1`（healthy） |
| Dify 本地部署 | ⏸ 挂起 | 镜像只拉到一半（网络原因），详见第 4、5 节 |
| Dify Cloud | 🟡 已注册，待配置应用 | 替代本地 Dify 推进 Phase 2/4 |
| AI 网关 `/chat` | ⬜ 未实现 | 契约已定，当前返回 503/501（Phase 4） |
| Flutter 客户端 | ⬜ 未开始 | Phase 5 |

**一句话**：后端和工单闭环已经能跑、能讲；AI 那半条线等 Cloud 应用建好后接上。

---

## 2. 环境清单

### 2.1 本机

| 项 | 版本/配置 |
| --- | --- |
| 机器 | Apple Silicon（arm64），16GB 内存 |
| macOS | 26A428（报告为 27.0） |
| Docker Desktop | 4.101.0（Engine 29.10.1，Compose v5.8.1） |
| Docker VM | 8 CPU / 4GB（Dify 需要调到 8GB） |
| Python | 3.11.16（uv 0.12.15 管理） |
| Flutter | 3.47.3 stable |
| Xcode / Android | Xcode 27.0 / Android SDK 36.0.0 |
| CocoaPods | 1.17.0 |
| Dify 源码 | `~/Projects/dify` @ 409314a4（v1.20.0） |

### 2.2 后端依赖（uv.lock 固定）

| 包 | 版本 |
| --- | --- |
| fastapi | 0.165.1 |
| starlette | 1.10.0 |
| pydantic | 2.14.4 |
| sqlalchemy | 2.1.9 |
| alembic | 1.20.1 |
| redis | 8.2.0 |
| httpx | 0.29.0 |
| uvicorn | 0.55.0 |
| pyjwt | 2.15.1 |
| pwdlib | 0.4.2（Argon2） |

### 2.3 端口

| 服务 | 端口 | 说明 |
| --- | --- | --- |
| FastAPI | 8000 | `/docs` 交互式文档 |
| PostgreSQL | 5432 | 业务库 `enterprise_ai` |
| Redis | 6379 | 缓存/限流 |
| Dify（本地） | 80 | 未启动 |
| Dify Cloud | 443 | `https://api.dify.ai` |

---

## 3. 从零到可运行（完整步骤）

### 3.1 工具准备

```bash
# Homebrew 工具
brew install uv

# Docker Desktop：官网下载 Apple Silicon 版，启动后确认
docker --version          # 29.10.1
docker compose version    # v5.8.1

# Python 3.11（uv 自管理，不污染系统 Python）
uv python install 3.11
```

如果 `docker` 命令不存在，Docker Desktop 安装时没有装 CLI 软链：

```bash
ln -sf /Applications/Docker.app/Contents/Resources/bin/docker /opt/homebrew/bin/docker
ln -sf /Applications/Docker.app/Contents/Resources/bin/docker-credential-desktop /opt/homebrew/bin/docker-credential-desktop
```

### 3.2 准备环境变量

```bash
cd ~/VSCodeProjects/eaa
cp deploy/.env.example deploy/.env
cp backend/.env.example backend/.env
```

两个 `.env` 里的 `JWT_SECRET` 都要换成随机值：

```bash
openssl rand -hex 32
```

`.env` 已在 `.gitignore` 里，不会入库。

### 3.3 启动 PostgreSQL 和 Redis

```bash
make up          # 等价于 docker compose -f deploy/compose.yaml up -d
make ps
```

预期两个容器都是 `healthy`。

### 3.4 安装依赖并建表

```bash
cd backend
uv sync
uv run alembic upgrade head
```

验证：

```bash
docker exec eaa-postgres-1 psql -U app -d enterprise_ai -c '\dt'
# users / tickets / ticket_events / chat_sessions / ai_call_logs / alembic_version
```

### 3.5 启动 API

```bash
uv run uvicorn app.main:app --reload
# 或 make api
```

- 文档：http://127.0.0.1:8000/docs
- 存活探针：http://127.0.0.1:8000/health
- 就绪探针：http://127.0.0.1:8000/health/ready（检查 DB + Redis）

### 3.6 冒烟验证（照着敲能复现）

```bash
# 注册
curl -X POST http://127.0.0.1:8000/api/v1/auth/register \
  -H 'Content-Type: application/json' \
  -d '{"email":"alice@example.com","password":"Passw0rd!123","name":"Alice"}'

# 登录拿 token
TOKEN=$(curl -s -X POST http://127.0.0.1:8000/api/v1/auth/login \
  -H 'Content-Type: application/json' \
  -d '{"email":"alice@example.com","password":"Passw0rd!123"}' \
  | python3 -c 'import sys,json;print(json.load(sys.stdin)["access_token"])')

# 创建工单（带幂等键）
curl -X POST http://127.0.0.1:8000/api/v1/tickets \
  -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: demo-001' \
  -d '{"title":"申请安装 VS Code","description":"用于 Go 开发","category":"software"}'

# 重放同一请求：应返回 200 且 ticket_no 不变（幂等）
# 查询列表：员工只能看到自己
curl "http://127.0.0.1:8000/api/v1/tickets" -H "Authorization: Bearer $TOKEN"
```

预期结果（实测）：

| 动作 | 结果 |
| --- | --- |
| 注册 | 201 |
| 登录 | 200，返回 JWT |
| 创建工单 | 201，返回 `IT-YYYYMMDD-XXXXXX` |
| 相同 Idempotency-Key 重放 | 200，同一张工单 |
| 查他人工单（换账号） | 403 |
| 支持人员改成 in_progress | 200，自动认领 assignee |
| 非法迁移 in_progress → closed | 409 |
| `/chat`（未接 Dify） | 503，提示 Phase 4 |

### 3.7 跑测试

```bash
cd backend && uv run pytest -q     # 14 passed
uv run ruff check .                # All checks passed
```

### 3.8 停止与重置

```bash
make down                          # 停容器，保留数据卷
docker compose -f deploy/compose.yaml down -v   # ⚠️ 连数据一起删
```

---

## 4. Dify：本地 vs 云

### 4.1 本地部署（已完成一半）

```bash
cd ~/Projects/dify/docker
cp .env.example .env
openssl rand -hex 32               # 填到 DIFY_AGENT_LOCAL_SANDBOX_AUTH_TOKEN
docker compose up -d
open http://localhost/install
```

Dify 1.20 的 `.env` 已经是精简模板（只保留 `COMPOSE_PROFILES` 和沙箱令牌），
其余默认值在 `envs/` 里分层加载，不要照搬旧教程的变量名。

**当前未完成原因**：`dify-api`、`plugin-daemon`、`weaviate`、`agent-backend`、
`agent-local-sandbox` 五个镜像没拉全。网络到 Docker Hub 的链路不稳定（详见第 5 节）。

已缓存可用的镜像：`dify-web`、`dify-sandbox`、`postgres:15-alpine`、`redis:6-alpine`、
`nginx`、`squid`。

### 4.2 改用 Dify Cloud（当前主线）

**为什么换**：本地镜像不是技术问题，是网络问题；Cloud 的 API 与自托管完全一致，
可以让 Phase 2（RAG）和 Phase 4（工具闭环）不再被阻塞。

**配置步骤**：

1. 登录 https://cloud.dify.ai（已注册）。
2. 创建应用：**Chatflow**，命名 `IT Helpdesk Assistant`。
3. 配置模型：设置 → 模型供应商 → 添加 DeepSeek（或任何 OpenAI 兼容供应商），填 API Key / Base URL。
4. 建知识库：Knowledge → 创建 → 上传脱敏 IT 文档 → 选分段策略与 Embedding → 索引。
5. 在 Chatflow 里加「知识检索」节点，关联该知识库；加 LLM 节点生成带来源的回答。
6. 发布 → 访问 API → 创建 API Key（`app-xxxx`）。
7. 写入后端配置：

```bash
# backend/.env
DIFY_BASE_URL=https://api.dify.ai
DIFY_APP_API_KEY=app-xxxxxxxx
```

注意：`DIFY_BASE_URL` **不要带 `/v1`**，客户端内部已拼接 `/v1/chat-messages`。
自托管时是 `http://localhost`，Cloud 时是 `https://api.dify.ai`。

8. 当前 `/chat` 仍是 501（网关未实现），Key 配好后下一步就是接网关。

### 4.3 两边可以互相迁移

- Cloud → 本地：应用「导出 DSL」得到 YAML，本地导入；知识库文档重新上传索引。
- 本地 → Cloud：同样导出 DSL 再导入。
- 所以先上 Cloud 不会造成返工。

---

## 5. 本地踩过的坑（面试可讲，排查能力是加分项）

| 现象 | 根因 | 解法 |
| --- | --- | --- |
| `docker: command not found` | Docker Desktop 没装 CLI 软链 | 软链 `docker` 到 `/opt/homebrew/bin` |
| 拉镜像报 `docker-credential-desktop not found` | `~/.docker/bin` 不在 PATH | 软链 credential helper |
| `TLS handshake timeout` / `unexpected EOF` | 直连 Docker Hub 被墙，镜像站大层不稳 | 配代理 + 换镜像源 + 重试 |
| `Pulling from ...` 卡住不动 | tag/manifest 解析阶段卡死 | **改用 arm64 manifest digest 拉取**（见 5.1） |
| 宿主机能上网，Docker 不行 | Docker Desktop 用独立 VM，macOS TUN 不接管 VM 流量 | 在 Docker Desktop → Proxies 手动配代理 |
| Dify 起不来/OOM | Docker VM 只分了 4GB | Settings → Resources 调到 8GB |
| `docker compose up` 卡住 | 并发拉取触发限流 | 先逐个小镜像 `docker pull`，再 `up -d` |

### 5.1 digest 绕法（已验证有效）

```bash
# 取 arm64 的 manifest digest
crane digest --platform linux/arm64 langgenius/dify-api:1.20.0
# sha256:47fc91cd316f4926b80b7b753b4d0eb975856be8daa2ef61ffeb2959c4629a4a

docker pull langgenius/dify-api@sha256:47fc91cd...
docker tag  langgenius/dify-api@sha256:47fc91cd... langgenius/dify-api:1.20.0
```

### 5.2 网络测速（判断是配置问题还是带宽问题）

```bash
curl -x http://127.0.0.1:7897 -sS -o /dev/null \
  -w '%{speed_download} B/s\n' \
  'https://speed.cloudflare.com/__down?bytes=10000000'
```

实测记录：健康时 3.6MB/s；异常时 30KB/s。低于 1MB/s 时拉 2GB 镜像没有意义。

---

## 6. 现在能演示什么、不能演示什么

### 能演示（真实可跑）

- 登录、JWT 鉴权
- 创建工单、工单列表、详情时间线
- 幂等：重复提交不产生第二张单
- 越权：普通员工访问他人工单返回 403
- 状态机：合法迁移成功、非法迁移 409
- 数据库真实落库（DBeaver 可查）
- 健康检查与降级（Dify 不可用时工单仍可用）
- Compose 启动基础设施 + Alembic 迁移

### 暂时不能演示

- 知识库问答、来源引用（等 Cloud 知识库 + `/chat` 网关）
- AI 创建工单（等 Workflow + 工具调用）
- 流式输出
- Flutter 客户端
- 本地私有化 Dify 部署（镜像未拉全）

---

## 7. 面试讲稿

### 7.1 60 秒项目介绍

> 这是一个企业内部 IT 服务台的智能助手。员工可以用自然语言问 VPN、邮箱、软件安装这些问题，
> AI 先查企业知识库并给出带来源的回答；涉及实际操作时，比如申请装软件、查工单进度，
> 模型会调用后端的受控 API，而不是直接改数据库。
>
> 技术上是三层：Dify 负责意图识别、RAG 和工具编排；FastAPI 负责身份、权限、工单状态机和审计；
> Flutter 是员工端。我刻意把模型和业务数据隔开——模型只拿到受控工具，写操作要用户确认、后端二次校验。
>
> 我重点做了三件事：工单状态机与事件轨迹、创建工单的幂等、以及 Dify 不可用时的降级。

### 7.2 架构与边界（必背）

| 组件 | 只负责 | 不负责 |
| --- | --- | --- |
| Flutter | 体验、确认卡片、展示来源 | 不直连 Dify、不持密钥、不解析回答猜工单号 |
| FastAPI | 认证、权限、状态机、幂等、审计、Dify 网关 | 不管 Prompt 与检索策略 |
| Dify | 意图、检索、Prompt、工具编排、模型调用 | 不写业务库、不做权限判定 |
| PostgreSQL | 业务事实（用户/工单/事件/审计） | — |
| Redis | 缓存、限流、临时状态 | 不是工单事实来源 |

### 7.3 端到端链路（画图讲）

```
Flutter → POST /chat (JWT)
        → FastAPI 校验身份，取会话映射
        → Dify Chatflow：意图识别
             ├─ 知识问答 → 检索 → LLM → 带 sources 返回
             ├─ 创建工单 → 抽参数 → 完整性检查 → 用户确认 → 调 FastAPI 工具
             └─ 查询工单 → 调 FastAPI 工具（身份来自后端上下文，不信模型）
        → FastAPI 再校验权限/参数 → PostgreSQL 事务写工单+事件
        → 结构化结果返回 Flutter，同时写审计日志
```

### 7.4 五个关键决策

1. **模型不碰数据库**：模型只有受控工具，业务规则和事务在 FastAPI；防提示注入越权。
2. **状态机在服务端**：`ALLOWED_TRANSITIONS` 白名单 + 事件表留痕，模型只能“申请迁移”。
3. **幂等建单**：`Idempotency-Key` + `(user_id, idempotency_key)` 唯一约束 + 冲突回查。
4. **权限每次查库判**：owner / assignee / admin，不信任前端隐藏按钮。
5. **降级设计**：Dify 挂了 `/chat` 返回 503，工单链路照常可用。

### 7.5 高频追问与答题要点

**Q：为什么 Dify 不直接存工单？**
模型和 Workflow 没有事务、没有权限模型、没有审计；工单是系统 of record，需要 ACID、
状态机、幂等和可追溯。Dify 擅长编排，不擅长做业务数据库。

**Q：为什么模型不能直连数据库？**
最小权限原则。给了数据库账号就等于把全部数据暴露给提示注入；而且连接池、凭证轮换、
SQL 注入面都会扩大。正确做法是模型调受控 API，API 再做参数校验和权限判断。

**Q：幂等怎么实现？会不会有并发问题？**
客户端带 `Idempotency-Key`，服务端 `(user_id, key)` 唯一约束兜底；并发同时到达时，
先 flush 抢约束，冲突就回滚并回查已有工单返回 200。这样重试不会产生第二张单。

**Q：RAG 里 chunk、embedding、top-k、rerank 分别影响什么？**
chunk 太大语义被稀释、太小丢上下文，overlap 保边界；embedding 决定语义空间和中文效果；
top-k 平衡召回与噪声；rerank 提升精度但增加延迟和成本。调参要用评估集，不是拍脑袋。

**Q：怎么防提示注入？**
检索文档视为不可信内容；系统提示与文档隔离；工具参数由后端白名单校验；
写操作必须用户确认；身份从认证上下文取，绝不采用模型给的 user_id；全程审计。

**Q：Dify 挂了怎么办？**
`/chat` 快速失败返回 503 并给降级提示；工单查询、列表不依赖 Dify，照常可用；
调用有超时和重试上限；审计里记录失败原因。

**Q：怎么评估知识问答质量？**
30 题评估集，覆盖直接命中、同义表达、跨段落、过期信息、无答案、提示注入六类；
看命中率、答案正确率、引用准确率、该拒答时是否拒答；每次改 Prompt 或分段都回归。

**Q：为什么前后端放一个仓库？**
单人项目，接口协议强耦合，一个 commit 能同时改后端和客户端；评审 clone 一次就能跑。
分仓是团队权限和独立发版的需求，目前没有。真要拆可以用 `git subtree split` 保留历史。

**Q：为什么不让 Flutter 直连 Dify？**
密钥会泄露在客户端；没法做统一鉴权和限流；响应格式被 Dify 绑死；无法审计。
FastAPI 做网关才能统一收口。

**Q：工单状态为什么不让模型决定？**
模型可以建议，但不能决定。状态迁移是业务规则，必须服务端白名单校验并写事件表，
否则一次幻觉就能把工单改成“已关闭”。

**Q：这个项目部署形态是什么？**
Dify 用官方 Compose 独立部署，业务后端、PG、Redis 另一个 Compose，Nginx 做 TLS 和路由；
迁移在启动前执行。开发期用 Dify Cloud 快速迭代，DSL 可导出导入，交付时切自托管。

### 7.6 不能说的话（诚信边界）

- 没部署到公网，就别说“生产环境上线”
- RAG 和工具调用还没跑通，就别说“已实现”
- 权限只做到 owner/assignee/admin 三档，就别说“企业级权限体系”
- 本地 Dify 没起来，就别说“私有化部署完成”

---

## 8. 下一步（云优先路线）

| 顺序 | 任务 | 产出 |
| --- | --- | --- |
| 1 | Cloud 建 Chatflow + 知识库，拿 API Key | 可调用的 Dify 应用 |
| 2 | 实现 `/chat` 网关（DifyClient 已就绪） | Flutter 可用的对话接口 |
| 3 | 写 8–15 份脱敏 IT 文档 + 30 题评估集 | `dify/knowledge/` |
| 4 | Workflow 接工具：建单/查单，身份走签名令牌 | Phase 4 闭环 |
| 5 | Flutter 登录 + 对话 + 工单页 | Phase 5 |
| 6 | 本地 Dify 镜像补齐（网络好时） | 私有化部署演示材料 |

---

## 9. 附录

### 9.1 常用命令

```bash
make up / down / ps / logs      # 基础设施
make migrate                    # 迁移
make api                        # 启动 API
make test / lint                # 测试 / 检查
make shell-db                   # 进 psql
```

### 9.2 目录结构

```
backend/app/
├── api/v1/        auth / chat / tickets / admin
├── core/          配置、JWT、密码哈希
├── db/            引擎、Base
├── models/        User / Ticket / TicketEvent / ChatSession / AICallLog
├── schemas/       Pydantic
├── repositories/  数据访问
├── services/      状态机、工单业务
└── integrations/  Dify 客户端
```

### 9.3 参考文档

- 架构：[architecture.md](architecture.md)
- API：[api.md](api.md)
- 部署：[deployment.md](deployment.md)
- 决策记录：[ADR 0001](adr/0001-monorepo.md)、[ADR 0002](adr/0002-dify-external-deployment.md)
- 测试记录：[test-report.md](test-report.md)
