# 部署

## Dify 部署形态（Cloud 优先）

开发期使用 Dify Cloud，避免本地镜像下载与内存占用：

```dotenv
DIFY_BASE_URL=https://api.dify.ai
DIFY_APP_API_KEY=app-xxxx
```

自托管（Phase 6）仍然支持，切换时只改 `DIFY_BASE_URL`（自托管为 `http://localhost`，
容器内为 `http://host.docker.internal`），应用 DSL 可导出导入。决策见
`docs/adr/0003-dify-cloud-for-development.md`。

## 本地开发

### 1. 基础设施

```bash
cd <repo>
cp deploy/.env.example deploy/.env     # 首次
make up                                # postgres:16 + redis:7
make ps
```

### 2. 后端

```bash
cd backend
cp .env.example .env                   # 首次
uv sync
uv run alembic upgrade head
uv run uvicorn app.main:app --reload
```

`make bootstrap` 会一次性完成上面两步。

### 3. Dify

Dify 是独立部署单元，不在本仓库内：

```bash
cd ~/Projects/dify/docker
docker compose up -d
docker compose ps
open http://localhost/install
```

首次使用 `/install` 创建管理员，然后在「模型供应商」配置云端 LLM 与 Embedding。

### 端口冲突

| 变量 | 默认 | 位置 |
| --- | --- | --- |
| `EXPOSE_NGINX_PORT` | 80 | `~/Projects/dify/docker/.env` |
| `API_PORT` | 8000 | `deploy/.env` |
| `POSTGRES_PORT` | 5432 | `deploy/.env` |
| `REDIS_PORT` | 6379 | `deploy/.env` |

修改后需要 `docker compose up -d` 重建。

## 容器化后端

```bash
docker compose -f deploy/compose.yaml --profile app up -d --build
```

注意容器里的 `localhost` 指向容器自身：

- 调宿主机上的 Dify：`DIFY_BASE_URL=http://host.docker.internal`
- 若要并入同一网络，则使用 Dify 的 service 名。

## 生产拓扑（Phase 6）

```
Internet ──HTTPS──► Nginx（TLS/路由/限流）
                     ├── /api/* ──► FastAPI
                     └── /       ──► Flutter Web（若发布）
FastAPI ──内网──► Dify API
        ├──► PostgreSQL（业务库）
        └──► Redis
```

要点：

1. Dify 与业务 Compose 分别部署，各自持久化卷与备份策略。
2. 数据库、Redis、Dify 内部端口不暴露公网。
3. 启动前执行 `alembic upgrade head`；禁止手工改生产表。
4. Nginx 对 SSE 关闭缓冲并放宽超时（见 `deploy/nginx/nginx.conf`）。
5. 密钥全部走环境变量或 Secret 管理，定期轮换。

## 备份

- 业务库：`pg_dump` 定时备份 + 定期演练恢复。
- Dify：按其官方说明备份数据库与卷。
- 升级前先备份；先在测试环境验证。

## 资源提示

Mac M1 / 16GB 开发机建议给 Docker Desktop 分配 **8GB 内存**：Dify 1.20 默认启动
api、worker、web、plugin_daemon、sandbox、agent_backend、postgres、redis、weaviate
等十余个容器，4GB 容易触发 OOM。

## 已知问题：Dify 镜像拉取（2026-12-04）

本机网络到 Docker Hub 及国内镜像站的大层传输不稳定（直连常 TLS 超时，镜像站偶发
`unexpected EOF`）。已经拉取：`dify-web`、`dify-sandbox`、`nginx`、`squid`、`postgres:16`、
`redis:7`；尚未拉全：`dify-api`、`plugin-daemon`、`agent-backend`、`agent-local-sandbox`、
`weaviate`、`postgres:15-alpine`、`redis:6-alpine`。

恢复方式（支持断点续传，已下载的层会复用）：

```bash
scripts/pull-dify-images.sh          # 只拉镜像
scripts/pull-dify-images.sh --up     # 拉完后启动 Dify
```

影响范围：只影响 Dify 自身（Phase 1/2/4），不影响 FastAPI、PostgreSQL、Redis 与工单链路。

### 拉取卡在 "Pulling from ..." 的绕法

2026-12-04 实测：`docker pull langgenius/dify-api:1.20.0` 会停在 tag 解析阶段不动，
但改用 **arm64 manifest digest** 直接拉取即可正常开始下载：

```bash
# 先取 arm64 的 manifest digest（需要 crane：brew install crane）
HTTPS_PROXY=http://127.0.0.1:7897 crane digest --platform linux/arm64 langgenius/dify-api:1.20.0

docker pull langgenius/dify-api@sha256:<digest>
docker tag  langgenius/dify-api@sha256:<digest> langgenius/dify-api:1.20.0
```

注意：Docker Desktop 的虚拟机不走 macOS 的 TUN，必须在
Settings → Resources → Proxies 里手动配置 `http://127.0.0.1:7897` 才会生效。
