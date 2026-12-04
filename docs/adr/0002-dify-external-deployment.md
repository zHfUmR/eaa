# ADR 0002：Dify 作为独立部署单元，不进入本仓库

- 状态：已接受
- 日期：2026-12-04

## 背景

Dify 官方以 Docker Compose 发布，版本迭代快（本机使用 v1.20.0），自带
`docker-compose.yaml`、环境变量模板、插件守护进程与多种向量库 profile。
如果把它 vendor 进业务仓库，升级会牵扯业务代码、`.env` 和卷路径。

## 决策

- Dify 部署在 `~/Projects/dify`，跟随官方 `docker/docker-compose.yaml` 启动。
- 本仓库的 `dify/` 只保存可版本化的产物：Workflow DSL 导出、知识库样例、评估集。
- 两者分属不同 Compose 项目，各自持久化卷与 `.env`。

## 后果

- 升级 Dify：`git pull` 官方仓库后按其 README 重建容器，不触碰业务库。
- 需要跨服务调用时，通过 `DIFY_BASE_URL` 显式配置（容器内不要用 `localhost`）。
- 知识库内容与工作流必须定期导出到 `dify/workflows/`，否则无法复现环境。
- 新版本（1.20）的 `.env` 已改为精简模板 + `envs/` 分层结构，升级时以官方
  `docker/README.md` 为准，不照搬旧教程的变量名。
