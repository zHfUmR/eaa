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

## 2026-12-04 · Phase 2 知识库与 Phase 4 网关联调（Dify Cloud · Chatbot）

| 场景 | 结果 |
| --- | --- |
| “macOS 怎么连接公司 VPN” | 命中 3 条（01-vpn ×2、05-network），回答引用《VPN 安装与连接指南》 |
| “公司年假有几天” | 正确拒答：“资料不足……避免误导” |
| `/api/v1/chat` 经网关 | 200，`sources` 返回 01-vpn.md 等标题与分数 |
| 会话与审计 | `chat_sessions`、`ai_call_logs` 正常写入 |

**待优化**：VPN 的“连接步骤”小节未被召回（Top K=3 只覆盖安装与排障片段），
建议把检索 Top K 调到 5、Score 阈值降到 0.3，或重建索引时用 800/100 分段。
回答在缺资料时会主动说“资料不足”，这一行为符合预期。

验证脚本：`scripts/verify_dify.py`（可带任意问题参数）。

## 2026-12-05 · Phase 4 工具闭环打通（Dify Chatflow + HTTP 节点）

Dify 应用 `Chatflow：IT Helpdesk Assistant` 已发布，流程：
开始 → 意图判断（结构化输出）→ 条件分支 → HTTP 建单 → 回答；ELSE 走知识检索 → LLM 回答。

| 场景 | 结果 |
| --- | --- |
| “帮我申请安装 VS Code，用于 Go 开发” | 建单 `IT-20261204-C3DE81`，created=true |
| “帮我申请安装 Postman，用于接口调试” | 建单 `IT-20261204-9F70D7` |
| “VPN 怎么连” | 知识问答，返回 4 条 sources |
| “打印机连不上怎么办” | 走知识分支并提示资料不足（措辞是疑问句，未识别为报修） |
| 同一用户重复申请同一软件 | 幂等命中，created=false |

**已知待优化**

1. 报修类若用疑问句（“打印机坏了怎么办”）会落到知识分支，可在意图提示词里补充“报修/坏了/连不上”等词。
2. HTTP Body 未带 `conversation_id`，幂等键是“用户 + 标题”，跨会话会复用旧工单；建议加
   `{{#sys.conversation_id#}}`。
3. Dify Cloud 需要公网可达：本地演示依赖隧道（cloudflared 或 pinggy）或部署。

**依赖**：`scripts/verify_dify.py` 可复测问答；隧道地址变化时需同步 HTTP 节点 URL。

## 2026-12-05 · 网关侧最终验证

| 场景 | 结果 |
| --- | --- |
| `/chat` “帮我装个 Notion” | 200，链路建单 `IT-20261204-E97739` |
| `/chat` “帮我装个 Slack” | 建单 `IT-20261204-47E267` |
| `/chat` “VPN 怎么连” | 200，知识回答正常 |

**发现并修复**：uvicorn 进程是用旧 `.env` 启动的，导致 Dify 调用 503；重启后恢复。
部署时注意改完 `.env` 要重启服务。

**待处理**

1. 建单分支返回的是 HTTP 节点原始 JSON（`{"ticket_no":...}`），需要在回答节点改成自然语言，
   例如“工单已创建：{{#HTTP 请求.body.ticket_no#}}”。
2. Chatflow 的 `retriever_resource` 开关为关闭，`sources` 为空；在应用「功能」里打开
   「引用和归属」后重新发布，Flutter 才能展示来源。

## 2026-12-05 · Phase 4 完成（最终形态）

| 场景 | 结果 |
| --- | --- |
| “帮我装个 Zoom” | 回答：“已为你创建工单 IT-20261204-EBEB8E——申请安装 Zoom，当前状态：open。” + `ticket_created` 卡片 |
| “邮件附件最大能发多大” | “25MB” + 4 条来源（02-email.md，0.71） |
| 引用开关 | `/v1/parameters` 中 `retriever_resource.enabled = true` |

回答节点使用 `{{#HTTP 请求.body#}}`（变量选择器插入），网关把工具返回的 JSON 转成
自然语言并生成 `actions` 卡片；知识分支返回 `sources`。
