# Dify 工具调用配置（Phase 4）

目标：让 AI 在对话里真正创建/查询工单，而不是只回答文本。

```
用户在 Dify Chatflow 里说“帮我装 VS Code”
  → 参数提取（title / description / priority）
  → HTTP 节点调用 FastAPI /api/v1/tools/tickets
  → FastAPI 用 conversation_id 解析真实用户，建单落库
  → 结果回到 LLM，生成“已创建工单 IT-2026...”的回答
```

## 一、后端接口

两个接口都在 `/api/v1/tools` 下，用服务令牌 `X-Tool-Key` 鉴权。
令牌在 `backend/.env` 的 `TOOL_API_KEY`，Dify 节点里配置同一值。

身份不取自模型参数。FastAPI 调用 Dify 时把当前用户 ID 写进 `user` 字段，
Workflow 里用系统变量 `{{#sys.user_id#}}` 通过 `X-User-Id` 头传回来；
拿不到时才回退到 `conversation_id` 映射。模型无法修改系统变量，提示注入改不了身份。

这样也解决了「用户第一条消息就想建单」的情况——不必等 `chat_sessions` 落库。

### 创建工单

```http
POST /api/v1/tools/tickets
X-Tool-Key: <TOOL_API_KEY>
X-User-Id: {{#sys.user_id#}}
Content-Type: application/json

{
  "title": "申请安装 VS Code",
  "description": "用于 Go 开发",
  "category": "software",
  "priority": "normal"
}
```

`conversation_id` 现在可选；传了会参与幂等键计算，不传就用用户 ID。

返回：

```json
{"ticket_no":"IT-20261204-1F1037","title":"申请安装 VS Code","status":"open","priority":"normal","created":true}
```

同一会话里相同标题重复调用会命中原工单，`created=false`，不会产生重复单。

### 查询工单

```http
GET /api/v1/tools/tickets/{ticket_no}
X-Tool-Key: <TOOL_API_KEY>
X-User-Id: {{#sys.user_id#}}
```

返回工单状态与事件时间线。

### 错误

| 状态码 | 含义 |
| --- | --- |
| 401 | `X-Tool-Key` 缺失或错误 |
| 400 | 既没有 `X-User-Id` 也没有可解析的 `conversation_id` |
| 404 | conversation_id 没有对应会话（用户还没发过消息） |
| 403 | 工单不属于当前用户 |

## 二、网络前提：Cloud 调不到你的 localhost

Dify Cloud 的 HTTP 节点从云端发起请求，**访问不到 `127.0.0.1:8000`**。三种做法：

1. **临时隧道（演示最省事）**

```bash
brew install cloudflared
cloudflared tunnel --url http://localhost:8000
# 输出 https://xxxx-xxxx.trycloudflare.com
```

把 Dify 节点 URL 写成 `https://xxxx.../api/v1/tools/tickets`。隧道关掉地址就失效，
下次演示重新生成、改一下节点 URL 即可。

2. **部署到有公网地址的服务器**（长期方案）
3. **Dify 自托管**：和 FastAPI 在同一个 Docker 网络里，用服务名互访

## 三、Dify 配置步骤（Chatflow）

Chatbot 应用没有 HTTP 节点，需要换回 **Chatflow**。步骤：

1. 新建 Chatflow，命名 `IT Helpdesk Assistant`。
2. **知识检索节点**：选择知识库 `it-helpdesk-kb`，查询变量用 `sys.query`。
3. **LLM 节点（意图 + 参数提取）**：要求输出 JSON：

```json
{
  "intent": "knowledge_qa | create_ticket | query_ticket | human_support",
  "title": null,
  "description": null,
  "priority": "normal",
  "ticket_no": null,
  "need_confirmation": false
}
```

4. **条件分支**：
   - `create_ticket` → HTTP 节点 A（POST 建单）
   - `query_ticket` → HTTP 节点 B（GET 查单）
   - `knowledge_qa` → 走知识检索 + LLM 回答
   - 其余 → 转人工话术
5. **HTTP 节点 A 配置**：

| 项 | 值 |
| --- | --- |
| 方法 | POST |
| URL | `https://<隧道地址>/api/v1/tools/tickets` |
| Header | `X-Tool-Key: <TOOL_API_KEY>`、`X-User-Id: {{#sys.user_id#}}`、`Content-Type: application/json` |
| Body | JSON，字段见上面「创建工单」（不需要 conversation_id） |

6. 把 HTTP 节点的 `ticket_no` 输出接到最后一个 LLM 节点，生成自然语言回答：

```
工单已创建：{{#http_node.ticket_no#}}，当前状态 {{#http_node.status#}}。
```

7. 发布 → 重新生成应用 API Key → 更新 `backend/.env` 的 `DIFY_APP_API_KEY`。

## 四、安全要求

- `TOOL_API_KEY` 只放在 FastAPI 环境变量和 Dify 节点 Header 里，**不要写进 Prompt**，
  否则模型会把它当上下文复述出来。
- 写操作先让用户确认（参数摘要 + 确认卡），再调用建单节点。
- 身份来自 `sys.user_id`（FastAPI 写入）或会话映射，不要采信模型生成的 `user_id`。
- Dify 应用 Key 相当于信任边界：它只存在服务端，泄露则身份可被伪造，需要轮换。
- 工具接口只在内网/隧道后暴露，生产环境放到 Nginx 后并加限流。

## 五、验证

```bash
# 后端本地直接测（跳过 Dify）
CID=$(docker exec eaa-postgres-1 psql -U app -d enterprise_ai -tAc \
  "SELECT dify_conversation_id FROM chat_sessions ORDER BY id DESC LIMIT 1;")
KEY=$(grep '^TOOL_API_KEY=' backend/.env | cut -d= -f2-)

curl -X POST http://127.0.0.1:8000/api/v1/tools/tickets \
  -H "X-Tool-Key: $KEY" -H 'Content-Type: application/json' \
  -d "{\"conversation_id\":\"$CID\",\"title\":\"测试建单\",\"description\":\"来自工具接口\"}"
```

在 Dify 里对话“帮我申请安装 VS Code，用于 Go 开发”，应返回工单号；
数据库 `tickets` 多一行，`ticket_events` 有 `created` 事件。
